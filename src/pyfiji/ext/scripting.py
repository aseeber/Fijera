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
import datetime
import importlib
import inspect
import math
import os
import pathlib
import random as _py_random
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
    "install_bioformats_ext",
    "macro_extension",
    "macro_to_pipeline_yaml",
    "macro_to_python",
    "parse_script_parameters",
    "preprocess_macro_parameters",
    "register_python_extensions",
    "run_fiji_python",
    "uninstall_bioformats_ext",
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
# 2. Virtual `java.awt.Color` / `java.io.File` shims & `run_fiji_python`
# ---------------------------------------------------------------------------


def _clamp_u8(val: int | float) -> int:
    return max(0, min(255, int(round(val))))


class _JavaColor(tuple):
    """Minimal `java.awt.Color` shim compatible with `ij` / `pyfiji.ij1` `(r, g, b)` tuples."""

    _alpha: int

    def __new__(cls, *args: Any) -> _JavaColor:
        r, g, b, a = 0, 0, 0, 255
        if len(args) == 1:
            val = args[0]
            if isinstance(val, _JavaColor):
                r, g, b, a = val[0], val[1], val[2], val._alpha
            elif isinstance(val, (tuple, list)) and len(val) in (3, 4):
                r, g, b = _clamp_u8(val[0]), _clamp_u8(val[1]), _clamp_u8(val[2])
                a = _clamp_u8(val[3]) if len(val) == 4 else 255
            elif isinstance(val, int) and not isinstance(val, bool):
                r = (val >> 16) & 0xFF
                g = (val >> 8) & 0xFF
                b = val & 0xFF
                a = 255
            else:
                raise TypeError(f"java.awt.Color unsupported argument: {val!r}")
        elif len(args) == 2:
            rgba = int(args[0])
            has_alpha = bool(args[1])
            r = (rgba >> 16) & 0xFF
            g = (rgba >> 8) & 0xFF
            b = rgba & 0xFF
            a = ((rgba >> 24) & 0xFF) if has_alpha else 255
        elif len(args) in (3, 4):
            all_float = all(isinstance(v, float) for v in args)
            if all_float and all(0.0 <= float(v) <= 1.0 for v in args):
                r = _clamp_u8(float(args[0]) * 255.0)
                g = _clamp_u8(float(args[1]) * 255.0)
                b = _clamp_u8(float(args[2]) * 255.0)
                a = _clamp_u8(float(args[3]) * 255.0) if len(args) == 4 else 255
            else:
                r = _clamp_u8(args[0])
                g = _clamp_u8(args[1])
                b = _clamp_u8(args[2])
                a = _clamp_u8(args[3]) if len(args) == 4 else 255
        else:
            raise TypeError(f"java.awt.Color expects 1 to 4 arguments, got {len(args)}")
        obj = super().__new__(cls, (r, g, b))
        obj._alpha = a
        return obj

    def getRed(self) -> int:
        return int(self[0])

    def getGreen(self) -> int:
        return int(self[1])

    def getBlue(self) -> int:
        return int(self[2])

    def getAlpha(self) -> int:
        return int(self._alpha)

    def getRGB(self) -> int:
        val = (
            ((self._alpha & 0xFF) << 24)
            | ((int(self[0]) & 0xFF) << 16)
            | ((int(self[1]) & 0xFF) << 8)
            | (int(self[2]) & 0xFF)
        )
        # Signed 32-bit Java int semantics
        return val - 0x100000000 if val >= 0x80000000 else val

    def darker(self) -> _JavaColor:
        factor = 0.7
        return _JavaColor(
            max(int(self[0] * factor), 0),
            max(int(self[1] * factor), 0),
            max(int(self[2] * factor), 0),
            self._alpha,
        )

    def brighter(self) -> _JavaColor:
        factor = 0.7
        r, g, b = int(self[0]), int(self[1]), int(self[2])
        if r == 0 and g == 0 and b == 0:
            i = int(1.0 / (1.0 - factor))
            return _JavaColor(i, i, i, self._alpha)
        i = int(1.0 / (1.0 - factor))
        if 0 < r < i:
            r = i
        if 0 < g < i:
            g = i
        if 0 < b < i:
            b = i
        return _JavaColor(
            min(int(r / factor), 255),
            min(int(g / factor), 255),
            min(int(b / factor), 255),
            self._alpha,
        )

    @staticmethod
    def decode(nm: str) -> _JavaColor:
        s = str(nm).strip()
        if s.startswith("#"):
            return _JavaColor(int(s[1:], 16))
        if s.lower().startswith("0x"):
            return _JavaColor(int(s, 16))
        from pyfiji.ij1 import colors as ij1_colors

        rgb = ij1_colors.decode(s, None)
        if rgb is not None:
            return _JavaColor(rgb[0], rgb[1], rgb[2])
        return _JavaColor(int(s, 0))

    def __eq__(self, other: object) -> bool:
        if isinstance(other, _JavaColor):
            return (
                int(self[0]) == int(other[0])
                and int(self[1]) == int(other[1])
                and int(self[2]) == int(other[2])
                and self._alpha == other._alpha
            )
        return super().__eq__(other)

    def __hash__(self) -> int:
        return hash((int(self[0]), int(self[1]), int(self[2]), self._alpha))

    def __repr__(self) -> str:
        if self._alpha == 255:
            return f"java.awt.Color[r={self[0]},g={self[1]},b={self[2]}]"
        return f"java.awt.Color[r={self[0]},g={self[1]},b={self[2]},a={self._alpha}]"


for _cname, _calias, _crgb in (
    ("WHITE", "white", (255, 255, 255)),
    ("LIGHT_GRAY", "lightGray", (192, 192, 192)),
    ("GRAY", "gray", (128, 128, 128)),
    ("DARK_GRAY", "darkGray", (64, 64, 64)),
    ("BLACK", "black", (0, 0, 0)),
    ("RED", "red", (255, 0, 0)),
    ("PINK", "pink", (255, 175, 175)),
    ("ORANGE", "orange", (255, 200, 0)),
    ("YELLOW", "yellow", (255, 255, 0)),
    ("GREEN", "green", (0, 255, 0)),
    ("MAGENTA", "magenta", (255, 0, 255)),
    ("CYAN", "cyan", (0, 255, 255)),
    ("BLUE", "blue", (0, 0, 255)),
):
    _cinst = _JavaColor(*_crgb)
    setattr(_JavaColor, _cname, _cinst)
    setattr(_JavaColor, _calias, _cinst)


class _JavaFile(os.PathLike[str]):
    """Minimal `java.io.File` shim implementing `os.PathLike` for Fiji Jython scripts."""

    separator: str = os.sep
    separatorChar: str = os.sep
    pathSeparator: str = os.pathsep
    pathSeparatorChar: str = os.pathsep

    def __init__(self, pathname: str | os.PathLike[str] | None, child: str | None = None) -> None:
        if child is not None:
            parent_str = "" if pathname is None else os.fspath(pathname)
            self._path = os.path.join(parent_str, str(child)) if parent_str else str(child)
        elif pathname is None:
            self._path = ""
        else:
            self._path = os.fspath(pathname) if isinstance(pathname, os.PathLike) else str(pathname)

    def __fspath__(self) -> str:
        return self._path

    def __str__(self) -> str:
        return self._path

    def toString(self) -> str:
        return self._path

    def getPath(self) -> str:
        return self._path

    def getAbsolutePath(self) -> str:
        return os.path.abspath(self._path)

    def getCanonicalPath(self) -> str:
        return os.path.realpath(self._path)

    def getName(self) -> str:
        cleaned = self._path.rstrip("/\\")
        if not cleaned:
            return ""
        return os.path.basename(cleaned)

    def getParent(self) -> str | None:
        cleaned = self._path.rstrip("/\\")
        if not cleaned:
            return None
        parent = os.path.dirname(cleaned)
        return parent if parent and parent != cleaned else None

    def getParentFile(self) -> _JavaFile | None:
        parent = self.getParent()
        return _JavaFile(parent) if parent is not None else None

    def exists(self) -> bool:
        return bool(self._path) and os.path.exists(self._path)

    def isFile(self) -> bool:
        return bool(self._path) and os.path.isfile(self._path)

    def isDirectory(self) -> bool:
        return bool(self._path) and os.path.isdir(self._path)

    def isAbsolute(self) -> bool:
        return os.path.isabs(self._path)

    def canRead(self) -> bool:
        return self.exists() and os.access(self._path, os.R_OK)

    def canWrite(self) -> bool:
        return self.exists() and os.access(self._path, os.W_OK)

    def length(self) -> int:
        try:
            return os.path.getsize(self._path) if os.path.isfile(self._path) else 0
        except OSError:
            return 0

    def mkdir(self) -> bool:
        try:
            os.mkdir(self._path)
            return True
        except OSError:
            return False

    def mkdirs(self) -> bool:
        if self.isDirectory():
            return False
        try:
            os.makedirs(self._path, exist_ok=True)
            return True
        except OSError:
            return False

    def delete(self) -> bool:
        try:
            if os.path.isdir(self._path):
                os.rmdir(self._path)
                return True
            if os.path.exists(self._path):
                os.remove(self._path)
                return True
            return False
        except OSError:
            return False

    def createNewFile(self) -> bool:
        if os.path.exists(self._path):
            return False
        try:
            with open(self._path, "xb"):
                pass
            return True
        except OSError:
            return False

    def renameTo(self, dest: str | os.PathLike[str]) -> bool:
        try:
            os.rename(self._path, os.fspath(dest))
            return True
        except OSError:
            return False

    def list(self) -> list[str] | None:
        if not self.isDirectory():
            return None
        return sorted(os.listdir(self._path))

    def listFiles(self) -> Sequence[_JavaFile] | None:
        names = self.list()
        if names is None:
            return None
        return [_JavaFile(self._path, name) for name in names]

    def toPath(self) -> pathlib.Path:
        return pathlib.Path(self._path)

    def __eq__(self, other: object) -> bool:
        if isinstance(other, _JavaFile):
            return os.path.normpath(self._path) == os.path.normpath(other._path)
        return False

    def __hash__(self) -> int:
        return hash(os.path.normpath(self._path))

    def __repr__(self) -> str:
        return f"java.io.File({self._path!r})"


def _build_java_virtual_modules() -> dict[str, types.ModuleType]:
    """Create fresh scoped `java`, `java.awt`, and `java.io` virtual modules."""
    java_mod = types.ModuleType("java")
    java_mod.__path__ = []
    awt_mod = types.ModuleType("java.awt")
    awt_mod.Color = _JavaColor  # type: ignore[attr-defined]
    io_mod = types.ModuleType("java.io")
    io_mod.File = _JavaFile  # type: ignore[attr-defined]
    java_mod.awt = awt_mod  # type: ignore[attr-defined]
    java_mod.io = io_mod  # type: ignore[attr-defined]
    return {
        "java": java_mod,
        "java.awt": awt_mod,
        "java.io": io_mod,
    }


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
    if declared_type.lower().rstrip("[]") == "file":
        if val is None:
            return None
        return val if isinstance(val, _JavaFile) else _JavaFile(val)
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
    saved_java_modules = {
        k: v for k, v in sys.modules.items() if k == "java" or k.startswith("java.")
    }
    had_canonical_ij = "ij" in saved_ij_modules and _is_canonical_ij_module(
        saved_ij_modules["ij"]
    )
    if not had_canonical_ij:
        for key in list(saved_ij_modules):
            sys.modules.pop(key, None)

    for key in list(saved_java_modules):
        sys.modules.pop(key, None)
    sys.modules.update(_build_java_virtual_modules())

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
            elif ptype.lower().rstrip("[]") == "file":
                ns[name] = _JavaFile("")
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
        exec(compiled, ns)  # noqa: S102  # intentional user script execution engine
    finally:
        for key in [k for k in sys.modules if k == "java" or k.startswith("java.")]:
            sys.modules.pop(key, None)
        sys.modules.update(saved_java_modules)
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


_NON_DIALOG_PARAM_TYPES = frozenset(
    {"imageplus", "image_plus", "roi", "overlay", "resultstable", "calibration", "imagestack"}
)


def _format_ijm_literal(value: Any, declared_type: str = "") -> str:
    """Serialize a Python parameter value as an ImageJ 1.x macro literal."""
    tlow = declared_type.lower().rstrip("[]")
    if isinstance(value, bool) or tlow in _BOOL_TYPES:
        return "true" if bool(value) else "false"
    if isinstance(value, int) and not isinstance(value, bool):
        return str(value)
    if isinstance(value, float):
        if math.isnan(value):
            return "NaN"
        return repr(value)
    if value is None:
        if tlow in _INT_TYPES:
            return "0"
        if tlow in _FLOAT_TYPES:
            return "0.0"
        if tlow in _BOOL_TYPES:
            return "false"
        return '""'
    text = os.fspath(value) if isinstance(value, os.PathLike) else str(value)
    escaped = (
        text.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\r", "\\r")
        .replace("\t", "\\t")
    )
    return f'"{escaped}"'


def _strip_scijava_header_lines(code: str) -> tuple[str, bool]:
    """Remove `#@` SciJava parameter lines outside `/* ... */` block comments."""
    out_lines: list[str] = []
    removed = False
    in_block_comment = False
    for line in code.splitlines(keepends=True):
        stripped = line.lstrip()
        if in_block_comment:
            if "*/" in stripped:
                in_block_comment = False
            out_lines.append(line)
            continue
        if stripped.startswith("/*"):
            if "*/" not in stripped[2:]:
                in_block_comment = True
            out_lines.append(line)
            continue
        if stripped.startswith("#@"):
            removed = True
            continue
        out_lines.append(line)
    return "".join(out_lines), removed


def _resolve_scijava_inputs(
    inputs: Sequence[dict[str, Any]],
    *,
    arg: str = "",
    params: Mapping[str, Any] | None = None,
    interactive: bool | None = None,
) -> dict[str, Any]:
    """Resolve SciJava `#@` input values, prompting via `GenericDialog` only when interactive."""
    from pyfiji.ij1 import generic_dialog, macro
    from pyfiji.ij1.generic_dialog import GenericDialog
    from pyfiji.ij1.interpreter import MacroCanceled

    provided: dict[str, Any] = dict(params) if params is not None else {}
    arg_str = arg or ""
    if arg_str and "=" in arg_str:
        for p in inputs:
            name = p["name"]
            if name in provided:
                continue
            if re.search(rf"(?:^|\s){re.escape(name)}=", arg_str):
                val = macro.get_value(arg_str, name, None)
                if val is not None:
                    provided[name] = _coerce_param_value(val, p["type"])

    promptable = [
        p
        for p in inputs
        if p["type"].lower().rstrip("[]") not in _NON_DIALOG_PARAM_TYPES
        and p["name"] not in provided
        and "value" not in p["attrs"]
    ]

    if interactive is None:
        can_prompt = (not macro.batch_mode) and (generic_dialog.show_listener is not None)
    else:
        can_prompt = bool(interactive) and (generic_dialog.show_listener is not None)

    resolved: dict[str, Any] = {}
    if can_prompt and promptable:
        raw_measurer: Any = getattr(generic_dialog, "measurer", None)
        measurer = raw_measurer or (lambda text, *_a: len(str(text)) * 7)
        gd = GenericDialog("Script Parameters", measure=measurer)
        field_kinds: list[tuple[dict[str, Any], str]] = []
        for p in promptable:
            label = str(p["attrs"].get("label") or p["name"])
            tlow = p["type"].lower().rstrip("[]")
            choices = p["attrs"].get("choices")
            if isinstance(choices, (list, tuple)) and choices:
                items = [str(c) for c in choices]
                gd.add_choice(label, items, items[0])
                field_kinds.append((p, "choice"))
            elif tlow in _BOOL_TYPES:
                gd.add_checkbox(label, False)
                field_kinds.append((p, "bool"))
            elif tlow in _INT_TYPES:
                gd.add_numeric_field(label, 0, 0)
                field_kinds.append((p, "int"))
            elif tlow in _FLOAT_TYPES:
                gd.add_numeric_field(label, 0.0, 2)
                field_kinds.append((p, "float"))
            elif tlow == "file":
                gd.add_file_field(label, "")
                field_kinds.append((p, "string"))
            else:
                gd.add_string_field(label, "")
                field_kinds.append((p, "string"))
        gd.show_dialog()
        if gd.was_canceled:
            raise MacroCanceled()
        for p, kind in field_kinds:
            if kind == "choice":
                raw_val: Any = gd.get_next_choice()
            elif kind == "bool":
                raw_val = gd.get_next_boolean()
            elif kind == "int":
                raw_val = int(round(gd.get_next_number()))
            elif kind == "float":
                raw_val = float(gd.get_next_number())
            else:
                raw_val = gd.get_next_string()
            resolved[p["name"]] = _coerce_param_value(raw_val, p["type"])

    for p in inputs:
        name = p["name"]
        if name in resolved:
            continue
        tlow = p["type"].lower().rstrip("[]")
        if name in provided:
            resolved[name] = provided[name]
        elif p["default"] is not None:
            resolved[name] = p["default"]
        elif tlow in ("imageplus", "image_plus"):
            cur = WindowManager.current_image
            resolved[name] = cur
        elif tlow in _BOOL_TYPES:
            resolved[name] = False
        elif tlow in _INT_TYPES:
            resolved[name] = 0
        elif tlow in _FLOAT_TYPES:
            resolved[name] = 0.0
        elif tlow in _STR_TYPES:
            resolved[name] = ""
        else:
            resolved[name] = None
    return resolved


def preprocess_macro_parameters(
    code: str,
    arg: str = "",
    *,
    interactive: bool | None = None,
    params: Mapping[str, Any] | None = None,
) -> str:
    """Strip SciJava `#@` parameter headers from an `.ijm` macro and prepend variable bindings.

    Prompts via `GenericDialog` only when running interactively (`not macro.batch_mode`,
    `generic_dialog.show_listener` installed, and at least one promptable input has no
    `value=` default or override). Headless runs apply defaults silently.
    """
    if "#@" not in code:
        return code
    inputs, _outputs = parse_script_parameters(code)
    stripped, removed = _strip_scijava_header_lines(code)
    if not removed and not inputs:
        return code

    resolved = _resolve_scijava_inputs(
        inputs,
        arg=arg,
        params=params,
        interactive=interactive,
    )
    prologue_lines: list[str] = []
    for p in inputs:
        name = p["name"]
        ptype = p["type"]
        val = resolved.get(name)
        if ptype.lower().rstrip("[]") in ("imageplus", "image_plus"):
            title = val.title if isinstance(val, ImagePlus) else ("" if val is None else str(val))
            prologue_lines.append(f"var {name} = {_format_ijm_literal(title, 'string')};")
        else:
            prologue_lines.append(f"var {name} = {_format_ijm_literal(val, ptype)};")
    if not prologue_lines:
        return stripped
    return "\n".join(prologue_lines) + "\n" + stripped


def _preprocess_macro_runner_ijm(macro_code: str, arg: str = "") -> str:
    """Layer-B preprocessor hook installed on `macro_runner.macro_preprocessor_listener`."""
    return preprocess_macro_parameters(macro_code, arg or "")


def _surface_script_outputs(outputs: Mapping[str, Any], output_names: Sequence[str]) -> None:
    """Surface declared `#@output` values via `IJ.log`, `WindowManager`, and `ResultsTable`."""
    from pyfiji.ij1 import analyzer

    for name in output_names:
        val = outputs.get(name)
        if isinstance(val, ImagePlus):
            if WindowManager.get_image(val.id) is None:
                WindowManager.add_image(val)
            WindowManager.set_current_image(val)
            IJ.log(f"{name} = ImagePlus({val.title!r}, {val.width}x{val.height})")
        elif isinstance(val, ResultsTable):
            analyzer.set_results_table(val)
            IJ.log(f"{name} = ResultsTable(rows={val.size()})")
        else:
            IJ.log(f"{name} = {val}")


def _run_macro_runner_python(script: str, arg: str, filename: str) -> str | None:
    """Layer-B executor backing ``Macro_Runner.run_python`` via ``python_runner_listener``."""
    extra = _ij_script_globals()
    extra["__file__"] = filename
    inputs, output_names = parse_script_parameters(script)
    resolved_params: dict[str, Any] | None = None
    if inputs:
        resolved_params = _resolve_scijava_inputs(inputs, arg=arg)
    ns = run_fiji_python(script, arg=arg, extra_globals=extra, params=resolved_params)
    if output_names:
        _surface_script_outputs(ns, output_names)
    result = ns.get("result")
    return str(result) if result is not None else None


def install(menus=None) -> list[str]:
    """Install Layer-B Python script runner and `#@` macro preprocessor hooks on `macro_runner`."""
    from pyfiji.ij1 import macro_runner

    mr: Any = macro_runner
    mr.python_runner_listener = _run_macro_runner_python
    mr.macro_preprocessor_listener = _preprocess_macro_runner_ijm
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
        explicit_types: list[int] | None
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
    aliases: Sequence[str] = ("Python", "Fijera", "fijera", "PyFiji", "pyfiji", "PythonExtension"),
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

    uninstall_bioformats_ext()

    interp = Interpreter.get_instance()
    if interp is not None and interp.pgm is not None:
        interp.pgm.extensionRegistry = {}


# ---------------------------------------------------------------------------
# 3b. Opt-in Cleanroom Bio-Formats-Compatible `Ext.*` Bridge (Layer B)
# ---------------------------------------------------------------------------

_BIOFORMATS_EXT_PLUGIN_NAMES: tuple[str, ...] = (
    "Bio-Formats Macro Extensions",
    "loci.plugins.macro.LociFunctions",
    "BioFormats",
)
_BIOFORMATS_EXT_INSTANCE: PythonMacroExtension | None = None
_BIOFORMATS_REGISTERED_CMD: bool = False
_BIOFORMATS_PREV_CMD: Any = None


