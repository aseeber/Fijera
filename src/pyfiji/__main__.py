"""Fijera CLI entry point (`fijera` / legacy `pyfiji`).

    fijera                            the main window alone, as ij1 opens
    fijera FILE [FILE ...]            plus those image(s) opened on startup
    fijera --open FILE                plus that image, then Image > Type > 8-bit
    fijera --demo                     plus one window on a synthetic image
    fijera --no-prefs                 ignore IJ_Prefs.txt, run on ij1's defaults
    fijera --ijpath DIR               say where the ImageJ directory is
    fijera --version                  print Fijera version and exit
    fijera --info [--json]            print environment and extension diagnostics and exit
    fijera --list-plugins [--json]    list discovered plugins and exit
    fijera --list-steps [--json]      list declarative --pipeline steps and exit
    fijera --inspect PATH [--json]    inspect image or Zarr metadata and exit
    fijera --convert IN -o OUT        convert a single image headlessly and exit
    fijera --doctor MACRO [--json]    statically check .ijm compatibility and exit
    fijera --batch [SCRIPT [ARG]]     run a macro, --eval, or --run headless and exit
    fijera --batch-folder DIR         run a macro, --eval, or --run across a folder headless
    fijera --pipeline PATH [--set K=V]  run a declarative JSON/YAML pipeline headless
    fijera --macro SCRIPT [ARG]       run a macro or script after startup
    fijera --eval CODE                evaluate a macro string and print any return value
    fijera --run COMMAND              run a menu command

The default is deliberately faithful: ij1 opens with no image, and a project whose
premise is that visible deviation from Fiji is a bug should not open one either.

**`--open` is milestone 1** (`docs/wayfinder/first-milestones.md`): open a 16-bit
image and convert it with `Image ▸ Type ▸ 8-bit`, matching ij1's pixels exactly.
**TIFF and PGM are read** (ADR 0012) — both formats the team's own folder holds, and
the format is decided by the file's first bytes rather than by its name, as
`Opener.getFileType` does it. `--demo` stays for now because it is the one input that
needs no file on disk, which is what a fidelity review on another machine has — but
it is no longer the only way to see the canvas.

**The preferences files are read here and nowhere else** (ADR 0011, ADR 0022). Two of
them since #649: `~/.imagej/IJ_Prefs.txt`, which is Fiji's and is **never written**, and
`~/PyFiji/PyFiji_Prefs.txt`, which is PyFiji's own and is written once, at quit, by
`imagej.run`. PyFiji's wins for any key it holds and Fiji's supplies the rest.
`--no-prefs` skips both, which is what a fidelity review on a machine whose Fiji is
configured differently wants. On the team's own install the read changes exactly one
visible thing: `Plugins ▸ Shortcuts` gains four rows with accelerators.

**`IJ_Props.txt` is a second file and `--no-prefs` does not skip it** (ADR 0017): it is
the application's own data — a third of the menu tree — and PyFiji ships a copy as ij1's
own second rung, `src/pyfiji/ij1/IJ_Props.txt`. An install's loose copy wins, so
`--ijpath` moves which one is read; the launch prints whichever answered.

**`--ijpath` is ij1's own `-ijpath`** (`ImageJ.java:741-743`), and ADR 0017 makes it
the way PyFiji is told where an install is — the tree is read out of that directory
rather than out of bytes the repo ships. One flag moves four things at once: the
plugins directory, the macros directory, the preferences search's middle rung, and
`IJ.getDirectory("imagej")`. Absent, the answer is the working directory, exactly as
ij1's `user.dir` rung leaves it, and a checkout with no `plugins/` beside it gets
ij1's own short menu rather than an error. Try it with no Fiji at all:

    python -m pyfiji --ijpath docs/wayfinder/ij-fixture

**One dash, not two, in ij1.** The flag is spelled `--ijpath` here because every other
option on this parser is, and a launcher that has to remember which of two conventions
each flag follows is worse than a one-character divergence. `argparse` accepts an
unambiguous `--ijpath=DIR` or `--ijpath DIR`; ij1 takes the value as the next argument
and blanks it (`:745`) so its own macro-file scan does not then try to open the path
as a macro, which is a problem `argparse` does not have.
"""
import contextlib
import importlib.util
import io
import json
import os
import pathlib
import re
import sys
import tempfile
import time
from collections.abc import Iterable
from typing import Any

_PLUGIN_CONFIG_NAME = "pyfiji.config"
_ENTRY_POINT_GROUPS: tuple[str, ...] = ("fijera.plugins", "pyfiji.plugins")
_URL_SCHEME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.\-]*://")

_CODEC_PACKAGES: tuple[tuple[str, bool, str], ...] = (
    ("numpy", False, "array storage and .npy/.npz"),
    ("tifffile", False, "TIFF and OME-TIFF"),
    ("Pillow", False, "PNG, GIF, JPEG, BMP, and WebP"),
    ("simplejpeg", False, "4:4:0 JPEG chroma upsampling"),
    ("imagecodecs", True, "LZW and compressed TIFF codecs"),
)

_OPTIONAL_FORMAT_PACKAGES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("nd2", (".nd2",)),
    ("pylibczirw", (".czi",)),
    ("czifile", (".czi",)),
    ("readlif", (".lif",)),
    ("zarr", (".ome.zarr", ".zarr")),
)

_OPTIONAL_SCIENCE_PACKAGES: tuple[tuple[str, str], ...] = (
    ("scipy", "accelerated filtering, morphology, and optimization"),
    ("dask", "lazy out-of-core array pipelines"),
    ("xarray", "labeled multi-dimensional array interop"),
    ("pandas", "tabular DataFrame interop for ResultsTable and assay QC"),
    ("anndata", "single-cell feature table export"),
    ("h5py", "HDF5 and Imaris (.ims/.h5) I/O"),
)

_CONVERT_FORMAT_ALIASES: dict[str, str] = {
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
    "jpeg": "jpeg",
    "jpg": "jpeg",
    ".jpg": "jpeg",
    ".jpeg": "jpeg",
    "nifti": "nifti",
    "nii": "nifti",
    ".nii": "nifti",
    ".nii.gz": "nifti",
    "mrc": "mrc",
    ".mrc": "mrc",
    ".map": "mrc",
    "nrrd": "nrrd",
    ".nrrd": "nrrd",
}


def _dist_version(name: str) -> str | None:
    """Return installed distribution version via `importlib.metadata`, or `None`."""
    import importlib.metadata

    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return None


def _probe_qt() -> dict[str, Any]:
    """Return PySide6 availability and version without importing Qt or touching display."""
    for dist_name in ("PySide6-Essentials", "PySide6"):
        ver = _dist_version(dist_name)
        if ver is not None:
            return {"package": dist_name, "installed": True, "version": ver}
    if importlib.util.find_spec("PySide6") is not None:
        return {"package": "PySide6", "installed": True, "version": None}
    return {"package": None, "installed": False, "version": None}


def _probe_codecs() -> dict[str, dict[str, Any]]:
    """Return installed status and version for baseline and optional image codecs."""
    result: dict[str, dict[str, Any]] = {}
    for pkg, optional, purpose in _CODEC_PACKAGES:
        ver = _dist_version(pkg)
        result[pkg] = {
            "installed": ver is not None,
            "version": ver,
            "optional": optional,
            "purpose": purpose,
        }
    return result


def _probe_optional_formats() -> dict[str, dict[str, Any]]:
    """Report optional microscope readers, including the separate GPLv3 opt-in."""
    result: dict[str, dict[str, Any]] = {}
    for pkg, exts in _OPTIONAL_FORMAT_PACKAGES:
        ver = _dist_version(pkg)
        result[pkg] = {
            "installed": ver is not None,
            "version": ver,
            "extensions": list(exts),
            "extra": "lif-gpl" if pkg == "readlif" else "formats",
        }
        if pkg == "readlif":
            result[pkg]["license"] = "GPLv3"
    return result


def _probe_optional_packages() -> dict[str, dict[str, Any]]:
    """Return installed status and version for optional scientific ecosystem packages."""
    result: dict[str, dict[str, Any]] = {}
    for pkg, purpose in _OPTIONAL_SCIENCE_PACKAGES:
        ver = _dist_version(pkg)
        result[pkg] = {
            "installed": ver is not None,
            "version": ver,
            "purpose": purpose,
        }
    return result


def _resolve_plugins_dir(ijpath: str | None = None) -> pathlib.Path | None:
    """Resolve `<ijpath>/plugins` (or `<ijpath>` if named `plugins`) without mutating prefs."""
    base = pathlib.Path(ijpath) if ijpath else pathlib.Path.cwd()
    candidate = base if base.name == "plugins" else base / "plugins"
    return candidate if candidate.is_dir() else None


def _discover_directory_plugins(
    ijpath: str | None = None,
) -> tuple[pathlib.Path | None, list[dict[str, str]]]:
    """Discover `<plugins_dir>/<dir>/pyfiji.config` plugins without executing plugin code."""
    plugins_dir = _resolve_plugins_dir(ijpath)
    if plugins_dir is None:
        return None, []
    try:
        entries = sorted(plugins_dir.iterdir(), key=lambda p: p.name)
    except OSError:
        return plugins_dir, []
    discovered: list[dict[str, str]] = []
    for entry in entries:
        name = entry.name
        if name == _PLUGIN_CONFIG_NAME or "." in name or not entry.is_dir():
            continue
        config_path = entry / _PLUGIN_CONFIG_NAME
        if config_path.is_file():
            discovered.append({"name": name, "config": str(config_path)})
    return plugins_dir, discovered


def _discover_entry_point_plugins() -> list[dict[str, str]]:
    """Discover `fijera.plugins` / `pyfiji.plugins` entry points without loading them."""
    import importlib.metadata

    raw = importlib.metadata.entry_points()
    items: list[dict[str, str]] = []
    seen: set[tuple[object, str, str]] = set()
    for group in _ENTRY_POINT_GROUPS:
        if hasattr(raw, "select"):
            group_eps = list(raw.select(group=group))
        elif isinstance(raw, dict):
            group_eps = list(raw.get(group, ()))
        else:
            group_eps = [ep for ep in raw if getattr(ep, "group", None) == group]
        for ep in group_eps:
            name = str(getattr(ep, "name", ""))
            value = str(getattr(ep, "value", ""))
            key = (getattr(ep, "group", group), name, value)
            if key not in seen:
                seen.add(key)
                items.append({"name": name, "value": value})
    return sorted(items, key=lambda item: (item["name"], item["value"]))


