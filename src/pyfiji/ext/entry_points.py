"""NOT A TRANSCRIPTION — pip-discoverable `entry_points(group="pyfiji.plugins")` plugin loader.

Implements the Layer-B plugin discovery contract from
[ADR 0023](../../../docs/adr/0023-layer-b-extensions.md). Third-party Python packages
installed via `pip` can register PyFiji GUI menu rows and macro-callable commands by
declaring entry points in the `"pyfiji.plugins"` group, without copying files into
`<imagej dir>/plugins/`.

Supported entry-point payload shapes:
  1. Descriptor dict, tuple `(menu, label, command[, arg])`, list/iterable of descriptors,
     or a zero-argument callable returning any of the above.
  2. A `pyfiji.config` text string or plugin directory `Path`/`os.PathLike` (reusing
     `pyfiji.plugins` / `Menus.installJarPlugin` line parsing and menu routing semantics).
  3. A `register_pyfiji_plugin(menus)` hook — either an entry point named
     `"register_pyfiji_plugin"` or a loaded module/object exposing a callable
     `register_pyfiji_plugin(menus)` attribute.

On a bare install with no third-party entry points installed, `install(menus)` adds zero
menu rows and registers zero commands (`invented == 0`).
"""
from __future__ import annotations

import importlib
import importlib.metadata
import inspect
import os
import pathlib
import sys
import types
from collections.abc import Iterable
from typing import Any

#: Config filename for directory-based entry-point plugins (matches `pyfiji.plugins.CONFIG_NAME`).
_CONFIG_NAME = "pyfiji.config"


def _ij_log(message: str) -> None:
    """Log a plugin diagnostic via `IJ.log` without importing `ij1` at module load time."""
    from pyfiji.ij1.ij import IJ

    IJ.log(message)

#: `importlib.metadata.entry_points` group names for Fijera / PyFiji Layer-B plugins.
GROUP = "pyfiji.plugins"
FIJERA_GROUP = "fijera.plugins"
GROUPS = (FIJERA_GROUP, GROUP)

#: Command-table entry prefix written into `menus.get_commands()` for Layer-B rows.
ENTRY_PREFIX = "ext:"

#: Private namespace package root for directory-based entry-point plugins.
PACKAGE = "pyfiji._ext_plugins"

#: Labels registered by this module (distinguishes idempotent re-installs from host
#: command collisions where first writer wins).
_REGISTERED_LABELS: set[str] = set()

#: `(hook_key, menu_bar_id)` pairs already executed so `register_pyfiji_plugin` hooks
#: stay idempotent across repeated `install()` calls on the same menu bar.
_HOOKS_RUN: set[tuple[str, int | None]] = set()


def discover(entry_points_provider=None) -> list:
    """Return discovered entry-point objects for `GROUP` in deterministic order.

    `entry_points_provider` allows tests to inject fake entry points without touching
    `site-packages`: it may be an iterable of entry-point-like objects (each with `.name`
    and `.load()`) or a callable accepting `(group,)` or `()`.
    """
    if entry_points_provider is not None:
        if callable(entry_points_provider):
            try:
                eps = entry_points_provider(GROUP)
            except TypeError:
                eps = entry_points_provider()
        else:
            eps = entry_points_provider
        items = list(eps)
    else:
        raw = importlib.metadata.entry_points()
        items = []
        seen: set[tuple[object, str, str]] = set()
        for group in GROUPS:
            if hasattr(raw, "select"):
                group_eps = list(raw.select(group=group))
            elif isinstance(raw, dict):
                group_eps = list(raw.get(group, ()))
            else:
                group_eps = [ep for ep in raw if getattr(ep, "group", None) == group]
            for ep in group_eps:
                key = (
                    getattr(ep, "group", group),
                    str(getattr(ep, "name", "")),
                    str(getattr(ep, "value", "")),
                )
                if key not in seen:
                    seen.add(key)
                    items.append(ep)
    return sorted(items, key=lambda ep: (str(getattr(ep, "name", "")),
                                         str(getattr(ep, "value", ""))))


