"""NOT A TRANSCRIPTION — plugin validation (`check_plugins`) and scaffold generator (`init_plugin`).

Cleanroom Layer-B helpers backing ``fijera --check-plugins`` and ``fijera --init-plugin``
without importing Qt or mutating ``executer.COMMANDS`` / ``menus``.
"""
from __future__ import annotations

import importlib
import importlib.metadata
import inspect
import keyword
import os
import pathlib
import sys
import types
from collections.abc import Callable, Iterable
from typing import Any

from pyfiji import plugins as dir_plugins
from pyfiji.ext import entry_points

_CHECK_DIR_PACKAGE = "pyfiji._plugins_check"
_CHECK_EP_PACKAGE = "pyfiji._ext_plugins_check"


def _resolve_plugins_dir(ijpath: str | os.PathLike[str] | None = None) -> pathlib.Path | None:
    """Resolve `<ijpath>/plugins` (or `<ijpath>` if named `plugins`) without mutating prefs."""
    base = pathlib.Path(ijpath) if ijpath is not None else pathlib.Path.cwd()
    candidate = base if base.name == "plugins" else base / "plugins"
    return candidate if candidate.is_dir() else None


def _split_label_shortcut(raw_label: str) -> str:
    """Strip an optional `[K]` trailing accelerator matching `entry_points` / `menus`."""
    if len(raw_label) >= 4 and raw_label.endswith("]") and raw_label[-3] == "[":
        ch = raw_label[-2]
        if ch.isalnum():
            return raw_label[:-3]
    return raw_label


def _is_valid_dotted_target(target: str) -> bool:
    parts = target.split(".")
    return bool(target) and all(bool(part) and part.isidentifier() for part in parts)


def _parse_config_line_strict(
    raw_line: str,
    *,
    default_submenu: str,
    lineno: int,
) -> tuple[dict[str, Any] | None, str | None]:
    """Parse one non-empty, non-comment `pyfiji.config` line.

    Returns ``(parsed_dict, error_message)``. Separators return
    ``({"separator": True, "menu": ...}, None)``.
    """
    s = raw_line.rstrip("\r").strip()
    if not s or s.startswith("#"):
        return None, None

    first_quote = s.find('"')
    if first_quote == -1:
        return None, f"line {lineno}: missing quoted command label in {s!r}"

    if s.startswith("Plugins>"):
        first_comma = s.find(",")
        if first_comma == -1 or first_comma <= 8 or first_comma > first_quote:
            return None, f"line {lineno}: malformed 'Plugins>' menu path in {s!r}"
        if s[first_comma + 1 : first_quote].strip():
            return None, f"line {lineno}: unexpected text between menu comma and label in {s!r}"
        menu_path = s[:first_comma].strip()
    elif first_quote == 0:
        menu_path = f"Plugins>{default_submenu}" if default_submenu else "Plugins"
    elif s.startswith("Plugins"):
        between = s[7:first_quote].strip()
        if between != ",":
            return None, f"line {lineno}: expected ',' after 'Plugins' before label in {s!r}"
        menu_path = f"Plugins>{default_submenu}" if default_submenu else "Plugins"
    else:
        prefix = s[:first_quote].strip()
        if not prefix.endswith(","):
            return None, f"line {lineno}: missing ',' after menu path in {s!r}"
        menu_path = prefix[:-1].strip()
        if not menu_path:
            return None, f"line {lineno}: empty menu path in {s!r}"
        if menu_path.startswith("Help>About"):
            menu_path = "Help>About Plugins"

    rest = s[first_quote:]
    close_quote = rest.find('"', 1)
    if close_quote == -1:
        return None, f"line {lineno}: unterminated quote in label {rest!r}"

    raw_label = rest[1:close_quote]
    after_quote = rest[close_quote + 1 :].strip()

    if raw_label == "-":
        if after_quote:
            return None, f"line {lineno}: unexpected trailing text after separator '-' in {s!r}"
        return {"separator": True, "menu": menu_path}, None

    label = _split_label_shortcut(raw_label)
    if not label.strip():
        return None, f"line {lineno}: empty command label in {s!r}"

    if not after_quote.startswith(","):
        return None, f"line {lineno}: missing ',' after command label {raw_label!r}"

    after_comma = after_quote[1:].strip()
    if not after_comma:
        return None, f"line {lineno}: missing target for command {label!r}"

    if '("' in after_comma and not after_comma.endswith('")'):
        return None, f"line {lineno}: unterminated argument string in {after_comma!r}"

    from pyfiji.ij1 import executer

    target, arg = executer.split_entry(after_comma)
    target = target.strip()
    if not _is_valid_dotted_target(target):
        return None, f"line {lineno}: invalid dotted target {target!r} for command {label!r}"

    return {
        "separator": False,
        "menu": menu_path,
        "label": label,
        "target": target,
        "arg": arg,
    }, None