def collect_info(
    ijpath: str | None = None, *, theme_override: str | None = None, no_prefs: bool = False
) -> dict[str, Any]:
    """Collect display-free environment, codec, format, and plugin diagnostics."""
    import platform

    from pyfiji import __version__
    from pyfiji.ext import readers
    from pyfiji.ext.reproducibility import _collect_acceleration_info
    from pyfiji.ui import crash_log, theme

    plugins_dir, dir_plugins = _discover_directory_plugins(ijpath)
    ep_plugins = _discover_entry_point_plugins()
    # Neither preference loading nor Qt: the saved key is scanned straight off disk.
    theme_mode, theme_source = theme.configured_theme_mode(
        cli_theme=theme_override, no_prefs=no_prefs, load_from_disk=True
    )
    return {
        "fijera_version": __version__,
        "pyfiji_version": __version__,
        "python_version": platform.python_version(),
        "platform": f"{sys.platform} ({platform.platform()})",
        "qt": _probe_qt(),
        "theme": {"mode": theme_mode, "source": theme_source},
        "crash_log": crash_log.crash_log_status(),
        "codecs": _probe_codecs(),
        "optional_formats": _probe_optional_formats(),
        "optional_packages": _probe_optional_packages(),
        "acceleration": _collect_acceleration_info(),
        "supported_extensions": list(readers.supported_extensions()),
        "entry_point_plugins": [item["name"] for item in ep_plugins],
        "directory_plugins": [item["name"] for item in dir_plugins],
        "plugins_dir": str(plugins_dir) if plugins_dir is not None else None,
    }


def collect_plugins(ijpath: str | None = None) -> dict[str, Any]:
    """Collect discovered directory and entry-point plugins without importing Qt."""
    plugins_dir, dir_plugins = _discover_directory_plugins(ijpath)
    ep_plugins = _discover_entry_point_plugins()
    return {
        "ijpath": ijpath,
        "plugins_dir": str(plugins_dir) if plugins_dir is not None else None,
        "directory_plugins": dir_plugins,
        "entry_point_plugins": ep_plugins,
    }


def format_info_text(
    info: dict[str, Any],
    *,
    brand: str = "PyFiji",
    prog: str = "pyfiji",
) -> str:
    """Format environment diagnostics as a crisp human-readable report."""
    qt = info["qt"]
    if qt["installed"]:
        qt_str = (
            f"{qt['package']} {qt['version']}"
            if qt["version"]
            else f"{qt['package']} (installed)"
        )
    else:
        qt_str = "not installed"

    version_val = info.get("fijera_version", info.get("pyfiji_version", ""))
    lines = [
        f"{brand} {version_val}",
        f"Python: {info['python_version']}",
        f"Platform: {info['platform']}",
        f"Qt: {qt_str}",
    ]
    theme_info = info.get("theme")
    if theme_info:
        lines.append(f"Theme: {theme_info['mode']} ({theme_info['source']})")
        from pyfiji.ui import theme as theme_mod

        raw_theme_env = os.environ.get(theme_mod.ENV_VAR)
        if (
            raw_theme_env is not None
            and raw_theme_env.strip()
            and theme_mod.normalize_theme_mode(raw_theme_env, strict=False) is None
        ):
            expected = ", ".join(theme_mod.THEME_MODES)
            lines.append(
                f"Theme warning: ignoring unrecognized {theme_mod.ENV_VAR}={raw_theme_env!r} "
                f"(expected one of {expected})"
            )
    crash_info = info.get("crash_log")
    if crash_info:
        if crash_info["exists"]:
            lines.append(f"Crash log: {crash_info['path']} ({crash_info['size_bytes']} bytes)")
        else:
            lines.append(f"Crash log: {crash_info['path']} (none)")
        if "native_path" in crash_info or "native_exists" in crash_info:
            native_path = crash_info.get("native_path", "(unknown)")
            if crash_info.get("native_exists"):
                native_bytes = crash_info.get("native_size_bytes", 0)
                lines.append(f"Native fault log: {native_path} ({native_bytes} bytes)")
            else:
                lines.append(f"Native fault log: {native_path} (none)")
    lines.append("Codecs:")
    for name, details in info["codecs"].items():
        status = details["version"] if details["installed"] else "not installed"
        tag = "optional, " if details["optional"] else ""
        lines.append(f"  {name} ({tag}{details['purpose']}): {status}")

    lines.append("Optional formats:")
    for name, details in info["optional_formats"].items():
        status = details["version"] if details["installed"] else "not installed"
        exts = ", ".join(details["extensions"])
        note = f", {details['license']} opt-in" if "license" in details else ""
        lines.append(f"  {name} ({exts}, fijera[{details['extra']}]{note}): {status}")

    opt_pkgs = info.get("optional_packages")
    if opt_pkgs:
        lines.append("Optional packages (fijera[science] / fijera[fast]):")
        for name, details in opt_pkgs.items():
            status = details["version"] if details["installed"] else "not installed"
            purpose = details.get("purpose", "")
            tag = f" ({purpose})" if purpose else ""
            lines.append(f"  {name}{tag}: {status}")

    lines.append(f"Supported extensions: {', '.join(info['supported_extensions'])}")
    ep_names = ", ".join(info["entry_point_plugins"]) or "(none)"
    dir_names = ", ".join(info["directory_plugins"]) or "(none)"
    ep_label = "fijera.plugins / pyfiji.plugins" if prog == "fijera" else "pyfiji.plugins"
    lines.append(f"Entry-point plugins ({ep_label}): {ep_names}")
    if info.get("plugins_dir"):
        lines.append(f"Directory plugins ({info['plugins_dir']}): {dir_names}")
    else:
        lines.append(f"Directory plugins (pyfiji.config): {dir_names}")
    return "\n".join(lines)


def format_plugins_text(
    plugins_info: dict[str, Any],
    *,
    show_fijera_group: bool = False,
) -> str:
    """Format discovered directory and entry-point plugins as human-readable text."""
    plugins_dir = plugins_info["plugins_dir"]
    lines = [
        f"Plugins directory: {plugins_dir if plugins_dir is not None else '(none)'}",
        "Directory plugins (pyfiji.config):",
    ]
    dir_plugins = plugins_info["directory_plugins"]
    if dir_plugins:
        for item in dir_plugins:
            lines.append(f"  {item['name']} ({item['config']})")
    else:
        lines.append("  (none)")

    ep_label = "fijera.plugins / pyfiji.plugins" if show_fijera_group else "pyfiji.plugins"
    lines.append(f"Entry-point plugins ({ep_label}):")
    ep_plugins = plugins_info["entry_point_plugins"]
    if ep_plugins:
        for item in ep_plugins:
            val = f" = {item['value']}" if item.get("value") else ""
            lines.append(f"  {item['name']}{val}")
    else:
        lines.append("  (none)")
    return "\n".join(lines)


def format_inspect_text(meta: dict[str, Any]) -> str:
    """Format `readers.inspect_metadata` output as a concise human-readable report."""
    shape_val = meta.get("shape")
    shape_str = "x".join(str(d) for d in shape_val) if shape_val else "-"
    dims = meta.get("dims") or {}
    dims_str = (
        f"X={dims.get('x', '-')} Y={dims.get('y', '-')} "
        f"Z={dims.get('z', '-')} C={dims.get('c', '-')} T={dims.get('t', '-')}"
    )
    voxel = meta.get("voxel_size") or {}
    voxel_units = meta.get("voxel_units") or {}
    def _clean_unit(raw: Any) -> str | None:
        if raw is None:
            return None
        text = str(raw).strip()
        return text or None

    summary_unit = _clean_unit(meta.get("unit"))
    spatial_units = {
        axis: _clean_unit(voxel_units.get(axis, summary_unit))
        for axis in "xyz" if voxel.get(axis) is not None
    }
    mixed = len(set(spatial_units.values())) > 1
    voxel_parts = []
    for axis in "xyzt":
        if voxel.get(axis) is None:
            continue
        unit = _clean_unit(meta.get("time_unit")) if axis == "t" else spatial_units[axis]
        suffix = f" {unit}" if mixed and unit else ""
        voxel_parts.append(f"{axis}={voxel[axis]}{suffix}")
    voxel_str = ", ".join(voxel_parts) or "(uncalibrated)"
    if not mixed:
        unit = next(iter(spatial_units.values()), summary_unit)
        voxel_str += f" (unit: {unit or '-'})"
    channels = meta.get("channels")
    channels_str = ", ".join(str(c) for c in channels) if channels else "(none)"

    lines = [
        f"Path: {meta.get('path', '')}",
        f"Format: {meta.get('format', 'UNKNOWN')}",
        f"Shape: {shape_str} (axes: {meta.get('axes') or '-'}, dtype: {meta.get('dtype') or '-'})",
        f"Dims: {dims_str}",
        f"Voxel size: {voxel_str}",
        f"Channels: {channels_str}",
        f"Pyramid levels: {meta.get('pyramid_levels', 1)}",
    ]
    if meta.get("ome_zarr_version") is not None:
        lines.append(
            f"OME-Zarr: v{meta['ome_zarr_version']} (zarr_format={meta.get('zarr_format')})"
        )
    if meta.get("series_count") is not None:
        lines.append(f"Series: {meta['series_count']}")
    if meta.get("compression"):
        lines.append(f"Compression: {meta['compression']}")
    if meta.get("endianness"):
        lines.append(f"Endianness: {meta['endianness']}")
    return "\n".join(lines)


def _run_macro_file(script_args, *, quiet: bool = False):
    """Run a macro or script file with optional argument (`ImageJ.java:772-777`)."""
    from pyfiji.ij1.ij import IJ

    arg = script_args[1] if len(script_args) > 1 else None       # :773
    rtn = IJ.run_macro_file(script_args[0], arg)                 # :777
    if rtn is not None and str(rtn) != "[aborted]" and not quiet:
        print(rtn)
    return rtn


