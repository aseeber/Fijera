"""NOT A TRANSCRIPTION — cleanroom Layer-B Fiji Jython shim, macro extensions, and translator.

Provides four complementary scripting bridges on top of `pyfiji.ij1`, `ij`, and `fijera.api`
without importing Qt or `PySide6`:

  * `parse_script_parameters(code)`: SciJava `#@` input and `#@output` parameter header
    parser.
  * `run_fiji_python(code, *, arg="", extra_globals=None, params=None)`: executes Fiji-style
    Jython/Python scripts against the canonical `src/ij/` compatibility package (`ij`,
    `ij.IJ`, `ij.WindowManager`, `ij.ImagePlus`, `ij.ImageStack`, `ij.gui`, `ij.io`,
    `ij.measure`, `ij.plugin`, `ij.plugin.frame`, `ij.plugin.filter`, `ij.process`),
    restoring pre-existing `sys.modules['ij*']` state cleanly on exit.
  * `PythonMacroExtension`, `register_python_extensions`, `unregister_python_extensions`,
    and `@macro_extension`: exposes Python callables to `.ijm` macros via `Ext.*`
    (`MacroExtension` / `ExtensionDescriptor`).
  * `macro_to_python(macro_code)`: translates recorded ImageJ 1.x `.ijm` macro code into
    executable `from fijera import api` Python code.
"""
from __future__ import annotations

import ast
import importlib
import inspect
import os
import pathlib
import re
import sys
import types
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.functions import ExtensionDescriptor, Functions, MacroExtension
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.image_stack import Stack
from pyfiji.ij1.interpreter import Interpreter
from pyfiji.ij1.overlay import Overlay
from pyfiji.ij1.results_table import ResultsTable
from pyfiji.ij1.roi import Roi
from pyfiji.ij1.window_manager import WindowManager

__all__ = [
    "PythonMacroExtension",
    "macro_extension",
    "macro_to_python",
    "parse_script_parameters",
    "register_python_extensions",
    "run_fiji_python",
    "unregister_python_extensions",
]


# ---------------------------------------------------------------------------
# 1. SciJava `#@` parameter parser
# ---------------------------------------------------------------------------

_INT_TYPES = frozenset({"int", "integer", "long", "short", "byte"})
_FLOAT_TYPES = frozenset({"float", "double"})
_BOOL_TYPES = frozenset({"bool", "boolean"})
_STR_TYPES = frozenset({"str", "string", "file", "path", "color"})


def _split_top_level(text: str, sep: str = ",") -> list[str]:
    """Split `text` on `sep` outside quotes and `()`, `[]`, `{}` groups."""
    parts: list[str] = []
    buf: list[str] = []
    quote: str | None = None
    escaped = False
    depth = 0
    for ch in text:
        if escaped:
            buf.append(ch)
            escaped = False
            continue
        if quote is not None:
            buf.append(ch)
            if ch == "\\":
                escaped = True
            elif ch == quote:
                quote = None
            continue
        if ch in ('"', "'"):
            quote = ch
            buf.append(ch)
        elif ch in ("(", "[", "{"):
            depth += 1
            buf.append(ch)
        elif ch in (")", "]", "}"):
            depth = max(0, depth - 1)
            buf.append(ch)
        elif ch == sep and depth == 0:
            item = "".join(buf).strip()
            if item:
                parts.append(item)
            buf = []
        else:
            buf.append(ch)
    tail = "".join(buf).strip()
    if tail:
        parts.append(tail)
    return parts


def _strip_inline_comment(text: str) -> str:
    """Strip an unquoted trailing `# ...` comment from a `#@` directive line."""
    quote: str | None = None
    escaped = False
    depth = 0
    for idx, ch in enumerate(text):
        if escaped:
            escaped = False
            continue
        if quote is not None:
            if ch == "\\":
                escaped = True
            elif ch == quote:
                quote = None
            continue
        if ch in ('"', "'"):
            quote = ch
        elif ch in ("(", "[", "{"):
            depth += 1
        elif ch in (")", "]", "}"):
            depth = max(0, depth - 1)
        elif ch == "#" and depth == 0:
            return text[:idx].strip()
    return text.strip()


def _parse_attr_value(raw: str, declared_type: str = "") -> Any:
    """Parse a SciJava attribute literal such as `1.5`, `"cell"`, `true`, or `{"a","b"}`."""
    s = raw.strip()
    if not s:
        return ""
    if (s[0] == '"' and s[-1] == '"') or (s[0] == "'" and s[-1] == "'"):
        try:
            return ast.literal_eval(s)
        except Exception:
            return s[1:-1]
    if (s[0] == "{" and s[-1] == "}") or (s[0] == "[" and s[-1] == "]"):
        inner = s[1:-1].strip()
        if not inner:
            return []
        return [_parse_attr_value(item) for item in _split_top_level(inner, ",")]
    low = s.lower()
    if low == "true":
        return True
    if low == "false":
        return False
    if low in ("null", "none"):
        return None
    try:
        tlow = declared_type.lower()
        if tlow in _INT_TYPES and "." not in s and "e" not in low:
            return int(s, 0)
        if tlow in _FLOAT_TYPES:
            return float(s)
        if "." in s or "e" in low:
            return float(s)
        return int(s, 0)
    except ValueError:
        return s


def _coerce_param_value(val: Any, declared_type: str) -> Any:
    """Coerce a parameter value according to a SciJava declared type name."""
    if val is None:
        return None
    tlow = declared_type.lower().rstrip("[]")
    if tlow in _BOOL_TYPES:
        if isinstance(val, bool):
            return val
        if isinstance(val, str):
            low = val.strip().lower()
            if low in ("true", "1", "yes"):
                return True
            if low in ("false", "0", "no"):
                return False
        return bool(val)
    if tlow in _INT_TYPES:
        return int(val)
    if tlow in _FLOAT_TYPES:
        return float(val)
    if tlow in _STR_TYPES:
        return os.fspath(val) if isinstance(val, os.PathLike) else str(val)
    return val


def _extract_attrs_and_rest(body: str) -> tuple[str, dict[str, Any], str]:
    """Split `<head>(<attrs>) <tail>` into `(head, attrs_dict, tail)`."""
    quote: str | None = None
    escaped = False
    open_idx = -1
    close_idx = -1
    depth = 0
    for idx, ch in enumerate(body):
        if escaped:
            escaped = False
            continue
        if quote is not None:
            if ch == "\\":
                escaped = True
            elif ch == quote:
                quote = None
            continue
        if ch in ('"', "'"):
            quote = ch
        elif ch == "(":
            if open_idx == -1:
                open_idx = idx
            depth += 1
        elif ch == ")" and depth > 0:
            depth -= 1
            if depth == 0:
                close_idx = idx
                break
    if open_idx == -1 or close_idx == -1:
        return body.strip(), {}, ""
    head = body[:open_idx].strip()
    attr_text = body[open_idx + 1 : close_idx].strip()
    tail = body[close_idx + 1 :].strip()
    attrs: dict[str, Any] = {}
    for item in _split_top_level(attr_text, ","):
        if "=" in item:
            k, v = item.split("=", 1)
            attrs[k.strip()] = _parse_attr_value(v, head)
        else:
            attrs[item.strip()] = True
    return head, attrs, tail


def parse_script_parameters(code: str) -> tuple[list[dict[str, Any]], list[str]]:
    """Parse SciJava `#@` parameter headers from a Fiji script.

    Supports input declarations (`#@ ImagePlus imp`, `#@ Double(value=1.5) sigma`,
    `#@ int count`, `#@ String(value="cell") label`, `#@ Boolean flag`) and output
    declarations (`#@output total`, `#@output ImagePlus out_img`).

    Returns `(inputs, output_names)`.
    """
    inputs: list[dict[str, Any]] = []
    outputs: list[str] = []
    in_triple: str | None = None

    for raw_line in code.splitlines():
        stripped = raw_line.strip()
        if in_triple is not None:
            if in_triple in stripped:
                count = stripped.count(in_triple)
                if count % 2 == 1:
                    in_triple = None
            continue

        for delim in ('"""', "'''"):
            if stripped.startswith(delim):
                if stripped.count(delim) % 2 == 1:
                    in_triple = delim
                break
        if in_triple is not None:
            continue

        if not stripped.startswith("#@"):
            continue

        body = _strip_inline_comment(stripped[2:].strip())
        if not body:
            continue

        out_match = re.match(r"^output(?=$|\s|\()", body, re.IGNORECASE)
        if out_match:
            rest = body[out_match.end() :].strip()
            head, _attrs, tail = _extract_attrs_and_rest(rest)
            combined = f"{head} {tail}".strip() if tail else head
            tokens = combined.split()
            if tokens:
                name = tokens[-1]
                if name not in outputs:
                    outputs.append(name)
            continue

        in_match = re.match(r"^input(?=\s|\()", body, re.IGNORECASE)
        if in_match:
            body = body[in_match.end() :].strip()

        head, attrs, tail = _extract_attrs_and_rest(body)
        if tail:
            declared_type = head
            name = tail.split()[-1]
        else:
            tokens = head.split()
            if len(tokens) < 2:
                continue
            declared_type = tokens[0]
            name = tokens[-1]

        for k, v in list(attrs.items()):
            if k == "value":
                attrs[k] = _coerce_param_value(v, declared_type)
        default_val = attrs.get("value")
        inputs.append(
            {
                "name": name,
                "type": declared_type,
                "default": default_val,
                "value": default_val,
                "attrs": attrs,
            }
        )

    return inputs, outputs


# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# 2. Canonical `src/ij/` runtime bridge & `run_fiji_python`
# ---------------------------------------------------------------------------

_CANONICAL_IJ_INIT = (
    pathlib.Path(__file__).resolve().parents[2] / "ij" / "__init__.py"
).resolve()

_JYTHON_CLASS_MODULES: tuple[tuple[str, str, str], ...] = (
    ("ij.IJ", "ij", "IJ"),
    ("ij.WindowManager", "ij", "WindowManager"),
    ("ij.measure.Measurements", "ij.measure", "Measurements"),
    ("ij.plugin.filter.PlugInFilter", "ij.plugin.filter", "PlugInFilter"),
)


def _is_canonical_ij_module(mod: Any) -> bool:
    origin = getattr(mod, "__file__", None)
    if not origin:
        return False
    try:
        return pathlib.Path(origin).resolve() == _CANONICAL_IJ_INIT
    except OSError:
        return False


def _make_attr_module_proxy(fullname: str, target: Any) -> types.ModuleType:
    """Expose a Java-style `ij.IJ` / `ij.measure.Measurements` class-as-module import."""
    mod = types.ModuleType(fullname)
    for attr in dir(target):
        if not attr.startswith("__"):
            try:
                setattr(mod, attr, getattr(target, attr))
            except Exception:
                pass

    def _module_getattr(name: str) -> Any:
        return getattr(target, name)

    mod.__dict__["__getattr__"] = _module_getattr
    return mod


def _unwrap(obj: Any) -> Any:
    if hasattr(obj, "_inner"):
        return obj._inner
    if hasattr(obj, "_target"):
        return obj._target
    if hasattr(obj, "_plane"):
        return obj._plane
    return obj


def _wrap_param_value(val: Any, declared_type: str) -> Any:
    from ij._wrap import (
        wrap_calibration,
        wrap_imp,
        wrap_overlay,
        wrap_results_table,
        wrap_roi,
        wrap_stack,
    )

    if isinstance(val, ImagePlus):
        return wrap_imp(val)
    if isinstance(val, Roi):
        return wrap_roi(val)
    if isinstance(val, Overlay):
        return wrap_overlay(val)
    if isinstance(val, ResultsTable):
        return wrap_results_table(val)
    if isinstance(val, Calibration):
        return wrap_calibration(val)
    if isinstance(val, Stack):
        return wrap_stack(val)
    return _coerce_param_value(val, declared_type)