def _is_invokable_plugin_target(obj: Any) -> bool:
    """Return True when `obj` satisfies the PlugIn, PlugInFilter, or callable contract."""
    if isinstance(obj, type):
        if hasattr(obj, "run") or hasattr(obj, "setup"):
            return True
        return callable(obj)
    if hasattr(obj, "run") or hasattr(obj, "setup"):
        return True
    return callable(obj)


def _purge_package_prefix(prefix: str) -> None:
    for key in [k for k in sys.modules if k == prefix or k.startswith(prefix + ".")]:
        del sys.modules[key]


def _resolve_dotted_target(
    target: str,
    *,
    package_root: str | None = None,
) -> tuple[bool, str | None]:
    """Resolve `module.attr` without launching GUI or leaving persistent test modules."""
    module_path, _, attr = target.rpartition(".")
    if package_root is not None:
        full_module = f"{package_root}.{module_path}" if module_path else package_root
    else:
        full_module = module_path

    if not full_module or not attr:
        return False, f"invalid target {target!r}: expected 'module.attribute'"

    try:
        mod = importlib.import_module(full_module)
    except Exception as exc:
        return False, f"could not import {full_module!r} for target {target!r}: {exc}"

    try:
        obj = getattr(mod, attr)
    except AttributeError as exc:
        return False, f"attribute {attr!r} not found on {full_module!r}: {exc}"

    if not _is_invokable_plugin_target(obj):
        return False, (
            f"target {target!r} resolved to {type(obj).__name__}, which has no "
            "'run'/'setup' method and is not callable"
        )
    return True, None


def _audit_config_text(
    text: str,
    *,
    default_submenu: str,
    package_root: str | None,
) -> tuple[list[dict[str, Any]], list[str], list[str]]:
    """Parse and validate all lines of a `pyfiji.config` payload."""
    commands: list[dict[str, Any]] = []
    errors: list[str] = []
    warnings: list[str] = []

    for lineno, raw_line in enumerate(text.split("\n"), start=1):
        parsed, parse_err = _parse_config_line_strict(
            raw_line,
            default_submenu=default_submenu,
            lineno=lineno,
        )
        if parse_err is not None:
            errors.append(parse_err)
            continue
        if parsed is None or parsed.get("separator"):
            continue

        ok, res_err = _resolve_dotted_target(parsed["target"], package_root=package_root)
        cmd_entry = {
            "label": parsed["label"],
            "menu": parsed["menu"],
            "target": parsed["target"],
            "arg": parsed["arg"],
            "ok": ok,
            "error": res_err,
        }
        commands.append(cmd_entry)
        if res_err is not None:
            errors.append(f"line {lineno} ({parsed['label']!r}): {res_err}")

    if not commands and not errors:
        warnings.append("pyfiji.config declares no commands")

    return commands, errors, warnings