def _eval_macro(code, *, quiet: bool = False):
    """Evaluate a macro string and print any return value (`ImageJ.java:779-783`)."""
    from pyfiji.ij1.macro_runner import Macro_Runner

    rtn = Macro_Runner().run_macro(code, "")                     # :780
    if rtn is not None and str(rtn) != "[aborted]" and not quiet:  # :781
        print(rtn)                                               # :782
    return rtn


def _format_cli_macro_diagnostics(
    detail: str,
    *,
    commands: Iterable[str] | Any = (),
    source_path: str | None = None,
) -> list[str]:
    """Build helpful CLI-only diagnostic hints without mutating Layer-A error strings."""
    hints: list[str] = []
    if source_path and "line " not in detail.lower():
        hints.append(f"source: {source_path}")

    cmd_list = sorted({str(c) for c in commands if str(c)})
    quoted = re.findall(r'["\']([^"\']+)["\']', detail)
    low = detail.lower()
    if cmd_list and (
        "unrecognized command" in low
        or "unknown command" in low
        or "undefined" in low
        or "not found" in low
    ):
        import difflib

        suggestions: list[str] = []
        for token in quoted:
            matches = difflib.get_close_matches(token, cmd_list, n=3, cutoff=0.55)
            for m in matches:
                if m not in suggestions:
                    suggestions.append(m)
        if not suggestions and ":" in detail:
            tail = detail.rsplit(":", 1)[-1].strip().strip("\"'")
            if tail:
                suggestions = difflib.get_close_matches(tail, cmd_list, n=3, cutoff=0.55)
        if suggestions:
            hints.append(f"Did you mean: {', '.join(suggestions)}?")

    if ".lif" in low or "readlif" in low:
        hints.append('Hint: to opt in to readlif (GPLv3) for .lif files, run pip install "fijera[lif-gpl]".')
    elif any(
        tok in low
        for tok in (
            "bio-formats",
            "bioformats",
            "loci",
            ".czi",
            ".nd2",
            ".ims",
            "unsupported format",
            "file is not in a supported format",
        )
    ):
        hints.append(
            "Hint: install optional format readers (`pip install \"fijera[formats]\"`) "
            "or rewrite Bio-Formats Importer calls with `--doctor MACRO.ijm --rewrite-bioformats`."
        )
    return hints


def _parse_breakpoints_arg(items: list[str] | None) -> list[int]:
    """Parse `--break 3,7` / `--break 3 --break 7` into sorted positive line numbers."""
    lines: list[int] = []
    for item in items or ():
        for part in str(item).split(","):
            stripped = part.strip()
            if not stripped:
                continue
            try:
                line_no = int(stripped)
            except ValueError as exc:
                raise ValueError(f"Invalid --break line number: {stripped!r}") from exc
            if line_no < 1:
                raise ValueError(f"--break line numbers must be >= 1; got {line_no}")
            if line_no not in lines:
                lines.append(line_no)
    return lines


def _json_safe_cli(val: Any) -> Any:
    """Convert CLI JSON payload values (e.g. `#@output` bindings) into JSON-safe primitives."""
    if val is None or isinstance(val, (bool, int, float, str)):
        return val
    if isinstance(val, pathlib.Path):
        return str(val)
    if isinstance(val, (list, tuple)):
        return [_json_safe_cli(v) for v in val]
    if isinstance(val, dict):
        return {str(k): _json_safe_cli(v) for k, v in val.items()}
    return repr(val)


def _run_batch(
    script_args,
    eval_code=None,
    run_cmd=None,
    *,
    strict: bool = False,
    quiet: bool = False,
    json_output: bool = False,
    results_csv_path: str | None = None,
    script_params: dict[str, Any] | None = None,
    trace: bool = False,
    breakpoints: list[int] | None = None,
    watch: list[str] | None = None,
    trace_json_path: str | None = None,
    prog: str = "pyfiji",
):
    """Run `--batch` headlessly without Qt (`ImageJ.java:734-736, 765-778, 798`)."""
    from pyfiji import api as pyfiji_api, ext
    from pyfiji.ij1 import analyzer, executer, macro  # importing executer registers COMMANDS
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.interpreter import Interpreter, MacroCanceled, MacroError
    from pyfiji.ij1.macro_runner import Macro_Runner
    from pyfiji.ij1.shortfall import NotTranscribed
    from pyfiji.ij1.window_manager import WindowManager

    ext.install(None)
    real_stdout = sys.stdout

    def _active_image_title() -> str | None:
        cur = WindowManager.current_image
        return str(cur.title) if cur is not None else None

    if eval_code == "-":
        eval_code = sys.stdin.read()

    if trace or breakpoints or watch or trace_json_path:
        from pyfiji.ext.doctor import debug_macro_session

        target: str
        arg_str = ""
        if script_args:
            target = script_args[0]
            arg_str = script_args[1] if len(script_args) > 1 else ""
        elif eval_code is not None:
            target = eval_code
        else:
            print(f"{prog}: error: --trace requires SCRIPT or --eval CODE", file=sys.stderr)
            return 1

        try:
            with (
                contextlib.redirect_stdout(io.StringIO())
                if json_output
                else contextlib.nullcontext()
            ):
                trace_res = debug_macro_session(
                    target,
                    arg=arg_str,
                    mode="trace",
                    breakpoints=breakpoints,
                    watch=watch,
                )
        except (OSError, ValueError, NotTranscribed) as exc:
            err_msg = str(exc)
            print(f"{prog}: error: {err_msg}", file=sys.stderr)
            if json_output:
                print(
                    json.dumps(
                        {
                            "ok": False,
                            "exit_code": 1,
                            "return_value": None,
                            "logs": [],
                            "results_count": 0,
                            "results": [],
                            "active_image": _active_image_title(),
                            "error": err_msg,
                            "errors": [{"kind": type(exc).__name__, "message": err_msg}],
                        },
                        indent=2,
                    ),
                    file=real_stdout,
                )
            return 1

        if trace_json_path is not None:
            tp = pathlib.Path(trace_json_path)
            tp.parent.mkdir(parents=True, exist_ok=True)
            tp.write_text(json.dumps(trace_res, indent=2) + "\n", encoding="utf-8", newline="\n")

        rows: list[dict[str, Any]] = []
        if results_csv_path is not None or json_output:
            from pyfiji.ext.batch import _harvest_results_table, _write_results_csv

            rt = analyzer.get_results_table()
            src_path = pathlib.Path(script_args[0]) if script_args else pathlib.Path("macro.ijm")
            rows = _harvest_results_table(rt, src_path, src_path.parent)
            if results_csv_path is not None:
                _write_results_csv(pathlib.Path(results_csv_path), rows)

        if trace_res.get("error"):
            print(f"{prog}: Macro Error: {trace_res['error']}", file=sys.stderr)
            for hint in _format_cli_macro_diagnostics(
                str(trace_res["error"]),
                commands=executer.COMMANDS.keys(),
                source_path=script_args[0] if script_args else None,
            ):
                print(f"{prog}: {hint}", file=sys.stderr)

        exit_code = 0 if trace_res.get("ok") else (1 if strict or trace_res.get("error") else 0)
        if json_output:
            err_list = (
                [{"kind": "TraceError", "message": str(trace_res["error"])}]
                if trace_res.get("error")
                else []
            )
            payload = {
                **trace_res,
                "exit_code": exit_code,
                "results_count": len(rows),
                "results": rows,
                "active_image": _active_image_title(),
                "errors": err_list,
            }
            print(json.dumps(payload, indent=2), file=real_stdout)
        else:
            if trace_res.get("return_value") is not None and not quiet:
                print(trace_res["return_value"])
            if not quiet and not trace_res.get("error"):
                print(
                    f"trace: {len(trace_res.get('events', []))} events, "
                    f"{len(trace_res.get('lines_visited', []))} lines",
                    file=sys.stderr,
                )
        return exit_code

    prev_batch_mode = macro.batch_mode
    prev_log_listener = IJ.log_listener
    macro.batch_mode = True                                      # ImageJ.java:736
    macro.reset_abort()
    IJ.get_error_message()
    captured_logs: list[str] = []
    ij_errors: list[str] = []

    def _batch_log_listener(msg: Any) -> None:
        text = str(msg)
        if text.startswith("<<error>> RunMacro: Macro or script not found:"):
            return
        if text.startswith("<<error>> "):
            ij_errors.append(text)
            print(f"{prog}: {text}", file=sys.stderr)
            return
        captured_logs.append(text)
        if not quiet and not json_output:
            print(text)

    if prev_log_listener is None:
        IJ.log_listener = _batch_log_listener

    orig_run_with_argument = Interpreter.run_with_argument
    captured_errors: list[MacroError] = []
    captured_cancels: list[str] = []

    def _capturing_run_with_argument(self_interp, macro_text, argument):
        try:
            return orig_run_with_argument(self_interp, macro_text, argument)
        except MacroError as exc:
            if exc not in captured_errors:
                captured_errors.append(exc)
            raise
        except MacroCanceled as exc:
            msg = str(exc) or IJ.last_error_message or "Macro aborted"
            if msg not in captured_cancels:
                captured_cancels.append(msg)
            raise

    missing_file_err = False
    return_value: Any = None
    script_outputs: dict[str, Any] = {}
    fatal_error: str | None = None
    stdout_buf = io.StringIO() if json_output else None
    Interpreter.run_with_argument = _capturing_run_with_argument  # type: ignore[method-assign]
    try:
        with (
            contextlib.redirect_stdout(stdout_buf)
            if stdout_buf is not None
            else contextlib.nullcontext()
        ):
            if script_args:
                script_path = pathlib.Path(script_args[0])
                script_arg = script_args[1] if len(script_args) > 1 else ""
                ran_custom_python = False
                if script_path.suffix.lower() == ".py" and script_path.is_file():
                    code_text = script_path.read_text(encoding="utf-8", errors="replace")
                    if script_params or "#@" in code_text:
                        from pyfiji.ext.scripting import (
                            parse_script_parameters,
                            run_fiji_python,
                        )

                        _inputs, output_names = parse_script_parameters(code_text)
                        prev_mr_path = Macro_Runner.file_path
                        Macro_Runner.file_path = str(script_path)
                        try:
                            res_py = run_fiji_python(
                                code_text,
                                arg=script_arg,
                                extra_globals={
                                    "__file__": str(script_path),
                                    "api": pyfiji_api,
                                },
                                params=script_params,
                            )
                        finally:
                            Macro_Runner.file_path = prev_mr_path

                        if output_names:
                            script_outputs = {
                                name: _json_safe_cli(res_py.get(name))
                                for name in output_names
                            }
                            if not quiet and not json_output:
                                for out_k, out_v in script_outputs.items():
                                    print(f"{out_k}={out_v}")
                        ran_custom_python = True
                if not ran_custom_python:
                    return_value = _run_macro_file(script_args, quiet=quiet or json_output)
                    err = IJ.last_error_message
                    if err and err.startswith("Macro or script not found:"):
                        IJ.get_error_message()
                        macro.reset_abort()
                        missing_file_err = True
            if not missing_file_err and eval_code is not None:
                return_value = _eval_macro(eval_code, quiet=quiet or json_output)
            if not missing_file_err and run_cmd is not None:
                executer.run(run_cmd)                            # ImageJ.java:784-786
    except (OSError, ValueError, NotTranscribed) as exc:
        fatal_error = str(exc)
        print(f"{prog}: error: {exc}", file=sys.stderr)
        for hint in _format_cli_macro_diagnostics(
            fatal_error,
            commands=executer.COMMANDS.keys(),
            source_path=script_args[0] if script_args else None,
        ):
            print(f"{prog}: {hint}", file=sys.stderr)
        if json_output:
            print(
                json.dumps(
                    {
                        "ok": False,
                        "exit_code": 1,
                        "return_value": None,
                        "logs": captured_logs,
                        "results_count": 0,
                        "results": [],
                        "outputs": script_outputs,
                        "active_image": _active_image_title(),
                        "error": fatal_error,
                        "errors": [{"kind": type(exc).__name__, "message": fatal_error}],
                    },
                    indent=2,
                ),
                file=real_stdout,
            )
        return 1
    finally:
        was_aborted = macro.aborted()
        last_err_snapshot = IJ.last_error_message
        Interpreter.run_with_argument = orig_run_with_argument  # type: ignore[method-assign]
        IJ.log_listener = prev_log_listener
        macro.batch_mode = prev_batch_mode

    if missing_file_err:
        err_msg = f"file not found: {script_args[0]}"
        print(f"{prog}: error: {err_msg}", file=sys.stderr)
        if json_output:
            print(
                json.dumps(
                    {
                        "ok": False,
                        "exit_code": 1,
                        "return_value": None,
                        "logs": captured_logs,
                        "results_count": 0,
                        "results": [],
                        "outputs": script_outputs,
                        "active_image": _active_image_title(),
                        "error": err_msg,
                        "errors": [{"kind": "FileNotFoundError", "message": err_msg}],
                    },
                    indent=2,
                ),
                file=real_stdout,
            )
        return 1

    had_abort = (
        was_aborted
        or str(return_value) == "[aborted]"
        or bool(captured_cancels)
        or bool(ij_errors)
        or bool(last_err_snapshot)
    )
    if str(return_value) == "[aborted]":
        return_value = None

    error_summary: str | None = None
    structured_errors: list[dict[str, Any]] = []
    if captured_errors:
        details: list[str] = []
        for macro_exc in captured_errors:
            detail = macro_exc.detail()
            details.append(detail)
            structured_errors.append(
                {
                    "kind": type(macro_exc).__name__,
                    "message": detail,
                    "line": getattr(macro_exc, "line", None),
                }
            )
            print(f"{prog}: Macro Error: {detail}", file=sys.stderr)
            for hint in _format_cli_macro_diagnostics(
                detail,
                commands=executer.COMMANDS.keys(),
                source_path=script_args[0] if script_args else None,
            ):
                print(f"{prog}: {hint}", file=sys.stderr)
            if not any(detail in entry for entry in IJ.logs):
                IJ.error("Macro Error", detail)
        error_summary = "; ".join(details)
    elif had_abort:
        error_summary = last_err_snapshot or (
            captured_cancels[0] if captured_cancels else "Macro aborted"
        )
        structured_errors.append({"kind": "MacroCanceled", "message": str(error_summary)})
        if not ij_errors:
            print(f"{prog}: [aborted] {error_summary}", file=sys.stderr)

    rows = []
    if results_csv_path is not None or json_output:
        from pyfiji.ext.batch import _harvest_results_table, _write_results_csv

        rt = analyzer.get_results_table()
        src_path = pathlib.Path(script_args[0]) if script_args else pathlib.Path("macro.ijm")
        rows = _harvest_results_table(rt, src_path, src_path.parent)
        if results_csv_path is not None:
            _write_results_csv(pathlib.Path(results_csv_path), rows)

    exit_code = 1 if (strict and (bool(captured_errors) or had_abort)) else 0
    if json_output:
        print(
            json.dumps(
                {
                    "ok": not bool(captured_errors) and not had_abort,
                    "exit_code": exit_code,
                    "return_value": return_value,
                    "logs": captured_logs,
                    "results_count": len(rows),
                    "results": rows,
                    "outputs": script_outputs,
                    "active_image": _active_image_title(),
                    "error": error_summary,
                    "errors": structured_errors,
                },
                indent=2,
            ),
            file=real_stdout,
        )
    return exit_code                                             # ImageJ.java:798