def install(menus=None, *, entry_points_provider=None) -> list[str]:
    """Discover and install all `pyfiji.plugins` entry points.

    When `menus is None`, commands are registered into `executer.COMMANDS` headlessly
    (without importing Qt or touching the menu tree). When `menus` is provided, menu rows
    are also added via `menus.add_plug_in_item` (creating missing submenus on demand).

    Returns the list of command labels installed during this call.
    """
    installed: list[str] = []
    for ep in discover(entry_points_provider=entry_points_provider):
        ep_name = str(getattr(ep, "name", "plugin"))
        try:
            payload = ep.load()
        except Exception as exc:
            _ij_log(f"<<Fijera: entry point {ep_name!r} failed to load: {exc}>>")
            continue
        try:
            installed.extend(_install_payload(ep_name, payload, menus))
        except Exception as exc:
            _ij_log(f"<<Fijera: entry point {ep_name!r} failed to install: {exc}>>")
    return installed


def _menu_bar_key(menus) -> int | None:
    if menus is None:
        return None
    try:
        return id(menus.menu_bar())
    except Exception:
        return id(menus)


def _install_payload(ep_name: str, payload, menus) -> list[str]:
    """Dispatch one loaded entry-point payload across the three supported shapes."""
    if payload is None:
        return []

    # Shape 3a: entry point explicitly named `register_pyfiji_plugin`
    if ep_name == "register_pyfiji_plugin" and callable(payload):
        return _run_register_hook(ep_name, payload, menus)

    # Shape 3b: module or object exposing `register_pyfiji_plugin(menus)`
    if not isinstance(payload, (dict, list, tuple, str, bytes, os.PathLike)):
        hook = getattr(payload, "register_pyfiji_plugin", None)
        if callable(hook):
            return _run_register_hook(f"{ep_name}.register_pyfiji_plugin", hook, menus)

    # Shape 2: directory path or `pyfiji.config` file path
    if isinstance(payload, os.PathLike):
        return _install_path(ep_name, pathlib.Path(payload), menus)

    # Shape 2: `pyfiji.config` text string (or filesystem path string)
    if isinstance(payload, str):
        return _install_string_or_path(ep_name, payload, menus)

    # Shape 1 (callable factory): zero-arg descriptor provider or 1-arg register hook
    if callable(payload) and not _is_plugin_class_or_instance(payload):
        if _wants_menus_arg(payload):
            return _run_register_hook(ep_name, payload, menus)
        return _install_payload(ep_name, payload(), menus)

    # Direct PlugIn / PlugInFilter class or instance
    if _is_plugin_class_or_instance(payload):
        return _install_descriptor(
            ep_name,
            {"menu": "Plugins", "label": ep_name, "command": payload, "arg": ""},
            menus,
        )

    # Shape 1: single descriptor dict
    if isinstance(payload, dict):
        return _install_descriptor(ep_name, payload, menus)

    # Shape 1: single descriptor tuple (menu, label, command[, arg])
    if _is_descriptor_tuple(payload):
        return _install_descriptor(ep_name, payload, menus)

    # Shape 1: iterable of descriptors
    if isinstance(payload, Iterable):
        installed: list[str] = []
        for item in payload:
            installed.extend(_install_descriptor(ep_name, item, menus))
        return installed

    _ij_log(f"<<Fijera: entry point {ep_name!r} returned unsupported payload {type(payload).__name__}>>")
    return []


def _run_register_hook(hook_key: str, hook, menus) -> list[str]:
    token = (hook_key, _menu_bar_key(menus))
    if token in _HOOKS_RUN:
        return []
    _HOOKS_RUN.add(token)
    result = hook(menus)
    if result is None:
        return []
    if isinstance(result, str):
        return [result]
    if isinstance(result, dict) or _is_descriptor_tuple(result):
        return _install_descriptor(hook_key, result, menus)
    if isinstance(result, Iterable):
        installed: list[str] = []
        for item in result:
            if isinstance(item, str):
                installed.append(item)
            else:
                installed.extend(_install_descriptor(hook_key, item, menus))
        return installed
    return []


def _wants_menus_arg(fn) -> bool:
    """True when `fn` requires one positional argument (a `register(menus)` hook)."""
    try:
        sig = inspect.signature(fn)
    except (TypeError, ValueError):
        return False
    required = [
        p for p in sig.parameters.values()
        if p.kind in (inspect.Parameter.POSITIONAL_ONLY,
                      inspect.Parameter.POSITIONAL_OR_KEYWORD)
        and p.default is inspect.Parameter.empty
    ]
    return len(required) == 1