def _audit_directory_plugins(
    ijpath: str | os.PathLike[str] | None,
) -> tuple[pathlib.Path | None, list[dict[str, Any]], list[str], list[str]]:
    """Audit all directory plugins under `<ijpath>/plugins` without mutating `menus`."""
    global_errors: list[str] = []
    global_warnings: list[str] = []

    if ijpath is not None and not pathlib.Path(ijpath).exists():
        global_warnings.append(f"ijpath does not exist: {ijpath}")

    plugins_dir = _resolve_plugins_dir(ijpath)
    if plugins_dir is None:
        return None, [], global_errors, global_warnings

    results: list[dict[str, Any]] = []

    top_config = plugins_dir / dir_plugins.CONFIG_NAME
    if top_config.is_file():
        msg = (
            f"Misplaced {dir_plugins.CONFIG_NAME} directly in {plugins_dir} "
            "declares nothing; place it inside a plugin subdirectory"
        )
        global_warnings.append(msg)

    try:
        entries = sorted(plugins_dir.iterdir(), key=lambda p: p.name)
    except OSError as exc:
        global_errors.append(f"Could not list plugins directory {plugins_dir}: {exc}")
        return plugins_dir, results, global_errors, global_warnings

    for entry in entries:
        if entry.name == dir_plugins.CONFIG_NAME or not entry.is_dir():
            continue
        config_path = entry / dir_plugins.CONFIG_NAME
        if not config_path.is_file():
            continue

        if "." in entry.name:
            err = (
                f"Directory plugin {entry.name!r} contains '.' in its name, "
                "which Python treats as a package boundary"
            )
            results.append(
                {
                    "name": entry.name,
                    "config": str(config_path),
                    "ok": False,
                    "commands": [],
                    "errors": [err],
                    "warnings": [],
                }
            )
            global_errors.append(f"directory {entry.name!r}: {err}")
            continue

        try:
            text = config_path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            err = f"Failed to read {config_path}: {exc}"
            results.append(
                {
                    "name": entry.name,
                    "config": str(config_path),
                    "ok": False,
                    "commands": [],
                    "errors": [err],
                    "warnings": [],
                }
            )
            global_errors.append(f"directory {entry.name!r}: {err}")
            continue

        pkg_root = types.ModuleType(_CHECK_DIR_PACKAGE)
        pkg_root.__package__ = _CHECK_DIR_PACKAGE
        pkg_root.__path__ = [str(plugins_dir)]
        sys.modules[_CHECK_DIR_PACKAGE] = pkg_root
        try:
            commands, plugin_errors, plugin_warnings = _audit_config_text(
                text,
                default_submenu=entry.name,
                package_root=f"{_CHECK_DIR_PACKAGE}.{entry.name}",
            )
        finally:
            _purge_package_prefix(_CHECK_DIR_PACKAGE)

        results.append(
            {
                "name": entry.name,
                "config": str(config_path),
                "ok": len(plugin_errors) == 0,
                "commands": commands,
                "errors": plugin_errors,
                "warnings": plugin_warnings,
            }
        )
        for err in plugin_errors:
            global_errors.append(f"directory {entry.name!r}: {err}")
        for warn in plugin_warnings:
            global_warnings.append(f"directory {entry.name!r}: {warn}")

    return plugins_dir, results, global_errors, global_warnings


def _discover_entry_points(entry_points_provider: Callable[..., Any] | Iterable[Any] | None) -> list[Any]:
    """Discover `fijera.plugins` and `pyfiji.plugins` entry points cleanly."""
    if entry_points_provider is None:
        return entry_points.discover()

    if callable(entry_points_provider):
        try:
            sig = inspect.signature(entry_points_provider)
            required = [
                p
                for p in sig.parameters.values()
                if p.kind
                in (
                    inspect.Parameter.POSITIONAL_ONLY,
                    inspect.Parameter.POSITIONAL_OR_KEYWORD,
                )
                and p.default is inspect.Parameter.empty
            ]
        except (TypeError, ValueError):
            required = []

        if len(required) == 0:
            try:
                items = list(entry_points_provider())
            except TypeError:
                items = []
                for group in entry_points.GROUPS:
                    items.extend(entry_points_provider(group))
        else:
            raw_items: list[Any] = []
            for group in entry_points.GROUPS:
                raw_items.extend(entry_points_provider(group))
            seen_ids: set[tuple[Any, ...]] = set()
            items = []
            for ep in raw_items:
                ep_group = getattr(ep, "group", None)
                key = (
                    (ep_group, str(getattr(ep, "name", "")), str(getattr(ep, "value", "")))
                    if ep_group is not None
                    else (id(ep),)
                )
                if key not in seen_ids:
                    seen_ids.add(key)
                    items.append(ep)
    else:
        items = list(entry_points_provider)

    return sorted(
        items,
        key=lambda ep: (
            str(getattr(ep, "name", "")),
            str(getattr(ep, "group", "")),
            str(getattr(ep, "value", "")),
        ),
    )