#: Domain errors a headless run reports as `prog: error: ...` with exit 1. `OSError`
#: already covers `FileNotFoundError` and `NotADirectoryError`; `batch.py` and
#: `pipeline.py` raise `RuntimeError`. Programmer bugs (`TypeError`, `KeyError`,
#: `AttributeError`) are deliberately not here and keep their traceback.
_EXPECTED_RUN_ERRORS = (OSError, ValueError, RuntimeError)

#: Defaults for the `--batch-folder` / `--convert` options whose argparse default is `None`,
#: so that "supplied" can be told from "defaulted" however the flag was abbreviated.
_BATCH_FOLDER_DEFAULTS: dict[str, Any] = {
    "pattern": "*.tif*",
    "pyramid_levels": 1,
    "zarr_format": 2,
    "downsample_mode": "mean",
}


def _parse_scene_cli(raw: str | None) -> int | str | None:
    """Parse a CLI `--scene` argument as a 0-based int index when numeric, else a scene name."""
    if raw is None:
        return None
    stripped = raw.strip()
    if re.fullmatch(r"[+-]?\d+", stripped):
        return int(stripped)
    return raw


def _resolve_convert_format(out_path: pathlib.Path, explicit: str | None) -> str:
    """Resolve the target export format for `--convert` from explicit flag or extension."""
    if explicit is not None and explicit.strip():
        key = explicit.strip().lower()
        if key not in _CONVERT_FORMAT_ALIASES:
            raise ValueError(
                f"Unsupported output format {explicit!r}. "
                "Expected one of: ome-zarr, ome-tiff, tiff, png, jpeg, nifti, mrc, nrrd."
            )
        return _CONVERT_FORMAT_ALIASES[key]
    lower = out_path.name.lower()
    for suffix, fmt in (
        (".ome.zarr", "ome-zarr"),
        (".zarr", "ome-zarr"),
        (".ome.tiff", "ome-tiff"),
        (".ome.tif", "ome-tiff"),
        (".tiff", "tiff"),
        (".tif", "tiff"),
        (".png", "png"),
        (".jpeg", "jpeg"),
        (".jpg", "jpeg"),
        (".nii.gz", "nifti"),
        (".nii", "nifti"),
        (".mrc", "mrc"),
        (".map", "mrc"),
        (".nrrd", "nrrd"),
    ):
        if lower.endswith(suffix):
            return fmt
    raise ValueError(
        f"Cannot infer output format from {out_path.name!r}; specify --output-format."
    )


def _emit_cli_error(
    prog: str,
    message: str,
    *,
    json_output: bool = False,
    kind: str = "Error",
    exit_code: int = 1,
    errors: list[dict[str, Any]] | None = None,
) -> int:
    """Print an error message to stderr and, when `--json` is active, a unified JSON envelope."""
    print(f"{prog}: error: {message}", file=sys.stderr)
    if json_output:
        err_list = (
            errors
            if errors is not None
            else [{"kind": kind, "message": str(message)}]
        )
        print(
            json.dumps(
                {
                    "ok": False,
                    "exit_code": int(exit_code),
                    "error": str(message),
                    "errors": err_list,
                },
                indent=2,
            )
        )
    return int(exit_code)


def _write_macro_rewrites(outputs: Iterable[tuple[pathlib.Path, str]]) -> None:
    """Finish staging every file before replacing any destination."""
    pending = []
    with contextlib.ExitStack() as cleanup:
        for target, text in outputs:
            with tempfile.NamedTemporaryFile(
                mode="w", dir=target.parent, encoding="utf-8", newline="\n", delete=False,
            ) as stream:
                staged = pathlib.Path(stream.name)
                cleanup.callback(staged.unlink, missing_ok=True)
                stream.write(text)
            if os.name == "posix" and target.exists():
                staged.chmod(target.stat().st_mode & 0o777)
            pending.append((staged, target))
        for staged, target in pending:
            os.replace(staged, target)