def _is_plugin_class_or_instance(obj) -> bool:
    """True for an ImageJ-style PlugIn/PlugInFilter class or instance."""
    if isinstance(obj, type):
        return hasattr(obj, "run") or hasattr(obj, "setup")
    if not inspect.isfunction(obj) and not inspect.ismethod(obj) and not inspect.ismodule(obj):
        return hasattr(obj, "run") or hasattr(obj, "setup")
    return False


def _is_descriptor_tuple(obj) -> bool:
    return (
        isinstance(obj, tuple)
        and len(obj) in (3, 4)
        and isinstance(obj[0], str)
        and isinstance(obj[1], str)
    )


def _install_string_or_path(ep_name: str, text: str, menus) -> list[str]:
    stripped = text.strip()
    if stripped and "\n" not in stripped and "\r" not in stripped:
        candidate = pathlib.Path(stripped)
        if candidate.is_dir() or candidate.is_file():
            return _install_path(ep_name, candidate, menus)
    return _install_config_text(ep_name, text, menus, plugin_dir=None)


def _install_path(ep_name: str, path: pathlib.Path, menus) -> list[str]:
    if path.is_dir():
        config_file = path / _CONFIG_NAME
        plugin_dir = path
    elif path.is_file():
        config_file = path
        plugin_dir = path.parent
    else:
        _ij_log(f"<<Fijera: entry point {ep_name!r} path does not exist: {path}>>")
        return []
    if not config_file.is_file():
        _ij_log(f"<<Fijera: entry point {ep_name!r} directory has no {_CONFIG_NAME}: {plugin_dir}>>")
        return []
    text = config_file.read_text(encoding="utf-8", errors="replace")
    return _install_config_text(ep_name, text, menus, plugin_dir=plugin_dir)


def _install_config_text(ep_name: str, text: str, menus, plugin_dir: pathlib.Path | None) -> list[str]:
    """Parse `pyfiji.config`-formatted text using `plugins.py` / `Menus.installJarPlugin` rules."""
    pkg_name = _ensure_dir_package(ep_name, plugin_dir) if plugin_dir is not None else None
    default_sub = plugin_dir.name if plugin_dir is not None else ep_name
    installed: list[str] = []
    for raw_line in text.split("\n"):
        line = raw_line.rstrip("\r").strip()
        if len(line) < 3 or line.startswith("#"):
            continue
        parsed = _parse_config_line(line, default_sub)
        if parsed is None:
            continue
        menu_path, label, token, shift, target, arg = parsed
        if label == "-":
            if menus is not None:
                menu = _resolve_menu(menus, menu_path, default_sub)
                if menu is not None:
                    menus.add_separator(menu)
            continue
        factory = _DeferredTarget(target, pkg_name=pkg_name)
        added = _register_row(
            ep_name=ep_name,
            menus=menus,
            menu_path=menu_path,
            default_sub=default_sub,
            label=label,
            factory=factory,
            arg=arg,
            token=token,
            shift=shift,
        )
        if added:
            installed.append(label)
    return installed


def _parse_config_line(line: str, default_sub: str):
    """Parse one `pyfiji.config` line into `(menu_path, label, token, shift, target, arg)`."""
    first_quote = line.find('"')
    if first_quote == -1:
        return None
    menu_prefix = line[:first_quote].strip()
    if menu_prefix.endswith(","):
        menu_prefix = menu_prefix[:-1].strip()
    if menu_prefix.startswith("Plugins>"):
        sub = menu_prefix[8:].strip()
        menu_path = f"Plugins>{sub}" if sub else ""
    elif not menu_prefix or menu_prefix == "Plugins":
        menu_path = f"Plugins>{default_sub}" if default_sub else "Plugins"
    else:
        menu_path = menu_prefix

    rest = line[first_quote:]
    # Parse `"Label[K]", target("arg")` using the same grammar as `menus.parse_plugin_item`
    end_quote = rest.find('"', 1)
    if end_quote == -1:
        return None
    raw_label = rest[1:end_quote]
    after = rest[end_quote + 1:].strip()
    if after.startswith(","):
        after = after[1:].strip()
    label, token, shift = _split_label_shortcut(raw_label)
    if label == "-":
        return menu_path, "-", "", False, "", ""
    if not after:
        return None
    from pyfiji.ij1 import executer

    target, arg = executer.split_entry(after)
    return menu_path, label, token, shift, target.strip(), arg