def _validate_descriptor(ep_name: str, desc: Any) -> tuple[dict[str, Any] | None, str | None]:
    """Validate one descriptor dict or `(menu, label, command[, arg])` tuple."""
    if isinstance(desc, dict):
        menu_path = str(desc.get("menu", desc.get("menu_path", "Plugins")))
        raw_label = desc.get("label")
        command = desc.get("command", desc.get("target"))
        arg = str(desc.get("arg", ""))
    elif entry_points._is_descriptor_tuple(desc):
        menu_path = str(desc[0])
        raw_label = desc[1]
        command = desc[2]
        arg = str(desc[3]) if len(desc) == 4 else ""
    else:
        return None, f"invalid descriptor {desc!r} (expected dict or 3/4-tuple)"

    if not isinstance(raw_label, str) or not raw_label.strip():
        return None, "descriptor missing non-empty string 'label'"

    label = _split_label_shortcut(raw_label)
    if label == "-":
        return {"separator": True, "menu": menu_path}, None
    if not label.strip():
        return None, "descriptor has empty command label"

    if command is None:
        return None, f"descriptor {label!r} missing 'command'"

    if isinstance(command, str):
        from pyfiji.ij1 import executer

        target, split_arg = executer.split_entry(command)
        target = target.strip()
        if split_arg and not arg:
            arg = split_arg
        ok, err = _resolve_dotted_target(target, package_root=None)
        return {
            "separator": False,
            "label": label,
            "menu": menu_path,
            "target": target,
            "arg": arg,
            "ok": ok,
            "error": err,
        }, err

    if not _is_invokable_plugin_target(command):
        err = f"descriptor {label!r} command {command!r} is not a PlugIn, PlugInFilter, or callable"
        return {
            "separator": False,
            "label": label,
            "menu": menu_path,
            "target": repr(command),
            "arg": arg,
            "ok": False,
            "error": err,
        }, err

    target_name = getattr(command, "__qualname__", getattr(command, "__name__", type(command).__name__))
    return {
        "separator": False,
        "label": label,
        "menu": menu_path,
        "target": str(target_name),
        "arg": arg,
        "ok": True,
        "error": None,
    }, None


def _audit_ep_payload(
    ep_name: str,
    payload: Any,
    *,
    _depth: int = 0,
) -> tuple[str, list[dict[str, Any]], list[str], list[str]]:
    """Validate an entry-point payload across all supported shapes without mutating `menus`."""
    if payload is None:
        return "error", [], ["entry point returned None"], []

    # Shape 3a: explicit `register_pyfiji_plugin` hook
    if ep_name == "register_pyfiji_plugin" and callable(payload):
        return "hook", [], [], []

    # Shape 3b: module or object exposing `register_pyfiji_plugin(menus)`
    if not isinstance(payload, (dict, list, tuple, str, bytes, os.PathLike)):
        hook = getattr(payload, "register_pyfiji_plugin", None)
        if callable(hook):
            return "hook", [], [], []

    # Shape 2a: PathLike -> directory or `pyfiji.config` file
    if isinstance(payload, os.PathLike):
        p = pathlib.Path(payload)
        return _audit_ep_path(ep_name, p)

    # Shape 2b: str -> path or `pyfiji.config` text
    if isinstance(payload, str):
        stripped = payload.strip()
        if stripped and "\n" not in stripped and "\r" not in stripped:
            candidate = pathlib.Path(stripped)
            if candidate.exists():
                return _audit_ep_path(ep_name, candidate)
        commands, errs, warns = _audit_config_text(
            payload,
            default_submenu=ep_name,
            package_root=None,
        )
        return "config", commands, errs, warns

    # Shape 1 (factory callable) or hook taking `(menus)`
    if callable(payload) and not entry_points._is_plugin_class_or_instance(payload):
        if entry_points._wants_menus_arg(payload):
            return "hook", [], [], []
        if _depth >= 3:
            return "error", [], ["entry point factory recursion exceeded depth 3"], []
        try:
            produced = payload()
        except Exception as exc:
            return "error", [], [f"factory raised {type(exc).__name__}: {exc}"], []
        return _audit_ep_payload(ep_name, produced, _depth=_depth + 1)

    # Direct PlugIn / PlugInFilter class or instance
    if entry_points._is_plugin_class_or_instance(payload):
        target_name = getattr(payload, "__qualname__", getattr(payload, "__name__", type(payload).__name__))
        return (
            "plugin_class",
            [
                {
                    "label": ep_name,
                    "menu": "Plugins",
                    "target": str(target_name),
                    "arg": "",
                    "ok": True,
                    "error": None,
                }
            ],
            [],
            [],
        )

    # Single descriptor dict or 3/4-tuple
    if isinstance(payload, dict) or entry_points._is_descriptor_tuple(payload):
        cmd, err = _validate_descriptor(ep_name, payload)
        cmds = [cmd] if cmd is not None and not cmd.get("separator") else []
        errs = [err] if err is not None else []
        return "descriptor", cmds, errs, []

    # Iterable of descriptors
    if isinstance(payload, Iterable) and not isinstance(payload, (bytes, bytearray)):
        desc_cmds: list[dict[str, Any]] = []
        desc_errs: list[str] = []
        for item in payload:
            cmd, err = _validate_descriptor(ep_name, item)
            if err is not None:
                desc_errs.append(err)
            if cmd is not None and not cmd.get("separator"):
                desc_cmds.append(cmd)
        warns = (
            ["entry point returned 0 command descriptors"]
            if not desc_cmds and not desc_errs
            else []
        )
        return "descriptors", desc_cmds, desc_errs, warns

    return (
        "error",
        [],
        [f"unsupported payload type {type(payload).__name__}"],
        [],
    )