def _run_rewrite_bioformats_cli(args, *, prog: str) -> int:
    """Check every macro before opening any destination, including aliases of the input."""
    from pyfiji.ext import doctor as doctor_mod

    if args.output is not None and len(args.doctor) != 1:
        return _emit_cli_error(
            prog, "--output requires a single input macro with --rewrite-bioformats",
            json_output=args.json, kind="ValueError",
        )

    rewrites: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    for macro_item in args.doctor:
        mpath = pathlib.Path(macro_item)
        try:
            if not mpath.is_file():
                raise FileNotFoundError(f"macro file not found: {mpath}")
            original_text = mpath.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            message = str(exc)
            if isinstance(exc, UnicodeDecodeError):
                message = f"{mpath} is not valid UTF-8 at byte {exc.start}"
            errors.append({"kind": type(exc).__name__, "path": str(mpath), "message": message})
            print(f"{prog}: error: {message}", file=sys.stderr)
            continue
        rewritten_text, changes, skipped = doctor_mod.rewrite_bioformats_detailed(original_text)
        rewrites.append({
            "source": str(mpath),
            "changes": changes,
            "rewritten_count": len(changes),
            "skipped": skipped,
            "skipped_count": len(skipped),
            "text": rewritten_text,
        })

    has_skips = any(item["skipped"] for item in rewrites)
    ok = not errors and not has_skips
    if ok:
        try:
            if args.output is not None:
                out_p = pathlib.Path(args.output)
                out_p.parent.mkdir(parents=True, exist_ok=True)
                _write_macro_rewrites([(out_p, rewrites[0]["text"])])
            elif args.in_place:
                _write_macro_rewrites(
                    (pathlib.Path(item["source"]), item["text"]) for item in rewrites if item["changes"]
                )
        except OSError as exc:
            return _emit_cli_error(prog, str(exc), json_output=args.json, kind=type(exc).__name__)

    exit_code = 0 if ok else 1
    if args.json:
        report = {"ok": ok, "exit_code": exit_code, "rewrites": rewrites}
        if errors:
            report.update(error=errors[0]["message"], errors=errors)
        print(json.dumps(report, indent=2))
    elif has_skips:
        for item in rewrites:
            for skip in item["skipped"]:
                detail = skip["reason"]
                if skip["unsafe_options"]:
                    detail += ": " + ", ".join(skip["unsafe_options"])
                print(
                    f"{item['source']}: line {skip['line']}: skipped {skip['command']} ({detail})",
                    file=sys.stderr,
                )
        print(
            "No files written. For series or virtual loading, use the Python API "
            "api.open_image(path, scene=..., virtual=...).",
            file=sys.stderr,
        )
    elif errors:
        return exit_code
    elif not args.in_place and args.output is None:
        for item in rewrites:
            txt = item["text"]
            print(txt, end="" if txt.endswith("\n") else "\n")
    elif not args.quiet:
        for item in rewrites:
            target_out = args.output if args.output is not None else item["source"]
            print(f"rewrote {item['rewritten_count']} call(s) -> {target_out}")
    return exit_code


def _run_convert_cli(args, *, prog: str = "pyfiji") -> int:
    """Convert a single image file headlessly without a JVM or Qt."""
    t0 = time.perf_counter()
    out_path = pathlib.Path(args.output)
    pyr_levels: int = (
        int(_BATCH_FOLDER_DEFAULTS["pyramid_levels"])
        if args.pyramid_levels is None
        else int(args.pyramid_levels)
    )
    zarr_fmt: int = (
        int(_BATCH_FOLDER_DEFAULTS["zarr_format"])
        if args.zarr_format is None
        else int(args.zarr_format)
    )
    ds_mode: str = (
        str(_BATCH_FOLDER_DEFAULTS["downsample_mode"])
        if args.downsample_mode is None
        else str(args.downsample_mode)
    )
    if pyr_levels < 1:
        return _emit_cli_error(
            prog,
            f"--pyramid-levels must be >= 1; got {pyr_levels}",
            json_output=bool(args.json),
            kind="ValueError",
        )
    if args.level is not None and args.level < 0:
        return _emit_cli_error(
            prog,
            f"--level must be >= 0; got {args.level}",
            json_output=bool(args.json),
            kind="ValueError",
        )

    try:
        fmt = _resolve_convert_format(out_path, args.output_format)
    except ValueError as exc:
        return _emit_cli_error(
            prog, str(exc), json_output=bool(args.json), kind="ValueError"
        )

    if not args.overwrite and (out_path.exists() or out_path.is_symlink()):
        return _emit_cli_error(
            prog,
            f"Destination already exists: {out_path}. Pass --overwrite to replace it.",
            json_output=bool(args.json),
            kind="FileExistsError",
        )

    raw_in = str(args.convert)
    in_target: str | pathlib.Path = (
        raw_in.strip() if _URL_SCHEME_RE.match(raw_in.strip()) else pathlib.Path(raw_in)
    )
    scene_val = _parse_scene_cli(args.scene)
    level_val = 0 if args.level is None else int(args.level)

    imp = None
    try:
        with (
            contextlib.redirect_stdout(io.StringIO())
            if args.json
            else contextlib.nullcontext()
        ):
            from pyfiji import api
            from pyfiji.ext import readers
            from pyfiji.ij1.ij import IJ

            readers.install()
            open_kwargs: dict[str, Any] = {"virtual": False}
            if args.level is not None:
                open_kwargs["level"] = level_val
            if scene_val is not None:
                open_kwargs["scene"] = scene_val
            imp = api.open_image(in_target, **open_kwargs)
            if imp is None:
                raise FileNotFoundError(f"Could not open image: {raw_in}")

            out_path.parent.mkdir(parents=True, exist_ok=True)
            IJ.get_error_message()
            if fmt == "ome-zarr":
                from pyfiji.ext.zarr_writer import save_ome_zarr

                save_ome_zarr(
                    imp,
                    out_path,
                    pyramid_levels=pyr_levels,
                    downsample_mode=ds_mode,
                    zarr_format=zarr_fmt,
                    overwrite=bool(args.overwrite),
                )
            else:
                from pyfiji.ext.batch import _export_image_file

                _export_image_file(imp, out_path, fmt, overwrite=bool(args.overwrite))

            ij_err = IJ.get_error_message()
            if ij_err:
                raise RuntimeError(str(ij_err))
            if not out_path.exists():
                raise RuntimeError(f"Conversion produced no output at {out_path}")

            shape = [int(d) for d in imp.planes.shape]
            dtype = str(imp.planes.dtype)
    except (*_EXPECTED_RUN_ERRORS, ImportError) as exc:
        return _emit_cli_error(
            prog, str(exc), json_output=bool(args.json), kind=type(exc).__name__
        )
    finally:
        if imp is not None:
            try:
                imp.close()
            except Exception:
                pass

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
    payload: dict[str, Any] = {
        "ok": True,
        "input": raw_in,
        "output": str(out_path),
        "format": fmt,
        "scene": scene_val,
        "level": level_val,
        "shape": shape,
        "dtype": dtype,
        "elapsed_ms": elapsed_ms,
    }
    if fmt == "ome-zarr":
        payload["pyramid_levels"] = pyr_levels
        payload["zarr_format"] = zarr_fmt
        payload["downsample_mode"] = ds_mode

    if args.json:
        print(json.dumps(payload, indent=2))
    elif not args.quiet:
        shape_str = "x".join(str(d) for d in shape)
        print(f"Converted {raw_in} -> {out_path} ({fmt}, shape={shape_str}, {elapsed_ms:.1f} ms)")
    return 0


def _run_list_steps_cli(args) -> int:
    """List declarative `--pipeline` built-in and registered steps without Qt."""
    from pyfiji.ext.pipeline import list_steps

    steps = list_steps()
    if args.json:
        print(
            json.dumps(
                {
                    "steps": steps,
                    "count": len(steps),
                    "supports_api_prefix": True,
                },
                indent=2,
            )
        )
    else:
        lines = [
            f"Declarative pipeline steps ({len(steps)} built-in; plus any api.<name> function):",
            *[f"  {name}" for name in steps],
        ]
        print("\n".join(lines))
    return 0


@contextlib.contextmanager
def _bioimaging_suite_context(enabled: bool):
    """Temporarily set `FIJERA_BIOIMAGING_SUITE=1` when `--with-bioimaging` is passed."""
    if not enabled:
        yield
        return
    key = "FIJERA_BIOIMAGING_SUITE"
    prev = os.environ.get(key)
    os.environ[key] = "1"
    try:
        yield
    finally:
        if prev is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = prev


def _run_batch_folder(args, *, prog: str = "pyfiji"):
    """Run `--batch-folder` headlessly across a directory without Qt."""
    from pyfiji.ext.batch import format_batch_text, run_batch_folder

    def _opt(name):
        value = getattr(args, name)
        return _BATCH_FOLDER_DEFAULTS[name] if value is None else value

    macro_path = None
    macro_arg = None
    if args.macro:
        macro_path = args.macro[0]
        macro_arg = args.macro[1] if len(args.macro) > 1 else None

    extra_kwargs: dict[str, Any] = {}
    if args.results_csv is not None:
        extra_kwargs["collect_results"] = True
        extra_kwargs["results_csv_path"] = args.results_csv
    if args.workers is not None:
        extra_kwargs["workers"] = args.workers
    if args.max_tasks_per_child is not None:
        extra_kwargs["max_tasks_per_child"] = args.max_tasks_per_child
    if args.limit is not None:
        extra_kwargs["limit"] = args.limit
    if args.methods is not None:
        extra_kwargs["methods_path"] = args.methods
    if args.quarep_report is not None:
        extra_kwargs["quarep_report_path"] = args.quarep_report
    if args.progress:
        extra_kwargs["progress"] = True
    if args.quiet:
        extra_kwargs["quiet"] = True
    if args.pipeline is not None:
        extra_kwargs["pipeline_path"] = args.pipeline
    if args.all_scenes:
        extra_kwargs["all_scenes"] = True

    eval_code = args.eval
    if eval_code == "-":
        eval_code = sys.stdin.read()

    try:
        if args.scene is not None:
            extra_kwargs["scene"] = _parse_scene_cli(args.scene)
        if args.set:
            from pyfiji.ext.pipeline import parse_cli_variables

            parsed_vars = parse_cli_variables(args.set)
            if args.pipeline is not None:
                extra_kwargs["pipeline_vars"] = parsed_vars
            else:
                extra_kwargs["params"] = parsed_vars
        with (
            contextlib.redirect_stdout(io.StringIO())
            if args.json
            else contextlib.nullcontext()
        ):
            summary = run_batch_folder(
                args.batch_folder,
                macro_path=macro_path,
                eval_code=eval_code,
                run_command=args.run,
                macro_arg=macro_arg,
                pattern=_opt("pattern"),
                recursive=args.recursive,
                out_dir=args.out_dir,
                virtual=args.virtual,
                continue_on_error=not args.fail_fast,
                dry_run=args.dry_run,
                resume=args.resume,
                report_path=args.report,
                qc_report_path=args.qc_report,
                output_format=args.output_format,
                pyramid_levels=_opt("pyramid_levels"),
                zarr_format=_opt("zarr_format"),
                downsample_mode=_opt("downsample_mode"),
                **extra_kwargs,
            )
    except _EXPECTED_RUN_ERRORS as exc:
        return _emit_cli_error(
            prog, str(exc), json_output=bool(args.json), kind=type(exc).__name__
        )

    if args.json:
        print(json.dumps(summary, indent=2))
    elif not args.quiet:
        print(format_batch_text(summary))
    return 0 if summary["failed"] == 0 else 1