def _split_label_shortcut(raw_label: str) -> tuple[str, str, bool]:
    """Extract optional `[K]` accelerator from a menu label, matching ij1's `Menus`."""
    label = raw_label
    token = ""
    shift = False
    if len(raw_label) >= 4 and raw_label.endswith("]") and raw_label[-3] == "[":
        ch = raw_label[-2]
        if ch.isalnum():
            label = raw_label[:-3]
            shift = ch.isupper()
            token = ch
    return label, token, shift


def _install_descriptor(ep_name: str, desc, menus) -> list[str]:
    if isinstance(desc, dict):
        menu_path = str(desc.get("menu", desc.get("menu_path", "Plugins")))
        raw_label = desc.get("label")
        command = desc.get("command", desc.get("target"))
        arg = str(desc.get("arg", ""))
        shortcut = desc.get("shortcut")
    elif _is_descriptor_tuple(desc):
        menu_path = str(desc[0])
        raw_label = desc[1]
        command = desc[2]
        arg = str(desc[3]) if len(desc) == 4 else ""
        shortcut = None
    else:
        _ij_log(f"<<Fijera: entry point {ep_name!r} has invalid descriptor {desc!r}>>")
        return []

    if not isinstance(raw_label, str) or not raw_label:
        _ij_log(f"<<Fijera: entry point {ep_name!r} descriptor missing label>>")
        return []

    label, token, shift = _split_label_shortcut(raw_label)
    if isinstance(shortcut, str) and len(shortcut) == 1 and shortcut.isalnum():
        shift = shortcut.isupper()
        token = shortcut

    if label == "-":
        if menus is not None:
            menu = _resolve_menu(menus, menu_path, ep_name)
            if menu is not None:
                menus.add_separator(menu)
        return []

    if command is None:
        _ij_log(f"<<Fijera: entry point {ep_name!r} descriptor {label!r} missing command>>")
        return []

    factory: Any
    if isinstance(command, str):
        from pyfiji.ij1 import executer

        target, split_arg = executer.split_entry(command)
        if split_arg and not arg:
            arg = split_arg
        factory = _DeferredTarget(target.strip(), pkg_name=None)
    else:
        factory = EntryPointCommand(command)

    added = _register_row(
        ep_name=ep_name,
        menus=menus,
        menu_path=menu_path,
        default_sub=ep_name,
        label=label,
        factory=factory,
        arg=arg,
        token=token,
        shift=shift,
    )
    return [label] if added else []


def _resolve_menu(menus, menu_path: str, default_sub: str):
    """Resolve or create a menu path using `plugins.py` / `Menus.installJarPlugin` rules."""
    path = (menu_path or "").strip()
    if path.startswith("Plugins>"):
        sub = path[8:].strip()
        return menus.get_plugins_submenu(sub) if sub else menus.find_menu("Plugins")
    if not path or path == "Plugins":
        return menus.find_menu("Plugins")
    if path.startswith("Help>About"):
        path = "Help>About Plugins"
    return menus.get_menu(path)


def _register_row(*, ep_name: str, menus, menu_path: str, default_sub: str,
                  label: str, factory, arg: str, token: str, shift: bool) -> bool:
    """Install one row onto `menus` (when provided) and into `executer.COMMANDS`."""
    from pyfiji.ij1 import executer

    # Host commands always win (first writer wins).
    if label in executer.COMMANDS and label not in _REGISTERED_LABELS:
        _ij_log(f"<<Fijera: entry point {ep_name!r} declares {label!r}, which is already "
                f"a command — the first claimant keeps it, so this row is not added>>")
        return False

    if menus is not None:
        if label in menus.get_commands():
            if label in _REGISTERED_LABELS:
                return False
            _ij_log(f"<<Fijera: entry point {ep_name!r} declares {label!r}, which is already "
                    f"on the menu bar — the first claimant keeps it, so this row is not added>>")
            return False
        menu = _resolve_menu(menus, menu_path, default_sub)
        if menu is None:
            return False
        menus.add_plugin_separator_if_needed(menu)
        entry_text = f"{ENTRY_PREFIX}{ep_name}/{label}"
        code = menus.decoded_code(token) if token else 0
        menus.add_plug_in_item(menu, label, entry_text, code, shift)
        executer.register(label, factory, arg)
        _REGISTERED_LABELS.add(label)
        return True

    # Headless registration (`menus is None`): idempotent if already registered.
    if label in _REGISTERED_LABELS and label in executer.COMMANDS:
        return False
    executer.register(label, factory, arg)
    _REGISTERED_LABELS.add(label)
    return True