def _audit_ep_path(
    ep_name: str,
    path: pathlib.Path,
) -> tuple[str, list[dict[str, Any]], list[str], list[str]]:
    if path.is_dir():
        config_file = path / dir_plugins.CONFIG_NAME
        plugin_dir = path
    elif path.is_file():
        config_file = path
        plugin_dir = path.parent
    else:
        return "error", [], [f"plugin path does not exist: {path}"], []

    if not config_file.is_file():
        return "error", [], [f"directory has no {dir_plugins.CONFIG_NAME}: {plugin_dir}"], []

    try:
        text = config_file.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return "error", [], [f"failed to read {config_file}: {exc}"], []

    safe = "".join(ch if (ch.isalnum() or ch == "_") else "_" for ch in ep_name) or "plugin"
    pkg_root_name = f"{_CHECK_EP_PACKAGE}.{safe}"
    root_mod = types.ModuleType(_CHECK_EP_PACKAGE)
    root_mod.__package__ = _CHECK_EP_PACKAGE
    root_mod.__path__ = []
    sub_mod = types.ModuleType(pkg_root_name)
    sub_mod.__package__ = pkg_root_name
    sub_mod.__path__ = [str(plugin_dir)]
    setattr(root_mod, safe, sub_mod)
    sys.modules[_CHECK_EP_PACKAGE] = root_mod
    sys.modules[pkg_root_name] = sub_mod
    try:
        commands, errs, warns = _audit_config_text(
            text,
            default_submenu=plugin_dir.name,
            package_root=pkg_root_name,
        )
    finally:
        _purge_package_prefix(_CHECK_EP_PACKAGE)
    return "config_path", commands, errs, warns


def _is_host_command(label: str) -> bool:
    """True if `label` is already registered by the host (not a plugin)."""
    from pyfiji.ij1 import executer

    entry = executer.COMMANDS.get(label)
    if entry is None:
        return False
    factory, _ = entry
    if label in entry_points._REGISTERED_LABELS:
        return False
    if isinstance(factory, dir_plugins.Declared):
        return False
    return True