def _run_pipeline_cli(args, *, prog: str = "pyfiji"):
    """Run `--pipeline` headlessly without Qt."""
    from pyfiji.ext.pipeline import (
        format_pipeline_text,
        parse_cli_variables,
        pipeline_result_to_dict,
        run_pipeline,
    )

    try:
        variables = parse_cli_variables(args.set) if args.set else None
        with (
            contextlib.redirect_stdout(io.StringIO())
            if args.json
            else contextlib.nullcontext()
        ):
            result = run_pipeline(
                args.pipeline,
                variables=variables,
                dry_run=args.dry_run,
                report_path=args.report,
                methods_path=args.methods,
                quarep_report_path=args.quarep_report,
            )
    except _EXPECTED_RUN_ERRORS as exc:
        return _emit_cli_error(
            prog, str(exc), json_output=bool(args.json), kind=type(exc).__name__
        )

    payload = pipeline_result_to_dict(result)
    if args.json:
        print(json.dumps(payload, indent=2))
    elif not args.quiet:
        print(format_pipeline_text(result))
    return 0


def main(argv=None, *, prog: str = "pyfiji", brand: str = "PyFiji"):
    from pyfiji import __version__

    raw_argv = sys.argv[1:] if argv is None else list(argv)
    if len(raw_argv) == 1 and raw_argv[0] in ("-V", "--version"):
        print(f"{brand} {__version__}")
        return 0

    import argparse

    ap = argparse.ArgumentParser(
        prog=prog,
        description=f"{brand} — a pure-Python reimplementation of ImageJ 1.x with a Fiji-style GUI.")
    ap.add_argument("-V", "--version", action="version",
                    version=f"{brand} {__version__}")

    diag_section = ap.add_argument_group(
        "Diagnostics, Conversion & Info",
        "Mutually exclusive inspection, compatibility, plugin, and single-file conversion commands.",
    )
    diag_group = diag_section.add_mutually_exclusive_group()
    diag_group.add_argument("--info", action="store_true",
                            help="print environment and extension diagnostics and exit")
    diag_group.add_argument("--list-plugins", action="store_true",
                            help="list discovered directory and entry-point plugins and exit")
    diag_group.add_argument("--list-steps", action="store_true",
                            help="list declarative --pipeline built-in steps and exit")
    diag_group.add_argument("--inspect", metavar="PATH",
                            help="inspect metadata for an image file or OME-Zarr store and exit")
    diag_group.add_argument("--convert", metavar="PATH",
                            help="convert a single image file headlessly without a JVM (requires -o/--output) and exit")
    diag_group.add_argument("--doctor", nargs="+", metavar="MACRO",
                            help=f"statically check .ijm macro file(s) for {brand} compatibility and exit")
    diag_group.add_argument("--to-python", metavar="MACRO",
                            help=f"transpile an .ijm macro file to {brand} Python and exit")
    diag_group.add_argument("--check-plugins", action="store_true",
                            help=f"validate discovered plugins against {brand} registries and exit")
    diag_group.add_argument("--init-plugin", metavar="NAME",
                            help=f"scaffold a starter {brand} plugin package and exit")
    diag_group.add_argument("--cite", nargs="?", const="bibtex", default=None,
                            choices=("bibtex", "text"), metavar="STYLE",
                            help="print a software citation (bibtex or text) and exit")

    mod_group = ap.add_argument_group("Output & Strictness Modifiers")
    mod_group.add_argument("--json", action="store_true",
                           help="emit machine-readable JSON with --info, --list-plugins, --list-steps, --inspect, --convert, --doctor, --check-plugins, --batch, --batch-folder, or --pipeline")
    mod_group.add_argument("-q", "--quiet", action="store_true",
                           help="suppress non-error prefs/props startup chatter and batch/pipeline summary output")
    mod_group.add_argument("--strict", action="store_true",
                           help="exit non-zero when --doctor finds compatibility issues or --batch hits a macro error")
    mod_group.add_argument("-o", "--output", metavar="PATH",
                           help="output path for --convert, --to-python, or --doctor --rewrite-bioformats")
    mod_group.add_argument("--overwrite", action="store_true",
                           help="allow --convert to replace an existing file or Zarr store")
    mod_group.add_argument("--dir", metavar="DIR",
                           help="parent directory for --init-plugin scaffold creation")
    mod_group.add_argument("--license", metavar="SPDX", default=None,
                           help="SPDX license expression for --init-plugin (default: MIT)")
    mod_group.add_argument("--rewrite-bioformats", action="store_true",
                           help="rewrite safe Bio-Formats imports to open() with --doctor, refusing writes if any are skipped")
    mod_group.add_argument("--in-place", action="store_true",
                           help="overwrite the input macro file when using --doctor --rewrite-bioformats")
    mod_group.add_argument("--level", type=int, default=None, metavar="N",
                           help="select multiscale pyramid level (>= 0) for --convert")

    gui_group = ap.add_argument_group("GUI Startup & Preferences")
    gui_group.add_argument("files", nargs="*", metavar="FILE",
                           help="image file(s) to open on GUI startup")
    gui_group.add_argument("--open", metavar="FILE",
                           help="open an image file on startup")
    gui_group.add_argument("--with-bioimaging", action="store_true",
                           help="register the optional built-in Layer-B bioimaging GUI plugin suite")
    gui_group.add_argument("--demo", action="store_true",
                           help="also open a synthetic 2048x2048 16-bit image")
    gui_group.add_argument("--no-prefs", action="store_true",
                           help="ignore IJ_Prefs.txt and run on ij1's own defaults")
    gui_group.add_argument("--theme", choices=("light", "dark", "system"), default=None,
                           help="UI color theme: light (classic Fiji), dark, or system (follow OS)")
    gui_group.add_argument("--ijpath", metavar="DIR",
                           help="the ImageJ directory to read plugins and macros from")

    exec_group = ap.add_argument_group("Macro, Script & Command Execution")
    exec_group.add_argument("--batch", nargs="*", metavar="SCRIPT",
                            help="run a macro or script headless in batch mode and exit ([SCRIPT [ARG]])")
    exec_group.add_argument("--macro", nargs="+", metavar="SCRIPT",
                            help="run a macro or script after startup (SCRIPT [ARG])")
    exec_group.add_argument("--eval", metavar="CODE",
                            help="evaluate a macro string and print any return value")
    exec_group.add_argument("--run", metavar="COMMAND",
                            help="run a menu command")
    exec_group.add_argument("--trace", action="store_true",
                            help="trace macro execution step-by-step in --batch mode")
    exec_group.add_argument("--break", dest="breakpoints", action="append", default=[], metavar="LINES",
                            help="comma-separated line number breakpoint(s) for --batch --trace")
    exec_group.add_argument("--watch", action="append", default=[], metavar="EXPR",
                            help="expression/variable to watch at each traced line in --batch --trace")
    exec_group.add_argument("--trace-json", metavar="PATH",
                            help="write structured macro execution trace JSON for --batch")

    batch_group = ap.add_argument_group("Headless Folder Batch & Pipeline Processing")
    batch_group.add_argument("--batch-folder", metavar="DIR",
                             help="run --macro, --eval, --run, --pipeline, or --output-format headless across matching files in DIR and exit")
    batch_group.add_argument("--pipeline", metavar="PATH",
                             help="run a declarative JSON or YAML pipeline headless and exit")
    batch_group.add_argument("--set", action="append", default=[], metavar="KEY=VALUE",
                             help="override a pipeline variable or #@ script parameter (repeatable)")
    batch_group.add_argument("--pattern", default=None, metavar="GLOB",
                             help="comma-separated glob pattern(s) for --batch-folder (default: *.tif*)")
    batch_group.add_argument("--recursive", action="store_true",
                             help="recurse into subdirectories with --batch-folder")
    batch_group.add_argument("--out-dir", metavar="DIR",
                             help="output directory for --batch-folder (sets FIJERA_OUTPUT_DIR and PYFIJI_OUTPUT_DIR)")
    batch_group.add_argument("--virtual", action="store_true",
                             help="open TIFF/OME-TIFF stacks lazily via VirtualStack in --batch-folder")
    batch_group.add_argument("--scene", default=None, metavar="SCENE",
                             help="select a 0-based scene/series index or scene name for --convert or --batch-folder")
    batch_group.add_argument("--all-scenes", action="store_true",
                             help="expand and process every scene/series in each file for --batch-folder")
    batch_group.add_argument("--fail-fast", action="store_true",
                             help="stop --batch-folder on the first file error")
    batch_group.add_argument("--dry-run", action="store_true",
                             help="discover and plan --batch-folder or --pipeline outputs without running or writing")
    batch_group.add_argument("--resume", action="store_true",
                             help="skip --batch-folder files whose target output already exists")
    batch_group.add_argument("--report", metavar="PATH",
                             help="write JSON run summary report for --batch-folder or --pipeline to PATH")
    batch_group.add_argument("--qc-report", metavar="PATH",
                             help="write an HTML QC report for --batch-folder or --inspect to PATH")
    batch_group.add_argument("--results-csv", metavar="PATH",
                             help="write aggregated ResultsTable rows from --batch-folder or --batch to CSV")
    batch_group.add_argument("--workers", default=None, metavar="N",
                             help="number of worker processes (integer >= 1 or 'auto') for --batch-folder")
    batch_group.add_argument("--limit", type=int, default=None, metavar="N",
                             help="process at most N files in --batch-folder")
    batch_group.add_argument("--max-tasks-per-child", type=int, default=None, metavar="N",
                             help="recycle worker processes after N tasks in --batch-folder")
    batch_group.add_argument("--progress", action="store_true",
                             help="emit per-file progress updates in --batch-folder")
    batch_group.add_argument("--methods", metavar="PATH",
                             help="write reproducible methods/provenance text or bundle for --batch-folder or --pipeline")
    batch_group.add_argument("--quarep-report", metavar="PATH",
                             help="write QUAREP-LiMi JSON report for --batch-folder or --pipeline")
    batch_group.add_argument("--output-format", "--out-format", dest="output_format", metavar="FMT",
                             help="export format for --batch-folder or --convert (ome-zarr, ome-tiff, tiff, png, ...)")
    batch_group.add_argument("--pyramid-levels", type=int, default=None, metavar="N",
                             help="number of multiscale pyramid levels for OME-Zarr output (default: 1)")
    batch_group.add_argument("--zarr-format", type=int, default=None, choices=(2, 3), metavar="VER",
                             help="Zarr format version for OME-Zarr output: 2 (v0.4) or 3 (v0.5) (default: 2)")
    batch_group.add_argument("--downsample-mode", default=None, choices=("mean", "max"),
                             help="2x pyramid downsampling mode for OME-Zarr output (default: mean)")
    args = ap.parse_args(argv if argv is not None else sys.argv[1:])
    if args.json and not (
        args.info
        or args.list_plugins
        or args.list_steps
        or args.inspect is not None
        or args.convert is not None
        or args.doctor is not None
        or args.check_plugins
        or args.batch is not None
        or args.batch_folder is not None
        or args.pipeline is not None
    ):
        ap.error(
            "--json requires --info or --list-plugins "
            "(or --list-steps / --inspect / --convert / --doctor / --check-plugins / "
            "--batch / --batch-folder / --pipeline)"
        )
    if args.strict and args.doctor is None and args.batch is None:
        ap.error("--strict is only valid with --doctor or --batch")
    if args.set and args.pipeline is None and args.batch is None and args.batch_folder is None:
        ap.error("--set requires --pipeline, --batch, or --batch-folder")
    if args.pipeline is not None and args.batch is not None:
        ap.error("--pipeline cannot be combined with --batch")
    if args.qc_report is not None and args.inspect is None and args.batch_folder is None:
        ap.error("--qc-report requires --batch-folder or --inspect")
    if args.rewrite_bioformats and args.doctor is None:
        ap.error("--rewrite-bioformats requires --doctor")
    if args.in_place and not args.rewrite_bioformats:
        ap.error("--in-place requires --doctor --rewrite-bioformats")
    if args.in_place and args.output is not None:
        ap.error("--in-place cannot be combined with --output")
    if args.convert is not None and args.output is None:
        ap.error("--convert requires -o/--output")
    if args.overwrite and args.convert is None:
        ap.error("--overwrite requires --convert")
    if (
        args.output is not None
        and args.to_python is None
        and not args.rewrite_bioformats
        and args.convert is None
    ):
        ap.error("--output requires --convert, --to-python, or --doctor --rewrite-bioformats")
    if args.level is not None and args.convert is None:
        ap.error("--level requires --convert")
    if args.scene is not None and args.all_scenes:
        ap.error("--scene cannot be combined with --all-scenes")
    if args.dir is not None and args.init_plugin is None:
        ap.error("--dir requires --init-plugin")
    if args.license is not None and args.init_plugin is None:
        ap.error("--license requires --init-plugin")
    if (
        args.trace or args.breakpoints or args.watch or args.trace_json is not None
    ) and args.batch is None:
        ap.error("--trace, --break, --watch, and --trace-json require --batch")
    if args.results_csv is not None and args.batch_folder is None and args.batch is None:
        ap.error("--results-csv requires --batch-folder or --batch")
    if args.batch_folder is None:
        orphaned_bf_only = [
            flag
            for flag, given in (
                ("--pattern", args.pattern is not None),
                ("--recursive", args.recursive),
                ("--out-dir", args.out_dir is not None),
                ("--virtual", args.virtual),
                ("--all-scenes", args.all_scenes),
                ("--fail-fast", args.fail_fast),
                ("--resume", args.resume),
                ("--workers", args.workers is not None),
                ("--limit", args.limit is not None),
                ("--max-tasks-per-child", args.max_tasks_per_child is not None),
                ("--progress", args.progress),
            )
            if given
        ]
        if orphaned_bf_only:
            ap.error(f"{', '.join(orphaned_bf_only)} requires --batch-folder")
        if args.convert is None:
            orphaned_bf_or_convert = [
                flag
                for flag, given in (
                    ("--scene", args.scene is not None),
                    ("--output-format", args.output_format is not None),
                    ("--pyramid-levels", args.pyramid_levels is not None),
                    ("--zarr-format", args.zarr_format is not None),
                    ("--downsample-mode", args.downsample_mode is not None),
                )
                if given
            ]
            if orphaned_bf_or_convert:
                ap.error(
                    f"{', '.join(orphaned_bf_or_convert)} requires --batch-folder or --convert"
                )
        if args.pipeline is None:
            if args.report is not None:
                ap.error("--report requires --batch-folder or --pipeline")
            if args.methods is not None:
                ap.error("--methods requires --batch-folder or --pipeline")
            if args.quarep_report is not None:
                ap.error("--quarep-report requires --batch-folder or --pipeline")
            if args.dry_run:
                ap.error("--dry-run requires --batch-folder or --pipeline")
    diagnostics = [
        flag
        for flag, given in (
            ("--info", args.info),
            ("--list-plugins", args.list_plugins),
            ("--list-steps", args.list_steps),
            ("--inspect", args.inspect is not None),
            ("--convert", args.convert is not None),
            ("--doctor", args.doctor is not None),
            ("--to-python", args.to_python is not None),
            ("--check-plugins", args.check_plugins),
            ("--init-plugin", args.init_plugin is not None),
            ("--cite", args.cite is not None),
        )
        if given
    ]
    executions = [
        flag
        for flag, given in (
            ("--batch", args.batch is not None),
            ("--batch-folder", args.batch_folder is not None),
            ("--pipeline", args.pipeline is not None),
            ("--macro", args.macro is not None),
            ("--eval", args.eval is not None),
            ("--run", args.run is not None),
        )
        if given
    ]
    if diagnostics and executions:
        ap.error(f"{diagnostics[0]} cannot be combined with {', '.join(executions)}")
    if args.files and (
        diagnostics
        or args.batch is not None
        or args.batch_folder is not None
        or args.pipeline is not None
    ):
        ap.error("positional FILE arguments cannot be combined with headless or diagnostic modes")
    if args.info:
        info = collect_info(
            ijpath=args.ijpath, theme_override=args.theme, no_prefs=args.no_prefs
        )
        print(json.dumps(info, indent=2) if args.json else format_info_text(info, brand=brand, prog=prog))
        return 0
    if args.list_plugins:
        plugins_info = collect_plugins(ijpath=args.ijpath)
        print(
            json.dumps(plugins_info, indent=2)
            if args.json
            else format_plugins_text(plugins_info, show_fijera_group=(prog == "fijera"))
        )
        return 0
    if args.list_steps:
        return _run_list_steps_cli(args)
    if args.convert is not None:
        return _run_convert_cli(args, prog=prog)
    if args.cite is not None:
        from pyfiji.ext.reproducibility import format_citation

        print(format_citation(style=args.cite))
        return 0
    if args.to_python is not None:
        from pyfiji.ext.scripting import macro_to_python

        src_path = pathlib.Path(args.to_python)
        if not src_path.is_file():
            print(f"{prog}: error: macro file not found: {src_path}", file=sys.stderr)
            return 1
        translated = macro_to_python(src_path.read_text(encoding="utf-8", errors="replace"))
        if args.output is not None:
            out_path = pathlib.Path(args.output)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(
                translated if translated.endswith("\n") else translated + "\n",
                encoding="utf-8",
                newline="\n",
            )
            if not args.quiet:
                print(out_path)
        else:
            print(translated, end="" if translated.endswith("\n") else "\n")
        return 0
    if args.check_plugins:
        from pyfiji.ext.plugin_scaffold import check_plugins, format_plugin_check_report

        plugin_report = check_plugins(ijpath=args.ijpath)
        print(
            json.dumps(plugin_report, indent=2)
            if args.json
            else format_plugin_check_report(plugin_report)
        )
        return 0 if plugin_report.get("ok", True) else 1
    if args.init_plugin is not None:
        from pyfiji.ext.plugin_scaffold import init_plugin

        try:
            created = init_plugin(
                args.init_plugin,
                parent_dir=args.dir,
                license=args.license if args.license is not None else "MIT",
            )
        except (OSError, ValueError) as exc:
            print(f"{prog}: error: {exc}", file=sys.stderr)
            return 1
        print(created)
        return 0
    if args.doctor is not None:
        # Display-free by construction: `pyfiji.ext.doctor` reads `executer.COMMANDS`
        # and the reader tables and imports no Qt, so `--doctor` answers from the same
        # bare wheel that `--batch` runs under.
        if args.rewrite_bioformats:
            return _run_rewrite_bioformats_cli(args, prog=prog)

        from pyfiji.ext import doctor as doctor_mod

        report = doctor_mod.check_macro_files(args.doctor, ijpath=args.ijpath)
        if report["errors"]:
            # Report unreadable paths on stderr (and structured JSON envelope if --json).
            for err in report["errors"]:
                print(f"{prog}: error: {err['error']}", file=sys.stderr)
            if args.json:
                first_msg = str(report["errors"][0]["error"])
                structured = [
                    {"kind": "FileNotFoundError", "message": str(e["error"]), "path": e.get("path")}
                    for e in report["errors"]
                ]
                print(
                    json.dumps(
                        {
                            "ok": False,
                            "exit_code": 1,
                            "error": first_msg,
                            "errors": structured,
                        },
                        indent=2,
                    )
                )
            return 1
        print(
            json.dumps(report, indent=2)
            if args.json
            else doctor_mod.format_doctor_text(report, prog=prog)
        )
        if args.strict and not report["ok"]:
            return 1
        return 0
    if args.inspect is not None:
        from pyfiji.ext import readers
        from pyfiji.ij1.shortfall import NotTranscribed

        try:
            meta = readers.inspect_metadata(args.inspect)
        except (ImportError, ValueError, OSError, NotTranscribed) as exc:
            return _emit_cli_error(
                prog, str(exc), json_output=bool(args.json), kind=type(exc).__name__
            )
        if args.qc_report is not None:
            imp = None
            try:
                from pyfiji import api
                from pyfiji.ext.reporting import export_qc_report

                readers.install()
                try:
                    imp = api.open_image(args.inspect, virtual=False)
                except (ImportError, NotTranscribed):
                    raise
                except Exception:
                    imp = None
                if imp is None and meta.get("format") in ("OME-ZARR", "ZARR"):
                    imp = readers.open_zarr(args.inspect, level=0)
                if imp is not None:
                    items = [(str(meta.get("name") or imp.title or args.inspect), imp)]
                else:
                    items = []
                export_qc_report(
                    items,
                    args.qc_report,
                    title=f"{brand} QC Report - {meta.get('name') or args.inspect}",
                    metadata=meta,
                )
            except (ImportError, ValueError, OSError, NotTranscribed) as exc:
                return _emit_cli_error(
                    prog, str(exc), json_output=bool(args.json), kind=type(exc).__name__
                )
            finally:
                if imp is not None:
                    try:
                        imp.close()
                    except Exception:
                        pass
        print(json.dumps(meta, indent=2) if args.json else format_inspect_text(meta))
        return 0
    if args.batch is not None and args.batch_folder is not None:
        ap.error("--batch-folder cannot be combined with --batch")
    if args.batch is not None and len(args.batch) > 2:
        ap.error("--batch takes SCRIPT [ARG] (at most 2 arguments)")
    if args.batch is not None and not args.batch and args.eval is None and args.run is None:
        ap.error("--batch requires SCRIPT, --eval, or --run")
    if (
        args.batch_folder is not None
        and args.macro is None
        and args.eval is None
        and args.run is None
        and args.pipeline is None
        and args.output_format is None
        and not args.dry_run
    ):
        ap.error("--batch-folder requires --macro, --eval, or --run (or --pipeline / --output-format / --dry-run)")
    if args.macro is not None and len(args.macro) > 2:
        ap.error("--macro takes SCRIPT [ARG] (at most 2 arguments)")

    # FIRST, before importing anything that reads a preference at import time —
    # `ij1/roi.py` and `ij1/toolbar.py` both do, which is the transcription of
    # ij1's static initialisers. `ImageJ.java:160` calls `Prefs.load` as the
    # opening statement of its constructor for the same reason, ahead of `Menus`
    # (`:162`) and `Toolbar` (`:168`). Get it wrong and `prefs.load` raises
    # `PrefsLoadedTooLate` rather than quietly serving defaults. ADR 0011.
    from pyfiji.ij1 import prefs

    # And `--ijpath` before `load`, which is where ij1 puts it: `-ijpath` is parsed in
    # `ImageJ.main` (`ImageJ.java:741-743`) and `Prefs.load` does not run until the
    # constructor (`:160`). It matters for a reason `prefs.set_home_dir` spells out —
    # not because a later assignment would lose, but because `load` searches the ImageJ
    # directory for `IJ_Prefs.txt` (`prefs.prefs_path`'s middle rung) and would search
    # the wrong one. Applied whether or not `--no-prefs` was passed: the flag says
    # where the install is, and skipping the preferences file does not change that.
    if args.ijpath:
        prefs.set_home_dir(args.ijpath)
    suppress_prefs_banner = bool(
        args.quiet
        or args.json
        or args.batch is not None
        or args.batch_folder is not None
        or args.pipeline is not None
    )
    if args.no_prefs:
        # **`--no-prefs` names `IJ_Prefs.txt`, and `IJ_Props.txt` is a different file.**
        # ij1 reads both inside one method (`Prefs.load`) and has no flag to skip either,
        # so the split is PyFiji's; what makes it the right split is that one file is the
        # user's settings and the other is the application's own menu data (ADR 0017).
        # Skipping the props file would empty the menu bar, which is not what a fidelity
        # review on a differently-configured machine is asking for.
        prefs.load_props()
    else:
        loaded = prefs.load()
        if loaded is not None and not suppress_prefs_banner:
            print(f"prefs: {loaded}", file=sys.stderr)
        props_from = prefs.properties_path()
        if not suppress_prefs_banner:
            print(f"props: {props_from or prefs.VENDORED_PROPS}", file=sys.stderr)

    with _bioimaging_suite_context(bool(args.with_bioimaging)):
        if args.batch is not None:
            try:
                bp_lines = _parse_breakpoints_arg(args.breakpoints)
                parsed_set = None
                if args.set:
                    from pyfiji.ext.pipeline import parse_cli_variables

                    parsed_set = parse_cli_variables(args.set)
            except ValueError as exc:
                return _emit_cli_error(
                    prog, str(exc), json_output=bool(args.json), kind=type(exc).__name__
                )
            return _run_batch(
                args.batch,
                eval_code=args.eval,
                run_cmd=args.run,
                strict=args.strict,
                quiet=args.quiet,
                json_output=args.json,
                results_csv_path=args.results_csv,
                script_params=parsed_set,
                trace=args.trace,
                breakpoints=bp_lines,
                watch=args.watch or None,
                trace_json_path=args.trace_json,
                prog=prog,
            )
        if args.batch_folder is not None:
            return _run_batch_folder(args, prog=prog)
        if args.pipeline is not None:
            return _run_pipeline_cli(args, prog=prog)

        # **Every headless exit is already taken above.** What is left is the interactive
        # desktop, and Qt is an extra (`pyproject.toml`'s `gui`), so a bare install reaching
        # this line is a user asking for a window from a wheel that has none. That is a
        # install-time fact with a one-line fix, not a bug, so it gets a named error and
        # exit 2 rather than a `ModuleNotFoundError` traceback from inside the import.
        try:
            from PySide6.QtWidgets import QApplication

            from pyfiji.ij1 import imagej
            from pyfiji.ui.main_window import MainWindow
        except ImportError as exc:
            if "PySide6" not in str(exc) and not str(getattr(exc, "name", "")).startswith("PySide6"):
                raise
            print(
                f'{prog}: error: desktop GUI requires Qt — install it with: '
                'pip install "fijera[gui]"',
                file=sys.stderr,
            )
            return 2

        app = QApplication(sys.argv[:1])
        if hasattr(app, "setApplicationName"):
            app.setApplicationName("Fijera")
        if hasattr(app, "setApplicationDisplayName"):
            app.setApplicationDisplayName("Fijera")
        if hasattr(app, "setDesktopFileName"):
            app.setDesktopFileName("fijera")
        if hasattr(app, "setWindowIcon"):
            from pyfiji.ui.app_icon import fijera_icon

            app.setWindowIcon(fijera_icon())
        # Before any window exists, so every widget is built under the chosen palette.
        from pyfiji.ui import theme

        theme_mode, _theme_source = theme.configured_theme_mode(
            cli_theme=args.theme, no_prefs=args.no_prefs, default=theme.DEFAULT_INTERACTIVE_MODE
        )
        theme.apply_theme(theme_mode, app, persist=False)
        from PySide6.QtCore import QTimer

        from pyfiji.ui import crash_log

        # Read the last run's native-fault file BEFORE `install` reopens it for this run.
        prev_fault = crash_log.consume_previous_fault()
        crash_log.install(app=app, show_dialog=True, enable_faulthandler=True)
        try:
            win = MainWindow()
            open_targets: list[str] = []
            if args.open:
                open_targets.append(args.open)
            open_targets.extend(args.files)

            opened_imps: list[Any] = []
            if open_targets:
                from pyfiji.ij1.opener import open_image

                for target in open_targets:
                    try:
                        imp_item = open_image(target)
                    except (OSError, ValueError) as exc:
                        for prev_imp in opened_imps:
                            try:
                                prev_imp.close()
                            except Exception:
                                pass
                        print(f"{prog}: error: {exc}", file=sys.stderr)
                        return 1
                    if imp_item is None:
                        for prev_imp in opened_imps:
                            try:
                                prev_imp.close()
                            except Exception:
                                pass
                        print(f"{prog}: error: could not open image: {target}", file=sys.stderr)
                        return 1
                    opened_imps.append(imp_item)

            # `ImageJ.java:764` — `ij.exitWhenQuitting = true`, the statement immediately after
            # `main:763` builds the frame itself. Here and not in `MainWindow.__init__` because that
            # is where ij1 puts it: a JVM that was handed an existing instance, or that embedded one,
            # quits without ending the process. This is the only assignment in the tree, which is
            # what keeps `File ▸ Quit` from ending a pytest run
            # ([#630](https://github.com/aseeber/PyFiji/issues/630)).
            imagej.exit_when_quitting = True
            win.move(60, 60)
            win.show()
            crash_log.set_parent(win)
            if prev_fault is not None:
                QTimer.singleShot(
                    0, lambda: crash_log.present_previous_fault(prev_fault[0], prev_fault[1], parent=win)
                )

            # ImageJ.java:247 — the startup line, written once the registry is populated.
            # Here rather than in the constructor for the same reason `prefs.load` is here:
            # it reports a count, and a constructor that reports state can report it early.
            # Whatever opens next overwrites it, exactly as in Fiji.
            win.show_startup_status()

            below = win.y() + win.frameGeometry().height() + 5
            for idx, opened_imp in enumerate(opened_imps):
                iw = win.open_image(opened_imp)
                iw.move(60 + idx * 30, below + idx * 30)
            if args.demo:
                from pyfiji.demo import make_test_image
                from pyfiji.ij1.image_plus import ImagePlus
                imp = ImagePlus.from_array("demo_cam0_green.tif", make_test_image())
                # `Opener`'s own rule for a freshly opened image, so the demo starts where
                # a real file would rather than at some other range.
                imp.reset_display_range()
                iw = win.open_image(imp)
                iw.move(60 if not opened_imps else 700, below)
                iw.canvas.roi = (60, 40, 300, 190)
                iw.canvas.update()
            if args.macro:
                from pyfiji.ij1 import macro

                prev_batch_mode = macro.batch_mode
                macro.batch_mode = True                                  # ImageJ.java:737-738
                try:
                    _run_macro_file(args.macro)
                finally:
                    macro.batch_mode = prev_batch_mode
            if args.eval is not None:
                _eval_macro(args.eval)
            if args.run is not None:
                from pyfiji.ij1 import executer

                executer.run(args.run)                                   # ImageJ.java:784-786

            return app.exec()
        finally:
            crash_log.uninstall()


if __name__ == "__main__":
    sys.exit(main())