def _ensure_dir_package(ep_name: str, plugin_dir: pathlib.Path) -> str:
    """Create a synthetic parent package for a directory-based entry-point plugin."""
    root = sys.modules.get(PACKAGE)
    if root is None:
        root = types.ModuleType(PACKAGE)
        root.__package__ = PACKAGE
        root.__path__ = []
        sys.modules[PACKAGE] = root
    safe = "".join(ch if (ch.isalnum() or ch == "_") else "_" for ch in ep_name) or "plugin"
    pkg_name = f"{PACKAGE}.{safe}"
    pkg = types.ModuleType(pkg_name)
    pkg.__package__ = pkg_name
    pkg.__path__ = [str(plugin_dir)]
    sys.modules[pkg_name] = pkg
    setattr(root, safe, pkg)
    return pkg_name


class _CallablePlugIn:
    """Adapts a plain Python function `fn()` or `fn(arg)` to the `PlugIn.run(arg)` contract."""

    def __init__(self, fn):
        self._fn = fn

    def run(self, arg):
        try:
            sig = inspect.signature(self._fn)
            params = [
                p for p in sig.parameters.values()
                if p.kind in (inspect.Parameter.POSITIONAL_ONLY,
                              inspect.Parameter.POSITIONAL_OR_KEYWORD,
                              inspect.Parameter.VAR_POSITIONAL)
            ]
        except (TypeError, ValueError):
            params = [object()]
        if not params:
            return self._fn()
        return self._fn(arg)


class EntryPointCommand:
    """Factory stored in `executer.COMMANDS` for an entry-point command object.

    Declares `__name__` explicitly for the same reason `plugins.Declared` does: callers
    such as `command_survey` read `factory.__name__` on registered factories.
    """

    __name__ = "EntryPointCommand"

    def __init__(self, command):
        self.command = command

    def __call__(self):
        cmd = self.command
        if isinstance(cmd, type):
            inst = cmd()
            if hasattr(inst, "run") or hasattr(inst, "setup"):
                return inst
            if callable(inst):
                return _CallablePlugIn(inst)
            return inst
        if hasattr(cmd, "run") or hasattr(cmd, "setup"):
            return cmd
        if callable(cmd):
            return _CallablePlugIn(cmd)
        raise TypeError(f"entry-point command {cmd!r} is not a PlugIn, PlugInFilter, or callable")

    def __repr__(self):                                          # pragma: no cover
        return f"EntryPointCommand({self.command!r})"


class _DeferredTarget:
    """Deferred dotted-target importer for `pyfiji.config` / string-target entry points."""

    __name__ = "EntryPointTarget"

    def __init__(self, target: str, pkg_name: str | None = None):
        self.target = target
        self.pkg_name = pkg_name

    def __call__(self):
        from pyfiji import plugins as dir_plugins

        module_path, _, attr = self.target.rpartition(".")
        if self.pkg_name is not None:
            full_module = f"{self.pkg_name}.{module_path}" if module_path else self.pkg_name
        else:
            full_module = module_path
        if not full_module or not attr:
            return dir_plugins._Missing(self.target, ValueError(f"Invalid target: {self.target!r}"))
        try:
            mod = importlib.import_module(full_module)
        except ModuleNotFoundError as exc:
            if exc.name == full_module or (exc.name and full_module.startswith(exc.name + ".")):
                return dir_plugins._Missing(self.target, exc)
            raise
        try:
            obj = getattr(mod, attr)
        except AttributeError as exc:
            return dir_plugins._Missing(self.target, exc)
        return EntryPointCommand(obj)()