def check_plugins(
    *,
    ijpath: str | os.PathLike[str] | None = None,
    entry_points_provider: Callable[..., Any] | Iterable[Any] | None = None,
) -> dict[str, Any]:
    """Audit discovered directory plugins (`pyfiji.config`) and `fijera.plugins`/`pyfiji.plugins` entry points.

    Checks `pyfiji.config` syntax, isolated module/attribute target resolution without
    launching Qt, entry-point loadability and payload validity, duplicate entry-point
    name collisions, duplicate command collisions across plugins, and host command shadowing.
    """
    plugins_dir, dir_results, errors, warnings = _audit_directory_plugins(ijpath)
    ep_results: list[dict[str, Any]] = []

    seen_commands: dict[str, str] = {}
    for d_item in dir_results:
        source_desc = f"directory plugin {d_item['name']!r}"
        for cmd in d_item["commands"]:
            label = cmd["label"]
            if label in seen_commands:
                msg = (
                    f"Command collision on {label!r}: declared by {source_desc} "
                    f"and {seen_commands[label]}"
                )
                d_item["errors"].append(msg)
                d_item["ok"] = False
                cmd["ok"] = False
                cmd["error"] = msg
                errors.append(msg)
            else:
                seen_commands[label] = source_desc
                if _is_host_command(label):
                    msg = (
                        f"Command collision on {label!r}: {source_desc} shadows "
                        "an existing host command"
                    )
                    d_item["errors"].append(msg)
                    d_item["ok"] = False
                    cmd["ok"] = False
                    cmd["error"] = msg
                    errors.append(msg)

    seen_ep_names: dict[str, str] = {}
    for ep in _discover_entry_points(entry_points_provider):
        ep_name = str(getattr(ep, "name", "") or "")
        ep_group = str(getattr(ep, "group", entry_points.GROUP) or entry_points.GROUP)
        ep_value = str(getattr(ep, "value", "") or "")
        source_desc = f"entry point {ep_name!r} ({ep_group})"

        ep_errors: list[str] = []
        ep_warnings: list[str] = []
        ep_commands: list[dict[str, Any]] = []
        ep_kind = "error"

        if not ep_name:
            ep_errors.append("entry point has empty name")
        elif ep_name in seen_ep_names:
            ep_errors.append(
                f"Duplicate entry-point name {ep_name!r} ({ep_group}) collides with {seen_ep_names[ep_name]}"
            )
        else:
            seen_ep_names[ep_name] = f"{ep_group} ({ep_value})" if ep_value else ep_group

        try:
            payload = ep.load()
        except Exception as exc:
            ep_errors.append(f"failed to load: {type(exc).__name__}: {exc}")
        else:
            ep_kind, ep_commands, payload_errs, payload_warns = _audit_ep_payload(
                ep_name or "plugin",
                payload,
            )
            ep_errors.extend(payload_errs)
            ep_warnings.extend(payload_warns)

        for cmd in ep_commands:
            label = cmd["label"]
            if label in seen_commands:
                msg = (
                    f"Command collision on {label!r}: declared by {source_desc} "
                    f"and {seen_commands[label]}"
                )
                ep_errors.append(msg)
                cmd["ok"] = False
                cmd["error"] = msg
            else:
                seen_commands[label] = source_desc
                if _is_host_command(label):
                    msg = (
                        f"Command collision on {label!r}: {source_desc} shadows "
                        "an existing host command"
                    )
                    ep_errors.append(msg)
                    cmd["ok"] = False
                    cmd["error"] = msg

        ep_ok = len(ep_errors) == 0
        ep_results.append(
            {
                "name": ep_name,
                "group": ep_group,
                "value": ep_value,
                "ok": ep_ok,
                "kind": ep_kind,
                "commands": ep_commands,
                "errors": ep_errors,
                "warnings": ep_warnings,
            }
        )
        for err in ep_errors:
            errors.append(f"{source_desc}: {err}")
        for warn in ep_warnings:
            warnings.append(f"{source_desc}: {warn}")

    return {
        "ok": len(errors) == 0,
        "ijpath": str(ijpath) if ijpath is not None else None,
        "plugins_dir": str(plugins_dir) if plugins_dir is not None else None,
        "directory_plugins": dir_results,
        "entry_points": ep_results,
        "errors": errors,
        "warnings": warnings,
    }


def format_plugin_check_report(report: dict[str, Any]) -> str:
    """Format a `check_plugins()` dictionary as a human-readable OK/WARN/ERROR report."""
    ok = bool(report.get("ok"))
    errors: list[str] = list(report.get("errors") or [])
    warnings: list[str] = list(report.get("warnings") or [])
    status = "ERROR" if not ok else ("WARN" if warnings else "OK")

    plugins_dir = report.get("plugins_dir")
    lines = [
        f"Status: {status}",
        f"Plugins directory: {plugins_dir if plugins_dir is not None else '(none)'}",
        "Directory plugins (pyfiji.config):",
    ]
    dir_plugins_list = list(report.get("directory_plugins") or [])
    if dir_plugins_list:
        for item in dir_plugins_list:
            tag = "OK" if item.get("ok") else "ERROR"
            if tag == "OK" and item.get("warnings"):
                tag = "WARN"
            cmds = item.get("commands") or []
            lines.append(f"  [{tag}] {item.get('name')} ({len(cmds)} command(s))")
            for err in item.get("errors") or []:
                lines.append(f"    ERROR: {err}")
            for warn in item.get("warnings") or []:
                lines.append(f"    WARN: {warn}")
    else:
        lines.append("  (none)")

    lines.append("Entry-point plugins (fijera.plugins / pyfiji.plugins):")
    ep_list = list(report.get("entry_points") or [])
    if ep_list:
        for item in ep_list:
            tag = "OK" if item.get("ok") else "ERROR"
            if tag == "OK" and item.get("warnings"):
                tag = "WARN"
            val = f" = {item['value']}" if item.get("value") else ""
            lines.append(f"  [{tag}] {item.get('name')} [{item.get('group')}]{val}")
            for err in item.get("errors") or []:
                lines.append(f"    ERROR: {err}")
            for warn in item.get("warnings") or []:
                lines.append(f"    WARN: {warn}")
    else:
        lines.append("  (none)")

    if warnings:
        lines.append(f"Warnings ({len(warnings)}):")
        for warn in warnings:
            lines.append(f"  WARN: {warn}")
    if errors:
        lines.append(f"Errors ({len(errors)}):")
        for err in errors:
            lines.append(f"  ERROR: {err}")

    return "\n".join(lines)