def __getattr__(name: str) -> Any:
    if name == "ShimGenericDialog":
        from ij.gui import GenericDialog

        return GenericDialog
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def run_fiji_python(
    code: str,
    *,
    arg: str = "",
    extra_globals: Mapping[str, Any] | None = None,
    params: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Execute a Fiji-style Python/Jython script against canonical `src/ij/`.

    Ensures `ij`, `ij.IJ`, `ij.WindowManager`, `ij.ImagePlus`, `ij.ImageStack`,
    `ij.gui`, `ij.io`, `ij.measure`, `ij.plugin`, `ij.plugin.frame`,
    `ij.plugin.filter`, and `ij.process` resolve to the canonical `src/ij/` package
    without `sys.meta_path` shim shadowing, restoring pre-existing `sys.modules['ij*']`
    state in a `try ... finally` block even if execution raises.

    Populates SciJava `#@` input declarations from `params` (or parameter defaults;
    `#@ ImagePlus` defaults to the active image when present) and returns a dict of
    `#@output` values (or non-private user namespace results if no `#@output` is
    declared), unwrapped to canonical `pyfiji.ij1` objects.
    """
    inputs, output_names = parse_script_parameters(code)
    provided = dict(params) if params is not None else {}

    ns: dict[str, Any] = {
        "__name__": "__main__",
        "__file__": "<fiji-script>",
        "getArgument": lambda: arg,
    }
    if extra_globals:
        ns.update(extra_globals)

    saved_ij_modules = {
        k: v for k, v in sys.modules.items() if k == "ij" or k.startswith("ij.")
    }
    had_canonical_ij = "ij" in saved_ij_modules and _is_canonical_ij_module(
        saved_ij_modules["ij"]
    )
    if not had_canonical_ij:
        for key in list(saved_ij_modules):
            sys.modules.pop(key, None)

    saved_parent_attrs: list[tuple[types.ModuleType, str, Any]] = []
    added_proxy_keys: list[str] = []

    try:
        for submod_name in (
            "ij",
            "ij._wrap",
            "ij.gui",
            "ij.io",
            "ij.measure",
            "ij.process",
            "ij.plugin",
            "ij.plugin.frame",
            "ij.plugin.filter",
        ):
            importlib.import_module(submod_name)

        for proxy_name, parent_name, attr_name in _JYTHON_CLASS_MODULES:
            parent_mod = sys.modules[parent_name]
            saved_parent_attrs.append(
                (parent_mod, attr_name, getattr(parent_mod, attr_name))
            )
            if proxy_name not in sys.modules:
                sys.modules[proxy_name] = _make_attr_module_proxy(
                    proxy_name, getattr(parent_mod, attr_name)
                )
                added_proxy_keys.append(proxy_name)

        from ij._wrap import wrap_imp

        for p in inputs:
            name = p["name"]
            ptype = p["type"]
            default_val = p["default"]
            if name in provided:
                ns[name] = _wrap_param_value(provided[name], ptype)
            elif default_val is not None:
                ns[name] = _wrap_param_value(default_val, ptype)
            elif ptype.lower() in ("imageplus", "image_plus"):
                cur = WindowManager.current_image
                ns[name] = wrap_imp(cur)
            elif ptype.lower() in _BOOL_TYPES:
                ns[name] = False
            elif ptype.lower() in _INT_TYPES:
                ns[name] = 0
            elif ptype.lower() in _FLOAT_TYPES:
                ns[name] = 0.0
            elif ptype.lower() in _STR_TYPES:
                ns[name] = ""
            else:
                ns[name] = None

        compiled = compile(code, str(ns.get("__file__", "<fiji-script>")), "exec")
        exec(compiled, ns)
    finally:
        for parent_mod, attr_name, orig_val in saved_parent_attrs:
            setattr(parent_mod, attr_name, orig_val)
        if not had_canonical_ij:
            for key in [k for k in sys.modules if k == "ij" or k.startswith("ij.")]:
                sys.modules.pop(key, None)
            sys.modules.update(saved_ij_modules)
        else:
            for proxy_name in added_proxy_keys:
                if proxy_name not in saved_ij_modules:
                    sys.modules.pop(proxy_name, None)

    if output_names:
        return {name: _unwrap(ns.get(name)) for name in output_names}

    skip_names = {"__builtins__", "__name__", "__file__", "getArgument"}
    return {
        k: _unwrap(v)
        for k, v in ns.items()
        if k not in skip_names and not k.startswith("__") and not isinstance(v, types.ModuleType)
    }


def _ij_script_globals() -> dict[str, Any]:
    """Return canonical ``ij.*`` bindings for Recorder Python mode and ``.py`` scripts."""
    import ij
    from ij import (
        gui as ij_gui,
        io as ij_io,
        measure as ij_measure,
        plugin as ij_plugin,
        process as ij_process,
    )
    from ij._wrap import wrap_imp
    from ij.plugin import filter as ij_filter, frame as ij_frame

    bindings: dict[str, Any] = {
        "IJ": ij.IJ,
        "WindowManager": ij.WindowManager,
        "ImagePlus": ij.ImagePlus,
        "CompositeImage": ij.CompositeImage,
        "ImageStack": ij.ImageStack,
        "VirtualStack": ij.VirtualStack,
        "Prefs": ij.Prefs,
        "Roi": ij_gui.Roi,
        "OvalRoi": ij_gui.OvalRoi,
        "PolygonRoi": ij_gui.PolygonRoi,
        "Line": ij_gui.Line,
        "PointRoi": ij_gui.PointRoi,
        "ShapeRoi": ij_gui.ShapeRoi,
        "TextRoi": ij_gui.TextRoi,
        "Arrow": ij_gui.Arrow,
        "Overlay": ij_gui.Overlay,
        "GenericDialog": ij_gui.GenericDialog,
        "Plot": ij_gui.Plot,
        "ProfilePlot": ij_gui.ProfilePlot,
        "Wand": ij_gui.Wand,
        "RoiManager": ij_frame.RoiManager,
        "ResultsTable": ij_measure.ResultsTable,
        "Calibration": ij_measure.Calibration,
        "Measurements": ij_measure.Measurements,
        "FileSaver": ij_io.FileSaver,
        "Opener": ij_io.Opener,
        "OpenDialog": ij_io.OpenDialog,
        "SaveDialog": ij_io.SaveDialog,
        "DirectoryChooser": ij_io.DirectoryChooser,
        "ByteProcessor": ij_process.ByteProcessor,
        "ShortProcessor": ij_process.ShortProcessor,
        "FloatProcessor": ij_process.FloatProcessor,
        "ColorProcessor": ij_process.ColorProcessor,
        "ImageProcessor": ij_process.ImageProcessor,
        "LUT": ij_process.LUT,
        "AutoThresholder": ij_process.AutoThresholder,
        "Blitter": ij_process.Blitter,
        "FloodFiller": ij_process.FloodFiller,
        "ImageStatistics": ij_process.ImageStatistics,
        "StackStatistics": ij_process.StackStatistics,
        "Duplicator": ij_plugin.Duplicator,
        "ZProjector": ij_plugin.ZProjector,
        "ChannelSplitter": ij_plugin.ChannelSplitter,
        "RGBStackMerge": ij_plugin.RGBStackMerge,
        "ImageCalculator": ij_plugin.ImageCalculator,
        "Concatenator": ij_plugin.Concatenator,
        "FolderOpener": ij_plugin.FolderOpener,
        "HyperStackConverter": ij_plugin.HyperStackConverter,
        "MontageMaker": ij_plugin.MontageMaker,
        "GaussianBlur": ij_filter.GaussianBlur,
        "RankFilters": ij_filter.RankFilters,
        "EDM": ij_filter.EDM,
        "MaximumFinder": ij_filter.MaximumFinder,
        "BackgroundSubtracter": ij_filter.BackgroundSubtracter,
        "Convolver": ij_filter.Convolver,
        "ParticleAnalyzer": ij_filter.ParticleAnalyzer,
        "Analyzer": ij_filter.Analyzer,
    }
    cur = WindowManager.current_image
    if cur is not None:
        bindings["imp"] = wrap_imp(cur)
    return bindings


def _run_macro_runner_python(script: str, arg: str, filename: str) -> str | None:
    """Layer-B executor backing ``Macro_Runner.run_python`` via ``python_runner_listener``."""
    extra = _ij_script_globals()
    extra["__file__"] = filename
    ns = run_fiji_python(script, arg=arg, extra_globals=extra)
    result = ns.get("result")
    return str(result) if result is not None else None


def install(menus=None) -> list[str]:
    """Install the Layer-B Python script runner hook on ``pyfiji.ij1.macro_runner``."""
    from pyfiji.ij1 import macro_runner

    macro_runner.python_runner_listener = _run_macro_runner_python
    return []


# ---------------------------------------------------------------------------
# 3. `@macro_extension` Bridge (`PythonMacroExtension`)
# ---------------------------------------------------------------------------

_DECORATED_EXTENSIONS: dict[str, Callable[..., Any]] = {}
_REGISTERED_PLUGIN_NAMES: set[str] = set()
_ACTIVE_EXTENSION: PythonMacroExtension | None = None


def _infer_arg_type(param: inspect.Parameter) -> int | None:
    """Infer a `MacroExtension.ARG_*` bitmask from a parameter annotation/default."""
    ann = param.annotation
    opt = MacroExtension.ARG_OPTIONAL if param.default is not inspect.Parameter.empty else 0

    if ann is not inspect.Parameter.empty:
        ann_str = str(ann)
        if ann in (str, "str"):
            return MacroExtension.ARG_STRING | opt
        if ann in (int, float, bool, "int", "float", "bool", "number"):
            return MacroExtension.ARG_NUMBER | opt
        if ann in (list, tuple, Sequence, "list", "Sequence") or "list[" in ann_str or "List[" in ann_str:
            if "str" in ann_str and ann not in (list, "list"):
                return MacroExtension.ARG_STRING | MacroExtension.ARG_OUTPUT | opt
            if any(t in ann_str for t in ("int", "float", "number")):
                return MacroExtension.ARG_NUMBER | MacroExtension.ARG_OUTPUT | opt
            return MacroExtension.ARG_ARRAY | opt

    if param.default is not inspect.Parameter.empty and param.default is not None:
        if isinstance(param.default, str):
            return MacroExtension.ARG_STRING | opt
        if isinstance(param.default, (int, float, bool)):
            return MacroExtension.ARG_NUMBER | opt
        if isinstance(param.default, list):
            return MacroExtension.ARG_ARRAY | opt

    return None


class _DynamicExtensionDescriptor(ExtensionDescriptor):
    """Extension descriptor that infers scalar/array/string types per call when unannotated."""

    def __init__(self, the_name: str, param_count: int, optional_from: int, the_handler: MacroExtension):
        super().__init__(the_name, [MacroExtension.ARG_STRING] * param_count, the_handler)
        self._optional_from = optional_from

    def dispatch(self, func: Functions) -> str | None:
        from pyfiji.ij1 import macro_constants as mc, variable as variable_module

        interp = func.interp
        if len(self.arg_types) == 0:
            interp.get_parens()
            return self.handler.handle_extension(self.name, None)

        interp.get_left_paren()
        args: list[Any] = [None] * len(self.arg_types)
        parsed = 0
        nxt = interp.next_token()
        if nxt != ord(")"):
            while True:
                if parsed >= len(self.arg_types):
                    interp.error(f"too many arguments (expected {len(self.arg_types)})")
                    return None
                tok = interp.next_token()
                if tok == mc.STRING_CONSTANT or tok in (mc.STRING_FUNCTION,):
                    args[parsed] = func.get_string()
                elif tok == mc.WORD:
                    interp.get_token()
                    var = interp.lookup_variable_at(interp.tokenAddress)
                    interp.put_token_back()
                    if var is not None and var.get_type() == variable_module.STRING:
                        args[parsed] = func.get_string()
                    elif var is not None and var.get_type() == variable_module.ARRAY:
                        args[parsed] = ExtensionDescriptor._convert_array(func.get_array())
                    else:
                        args[parsed] = float(interp.get_expression())
                elif tok in (mc.ARRAY_FUNCTION,):
                    args[parsed] = ExtensionDescriptor._convert_array(func.get_array())
                else:
                    args[parsed] = float(interp.get_expression())
                parsed += 1
                interp.get_token()
                if interp.token != ord(","):
                    break
            if interp.token != ord(")"):
                interp.error("')' expected")
        else:
            interp.get_token()

        if parsed < self._optional_from:
            interp.error(f"too few arguments, expected {self._optional_from} but found {parsed}")
            return None

        return self.handler.handle_extension(self.name, args)


def _format_ext_return(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, str):
        return value
    if isinstance(value, (int, float)):
        return str(value)
    return str(value)


class PythonMacroExtension(MacroExtension):
    """Bridges Python callables into IJ1 `.ijm` macros via `Ext.<name>(...)`."""

    def __init__(self, funcs: Mapping[str, Any] | None = None):
        self._entries: dict[str, tuple[Callable[..., Any], list[int] | None, list[inspect.Parameter]]] = {}
        if funcs:
            for name, spec in funcs.items():
                self.add_function(name, spec)

    def add_function(self, name: str, spec: Any, arg_types: Sequence[int] | None = None) -> None:
        if isinstance(spec, tuple) and len(spec) == 2 and callable(spec[0]):
            fn, explicit_types = spec[0], list(spec[1])
        else:
            fn = spec
            explicit_types = (
                list(arg_types)
                if arg_types is not None
                else getattr(fn, "_macro_extension_arg_types", None)
            )

        sig = inspect.signature(fn)
        params = [
            p
            for p in sig.parameters.values()
            if p.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
        ]

        if explicit_types is not None:
            resolved_types: list[int] | None = [int(t) for t in explicit_types]
        else:
            inferred: list[int] = []
            all_known = True
            for p in params:
                t = _infer_arg_type(p)
                if t is None:
                    all_known = False
                    break
                inferred.append(t)
            resolved_types = inferred if all_known else None

        self._entries[name] = (fn, resolved_types, params)

    def run(self, _arg: str = "") -> None:
        Functions.register_extensions(self)

    def get_extension_functions(self) -> list[ExtensionDescriptor]:
        descriptors: list[ExtensionDescriptor] = []
        for name, (_fn, arg_types, params) in self._entries.items():
            if arg_types is not None:
                descriptors.append(ExtensionDescriptor.new_descriptor(name, self, arg_types))
            else:
                opt_from = len(params)
                for i, p in enumerate(params):
                    if p.default is not inspect.Parameter.empty:
                        opt_from = i
                        break
                descriptors.append(_DynamicExtensionDescriptor(name, len(params), opt_from, self))
        return descriptors

    def handle_extension(self, name: str, args: list | None) -> str | None:
        entry = self._entries.get(name)
        if entry is None:
            return None
        fn, arg_types, params = entry

        if args is None:
            res = fn()
            return _format_ext_return(res)

        effective_types = arg_types if arg_types is not None else [0] * len(args)
        out_indices = [
            i
            for i, t in enumerate(effective_types)
            if i < len(args) and ExtensionDescriptor.is_output_arg(t) and isinstance(args[i], list)
        ]
        initial_boxes = {i: list(args[i]) for i in out_indices}

        call_args: list[Any] = []
        for i, val in enumerate(args):
            if (
                val is None
                and i < len(params)
                and i < len(effective_types)
                and ExtensionDescriptor.is_optional_arg(effective_types[i])
                and params[i].default is not inspect.Parameter.empty
            ):
                call_args.append(params[i].default)
            else:
                call_args.append(val)

        if len(call_args) > len(params) and not any(
            p.kind == inspect.Parameter.VAR_POSITIONAL for p in inspect.signature(fn).parameters.values()
        ):
            call_args = call_args[: len(params)]

        res = fn(*call_args)

        if isinstance(res, dict) and out_indices:
            for idx in out_indices:
                if idx < len(params) and params[idx].name in res:
                    args[idx][0] = _coerce_output_box_value(res[params[idx].name], effective_types[idx])
            ret_val = res.get("return", res.get("result"))
            return _format_ext_return(ret_val)

        if isinstance(res, tuple) and out_indices:
            if len(res) == len(out_indices):
                for idx, val in zip(out_indices, res, strict=False):
                    args[idx][0] = _coerce_output_box_value(val, effective_types[idx])
                return None
            if len(res) == len(out_indices) + 1:
                for idx, val in zip(out_indices, res[1:], strict=False):
                    args[idx][0] = _coerce_output_box_value(val, effective_types[idx])
                return _format_ext_return(res[0])

        if len(out_indices) == 1 and res is not None:
            idx = out_indices[0]
            if args[idx] == initial_boxes[idx]:
                raw_t = ExtensionDescriptor.get_raw_type(effective_types[idx])
                if raw_t == MacroExtension.ARG_NUMBER and isinstance(res, (int, float)) and not isinstance(res, bool):
                    args[idx][0] = float(res)
                elif raw_t == MacroExtension.ARG_STRING and isinstance(res, str):
                    args[idx][0] = res

        for idx in out_indices:
            if args[idx]:
                args[idx][0] = _coerce_output_box_value(args[idx][0], effective_types[idx])

        return _format_ext_return(res)


def _coerce_output_box_value(val: Any, arg_type: int) -> Any:
    raw = ExtensionDescriptor.get_raw_type(arg_type)
    if raw == MacroExtension.ARG_NUMBER:
        return float(val)
    if raw == MacroExtension.ARG_STRING:
        return str(val)
    return val


def macro_extension(
    name: str | Callable[..., Any] | None = None,
    arg_types: Sequence[int] | None = None,
) -> Callable[..., Any]:
    """Decorator marking a Python function as an ImageJ macro `Ext.*` function.

    Can be used as `@macro_extension`, `@macro_extension()`, or
    `@macro_extension(name="customName", arg_types=[MacroExtension.ARG_NUMBER])`.
    """
    if callable(name):
        fn = name
        ext_name = fn.__name__
        fn._macro_extension_name = ext_name  # type: ignore[attr-defined]
        fn._macro_extension_arg_types = None if arg_types is None else list(arg_types)  # type: ignore[attr-defined]
        _DECORATED_EXTENSIONS[ext_name] = fn
        return fn

    def _decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
        ext_name = name if isinstance(name, str) and name else fn.__name__
        fn._macro_extension_name = ext_name  # type: ignore[attr-defined]
        fn._macro_extension_arg_types = None if arg_types is None else list(arg_types)  # type: ignore[attr-defined]
        _DECORATED_EXTENSIONS[ext_name] = fn
        return fn

    return _decorator


def register_python_extensions(
    funcs: Mapping[str, Any] | None = None,
    *,
    plugin_name: str = "PythonExtensions",
    aliases: Sequence[str] = ("Python", "PyFiji", "pyfiji", "PythonExtension"),
) -> PythonMacroExtension:
    """Register Python callables as an IJ1 `MacroExtension` plugin (`Ext.install(...)`).

    If `funcs` is `None`, registers all functions decorated with `@macro_extension`.
    Also populates `Interpreter.get_instance().pgm.extensionRegistry` immediately when
    called from inside an active macro interpreter.
    """
    global _ACTIVE_EXTENSION

    merged: dict[str, Any] = {}
    if funcs is None:
        merged.update(_DECORATED_EXTENSIONS)
    else:
        merged.update(funcs)

    ext = PythonMacroExtension(merged)
    _ACTIVE_EXTENSION = ext

    names_to_register = [plugin_name]
    if plugin_name == "PythonExtensions":
        names_to_register.extend(aliases)
    for pname in names_to_register:
        IJ.register_plugin(pname, ext)
        _REGISTERED_PLUGIN_NAMES.add(pname)

    interp = Interpreter.get_instance()
    if interp is not None and interp.pgm is not None:
        Functions.register_extensions(ext)

    return ext


def unregister_python_extensions() -> None:
    """Reset registered Python macro extensions and clear `extensionRegistry` residue."""
    global _ACTIVE_EXTENSION

    _ACTIVE_EXTENSION = None
    _DECORATED_EXTENSIONS.clear()

    registry = getattr(IJ, "_plugin_registry", None)
    if isinstance(registry, dict):
        for pname in list(_REGISTERED_PLUGIN_NAMES):
            registry.pop(pname, None)
    _REGISTERED_PLUGIN_NAMES.clear()

    interp = Interpreter.get_instance()
    if interp is not None and interp.pgm is not None:
        interp.pgm.extensionRegistry = {}


# ---------------------------------------------------------------------------
# 4. IJ1 Macro -> Python Translator (`macro_to_python`)
# ---------------------------------------------------------------------------

def _split_macro_statements(code: str) -> list[tuple[str, str]]:
    """Lex `.ijm` code into `("comment" | "stmt" | "block_open" | "block_close" | "blank", text)`."""
    tokens: list[tuple[str, str]] = []
    n = len(code)
    i = 0
    buf: list[str] = []

    def _flush_stmt():
        s = "".join(buf).strip()
        buf.clear()
        if s:
            tokens.append(("stmt", s))

    while i < n:
        ch = code[i]

        if ch == "\n":
            if not buf and (not tokens or tokens[-1][0] != "blank"):
                pass
            i += 1
            if buf:
                buf.append(" ")
            continue

        if ch in (" ", "\t", "\r"):
            if buf and buf[-1] not in (" ", "\t"):
                buf.append(" ")
            i += 1
            continue

        # Single-line comment
        if ch == "/" and i + 1 < n and code[i + 1] == "/":
            _flush_stmt()
            end = code.find("\n", i + 2)
            if end == -1:
                end = n
            comment_body = code[i + 2 : end].strip()
            tokens.append(("comment", comment_body))
            i = end + 1
            continue

        # Multi-line block comment
        if ch == "/" and i + 1 < n and code[i + 1] == "*":
            _flush_stmt()
            end = code.find("*/", i + 2)
            if end == -1:
                end = n
            block_text = code[i + 2 : end]
            for cline in block_text.splitlines():
                cleaned = cline.strip().lstrip("*").strip()
                if cleaned:
                    tokens.append(("comment", cleaned))
            i = end + 2
            continue

        # String literal
        if ch in ('"', "'"):
            quote = ch
            j = i + 1
            while j < n:
                c = code[j]
                if c == "\\" and j + 1 < n:
                    j += 2
                    continue
                if c == quote:
                    j += 1
                    break
                j += 1
            buf.append(code[i:j])
            i = j
            continue

        if ch == ";":
            _flush_stmt()
            i += 1
            continue

        if ch == "{":
            _flush_stmt()
            tokens.append(("block_open", "{"))
            i += 1
            continue

        if ch == "}":
            _flush_stmt()
            tokens.append(("block_close", "}"))
            i += 1
            continue

        # Parenthesised header like `if (...)`, `while (...)`, `for (...)`, `function f(...)`
        if ch == "(":
            buf.append("(")
            i += 1
            depth = 1
            while i < n and depth > 0:
                c = code[i]
                if c in ('"', "'"):
                    q = c
                    j = i + 1
                    while j < n:
                        if code[j] == "\\" and j + 1 < n:
                            j += 2
                            continue
                        if code[j] == q:
                            j += 1
                            break
                        j += 1
                    buf.append(code[i:j])
                    i = j
                    continue
                if c == "(":
                    depth += 1
                elif c == ")":
                    depth -= 1
                buf.append(c)
                i += 1
            continue

        buf.append(ch)
        i += 1

    _flush_stmt()
    return tokens


def _normalize_macro_string(lit: str) -> str:
    """Decode an IJ1 macro string literal and re-encode safely as a Python literal."""
    inner = lit[1:-1]
    out: list[str] = []
    i = 0
    while i < len(inner):
        if inner[i] == "\\" and i + 1 < len(inner):
            nxt = inner[i + 1]
            if nxt == "n":
                out.append("\n")
            elif nxt == "t":
                out.append("\t")
            elif nxt == "r":
                out.append("\r")
            elif nxt in ('"', "'", "\\"):
                out.append(nxt)
            else:
                out.append("\\" + nxt)
            i += 2
        else:
            out.append(inner[i])
            i += 1
    return repr("".join(out))


def _rewrite_expr_call(
    expr: str,
    func_name: str,
    builder: Callable[[list[str]], str],
) -> str:
    """Rewrite `func_name(a, b, ...)` calls in `expr`, respecting nested parentheses."""
    out: list[str] = []
    i = 0
    n = len(expr)
    flen = len(func_name)
    while i < n:
        if expr.startswith(func_name, i):
            prev_ok = i == 0 or not (expr[i - 1].isalnum() or expr[i - 1] in ("_", "."))
            j = i + flen
            while j < n and expr[j] in (" ", "\t"):
                j += 1
            if prev_ok and j < n and expr[j] == "(":
                depth = 1
                k = j + 1
                while k < n and depth > 0:
                    if expr[k] == "(":
                        depth += 1
                    elif expr[k] == ")":
                        depth -= 1
                    k += 1
                if depth == 0:
                    inner = expr[j + 1 : k - 1].strip()
                    args = _split_top_level(inner, ",") if inner else []
                    rewritten_args = [
                        _rewrite_expr_call(a, func_name, builder) for a in args
                    ]
                    out.append(builder(rewritten_args))
                    i = k
                    continue
        out.append(expr[i])
        i += 1
    return "".join(out)


def _translate_expr(expr: str) -> str:
    """Translate an IJ1 macro expression into valid Python expression syntax."""
    text = expr.strip()
    if not text:
        return "None"

    # First pass: replace string literals with safe Python reprs & protect them with placeholders
    placeholders: list[str] = []

    def _mask_strings(s: str) -> str:
        out: list[str] = []
        i = 0
        while i < len(s):
            ch = s[i]
            if ch in ('"', "'"):
                q = ch
                j = i + 1
                while j < len(s):
                    if s[j] == "\\" and j + 1 < len(s):
                        j += 2
                        continue
                    if s[j] == q:
                        j += 1
                        break
                    j += 1
                py_lit = _normalize_macro_string(s[i:j])
                idx = len(placeholders)
                placeholders.append(py_lit)
                out.append(f"__STR_{idx}__")
                i = j
            else:
                out.append(ch)
                i += 1
        return "".join(out)

    masked = _mask_strings(text)

    # Translate boolean/null keywords & logical operators outside strings
    masked = re.sub(r"\btrue\b", "True", masked)
    masked = re.sub(r"\bfalse\b", "False", masked)
    masked = re.sub(r"\bnull\b", "None", masked)
    masked = masked.replace("&&", " and ").replace("||", " or ")
    masked = re.sub(r"(?<![=!<>])!(?!=)", " not ", masked)
    masked = re.sub(r"\bFile\.separator\b", "os.sep", masked)

    # Translate zero-arg macro built-in calls
    for pattern, repl in (
        (r"\bgetTitle\s*\(\s*\)", "api.active_image().title"),
        (r"\bgetWidth\s*\(\s*\)", "api.active_image().width"),
        (r"\bgetHeight\s*\(\s*\)", "api.active_image().height"),
        (r"\bnSlices\s*\(\s*\)", "api.active_image().stack_size()"),
        (r"\bnResults\s*\(\s*\)", "len(api.results_to_dicts())"),
        (r"\bparseFloat\s*\(", "float("),
        (r"\blengthOf\s*\(", "len("),
    ):
        masked = re.sub(pattern, repl, masked)

    # Balanced-paren function rewrites (handles nested calls & multi-arg forms cleanly)
    masked = _rewrite_expr_call(masked, "parseInt", lambda a: f"int(float({a[0]}))" if a else "0")
    masked = _rewrite_expr_call(masked, "getFileList", lambda a: f"sorted(os.listdir({a[0]}))" if a else "[]")
    masked = _rewrite_expr_call(masked, "toLowerCase", lambda a: f"str({a[0]}).lower()" if a else "''")
    masked = _rewrite_expr_call(masked, "toUpperCase", lambda a: f"str({a[0]}).upper()" if a else "''")
    masked = _rewrite_expr_call(masked, "trim", lambda a: f"str({a[0]}).strip()" if a else "''")
    masked = _rewrite_expr_call(masked, "newArray", lambda a: f"[{', '.join(a)}]")
    masked = _rewrite_expr_call(
        masked,
        "getResult",
        lambda a: f"analyzer.get_results_table().get_value({a[0]}, int({a[1]}))" if len(a) >= 2 else "0.0",
    )
    masked = _rewrite_expr_call(
        masked,
        "getPixel",
        lambda a: f"float(api.active_image().plane()[int({a[1]}), int({a[0]})])" if len(a) >= 2 else "0.0",
    )
    masked = _rewrite_expr_call(masked, "d2s", lambda a: f"_ij_mod.d2s({', '.join(a)})")

    # Array.* expressions
    masked = _rewrite_expr_call(
        masked,
        "Array.concat",
        lambda a: "(" + " + ".join(f"list({item})" for item in a) + ")" if a else "[]",
    )
    masked = _rewrite_expr_call(
        masked,
        "Array.slice",
        lambda a: f"list({a[0]})[int({a[1]}):int({a[2]})]" if len(a) >= 3 else (f"list({a[0]})[int({a[1]}):]" if len(a) == 2 else "[]"),
    )
    masked = _rewrite_expr_call(masked, "Array.copy", lambda a: f"list({a[0]})" if a else "[]")
    masked = _rewrite_expr_call(
        masked,
        "Array.trim",
        lambda a: f"list({a[0]})[:int({a[1]})]" if len(a) >= 2 else (f"list({a[0]})" if a else "[]"),
    )
    masked = _rewrite_expr_call(masked, "Array.sort", lambda a: f"sorted({a[0]})" if a else "[]")
    masked = _rewrite_expr_call(masked, "Array.reverse", lambda a: f"list(reversed({a[0]}))" if a else "[]")

    # File.* expressions
    masked = _rewrite_expr_call(masked, "File.exists", lambda a: f"os.path.exists({a[0]})" if a else "False")
    masked = _rewrite_expr_call(masked, "File.isDirectory", lambda a: f"os.path.isdir({a[0]})" if a else "False")
    masked = _rewrite_expr_call(masked, "File.getName", lambda a: f"os.path.basename({a[0]})" if a else "''")
    masked = _rewrite_expr_call(
        masked,
        "File.getNameWithoutExtension",
        lambda a: f"os.path.splitext(os.path.basename({a[0]}))[0]" if a else "''",
    )
    masked = _rewrite_expr_call(masked, "File.getParent", lambda a: f"os.path.dirname({a[0]})" if a else "''")
    masked = _rewrite_expr_call(masked, "File.openAsString", lambda a: f"IJ.open_as_string({a[0]})" if a else "''")

    # String.* and IJ1 string builtins
    masked = _rewrite_expr_call(
        masked,
        "lastIndexOf",
        lambda a: f"str({a[0]}).rfind(str({a[1]}))" if len(a) >= 2 else "-1",
    )
    masked = _rewrite_expr_call(
        masked,
        "indexOf",
        lambda a: (
            f"str({a[0]}).find(str({a[1]}), int({a[2]}))"
            if len(a) >= 3
            else (f"str({a[0]}).find(str({a[1]}))" if len(a) == 2 else "-1")
        ),
    )
    masked = _rewrite_expr_call(
        masked,
        "substring",
        lambda a: (
            f"str({a[0]})[int({a[1]}):int({a[2]})]"
            if len(a) >= 3
            else (f"str({a[0]})[int({a[1]}):]" if len(a) == 2 else "''")
        ),
    )
    masked = _rewrite_expr_call(
        masked,
        "startsWith",
        lambda a: f"str({a[0]}).startswith(str({a[1]}))" if len(a) >= 2 else "False",
    )
    masked = _rewrite_expr_call(
        masked,
        "endsWith",
        lambda a: f"str({a[0]}).endswith(str({a[1]}))" if len(a) >= 2 else "False",
    )
    masked = _rewrite_expr_call(
        masked,
        "replace",
        lambda a: f"str({a[0]}).replace(str({a[1]}), str({a[2]}))" if len(a) >= 3 else "''",
    )
    masked = _rewrite_expr_call(
        masked,
        "split",
        lambda a: (
            f"str({a[0]}).split(str({a[1]}))"
            if len(a) >= 2
            else (f"str({a[0]}).split()" if a else "[]")
        ),
    )
    masked = _rewrite_expr_call(masked, "String.trim", lambda a: f"str({a[0]}).strip()" if a else "''")
    masked = _rewrite_expr_call(
        masked,
        "String.join",
        lambda a: (
            f"str({a[1]}).join(str(_x) for _x in {a[0]})"
            if len(a) >= 2
            else (f"', '.join(str(_x) for _x in {a[0]})" if a else "''")
        ),
    )
    masked = _rewrite_expr_call(
        masked,
        "String.pad",
        lambda a: f"str({a[0]}).zfill(int({a[1]}))" if len(a) >= 2 else "''",
    )

    masked = _rewrite_expr_call(
        masked,
        "is",
        lambda a: (
            "(IJ.run_macro('return \"\" + is(\"' + str("
            + a[0]
            + ").replace('\"', '\\\\\"') + '\");') == '1')"
            if a
            else "False"
        ),
    )

    # Ext.<fn>(...) inside expressions (never emit `#` inside an expression, which
    # would comment out closing parentheses of enclosing calls like `parseInt(Ext.foo())`).
    while True:
        ext_m = re.search(r"\bExt\.[A-Za-z_]\w*\s*\(", masked)
        if not ext_m:
            break
        depth = 1
        k = ext_m.end()
        while k < len(masked) and depth > 0:
            if masked[k] == "(":
                depth += 1
            elif masked[k] == ")":
                depth -= 1
            k += 1
        if depth != 0:
            break
        masked = masked[: ext_m.start()] + "None" + masked[k:]

    # String + number concatenation helper when `+` joins a `__STR_k__` with a non-string expr
    if "__STR_" in masked and "+" in masked:
        parts = _split_top_level(masked, "+")
        if len(parts) > 1:
            fixed_parts: list[str] = []
            for p in parts:
                ps = p.strip()
                if ps.startswith("__STR_") and ps.endswith("__"):
                    fixed_parts.append(ps)
                elif re.search(r"[+\-*/]", ps) or re.match(r"^[A-Za-z_][A-Za-z0-9_.\[\]()]*$", ps):
                    fixed_parts.append(f"str({ps})")
                else:
                    fixed_parts.append(ps)
            masked = " + ".join(fixed_parts)

    # Restore string literals
    for idx, py_lit in enumerate(placeholders):
        masked = masked.replace(f"__STR_{idx}__", py_lit)
    return masked


def _parse_call_stmt(stmt: str) -> tuple[str, list[str]] | None:
    m = re.match(r"^([A-Za-z_][A-Za-z0-9_.]*)\s*\((.*)\)$", stmt, re.DOTALL)
    if not m:
        return None
    name = m.group(1)
    args_str = m.group(2).strip()
    args = _split_top_level(args_str, ",") if args_str else []
    return name, args


_THRESHOLD_LUT_MAP = {
    "red": "image_processor.RED_LUT",
    "black & white": "image_processor.BLACK_AND_WHITE_LUT",
    "b&w": "image_processor.BLACK_AND_WHITE_LUT",
    "no update": "image_processor.NO_LUT_UPDATE",
    "over/under": "image_processor.OVER_UNDER_LUT",
}


def _translate_single_statement(stmt: str) -> list[str]:
    """Translate one semicolon-free IJ1 macro statement into Python lines."""
    s = stmt.strip()
    if not s:
        return []

    # Increment / decrement
    inc_m = re.match(r"^(?:\+\+([A-Za-z_]\w*)|([A-Za-z_]\w*)\+\+)$", s)
    if inc_m:
        var = inc_m.group(1) or inc_m.group(2)
        return [f"{var} += 1"]
    dec_m = re.match(r"^(?:--([A-Za-z_]\w*)|([A-Za-z_]\w*)--)$", s)
    if dec_m:
        var = dec_m.group(1) or dec_m.group(2)
        return [f"{var} -= 1"]

    # Variable declarations: `var a = 1, b = 2` or `var x`
    if re.match(r"^var\s+", s):
        decl_body = re.sub(r"^var\s+", "", s)
        lines: list[str] = []
        for item in _split_top_level(decl_body, ","):
            if "=" in item:
                lhs, rhs = item.split("=", 1)
                lines.append(f"{lhs.strip()} = {_translate_expr(rhs)}")
            else:
                lines.append(f"{item.strip()} = 0")
        return lines

    # `return ...`, `break`, `continue`
    if s == "return":
        return ["return"]
    if re.match(r"^return\s+", s):
        return [f"return {_translate_expr(s[6:])}"]
    if s == "break":
        return ["break"]
    if s == "continue":
        return ["continue"]

    # Known macro call translations
    parsed = _parse_call_stmt(s)
    if parsed is not None:
        fname, raw_args = parsed
        args = [_translate_expr(a) for a in raw_args]

        if fname == "setBatchMode":
            arg_desc = args[0] if args else "True"
            return [f"# setBatchMode({arg_desc})  # PyFiji runs headlessly by default"]

        if fname == "waitForUser":
            arg_desc = ", ".join(args) if args else ""
            return [f"# waitForUser({arg_desc})  # headless no-op"]

        if fname == "newImage" and len(args) >= 5:
            return [
                f"imp = IJ.create_image({args[0]}, {args[1]}, int({args[2]}), int({args[3]}), int({args[4]}))",
                "WindowManager.set_current_image(imp)",
            ]

        if fname == "open":
            if not args:
                return ["IJ.open()"]
            return [
                f"imp = api.open_image({args[0]})",
                "WindowManager.set_current_image(imp)",
            ]

        if fname == "selectWindow" and len(args) == 1:
            return [
                f"_win_imp = WindowManager.get_image_by_title({args[0]})",
                "if _win_imp is not None:",
                "    WindowManager.set_current_image(_win_imp)",
            ]

        if fname == "selectImage" and len(args) == 1:
            return [
                f"_win_imp = WindowManager.get_image(int({args[0]}))",
                "if _win_imp is not None:",
                "    WindowManager.set_current_image(_win_imp)",
            ]

        if fname == "close":
            if not args:
                return [
                    "_active = api.active_image()",
                    "if _active is not None:",
                    "    _active.close()",
                ]
            if args[0] in ("'*'", '"*"'):
                return ["WindowManager.close_all_windows()"]
            return [
                f"_target = WindowManager.get_image_by_title({args[0]})",
                "if _target is not None:",
                "    _target.close()",
            ]

        if fname == "makeRectangle" and len(args) >= 4:
            if len(args) >= 5:
                return [
                    "_active = api.active_image()",
                    "if _active is not None:",
                    f"    _active.set_roi(_roi.Roi(int({args[0]}), int({args[1]}), int({args[2]}), int({args[3]}), corner_diameter=int({args[4]})))",
                ]
            return [f"IJ.make_rectangle(int({args[0]}), int({args[1]}), int({args[2]}), int({args[3]}))"]

        if fname == "makeOval" and len(args) >= 4:
            return [
                "_active = api.active_image()",
                "if _active is not None:",
                f"    _active.set_roi(_roi.Roi(int({args[0]}), int({args[1]}), int({args[2]}), int({args[3]}), type=_roi.OVAL))",
            ]

        if fname == "makeLine" and len(args) >= 4:
            return [
                "_active = api.active_image()",
                "if _active is not None:",
                f"    _active.set_roi(_roi.line_roi(float({args[0]}), float({args[1]}), float({args[2]}), float({args[3]})))",
            ]

        if fname == "makePoint" and len(args) >= 2:
            return [
                "_active = api.active_image()",
                "if _active is not None:",
                f"    _active.set_roi(_roi.make_point_roi([float({args[0]})], [float({args[1]})]))",
            ]

        if fname == "setAutoThreshold":
            method_expr = args[0] if args else "None"
            return [f"IJ.set_auto_threshold(api.active_image(), {method_expr})"]

        if fname == "setMinAndMax" and len(args) >= 2:
            if len(args) >= 3:
                return [f"IJ.set_min_and_max(api.active_image(), float({args[0]}), float({args[1]}), int({args[2]}))"]
            return [f"IJ.set_min_and_max(api.active_image(), float({args[0]}), float({args[1]}))"]

        if fname == "resetMinAndMax":
            return ["api.active_image().reset_min_and_max()"]

        if fname == "setThreshold" and len(args) >= 2:
            lut_expr = "image_processor.RED_LUT"
            if len(args) >= 3:
                try:
                    mode_str = str(ast.literal_eval(args[2])).strip().lower()
                    lut_expr = _THRESHOLD_LUT_MAP.get(mode_str, "image_processor.RED_LUT")
                except Exception:
                    lut_expr = "image_processor.RED_LUT"
            return [f"api.active_image().set_threshold(float({args[0]}), float({args[1]}), {lut_expr})"]

        if fname == "resetThreshold":
            return ["api.active_image().reset_threshold()"]

        if fname in ("getDimensions", "Stack.getDimensions") and len(raw_args) >= 5:
            vars5 = ", ".join(v.strip() for v in raw_args[:5])
            return [f"{vars5} = api.active_image().dimensions()"]

        if fname == "Stack.setChannel" and len(args) == 1:
            return [
                "_cur = api.active_image()",
                f"_cur.set_position(int({args[0]}), _cur.position[1], _cur.position[2])",
            ]

        if fname == "Stack.setSlice" and len(args) == 1:
            return [
                "_cur = api.active_image()",
                f"_cur.set_position(_cur.position[0], int({args[0]}), _cur.position[2])",
            ]

        if fname == "Stack.setFrame" and len(args) == 1:
            return [
                "_cur = api.active_image()",
                f"_cur.set_position(_cur.position[0], _cur.position[1], int({args[0]}))",
            ]

        if fname == "Stack.setPosition" and len(args) >= 3:
            return [f"api.active_image().set_position(int({args[0]}), int({args[1]}), int({args[2]}))"]

        if fname == "Stack.getPosition" and len(raw_args) >= 3:
            vars3 = ", ".join(v.strip() for v in raw_args[:3])
            return [f"{vars3} = api.active_image().position"]

        if fname == "getStatistics" and len(raw_args) >= 1:
            stat_attrs = (
                "_st.area",
                "_st.mean",
                "_st.min",
                "_st.max",
                "_st.std_dev",
                "list(_st.histogram)",
            )
            lines = ["_st = api.active_image().get_statistics()"]
            for vname, attr_expr in zip(raw_args, stat_attrs, strict=False):
                lines.append(f"{vname.strip()} = {attr_expr}")
            return lines

        if fname in ("getBoundingRect", "Roi.getBounds") and len(raw_args) >= 4:
            vars4 = ", ".join(v.strip() for v in raw_args[:4])
            return [
                "_roi_cur = api.active_image().roi",
                f"{vars4} = _roi_cur.bounds_rect() if _roi_cur is not None else (0, 0, api.active_image().width, api.active_image().height)",
            ]

        if fname == "setOption" and len(args) >= 1:
            state_expr = f"bool({args[1]})" if len(args) >= 2 else "True"
            opt_lit: str | None = None
            try:
                opt_lit = str(ast.literal_eval(args[0]))
            except Exception:
                opt_lit = None
            if opt_lit is not None and "black" in opt_lit.lower():
                return [f"prefs.set_black_background({state_expr})"]
            if opt_lit is not None:
                escaped = opt_lit.replace('"', '\\"')
                if len(args) >= 2 and args[1] in ("True", "False"):
                    b_lit = "true" if args[1] == "True" else "false"
                    macro_call = f'setOption("{escaped}", {b_lit});'
                    return [f"IJ.run_macro({macro_call!r})"]
            dq = '"'
            esc_dq = '\\"'
            return [
                f"_opt_name = str({args[0]}).replace({dq!r}, {esc_dq!r})",
                f"_opt_flag = 'true' if {state_expr} else 'false'",
                "IJ.run_macro(f'setOption(\"{_opt_name}\", {_opt_flag});')",
            ]

        if fname == "run" and len(args) >= 1:
            cmd_arg = args[0]
            cmd_lower = ""
            try:
                cmd_lower = str(ast.literal_eval(cmd_arg)).strip().lower()
            except Exception:
                cmd_lower = ""
            if cmd_lower == "duplicate...":
                opts_lit: str | None = None
                if len(args) >= 2:
                    try:
                        opts_lit = str(ast.literal_eval(args[1]))
                    except Exception:
                        opts_lit = None
                else:
                    opts_lit = ""
                if opts_lit is not None and not re.search(
                    r"\b(?:range|channels|slices|frames)=", opts_lit, re.IGNORECASE
                ):
                    lines = ["imp = api.active_image().duplicate()"]
                    t_match = re.search(r"title=\[([^\]]+)\]|title=([^\s]+)", opts_lit)
                    if t_match:
                        new_title = t_match.group(1) or t_match.group(2)
                        lines.append(f"imp.set_title({new_title!r})")
                    lines.append("WindowManager.set_current_image(imp)")
                    return lines
                out = [f"api.run({cmd_arg}, {args[1]})" if len(args) >= 2 else f"api.run({cmd_arg})"]
                out.append("imp = api.active_image()")
                return out

            is_measure = cmd_lower in ("measure", "analyze particles...")
            if len(args) >= 2:
                out = [f"api.run({cmd_arg}, {args[1]})"]
            else:
                out = [f"api.run({cmd_arg})"]
            if is_measure:
                out.append("results = api.results_to_dicts()")
            return out

        if fname == "saveAs" and len(args) >= 1:
            if len(args) >= 2:
                return [f"IJ.save_as(api.active_image(), {args[0]}, {args[1]})"]
            return ["api.run('Save')"]

        if fname == "save" and len(args) >= 1:
            return [f"IJ.save_as(api.active_image(), 'Tiff', {args[0]})"]

        if fname == "rename" and len(args) == 1:
            return [f"api.active_image().set_title({args[0]})"]

        if fname == "print":
            return [f"print({', '.join(args)})"]

        if fname in ("log", "IJ.log") and len(args) >= 1:
            return [f"IJ.log(str({args[0]}))"]

        if fname == "setSlice" and len(args) == 1:
            return [f"api.active_image().set_slice(int({args[0]}))"]

        if fname == "setPixel" and len(args) >= 3:
            return [f"api.active_image().plane()[int({args[1]}), int({args[0]})] = {args[2]}"]

        if fname == "wait" and len(args) == 1:
            return [f"IJ.wait(int({args[0]}))"]

        if fname == "roiManager" and len(args) >= 1:
            if len(args) >= 2:
                return [f"RoiManager.get_roi_manager().run_command({args[0]}, {args[1]})"]
            return [f"RoiManager.get_roi_manager().run_command({args[0]})"]

        if fname == "File.makeDirectory" and len(args) == 1:
            return [f"os.makedirs({args[0]}, exist_ok=True)"]

        if fname == "File.delete" and len(args) == 1:
            return [f"os.remove({args[0]}) if os.path.isfile({args[0]}) else None"]

        if fname == "File.saveString" and len(args) >= 2:
            return [f"IJ.save_string(str({args[0]}), {args[1]})"]

        if fname == "Array.sort" and len(raw_args) == 1:
            return [f"{raw_args[0].strip()}.sort()"]

        if fname == "Array.reverse" and len(raw_args) == 1:
            return [f"{raw_args[0].strip()}.reverse()"]

        if fname == "Array.fill" and len(args) >= 2:
            target_arr = raw_args[0].strip()
            return [f"{target_arr}[:] = [{args[1]}] * len({target_arr})"]

        if fname == "Array.print" and len(args) == 1:
            return [f"print({args[0]})"]

        if fname == "Array.getStatistics" and len(raw_args) >= 5:
            arr_expr = args[0]
            mn_v, mx_v, mean_v, sd_v = (v.strip() for v in raw_args[1:5])
            return [
                f"_arr_vals = [float(_v) for _v in {arr_expr}]",
                f"{mn_v} = min(_arr_vals) if _arr_vals else 0.0",
                f"{mx_v} = max(_arr_vals) if _arr_vals else 0.0",
                f"{mean_v} = (sum(_arr_vals) / len(_arr_vals)) if _arr_vals else 0.0",
                f"{sd_v} = (sum((_v - {mean_v}) ** 2 for _v in _arr_vals) / max(len(_arr_vals) - 1, 1)) ** 0.5 if len(_arr_vals) > 1 else 0.0",
            ]

        if fname.startswith("Ext."):
            return [f"# {s}"]

        if fname == "runMacro" and len(args) >= 1:
            if len(args) >= 2:
                return [f"IJ.run_macro({args[0]}, {args[1]})"]
            return [f"IJ.run_macro({args[0]})"]

    # Assignment statement `lhs = rhs` (or `+=`, `-=`, `*=`, `/=`)
    assign_m = re.match(r"^([A-Za-z_][A-Za-z0-9_\[\].]*)\s*(\+=|-=|\*=|/=|=)\s*(.+)$", s)
    if assign_m:
        lhs, op, rhs = assign_m.group(1), assign_m.group(2), assign_m.group(3)
        return [f"{lhs} {op} {_translate_expr(rhs)}"]

    # Fallback: try as expression, else comment safely so `ast.parse` always succeeds
    candidate = _translate_expr(s)
    try:
        ast.parse(candidate)
        return [candidate]
    except SyntaxError:
        return [f"# TODO (untranslated IJ1 macro): {s}"]


def _extract_paren_header(stmt: str, keyword: str) -> tuple[str, str] | None:
    """Parse `<keyword> (<inside>) <rest>` respecting nested parens and quotes."""
    m = re.match(rf"^{keyword}\s*\(", stmt)
    if not m:
        return None
    i = m.end()
    n = len(stmt)
    depth = 1
    quote: str | None = None
    escaped = False
    while i < n and depth > 0:
        ch = stmt[i]
        if escaped:
            escaped = False
            i += 1
            continue
        if quote is not None:
            if ch == "\\":
                escaped = True
            elif ch == quote:
                quote = None
            i += 1
            continue
        if ch in ('"', "'"):
            quote = ch
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return stmt[m.end() : i].strip(), stmt[i + 1 :].strip()
        i += 1
    return None


def _translate_for_header(header: str) -> tuple[str | None, str, str | None]:
    """Return `(init_stmt_or_none, loop_header, post_step_or_none)` for a C-style `for`."""
    parts = _split_top_level(header, ";")
    if len(parts) != 3:
        return None, f"# for ({header})", None
    init_s, cond_s, step_s = [p.strip() for p in parts]

    # Recognize `i = 0; i < N; i++` -> `for i in range(0, int(N)):`
    m_init = re.match(r"^(?:var\s+)?([A-Za-z_]\w*)\s*=\s*(.+)$", init_s)
    m_cond = re.match(r"^([A-Za-z_]\w*)\s*(<=|<)\s*(.+)$", cond_s)
    m_step = re.match(r"^(?:\+\+([A-Za-z_]\w*)|([A-Za-z_]\w*)\+\+|([A-Za-z_]\w*)\s*\+=\s*1)$", step_s)
    if m_init and m_cond and m_step:
        v1 = m_init.group(1)
        v2 = m_cond.group(1)
        v3 = m_step.group(1) or m_step.group(2) or m_step.group(3)
        if v1 == v2 == v3:
            start_expr = _translate_expr(m_init.group(2))
            stop_expr = _translate_expr(m_cond.group(3))
            if m_cond.group(2) == "<=":
                stop_expr = f"({stop_expr}) + 1"
            if start_expr == "0":
                return None, f"for {v1} in range(int({stop_expr})):", None
            return None, f"for {v1} in range(int({start_expr}), int({stop_expr})):", None

    init_py = "; ".join(_translate_single_statement(init_s)) if init_s else None
    cond_py = _translate_expr(cond_s) if cond_s else "True"
    step_py = "; ".join(_translate_single_statement(step_s)) if step_s else None
    return init_py, f"while {cond_py}:", step_py


def macro_to_python(macro_code: str) -> str:
    """Translate an ImageJ 1.x `.ijm` macro string into executable Fijera Python code.

    Uses `from fijera import api` (plus targeted `fijera.ij1` imports only when needed),
    converts `//` and `/* ... */` comments to `#` comments, strips trailing semicolons,
    handles string escaping, translates common recorded macro calls (`newImage`, `open`,
    `selectWindow`, `close`, `makeRectangle`, `makeOval`, `setAutoThreshold`,
    `setMinAndMax`, `setThreshold`, `run`, `saveAs`, `rename`, `print`, `getDimensions`,
    `Stack.*`, `getStatistics`, `getBoundingRect`, `Roi.getBounds`, `Array.*`, `File.*`,
    `String.*`, `setOption`, `waitForUser`, `Ext.*`, etc.), and guarantees
    `ast.parse(output)` succeeds.
    """
    tokens = _split_macro_statements(macro_code)
    body_lines: list[str] = []
    indent = 0
    block_stack: list[dict[str, Any]] = []

    def _emit(line: str, extra_indent: int = 0) -> None:
        pad = "    " * (indent + extra_indent)
        body_lines.append(f"{pad}{line}" if line else "")

    def _mark_has_code() -> None:
        if block_stack:
            block_stack[-1]["has_code"] = True

    idx = 0
    while idx < len(tokens):
        kind, text = tokens[idx]

        if kind == "comment":
            _emit(f"# {text}" if text else "#")
            idx += 1
            continue

        if kind == "block_open":
            if not block_stack or block_stack[-1].get("opened"):
                # Standalone `{ ... }` scope block
                block_stack.append({"opened": True, "has_code": False, "post_step": None})
            else:
                block_stack[-1]["opened"] = True
            idx += 1
            continue

        if kind == "block_close":
            if block_stack:
                info = block_stack.pop()
                if not info["has_code"]:
                    _emit("pass")
                if info.get("post_step"):
                    _emit(info["post_step"])
                indent = max(0, indent - 1)
            idx += 1
            continue

        # `else` / `else if (...)`
        if text == "else" or text.startswith("else "):
            rest = text[4:].strip()
            if rest.startswith("if"):
                hdr = _extract_paren_header(rest, "if")
                if hdr is not None:
                    cond_str, inline_rest = hdr
                    _emit(f"elif {_translate_expr(cond_str)}:")
                    indent += 1
                    has_brace = idx + 1 < len(tokens) and tokens[idx + 1][0] == "block_open"
                    if inline_rest:
                        for ln in _translate_single_statement(inline_rest):
                            _emit(ln)
                        indent = max(0, indent - 1)
                    elif has_brace:
                        block_stack.append({"opened": False, "has_code": False, "post_step": None})
                    else:
                        block_stack.append({"opened": True, "has_code": False, "single": True, "post_step": None})
                    idx += 1
                    continue
            _emit("else:")
            indent += 1
            has_brace = idx + 1 < len(tokens) and tokens[idx + 1][0] == "block_open"
            if rest:
                for ln in _translate_single_statement(rest):
                    _emit(ln)
                indent = max(0, indent - 1)
            elif has_brace:
                block_stack.append({"opened": False, "has_code": False, "post_step": None})
            else:
                block_stack.append({"opened": True, "has_code": False, "single": True, "post_step": None})
            idx += 1
            continue

        # `if (...)`
        if re.match(r"^if\s*\(", text):
            hdr = _extract_paren_header(text, "if")
            if hdr is not None:
                cond_str, inline_rest = hdr
                _mark_has_code()
                _emit(f"if {_translate_expr(cond_str)}:")
                indent += 1
                has_brace = idx + 1 < len(tokens) and tokens[idx + 1][0] == "block_open"
                if inline_rest:
                    for ln in _translate_single_statement(inline_rest):
                        _emit(ln)
                    indent = max(0, indent - 1)
                elif has_brace:
                    block_stack.append({"opened": False, "has_code": False, "post_step": None})
                else:
                    block_stack.append({"opened": True, "has_code": False, "single": True, "post_step": None})
                idx += 1
                continue

        # `while (...)`
        if re.match(r"^while\s*\(", text):
            hdr = _extract_paren_header(text, "while")
            if hdr is not None:
                cond_str, inline_rest = hdr
                _mark_has_code()
                _emit(f"while {_translate_expr(cond_str)}:")
                indent += 1
                has_brace = idx + 1 < len(tokens) and tokens[idx + 1][0] == "block_open"
                if inline_rest:
                    for ln in _translate_single_statement(inline_rest):
                        _emit(ln)
                    indent = max(0, indent - 1)
                elif has_brace:
                    block_stack.append({"opened": False, "has_code": False, "post_step": None})
                else:
                    block_stack.append({"opened": True, "has_code": False, "single": True, "post_step": None})
                idx += 1
                continue

        # `for (...)`
        if re.match(r"^for\s*\(", text):
            hdr = _extract_paren_header(text, "for")
            if hdr is not None:
                for_body, inline_rest = hdr
                _mark_has_code()
                init_py, loop_hdr, post_step = _translate_for_header(for_body)
                if init_py:
                    _emit(init_py)
                _emit(loop_hdr)
                indent += 1
                has_brace = idx + 1 < len(tokens) and tokens[idx + 1][0] == "block_open"
                if inline_rest:
                    for ln in _translate_single_statement(inline_rest):
                        _emit(ln)
                    if post_step:
                        _emit(post_step)
                    indent = max(0, indent - 1)
                elif has_brace:
                    block_stack.append({"opened": False, "has_code": False, "post_step": post_step})
                else:
                    block_stack.append({"opened": True, "has_code": False, "single": True, "post_step": post_step})
                idx += 1
                continue

        # `function name(params)`
        if re.match(r"^function\s+[A-Za-z_]\w*\s*\(", text):
            fm = re.match(r"^function\s+([A-Za-z_]\w*)\s*\(([^)]*)\)$", text)
            if fm:
                _mark_has_code()
                _emit(f"def {fm.group(1)}({fm.group(2).strip()}):")
                indent += 1
                block_stack.append({"opened": False, "has_code": False, "post_step": None})
                idx += 1
                continue

        # Regular statement
        py_lines = _translate_single_statement(text)
        has_executable = any(ln.strip() and not ln.strip().startswith("#") for ln in py_lines)
        for ln in py_lines:
            _emit(ln)
        if has_executable:
            _mark_has_code()
        if block_stack and block_stack[-1].get("single"):
            info = block_stack.pop()
            if not info["has_code"]:
                _emit("pass")
            if info.get("post_step"):
                _emit(info["post_step"])
            indent = max(0, indent - 1)
        idx += 1

    while block_stack:
        info = block_stack.pop()
        if not info["has_code"]:
            _emit("pass")
        if info.get("post_step"):
            _emit(info["post_step"])
        indent = max(0, indent - 1)

    body = "\n".join(body_lines)
    imports = ["from fijera import api"]
    if "os." in body:
        imports.insert(0, "import os")
    ij1_names: list[str] = []
    if "analyzer." in body:
        ij1_names.append("analyzer")
    if "_ij_mod." in body:
        ij1_names.append("ij as _ij_mod")
    if "image_processor." in body:
        ij1_names.append("image_processor")
    if "prefs." in body:
        ij1_names.append("prefs")
    if "_roi." in body:
        ij1_names.append("roi as _roi")
    if ij1_names:
        imports.append(f"from fijera.ij1 import {', '.join(ij1_names)}")
    if "IJ." in body:
        imports.append("from fijera.ij1.ij import IJ")
    if "RoiManager." in body:
        imports.append("from fijera.ij1.roi_manager import RoiManager")
    if "WindowManager." in body:
        imports.append("from fijera.ij1.window_manager import WindowManager")

    full_code = "\n".join(imports) + ("\n\n" + body if body else "\n")
    if not full_code.endswith("\n"):
        full_code += "\n"

    # Guarantee ast.parse succeeds without breaking compound headers or indentation
    try:
        ast.parse(full_code)
    except SyntaxError:
        safe_lines: list[str] = [*list(imports), ""]
        open_blocks: list[tuple[int, bool]] = []
        prev_block_kind: dict[int, str] = {}
        skip_deeper_than: int | None = None
        for ln in body_lines:
            stripped = ln.strip()
            if not stripped or stripped.startswith("#"):
                safe_lines.append(ln)
                continue
            cur_indent = len(ln) - len(ln.lstrip(" "))
            if skip_deeper_than is not None:
                if cur_indent > skip_deeper_than:
                    safe_lines.append(f"{' ' * cur_indent}# {stripped}")
                    continue
                skip_deeper_than = None
            while open_blocks and cur_indent <= open_blocks[-1][0]:
                hdr_ind, has_body = open_blocks.pop()
                if not has_body:
                    safe_lines.append(f"{' ' * (hdr_ind + 4)}pass")
            for k in [k for k in prev_block_kind if k > cur_indent]:
                del prev_block_kind[k]
            expected_indent = (open_blocks[-1][0] + 4) if open_blocks else 0
            if cur_indent > expected_indent:
                safe_lines.append(f"{' ' * expected_indent}# {stripped}")
                continue
            is_header = stripped.endswith(":")
            m_clause = re.match(r"^(elif\b|else\s*:|except\b|finally\s*:)", stripped)
            clause_kw = m_clause.group(1).split(":")[0].strip() if m_clause else None
            valid = False
            if is_header:
                prev_kind = prev_block_kind.get(cur_indent)
                if clause_kw is not None:
                    if clause_kw == "elif" and prev_kind == "if":
                        probe = f"if True:\n    pass\n{stripped}\n    pass\n"
                    elif clause_kw == "else" and prev_kind in ("if", "loop", "except"):
                        probe = f"if True:\n    pass\n{stripped}\n    pass\n"
                    elif clause_kw == "except" and prev_kind in ("try", "except"):
                        probe = f"try:\n    pass\n{stripped}\n    pass\n"
                    elif clause_kw == "finally" and prev_kind in ("try", "except", "try_else"):
                        probe = f"try:\n    pass\n{stripped}\n    pass\n"
                    else:
                        probe = None
                else:
                    probe = f"{stripped}\n    pass\n"
                if probe is not None:
                    try:
                        ast.parse(probe)
                        valid = True
                    except SyntaxError:
                        valid = False
            else:
                try:
                    ast.parse(stripped)
                    valid = True
                except SyntaxError:
                    valid = False
            if valid:
                if open_blocks and clause_kw is None:
                    open_blocks[-1] = (open_blocks[-1][0], True)
                safe_lines.append(ln)
                if is_header:
                    open_blocks.append((cur_indent, False))
                    if re.match(r"^(?:if|elif)\b", stripped):
                        prev_block_kind[cur_indent] = "if"
                    elif re.match(r"^(?:for|while)\b", stripped):
                        prev_block_kind[cur_indent] = "loop"
                    elif re.match(r"^try\s*:", stripped):
                        prev_block_kind[cur_indent] = "try"
                    elif re.match(r"^except\b", stripped):
                        prev_block_kind[cur_indent] = "except"
                    elif clause_kw == "else" and prev_block_kind.get(cur_indent) == "except":
                        prev_block_kind[cur_indent] = "try_else"
                    else:
                        prev_block_kind.pop(cur_indent, None)
                else:
                    prev_block_kind.pop(cur_indent, None)
            else:
                safe_lines.append(f"{' ' * cur_indent}# {stripped}")
                if is_header:
                    skip_deeper_than = cur_indent
                    if clause_kw is None or clause_kw in ("else", "finally"):
                        prev_block_kind.pop(cur_indent, None)
        while open_blocks:
            hdr_ind, has_body = open_blocks.pop()
            if not has_body:
                safe_lines.append(f"{' ' * (hdr_ind + 4)}pass")
        full_code = "\n".join(safe_lines) + "\n"
        try:
            ast.parse(full_code)
        except SyntaxError:
            full_code = "\n".join([*list(imports), "", *(f"# {ln}" for ln in body_lines)]) + "\n"
            ast.parse(full_code)

    return full_code