class _BioFormatsExtState:
    """Stateful session backing the opt-in Bio-Formats `Ext.*` macro extension bridge."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.current_id: str | None = None
        self.series: int = 0
        self.scenes: list[dict[str, Any]] = []
        self.meta: dict[str, Any] | None = None
        self.per_series_voxel: dict[int, tuple[float | None, float | None, float | None]] = {}

    def _load_per_series_voxels(self, path: str) -> None:
        """Inspect OME-XML per-series physical pixel sizes when available."""
        self.per_series_voxel.clear()
        p = pathlib.Path(path)
        if not p.is_file() or not p.name.lower().endswith((".ome.tif", ".ome.tiff", ".tif", ".tiff")):
            return
        try:
            import tifffile

            from pyfiji.ext import readers

            with tifffile.TiffFile(str(p)) as tif:
                ome_xml = tif.ome_metadata
            if not ome_xml:
                return
            root = readers._safe_parse_xml(ome_xml)
            idx = 0
            for el in root:
                tag = el.tag.rsplit("}", 1)[-1]
                if tag != "Image":
                    continue
                pixels = next((c for c in el if c.tag.rsplit("}", 1)[-1] == "Pixels"), None)
                if pixels is not None:
                    attrs = pixels.attrib

                    def _pf(key: str, _attrs: Mapping[str, str] = attrs) -> float | None:
                        raw = _attrs.get(key)
                        if raw is None:
                            return None
                        try:
                            val = float(raw)
                            return val if math.isfinite(val) and val > 0 else None
                        except ValueError:
                            return None

                    self.per_series_voxel[idx] = (
                        _pf("PhysicalSizeX"),
                        _pf("PhysicalSizeY"),
                        _pf("PhysicalSizeZ"),
                    )
                idx += 1
        except Exception:
            return

    def set_id(self, path: str) -> None:
        from pyfiji.ext import readers

        target = str(path)
        if not readers.is_ome_zarr_url(target) and not pathlib.Path(target).exists():
            raise FileNotFoundError(f"Bio-Formats Ext.setId: file not found: {target}")
        self.current_id = target
        self.series = 0
        self.scenes = readers.list_scenes(target)
        self.meta = readers.inspect_metadata(target)
        self._load_per_series_voxels(target)

    def _ensure_open(self) -> None:
        if self.current_id is None:
            raise RuntimeError("Bio-Formats Ext: no active file; call Ext.setId(path) first")

    def get_series_count(self) -> int:
        self._ensure_open()
        return max(1, len(self.scenes))

    def set_series(self, idx: int) -> None:
        self._ensure_open()
        count = self.get_series_count()
        i = int(idx)
        if i < 0 or i >= count:
            raise ValueError(f"Bio-Formats Ext.setSeries: index {i} out of range [0, {count})")
        self.series = i

    def get_series_name(self) -> str:
        self._ensure_open()
        if self.series < len(self.scenes):
            return str(self.scenes[self.series].get("name") or f"Series {self.series}")
        if self.meta:
            return str(self.meta.get("name") or f"Series {self.series}")
        return f"Series {self.series}"

    def _current_dims(self) -> dict[str, int]:
        self._ensure_open()
        dims: dict[str, Any] = {}
        if self.series < len(self.scenes):
            dims = dict(self.scenes[self.series].get("dims") or {})
        if not dims and self.meta:
            dims = dict(self.meta.get("dims") or {})
        return {
            "x": int(dims.get("x") or 1),
            "y": int(dims.get("y") or 1),
            "z": int(dims.get("z") or 1),
            "c": int(dims.get("c") or 1),
            "t": int(dims.get("t") or 1),
        }

    def get_size(self, axis: str) -> int:
        return self._current_dims()[axis]

    def get_physical_size(self, axis: str) -> float:
        self._ensure_open()
        axis_idx = {"x": 0, "y": 1, "z": 2}[axis]
        if self.series in self.per_series_voxel:
            val = self.per_series_voxel[self.series][axis_idx]
            if val is not None:
                return float(val)
        if self.meta and isinstance(self.meta.get("voxel_size"), Mapping):
            val = self.meta["voxel_size"].get(axis)
            if val is not None:
                return float(val)
        return float("nan")

    def open_image_plus(self, path: str | None = None) -> ImagePlus:
        from pyfiji.ext import readers

        target = str(path) if path else self.current_id
        if not target:
            raise RuntimeError("Bio-Formats Ext.openImagePlus: path required or call Ext.setId first")
        scene_arg: int | None = None
        if self.current_id is not None and os.path.normpath(target) == os.path.normpath(self.current_id):
            if self.series > 0 or len(self.scenes) > 1:
                scene_arg = self.series
        imp = readers.open_extra(target, scene=scene_arg)
        if imp is None:
            imp = IJ.open_image(target)
        if imp is None:
            raise RuntimeError(f"Bio-Formats Ext.openImagePlus: unable to open {target!r}")
        if WindowManager.get_image(imp.id) is None:
            WindowManager.add_image(imp)
        WindowManager.set_current_image(imp)
        return imp


_BIOFORMATS_STATE = _BioFormatsExtState()


def _build_bioformats_extension() -> PythonMacroExtension:
    """Construct the cleanroom Layer-B Bio-Formats-compatible `PythonMacroExtension`."""
    state = _BIOFORMATS_STATE
    out_num = MacroExtension.ARG_NUMBER | MacroExtension.ARG_OUTPUT
    out_str = MacroExtension.ARG_STRING | MacroExtension.ARG_OUTPUT

    def _set_id(path: str) -> None:
        state.set_id(path)

    def _get_series_count(out_box: list[Any]) -> float:
        val = float(state.get_series_count())
        out_box[0] = val
        return val

    def _set_series(idx: float) -> None:
        state.set_series(int(idx))

    def _get_series_name(out_box: list[Any]) -> str:
        val = state.get_series_name()
        out_box[0] = val
        return val

    def _mk_size_fn(axis: str) -> Callable[[list[Any]], float]:
        def _fn(out_box: list[Any]) -> float:
            val = float(state.get_size(axis))
            out_box[0] = val
            return val

        return _fn

    def _mk_phys_fn(axis: str) -> Callable[[list[Any]], float]:
        def _fn(out_box: list[Any]) -> float:
            val = state.get_physical_size(axis)
            out_box[0] = val
            return val

        return _fn

    def _open_image_plus(path: str | None = None) -> str:
        imp = state.open_image_plus(path)
        return imp.title or ""

    def _close() -> None:
        state.reset()

    return PythonMacroExtension(
        {
            "setId": (_set_id, [MacroExtension.ARG_STRING]),
            "getSeriesCount": (_get_series_count, [out_num]),
            "setSeries": (_set_series, [MacroExtension.ARG_NUMBER]),
            "getSeriesName": (_get_series_name, [out_str]),
            "getSizeX": (_mk_size_fn("x"), [out_num]),
            "getSizeY": (_mk_size_fn("y"), [out_num]),
            "getSizeZ": (_mk_size_fn("z"), [out_num]),
            "getSizeC": (_mk_size_fn("c"), [out_num]),
            "getSizeT": (_mk_size_fn("t"), [out_num]),
            "getPixelsPhysicalSizeX": (_mk_phys_fn("x"), [out_num]),
            "getPixelsPhysicalSizeY": (_mk_phys_fn("y"), [out_num]),
            "getPixelsPhysicalSizeZ": (_mk_phys_fn("z"), [out_num]),
            "openImagePlus": (
                _open_image_plus,
                [MacroExtension.ARG_STRING | MacroExtension.ARG_OPTIONAL],
            ),
            "close": (_close, []),
        }
    )


def install_bioformats_ext() -> PythonMacroExtension:
    """Opt-in install of the cleanroom Layer-B Bio-Formats-compatible `Ext.*` bridge.

    NEVER auto-installed on bare startup so `invented == 0` holds. Registers the
    extension under `"Bio-Formats Macro Extensions"` (for both `Ext.install(...)` and
    `run("Bio-Formats Macro Extensions")`) backed by `pyfiji.ext.readers`.
    """
    global _BIOFORMATS_EXT_INSTANCE, _BIOFORMATS_REGISTERED_CMD, _BIOFORMATS_PREV_CMD
    from pyfiji.ij1 import executer

    _BIOFORMATS_STATE.reset()
    ext = _build_bioformats_extension()
    _BIOFORMATS_EXT_INSTANCE = ext

    for pname in _BIOFORMATS_EXT_PLUGIN_NAMES:
        IJ.register_plugin(pname, ext)

    cmd_label = "Bio-Formats Macro Extensions"
    if not _BIOFORMATS_REGISTERED_CMD:
        _BIOFORMATS_PREV_CMD = executer.COMMANDS.get(cmd_label)
        _BIOFORMATS_REGISTERED_CMD = True

    class _BioFormatsExtPlugIn:
        def run(self, arg: str = "") -> None:
            ext.run(arg)

    executer.COMMANDS[cmd_label] = (_BioFormatsExtPlugIn, "")

    interp = Interpreter.get_instance()
    if interp is not None and interp.pgm is not None:
        Functions.register_extensions(ext)

    return ext


def uninstall_bioformats_ext() -> None:
    """Remove the opt-in Bio-Formats `Ext.*` bridge and restore prior registry state."""
    global _BIOFORMATS_EXT_INSTANCE, _BIOFORMATS_REGISTERED_CMD, _BIOFORMATS_PREV_CMD
    from pyfiji.ij1 import executer

    _BIOFORMATS_STATE.reset()
    ext = _BIOFORMATS_EXT_INSTANCE
    _BIOFORMATS_EXT_INSTANCE = None

    registry = getattr(IJ, "_plugin_registry", None)
    if isinstance(registry, dict):
        for pname in _BIOFORMATS_EXT_PLUGIN_NAMES:
            if ext is None or registry.get(pname) is ext:
                registry.pop(pname, None)

    cmd_label = "Bio-Formats Macro Extensions"
    if _BIOFORMATS_REGISTERED_CMD:
        if _BIOFORMATS_PREV_CMD is None:
            executer.COMMANDS.pop(cmd_label, None)
        else:
            executer.COMMANDS[cmd_label] = _BIOFORMATS_PREV_CMD
        _BIOFORMATS_PREV_CMD = None
        _BIOFORMATS_REGISTERED_CMD = False

    interp = Interpreter.get_instance()
    if interp is not None and interp.pgm is not None and ext is not None:
        reg = getattr(interp.pgm, "extensionRegistry", None)
        if isinstance(reg, dict):
            for k in [k for k, v in reg.items() if getattr(v, "handler", None) is ext]:
                reg.pop(k, None)


# ---------------------------------------------------------------------------
# 4. IJ1 Macro Runtime Helper & Macro -> Python / Pipeline YAML Translators
# ---------------------------------------------------------------------------


def _ijm_escape_str(val: Any) -> str:
    s = os.fspath(val) if isinstance(val, os.PathLike) else str(val)
    return (
        s.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\r", "\\r")
        .replace("\t", "\\t")
    )


def _ijm_lit(val: Any) -> str:
    if isinstance(val, bool):
        return "true" if val else "false"
    if isinstance(val, (int, float)):
        return "NaN" if (isinstance(val, float) and math.isnan(val)) else repr(val)
    if isinstance(val, (list, tuple)):
        return "newArray(" + ", ".join(_ijm_lit(x) for x in val) + ")"
    return f'"{_ijm_escape_str(val)}"'


class _MacroFileHandle:
    """File handle returned by `File.open(path)` for `print(f, line)` / `File.close(f)`."""

    def __init__(self, path: str) -> None:
        self.path = str(path)
        self._closed = False
        parent = os.path.dirname(self.path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(self.path, "w", encoding="utf-8", newline="\n"):
            pass

    def write_line(self, text: str) -> None:
        if not self._closed:
            payload = text if text.endswith("\n") else (text + "\n")
            with open(self.path, "a", encoding="utf-8", newline="") as fh:
                fh.write(payload)

    def close(self) -> None:
        self._closed = True


class _MacroRuntime:
    """Cleanroom Python runtime helpers backing complex IJ1 macro namespaces for `macro_to_python`.

    Only imported by generated Python scripts when the source macro actually uses one of
    these namespaces (`Table.*`, `Plot.*`, `Fit.*`, `Overlay.*`, `Ext.*`, etc.).
    """

    def __init__(self) -> None:
        self._interp: Interpreter | None = None
        self._fitter: Any = None
        self._plot: Any = None
        self._plot_id: int = 0
        self._ext_registry: dict[str, ExtensionDescriptor] = {}
        self._list_map: dict[str, str] = {}
        self._overlay_x: float = 0.0
        self._overlay_y: float = 0.0
        self._overlay_stroke: Any = None
        self._overlay_width: float = 1.0
        self._draw_x: float = 0.0
        self._draw_y: float = 0.0
        self._draw_color: Any = None
        self._line_width: int = 1
        self._font_name: str = "SansSerif"
        self._font_size: int = 12
        self._font_style: str = ""
        self._rng = _py_random.Random()
        self._dialog: Any = None
        self._dialog_outputs: list[tuple[str, Any]] = []
        self._dialog_idx: dict[str, int] = {}

    def reset(self) -> None:
        """Reset all per-script runtime state."""
        type(self).__init__(self)

    @staticmethod
    def to_str(val: Any) -> str:
        """Format a Python value using IJ1 macro stringification (`True` -> `'1'`, `False` -> `'0'`)."""
        if isinstance(val, bool):
            return "1" if val else "0"
        return str(val)

    # -- persistent IJ1 macro bridge for stateful/specialized builtins ------
    def _ensure_interp(self) -> Interpreter:
        if self._interp is None:
            self._interp = Interpreter()
        return self._interp

    def _eval_ijm(self, code: str) -> str:
        from pyfiji.ij1.tokenizer import Tokenizer

        interp = self._ensure_interp()
        save_instance = Interpreter.instance
        pgm = Tokenizer().tokenize(code)
        interp.calledMacro = True
        interp.evaluating = False
        interp.ignoreErrors = False
        interp.returnValue = None
        interp.topOfStack = -1
        interp.topOfGlobals = -1
        interp.inPrint = False
        try:
            interp.run_program(pgm)
            res: Any = interp.returnValue
        finally:
            Interpreter.instance = save_instance
        return "" if res is None else str(res)

    @staticmethod
    def _active_imp() -> ImagePlus:
        imp = WindowManager.current_image
        if imp is None:
            raise RuntimeError("No active image")
        return imp

    @staticmethod
    def _activate_imp(imp: ImagePlus) -> None:
        from pyfiji.ij1 import image_plus as _ip_mod, macro as _macro_mod

        if _macro_mod.is_batch_mode():
            WindowManager.set_temp_current_image(imp)
            Interpreter.add_batch_mode_image(imp)
        elif _ip_mod.show_listener is not None:
            imp.show()
        else:
            WindowManager.set_current_image(imp)

    def set_batch_mode(self, arg: Any = True) -> None:
        from pyfiji.ij1 import image_plus as _ip_mod

        if isinstance(arg, str):
            low = arg.strip().lower()
            imp2 = WindowManager.current_image
            if low == "show":
                if imp2 is not None:
                    Interpreter.remove_batch_mode_image(imp2)
                    WindowManager.set_temp_current_image(None)
                    if _ip_mod.show_listener is not None:
                        Interpreter.set_temp_show_mode(True)
                        try:
                            if imp2.get_window() is None:
                                imp2.show()
                            else:
                                imp2.update_and_draw()
                        finally:
                            Interpreter.set_temp_show_mode(False)
                    else:
                        WindowManager.set_current_image(imp2)
                return
            if low == "hide":
                Interpreter.set_batch_mode(True)
                if imp2 is not None:
                    if imp2.get_window() is not None:
                        imp2.hide()
                        Interpreter.add_batch_mode_image(imp2)
                    IJ.select_window(imp2.id)
                return
            # "exit and display" or any other non-show/hide string
            raw_img_table: Any = getattr(Interpreter, "imageTable", None)
            v: list[Any] = list(raw_img_table) if raw_img_table else []
            WindowManager.set_temp_current_image(None)
            Interpreter.set_batch_mode(False)
            for item in v:
                if item is not None and item is not imp2:
                    if _ip_mod.show_listener is not None and item.get_window() is None:
                        item.show()
                    else:
                        WindowManager.set_current_image(item)
            if imp2 is not None:
                if _ip_mod.show_listener is not None and imp2.get_window() is None:
                    imp2.show()
                else:
                    WindowManager.set_current_image(imp2)
            return

        if bool(arg):
            if Interpreter.is_batch_mode():
                return
            Interpreter.set_batch_mode(True)
            tmp = WindowManager.temp_current_image
            if tmp is not None:
                Interpreter.add_batch_mode_image(tmp)
            return

        IJ.show_progress_index(0, 0)
        imp2 = WindowManager.current_image
        WindowManager.set_temp_current_image(None)
        Interpreter.set_batch_mode(False)
        if imp2 is not None:
            if _ip_mod.show_listener is not None:
                if imp2.get_window() is None:
                    imp2.show()
                else:
                    imp2.update_and_draw()
                if imp2.roi is not None:
                    imp2.set_roi(imp2.roi)
            else:
                WindowManager.set_current_image(imp2)

    def new_image(
        self,
        title: Any,
        typ: Any,
        width: Any,
        height: Any,
        depth: Any,
        *extra: Any,
    ) -> ImagePlus:
        t_str = self.to_str(title)
        ty_str = self.to_str(typ)
        w, h, d = int(width), int(height), int(depth)
        if len(extra) >= 2:
            imp = IJ.create_image_hyperstack(t_str, ty_str, w, h, d, int(extra[0]), int(extra[1]))
        else:
            imp = IJ.create_image(t_str, ty_str, w, h, d)
        self._activate_imp(imp)
        return imp

    def select_window(self, title_or_id: Any) -> None:
        from pyfiji.ij1 import macro as _macro_mod

        if isinstance(title_or_id, (int, float)) and not isinstance(title_or_id, bool):
            img_id = int(title_or_id)
            imp = WindowManager.get_image(img_id)
            if imp is None:
                return
            if _macro_mod.is_batch_mode() or imp.get_window() is not None:
                IJ.select_window(imp.id)
            else:
                WindowManager.set_current_image(imp)
            return
        t = self.to_str(title_or_id)
        if t == "ImageJ":
            return
        win = WindowManager.get_window(t)
        if win is not None:
            IJ.select_window_obj(win)
            return
        imp = WindowManager.get_image_by_title(t)
        if imp is not None:
            if _macro_mod.is_batch_mode() or imp.get_window() is not None:
                IJ.select_window(imp.id)
            else:
                WindowManager.set_current_image(imp)

    # -- pixel / calibration / LUT / profile / statistics -------------------
    def open_path(self, path: Any, arg2: Any = None) -> ImagePlus | None:
        from pyfiji import api
        from pyfiji.ij1 import open_dialog as _open_dialog

        p = self.to_str(path)
        if arg2 is not None:
            if isinstance(arg2, str):
                self._eval_ijm(f"open({_ijm_lit(p)}, {_ijm_lit(arg2)});")
                return WindowManager.current_image
            n = int(arg2)
            imp = IJ.open_image(p, n)
            if imp is not None:
                self._activate_imp(imp)
            if p:
                parent = os.path.dirname(p)
                if parent:
                    _open_dialog.set_last_directory(parent + os.sep)
                _open_dialog.set_last_name(os.path.basename(p))
            return WindowManager.current_image
        low = p.lower()
        if os.path.isdir(p) or low.endswith((".lut", ".roi", ".csv", ".tsv", ".txt", ".avi")):
            self._eval_ijm(f"open({_ijm_lit(p)});")
            return WindowManager.current_image
        imp = api.open_image(p)
        if imp is not None:
            self._activate_imp(imp)
        if p:
            parent = os.path.dirname(p)
            if parent:
                _open_dialog.set_last_directory(parent + os.sep)
            _open_dialog.set_last_name(os.path.basename(p))
        return imp

    def close_window(self, pattern: Any = None, keep: Any = None) -> None:
        if pattern is None:
            target = WindowManager.current_image
            if target is not None:
                self._eval_ijm("close();")
                if target in WindowManager._images:
                    target.close()
            if WindowManager.current_image is None:
                rem = WindowManager.get_image_titles()
                if rem:
                    nxt = WindowManager.get_image_by_title(rem[-1])
                    if nxt is not None:
                        self.select_window(nxt.title)
            return
        pat_s = self.to_str(pattern)
        if keep is not None:
            self._eval_ijm(f"close({_ijm_lit(pat_s)}, {_ijm_lit(self.to_str(keep))});")
        else:
            self._eval_ijm(f"close({_ijm_lit(pat_s)});")

    def run_fill(self) -> None:
        self._eval_ijm('run("Fill");')

    def set_foreground_color(self, r: Any, g: Any, b: Any) -> None:
        IJ.set_foreground_color(int(r), int(g), int(b))
        if self._interp is not None and self._interp.func is not None:
            imp = WindowManager.current_image
            if imp is not None:
                self._interp.func._image_fill_state.pop(imp.id, None)

    def set_background_color(self, r: Any, g: Any, b: Any) -> None:
        IJ.set_background_color(int(r), int(g), int(b))

    def duplicate_current_slice(self, src: ImagePlus) -> ImagePlus:
        from pyfiji.ij1.duplicator import Duplicator

        return Duplicator().crop(src)

    def save_as(self, fmt: Any, path: Any) -> None:
        from pyfiji.ij1 import analyzer

        f = self.to_str(fmt).strip()
        flow = f.lower()
        p = self.to_str(path)
        if flow in ("results", "measurements"):
            rt = analyzer.get_results_table()
            parent = os.path.dirname(p)
            if parent:
                os.makedirs(parent, exist_ok=True)
            rt.save(p)
            return
        if flow == "lut":
            self._eval_ijm(f'saveAs("LUT", {_ijm_lit(p)});')
            return
        IJ.save_as(self._active_imp(), f, p)

    def get_pixel(self, x: Any, y: Any = None) -> int | float:
        from dataclasses import replace

        import numpy as np

        from pyfiji.ij1 import image_processor as _ip_proc
        from pyfiji.ij1.image_plus import COLOR_RGB, GRAY32

        imp = self._active_imp()
        plane = imp.plane()
        h, w = plane.shape[:2]
        if y is None:
            idx = int(x)
            if idx < 0 or idx >= w * h:
                raise IndexError(f"Index {idx} out of bounds for length {w * h}")
            iy, ix = divmod(idx, w)
            if plane.ndim == 3:
                rgb = plane[iy, ix]
                return (int(rgb[0]) << 16) | (int(rgb[1]) << 8) | int(rgb[2])
            val = plane[iy, ix]
            if imp.image_type == COLOR_RGB:
                return int(val)
            if imp.image_type == GRAY32 or np.issubdtype(plane.dtype, np.floating):
                return float(val)
            return int(val)

        fx, fy = float(x), float(y)
        ix, iy = int(fx), int(fy)
        if fx == ix and fy == iy:
            if ix < 0 or iy < 0 or ix >= w or iy >= h:
                return 0.0 if np.issubdtype(plane.dtype, np.floating) else 0
            if plane.ndim == 3:
                rgb = plane[iy, ix]
                return (int(rgb[0]) << 16) | (int(rgb[1]) << 8) | int(rgb[2])
            val = plane[iy, ix]
            if imp.image_type == COLOR_RGB:
                return int(val)
            if np.issubdtype(plane.dtype, np.floating):
                return float(val)
            return int(val)

        proc = imp.processor()
        if proc.image_type == COLOR_RGB:
            res = _ip_proc.get_pixel_interpolated(proc, fx, fy, _ip_proc.BILINEAR, 0.0)
            return int(res.item())
        uncal = replace(proc, c_table=None) if proc.c_table is not None else proc
        return float(
            _ip_proc.get_interpolated_value(
                uncal,
                np.asarray(fx, dtype=np.float64),
                np.asarray(fy, dtype=np.float64),
            ).item()
        )

    def set_pixel(self, x: Any, y: Any, val: Any) -> None:
        from pyfiji.ij1.image_plus import COLOR_RGB

        imp = self._active_imp()
        ix, iy = int(x), int(y)
        plane = imp.plane()
        h, w = plane.shape[:2]
        if ix < 0 or iy < 0 or ix >= w or iy >= h:
            return
        if plane.ndim == 3:
            ival = int(val)
            plane[iy, ix, 0] = (ival >> 16) & 0xFF
            plane[iy, ix, 1] = (ival >> 8) & 0xFF
            plane[iy, ix, 2] = ival & 0xFF
        elif imp.image_type == COLOR_RGB:
            plane[iy, ix] = int(val)
        else:
            plane[iy, ix] = val

    def get_pixel_size(self) -> tuple[str, float, float, float]:
        from pyfiji.ext import volumes as _volumes

        imp = self._active_imp()
        cal = imp.get_calibration()
        x_norm = _volumes._normalize_unit(cal.get_x_unit())
        y_norm = _volumes._normalize_unit(cal.get_y_unit())
        z_norm = _volumes._normalize_unit(cal.get_z_unit())
        if y_norm == x_norm and z_norm == x_norm:
            return (
                str(cal.get_unit() or "pixel"),
                float(cal.pixel_width),
                float(cal.pixel_height),
                float(cal.pixel_depth),
            )
        try:
            (pd, ph, pw), unit = _volumes._spatial_calibration(
                cal, z_active=_volumes._has_spatial_z(imp)
            )
        except ValueError:
            return (
                str(cal.get_unit() or "pixel"),
                float(cal.pixel_width),
                float(cal.pixel_height),
                float(cal.pixel_depth),
            )
        return (unit, pw, ph, pd)

    def get_voxel_size(self) -> tuple[float, float, float, str]:
        unit, pw, ph, pd = self.get_pixel_size()
        return (pw, ph, pd, unit)

    def get_min_and_max(self) -> tuple[float, float]:
        lo, hi = self._active_imp().display_range()
        return float(lo), float(hi)

    def get_threshold(self) -> tuple[float, float]:
        from pyfiji.ij1.image_plus import NO_THRESHOLD

        imp = self._active_imp()
        t1 = float(imp.min_threshold)
        t2 = float(imp.max_threshold)
        if t1 == NO_THRESHOLD or not imp.is_threshold():
            return -1.0, -1.0
        cal = imp.get_calibration()
        return float(cal.get_c_value(t1)), float(cal.get_c_value(t2))

    def get_profile(self) -> list[float]:
        from pyfiji.ij1.profile_plot import ProfilePlot

        prof = ProfilePlot(self._active_imp()).get_profile()
        return [float(v) for v in prof] if prof is not None else []

    def get_lut(self) -> tuple[list[int], list[int], list[int]]:
        from pyfiji.ij1 import composite_image

        imp = self._active_imp()
        if getattr(imp, "composite", False):
            palette = composite_image.get_channel_lut(imp).palette
        elif getattr(imp, "color_model", None) is not None and hasattr(imp.color_model, "palette"):
            palette = imp.color_model.palette
        else:
            ramp = list(range(256))
            return ramp, list(ramp), list(ramp)
        return (
            [int(palette[i, 0]) for i in range(len(palette))],
            [int(palette[i, 1]) for i in range(len(palette))],
            [int(palette[i, 2]) for i in range(len(palette))],
        )

    def set_lut(self, reds: Sequence[Any], greens: Sequence[Any], blues: Sequence[Any]) -> None:
        import numpy as np

        from pyfiji.ij1 import composite_image, image_processor as _ip_proc
        from pyfiji.ij1.lut import Lut

        imp = self._active_imp()
        length = min(len(reds), len(greens), len(blues))
        r = np.asarray([int(v) & 0xFF for v in reds[:length]], dtype=np.uint8)
        g = np.asarray([int(v) & 0xFF for v in greens[:length]], dtype=np.uint8)
        b = np.asarray([int(v) & 0xFF for v in blues[:length]], dtype=np.uint8)
        palette = np.stack([r, g, b], axis=-1)
        new_lut = Lut(palette)
        if getattr(imp, "composite", False):
            composite_image.set_current_channel_lut(imp, new_lut)
        else:
            _ip_proc.set_color_model(imp, new_lut)
        imp.update_and_draw()

    def get_raw_statistics(self) -> tuple[float, float, float, float, float, list[int]]:
        from pyfiji.ij1.image_plus import GRAY16

        imp = self._active_imp()
        st = imp.get_raw_statistics()
        is_16bit = imp.image_type == GRAY16 and getattr(st, "histogram16", None) is not None
        if is_16bit:
            hmax = int(st.max)
            hist = [int(st.histogram16[i]) for i in range(hmax + 1)]
        else:
            hist = [int(v) for v in st.histogram]
        return (
            float(st.pixel_count),
            float(st.mean),
            float(st.min),
            float(st.max),
            float(st.std_dev),
            hist,
        )

    def get_histogram(
        self,
        n_bins: Any,
        hist_min: Any = None,
        hist_max: Any = None,
    ) -> tuple[list[float], list[int]]:
        import numpy as np

        imp = self._active_imp()
        nb = max(1, int(n_bins))
        plane = imp.plane()
        roi = imp.roi
        if roi is not None:
            bx, by, bw, bh = roi.bounds_rect()
            sub = plane[max(0, by) : by + bh, max(0, bx) : bx + bw]
            data = np.asarray(sub, dtype=np.float64).ravel()
        else:
            data = np.asarray(plane, dtype=np.float64).ravel()
        if hist_min is None or hist_max is None:
            if imp.bit_depth == 8 and nb == 256:
                hmin, hmax = 0.0, 255.0
            else:
                hmin = float(data.min()) if data.size else 0.0
                hmax = float(data.max()) if data.size else 0.0
        else:
            hmin, hmax = float(hist_min), float(hist_max)
        if nb == 256 and hmin == 0.0 and hmax == 255.0 and imp.bit_depth == 8:
            counts = np.bincount(np.clip(data, 0, 255).astype(np.int64), minlength=256)[:256]
            vals = [float(i) for i in range(256)]
            return vals, [int(c) for c in counts]
        span = hmax - hmin
        if span <= 0.0:
            vals = [hmin] * nb
            counts_l = [0] * nb
            counts_l[0] = int(data.size)
            return vals, counts_l
        edges = np.linspace(hmin, hmax, nb + 1)
        counts_arr, _ = np.histogram(data, bins=edges)
        vals = [float(edges[i]) for i in range(nb)]
        return vals, [int(c) for c in counts_arr]

    def get_location_and_size(self) -> tuple[int, int, int, int]:
        imp = self._active_imp()
        return 0, 0, int(imp.width), int(imp.height)

    def get_selection_coordinates(self) -> tuple[list[float], list[float]]:
        imp = self._active_imp()
        roi = imp.roi
        if roi is None:
            w, h = float(imp.width), float(imp.height)
            return [0.0, w, w, 0.0], [0.0, 0.0, h, h]
        if hasattr(roi, "float_polygon"):
            try:
                xs, ys = roi.float_polygon()
                return [float(v) for v in xs], [float(v) for v in ys]
            except Exception:
                pass
        poly = roi.get_float_polygon() if hasattr(roi, "get_float_polygon") else None
        if poly is not None and hasattr(poly, "xpoints"):
            return [float(v) for v in poly.xpoints[: poly.npoints]], [
                float(v) for v in poly.ypoints[: poly.npoints]
            ]
        bx, by, bw, bh = roi.bounds_rect()
        return [float(bx), float(bx + bw), float(bx + bw), float(bx)], [
            float(by),
            float(by),
            float(by + bh),
            float(by + bh),
        ]

    def selection_contains(self, x: Any, y: Any) -> bool:
        imp = self._active_imp()
        roi = imp.roi
        if roi is None:
            return 0 <= int(x) < imp.width and 0 <= int(y) < imp.height
        return bool(roi.contains(int(x), int(y)))

    def to_scaled(self, x: Any, y: Any = None) -> Any:
        cal = self._active_imp().get_calibration()
        if y is None:
            return float(cal.get_x(float(x)))
        return float(cal.get_x(float(x))), float(cal.get_y(float(y)))

    def to_unscaled(self, x: Any, y: Any = None) -> Any:
        cal = self._active_imp().get_calibration()
        if y is None:
            return float(cal.get_raw_x(float(x)))
        return float(cal.get_raw_x(float(x))), float(cal.get_raw_y(float(y)))

    def calibrate(self, v: Any) -> float:
        return float(self._active_imp().get_calibration().get_c_value(float(v)))

    def get_value(self, key: Any) -> float:
        res = self._eval_ijm(f'return "" + getValue({_ijm_lit(str(key))});')
        try:
            return float(res)
        except ValueError:
            return float("nan")

    def get_list(self, key: Any) -> list[str]:
        k = str(key).strip().lower()
        if k == "threshold.methods":
            from pyfiji.ij1.auto_thresholder import METHODS

            return list(METHODS)
        if k == "image.titles":
            return list(WindowManager.get_image_titles())
        if k == "window.titles":
            return list(WindowManager.get_non_image_titles())
        res = self._eval_ijm(
            f'a = getList({_ijm_lit(str(key))}); return String.join(a, "\\n");'
        )
        return res.split("\n") if res else []

    def get_info(self, key: Any = None) -> str:
        if key is None:
            return self._eval_ijm('return "" + getInfo();')
        return self._eval_ijm(f'return "" + getInfo({_ijm_lit(str(key))});')

    def get_metadata(self, kind: Any = "Info") -> str:
        k = str(kind)
        imp = self._active_imp()
        if k.lower() == "label":
            return str(imp.slice_label(imp.current_slice) or "")
        return str(imp.get_property("Info") or "")

    def set_metadata(self, arg1: Any, arg2: Any = None) -> None:
        imp = self._active_imp()
        if arg2 is None:
            imp.set_property("Info", str(arg1))
        elif str(arg1).lower() == "label":
            imp.set_slice_label(str(arg2), imp.current_slice)
        else:
            imp.set_property(str(arg1), str(arg2))

    def is_open(self, title_or_id: Any) -> bool:
        from pyfiji.ij1 import macro_builtins_array_table as _mb_at

        if isinstance(title_or_id, (int, float)) and not isinstance(title_or_id, bool):
            return WindowManager.get_image(int(title_or_id)) is not None
        t = str(title_or_id)
        if WindowManager.get_image_by_title(t) is not None:
            return True
        if WindowManager.get_window(t) is not None:
            return True
        return t in _mb_at._NAMED_TABLES

    def is_active(self, img_id: Any) -> bool:
        cur = WindowManager.current_image
        return cur is not None and int(cur.id) == int(img_id)

    def image_calculator(self, op: Any, img1: Any, img2: Any) -> ImagePlus | None:
        self._eval_ijm(
            f"imageCalculator({_ijm_lit(str(op))}, {_ijm_lit(img1)}, {_ijm_lit(img2)});"
        )
        return WindowManager.current_image

    # -- ROI Manager --------------------------------------------------------
    def roi_manager(self, cmd: Any, *args: Any) -> Any:
        from pyfiji.ij1.roi_manager import get_roi_manager

        rm = get_roi_manager()
        clow = str(cmd).strip().lower()
        if clow.startswith(("multi-measure", "multi measure")):
            self._eval_ijm(f"roiManager({_ijm_lit(str(cmd))});")
            return None
        if clow in ("count", "size"):
            return int(rm.get_count())
        if clow == "index":
            return int(rm.get_selected_index())
        if clow == "select" and args:
            sel = args[0]
            if isinstance(sel, (list, tuple)):
                rm.set_selected_indexes([int(v) for v in sel])
            else:
                rm.select(int(sel))
            return None
        if clow == "translate" and len(args) >= 2:
            rm.translate(float(args[0]), float(args[1]))
            return None
        if clow == "add":
            if len(args) >= 2:
                return rm.run_command("Add", str(args[0]), float(args[1]))
            if len(args) == 1:
                return rm.run_command("Add", str(args[0]))
            return rm.run_command("Add")
        if len(args) >= 2:
            return rm.run_command(str(cmd), str(args[0]), float(args[1]))
        if len(args) == 1:
            return rm.run_command(str(cmd), str(args[0]))
        return rm.run_command(str(cmd))

    def roi_manager_multi_crop(self, directory: Any, options: Any = "") -> None:
        self._eval_ijm(
            f"RoiManager.multiCrop({_ijm_lit(str(directory))}, {_ijm_lit(str(options))});"
        )

    def roi_manager_get_name(self, idx: Any) -> str:
        from pyfiji.ij1.roi_manager import get_roi_manager

        return str(get_roi_manager().get_name(int(idx)) or "")

    def roi_manager_select(self, idx: Any) -> None:
        self.roi_manager("select", idx)

    def roi_manager_select_by_name(self, name: Any) -> None:
        self._eval_ijm(f"RoiManager.selectByName({_ijm_lit(str(name))});")

    def roi_manager_scale(self, xscale: Any, yscale: Any, centered: Any = False) -> None:
        self._eval_ijm(
            f"RoiManager.scale({float(xscale)}, {float(yscale)}, {_ijm_lit(bool(centered))});"
        )

    def roi_manager_translate(self, dx: Any, dy: Any) -> None:
        self.roi_manager("translate", dx, dy)

    def roi_manager_size(self) -> int:
        from pyfiji.ij1.roi_manager import get_roi_manager

        return int(get_roi_manager().get_count())

    # -- Table.* ------------------------------------------------------------
    def _get_table(self, title: Any = None) -> ResultsTable:
        from pyfiji.ij1 import analyzer, macro_builtins_array_table as _mb_at, text_window

        if title is not None:
            t = str(title)
            if t == "Results":
                return analyzer.get_results_table()
            frame = WindowManager.get_frame(t)
            if frame is not None and text_window.is_text_window(frame):
                tp = frame.get_text_panel()
                rt = tp.get_results_table() if hasattr(tp, "get_results_table") else getattr(tp, "rt", None)
                if rt is not None:
                    return rt
            if t in _mb_at._NAMED_TABLES:
                tbl: Any = _mb_at._NAMED_TABLES[t]
                return tbl
            rt = ResultsTable()
            _mb_at._NAMED_TABLES[t] = rt
            return rt
        front = WindowManager.front_window
        if front is not None and text_window.is_text_window(front):
            tp = front.get_text_panel()
            rt = tp.get_results_table() if hasattr(tp, "get_results_table") else getattr(tp, "rt", None)
            if rt is not None:
                return rt
        if _mb_at._NAMED_TABLES:
            last_tbl: Any = next(reversed(_mb_at._NAMED_TABLES.values()))
            return last_tbl
        return analyzer.get_results_table()

    def _active_table_name(self) -> str:
        from pyfiji.ij1 import macro_builtins_array_table as _mb_at

        if _mb_at._NAMED_TABLES:
            return next(reversed(_mb_at._NAMED_TABLES.keys()))
        return "Results"

    def _sync_table_window(self, title: str, rt: ResultsTable) -> None:
        from pyfiji.ij1 import text_window

        if text_window.show_listener is not None:
            rt.show(title)
            frame = WindowManager.get_frame(title)
            if frame is not None and text_window.is_text_window(frame):
                tp = frame.get_text_panel()
                if tp is not None and hasattr(tp, "set_results_table"):
                    tp.set_results_table(rt)

    def table_create(self, title: Any) -> ResultsTable:
        from pyfiji.ij1 import analyzer, macro_builtins_array_table as _mb_at

        t = self.to_str(title)
        if t == "Results":
            rt = analyzer.get_results_table()
            rt.show_row_numbers(False)
            rt.reset()
            self._sync_table_window("Results", rt)
            if self._interp is not None and self._interp.func is not None:
                self._interp.func.currentTable = rt
            return rt
        rt = ResultsTable()
        rt.title = t
        _mb_at._NAMED_TABLES.pop(t, None)
        _mb_at._NAMED_TABLES[t] = rt
        if self._interp is not None and self._interp.func is not None:
            self._interp.func.currentTable = rt
        self._sync_table_window(t, rt)
        return rt

    def table_set(self, col: Any, row: Any, val: Any, title: Any = None) -> None:
        rt = self._get_table(title)
        r = int(row)
        c = self.to_str(col)
        if isinstance(val, (int, float)):
            rt.set_value(c, r, float(val))
        else:
            rt.set_value(c, r, self.to_str(val))

    def table_get(self, col: Any, row: Any, title: Any = None) -> float:
        rt = self._get_table(title)
        return float(rt.get_value(str(col), int(row)))

    def table_get_string(self, col: Any, row: Any, title: Any = None) -> str:
        rt = self._get_table(title)
        return str(rt.get_string_value(str(col), int(row)))

    def table_size(self, title: Any = None) -> int:
        return int(self._get_table(title).size())

    def table_save(self, path: Any, title: Any = None) -> None:
        rt = self._get_table(title)
        target = str(path)
        parent = os.path.dirname(target)
        if parent:
            os.makedirs(parent, exist_ok=True)
        rt.save(target)

    def table_sort(self, col: Any, title: Any = None) -> None:
        self._get_table(title).sort(str(col))

    def table_column_exists(self, col: Any, title: Any = None) -> bool:
        return self._get_table(title).column_exists(str(col))

    def table_headings(self, title: Any = None) -> str:
        return str(self._get_table(title).get_column_headings())

    def table_rename_column(self, old: Any, new: Any, title: Any = None) -> None:
        t = str(title) if title is not None else self._active_table_name()
        self._eval_ijm(
            f"Table.renameColumn({_ijm_lit(str(old))}, {_ijm_lit(str(new))}, {_ijm_lit(t)});"
        )

    def table_delete_column(self, col: Any, title: Any = None) -> None:
        t = str(title) if title is not None else self._active_table_name()
        self._eval_ijm(f"Table.deleteColumn({_ijm_lit(str(col))}, {_ijm_lit(t)});")

    def table_get_column(self, col: Any, title: Any = None) -> list[Any]:
        rt = self._get_table(title)
        c = str(col)
        n = rt.size()
        out: list[Any] = []
        for i in range(n):
            v: Any = rt.get_value(c, i)
            if isinstance(v, float) and math.isnan(v):
                sv = rt.get_string_value(c, i)
                out.append(sv if sv else v)
            else:
                out.append(v)
        return out

    def table_set_column(self, col: Any, values: Sequence[Any], title: Any = None) -> None:
        rt = self._get_table(title)
        c = self.to_str(col)
        for i, v in enumerate(values):
            if isinstance(v, (int, float)):
                rt.set_value(c, i, float(v))
            else:
                rt.set_value(c, i, self.to_str(v))

    def table_apply_macro(self, code: Any, title: Any = None) -> None:
        t = self.to_str(title) if title is not None else self._active_table_name()
        self._eval_ijm(f"Table.applyMacro({_ijm_lit(self.to_str(code))}, {_ijm_lit(t)});")

    def table_show_arrays(self, title: Any, arrays: Sequence[Any], names: Sequence[str] | None = None) -> None:
        from pyfiji.ij1 import macro_builtins_array_table as _mb_at

        t = self.to_str(title)
        rt = ResultsTable()
        rt.title = t
        for idx, arr in enumerate(arrays):
            if isinstance(arr, (list, tuple)):
                col = names[idx] if (names and idx < len(names) and names[idx]) else f"C{idx + 1}"
                for r, val in enumerate(arr):
                    if isinstance(val, (int, float)):
                        rt.set_value(col, r, float(val))
                    else:
                        rt.set_value(col, r, self.to_str(val))
        _mb_at._NAMED_TABLES.pop(t, None)
        _mb_at._NAMED_TABLES[t] = rt
        if self._interp is not None and self._interp.func is not None:
            self._interp.func.currentTable = rt
        self._sync_table_window(t, rt)

    def table_show_histogram_table(self) -> None:
        self._eval_ijm("Table.showHistogramTable;")

    def table_save_column_headers(self, flag: Any) -> None:
        self._eval_ijm(f"Table.saveColumnHeaders({_ijm_lit(bool(flag))});")

    def table_set_selection(self, start: Any, end: Any, title: Any = None) -> None:
        rt: Any = self._get_table(title)
        rt._selection_start = int(start)
        rt._selection_end = int(end)

    def table_get_selection_start(self, title: Any = None) -> int:
        rt = self._get_table(title)
        return int(getattr(rt, "_selection_start", -1))

    def table_get_selection_end(self, title: Any = None) -> int:
        rt = self._get_table(title)
        return int(getattr(rt, "_selection_end", -1))

    def table_set_location_and_size(self, x: Any, y: Any, w: Any, h: Any, title: Any = None) -> None:
        _ = (x, y, w, h, title)

    def table_update(self, title: Any = None) -> None:
        _ = title

    def table_reset(self, title: Any = None) -> None:
        self._get_table(title).reset()

    def table_rename(self, old: Any, new: Any) -> None:
        from pyfiji.ij1 import analyzer, macro_builtins_array_table as _mb_at, text_window

        o, n = self.to_str(old), self.to_str(new)
        frame = WindowManager.get_frame(o)
        rt: Any
        if o == "Results":
            rt = analyzer.get_results_table()
            rt.title = n
            _mb_at._NAMED_TABLES[n] = rt
            analyzer.set_results_table(ResultsTable())
        elif o in _mb_at._NAMED_TABLES:
            rt = _mb_at._NAMED_TABLES.pop(o)
            rt.title = n
            if n == "Results":
                analyzer.set_results_table(rt)
            else:
                _mb_at._NAMED_TABLES[n] = rt
        else:
            rt = None
        if frame is not None and text_window.is_text_window(frame) and hasattr(frame, "rename"):
            frame.rename(n)
            if rt is not None:
                tp = frame.get_text_panel()
                if tp is not None and hasattr(tp, "set_results_table"):
                    tp.set_results_table(rt)

    def table_open(self, path: Any) -> ResultsTable:
        from pyfiji.ij1 import macro_builtins_array_table as _mb_at

        p = str(path)
        rt = ResultsTable.open(p)
        title = os.path.basename(p)
        _mb_at._NAMED_TABLES[title] = rt
        return rt

    def table_title(self) -> str:
        return self._active_table_name()

    def table_list(self) -> None:
        self._eval_ijm("Table.list;")

    def table_delete_rows(self, i1: Any, i2: Any, title: Any = None) -> None:
        rt = self._get_table(title)
        lo = max(0, int(i1))
        hi = min(rt.get_counter() - 1, int(i2))
        for idx in range(hi, lo - 1, -1):
            rt.delete_row(idx)

    # -- Stack.* ------------------------------------------------------------
    def stack_set_dimensions(self, c: Any, z: Any, t: Any) -> None:
        self._active_imp().set_dimensions(int(c), int(z), int(t))

    def stack_get_statistics(self) -> tuple[float, float, float, float, float, list[int]]:
        res = self._eval_ijm(
            'Stack.getStatistics(vc, m, mn, mx, sd, hist); return "" + vc + "|" + m + "|" + mn + "|" + mx + "|" + sd + "|" + String.join(hist, ",");'
        )
        parts = res.split("|")
        if len(parts) >= 6:
            hist = [int(float(v)) for v in parts[5].split(",") if v]
            return (
                float(parts[0]),
                float(parts[1]),
                float(parts[2]),
                float(parts[3]),
                float(parts[4]),
                hist,
            )
        return 0.0, 0.0, 0.0, 0.0, 0.0, []

    def stack_get_display_mode(self) -> str:
        imp = self._active_imp()
        mode = getattr(imp, "display_mode", None)
        if mode == 1:
            return "composite"
        if mode == 2:
            return "color"
        if mode == 3:
            return "grayscale"
        return "grayscale"

    def stack_set_display_mode(self, mode: Any) -> None:
        self._eval_ijm(f"Stack.setDisplayMode({_ijm_lit(str(mode))});")

    def stack_get_active_channels(self) -> str:
        from pyfiji.ij1 import composite_image

        imp = self._active_imp()
        active = composite_image.get_active_channels(imp)
        n_channels = imp.n_channels
        return "".join("1" if (i < n_channels and active[i]) else "0" for i in range(len(active)))

    def stack_set_active_channels(self, spec: Any) -> None:
        self._eval_ijm(f"Stack.setActiveChannels({_ijm_lit(str(spec))});")

    def stack_toggle_channel(self, ch: Any) -> None:
        self._eval_ijm(f"Stack.toggleChannel({int(ch)});")

    def stack_swap(self, n1: Any, n2: Any) -> None:
        self._eval_ijm(f"Stack.swap({int(n1)}, {int(n2)});")

    def stack_set_x_unit(self, u: Any) -> None:
        self._active_imp().get_calibration().set_x_unit(str(u))

    def stack_set_y_unit(self, u: Any) -> None:
        self._active_imp().get_calibration().set_y_unit(str(u))

    def stack_set_z_unit(self, u: Any) -> None:
        self._active_imp().get_calibration().set_z_unit(str(u))

    def stack_set_t_unit(self, u: Any) -> None:
        self._active_imp().get_calibration().set_time_unit(str(u))

    def stack_set_units(self, xu: Any, yu: Any, zu: Any, tu: Any, vu: Any = "") -> None:
        cal = self._active_imp().get_calibration()
        cal.set_x_unit(str(xu))
        cal.set_y_unit(str(yu))
        cal.set_z_unit(str(zu))
        cal.set_time_unit(str(tu))
        if vu:
            cal.set_value_unit(str(vu))

    def stack_get_units(self) -> tuple[str, str, str, str, str]:
        cal = self._active_imp().get_calibration()
        return (
            str(cal.get_x_unit() or ""),
            str(cal.get_y_unit() or ""),
            str(cal.get_z_unit() or ""),
            str(cal.get_time_unit() or ""),
            str(getattr(cal, "value_unit", "") or ""),
        )

    def stack_set_frame_rate(self, fps: Any) -> None:
        cal = self._active_imp().get_calibration()
        f = float(fps)
        cal.fps = f
        if f > 0:
            cal.frame_interval = 1.0 / f

    def stack_get_frame_rate(self) -> float:
        cal = self._active_imp().get_calibration()
        return float(getattr(cal, "fps", 0.0) or 0.0)

    def stack_set_frame_interval(self, dt: Any) -> None:
        cal = self._active_imp().get_calibration()
        val = float(dt)
        cal.frame_interval = val
        if val > 0:
            cal.fps = 1.0 / val

    def stack_get_frame_interval(self) -> float:
        cal = self._active_imp().get_calibration()
        return float(getattr(cal, "frame_interval", 0.0) or 0.0)

    def stack_is_hyperstack(self) -> bool:
        imp = self._active_imp()
        return bool(imp.is_hyperstack()) if hasattr(imp, "is_hyperstack") else (imp.stack_size() > 1)

    # -- Overlay.* ----------------------------------------------------------
    def _ensure_overlay(self) -> Overlay:
        imp = self._active_imp()
        ov = imp.overlay
        if ov is None:
            ov = Overlay()
            imp.set_overlay(ov)
        return ov

    def overlay_add_selection(self, stroke: Any = None, width: Any = None, fill: Any = None) -> None:
        args_lit = []
        if stroke is not None:
            args_lit.append(_ijm_lit(str(stroke)))
        if width is not None:
            args_lit.append(repr(float(width)))
        if fill is not None:
            args_lit.append(_ijm_lit(str(fill)))
        if args_lit:
            self._eval_ijm(f"Overlay.addSelection({', '.join(args_lit)});")
        else:
            self._eval_ijm("Overlay.addSelection;")

    def overlay_size(self) -> int:
        imp = self._active_imp()
        return int(imp.overlay.size()) if imp.overlay is not None else 0

    def overlay_get_bounds(self, idx: Any) -> tuple[float, float, float, float]:
        ov = self._active_imp().overlay
        if ov is None or int(idx) < 0 or int(idx) >= ov.size():
            return 0.0, 0.0, 0.0, 0.0
        roi = ov.get(int(idx))
        if hasattr(roi, "float_bounds"):
            bx, by, bw, bh = roi.float_bounds()
        else:
            bx, by, bw, bh = roi.bounds_rect()
        return float(bx), float(by), float(bw), float(bh)

    def overlay_draw_labels(self, flag: Any) -> None:
        self._ensure_overlay().draw_labels(bool(flag))

    def overlay_set_label_font_size(self, sz: Any, opts: Any = "") -> None:
        self._eval_ijm(f"Overlay.setLabelFontSize({int(sz)}, {_ijm_lit(str(opts))});")

    def overlay_set_label_color(self, color: Any, bg: Any = None) -> None:
        if bg is not None:
            self._eval_ijm(f"Overlay.setLabelColor({_ijm_lit(str(color))}, {_ijm_lit(str(bg))});")
        else:
            self._eval_ijm(f"Overlay.setLabelColor({_ijm_lit(str(color))});")

    def overlay_set_position(self, *args: Any) -> None:
        sargs = ", ".join(str(int(a)) for a in args)
        self._eval_ijm(f"Overlay.setPosition({sargs});")

    def overlay_selectable(self, flag: Any) -> None:
        self._eval_ijm(f"Overlay.selectable({_ijm_lit(bool(flag))});")

    def overlay_set_stroke_color(self, color: Any) -> None:
        self._overlay_stroke = color
        self._eval_ijm(f"Overlay.setStrokeColor({_ijm_lit(str(color))});")

    def overlay_set_stroke_width(self, w: Any) -> None:
        self._overlay_width = float(w)
        self._eval_ijm(f"Overlay.setStrokeWidth({float(w)});")

    def overlay_set_fill_color(self, color: Any) -> None:
        self._eval_ijm(f"Overlay.setFillColor({_ijm_lit(self.to_str(color))});")

    def overlay_add(self) -> None:
        self._eval_ijm("Overlay.add();")

    def overlay_remove(self) -> None:
        self._eval_ijm("Overlay.remove();")

    def overlay_clear(self) -> None:
        self._eval_ijm("Overlay.clear();")

    def overlay_get_type(self, idx: Any) -> str:
        return self._eval_ijm(f'return "" + Overlay.getType({int(idx)});')

    def overlay_index_at(self, x: Any, y: Any) -> int:
        res = self._eval_ijm(f'return "" + Overlay.indexAt({float(x)}, {float(y)});')
        try:
            return int(float(res))
        except ValueError:
            return -1

    def overlay_use_names_as_labels(self, flag: Any) -> None:
        self._ensure_overlay().draw_names(bool(flag))

    def overlay_fill(self, color: Any = None, bg: Any = None) -> None:
        if color is not None and bg is not None:
            self._eval_ijm(f"Overlay.fill({_ijm_lit(str(color))}, {_ijm_lit(str(bg))});")
        elif color is not None:
            self._eval_ijm(f"Overlay.fill({_ijm_lit(str(color))});")
        else:
            self._eval_ijm("Overlay.fill;")

    def overlay_hide(self) -> None:
        self._eval_ijm("Overlay.hide();")

    def overlay_show(self) -> None:
        self._eval_ijm("Overlay.show();")

    def overlay_hidden(self) -> bool:
        imp = self._active_imp()
        return bool(imp.overlay is not None and imp.get_hide_overlay())

    def overlay_flatten(self) -> None:
        self._eval_ijm("Overlay.flatten;")

    def overlay_measure(self) -> None:
        self._eval_ijm("Overlay.measure;")

    def overlay_copy(self) -> None:
        self._eval_ijm("Overlay.copy;")

    def overlay_paste(self) -> None:
        self._eval_ijm("Overlay.paste;")

    def overlay_move_to(self, x: Any, y: Any) -> None:
        self._overlay_x, self._overlay_y = float(x), float(y)
        self._eval_ijm(f"Overlay.moveTo({float(x)}, {float(y)});")

    def overlay_line_to(self, x: Any, y: Any) -> None:
        x2, y2 = float(x), float(y)
        self._overlay_x, self._overlay_y = x2, y2
        self._eval_ijm(f"Overlay.lineTo({x2}, {y2});")

    def overlay_draw_line(self, x1: Any, y1: Any, x2: Any, y2: Any) -> None:
        self._eval_ijm(
            f"Overlay.drawLine({float(x1)}, {float(y1)}, {float(x2)}, {float(y2)});"
        )

    def overlay_draw_rect(self, x: Any, y: Any, w: Any, h: Any) -> None:
        self._eval_ijm(
            f"Overlay.drawRect({float(x)}, {float(y)}, {float(w)}, {float(h)});"
        )

    def overlay_draw_ellipse(self, x: Any, y: Any, w: Any, h: Any) -> None:
        self._eval_ijm(
            f"Overlay.drawEllipse({float(x)}, {float(y)}, {float(w)}, {float(h)});"
        )

    def overlay_draw_string(self, text: Any, x: Any, y: Any, angle: Any = None) -> None:
        if angle is not None:
            self._eval_ijm(
                f"Overlay.drawString({_ijm_lit(str(text))}, {float(x)}, {float(y)}, {float(angle)});"
            )
        else:
            self._eval_ijm(
                f"Overlay.drawString({_ijm_lit(str(text))}, {float(x)}, {float(y)});"
            )

    def overlay_crop_and_save(self, directory: Any, prefix: Any, ext: Any = None) -> None:
        if ext is not None:
            self._eval_ijm(
                f"Overlay.cropAndSave({_ijm_lit(str(directory))}, {_ijm_lit(str(prefix))}, {_ijm_lit(str(ext))});"
            )
        else:
            self._eval_ijm(
                f"Overlay.cropAndSave({_ijm_lit(str(directory))}, {_ijm_lit(str(prefix))});"
            )

    def overlay_xor(self, indices: Sequence[Any]) -> None:
        self._eval_ijm(f"Overlay.xor({_ijm_lit([int(v) for v in indices])});")

    def overlay_activate_selection(self, idx: Any) -> None:
        self._eval_ijm(f"Overlay.activateSelection({int(idx)});")

    # -- Plot.* -------------------------------------------------------------
    def plot_create(self, title: Any, xlabel: Any, ylabel: Any, x: Any = None, y: Any = None) -> None:
        from pyfiji.ij1.plot import Plot

        if x is not None and y is not None:
            self._plot = Plot(
                str(title),
                str(xlabel),
                str(ylabel),
                [float(v) for v in x],
                [float(v) for v in y],
            )
        elif x is not None:
            self._plot = Plot(
                str(title),
                str(xlabel),
                str(ylabel),
                [float(i) for i in range(len(x))],
                [float(v) for v in x],
            )
        else:
            self._plot = Plot(str(title), str(xlabel), str(ylabel))

    def _ensure_plot(self) -> Any:
        p = self._current_plot_obj()
        if p is not None:
            return p
        from pyfiji.ij1.plot import Plot

        self._plot = Plot("Plot", "X", "Y")
        return self._plot

    def plot_add(self, shape: Any, *args: Any) -> None:
        p = self._ensure_plot()
        sh = str(shape)
        if len(args) >= 3 and isinstance(args[2], str):
            p.add(sh, [float(v) for v in args[0]], [float(v) for v in args[1]])
            if hasattr(p, "set_label"):
                p.set_label(-1, str(args[2]))
        elif len(args) >= 2 and isinstance(args[0], (list, tuple)) and isinstance(args[1], (list, tuple)):
            p.add(sh, [float(v) for v in args[0]], [float(v) for v in args[1]])
        elif len(args) == 1 and isinstance(args[0], (list, tuple)):
            vals = [float(v) for v in args[0]]
            p.add(sh, [float(i) for i in range(len(vals))], vals)
        elif len(args) == 2 and isinstance(args[1], str):
            vals = [float(v) for v in args[0]]
            p.add(sh, [float(i) for i in range(len(vals))], vals)
            if hasattr(p, "set_label"):
                p.set_label(-1, str(args[1]))

    def plot_set_frame_size(self, w: Any, h: Any) -> None:
        self._ensure_plot().set_frame_size(int(w), int(h))

    def plot_set_color(self, c1: Any, c2: Any = None) -> None:
        from pyfiji.ij1 import colors as ij1_colors

        p = self._ensure_plot()
        rgb1 = ij1_colors.decode(str(c1), (0, 0, 0))
        if c2 is not None:
            rgb2 = ij1_colors.decode(str(c2), rgb1)
            p.set_color(rgb1, rgb2)
        else:
            p.set_color(rgb1)

    def plot_set_line_width(self, w: Any) -> None:
        self._ensure_plot().set_line_width(float(w))

    def plot_set_style(self, idx: Any, style: Any) -> None:
        self._ensure_plot().set_style(int(idx), str(style))

    def plot_set_limits(self, x0: Any, x1: Any, y0: Any, y1: Any) -> None:
        self._ensure_plot().set_limits(float(x0), float(x1), float(y0), float(y1))

    def plot_set_limits_to_fit(self) -> None:
        self._ensure_plot().set_limits_to_fit(True)

    def plot_get_limits(self) -> tuple[float, float, float, float]:
        lims = self._ensure_plot().get_limits()
        return float(lims[0]), float(lims[1]), float(lims[2]), float(lims[3])

    def plot_object_count(self) -> int:
        p = self._ensure_plot()
        objs = getattr(p, "all_plot_objects", None) or getattr(p, "plot_objects", [])
        return len(objs)

    def plot_show(self) -> ImagePlus | None:
        from pyfiji.ij1 import (
            image_plus as _ip_mod,
            macro as _macro_mod,
            plot as _plot_mod,
            plot_window as _pw_mod,
        )

        p = self._ensure_plot()
        pw_listener: Any = getattr(_pw_mod, "show_listener", None)
        if _macro_mod.is_batch_mode() or pw_listener is not None or _ip_mod.show_listener is not None:
            win = p.show()
            imp = win.imp if (win is not None and hasattr(win, "imp")) else getattr(p, "imp", None)
            if imp is None:
                imp = p.get_image_plus()
        else:
            p.draw()
            imp = p.get_image_plus()
            if imp is not None:
                imp.set_plot(p)
                if p._get_main_curve_object() is not None:
                    imp.set_property("XValues", p.get_x_values())
                    imp.set_property("YValues", p.get_y_values())
                self._activate_imp(imp)
        if imp is not None:
            imp.set_property(_plot_mod.PROPERTY_KEY, p)
            self._plot_id = imp.id
        self._plot = None
        return imp

    def plot_update(self) -> None:
        from pyfiji.ij1 import macro_builtins_fit_plot as _mb_fp, plot as _plot_mod

        if self._plot is not None:
            p = self._plot
            plot_image = WindowManager.get_image(self._plot_id) if self._plot_id else None
            if plot_image is None:
                cand = WindowManager.current_image
                if cand is not None and (cand.get_plot() is not None or cand.get_property(_plot_mod.PROPERTY_KEY) is not None):
                    plot_image = cand
            if plot_image is not None:
                win = plot_image.win
                if win is not None:
                    _mb_fp._draw_plot_into_window(win, plot_image, p)
                else:
                    plane = p.get_processor()
                    plot_image.set_processor(None, plane.pixels, plane.image_type)
                    p.set_image_plus(plot_image)
                plot_image.set_plot(p)
                plot_image.set_property(_plot_mod.PROPERTY_KEY, p)
                if p._get_main_curve_object() is not None:
                    plot_image.set_property("XValues", p.get_x_values())
                    plot_image.set_property("YValues", p.get_y_values())
                self._plot_id = plot_image.id
                self._plot = None
                return
            self.plot_show()
            return
        imp = WindowManager.current_image
        if imp is not None:
            cur_p = imp.get_plot() or imp.get_property(_plot_mod.PROPERTY_KEY)
            if cur_p is not None and hasattr(cur_p, "update"):
                cur_p.update()

    def _current_plot_obj(self) -> Any:
        from pyfiji.ij1 import plot as _plot_mod, plot_window as _pw_mod

        if self._plot is not None:
            return self._plot
        imp = WindowManager.current_image
        if imp is not None:
            win = imp.win
            if win is not None and isinstance(win, _pw_mod.PlotWindow):
                return win.plot
            p = imp.get_plot()
            if p is not None:
                return p
            p = imp.get_property(_plot_mod.PROPERTY_KEY)
            if p is not None:
                return p
        return None

    def plot_show_values(self, title: Any = "Results") -> None:
        from pyfiji.ij1 import (
            analyzer,
            macro_builtins_array_table as _mb_at,
            macro_builtins_fit_plot as _mb_fp,
            text_window,
        )

        p = self._current_plot_obj()
        if p is None:
            return
        t = self.to_str(title) if title is not None else "Results"
        rt = _mb_fp._get_plot_results_table(p, write_first_x_column=True, use_labels=False)
        if rt is None:
            return
        if t == "Results":
            analyzer.set_results_table(rt)
            if text_window.show_listener is not None:
                rt.show("Results")
        else:
            rt.title = t
            _mb_at._NAMED_TABLES[t] = rt
            if text_window.show_listener is not None:
                rt.show(t)

    def plot_get_values(self) -> tuple[list[float], list[float]]:
        from pyfiji.ij1 import histogram_window, plot as _plot_mod, plot_window as _pw_mod

        if self._plot is None:
            imp = WindowManager.current_image
            if imp is not None:
                xv_prop = imp.get_property("XValues")
                if xv_prop is not None:
                    yv_prop = imp.get_property("YValues")
                    xv = [] if xv_prop is None else xv_prop
                    yv = [] if yv_prop is None else yv_prop
                    return [float(v) for v in xv], [float(v) for v in yv]
                win = imp.win
                if win is not None and isinstance(win, _pw_mod.PlotWindow):
                    xv = win.plot.get_x_values()
                    yv = win.plot.get_y_values()
                    return (
                        [] if xv is None else [float(v) for v in xv],
                        [] if yv is None else [float(v) for v in yv],
                    )
                if win is not None and isinstance(win, histogram_window.HistogramWindow):
                    n_bins = int(win.stats.n_bins)
                    xv = [
                        float(win.cal.get_c_value(win.stats.hist_min + i * win.stats.bin_size))
                        for i in range(n_bins)
                    ]
                    yv = [float(int(v)) for v in win.histogram]
                    return xv, yv
                p = imp.get_property(_plot_mod.PROPERTY_KEY)
                if p is None:
                    p = imp.get_plot()
                if p is not None:
                    xv = p.get_x_values()
                    yv = p.get_y_values()
                    return (
                        [] if xv is None else [float(v) for v in xv],
                        [] if yv is None else [float(v) for v in yv],
                    )
        p = self._ensure_plot()
        xv = p.get_x_values() if hasattr(p, "get_x_values") else None
        yv = p.get_y_values() if hasattr(p, "get_y_values") else None
        if xv is not None and yv is not None:
            return [float(v) for v in xv], [float(v) for v in yv]
        objs = getattr(p, "all_plot_objects", None) or getattr(p, "plot_objects", [])
        for obj in objs:
            ox = getattr(obj, "x_values", None)
            oy = getattr(obj, "y_values", None)
            if ox is not None and oy is not None:
                return [float(v) for v in ox], [float(v) for v in oy]
        return [], []

    def plot_add_legend(self, labels: Any, options: Any = None) -> None:
        p = self._ensure_plot()
        if options is not None:
            p.add_legend(str(labels), str(options))
        else:
            p.add_legend(str(labels))

    def plot_freeze(self, flag: Any = True) -> None:
        p = self._ensure_plot()
        if hasattr(p, "set_frozen"):
            p.set_frozen(bool(flag))

    def plot_enable_live(self, flag: Any = True) -> None:
        _ = flag

    def plot_set_font_size(self, sz: Any, style: Any = "") -> None:
        p = self._ensure_plot()
        if hasattr(p, "set_font_size"):
            p.set_font_size(float(sz))

    def plot_show_histogram_table(self) -> None:
        self.plot_show_values()

    def plot_append_to_stack(self) -> None:
        p = self._ensure_plot()
        if hasattr(p, "append_to_stack"):
            p.append_to_stack()

    def plot_add_text(self, text: Any, x: Any, y: Any) -> None:
        self._ensure_plot().add_text(str(text), float(x), float(y))

    def plot_set_log_scale_x(self, flag: Any = True) -> None:
        p = self._ensure_plot()
        if hasattr(p, "set_axis_x_log"):
            p.set_axis_x_log(bool(flag))
        else:
            p.set_log_scale_x(bool(flag))
        if hasattr(p, "update_image"):
            p.update_image()

    def plot_set_log_scale_y(self, flag: Any = True) -> None:
        p = self._ensure_plot()
        if hasattr(p, "set_axis_y_log"):
            p.set_axis_y_log(bool(flag))
        else:
            p.set_log_scale_y(bool(flag))
        if hasattr(p, "update_image"):
            p.update_image()

    def fit_n_params(self) -> int:
        if self._fitter is None:
            return 0
        return int(self._fitter.get_num_params())

    def is_nan(self, thunk: Callable[[], Any]) -> bool:
        try:
            val = thunk()
            return math.isnan(float(val))
        except ZeroDivisionError:
            return True
        except (TypeError, ValueError):
            return False

    # -- Fit.* --------------------------------------------------------------
    def _resolve_fit_eq(self, eq: Any) -> int | str:
        from pyfiji.ij1 import curve_fitter as cf

        if isinstance(eq, (int, float)) and not isinstance(eq, bool):
            return int(eq)
        s = str(eq).strip()
        for idx, name in enumerate(cf.FIT_LIST):
            if name.lower() == s.lower():
                return idx
        return s

    def fit_do_fit(self, eq: Any, x: Sequence[Any], y: Sequence[Any], initial: Any = None) -> None:
        from pyfiji.ij1.curve_fitter import CurveFitter

        fitter = CurveFitter([float(v) for v in x], [float(v) for v in y])
        if initial is not None:
            fitter.set_initial_parameters([float(v) for v in initial])
        resolved = self._resolve_fit_eq(eq)
        if isinstance(resolved, int):
            fitter.do_fit(resolved)
        else:
            fitter.do_custom_fit(resolved, [float(v) for v in initial] if initial is not None else None, False)
        self._fitter = fitter

    def fit_do_weighted_fit(
        self,
        eq: Any,
        x: Sequence[Any],
        y: Sequence[Any],
        weights: Sequence[Any],
        initial: Any = None,
    ) -> None:
        from pyfiji.ij1.curve_fitter import CurveFitter

        fitter = CurveFitter([float(v) for v in x], [float(v) for v in y])
        fitter.set_weights([float(v) for v in weights])
        if initial is not None:
            fitter.set_initial_parameters([float(v) for v in initial])
        resolved = self._resolve_fit_eq(eq)
        if isinstance(resolved, int):
            fitter.do_fit(resolved)
        else:
            fitter.do_custom_fit(resolved, [float(v) for v in initial] if initial is not None else None, False)
        self._fitter = fitter

    def fit_p(self, idx: Any) -> float:
        if self._fitter is None:
            return float("nan")
        params = self._fitter.get_params()
        i = int(idx)
        return float(params[i]) if 0 <= i < len(params) else float("nan")

    def fit_f(self, x: Any) -> float:
        if self._fitter is None:
            return float("nan")
        return float(self._fitter.f(float(x)))

    def fit_r_squared(self) -> float:
        if self._fitter is None:
            return float("nan")
        return float(self._fitter.get_r_squared())

    def fit_log_results(self) -> None:
        if self._fitter is not None and hasattr(self._fitter, "get_result_string"):
            IJ.log(str(self._fitter.get_result_string()))

    def fit_plot(self) -> ImagePlus | None:
        if self._fitter is None:
            return None
        p = self._fitter.get_plot()
        if p is not None:
            self._plot = p
            return self.plot_show()
        return None

    def fit_n_equations(self) -> int:
        from pyfiji.ij1 import curve_fitter as cf

        return len(cf.FIT_LIST)

    def fit_get_equation(self, idx: Any) -> tuple[str, str]:
        from pyfiji.ij1 import curve_fitter as cf

        i = int(idx)
        name = cf.FIT_LIST[i] if 0 <= i < len(cf.FIT_LIST) else ""
        formula = cf.FIT_FORMULA[i] if (hasattr(cf, "FIT_FORMULA") and 0 <= i < len(cf.FIT_FORMULA)) else ""
        return name, formula

    # -- Ext.* --------------------------------------------------------------
    def ext_install(self, plugin_name: Any) -> None:
        name = str(plugin_name)
        registry = getattr(IJ, "_plugin_registry", None)
        ext = registry.get(name) if isinstance(registry, dict) else None
        if ext is None:
            from pyfiji.ij1 import executer

            cand: Any = executer.COMMANDS.get(name)
            if isinstance(cand, MacroExtension) or (
                isinstance(cand, type) and issubclass(cand, MacroExtension)
            ):
                ext = cand
        if isinstance(ext, type):
            ext = ext()
        if ext is None:
            raise RuntimeError(f"Ext.install: extension plugin not found: {name!r}")
        get_fns = getattr(ext, "get_extension_functions", None)
        if get_fns is None or (
            getattr(type(ext), "get_extension_functions", None)
            is MacroExtension.get_extension_functions
            and hasattr(ext, "getExtensionFunctions")
        ):
            ext_any: Any = ext
            get_fns = ext_any.getExtensionFunctions
        self._ext_registry = {desc.name: desc for desc in get_fns()}

    def _dispatch_ext(self, fn_name: str, args: list[Any]) -> tuple[Any, list[Any]]:
        desc = self._ext_registry.get(fn_name)
        if desc is None:
            interp = Interpreter.get_instance()
            if interp is not None and interp.pgm is not None:
                desc = interp.pgm.extensionRegistry.get(fn_name)
        if desc is None:
            raise RuntimeError(f"Ext.{fn_name}: extension function not registered")
        raw_arg_types: Any = desc.arg_types
        arg_types = list(raw_arg_types) if raw_arg_types is not None else []
        packed: list[Any] = []
        out_positions: set[int] = set()
        for i in range(max(len(args), len(arg_types))):
            if i < len(arg_types) and ExtensionDescriptor.is_output_arg(arg_types[i]):
                val = args[i] if i < len(args) else None
                packed.append([val])
                out_positions.add(i)
            elif i < len(args):
                packed.append(args[i])
            else:
                packed.append(None)
        res = desc.handler.handle_extension(fn_name, packed if (packed or arg_types) else None)
        updated = list(args)
        for i in sorted(out_positions):
            if i < len(updated):
                updated[i] = packed[i][0]
        return res, updated

    def ext_expr(self, fn_name: str, *args: Any) -> Any:
        res, _ = self._dispatch_ext(fn_name, list(args))
        return "" if res is None else res

    def ext_stmt(self, fn_name: str, args: list[Any]) -> list[Any]:
        _, updated = self._dispatch_ext(fn_name, list(args))
        return updated

    # -- File.*, String.*, Array.*, List.*, Property.*, Roi.*, IJ.* ---------
    def file_open(self, path: Any) -> _MacroFileHandle:
        return _MacroFileHandle(str(path))

    def file_close(self, handle: Any) -> None:
        if isinstance(handle, _MacroFileHandle):
            handle.close()

    def log_str(self, val: Any) -> str:
        s = self.to_str(val)
        IJ.log(s)
        return s

    def print_or_write(self, *args: Any) -> None:
        if args and isinstance(args[0], _MacroFileHandle):
            args[0].write_line(" ".join(self.to_str(a) for a in args[1:]))
            return
        if (
            len(args) >= 2
            and isinstance(args[0], str)
            and args[0].startswith("[")
            and args[0].endswith("]")
        ):
            self._eval_ijm(f"print({_ijm_lit(args[0])}, {_ijm_lit(self.to_str(args[1]))});")
            return
        line = " ".join(self.to_str(a) for a in args)
        IJ.log(line)
        print(line)

    def file_save_string(self, text: Any, path: Any) -> None:
        from pyfiji.ij1 import text_window

        p = self.to_str(path)
        parent = os.path.dirname(p)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(p, "w", encoding=text_window.PLATFORM_CHARSET, errors="replace", newline="") as fh:
            fh.write(self.to_str(text))

    def file_append(self, text: Any, path: Any) -> None:
        from pyfiji.ij1 import text_window

        p = self.to_str(path)
        parent = os.path.dirname(p)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(p, "a", encoding=text_window.PLATFORM_CHARSET, errors="replace", newline="") as fh:
            fh.write(self.to_str(text) + "\n")

    @staticmethod
    def file_get_name(path: Any) -> str:
        from pyfiji.ij1 import macro_builtins_array_table as _mb_at

        return _mb_at._java_file_name(str(path))

    @staticmethod
    def file_get_name_without_ext(path: Any) -> str:
        from pyfiji.ij1 import macro_builtins_array_table as _mb_at

        name = _mb_at._java_file_name(str(path))
        dot_idx = name.rfind(".")
        return name[:dot_idx] if dot_idx >= 0 else name

    @staticmethod
    def file_get_parent(path: Any) -> str:
        from pyfiji.ij1 import macro_builtins_array_table as _mb_at

        parent = _mb_at._java_file_parent(str(path))
        return "" if parent is None else parent

    @staticmethod
    def file_get_directory(path: Any) -> str:
        from pyfiji.ij1 import macro_builtins_array_table as _mb_at

        parent = _mb_at._java_file_parent(str(path))
        return (parent.replace("\\", "/") + "/") if parent is not None else ""

    def str_split(self, text: Any, delim: Any = None) -> list[str]:
        from pyfiji.ij1.duplicator import split as tools_split

        s1 = self.to_str(text)
        s2 = None if delim is None else self.to_str(delim)
        if len(s1) > 0 and s2 is not None and s2 in (",", ";"):
            return re.split(s2, s1)
        if len(s1) > 0 and s2 is not None and len(s2) >= 3 and s2.startswith("(") and s2.endswith(")"):
            return re.split(s2[1:-1], s1)
        if s2 is None or s2 == "":
            return list(tools_split(s1, " \t\n\r"))
        return list(tools_split(s1, s2))

    def is_query(self, key: Any, _runner: Any = None) -> bool:
        _ = _runner
        return self._eval_ijm(f'return "" + is({_ijm_lit(self.to_str(key))});') == "1"

    def file_open_as_raw_string(self, path: Any, count: Any = None) -> str:
        with open(str(path), "rb") as fh:
            raw = fh.read(int(count)) if count is not None else fh.read()
        return raw.decode("latin-1")

    def file_set_default_dir(self, directory: Any) -> None:
        from pyfiji.ij1 import open_dialog

        open_dialog.set_default_directory(str(directory))

    def file_get_default_dir(self) -> str:
        from pyfiji.ij1 import open_dialog

        return str(open_dialog.get_default_directory() or "")

    def file_open_sequence(self, directory: Any, options: Any = "") -> ImagePlus | None:
        self._eval_ijm(
            f"File.openSequence({_ijm_lit(str(directory))}, {_ijm_lit(str(options))});"
        )
        return WindowManager.current_image

    def string_copy(self, text: Any) -> None:
        from pyfiji.ij1 import clipboard

        clipboard.copy_text(str(text))

    def string_paste(self) -> str:
        from pyfiji.ij1 import clipboard

        return str(clipboard.paste_text() or "")

    def string_copy_results(self) -> None:
        self._eval_ijm("String.copyResults;")

    def string_format(self, fmt: Any, *args: Any) -> str:
        try:
            return str(fmt) % tuple(args)
        except Exception:
            return str(fmt)

    def array_get_statistics(self, arr: Sequence[Any]) -> tuple[float, float, float, float]:
        vals = [float(v) for v in arr]
        if not vals:
            return 0.0, 0.0, 0.0, 0.0
        mn = min(vals)
        mx = max(vals)
        mean = sum(vals) / len(vals)
        sd = (sum((v - mean) ** 2 for v in vals) / max(len(vals) - 1, 1)) ** 0.5 if len(vals) > 1 else 0.0
        return mn, mx, mean, sd

    def array_concat(self, *items: Any) -> list[Any]:
        out: list[Any] = []
        for item in items:
            if isinstance(item, (list, tuple)):
                out.extend(item)
            else:
                out.append(item)
        return out

    def array_get_sequence(self, n: Any) -> list[int]:
        return list(range(int(n)))

    def array_find_maxima(self, arr: Sequence[Any], tol: Any, exclude: Any = 0) -> list[int]:
        from pyfiji.ij1 import macro_builtins_array_table as _mb_at

        return [int(i) for i in _mb_at._find_1d_maxima([float(v) for v in arr], float(tol), int(exclude))]

    def array_rank_positions(self, arr: Sequence[Any]) -> list[int]:
        return sorted(range(len(arr)), key=lambda i: arr[i])

    def array_filter(self, arr: Sequence[Any], pat: Any) -> list[Any]:
        p = str(pat)
        rx = re.compile(p)
        return [x for x in arr if rx.search(str(x))]

    def list_clear(self) -> None:
        self._list_map.clear()

    def list_set(self, k: Any, v: Any) -> None:
        self._list_map[self.to_str(k)] = self.to_str(v)

    def list_get(self, k: Any) -> str:
        return self._list_map.get(self.to_str(k), "")

    def list_get_value(self, k: Any) -> float:
        try:
            return float(self._list_map.get(self.to_str(k), "nan"))
        except ValueError:
            return float("nan")

    def list_size(self) -> int:
        return len(self._list_map)

    def property_get(self, k: Any) -> str:
        imp = self._active_imp()
        key = self.to_str(k)
        val = imp.get_prop(key)
        if val is None:
            val = imp.get_property(key)
        return "" if val is None else str(val)

    def property_set(self, k: Any, v: Any) -> None:
        imp = self._active_imp()
        val_s = self.to_str(v)
        imp.set_prop(self.to_str(k), None if val_s == "" else val_s)

    def property_get_number(self, k: Any) -> float:
        imp = self._active_imp()
        key = self.to_str(k)
        val = imp.get_prop(key)
        if val is None:
            val = imp.get_property(key)
        try:
            return float(val) if val is not None else float("nan")
        except (TypeError, ValueError):
            return float("nan")

    def property_get_dicom_tag(self, tag: Any) -> str:
        return self._eval_ijm(f'return "" + Property.getDicomTag({_ijm_lit(str(tag))});')

    def roi_get_point_position(self, idx: Any) -> int:
        res = self._eval_ijm(f'return "" + Roi.getPointPosition({int(idx)});')
        try:
            return int(float(res))
        except ValueError:
            return 0

    def ij_checksum(self, alg: Any, target: Any) -> str:
        import hashlib

        tokens = str(alg).strip().split()
        hash_name = tokens[0].lower().replace("-", "") if tokens else "md5"
        mode = tokens[1].lower() if len(tokens) > 1 else "file"
        h = hashlib.new(hash_name)
        if mode == "string":
            h.update(str(target).encode("utf-8"))
        else:
            with open(str(target), "rb") as fh:
                for chunk in iter(lambda: fh.read(65536), b""):
                    h.update(chunk)
        return h.hexdigest()

    def roi_set_stroke_color(self, color: Any) -> None:
        from pyfiji.ij1 import colors as ij1_colors

        roi = self._active_imp().roi
        if roi is not None:
            roi.stroke_color = ij1_colors.decode(str(color), (255, 255, 0))

    def roi_set_stroke_width(self, w: Any) -> None:
        roi = self._active_imp().roi
        if roi is not None:
            roi.stroke_width = float(w)

    def roi_set_fill_color(self, color: Any) -> None:
        from pyfiji.ij1 import colors as ij1_colors

        roi = self._active_imp().roi
        if roi is not None:
            roi.fill_color = ij1_colors.decode(str(color), None)

    def roi_get_stroke_color(self) -> str:
        from pyfiji.ij1 import colors as ij1_colors

        roi = self._active_imp().roi
        if roi is None or roi.stroke_color is None:
            return ""
        return str(ij1_colors.color_to_string(roi.stroke_color))

    def roi_get_stroke_width(self) -> float:
        roi = self._active_imp().roi
        return float(getattr(roi, "stroke_width", 0.0) or 0.0) if roi is not None else 0.0

    def roi_get_type(self) -> str:
        return self._eval_ijm('return "" + Roi.getType;')

    def ij_rename_results(self, a: Any, b: Any = None) -> None:
        if b is None:
            self.table_rename("Results", str(a))
        else:
            self.table_rename(str(a), str(b))

    def ij_redirect_error_messages(self, flag: Any = True) -> None:
        IJ.redirect_error_messages(bool(flag))

    def ij_delete_rows(self, i1: Any, i2: Any) -> None:
        self._eval_ijm(f"IJ.deleteRows({int(i1)}, {int(i2)});")

    def ij_get_full_version(self) -> str:
        from pyfiji.ij1 import ij as _ij_mod

        return str(_ij_mod.get_full_version())

    def set_color(self, *args: Any) -> None:
        if not args:
            return
        sargs = ", ".join(_ijm_lit(a) for a in args)
        self._eval_ijm(f"setColor({sargs});")

    def set_line_width(self, w: Any) -> None:
        self._line_width = int(w)
        self._eval_ijm(f"setLineWidth({int(w)});")

    def set_font(self, name: Any, size: Any, style: Any = "") -> None:
        self._font_name = str(name)
        self._font_size = int(size)
        self._font_style = str(style)
        if style:
            self._eval_ijm(f"setFont({_ijm_lit(str(name))}, {int(size)}, {_ijm_lit(str(style))});")
        else:
            self._eval_ijm(f"setFont({_ijm_lit(str(name))}, {int(size)});")

    def draw_primitive(self, fn: str, *args: Any) -> None:
        sargs = ", ".join(_ijm_lit(a) for a in args)
        self._eval_ijm(f"{fn}({sargs});")

    def call_static(self, method: Any, *args: Any) -> str:
        sargs = ", ".join([_ijm_lit(str(method)), *(_ijm_lit(a) for a in args)])
        return self._eval_ijm(f"v = call({sargs}); return v;")

    def exec_cmd(self, *args: Any) -> str:
        sargs = ", ".join(_ijm_lit(str(a)) for a in args)
        return self._eval_ijm(f'return "" + exec({sargs});')

    def eval_macro(self, *args: Any) -> str:
        sargs = ", ".join(_ijm_lit(str(a)) for a in args)
        return self._eval_ijm(f'return "" + eval({sargs});')

    def do_wand(self, *args: Any) -> None:
        sargs = ", ".join(_ijm_lit(a) for a in args)
        self._eval_ijm(f"doWand({sargs});")

    def set_result(self, col: Any, row: Any, val: Any) -> None:
        from pyfiji.ij1 import analyzer

        rt = analyzer.get_results_table()
        if isinstance(val, (int, float)):
            rt.set_value(self.to_str(col), int(row), float(val))
        else:
            rt.set_value(self.to_str(col), int(row), self.to_str(val))

    def random(self, *args: Any) -> float:
        if not args:
            return self._rng.random()
        mode = str(args[0]).strip().lower()
        if mode == "seed" and len(args) >= 2:
            self._rng.seed(int(args[1]))
            return 0.0
        if mode == "gaussian":
            return self._rng.gauss(0.0, 1.0)
        return self._rng.random()

    def get_date_and_time(self) -> tuple[int, int, int, int, int, int, int, int]:
        now = datetime.datetime.now()
        dow = (now.weekday() + 1) % 7
        return (
            now.year,
            now.month - 1,
            dow,
            now.day,
            now.hour,
            now.minute,
            now.second,
            now.microsecond // 1000,
        )

    def dialog_create(self, title: Any, *, non_blocking: bool = False) -> None:
        from pyfiji.ij1.generic_dialog import GenericDialog

        self._dialog = GenericDialog(str(title))
        self._dialog_outputs = []
        self._dialog_idx = {"string": 0, "number": 0, "checkbox": 0, "choice": 0}

    def dialog_add(self, kind: str, *args: Any) -> None:
        if self._dialog is None:
            self.dialog_create("Dialog")
        if kind == "string":
            self._dialog_outputs.append(("string", str(args[1]) if len(args) > 1 else ""))
        elif kind == "number":
            self._dialog_outputs.append(("number", float(args[1]) if len(args) > 1 else 0.0))
        elif kind == "checkbox":
            self._dialog_outputs.append(("checkbox", bool(args[1]) if len(args) > 1 else False))
        elif kind == "choice":
            items = args[1] if len(args) > 1 and isinstance(args[1], (list, tuple)) else []
            default = str(args[2]) if len(args) > 2 else (str(items[0]) if items else "")
            self._dialog_outputs.append(("choice", default))

    def dialog_get(self, kind: str) -> Any:
        idx = self._dialog_idx.get(kind, 0)
        vals = [v for k, v in self._dialog_outputs if k == kind]
        self._dialog_idx[kind] = idx + 1
        if idx < len(vals):
            return vals[idx]
        return "" if kind in ("string", "choice") else (False if kind == "checkbox" else 0.0)


_macro_rt = _MacroRuntime()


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


def _fix_str_concat(expr: str) -> str:
    """Wrap non-string operands in `_macro_rt.to_str(...)` when top-level `+` joins a `__STR_k__`."""
    if "__STR_" not in expr or "+" not in expr:
        return expr
    parts = _split_top_level(expr, "+")
    if len(parts) <= 1:
        return expr
    if not any(p.strip().startswith("__STR_") and p.strip().endswith("__") for p in parts):
        return expr
    fixed: list[str] = []
    for p in parts:
        ps = p.strip()
        if ps.startswith("__STR_") and ps.endswith("__"):
            fixed.append(ps)
        else:
            fixed.append(f"_macro_rt.to_str({ps})")
    return " + ".join(fixed)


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
                        _fix_str_concat(_rewrite_expr_call(a, func_name, builder)) for a in args
                    ]
                    out.append(builder(rewritten_args))
                    i = k
                    continue
        out.append(expr[i])
        i += 1
    return "".join(out)


def _rewrite_dot_length(expr: str) -> str:
    """Rewrite `<receiver>.length` (excluding `.length(...)`) into `len(<receiver>)`."""
    while True:
        m = re.search(r"\.length\b(?!\s*\()", expr)
        if not m:
            return expr
        dot_pos = m.start()
        i = dot_pos - 1
        while i >= 0 and expr[i] in (" ", "\t"):
            i -= 1
        if i < 0:
            return expr
        # Walk backwards across balanced `(...)`, `[...]`, and identifier/dot segments
        end_recv = i + 1
        while i >= 0:
            ch = expr[i]
            if ch in (")", "]"):
                close_c, open_c = ch, ("(" if ch == ")" else "[")
                depth = 1
                i -= 1
                while i >= 0 and depth > 0:
                    if expr[i] == close_c:
                        depth += 1
                    elif expr[i] == open_c:
                        depth -= 1
                    i -= 1
                continue
            if ch.isalnum() or ch in ("_", "."):
                i -= 1
                continue
            break
        start_recv = i + 1
        recv = expr[start_recv:end_recv].strip()
        if not recv:
            return expr
        expr = expr[:start_recv] + f"len({recv})" + expr[m.end() :]


def _rewrite_dot_char_at(expr: str) -> str:
    """Rewrite `<receiver>.charAt(<idx>)` into `str(<receiver>)[int(<idx>)]`."""
    while True:
        m = re.search(r"\.charAt\s*\(", expr)
        if not m:
            return expr
        # Match closing paren
        depth = 1
        k = m.end()
        while k < len(expr) and depth > 0:
            if expr[k] == "(":
                depth += 1
            elif expr[k] == ")":
                depth -= 1
            k += 1
        if depth != 0:
            return expr
        idx_arg = expr[m.end() : k - 1].strip()
        i = m.start() - 1
        while i >= 0 and expr[i] in (" ", "\t"):
            i -= 1
        end_recv = i + 1
        while i >= 0:
            ch = expr[i]
            if ch in (")", "]"):
                close_c, open_c = ch, ("(" if ch == ")" else "[")
                d = 1
                i -= 1
                while i >= 0 and d > 0:
                    if expr[i] == close_c:
                        d += 1
                    elif expr[i] == open_c:
                        d -= 1
                    i -= 1
                continue
            if ch.isalnum() or ch in ("_", "."):
                i -= 1
                continue
            break
        start_recv = i + 1
        recv = expr[start_recv:end_recv].strip()
        if not recv:
            return expr
        expr = expr[:start_recv] + f"str({recv})[int({idx_arg})]" + expr[k:]


def _rewrite_new_array_arg(a: list[str], *, inside_concat: bool = False) -> str:
    if not a:
        return "[]"
    if len(a) > 1:
        return f"[{', '.join(a)}]"
    item = a[0].strip()
    if inside_concat or item.startswith("__STR_"):
        return f"[{item}]"
    if item == "0":
        return "[]"
    return f"([0.0] * int({item}) if isinstance({item}, (int, float)) and not isinstance({item}, bool) else [{item}])"


def _rewrite_array_concat_args(args: list[str]) -> str:
    if not args:
        return "[]"
    fixed: list[str] = []
    for item in args:
        s = item.strip()
        m_na = re.fullmatch(r"newArray\s*\(\s*([^,()]+)\s*\)", s)
        if m_na:
            fixed.append(f"[{m_na.group(1).strip()}]")
        else:
            fixed.append(s)
    return f"_macro_rt.array_concat({', '.join(fixed)})"


def _translate_roi_manager_expr(args: list[str]) -> str:
    if not args:
        return "None"
    cmd_lit = args[0].strip()
    if cmd_lit in ("'count'", '"count"', "'size'", '"size"', "__STR_COUNT__"):
        return "get_roi_manager().get_count()"
    if cmd_lit in ("'index'", '"index"'):
        return "get_roi_manager().get_selected_index()"
    return f"_macro_rt.roi_manager({', '.join(args)})"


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
    masked = re.sub(r"(?<![.\w])PI\b", "math.pi", masked)
    masked = re.sub(r"(?<![.\w])NaN\b", "float('nan')", masked)

    # Rewrite `.length` and `.charAt(...)` early before other rewrites
    masked = _rewrite_dot_length(masked)
    masked = _rewrite_dot_char_at(masked)

    # Zero-arg namespace properties (bare OR with `()`)
    for pattern, repl in (
        (r"\bTable\.size\s*(?:\(\s*\))?(?!\s*\()", "_macro_rt.table_size()"),
        (r"\bTable\.headings\s*(?:\(\s*\))?(?!\s*\()", "_macro_rt.table_headings()"),
        (r"\bTable\.title\s*(?:\(\s*\))?(?!\s*\()", "_macro_rt.table_title()"),
        (r"\bOverlay\.size\s*(?:\(\s*\))?(?!\s*\()", "_macro_rt.overlay_size()"),
        (r"\bOverlay\.hidden\s*(?:\(\s*\))?(?!\s*\()", "_macro_rt.overlay_hidden()"),
        (r"\bPlot\.objectCount\s*(?:\(\s*\))?(?!\s*\()", "_macro_rt.plot_object_count()"),
        (r"\bFit\.rSquared\s*(?:\(\s*\))?(?!\s*\()", "_macro_rt.fit_r_squared()"),
        (r"\bFile\.getDefaultDir\s*(?:\(\s*\))?(?!\s*\()", "_macro_rt.file_get_default_dir()"),
        (r"\bStack\.isHyperstack\s*(?:\(\s*\))?(?!\s*\()", "_macro_rt.stack_is_hyperstack()"),
        (r"\bStack\.getDisplayMode\s*(?:\(\s*\))?(?!\s*\()", "_macro_rt.stack_get_display_mode()"),
        (r"\bStack\.getActiveChannels\s*(?:\(\s*\))?(?!\s*\()", "_macro_rt.stack_get_active_channels()"),
        (r"\bStack\.getFrameRate\s*(?:\(\s*\))?(?!\s*\()", "_macro_rt.stack_get_frame_rate()"),
        (r"\bStack\.getFrameInterval\s*(?:\(\s*\))?(?!\s*\()", "_macro_rt.stack_get_frame_interval()"),
        (r"\bList\.size\s*(?:\(\s*\))?(?!\s*\()", "_macro_rt.list_size()"),
        (r"\bFit\.nEquations\s*(?:\(\s*\))?(?!\s*\()", "_macro_rt.fit_n_equations()"),
        (r"\bFit\.nParams\s*(?:\(\s*\))?(?!\s*\()", "_macro_rt.fit_n_params()"),
        (r"\bRoiManager\.size\s*(?:\(\s*\))?(?!\s*\()", "_macro_rt.roi_manager_size()"),
        (r"\bRoi\.getType\s*(?:\(\s*\))?(?!\s*\()", "_macro_rt.roi_get_type()"),
        (r"\bRoi\.getStrokeWidth\s*(?:\(\s*\))?(?!\s*\()", "_macro_rt.roi_get_stroke_width()"),
        (r"\bRoi\.getStrokeColor\s*(?:\(\s*\))?(?!\s*\()", "_macro_rt.roi_get_stroke_color()"),
        (r"\bString\.paste\s*(?:\(\s*\))?(?!\s*\()", "_macro_rt.string_paste()"),
        (r"\bIJ\.getFullVersion\s*(?:\(\s*\))?(?!\s*\()", "_macro_rt.ij_get_full_version()"),
        (r"\bDialog\.getString\s*\(\s*\)", "_macro_rt.dialog_get('string')"),
        (r"\bDialog\.getNumber\s*\(\s*\)", "_macro_rt.dialog_get('number')"),
        (r"\bDialog\.getCheckbox\s*\(\s*\)", "_macro_rt.dialog_get('checkbox')"),
        (r"\bDialog\.getChoice\s*\(\s*\)", "_macro_rt.dialog_get('choice')"),
    ):
        masked = re.sub(pattern, repl, masked)

    # Zero-arg macro built-ins (both bare `nSlices` and called `nSlices()`)
    for pattern, repl in (
        (r"(?<![.\w])getTitle\s*(?:\(\s*\))?(?!\s*\()", "api.active_image().title"),
        (r"(?<![.\w])getWidth\s*(?:\(\s*\))?(?!\s*\()", "api.active_image().width"),
        (r"(?<![.\w])getHeight\s*(?:\(\s*\))?(?!\s*\()", "api.active_image().height"),
        (r"(?<![.\w])nSlices\s*(?:\(\s*\))?(?!\s*\()", "api.active_image().stack_size()"),
        (r"(?<![.\w])nResults\s*(?:\(\s*\))?(?!\s*\()", "len(api.results_to_dicts())"),
        (r"(?<![.\w])bitDepth\s*(?:\(\s*\))?(?!\s*\()", "api.active_image().bit_depth()"),
        (r"(?<![.\w])nImages\s*(?:\(\s*\))?(?!\s*\()", "WindowManager.get_image_count()"),
        (r"(?<![.\w])getImageID\s*(?:\(\s*\))?(?!\s*\()", "api.active_image().id"),
        (r"(?<![.\w])getSliceNumber\s*(?:\(\s*\))?(?!\s*\()", "api.active_image().current_slice"),
        (
            r"(?<![.\w])selectionType\s*(?:\(\s*\))?(?!\s*\()",
            "(api.active_image().roi.type if api.active_image().roi is not None else -1)",
        ),
        (
            r"(?<![.\w])selectionName\s*(?:\(\s*\))?(?!\s*\()",
            "(api.active_image().roi.name or '' if api.active_image().roi is not None else '')",
        ),
        (r"(?<![.\w])getVersion\s*(?:\(\s*\))?(?!\s*\()", "_ij_mod.get_version()"),
        (r"(?<![.\w])getProfile\s*\(\s*\)", "_macro_rt.get_profile()"),
        (r"(?<![.\w])parseFloat\s*\(", "float("),
        (r"(?<![.\w])lengthOf\s*\(", "len("),
    ):
        masked = re.sub(pattern, repl, masked)

    # Array.concat BEFORE newArray so `Array.concat(arr, newArray(9))` stays `[9]`!
    masked = _rewrite_expr_call(masked, "Array.concat", _rewrite_array_concat_args)
    masked = _rewrite_expr_call(masked, "newArray", _rewrite_new_array_arg)

    # Balanced-paren function rewrites (handles nested calls & multi-arg forms cleanly)
    masked = _rewrite_expr_call(masked, "parseInt", lambda a: f"int(float({a[0]}))" if a else "0")
    masked = _rewrite_expr_call(masked, "getFileList", lambda a: f"sorted(os.listdir({a[0]}))" if a else "[]")
    masked = _rewrite_expr_call(masked, "toLowerCase", lambda a: f"str({a[0]}).lower()" if a else "''")
    masked = _rewrite_expr_call(masked, "toUpperCase", lambda a: f"str({a[0]}).upper()" if a else "''")
    masked = _rewrite_expr_call(masked, "trim", lambda a: f"str({a[0]}).strip()" if a else "''")
    masked = _rewrite_expr_call(
        masked,
        "getResult",
        lambda a: f"analyzer.get_results_table().get_value({a[0]}, int({a[1]}))" if len(a) >= 2 else "0.0",
    )
    masked = _rewrite_expr_call(
        masked,
        "getResultString",
        lambda a: f"analyzer.get_results_table().get_string_value({a[0]}, int({a[1]}))" if len(a) >= 2 else "''",
    )
    masked = _rewrite_expr_call(
        masked,
        "getPixel",
        lambda a: f"_macro_rt.get_pixel({', '.join(a)})" if a else "0",
    )
    masked = _rewrite_expr_call(
        masked,
        "d2s",
        lambda a: (
            f"_ij_mod.d2s(float({a[0]}), int({a[1]}))"
            if len(a) >= 2
            else (f"_ij_mod.d2s(float({a[0]}))" if a else "''")
        ),
    )
    masked = _rewrite_expr_call(
        masked,
        "runMacro",
        lambda a: (
            f"(IJ.run_macro_file({a[0]}, {a[1]}) or '')"
            if len(a) >= 2
            else (f"(IJ.run_macro_file({a[0]}) or '')" if a else "''")
        ),
    )
    masked = _rewrite_expr_call(masked, "roiManager", _translate_roi_manager_expr)

    # Math built-ins
    masked = _rewrite_expr_call(masked, "Math.log10", lambda a: f"math.log10(float({a[0]}))" if a else "0.0")
    masked = _rewrite_expr_call(
        masked,
        "Math.constrain",
        lambda a: f"min(max(float({a[0]}), float({a[1]})), float({a[2]}))" if len(a) >= 3 else "0.0",
    )
    masked = _rewrite_expr_call(
        masked,
        "Math.map",
        lambda a: (
            f"(float({a[3]}) + (float({a[0]}) - float({a[1]})) * (float({a[4]}) - float({a[3]})) / (float({a[2]}) - float({a[1]})))"
            if len(a) >= 5
            else "0.0"
        ),
    )
    for mfn in ("floor", "ceil", "sqrt", "exp", "sin", "cos", "tan", "atan", "log"):
        def _mk_math_rewriter(fn_name: str) -> Callable[[list[str]], str]:
            return lambda a: f"math.{fn_name}(float({a[0]}))" if a else "0.0"

        rewriter = _mk_math_rewriter(mfn)
        masked = _rewrite_expr_call(masked, mfn, rewriter)
        masked = _rewrite_expr_call(masked, f"Math.{mfn}", rewriter)
    masked = _rewrite_expr_call(
        masked, "pow", lambda a: f"math.pow(float({a[0]}), float({a[1]}))" if len(a) >= 2 else "0.0"
    )
    masked = _rewrite_expr_call(
        masked, "atan2", lambda a: f"math.atan2(float({a[0]}), float({a[1]}))" if len(a) >= 2 else "0.0"
    )
    masked = _rewrite_expr_call(
        masked, "minOf", lambda a: f"min({a[0]}, {a[1]})" if len(a) >= 2 else "0.0"
    )
    masked = _rewrite_expr_call(
        masked, "maxOf", lambda a: f"max({a[0]}, {a[1]})" if len(a) >= 2 else "0.0"
    )
    masked = _rewrite_expr_call(masked, "isNaN", lambda a: f"_macro_rt.is_nan(lambda: {a[0]})" if a else "False")
    masked = _rewrite_expr_call(masked, "random", lambda a: f"_macro_rt.random({', '.join(a)})")

    # Array.* expressions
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
    masked = _rewrite_expr_call(masked, "Array.getSequence", lambda a: f"_macro_rt.array_get_sequence({a[0]})" if a else "[]")
    masked = _rewrite_expr_call(masked, "Array.findMaxima", lambda a: f"_macro_rt.array_find_maxima({', '.join(a)})")
    masked = _rewrite_expr_call(masked, "Array.rankPositions", lambda a: f"_macro_rt.array_rank_positions({a[0]})" if a else "[]")
    masked = _rewrite_expr_call(masked, "Array.filter", lambda a: f"_macro_rt.array_filter({', '.join(a)})")

    # File.* expressions
    masked = _rewrite_expr_call(masked, "File.exists", lambda a: f"os.path.exists({a[0]})" if a else "False")
    masked = _rewrite_expr_call(masked, "File.isDirectory", lambda a: f"os.path.isdir({a[0]})" if a else "False")
    masked = _rewrite_expr_call(masked, "File.getName", lambda a: f"_macro_rt.file_get_name({a[0]})" if a else "''")
    masked = _rewrite_expr_call(
        masked,
        "File.getNameWithoutExtension",
        lambda a: f"_macro_rt.file_get_name_without_ext({a[0]})" if a else "''",
    )
    masked = _rewrite_expr_call(masked, "File.getParent", lambda a: f"_macro_rt.file_get_parent({a[0]})" if a else "''")
    masked = _rewrite_expr_call(
        masked,
        "File.getDirectory",
        lambda a: f"_macro_rt.file_get_directory({a[0]})" if a else "''",
    )
    masked = _rewrite_expr_call(
        masked,
        "File.length",
        lambda a: f"(os.path.getsize({a[0]}) if os.path.isfile({a[0]}) else 0)" if a else "0",
    )
    masked = _rewrite_expr_call(masked, "File.openAsString", lambda a: f"IJ.open_as_string({a[0]})" if a else "''")
    masked = _rewrite_expr_call(masked, "File.openAsRawString", lambda a: f"_macro_rt.file_open_as_raw_string({', '.join(a)})")
    masked = _rewrite_expr_call(masked, "File.open", lambda a: f"_macro_rt.file_open({a[0]})" if a else "None")

    # Table.*, Fit.*, Overlay.*, List.*, Property.*, IJ.* expressions
    masked = _rewrite_expr_call(masked, "Table.get", lambda a: f"_macro_rt.table_get({', '.join(a)})")
    masked = _rewrite_expr_call(masked, "Table.getString", lambda a: f"_macro_rt.table_get_string({', '.join(a)})")
    masked = _rewrite_expr_call(masked, "Table.size", lambda a: f"_macro_rt.table_size({', '.join(a)})")
    masked = _rewrite_expr_call(masked, "Table.columnExists", lambda a: f"_macro_rt.table_column_exists({', '.join(a)})")
    masked = _rewrite_expr_call(masked, "Table.headings", lambda a: f"_macro_rt.table_headings({', '.join(a)})")
    masked = _rewrite_expr_call(masked, "Table.getColumn", lambda a: f"_macro_rt.table_get_column({', '.join(a)})")
    masked = _rewrite_expr_call(masked, "Table.getSelectionStart", lambda a: f"_macro_rt.table_get_selection_start({', '.join(a)})")
    masked = _rewrite_expr_call(masked, "Table.getSelectionEnd", lambda a: f"_macro_rt.table_get_selection_end({', '.join(a)})")
    masked = _rewrite_expr_call(masked, "Fit.p", lambda a: f"_macro_rt.fit_p({a[0]})" if a else "0.0")
    masked = _rewrite_expr_call(masked, "Fit.f", lambda a: f"_macro_rt.fit_f({a[0]})" if a else "0.0")
    masked = _rewrite_expr_call(masked, "Overlay.getType", lambda a: f"_macro_rt.overlay_get_type({a[0]})" if a else "''")
    masked = _rewrite_expr_call(masked, "Overlay.indexAt", lambda a: f"_macro_rt.overlay_index_at({', '.join(a)})")
    masked = _rewrite_expr_call(masked, "List.getValue", lambda a: f"_macro_rt.list_get_value({a[0]})" if a else "0.0")
    masked = _rewrite_expr_call(masked, "List.get", lambda a: f"_macro_rt.list_get({a[0]})" if a else "''")
    masked = _rewrite_expr_call(masked, "List.size", lambda a: "_macro_rt.list_size()")
    masked = _rewrite_expr_call(masked, "Property.getNumber", lambda a: f"_macro_rt.property_get_number({a[0]})" if a else "0.0")
    masked = _rewrite_expr_call(masked, "Property.getDicomTag", lambda a: f"_macro_rt.property_get_dicom_tag({a[0]})" if a else "''")
    masked = _rewrite_expr_call(masked, "Property.get", lambda a: f"_macro_rt.property_get({a[0]})" if a else "''")
    masked = _rewrite_expr_call(masked, "Roi.getPointPosition", lambda a: f"_macro_rt.roi_get_point_position({a[0]})" if a else "0")
    masked = _rewrite_expr_call(masked, "RoiManager.getName", lambda a: f"_macro_rt.roi_manager_get_name({a[0]})" if a else "''")
    masked = _rewrite_expr_call(masked, "IJ.checksum", lambda a: f"_macro_rt.ij_checksum({', '.join(a)})")
    masked = _rewrite_expr_call(masked, "IJ.pad", lambda a: f"str({a[0]}).zfill(int({a[1]}))" if len(a) >= 2 else "''")

    # Standalone IJ1 query expressions
    masked = _rewrite_expr_call(masked, "getValue", lambda a: f"_macro_rt.get_value({a[0]})" if a else "0.0")
    masked = _rewrite_expr_call(masked, "getList", lambda a: f"_macro_rt.get_list({a[0]})" if a else "[]")
    masked = _rewrite_expr_call(masked, "getInfo", lambda a: f"_macro_rt.get_info({', '.join(a)})")
    masked = _rewrite_expr_call(masked, "getMetadata", lambda a: f"_macro_rt.get_metadata({', '.join(a)})")
    masked = _rewrite_expr_call(masked, "isOpen", lambda a: f"_macro_rt.is_open({a[0]})" if a else "False")
    masked = _rewrite_expr_call(masked, "isActive", lambda a: f"_macro_rt.is_active({a[0]})" if a else "False")
    masked = _rewrite_expr_call(masked, "selectionContains", lambda a: f"_macro_rt.selection_contains({', '.join(a)})")
    masked = _rewrite_expr_call(masked, "calibrate", lambda a: f"_macro_rt.calibrate({a[0]})" if a else "0.0")
    masked = _rewrite_expr_call(masked, "call", lambda a: f"_macro_rt.call_static({', '.join(a)})")
    masked = _rewrite_expr_call(masked, "exec", lambda a: f"_macro_rt.exec_cmd({', '.join(a)})")
    masked = _rewrite_expr_call(masked, "eval", lambda a: f"_macro_rt.eval_macro({', '.join(a)})")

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
            f"_macro_rt.str_split({a[0]}, {a[1]})"
            if len(a) >= 2
            else (f"_macro_rt.str_split({a[0]})" if a else "[]")
        ),
    )
    masked = _rewrite_expr_call(masked, "String.trim", lambda a: f"_macro_rt.to_str({a[0]}).strip()" if a else "''")
    masked = _rewrite_expr_call(
        masked,
        "String.join",
        lambda a: (
            f"_macro_rt.to_str({a[1]}).join(_macro_rt.to_str(_x) for _x in {a[0]})"
            if len(a) >= 2
            else (f"', '.join(_macro_rt.to_str(_x) for _x in {a[0]})" if a else "''")
        ),
    )
    masked = _rewrite_expr_call(
        masked,
        "String.pad",
        lambda a: f"_macro_rt.to_str({a[0]}).zfill(int({a[1]}))" if len(a) >= 2 else "''",
    )
    masked = _rewrite_expr_call(
        masked,
        "String.format",
        lambda a: f"_macro_rt.string_format({', '.join(a)})" if a else "''",
    )

    masked = _rewrite_expr_call(
        masked,
        "is",
        lambda a: f"_macro_rt.is_query({a[0]}, IJ.run_macro)" if a else "False",
    )

    # Ext.<fn>(...) inside expressions -> dispatch via `_macro_rt.ext_expr(...)`
    while True:
        ext_m = re.search(r"\bExt\.([A-Za-z_]\w*)\s*\(", masked)
        if not ext_m:
            break
        ext_fn = ext_m.group(1)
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
        inner = masked[ext_m.end() : k - 1].strip()
        call_args = _split_top_level(inner, ",") if inner else []
        arg_tail = (", " + ", ".join(call_args)) if call_args else ""
        masked = masked[: ext_m.start()] + f"_macro_rt.ext_expr({ext_fn!r}{arg_tail})" + masked[k:]

    # String + number concatenation helper when `+` joins a `__STR_k__` with a non-string expr
    masked = _fix_str_concat(masked)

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


def _assign_out_vars(raw_args: Sequence[str], expr: str, max_count: int) -> list[str]:
    """Emit unpacking assignment for an IJ1 out-parameter call returning a tuple."""
    targets = [v.strip() for v in raw_args[:max_count]]
    if not targets:
        return [expr]
    if len(targets) == 1:
        return [f"{targets[0]} = ({expr})[0]"]
    if len(targets) == max_count:
        return [f"{', '.join(targets)} = {expr}"]
    return [f"{', '.join(targets)} = ({expr})[:{len(targets)}]"]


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

    # Bare zero-arg namespace statements (no parentheses in IJ1 macro syntax)
    bare_stmt_map: dict[str, str] = {
        "Overlay.addSelection": "_macro_rt.overlay_add_selection()",
        "Overlay.remove": "_macro_rt.overlay_remove()",
        "Overlay.hide": "_macro_rt.overlay_hide()",
        "Overlay.show": "_macro_rt.overlay_show()",
        "Overlay.flatten": "_macro_rt.overlay_flatten()",
        "Overlay.measure": "_macro_rt.overlay_measure()",
        "Overlay.copy": "_macro_rt.overlay_copy()",
        "Overlay.paste": "_macro_rt.overlay_paste()",
        "Overlay.fill": "_macro_rt.overlay_fill()",
        "Fit.logResults": "_macro_rt.fit_log_results()",
        "Plot.show": "_macro_rt.plot_show()",
        "Plot.update": "_macro_rt.plot_update()",
        "Plot.showValues": "_macro_rt.plot_show_values()",
        "Plot.showHistogramTable": "_macro_rt.plot_show_histogram_table()",
        "Plot.appendToStack": "_macro_rt.plot_append_to_stack()",
        "Table.list": "_macro_rt.table_list()",
        "Table.update": "_macro_rt.table_update()",
        "Table.showHistogramTable": "_macro_rt.table_show_histogram_table()",
        "String.copyResults": "_macro_rt.string_copy_results()",
        "List.clear": "_macro_rt.list_clear()",
        "snapshot": "_macro_rt.draw_primitive('snapshot')",
        "reset": "_macro_rt.draw_primitive('reset')",
        "setupUndo": "_macro_rt.draw_primitive('setupUndo')",
        "fill": "_macro_rt.draw_primitive('fill')",
        "updateResults": "pass",
        "saveSettings": "_macro_rt.draw_primitive('saveSettings')",
        "restoreSettings": "_macro_rt.draw_primitive('restoreSettings')",
        "resetMinAndMax": "api.active_image().reset_min_and_max()",
        "resetThreshold": "api.active_image().reset_threshold()",
    }
    if s in bare_stmt_map:
        return [bare_stmt_map[s]]

    # Known macro call translations
    parsed = _parse_call_stmt(s)
    if parsed is not None:
        fname, raw_args = parsed
        args = [_translate_expr(a) for a in raw_args]

        if fname == "setBatchMode":
            arg_desc = args[0] if args else "True"
            return [f"_macro_rt.set_batch_mode({arg_desc})  # setBatchMode({arg_desc})"]

        if fname == "waitForUser":
            arg_desc = ", ".join(args) if args else ""
            return [f"# waitForUser({arg_desc})  # headless no-op"]

        if fname == "newImage" and len(args) >= 5:
            return [f"imp = _macro_rt.new_image({', '.join(args)})"]

        if fname == "open":
            if not args:
                return ["IJ.open()"]
            return [f"imp = _macro_rt.open_path({', '.join(args)})"]

        if fname == "selectWindow" and len(args) == 1:
            return [f"_macro_rt.select_window({args[0]})"]

        if fname == "selectImage" and len(args) == 1:
            return [f"_macro_rt.select_window({args[0]})"]

        if fname == "close":
            if not args:
                return ["_macro_rt.close_window()"]
            return [f"_macro_rt.close_window({', '.join(args)})"]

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
            if len(args) == 4:
                return [
                    "_active = api.active_image()",
                    "if _active is not None:",
                    f"    _active.set_roi(_roi.line_roi(float({args[0]}), float({args[1]}), float({args[2]}), float({args[3]})))",
                ]
            return [f"_macro_rt.draw_primitive('makeLine', {', '.join(args)})"]

        if fname == "makePoint" and len(args) >= 2:
            if len(args) == 2:
                return [
                    "_active = api.active_image()",
                    "if _active is not None:",
                    f"    _active.set_roi(_roi.make_point_roi([float({args[0]})], [float({args[1]})]))",
                ]
            return [f"_macro_rt.draw_primitive('makePoint', {', '.join(args)})"]

        if fname in (
            "makePolygon", "makeEllipse", "makeRotatedRectangle", "makeArrow", "makeSelection",
            "drawLine", "moveTo", "lineTo", "drawRect", "fillRect", "drawOval", "fillOval",
            "drawString", "fill", "snapshot", "reset", "setupUndo", "changeValues",
            "setTool", "setRGBWeights", "setJustification", "saveSettings", "restoreSettings",
        ):
            tail = (", " + ", ".join(args)) if args else ""
            return [f"_macro_rt.draw_primitive({fname!r}{tail})"]

        if fname == "setForegroundColor" and len(args) >= 3:
            return [f"_macro_rt.set_foreground_color({args[0]}, {args[1]}, {args[2]})"]

        if fname == "setBackgroundColor" and len(args) >= 3:
            return [f"_macro_rt.set_background_color({args[0]}, {args[1]}, {args[2]})"]

        if fname == "setColor":
            return [f"_macro_rt.set_color({', '.join(args)})"]

        if fname == "setLineWidth" and len(args) >= 1:
            return [f"_macro_rt.set_line_width({args[0]})"]

        if fname == "setFont" and len(args) >= 2:
            return [f"_macro_rt.set_font({', '.join(args)})"]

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

        if fname == "Stack.setDimensions" and len(args) >= 3:
            return [f"api.active_image().set_dimensions(int({args[0]}), int({args[1]}), int({args[2]}))"]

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

        if fname == "Stack.getStatistics" and len(raw_args) >= 1:
            return _assign_out_vars(raw_args, "_macro_rt.stack_get_statistics()", 6)

        if fname == "Stack.getUnits" and len(raw_args) >= 1:
            return _assign_out_vars(raw_args, "_macro_rt.stack_get_units()", 5)

        if fname == "Stack.getDisplayMode" and len(raw_args) >= 1:
            return [f"{raw_args[0].strip()} = _macro_rt.stack_get_display_mode()"]
        if fname == "Stack.getActiveChannels" and len(raw_args) >= 1:
            return [f"{raw_args[0].strip()} = _macro_rt.stack_get_active_channels()"]
        if fname == "Stack.getFrameRate" and len(raw_args) >= 1:
            return [f"{raw_args[0].strip()} = _macro_rt.stack_get_frame_rate()"]
        if fname == "Stack.getFrameInterval" and len(raw_args) >= 1:
            return [f"{raw_args[0].strip()} = _macro_rt.stack_get_frame_interval()"]

        if fname == "Stack.setDisplayMode" and args:
            return [f"_macro_rt.stack_set_display_mode({args[0]})"]
        if fname == "Stack.setActiveChannels" and args:
            return [f"_macro_rt.stack_set_active_channels({args[0]})"]
        if fname == "Stack.toggleChannel" and args:
            return [f"_macro_rt.stack_toggle_channel({args[0]})"]
        if fname == "Stack.swap" and len(args) >= 2:
            return [f"_macro_rt.stack_swap({args[0]}, {args[1]})"]
        if fname == "Stack.setXUnit" and args:
            return [f"_macro_rt.stack_set_x_unit({args[0]})"]
        if fname == "Stack.setYUnit" and args:
            return [f"_macro_rt.stack_set_y_unit({args[0]})"]
        if fname == "Stack.setZUnit" and args:
            return [f"_macro_rt.stack_set_z_unit({args[0]})"]
        if fname == "Stack.setTUnit" and args:
            return [f"_macro_rt.stack_set_t_unit({args[0]})"]
        if fname == "Stack.setUnits" and len(args) >= 4:
            return [f"_macro_rt.stack_set_units({', '.join(args)})"]
        if fname == "Stack.setFrameRate" and args:
            return [f"_macro_rt.stack_set_frame_rate({args[0]})"]
        if fname == "Stack.setFrameInterval" and args:
            return [f"_macro_rt.stack_set_frame_interval({args[0]})"]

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

        if fname == "getRawStatistics" and len(raw_args) >= 1:
            return _assign_out_vars(raw_args, "_macro_rt.get_raw_statistics()", 6)

        if fname == "getPixelSize" and len(raw_args) >= 1:
            return _assign_out_vars(raw_args, "_macro_rt.get_pixel_size()", 4)

        if fname == "getVoxelSize" and len(raw_args) >= 1:
            return _assign_out_vars(raw_args, "_macro_rt.get_voxel_size()", 4)

        if fname == "getMinAndMax" and len(raw_args) >= 2:
            return _assign_out_vars(raw_args, "_macro_rt.get_min_and_max()", 2)

        if fname == "getThreshold" and len(raw_args) >= 2:
            return _assign_out_vars(raw_args, "_macro_rt.get_threshold()", 2)

        if fname == "getLut" and len(raw_args) >= 3:
            return _assign_out_vars(raw_args, "_macro_rt.get_lut()", 3)

        if fname == "setLut" and len(args) >= 3:
            return [f"_macro_rt.set_lut({args[0]}, {args[1]}, {args[2]})"]

        if fname == "getHistogram" and len(raw_args) >= 3:
            v_var, c_var = raw_args[0].strip(), raw_args[1].strip()
            h_args = ", ".join(args[2:])
            return [f"{v_var}, {c_var} = _macro_rt.get_histogram({h_args})"]

        if fname == "getLocationAndSize" and len(raw_args) >= 4:
            return _assign_out_vars(raw_args, "_macro_rt.get_location_and_size()", 4)

        if fname in ("getBoundingRect", "Roi.getBounds", "getSelectionBounds") and len(raw_args) >= 4:
            vars4 = ", ".join(v.strip() for v in raw_args[:4])
            return [
                "_roi_cur = api.active_image().roi",
                f"{vars4} = _roi_cur.bounds_rect() if _roi_cur is not None else (0, 0, api.active_image().width, api.active_image().height)",
            ]

        if fname in ("getSelectionCoordinates", "Roi.getCoordinates") and len(raw_args) >= 2:
            return _assign_out_vars(raw_args, "_macro_rt.get_selection_coordinates()", 2)

        if fname == "getDateAndTime" and len(raw_args) >= 1:
            return _assign_out_vars(raw_args, "_macro_rt.get_date_and_time()", 8)

        if fname == "toScaled" and len(raw_args) >= 1:
            if len(raw_args) >= 2:
                v1, v2 = raw_args[0].strip(), raw_args[1].strip()
                return [f"{v1}, {v2} = _macro_rt.to_scaled({args[0]}, {args[1]})"]
            v1 = raw_args[0].strip()
            return [f"{v1} = _macro_rt.to_scaled({args[0]})"]

        if fname == "toUnscaled" and len(raw_args) >= 1:
            if len(raw_args) >= 2:
                v1, v2 = raw_args[0].strip(), raw_args[1].strip()
                return [f"{v1}, {v2} = _macro_rt.to_unscaled({args[0]}, {args[1]})"]
            v1 = raw_args[0].strip()
            return [f"{v1} = _macro_rt.to_unscaled({args[0]})"]

        if fname == "doWand" and args:
            return [f"_macro_rt.do_wand({', '.join(args)})"]

        if fname == "imageCalculator" and len(args) >= 3:
            return [f"_macro_rt.image_calculator({args[0]}, {args[1]}, {args[2]})"]

        if fname == "setMetadata" and args:
            return [f"_macro_rt.set_metadata({', '.join(args)})"]

        if fname == "setResult" and len(args) >= 3:
            return [f"_macro_rt.set_result({args[0]}, {args[1]}, {args[2]})"]

        if fname == "updateResults":
            return ["pass"]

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
            if cmd_lower == "fill" and len(args) == 1:
                return ["_macro_rt.run_fill()"]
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
                    want_stack = bool(re.search(r"\bduplicate\b", opts_lit, re.IGNORECASE))
                    t_match = re.search(r"title=\[([^\]]+)\]|title=([^\s]+)", opts_lit)
                    new_title = (t_match.group(1) or t_match.group(2)) if t_match else None
                    run_call = f"api.run({cmd_arg}, {args[1]})" if len(args) >= 2 else f"api.run({cmd_arg}, '')"
                    if want_stack:
                        lines = [
                            "_dup_src = api.active_image()",
                            "if _dup_src.roi is None:",
                            "    imp = _dup_src.duplicate()",
                        ]
                        if new_title is not None:
                            lines.append(f"    imp.set_title({new_title!r})")
                        lines.extend([
                            "    _macro_rt._activate_imp(imp)",
                            "else:",
                            f"    {run_call}",
                            "    imp = api.active_image()",
                        ])
                        return lines
                    lines = [
                        "_dup_src = api.active_image()",
                        "if _dup_src.roi is None and _dup_src.stack_size() == 1:",
                        "    imp = _dup_src.duplicate()",
                    ]
                    if new_title is not None:
                        lines.append(f"    imp.set_title({new_title!r})")
                    lines.extend([
                        "    _macro_rt._activate_imp(imp)",
                        "else:",
                        f"    {run_call}",
                        "    imp = api.active_image()",
                    ])
                    return lines
                out = [f"api.run({cmd_arg}, {args[1]})" if len(args) >= 2 else f"api.run({cmd_arg})"]
                out.append("imp = api.active_image()")
                return out

            is_measure = cmd_lower in ("measure", "analyze particles...")
            if len(args) >= 2:
                out = [f"api.run({cmd_arg}, {args[1]})"]
            elif cmd_lower.endswith(("...", "... ")):
                out = [f"api.run({cmd_arg}, '')"]
            else:
                out = [f"api.run({cmd_arg})"]
            if is_measure:
                out.append("results = api.results_to_dicts()")
            return out

        if fname == "saveAs" and len(args) >= 1:
            if len(args) >= 2:
                fmt_lit = ""
                try:
                    fmt_lit = str(ast.literal_eval(args[0])).strip().lower()
                except Exception:
                    fmt_lit = ""
                if fmt_lit in ("results", "measurements", "lut"):
                    return [f"_macro_rt.save_as({args[0]}, {args[1]})"]
                return [f"IJ.save_as(api.active_image(), {args[0]}, {args[1]})"]
            return ["api.run('Save')"]

        if fname == "save" and len(args) >= 1:
            return [f"IJ.save_as(api.active_image(), 'Tiff', {args[0]})"]

        if fname == "rename" and len(args) == 1:
            return [f"api.active_image().set_title({args[0]})"]

        if fname == "print":
            if len(args) >= 2:
                return [f"_macro_rt.print_or_write({', '.join(args)})"]
            if len(args) == 1:
                return [f"print(_macro_rt.log_str({args[0]}))"]
            return ["print(_macro_rt.log_str(''))"]

        if fname == "IJ.log" and len(args) >= 1:
            return [f"IJ.log(_macro_rt.to_str({args[0]}))"]

        if fname == "IJ.renameResults" and args:
            return [f"_macro_rt.ij_rename_results({', '.join(args)})"]

        if fname == "IJ.redirectErrorMessages":
            return [f"_macro_rt.ij_redirect_error_messages({', '.join(args)})"]

        if fname == "IJ.deleteRows" and len(args) >= 2:
            return [f"_macro_rt.ij_delete_rows({args[0]}, {args[1]})"]

        if fname == "setSlice" and len(args) == 1:
            return [f"api.active_image().set_slice(int({args[0]}))"]

        if fname == "setPixel" and len(args) >= 3:
            return [f"_macro_rt.set_pixel({args[0]}, {args[1]}, {args[2]})"]

        if fname == "wait" and len(args) == 1:
            return [f"IJ.wait(int({args[0]}))"]

        if fname == "roiManager" and len(args) >= 1:
            cmd_lit = args[0].strip().lower()
            if "multi-measure" in cmd_lit or "multi measure" in cmd_lit:
                return [f"_macro_rt.roi_manager({', '.join(args)})"]
            if cmd_lit in ("'select'", '"select"') and len(args) >= 2:
                return [f"_macro_rt.roi_manager({args[0]}, {args[1]})"]
            if cmd_lit in ("'count'", '"count"', "'size'", '"size"'):
                return ["get_roi_manager().get_count()"]
            if cmd_lit in ("'index'", '"index"'):
                return ["get_roi_manager().get_selected_index()"]
            if cmd_lit in ("'translate'", '"translate"') and len(args) >= 3:
                return [f"get_roi_manager().translate(float({args[1]}), float({args[2]}))"]
            if len(args) >= 3:
                return [f"_macro_rt.roi_manager({', '.join(args)})"]
            if len(args) == 2:
                return [f"get_roi_manager().run_command({args[0]}, {args[1]})"]
            return [f"get_roi_manager().run_command({args[0]})"]

        if fname == "RoiManager.multiCrop" and args:
            return [f"_macro_rt.roi_manager_multi_crop({', '.join(args)})"]
        if fname == "RoiManager.select" and args:
            return [f"_macro_rt.roi_manager_select({args[0]})"]
        if fname == "RoiManager.selectByName" and args:
            return [f"_macro_rt.roi_manager_select_by_name({args[0]})"]
        if fname == "RoiManager.scale" and len(args) >= 2:
            return [f"_macro_rt.roi_manager_scale({', '.join(args)})"]
        if fname == "RoiManager.translate" and len(args) >= 2:
            return [f"_macro_rt.roi_manager_translate({args[0]}, {args[1]})"]

        # Table.* statements
        if fname.startswith("Table."):
            sub = fname.split(".", 1)[1]
            if sub == "showArrays" and len(args) >= 2:
                col_names = [a.strip() for a in raw_args[1:]]
                arr_list = ", ".join(args[1:])
                return [f"_macro_rt.table_show_arrays({args[0]}, [{arr_list}], {col_names!r})"]
            if sub == "showHistogramTable":
                return ["_macro_rt.table_show_histogram_table()"]
            tmap = {
                "create": "table_create",
                "set": "table_set",
                "save": "table_save",
                "sort": "table_sort",
                "renameColumn": "table_rename_column",
                "deleteColumn": "table_delete_column",
                "setColumn": "table_set_column",
                "applyMacro": "table_apply_macro",
                "saveColumnHeaders": "table_save_column_headers",
                "setSelection": "table_set_selection",
                "setLocationAndSize": "table_set_location_and_size",
                "update": "table_update",
                "reset": "table_reset",
                "rename": "table_rename",
                "open": "table_open",
                "deleteRows": "table_delete_rows",
            }
            if sub in tmap:
                return [f"_macro_rt.{tmap[sub]}({', '.join(args)})"]

        # Overlay.* statements
        if fname.startswith("Overlay."):
            sub = fname.split(".", 1)[1]
            if sub == "getBounds" and len(raw_args) >= 5:
                idx_expr = args[0]
                return _assign_out_vars(raw_args[1:5], f"_macro_rt.overlay_get_bounds({idx_expr})", 4)
            omap = {
                "add": "overlay_add",
                "addSelection": "overlay_add_selection",
                "drawLabels": "overlay_draw_labels",
                "setLabelFontSize": "overlay_set_label_font_size",
                "setLabelColor": "overlay_set_label_color",
                "setPosition": "overlay_set_position",
                "selectable": "overlay_selectable",
                "setStrokeColor": "overlay_set_stroke_color",
                "setStrokeWidth": "overlay_set_stroke_width",
                "setFillColor": "overlay_set_fill_color",
                "remove": "overlay_remove",
                "useNamesAsLabels": "overlay_use_names_as_labels",
                "fill": "overlay_fill",
                "hide": "overlay_hide",
                "show": "overlay_show",
                "flatten": "overlay_flatten",
                "measure": "overlay_measure",
                "copy": "overlay_copy",
                "paste": "overlay_paste",
                "moveTo": "overlay_move_to",
                "lineTo": "overlay_line_to",
                "drawLine": "overlay_draw_line",
                "drawRect": "overlay_draw_rect",
                "drawEllipse": "overlay_draw_ellipse",
                "drawString": "overlay_draw_string",
                "cropAndSave": "overlay_crop_and_save",
                "activateSelection": "overlay_activate_selection",
                "xor": "overlay_xor",
                "clear": "overlay_clear",
            }
            if sub in omap:
                return [f"_macro_rt.{omap[sub]}({', '.join(args)})"]

        # Plot.* statements
        if fname.startswith("Plot."):
            sub = fname.split(".", 1)[1]
            if sub == "getLimits" and len(raw_args) >= 4:
                return _assign_out_vars(raw_args, "_macro_rt.plot_get_limits()", 4)
            if sub == "getValues" and len(raw_args) >= 2:
                return _assign_out_vars(raw_args, "_macro_rt.plot_get_values()", 2)
            pmap = {
                "create": "plot_create",
                "show": "plot_show",
                "update": "plot_update",
                "add": "plot_add",
                "setFrameSize": "plot_set_frame_size",
                "setColor": "plot_set_color",
                "setLineWidth": "plot_set_line_width",
                "setStyle": "plot_set_style",
                "setLimits": "plot_set_limits",
                "setLimitsToFit": "plot_set_limits_to_fit",
                "showValues": "plot_show_values",
                "addLegend": "plot_add_legend",
                "setLegend": "plot_add_legend",
                "freeze": "plot_freeze",
                "enableLive": "plot_enable_live",
                "setFontSize": "plot_set_font_size",
                "showHistogramTable": "plot_show_histogram_table",
                "appendToStack": "plot_append_to_stack",
                "addText": "plot_add_text",
                "setLogScaleX": "plot_set_log_scale_x",
                "setLogScaleY": "plot_set_log_scale_y",
            }
            if sub in pmap:
                return [f"_macro_rt.{pmap[sub]}({', '.join(args)})"]

        # Fit.* statements
        if fname.startswith("Fit."):
            sub = fname.split(".", 1)[1]
            if sub == "doFit":
                return [f"_macro_rt.fit_do_fit({', '.join(args)})"]
            if sub == "doWeightedFit":
                return [f"_macro_rt.fit_do_weighted_fit({', '.join(args)})"]
            if sub == "logResults":
                return ["_macro_rt.fit_log_results()"]
            if sub == "plot":
                return ["_macro_rt.fit_plot()"]
            if sub == "getEquation" and len(raw_args) >= 3:
                return _assign_out_vars(raw_args[1:3], f"_macro_rt.fit_get_equation({args[0]})", 2)

        # Roi.* statements
        if fname.startswith("Roi."):
            sub = fname.split(".", 1)[1]
            rmap = {
                "setStrokeColor": "roi_set_stroke_color",
                "setStrokeWidth": "roi_set_stroke_width",
                "setFillColor": "roi_set_fill_color",
            }
            if sub in rmap:
                return [f"_macro_rt.{rmap[sub]}({', '.join(args)})"]

        # List.*, Property.*, String.*, Dialog.* statements
        if fname == "List.clear":
            return ["_macro_rt.list_clear()"]
        if fname == "List.set" and len(args) >= 2:
            return [f"_macro_rt.list_set({args[0]}, {args[1]})"]
        if fname == "Property.set" and len(args) >= 2:
            return [f"_macro_rt.property_set({args[0]}, {args[1]})"]
        if fname == "String.copy" and args:
            return [f"_macro_rt.string_copy({args[0]})"]
        if fname == "String.copyResults":
            return ["_macro_rt.string_copy_results()"]
        if fname == "Dialog.create" and args:
            return [f"_macro_rt.dialog_create({args[0]})"]
        if fname == "Dialog.createNonBlocking" and args:
            return [f"_macro_rt.dialog_create({args[0]}, non_blocking=True)"]
        if fname == "Dialog.addString" and args:
            return [f"_macro_rt.dialog_add('string', {', '.join(args)})"]
        if fname == "Dialog.addNumber" and args:
            return [f"_macro_rt.dialog_add('number', {', '.join(args)})"]
        if fname == "Dialog.addCheckbox" and args:
            return [f"_macro_rt.dialog_add('checkbox', {', '.join(args)})"]
        if fname == "Dialog.addChoice" and args:
            return [f"_macro_rt.dialog_add('choice', {', '.join(args)})"]
        if fname in ("Dialog.addMessage", "Dialog.show"):
            return ["pass"]

        # File.* statements
        if fname == "File.makeDirectory" and len(args) == 1:
            return [f"os.makedirs({args[0]}, exist_ok=True)"]

        if fname == "File.delete" and len(args) == 1:
            return [f"os.remove({args[0]}) if os.path.isfile({args[0]}) else None"]

        if fname == "File.saveString" and len(args) >= 2:
            return [f"_macro_rt.file_save_string({args[0]}, {args[1]})"]

        if fname == "File.append" and len(args) >= 2:
            return [f"_macro_rt.file_append({args[0]}, {args[1]})"]

        if fname == "File.close" and len(args) == 1:
            return [f"_macro_rt.file_close({args[0]})"]

        if fname == "File.setDefaultDir" and len(args) == 1:
            return [f"_macro_rt.file_set_default_dir({args[0]})"]

        if fname == "File.openSequence" and args:
            return [f"imp = _macro_rt.file_open_sequence({', '.join(args)})"]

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
            return [f"{mn_v}, {mx_v}, {mean_v}, {sd_v} = _macro_rt.array_get_statistics({arr_expr})"]

        # Ext.* statements (install + out-parameter-aware invocation)
        if fname == "Ext.install" and args:
            return [f"_macro_rt.ext_install({args[0]})"]

        if fname.startswith("Ext."):
            ext_fn = fname.split(".", 1)[1]
            if not args:
                return [f"_macro_rt.ext_expr({ext_fn!r})"]
            out_lines = [f"_ext_out = _macro_rt.ext_stmt({ext_fn!r}, [{', '.join(args)}])"]
            for idx_a, raw_a in enumerate(raw_args):
                cand_var = raw_a.strip()
                if re.fullmatch(r"[A-Za-z_]\w*", cand_var) and cand_var not in ("true", "false", "null"):
                    out_lines.append(f"{cand_var} = _ext_out[{idx_a}]")
            return out_lines

        if fname == "runMacro" and len(args) >= 1:
            if len(args) >= 2:
                return [f"IJ.run_macro_file({args[0]}, {args[1]})"]
            return [f"IJ.run_macro_file({args[0]})"]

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


def _translate_for_header(header: str) -> tuple[str | None, str, str | None, str | None]:
    """Return `(init_stmt_or_none, loop_header, post_step_or_none, else_stmt_or_none)` for C-style `for`."""
    parts = _split_top_level(header, ";")
    if len(parts) != 3:
        return None, f"# for ({header})", None, None
    init_s, cond_s, step_s = [p.strip() for p in parts]

    # Recognize `i = 0; i < N; i++` -> `for i in range(0, int(N)):` with C-loop final value in `else:`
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
                return (
                    None,
                    f"for {v1} in range(int({stop_expr})):",
                    None,
                    f"_loop_end = int({stop_expr}); {v1} = _loop_end if _loop_end > 0 else 0",
                )
            return (
                None,
                f"for {v1} in range(int({start_expr}), int({stop_expr})):",
                None,
                f"_loop_s, _loop_e = int({start_expr}), int({stop_expr}); {v1} = _loop_e if _loop_e > _loop_s else _loop_s",
            )

    init_py = "; ".join(_translate_single_statement(init_s)) if init_s else None
    cond_py = _translate_expr(cond_s) if cond_s else "True"
    step_py = "; ".join(_translate_single_statement(step_s)) if step_s else None
    return init_py, f"while {cond_py}:", step_py, None


def _hoist_top_level_defs(body_lines: list[str]) -> list[str]:
    """Hoist top-level `def ...` blocks above top-level statements (IJ1 allows forward calls)."""
    defs: list[str] = []
    main: list[str] = []
    i = 0
    n = len(body_lines)
    while i < n:
        ln = body_lines[i]
        if ln.startswith("def ") and ln.rstrip().endswith(":"):
            defs.append(ln)
            i += 1
            while i < n and (not body_lines[i].strip() or body_lines[i].startswith("    ")):
                defs.append(body_lines[i])
                i += 1
            if defs and defs[-1].strip():
                defs.append("")
        else:
            main.append(ln)
            i += 1
    if not defs:
        return body_lines
    return defs + main


def macro_to_python(macro_code: str) -> str:
    """Translate an ImageJ 1.x `.ijm` macro string into executable Fijera Python code.

    Uses `from fijera import api` (plus targeted `fijera.ij1` and runtime imports only
    when needed), converts `//` and `/* ... */` comments to `#` comments, strips trailing
    semicolons, handles string escaping, translates recorded and scripted macro constructs
    (`newImage`, `open`, `selectWindow`, `close`, `makeRectangle`, `makeOval`, `roiManager`,
    `runMacro`, `Table.*`, `Stack.*`, `Overlay.*`, `File.*`, `Plot.*`, `Fit.*`, `Array.*`,
    `String.*`, `Ext.*`, bare zero-arg IJ1 built-ins, `.length`, `getPixel` bitwise ints,
    etc.), and guarantees `ast.parse(output)` succeeds.
    """
    tokens = _split_macro_statements(macro_code)
    body_lines: list[str] = []
    tokens = list(tokens)
    indent = 0
    block_stack: list[dict[str, Any]] = []

    def _emit(line: str, extra_indent: int = 0) -> None:
        pad = "    " * (indent + extra_indent)
        body_lines.append(f"{pad}{line}" if line else "")

    def _mark_has_code() -> None:
        if block_stack:
            block_stack[-1]["has_code"] = True

    def _close_single_blocks(cur_idx: int) -> None:
        nonlocal indent
        next_is_else = (
            cur_idx + 1 < len(tokens)
            and tokens[cur_idx + 1][0] == "stmt"
            and bool(re.match(r"^else\b", tokens[cur_idx + 1][1]))
        )
        while block_stack and block_stack[-1].get("single"):
            info = block_stack.pop()
            if not info["has_code"]:
                _emit("pass")
            if info.get("post_step"):
                _emit(info["post_step"])
            indent = max(0, indent - 1)
            if info.get("else_stmt"):
                _emit("else:")
                _emit(info["else_stmt"], extra_indent=1)
            if next_is_else and info.get("is_if"):
                break

    idx = 0
    while idx < len(tokens):
        kind, text = tokens[idx]

        if kind == "comment":
            _emit(f"# {text}" if text else "#")
            idx += 1
            continue

        if kind == "block_open":
            if not block_stack or block_stack[-1].get("opened"):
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
                if info.get("else_stmt"):
                    _emit("else:")
                    _emit(info["else_stmt"], extra_indent=1)
            _close_single_blocks(idx)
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
                        block_stack.append({"opened": True, "has_code": False, "single": True, "is_if": True, "post_step": None})
                        tokens.insert(idx + 1, ("stmt", inline_rest))
                    elif has_brace:
                        block_stack.append({"opened": False, "has_code": False, "is_if": True, "post_step": None})
                    else:
                        block_stack.append({"opened": True, "has_code": False, "single": True, "is_if": True, "post_step": None})
                    idx += 1
                    continue
            _emit("else:")
            indent += 1
            has_brace = idx + 1 < len(tokens) and tokens[idx + 1][0] == "block_open"
            if rest:
                block_stack.append({"opened": True, "has_code": False, "single": True, "post_step": None})
                tokens.insert(idx + 1, ("stmt", rest))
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
                    block_stack.append({"opened": True, "has_code": False, "single": True, "is_if": True, "post_step": None})
                    tokens.insert(idx + 1, ("stmt", inline_rest))
                elif has_brace:
                    block_stack.append({"opened": False, "has_code": False, "is_if": True, "post_step": None})
                else:
                    block_stack.append({"opened": True, "has_code": False, "single": True, "is_if": True, "post_step": None})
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
                    block_stack.append({"opened": True, "has_code": False, "single": True, "post_step": None})
                    tokens.insert(idx + 1, ("stmt", inline_rest))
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
                init_py, loop_hdr, post_step, else_stmt = _translate_for_header(for_body)
                if init_py:
                    _emit(init_py)
                _emit(loop_hdr)
                indent += 1
                has_brace = idx + 1 < len(tokens) and tokens[idx + 1][0] == "block_open"
                if inline_rest:
                    block_stack.append({"opened": True, "has_code": False, "single": True, "post_step": post_step, "else_stmt": else_stmt})
                    tokens.insert(idx + 1, ("stmt", inline_rest))
                elif has_brace:
                    block_stack.append({"opened": False, "has_code": False, "post_step": post_step, "else_stmt": else_stmt})
                else:
                    block_stack.append({"opened": True, "has_code": False, "single": True, "post_step": post_step, "else_stmt": else_stmt})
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
        _close_single_blocks(idx)
        idx += 1

    while block_stack:
        info = block_stack.pop()
        if not info["has_code"]:
            _emit("pass")
        if info.get("post_step"):
            _emit(info["post_step"])
        indent = max(0, indent - 1)
        if info.get("else_stmt"):
            _emit("else:")
            _emit(info["else_stmt"], extra_indent=1)

    body_lines = _hoist_top_level_defs(body_lines)
    body = "\n".join(body_lines)
    imports = ["from fijera import api"]
    if "math." in body:
        imports.insert(0, "import math")
    if "os." in body:
        imports.insert(0, "import os")
    if "_macro_rt." in body:
        imports.append("from fijera.ext.scripting import _MacroRuntime")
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
    if "get_roi_manager(" in body:
        imports.append("from fijera.ij1.roi_manager import get_roi_manager")
    if "WindowManager." in body:
        imports.append("from fijera.ij1.window_manager import WindowManager")

    prelude = list(imports)
    if "_macro_rt." in body:
        prelude.extend(["", "_macro_rt = _MacroRuntime()"])

    full_code = "\n".join(prelude) + ("\n\n" + body if body else "\n")
    if not full_code.endswith("\n"):
        full_code += "\n"

    # Guarantee ast.parse succeeds without breaking compound headers or indentation
    try:
        ast.parse(full_code)
    except SyntaxError:
        safe_lines: list[str] = [*prelude, ""]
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
            full_code = "\n".join([*prelude, "", *(f"# {ln}" for ln in body_lines)]) + "\n"
            ast.parse(full_code)

    return full_code


# ---------------------------------------------------------------------------
# 5. IJ1 Macro -> Declarative `--pipeline` YAML Translator
# ---------------------------------------------------------------------------


def _eval_macro_str_literal(raw_arg: str) -> str | None:
    """Decode a single macro string literal argument, or return `None` if dynamic."""
    s = raw_arg.strip()
    if len(s) >= 2 and ((s[0] == '"' and s[-1] == '"') or (s[0] == "'" and s[-1] == "'")):
        try:
            val = ast.literal_eval(_normalize_macro_string(s))
            return str(val)
        except Exception:
            return None
    return None


def _slug_step_id(prefix: str, index: int) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", prefix.lower()).strip("_") or "step"
    return f"{slug}_{index}"


def macro_to_pipeline_yaml(macro_code: str) -> str:
    """Convert an ImageJ 1.x `.ijm` macro string into a declarative `--pipeline` YAML spec.

    Produces valid zero-dependency YAML with `version: 1`, `name`, and `steps:` that
    loads and validates cleanly through `pyfiji.ext.pipeline.load_pipeline` and
    `validate_pipeline`:
      * `open("path")` (and literal `Bio-Formats [Windowless] Importer` calls) -> `op: open`
      * `run("Command", "options")` -> `op: ij.run`
      * `saveAs("Format", "path")` / `save("path")` -> `op: save`
      * Other IJ1 statements / control-flow blocks -> `op: ij.macro`
    """
    from pyfiji.ext import doctor as _doctor_mod, pipeline as _pipeline_mod

    tokens = _split_macro_statements(macro_code)
    steps: list[dict[str, Any]] = []
    macro_buf: list[str] = []
    last_image_step: str | None = None
    step_num = 0

    def _flush_macro_buf() -> None:
        nonlocal step_num, last_image_step
        if not macro_buf:
            return
        step_num += 1
        sid = f"macro_{step_num}"
        code_text = "\n".join(macro_buf)
        macro_buf.clear()
        step: dict[str, Any] = {
            "id": sid,
            "op": "ij.macro",
            "params": {"code": code_text},
        }
        if last_image_step is not None:
            step["inputs"] = {"image": f"${{{last_image_step}}}"}
        steps.append(step)
        last_image_step = sid

    i = 0
    n = len(tokens)
    while i < n:
        kind, text = tokens[i]
        if kind == "comment":
            i += 1
            continue

        # Capture braced control-flow blocks intact as `ij.macro` code
        if kind == "stmt" and i + 1 < n and tokens[i + 1][0] == "block_open":
            block_parts = [text, "{"]
            depth = 1
            i += 2
            while i < n and depth > 0:
                bk, bt = tokens[i]
                if bk == "block_open":
                    depth += 1
                    block_parts.append("{")
                elif bk == "block_close":
                    depth -= 1
                    block_parts.append("}")
                elif bk == "stmt":
                    block_parts.append(bt + ";")
                i += 1
            macro_buf.append(" ".join(block_parts))
            continue

        if kind in ("block_open", "block_close"):
            macro_buf.append(text)
            i += 1
            continue

        parsed = _parse_call_stmt(text)
        if parsed is not None:
            fname, raw_args = parsed

            if fname in ("setBatchMode", "waitForUser"):
                i += 1
                continue

            if fname == "open" and len(raw_args) == 1:
                lit_path = _eval_macro_str_literal(raw_args[0])
                if lit_path is not None:
                    _flush_macro_buf()
                    step_num += 1
                    sid = _slug_step_id("open", step_num)
                    steps.append(
                        {
                            "id": sid,
                            "op": "open",
                            "params": {"path": lit_path},
                        }
                    )
                    last_image_step = sid
                    i += 1
                    continue

            if fname == "run" and len(raw_args) in (1, 2):
                lit_cmd = _eval_macro_str_literal(raw_args[0])
                lit_opts = _eval_macro_str_literal(raw_args[1]) if len(raw_args) == 2 else ""
                if lit_cmd is not None and lit_opts is not None:
                    # Promote literal Bio-Formats Importer calls to declarative `op: open`
                    if lit_cmd in ("Bio-Formats Importer", "Bio-Formats Windowless Importer"):
                        bf_path = _doctor_mod._extract_bioformats_open_path(raw_args[1]) if len(raw_args) == 2 else None
                        if bf_path:
                            _flush_macro_buf()
                            step_num += 1
                            sid = _slug_step_id("open", step_num)
                            steps.append(
                                {
                                    "id": sid,
                                    "op": "open",
                                    "params": {"path": bf_path},
                                }
                            )
                            last_image_step = sid
                            i += 1
                            continue
                    _flush_macro_buf()
                    step_num += 1
                    sid = _slug_step_id(lit_cmd, step_num)
                    params: dict[str, Any] = {"command": lit_cmd}
                    if lit_opts:
                        params["options"] = lit_opts
                    step = {"id": sid, "op": "ij.run", "params": params}
                    if last_image_step is not None:
                        step["inputs"] = {"image": f"${{{last_image_step}}}"}
                    steps.append(step)
                    last_image_step = sid
                    i += 1
                    continue

            if fname == "saveAs" and len(raw_args) == 2:
                lit_fmt = _eval_macro_str_literal(raw_args[0])
                lit_path = _eval_macro_str_literal(raw_args[1])
                if lit_fmt is not None and lit_path is not None:
                    _flush_macro_buf()
                    step_num += 1
                    sid = _slug_step_id("save", step_num)
                    step = {
                        "id": sid,
                        "op": "save",
                        "params": {"path": lit_path, "format": lit_fmt},
                    }
                    if last_image_step is not None:
                        step["inputs"] = {"image": f"${{{last_image_step}}}"}
                    steps.append(step)
                    i += 1
                    continue

            if fname == "save" and len(raw_args) == 1:
                lit_path = _eval_macro_str_literal(raw_args[0])
                if lit_path is not None:
                    _flush_macro_buf()
                    step_num += 1
                    sid = _slug_step_id("save", step_num)
                    step = {
                        "id": sid,
                        "op": "save",
                        "params": {"path": lit_path, "format": "Tiff"},
                    }
                    if last_image_step is not None:
                        step["inputs"] = {"image": f"${{{last_image_step}}}"}
                    steps.append(step)
                    i += 1
                    continue

        macro_buf.append(text + ";")
        i += 1

    _flush_macro_buf()

    spec: dict[str, Any] = {
        "version": 1,
        "name": "recorded-macro",
        "steps": steps,
    }
    return "\n".join(_pipeline_mod._dump_yaml_lines(spec)) + "\n"