def _to_title_parts(name: str) -> tuple[str, str]:
    """Return `(Title Words, PascalCaseClass)` from an identifier `name`."""
    parts = [p for p in name.split("_") if p]
    if not parts:
        return name, "PluginCommand"
    title = " ".join(p.capitalize() for p in parts)
    cls_name = "".join(p.capitalize() for p in parts) + "Plugin"
    return title, cls_name


_MIT_LICENSE_TEMPLATE = (
    "MIT License\n"
    "\n"
    "Copyright (c) {title} contributors\n"
    "\n"
    "Permission is hereby granted, free of charge, to any person obtaining a copy\n"
    "of this software and associated documentation files (the \"Software\"), to deal\n"
    "in the Software without restriction, including without limitation the rights\n"
    "to use, copy, modify, merge, publish, distribute, sublicense, and/or sell\n"
    "copies of the Software, and to permit persons to whom the Software is\n"
    "furnished to do so, subject to the following conditions:\n"
    "\n"
    "The above copyright notice and this permission notice shall be included in all\n"
    "copies or substantial portions of the Software.\n"
    "\n"
    "THE SOFTWARE IS PROVIDED \"AS IS\", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR\n"
    "IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,\n"
    "FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE\n"
    "AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER\n"
    "LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,\n"
    "OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE\n"
    "SOFTWARE.\n"
)


def init_plugin(
    name: str,
    *,
    parent_dir: str | os.PathLike[str] | None = None,
    license: str = "MIT",
) -> pathlib.Path:
    """Scaffold a cleanroom, pip-installable & directory-discoverable Fijera plugin.

    Validates that `name` is a non-keyword Python identifier and that
    `<parent_dir>/<name>` does not exist (or is an empty directory). Writes all
    files with UTF-8 encoding and LF (`\\n`) line endings, using PEP 639 license
    metadata (`setuptools>=77.0.3`) and a matching `LICENSE` file.
    """
    raw_name: Any = name
    if not isinstance(raw_name, str) or not raw_name.isidentifier() or keyword.iskeyword(raw_name):
        raise ValueError(
            f"Invalid plugin name {name!r}: must be a valid non-keyword Python identifier"
        )
    raw_lic: Any = license
    if not isinstance(raw_lic, str) or not raw_lic.strip() or any(
        ch in raw_lic for ch in ('"', "\n", "\r", "\x00")
    ):
        raise ValueError(
            f"Invalid license expression {license!r}: must be a non-empty SPDX string"
        )
    license_expr = raw_lic.strip()

    base = pathlib.Path(parent_dir) if parent_dir is not None else pathlib.Path.cwd()
    target_dir = base / name
    if target_dir.exists():
        if not target_dir.is_dir():
            raise FileExistsError(f"Target path already exists and is not a directory: {target_dir}")
        if any(target_dir.iterdir()):
            raise FileExistsError(
                f"Target plugin directory already exists and is not empty: {target_dir}"
            )

    pkg_dir = target_dir / name
    tests_dir = target_dir / "tests"
    pkg_dir.mkdir(parents=True, exist_ok=True)
    tests_dir.mkdir(parents=True, exist_ok=True)

    title, cls_name = _to_title_parts(name)
    kebab = name.replace("_", "-")
    dist_name = kebab if kebab.startswith(("fijera-", "pyfiji-")) else f"fijera-{kebab}"
    command_label = f"{title}..."
    menu_path = f"Plugins>{title}"

    pyproject_text = (
        "[build-system]\n"
        'requires = ["setuptools>=77.0.3"]\n'
        'build-backend = "setuptools.build_meta"\n'
        "\n"
        "[project]\n"
        f'name = "{dist_name}"\n'
        'version = "0.1.0"\n'
        f'description = "Fijera plugin: {title}"\n'
        'readme = "README.md"\n'
        'requires-python = ">=3.10"\n'
        f'license = "{license_expr}"\n'
        'license-files = ["LICENSE"]\n'
        'dependencies = ["numpy>=1.24"]\n'
        "\n"
        '[project.entry-points."fijera.plugins"]\n'
        f'{name} = "{name}:get_plugins"\n'
        "\n"
        "[tool.setuptools]\n"
        f'packages = ["{name}"]\n'
    )

    init_text = (
        f'"""NOT A TRANSCRIPTION — cleanroom {title} plugin for Fijera."""\n'
        "from __future__ import annotations\n"
        "\n"
        "import numpy as np\n"
        "from fijera import api\n"
        "\n"
        f'MENU_PATH = "{menu_path}"\n'
        f'COMMAND_LABEL = "{command_label}"\n'
        "\n"
        "\n"
        f"class {cls_name}:\n"
        f'    """Cleanroom Fijera PlugIn for {title}."""\n'
        "\n"
        '    def run(self, arg: str = "") -> None:\n'
        "        imp = api.active_image()\n"
        "        if imp is None:\n"
        "            arr = np.zeros((16, 16), dtype=np.float32)\n"
        '            imp = api.from_numpy(arr, title="sample.tif", show=True)\n'
        "        data = np.asarray(api.to_numpy(imp), dtype=np.float64)\n"
        "        row = {\n"
        '            "Label": imp.title,\n'
        '            "Mean": float(np.mean(data)),\n'
        '            "StdDev": float(np.std(data)),\n'
        '            "Min": float(np.min(data)),\n'
        '            "Max": float(np.max(data)),\n'
        "        }\n"
        '        api.dicts_to_results([row], title="Results", show=True)\n'
        "\n"
        "\n"
        "def get_plugins() -> list[dict[str, object]]:\n"
        f'    """Return `fijera.plugins` entry-point descriptors for `{name}`."""\n'
        "    return [\n"
        "        {\n"
        '            "menu": MENU_PATH,\n'
        '            "label": COMMAND_LABEL,\n'
        f'            "command": {cls_name},\n'
        '            "arg": "",\n'
        "        }\n"
        "    ]\n"
    )

    config_text = (
        f"# {title} — {license_expr}\n"
        f'{menu_path}, "{command_label}", {name}.{cls_name}\n'
    )

    if license_expr == "MIT":
        license_text = _MIT_LICENSE_TEMPLATE.format(title=title)
    else:
        license_text = (
            f"SPDX-License-Identifier: {license_expr}\n"
            "\n"
            f"Replace this placeholder with the full {license_expr} license text for {title}.\n"
        )

    readme_text = (
        f"# {title} (`{name}`)\n"
        "\n"
        "Fijera plugin package supporting both `pip install -e .` (`fijera.plugins` entry point)\n"
        "and `<ijpath>/plugins/` directory discovery (`pyfiji.config`).\n"
        "\n"
        "## Development\n"
        "\n"
        "```bash\n"
        "pip install -e .\n"
        "fijera --check-plugins\n"
        "pytest\n"
        "```\n"
    )

    test_text = (
        f'"""Headless unit tests for the `{name}` Fijera plugin."""\n'
        "from __future__ import annotations\n"
        "\n"
        "import pathlib\n"
        "import sys\n"
        "\n"
        "import numpy as np\n"
        "\n"
        "_PLUGIN_ROOT = str(pathlib.Path(__file__).resolve().parent.parent)\n"
        "if _PLUGIN_ROOT not in sys.path:\n"
        "    sys.path.insert(0, _PLUGIN_ROOT)\n"
        "\n"
        f"from {name} import COMMAND_LABEL, {cls_name}, get_plugins\n"
        "from fijera import api\n"
        "\n"
        "\n"
        f"def test_{name}_descriptor_and_headless_run() -> None:\n"
        "    descs = get_plugins()\n"
        "    assert len(descs) == 1\n"
        '    assert descs[0]["label"] == COMMAND_LABEL\n'
        f'    assert descs[0]["command"] is {cls_name}\n'
        "\n"
        "    arr = np.arange(16, dtype=np.float32).reshape(4, 4)\n"
        '    api.from_numpy(arr, title="plugin_test.tif", show=True)\n'
        f"    {cls_name}().run()\n"
        "    rows = api.results_to_dicts()\n"
        "    assert len(rows) >= 1\n"
        '    assert abs(rows[-1]["Mean"] - 7.5) < 1e-6\n'
        '    assert "PySide6" not in sys.modules\n'
    )

    files_to_write = {
        target_dir / "pyproject.toml": pyproject_text,
        target_dir / "LICENSE": license_text,
        pkg_dir / "__init__.py": init_text,
        target_dir / "pyfiji.config": config_text,
        target_dir / "README.md": readme_text,
        tests_dir / f"test_{name}.py": test_text,
    }
    for path, content in files_to_write.items():
        path.write_text(content, encoding="utf-8", newline="\n")

    return target_dir
