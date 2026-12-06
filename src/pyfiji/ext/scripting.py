"""NOT A TRANSCRIPTION — cleanroom Layer-B Fiji Jython shim, macro extensions, and translator.

Provides four complementary scripting bridges on top of `pyfiji.ij1` and `pyfiji.api`
without importing Qt or `PySide6`:

  * `parse_script_parameters(code)`: SciJava `#@` input and `#@output` parameter header
    parser.
  * `run_fiji_python(code, *, arg="", extra_globals=None, params=None)`: executes Fiji-style
    Jython/Python scripts with an isolated, auto-restored `sys.meta_path` shim for
    `ij`, `ij.IJ`, `ij.WindowManager`, `ij.ImagePlus`, `ij.ImageStack`, `ij.gui`,
    `ij.io`, `ij.measure`, `ij.plugin.frame`, and `ij.process`.
  * `PythonMacroExtension`, `register_python_extensions`, `unregister_python_extensions`,
    and `@macro_extension`: exposes Python callables to `.ijm` macros via `Ext.*`
    (`MacroExtension` / `ExtensionDescriptor`).
  * `macro_to_python(macro_code)`: translates recorded ImageJ 1.x `.ijm` macro code into
    executable `from pyfiji import api` Python code.
"""
from __future__ import annotations

import ast
import importlib.abc
import importlib.util
import inspect
import os
import re
import sys
import types
from collections.abc import Callable, Mapping, Sequence
from typing import Any, NamedTuple

import numpy as np

from pyfiji import api
from pyfiji.ij1 import (
    analyzer,
    byte_processor,
    color_processor,
    float_processor,
    ij as ij_mod,
    image_plus,
    image_processor,
    image_stack,
    image_statistics,
    macro,
    measurements as measurements_mod,
    opener as opener_mod,
    overlay as overlay_mod,
    plugin_filter,
    roi as roi_mod,
    roi_manager as roi_manager_mod,
    short_processor,
)
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.file_saver import FileSaver
from pyfiji.ij1.functions import ExtensionDescriptor, Functions, MacroExtension
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import (
    COLOR_256,
    COLOR_RGB,
    GRAY8,
    GRAY16,
    GRAY32,
    ArrayPlanes,
    ImagePlus,
)
from pyfiji.ij1.image_stack import Plane, Stack
from pyfiji.ij1.interpreter import Interpreter
from pyfiji.ij1.overlay import Overlay
from pyfiji.ij1.plot import Plot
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
# 2. Java-camelCase `ij` shim & `run_fiji_python`
# ---------------------------------------------------------------------------

def _camel_to_snake(name: str) -> str:
    s1 = re.sub(r"(.)([A-Z][a-z]+)", r"\1_\2", name)
    return re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", s1).lower()


class _Rect(NamedTuple):
    x: int
    y: int
    width: int
    height: int


class _FloatRect(NamedTuple):
    x: float
    y: float
    width: float
    height: float


class _Polygon:
    """Java `Polygon` / `FloatPolygon` compatibility wrapper."""

    def __init__(self, xpoints: Sequence[int | float], ypoints: Sequence[int | float]):
        self.xpoints = list(xpoints)
        self.ypoints = list(ypoints)
        self.npoints = len(self.xpoints)

    def __iter__(self):
        return iter((self.xpoints, self.ypoints))


def _unwrap(obj: Any) -> Any:
    if hasattr(obj, "_target"):
        return obj._target
    if hasattr(obj, "_plane"):
        return obj._plane
    return obj


class _ProxyMeta(type):
    """Allows `isinstance(wrapped_or_raw, ShimClass)` to recognize underlying `ij1` types."""

    def __instancecheck__(cls, instance: Any) -> bool:
        if type.__instancecheck__(cls, instance):
            return True
        target_cls = cls.__dict__.get("_wrapped_type")
        if target_cls is not None and isinstance(instance, target_cls):
            return True
        inner = getattr(instance, "_target", None)
        if inner is not None:
            if type.__instancecheck__(cls, inner):
                return True
            if target_cls is not None and isinstance(inner, target_cls):
                return True
        roi_type = cls.__dict__.get("_wrapped_roi_type")
        if roi_type is not None:
            raw = _unwrap(instance)
            if isinstance(raw, Roi) and raw.type == roi_type:
                return True
        return False


class _BaseProxy(metaclass=_ProxyMeta):
    """Base wrapper delegating missing camelCase attributes to `snake_case` on `_target`."""

    _target: Any

    def __init__(self, target: Any):
        self._target = target

    def unwrap(self) -> Any:
        return self._target

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self._target!r})"

    def __eq__(self, other: object) -> bool:
        if isinstance(other, _BaseProxy):
            return self._target == other._target
        return self._target == other

    def __getattr__(self, name: str) -> Any:
        if hasattr(self._target, name):
            return getattr(self._target, name)
        snake = _camel_to_snake(name)
        if hasattr(self._target, snake):
            return getattr(self._target, snake)
        if name.startswith("get") and len(name) > 3:
            prop = _camel_to_snake(name[3:])
            if hasattr(self._target, prop):
                val = getattr(self._target, prop)
                return (lambda v=val: v) if not callable(val) else val
        if name.startswith("set") and len(name) > 3:
            prop = _camel_to_snake(name[3:])
            if hasattr(self._target, prop):
                def _setter(v, _prop=prop):
                    setattr(self._target, _prop, _unwrap(v))
                return _setter
        raise AttributeError(f"{type(self).__name__} has no attribute {name!r}")


class _ImageStatisticsProxy(_BaseProxy):
    """Java-camelCase view over `pyfiji.ij1.image_statistics.ImageStatistics`."""

    _wrapped_type = image_statistics.ImageStatistics

    _CAMEL_MAP = {
        "pixelCount": "pixel_count",
        "longPixelCount": "long_pixel_count",
        "stdDev": "std_dev",
        "xCentroid": "x_centroid",
        "yCentroid": "y_centroid",
        "xCenterOfMass": "x_center_of_mass",
        "yCenterOfMass": "y_center_of_mass",
        "areaFraction": "area_fraction",
        "lowerThreshold": "lower_threshold",
        "upperThreshold": "upper_threshold",
        "histMin": "hist_min",
        "histMax": "hist_max",
        "maxCount": "max_count",
        "nBins": "n_bins",
        "binSize": "bin_size",
        "roiX": "roi_x",
        "roiY": "roi_y",
        "roiWidth": "roi_width",
        "roiHeight": "roi_height",
        "histYMax": "hist_y_max",
        "stackStatistics": "stack_statistics",
        "longHistogram": "long_histogram",
    }

    def __getattr__(self, name: str) -> Any:
        mapped = self._CAMEL_MAP.get(name, name)
        if hasattr(self._target, mapped):
            return getattr(self._target, mapped)
        return super().__getattr__(name)


class ShimCalibration(_BaseProxy):
    """Java-camelCase wrapper over `pyfiji.ij1.calibration.Calibration`."""

    _wrapped_type = Calibration

    def __new__(cls, target: Any = None, *args, **kwargs):
        inst = super().__new__(cls)
        return inst

    def __init__(self, target: Any = None):
        if isinstance(target, Calibration):
            super().__init__(target)
        else:
            super().__init__(Calibration())

    @property
    def pixelWidth(self) -> float:
        return float(self._target.pixel_width)

    @pixelWidth.setter
    def pixelWidth(self, val: float) -> None:
        self._target.pixel_width = float(val)

    @property
    def pixelHeight(self) -> float:
        return float(self._target.pixel_height)

    @pixelHeight.setter
    def pixelHeight(self, val: float) -> None:
        self._target.pixel_height = float(val)

    @property
    def pixelDepth(self) -> float:
        return float(self._target.pixel_depth)

    @pixelDepth.setter
    def pixelDepth(self, val: float) -> None:
        self._target.pixel_depth = float(val)

    @property
    def frameInterval(self) -> float:
        return float(self._target.frame_interval)

    @frameInterval.setter
    def frameInterval(self, val: float) -> None:
        self._target.frame_interval = float(val)

    def getUnit(self) -> str:
        return self._target.get_unit()

    def setUnit(self, unit: str) -> None:
        self._target.set_unit(unit)

    def getUnits(self) -> str:
        return self._target.get_units()

    def getTimeUnit(self) -> str:
        return self._target.get_time_unit()

    def setTimeUnit(self, unit: str) -> None:
        self._target.set_time_unit(unit)

    def getX(self, x: float) -> float:
        return self._target.get_x(x)

    def getY(self, y: float) -> float:
        return self._target.get_y(y)

    def getZ(self, z: float) -> float:
        return self._target.get_z(z)

    def getCValue(self, value: float) -> float:
        return self._target.get_c_value(value)

    def getRawValue(self, value: float) -> float:
        return self._target.get_raw_value(value)

    def scaled(self) -> bool:
        return self._target.scaled()

    def calibrated(self) -> bool:
        return self._target.calibrated()

    def copy(self) -> "ShimCalibration":
        return ShimCalibration(self._target.copy())


class ShimRoi(_BaseProxy):
    """Java-camelCase wrapper over `pyfiji.ij1.roi.Roi`."""

    _wrapped_type = Roi

    RECTANGLE = roi_mod.RECTANGLE
    OVAL = roi_mod.OVAL
    POLYGON = roi_mod.POLYGON
    FREEROI = roi_mod.FREEROI
    TRACED_ROI = roi_mod.TRACED_ROI
    LINE = roi_mod.LINE
    POLYLINE = roi_mod.POLYLINE
    FREELINE = roi_mod.FREELINE
    ANGLE = roi_mod.ANGLE
    COMPOSITE = roi_mod.COMPOSITE
    POINT = roi_mod.POINT

    def __init__(self, *args, **kwargs):
        if len(args) == 1 and isinstance(args[0], Roi):
            super().__init__(args[0])
            return
        if len(args) == 1 and isinstance(args[0], ShimRoi):
            super().__init__(args[0]._target)
            return
        if len(args) == 4:
            x, y, w, h = args
            if any(isinstance(v, float) for v in (x, y, w, h)):
                r = roi_mod.of_doubles(x, y, w, h)
            else:
                r = Roi(int(x), int(y), int(w), int(h), **kwargs)
            super().__init__(r)
            return
        if len(args) == 5:
            x, y, w, h, arc = args
            r = roi_mod.of_doubles(x, y, w, h, corner_diameter=int(arc))
            super().__init__(r)
            return
        super().__init__(Roi(*args, **kwargs))

    def getBounds(self) -> _Rect:
        x, y, w, h = self._target.bounds_rect()
        return _Rect(int(x), int(y), int(w), int(h))

    def getFloatBounds(self) -> _FloatRect:
        x, y, w, h = self._target.float_bounds()
        return _FloatRect(float(x), float(y), float(w), float(h))

    def getXBase(self) -> float:
        return float(self._target.float_bounds()[0])

    def getYBase(self) -> float:
        return float(self._target.float_bounds()[1])

    def getFloatWidth(self) -> float:
        return float(self._target.float_bounds()[2])

    def getFloatHeight(self) -> float:
        return float(self._target.float_bounds()[3])

    def getType(self) -> int:
        return int(self._target.type)

    def getTypeAsString(self) -> str:
        return self._target.type_as_string()

    def getName(self) -> str | None:
        return self._target.name

    def setName(self, name: str | None) -> None:
        self._target.name = name

    def getStrokeColor(self):
        return self._target.stroke_color

    def setStrokeColor(self, color) -> None:
        self._target.stroke_color = color

    def getFillColor(self):
        return self._target.fill_color

    def setFillColor(self, color) -> None:
        self._target.set_fill_color(color)

    def getStrokeWidth(self) -> float:
        return float(self._target.stroke_width)

    def setStrokeWidth(self, width: float) -> None:
        self._target.set_stroke_width(float(width))

    def setPosition(self, *args) -> None:
        self._target.set_position(*args)

    def getPosition(self) -> int:
        return int(self._target.get_position())

    def getCPosition(self) -> int:
        return int(self._target.c_position())

    def getZPosition(self) -> int:
        return int(self._target.z_position())

    def getTPosition(self) -> int:
        return int(self._target.t_position())

    def contains(self, x: int, y: int) -> bool:
        return bool(self._target.contains(int(x), int(y)))

    def isArea(self) -> bool:
        return bool(self._target.is_area())

    def isLine(self) -> bool:
        return bool(self._target.is_line())

    def getLength(self) -> float:
        return float(self._target.get_length())

    def getPolygon(self) -> _Polygon:
        xs, ys = self._target.polygon()
        return _Polygon(xs, ys)

    def getFloatPolygon(self) -> _Polygon:
        xs, ys = self._target.float_polygon()
        return _Polygon(xs, ys)

    def clone(self) -> "ShimRoi":
        return ShimRoi(self._target.clone())


class ShimOvalRoi(ShimRoi):
    """Java `ij.gui.OvalRoi` compatibility constructor and instance matcher."""

    _wrapped_roi_type = roi_mod.OVAL

    def __init__(self, x: float, y: float, width: float, height: float):
        if any(isinstance(v, float) for v in (x, y, width, height)):
            ix = int(x)
            iy = int(y)
            iw = max(1, int(np.ceil(width)))
            ih = max(1, int(np.ceil(height)))
            r = Roi(
                ix,
                iy,
                iw,
                ih,
                type=roi_mod.OVAL,
                bounds=(float(x), float(y), float(width), float(height)),
                sub_pixel=True,
            )
        else:
            r = Roi(int(x), int(y), max(1, int(width)), max(1, int(height)), type=roi_mod.OVAL)
        super().__init__(r)


class ShimPolygonRoi(ShimRoi):
    """Java `ij.gui.PolygonRoi` compatibility constructor."""

    _wrapped_roi_type = roi_mod.POLYGON

    def __init__(self, xs: Sequence[float], ys: Sequence[float], n_or_type: int, roi_type: int | None = None):
        if roi_type is None:
            actual_type = int(n_or_type)
            xs_use = list(xs)
            ys_use = list(ys)
        else:
            n = int(n_or_type)
            actual_type = int(roi_type)
            xs_use = list(xs)[:n]
            ys_use = list(ys)[:n]
        r = roi_mod.polygon_roi_from_points(xs_use, ys_use, actual_type)
        super().__init__(r)


class ShimLine(ShimRoi):
    """Java `ij.gui.Line` compatibility constructor."""

    _wrapped_roi_type = roi_mod.LINE

    def __init__(self, x1: float, y1: float, x2: float, y2: float):
        super().__init__(roi_mod.line_roi(float(x1), float(y1), float(x2), float(y2)))


class ShimPointRoi(ShimRoi):
    """Java `ij.gui.PointRoi` compatibility constructor."""

    _wrapped_roi_type = roi_mod.POINT

    def __init__(self, xs: Sequence[float] | float, ys: Sequence[float] | float | None = None):
        if isinstance(xs, (int, float)) and isinstance(ys, (int, float)):
            r = roi_mod.make_point_roi([float(xs)], [float(ys)])
        else:
            r = roi_mod.make_point_roi(xs, ys)
        super().__init__(r)


class ShimOverlay(_BaseProxy):
    """Java-camelCase wrapper over `pyfiji.ij1.overlay.Overlay`."""

    _wrapped_type = Overlay

    def __init__(self, target: Any = None):
        if isinstance(target, Overlay):
            super().__init__(target)
        elif isinstance(target, ShimRoi):
            ov = Overlay()
            ov.add(_unwrap(target))
            super().__init__(ov)
        elif isinstance(target, Roi):
            ov = Overlay()
            ov.add(target)
            super().__init__(ov)
        else:
            super().__init__(Overlay())

    def add(self, roi: Any, name: str | None = None) -> None:
        raw = _unwrap(roi)
        if name is not None:
            raw.name = name
        self._target.add(raw)

    def addElement(self, roi: Any) -> None:
        self._target.add_element(_unwrap(roi))

    def clear(self) -> None:
        self._target.clear()

    def size(self) -> int:
        return int(self._target.size())

    def __len__(self) -> int:
        return len(self._target)

    def get(self, index: int) -> ShimRoi:
        return ShimRoi(self._target.get(int(index)))

    def remove(self, index_or_roi: Any) -> None:
        if isinstance(index_or_roi, int):
            self._target.remove(index_or_roi)
        else:
            self._target.remove(_unwrap(index_or_roi))

    def contains(self, roi: Any) -> bool:
        return bool(self._target.contains(_unwrap(roi)))

    def duplicate(self) -> "ShimOverlay":
        return ShimOverlay(self._target.duplicate())

    def toArray(self) -> list[ShimRoi]:
        return [ShimRoi(r) for r in self._target]

    def setStrokeColor(self, color) -> None:
        self._target.set_stroke_color(color)

    def setStrokeWidth(self, width: float) -> None:
        self._target.set_stroke_width(float(width))

    def setFillColor(self, color) -> None:
        self._target.set_fill_color(color)

    def drawLabels(self, b: bool) -> None:
        self._target.draw_labels(bool(b))

    def drawNames(self, b: bool) -> None:
        self._target.draw_names(bool(b))

    def drawBackgrounds(self, b: bool) -> None:
        self._target.draw_backgrounds(bool(b))


class ShimGenericDialog(_BaseProxy):
    """Java-camelCase wrapper over `pyfiji.ij1.generic_dialog.GenericDialog`."""

    _wrapped_type = GenericDialog

    def __init__(self, title: str = ""):
        if isinstance(title, GenericDialog):
            super().__init__(title)
        else:
            super().__init__(GenericDialog(str(title)))

    def addStringField(self, label: str, default_text: str, columns: int = 8) -> None:
        self._target.add_string_field(label, default_text, columns)

    def addNumericField(self, label: str, default_value: float, digits: int = 0, columns: int = 6, units: str = "") -> None:
        self._target.add_numeric_field(label, default_value, digits, columns, units)

    def addCheckbox(self, label: str, default_value: bool) -> None:
        self._target.add_checkbox(label, bool(default_value))

    def addChoice(self, label: str, items: Sequence[str], default_item: str) -> None:
        self._target.add_choice(label, list(items), default_item)

    def addSlider(self, label: str, min_val: float, max_val: float, default_val: float, step_size: float = 0.0) -> None:
        self._target.add_slider(label, min_val, max_val, default_val, step_size)

    def addMessage(self, text: str) -> None:
        self._target.add_message(text)

    def addRadioButtonGroup(self, label: str | None, items: Sequence[str], rows: int, columns: int, default_item: str) -> None:
        self._target.add_radio_button_group(label, list(items), rows, columns, default_item)

    def showDialog(self) -> None:
        self._target.show_dialog()

    def wasCanceled(self) -> bool:
        return bool(self._target.was_canceled())

    def wasOKed(self) -> bool:
        return bool(self._target.was_oked())

    def getNextString(self) -> str:
        return str(self._target.get_next_string())

    def getNextNumber(self) -> float:
        return float(self._target.get_next_number())

    def getNextBoolean(self) -> bool:
        return bool(self._target.get_next_boolean())

    def getNextChoice(self) -> str:
        return str(self._target.get_next_choice())

    def getNextChoiceIndex(self) -> int:
        return int(self._target.get_next_choice_index())

    def getNextRadioButton(self) -> str:
        return str(self._target.get_next_radio_button())


class ShimPlot(_BaseProxy):
    """Java-camelCase wrapper over `pyfiji.ij1.plot.Plot`."""

    _wrapped_type = Plot

    def __init__(self, title: str = "Plot", x_label: str = "", y_label: str = "", x_values=None, y_values=None):
        if isinstance(title, Plot):
            super().__init__(title)
        elif x_values is not None and y_values is not None:
            super().__init__(Plot(str(title), str(x_label), str(y_label), list(x_values), list(y_values)))
        else:
            super().__init__(Plot(str(title), str(x_label), str(y_label)))

    def add(self, shape: str, x_values, y_values=None) -> None:
        if y_values is None:
            self._target.add(shape, list(x_values))
        else:
            self._target.add(shape, list(x_values), list(y_values))

    def addPoints(self, x_values, y_values, shape: int = 0) -> None:
        self._target.add_points(list(x_values), list(y_values), shape)

    def setLimits(self, x_min: float, x_max: float, y_min: float, y_max: float) -> None:
        self._target.set_limits(float(x_min), float(x_max), float(y_min), float(y_max))

    def setXYLabels(self, x_label: str, y_label: str) -> None:
        self._target.set_xy_labels(str(x_label), str(y_label))

    def setColor(self, color, color2=None) -> None:
        if color2 is None:
            self._target.set_color(color)
        else:
            self._target.set_color(color, color2)

    def setLineWidth(self, width: float) -> None:
        self._target.set_line_width(float(width))

    def setLegend(self, labels: str, options: str = "") -> None:
        self._target.set_legend(labels, options)

    def draw(self) -> None:
        self._target.draw()

    def getProcessor(self) -> "ShimImageProcessor":
        return _wrap_plane(self._target.get_processor())

    def getImagePlus(self) -> "ShimImagePlus":
        return ShimImagePlus(self._target.get_image_plus())

    def show(self):
        if image_plus.show_listener is not None or macro.is_batch_mode() or IJ.is_macro():
            return self._target.show()
        imp = self._target.get_image_plus()
        WindowManager.set_current_image(imp)
        return None


class ShimResultsTable(_BaseProxy):
    """Java-camelCase wrapper over `pyfiji.ij1.results_table.ResultsTable`."""

    _wrapped_type = ResultsTable

    def __init__(self, target: Any = None):
        if isinstance(target, ResultsTable):
            super().__init__(target)
        else:
            super().__init__(ResultsTable())

    @staticmethod
    def getResultsTable(window_title: str | None = None) -> "ShimResultsTable":
        if window_title is None:
            return ShimResultsTable(analyzer.get_results_table())
        win = WindowManager.get_window(window_title)
        if win is not None and hasattr(win, "get_results_table"):
            rt = win.get_results_table()
            if rt is not None:
                return ShimResultsTable(rt)
        return ShimResultsTable(analyzer.get_results_table())

    def nResults(self) -> int:
        return int(self._target.size())

    def size(self) -> int:
        return int(self._target.size())

    def getCounter(self) -> int:
        return int(self._target.get_counter())

    def incrementCounter(self) -> None:
        self._target.increment_counter()

    def addRow(self) -> None:
        self._target.add_row()

    def addValue(self, column: str | int, value: float | str) -> None:
        self._target.add_value(column, value)

    def setValue(self, column: str | int, row: int, value: float | str | None) -> None:
        self._target.set_value(column, int(row), value)

    def getValue(self, column: str | int, row: int) -> float:
        if isinstance(column, int):
            return float(self._target.get_value_as_double(column, int(row)))
        return float(self._target.get_value(column, int(row)))

    def getValueAsDouble(self, column: int, row: int) -> float:
        return float(self._target.get_value_as_double(int(column), int(row)))

    def getStringValue(self, column: str | int, row: int) -> str:
        return str(self._target.get_string_value(column, int(row)))

    def addLabel(self, *args) -> None:
        self._target.add_label(*args)

    def setLabel(self, label: str | None, row: int) -> None:
        self._target.set_label(label, int(row))

    def getLabel(self, row: int) -> str | None:
        return self._target.get_label(int(row))

    def getHeadings(self) -> list[str]:
        return list(self._target.get_headings())

    def getColumnHeadings(self) -> str:
        return self._target.get_column_headings()

    def getColumnIndex(self, heading: str) -> int:
        return int(self._target.get_column_index(heading))

    def getColumn(self, column: str | int):
        return self._target.get_column(column)

    def columnExists(self, column: int) -> bool:
        return bool(self._target.column_exists(int(column)))

    def getLastColumn(self) -> int:
        return int(self._target.get_last_column())

    def deleteRow(self, row: int) -> None:
        self._target.delete_row(int(row))

    def reset(self) -> None:
        self._target.reset()

    def show(self, window_title: str = "Results") -> None:
        self._target.show(window_title)

    def save(self, path: str | os.PathLike[str]) -> bool:
        return bool(self._target.save(os.fspath(path)))

    def saveAs(self, path: str | os.PathLike[str]) -> bool:
        return bool(self._target.save_as(os.fspath(path)))

    def updateResults(self) -> None:
        self._target.update_results()


class ShimRoiManager(_BaseProxy):
    """Java-camelCase wrapper over `pyfiji.ij1.roi_manager.RoiManager`."""

    _wrapped_type = roi_manager_mod.RoiManager

    def __init__(self, target: Any = None):
        if isinstance(target, roi_manager_mod.RoiManager):
            super().__init__(target)
        else:
            mgr = roi_manager_mod.get_roi_manager()
            super().__init__(mgr)

    @staticmethod
    def getRoiManager() -> "ShimRoiManager":
        return ShimRoiManager(roi_manager_mod.get_roi_manager())

    @staticmethod
    def getInstance() -> "ShimRoiManager | None":
        inst = roi_manager_mod.get_instance()
        return ShimRoiManager(inst) if inst is not None else None

    @staticmethod
    def getInstance2() -> "ShimRoiManager | None":
        inst = roi_manager_mod.get_instance2()
        return ShimRoiManager(inst) if inst is not None else None

    def addRoi(self, roi: Any) -> None:
        self._target.add_roi(_unwrap(roi))

    def add(self, *args) -> None:
        if len(args) == 2:
            self._target.add(bool(args[0]), bool(args[1]))
        elif len(args) == 3:
            self._target.add_at(_unwrap(args[0]), _unwrap(args[1]), int(args[2]))
        else:
            raise TypeError(f"RoiManager.add expects 2 or 3 args, got {len(args)}")

    def getCount(self) -> int:
        return int(self._target.get_count())

    def getRoi(self, index: int) -> ShimRoi | None:
        r = self._target.get_roi(int(index))
        return ShimRoi(r) if r is not None else None

    def getRoisAsArray(self) -> list[ShimRoi]:
        return [ShimRoi(r) for r in self._target.get_rois_as_array()]

    def getRoiIndex(self, roi: Any) -> int:
        return int(self._target.get_roi_index(_unwrap(roi)))

    def getName(self, index: int) -> str:
        return str(self._target.get_name(int(index)))

    def select(self, *args) -> None:
        unwrapped = [_unwrap(a) for a in args]
        self._target.select(*unwrapped)

    def deselect(self, *args) -> None:
        if args:
            self._target.deselect_roi(_unwrap(args[0]))
        else:
            self._target.deselect()

    def runCommand(self, *args):
        unwrapped = [_unwrap(a) for a in args]
        return self._target.run_command(*unwrapped)

    def measure(self, imp: Any = None) -> bool:
        target_imp = WindowManager.current_image if imp is None else _unwrap(imp)
        return bool(self._target.measure(target_imp))

    def reset(self) -> None:
        self._target.reset()

    def close(self) -> None:
        self._target.close()

    def save(self, path: str | os.PathLike[str]) -> bool:
        return bool(self._target.save(os.fspath(path)))

    def open(self, path: str | os.PathLike[str]) -> None:
        self._target.open(os.fspath(path))

    def rename(self, *args) -> None:
        if len(args) == 2:
            self._target.rename_at(int(args[0]), str(args[1]))
        elif len(args) == 1:
            self._target.rename(str(args[0]))
        else:
            raise TypeError(f"RoiManager.rename expects 1 or 2 args, got {len(args)}")

    def delete(self) -> None:
        self._target.delete(False)


class ShimImageProcessor(metaclass=_ProxyMeta):
    """Java-style `ij.process.ImageProcessor` proxy backed by a `Plane`."""

    _wrapped_type = Plane

    RED_LUT = image_processor.RED_LUT
    BLACK_AND_WHITE_LUT = image_processor.BLACK_AND_WHITE_LUT
    NO_LUT_UPDATE = image_processor.NO_LUT_UPDATE
    OVER_UNDER_LUT = image_processor.OVER_UNDER_LUT

    def __init__(self, plane: Plane, imp: ImagePlus | None = None):
        self._plane = plane
        self._imp = imp
        self._roi: tuple[int, int, int, int] | None = None
        self._mask: np.ndarray | None = None
        self._min_threshold: float | None = None
        self._max_threshold: float | None = None
        self._value: float = 0.0
        self._line_width: int = 1

    @property
    def _target(self) -> Plane:
        return self._plane

    def unwrap(self) -> Plane:
        return self._plane

    def getWidth(self) -> int:
        return int(self._plane.width)

    def getHeight(self) -> int:
        return int(self._plane.height)

    def getPixelCount(self) -> int:
        return int(self._plane.width * self._plane.height)

    def getBitDepth(self) -> int:
        return int(self._plane.bit_depth)

    def getPixels(self) -> np.ndarray:
        return self._plane.pixels

    def get(self, x: int, y: int) -> int | float:
        val = self._plane.pixels[int(y), int(x)]
        return float(val) if self._plane.image_type == GRAY32 else int(val)

    def set(self, x: int, y: int, value: float | int) -> None:
        arr = self._plane.pixels
        if self._plane.image_type == GRAY8 or self._plane.image_type == COLOR_256:
            arr[int(y), int(x)] = np.uint8(max(0, min(255, int(value))))
        elif self._plane.image_type == GRAY16:
            arr[int(y), int(x)] = np.uint16(max(0, min(65535, int(value))))
        elif self._plane.image_type == GRAY32:
            arr[int(y), int(x)] = np.float32(value)
        else:
            arr[int(y), int(x)] = np.uint32(int(value) & 0xFFFFFFFF)

    def getPixel(self, x: int, y: int) -> int | float:
        return self.get(x, y)

    def putPixel(self, x: int, y: int, value: float | int) -> None:
        self.set(x, y, value)

    def getPixelValue(self, x: int, y: int) -> float:
        return float(self._plane.pixels[int(y), int(x)])

    def putPixelValue(self, x: int, y: int, value: float) -> None:
        self.set(x, y, value)

    def getf(self, x: int, y: int | None = None) -> float:
        if y is None:
            return float(self._plane.pixels.ravel()[int(x)])
        return float(self._plane.pixels[int(y), int(x)])

    def setf(self, x: int, y_or_val: float, value: float | None = None) -> None:
        if value is None:
            self._plane.pixels.ravel()[int(x)] = y_or_val
        else:
            self.set(x, int(y_or_val), value)

    def getMin(self) -> float:
        return float(self._plane.range()[0])

    def getMax(self) -> float:
        return float(self._plane.range()[1])

    def setMinAndMax(self, lo: float, hi: float) -> None:
        self._plane = Plane(
            self._plane.pixels,
            self._plane.image_type,
            float(lo),
            float(hi),
            self._plane.palette,
            self._plane.c_table,
        )
        if self._imp is not None:
            self._imp.set_display_range(float(lo), float(hi))

    def resetMinAndMax(self) -> None:
        lo = float(np.nanmin(self._plane.pixels))
        hi = float(np.nanmax(self._plane.pixels))
        self.setMinAndMax(lo, hi)

    def setThreshold(self, min_t: float, max_t: float, lut_update: int = 0) -> None:
        self._min_threshold = float(min_t)
        self._max_threshold = float(max_t)
        if self._imp is not None:
            self._imp.set_threshold(float(min_t), float(max_t), int(lut_update))

    def resetThreshold(self) -> None:
        self._min_threshold = None
        self._max_threshold = None
        if self._imp is not None:
            self._imp.reset_threshold()

    def getMinThreshold(self) -> float:
        if self._min_threshold is not None:
            return self._min_threshold
        if self._imp is not None and self._imp.is_threshold():
            return float(self._imp.processor().dmin or 0.0)
        return float(image_plus.NO_THRESHOLD)

    def getMaxThreshold(self) -> float:
        if self._max_threshold is not None:
            return self._max_threshold
        return float(image_plus.NO_THRESHOLD)

    def setRoi(self, *args) -> None:
        if len(args) == 1:
            r = _unwrap(args[0])
            self._roi = None if r is None else tuple(r.bounds_rect())
        elif len(args) == 4:
            self._roi = (int(args[0]), int(args[1]), int(args[2]), int(args[3]))
        else:
            raise TypeError(f"setRoi expects 1 or 4 args, got {len(args)}")

    def resetRoi(self) -> None:
        self._roi = None
        self._mask = None

    def getRoi(self) -> _Rect:
        if self._roi is None:
            return _Rect(0, 0, self.getWidth(), self.getHeight())
        return _Rect(*self._roi)

    def setMask(self, mask: Any) -> None:
        self._mask = None if mask is None else np.asarray(_unwrap(mask))

    def getMask(self) -> np.ndarray | None:
        return self._mask

    def invert(self) -> None:
        arr = self._plane.pixels
        if self._plane.image_type in (GRAY8, COLOR_256):
            arr[...] = (255 - arr).astype(np.uint8)
        elif self._plane.image_type == GRAY16:
            short_processor.invert(arr)
        elif self._plane.image_type == GRAY32:
            lo, hi = self.getMin(), self.getMax()
            arr[...] = (lo + hi - arr).astype(np.float32)
        else:
            rgb = arr & 0x00FFFFFF
            arr[...] = (0xFF000000 | ((~rgb) & 0x00FFFFFF)).astype(np.uint32)

    def add(self, value: float) -> None:
        arr = self._plane.pixels
        if self._plane.image_type in (GRAY8, COLOR_256):
            byte_processor.add(arr, value, rect=self._roi)
        elif self._plane.image_type == GRAY16:
            short_processor.add(arr, value, rect=self._roi)
        elif self._plane.image_type == GRAY32:
            arr[...] = (arr + np.float32(value)).astype(np.float32)

    def multiply(self, value: float) -> None:
        arr = self._plane.pixels
        if self._plane.image_type in (GRAY8, COLOR_256):
            byte_processor.multiply(arr, value, rect=self._roi)
        elif self._plane.image_type == GRAY16:
            short_processor.multiply(arr, value, rect=self._roi)
        elif self._plane.image_type == GRAY32:
            float_processor.multiply(arr, value, rect=self._roi)
        elif self._plane.image_type == COLOR_RGB:
            color_processor.multiply(arr, value, rect=self._roi)

    def threshold(self, level: int) -> None:
        arr = self._plane.pixels
        if self._plane.image_type in (GRAY8, COLOR_256):
            byte_processor.threshold(arr, int(level))
        elif self._plane.image_type == GRAY16:
            short_processor.threshold(arr, int(level))
        elif self._plane.image_type == GRAY32:
            arr[...] = np.where(arr <= level, np.float32(0.0), np.float32(255.0))

    def medianFilter(self) -> None:
        arr = self._plane.pixels
        if self._plane.image_type in (GRAY8, COLOR_256):
            byte_processor.median_filter(arr)
        elif self._plane.image_type == COLOR_RGB:
            color_processor.filter_rgb(arr, color_processor.RGB_MEDIAN)

    def erode(self) -> None:
        if self._plane.image_type in (GRAY8, COLOR_256):
            byte_processor.erode(self._plane.pixels)

    def dilate(self) -> None:
        if self._plane.image_type in (GRAY8, COLOR_256):
            byte_processor.dilate(self._plane.pixels)

    def outline(self) -> None:
        if self._plane.image_type in (GRAY8, COLOR_256):
            byte_processor.outline(self._plane.pixels)

    def skeletonize(self) -> None:
        if self._plane.image_type in (GRAY8, COLOR_256):
            byte_processor.skeletonize(self._plane.pixels)

    def findEdges(self) -> None:
        if self._plane.image_type in (GRAY8, COLOR_256):
            byte_processor.filter_edge(self._plane.pixels)

    def blurGaussian(self, sigma: float) -> None:
        from pyfiji.ij1.gaussian_blur import GaussianBlur

        gb = GaussianBlur()
        gb.blur_gaussian(self._plane.pixels, float(sigma), float(sigma), 0.0002)

    def duplicate(self) -> "ShimImageProcessor":
        dup_plane = Plane(
            np.array(self._plane.pixels, copy=True),
            self._plane.image_type,
            self._plane.dmin,
            self._plane.dmax,
            None if self._plane.palette is None else np.array(self._plane.palette, copy=True),
            None if self._plane.c_table is None else np.array(self._plane.c_table, copy=True),
        )
        return _wrap_plane(dup_plane)

    def convertToByte(self, do_scaling: bool = True) -> "ShimByteProcessor":
        return ShimByteProcessor(image_processor.convert_to_byte(self._plane, bool(do_scaling)))

    def convertToShort(self, do_scaling: bool = True) -> "ShimShortProcessor":
        return ShimShortProcessor(image_processor.convert_to_short(self._plane, bool(do_scaling)))

    def convertToFloat(self) -> "ShimFloatProcessor":
        return ShimFloatProcessor(image_processor.convert_to_float(self._plane))

    def convertToRGB(self) -> "ShimColorProcessor":
        return ShimColorProcessor(image_processor.convert_to_rgb(self._plane))

    def getStatistics(self) -> _ImageStatisticsProxy:
        cal = self._imp.get_calibration() if self._imp is not None else None
        st = image_statistics.get_statistics(
            self._plane,
            image_statistics.MIN_MAX | image_statistics.MODE | image_statistics.CENTROID,
            cal=cal,
            rect=self._roi,
            mask=self._mask,
        )
        return _ImageStatisticsProxy(st)

    def getStats(self) -> _ImageStatisticsProxy:
        return self.getStatistics()

    def setValue(self, value: float) -> None:
        self._value = float(value)

    def setColor(self, value: float) -> None:
        self._value = float(value)

    def setLineWidth(self, width: int) -> None:
        self._line_width = int(width)

    def fill(self, roi: Any = None) -> None:
        target_roi = self._roi if roi is None else _unwrap(roi)
        if target_roi is None:
            self._plane.pixels[...] = self._value
        elif isinstance(target_roi, tuple):
            x, y, w, h = target_roi
            self._plane.pixels[y : y + h, x : x + w] = self._value
        elif isinstance(target_roi, Roi):
            x, y, w, h = target_roi.bounds_rect()
            mask = roi_mod.get_mask(target_roi)
            if mask is None:
                self._plane.pixels[y : y + h, x : x + w] = self._value
            else:
                sub = self._plane.pixels[y : y + h, x : x + w]
                sub[mask > 0] = self._value


def _init_processor_plane(
    image_type: int,
    dtype: Any,
    width_or_plane: Any,
    height: int | None = None,
    pixels: Any = None,
) -> tuple[Plane, ImagePlus | None]:
    if isinstance(width_or_plane, Plane):
        return width_or_plane, None
    if isinstance(width_or_plane, ShimImageProcessor):
        return width_or_plane._plane, width_or_plane._imp
    if isinstance(width_or_plane, np.ndarray):
        arr = np.asarray(width_or_plane, dtype=dtype)
        return Plane(arr, image_type), None
    w = int(width_or_plane)
    h = int(height if height is not None else w)
    if pixels is not None:
        arr = np.asarray(pixels, dtype=dtype).reshape((h, w))
    else:
        arr = np.zeros((h, w), dtype=dtype)
    return Plane(arr, image_type), None


class ShimByteProcessor(ShimImageProcessor):
    """Java `ij.process.ByteProcessor` proxy."""

    def __init__(self, width_or_plane: Any, height: int | None = None, pixels: Any = None, _cm: Any = None, *, imp: ImagePlus | None = None):
        plane, src_imp = _init_processor_plane(GRAY8, np.uint8, width_or_plane, height, pixels)
        super().__init__(plane, imp if imp is not None else src_imp)


class ShimShortProcessor(ShimImageProcessor):
    """Java `ij.process.ShortProcessor` proxy."""

    def __init__(self, width_or_plane: Any, height: int | None = None, pixels: Any = None, _cm: Any = None, *, imp: ImagePlus | None = None):
        plane, src_imp = _init_processor_plane(GRAY16, np.uint16, width_or_plane, height, pixels)
        super().__init__(plane, imp if imp is not None else src_imp)


class ShimFloatProcessor(ShimImageProcessor):
    """Java `ij.process.FloatProcessor` proxy."""

    def __init__(self, width_or_plane: Any, height: int | None = None, pixels: Any = None, _cm: Any = None, *, imp: ImagePlus | None = None):
        plane, src_imp = _init_processor_plane(GRAY32, np.float32, width_or_plane, height, pixels)
        super().__init__(plane, imp if imp is not None else src_imp)


class ShimColorProcessor(ShimImageProcessor):
    """Java `ij.process.ColorProcessor` proxy."""

    def __init__(self, width_or_plane: Any, height: int | None = None, pixels: Any = None, *, imp: ImagePlus | None = None):
        plane, src_imp = _init_processor_plane(COLOR_RGB, np.uint32, width_or_plane, height, pixels)
        super().__init__(plane, imp if imp is not None else src_imp)


def _wrap_plane(plane: Plane, imp: ImagePlus | None = None) -> ShimImageProcessor:
    if plane.image_type in (GRAY8, COLOR_256):
        return ShimByteProcessor(plane, imp=imp)
    if plane.image_type == GRAY16:
        return ShimShortProcessor(plane, imp=imp)
    if plane.image_type == GRAY32:
        return ShimFloatProcessor(plane, imp=imp)
    if plane.image_type == COLOR_RGB:
        return ShimColorProcessor(plane, imp=imp)
    return ShimImageProcessor(plane, imp=imp)


class ShimImageStack(_BaseProxy):
    """Java-camelCase wrapper over `pyfiji.ij1.image_stack.Stack`."""

    _wrapped_type = Stack

    def __init__(self, width_or_stack: Any, height: int | None = None, depth: int = 0):
        if isinstance(width_or_stack, Stack):
            super().__init__(width_or_stack)
        else:
            w = int(width_or_stack)
            h = int(height if height is not None else w)
            slices = [np.zeros((h, w), dtype=np.uint8) for _ in range(int(depth))]
            itype = GRAY8 if depth > 0 else None
            super().__init__(Stack(w, h, itype, slices))

    def getWidth(self) -> int:
        return int(self._target.width)

    def getHeight(self) -> int:
        return int(self._target.height)

    def getSize(self) -> int:
        return int(self._target.size())

    def size(self) -> int:
        return int(self._target.size())

    def getBitDepth(self) -> int:
        return int(self._target.bit_depth)

    def addSlice(self, label_or_ip: Any, pixels: Any = None) -> None:
        if pixels is None:
            if isinstance(label_or_ip, ShimImageProcessor):
                self._target.add_slice_processor("", label_or_ip._plane)
            elif isinstance(label_or_ip, Plane):
                self._target.add_slice_processor("", label_or_ip)
            else:
                self._target.add_slice("", np.asarray(label_or_ip))
        else:
            if isinstance(pixels, ShimImageProcessor):
                self._target.add_slice_processor(str(label_or_ip), pixels._plane)
            elif isinstance(pixels, Plane):
                self._target.add_slice_processor(str(label_or_ip), pixels)
            else:
                self._target.add_slice(str(label_or_ip), np.asarray(pixels))

    def deleteSlice(self, n: int) -> None:
        self._target.delete_slice(int(n))

    def deleteLastSlice(self) -> None:
        self._target.delete_last_slice()

    def getProcessor(self, n: int) -> ShimImageProcessor:
        return _wrap_plane(self._target.get_processor(int(n)))

    def getPixels(self, n: int) -> np.ndarray:
        return self._target.get_pixels(int(n))

    def setPixels(self, pixels: np.ndarray, n: int) -> None:
        self._target.set_pixels(pixels, int(n))

    def getVoxel(self, x: int, y: int, z: int) -> float:
        return float(self._target.get_voxel(int(x), int(y), int(z)))

    def setVoxel(self, x: int, y: int, z: int, value: float) -> None:
        self._target.set_voxel(int(x), int(y), int(z), float(value))

    def getSliceLabel(self, n: int) -> str | None:
        return self._target.get_slice_label(int(n))

    def setSliceLabel(self, label: str | None, n: int) -> None:
        self._target.set_slice_label(label, int(n))

    def duplicate(self) -> "ShimImageStack":
        return ShimImageStack(self._target.duplicate())

    def isRGB(self) -> bool:
        return bool(self._target.is_rgb())

    def isVirtual(self) -> bool:
        return bool(self._target.is_virtual())


class ShimImagePlus(_BaseProxy):
    """Java-camelCase wrapper over `pyfiji.ij1.image_plus.ImagePlus`."""

    _wrapped_type = ImagePlus

    GRAY8 = GRAY8
    GRAY16 = GRAY16
    GRAY32 = GRAY32
    COLOR_256 = COLOR_256
    COLOR_RGB = COLOR_RGB

    def __init__(self, *args):
        if len(args) == 1 and isinstance(args[0], ImagePlus):
            super().__init__(args[0])
            return
        if len(args) == 1 and isinstance(args[0], ShimImagePlus):
            super().__init__(args[0]._target)
            return
        if len(args) == 0:
            arr = np.zeros((1, 1, 1, 1, 1), dtype=np.uint8)
            super().__init__(ImagePlus("Untitled", ArrayPlanes(arr), image_type=GRAY8))
            return
        if len(args) == 1 and isinstance(args[0], (str, os.PathLike)):
            imp = IJ.open_image(os.fspath(args[0]))
            if imp is None:
                raise FileNotFoundError(f"Could not open image: {args[0]}")
            super().__init__(imp)
            return
        if len(args) == 2:
            title, source = args
            raw = _unwrap(source)
            if isinstance(raw, Plane):
                arr5 = np.asarray(raw.pixels)[None, None, None, :, :]
                super().__init__(ImagePlus(str(title), ArrayPlanes(arr5), image_type=raw.image_type))
                return
            if isinstance(raw, Stack):
                vol = raw.volume()
                arr5 = vol[None, :, None, :, :]
                super().__init__(ImagePlus(str(title), ArrayPlanes(arr5), image_type=raw.image_type))
                return
            if isinstance(raw, np.ndarray):
                super().__init__(api.from_numpy(raw, title=str(title)))
                return
        super().__init__(ImagePlus(*args))

    def getTitle(self) -> str:
        return str(self._target.title)

    def setTitle(self, title: str) -> None:
        self._target.set_title(str(title))

    def getShortTitle(self) -> str:
        return str(self._target.short_title())

    def getWidth(self) -> int:
        return int(self._target.width)

    def getHeight(self) -> int:
        return int(self._target.height)

    def getBitDepth(self) -> int:
        return int(self._target.bit_depth())

    def getType(self) -> int:
        return int(self._target.image_type)

    def getBytesPerPixel(self) -> int:
        return int(self._target.bytes_per_pixel())

    def getDimensions(self) -> list[int]:
        return list(self._target.dimensions())

    def getNChannels(self) -> int:
        return int(self._target.n_channels)

    def getNSlices(self) -> int:
        return int(self._target.n_slices)

    def getNFrames(self) -> int:
        return int(self._target.n_frames)

    def getStackSize(self) -> int:
        return int(self._target.stack_size())

    def getImageStackSize(self) -> int:
        return int(self._target.image_stack_size())

    def getCurrentSlice(self) -> int:
        return int(self._target.current_slice)

    def setSlice(self, n: int) -> None:
        self._target.set_slice(int(n))

    def setPosition(self, *args) -> None:
        self._target.set_position(*args)

    def getChannel(self) -> int:
        return int(self._target.position[0])

    def getSlice(self) -> int:
        return int(self._target.position[1])

    def getFrame(self) -> int:
        return int(self._target.position[2])

    def setDimensions(self, n_channels: int, n_slices: int, n_frames: int) -> None:
        self._target.set_dimensions(int(n_channels), int(n_slices), int(n_frames))

    def getProcessor(self) -> ShimImageProcessor:
        return _wrap_plane(self._target.processor(), imp=self._target)

    def getStack(self) -> ShimImageStack:
        return ShimImageStack(image_stack.stack_of(self._target))

    def getImageStack(self) -> ShimImageStack:
        return self.getStack()

    def setStack(self, stack_or_title: Any, stack: Any = None) -> None:
        if stack is None:
            image_stack.set_stack(self._target, _unwrap(stack_or_title))
        else:
            self._target.set_title(str(stack_or_title))
            image_stack.set_stack(self._target, _unwrap(stack))

    def getStatistics(
        self,
        m_options: int | None = None,
        n_bins: int = 256,
        hist_min: float = 0.0,
        hist_max: float = 0.0,
    ) -> _ImageStatisticsProxy:
        st = self._target.get_statistics(m_options, n_bins, hist_min, hist_max)
        return _ImageStatisticsProxy(st)

    def getRawStatistics(self) -> _ImageStatisticsProxy:
        return _ImageStatisticsProxy(self._target.get_raw_statistics())

    def setRoi(self, *args) -> None:
        if len(args) == 1:
            r = _unwrap(args[0])
            self._target.set_roi(r)
        elif len(args) == 2 and isinstance(args[1], bool):
            self._target.set_roi(_unwrap(args[0]), args[1])
        elif len(args) == 4:
            self._target.set_roi_rect(int(args[0]), int(args[1]), int(args[2]), int(args[3]))
        else:
            raise TypeError(f"ImagePlus.setRoi expects 1, 2, or 4 args, got {len(args)}")

    def getRoi(self) -> ShimRoi | None:
        r = self._target.roi
        return ShimRoi(r) if r is not None else None

    def deleteRoi(self) -> None:
        self._target.delete_roi()

    def killRoi(self) -> None:
        self._target.delete_roi()

    def getOverlay(self) -> ShimOverlay | None:
        ov = self._target.overlay
        return ShimOverlay(ov) if ov is not None else None

    def setOverlay(self, ov: Any) -> None:
        self._target.set_overlay(_unwrap(ov))

    def getHideOverlay(self) -> bool:
        return bool(self._target.get_hide_overlay())

    def setHideOverlay(self, b: bool) -> None:
        self._target.set_hide_overlay(bool(b))

    def getCalibration(self) -> ShimCalibration:
        return ShimCalibration(self._target.get_calibration())

    def setCalibration(self, cal: Any) -> None:
        self._target.set_calibration(_unwrap(cal))

    def getDisplayRangeMin(self) -> float:
        return float(self._target.display_range()[0])

    def getDisplayRangeMax(self) -> float:
        return float(self._target.display_range()[1])

    def setDisplayRange(self, lo: float, hi: float) -> None:
        self._target.set_display_range(float(lo), float(hi))

    def resetDisplayRange(self) -> None:
        self._target.reset_display_range()

    def setThreshold(self, lo: float, hi: float, lut_update: int = image_processor.RED_LUT) -> None:
        self._target.set_threshold(float(lo), float(hi), int(lut_update))

    def resetThreshold(self) -> None:
        self._target.reset_threshold()

    def isThreshold(self) -> bool:
        return bool(self._target.is_threshold())

    def duplicate(self) -> "ShimImagePlus":
        return ShimImagePlus(self._target.duplicate())

    def crop(self, options: str = "") -> "ShimImagePlus":
        return ShimImagePlus(self._target.crop(options) if options else self._target.crop())

    def flatten(self) -> "ShimImagePlus":
        return ShimImagePlus(self._target.flatten())

    def show(self, status_message: str = "") -> None:
        if image_plus.show_listener is not None or macro.is_batch_mode() or IJ.is_macro():
            self._target.show(status_message)
        else:
            WindowManager.set_current_image(self._target)

    def hide(self) -> None:
        self._target.hide()

    def close(self) -> None:
        self._target.close()

    def flush(self) -> None:
        self._target.flush()

    def updateAndDraw(self) -> None:
        self._target.update_and_draw()

    def repaintWindow(self) -> None:
        self._target.repaint_window()

    def getID(self) -> int:
        return int(self._target.id)

    def isVisible(self) -> bool:
        return bool(self._target.is_visible())

    def isHyperstack(self) -> bool:
        return bool(self._target.is_hyperstack())

    def isInvertedLut(self) -> bool:
        return bool(self._target.is_inverted_lut())

    def getProperty(self, key: str):
        return self._target.get_property(key)

    def setProperty(self, key: str, value: Any) -> None:
        self._target.set_property(key, value)


class ShimOpener:
    """Java `ij.io.Opener` compatibility wrapper."""

    def openImage(self, path: str | os.PathLike[str], n: int | None = None) -> ShimImagePlus | None:
        p = os.fspath(path)
        imp = opener_mod.open_image(p, n) if n is not None else opener_mod.open_image(p)
        return ShimImagePlus(imp) if imp is not None else None

    def openTiff(self, path: str | os.PathLike[str], name: str | None = None) -> ShimImagePlus | None:
        imp = opener_mod.open_tiff(os.fspath(path), name) if name is not None else opener_mod.open_tiff(os.fspath(path))
        return ShimImagePlus(imp) if imp is not None else None

    def openURL(self, url: str) -> ShimImagePlus | None:
        imp = opener_mod.open_url(url)
        return ShimImagePlus(imp) if imp is not None else None

    def openZip(self, path: str | os.PathLike[str]) -> ShimImagePlus | None:
        imp = opener_mod.open_zip(os.fspath(path))
        return ShimImagePlus(imp) if imp is not None else None

    def openTable(self, path: str | os.PathLike[str]) -> ShimResultsTable | None:
        rt = opener_mod.open_table(os.fspath(path))
        return ShimResultsTable(rt) if rt is not None else None

    def getFileType(self, path: str | os.PathLike[str]) -> int:
        return int(opener_mod.get_file_type(os.fspath(path)))


class ShimFileSaver(_BaseProxy):
    """Java-camelCase wrapper over `pyfiji.ij1.file_saver.FileSaver`."""

    _wrapped_type = FileSaver

    def __init__(self, imp: Any):
        super().__init__(FileSaver(_unwrap(imp)))

    def save(self) -> bool:
        return bool(self._target.save())

    def saveAsTiff(self, path: str | os.PathLike[str] | None = None) -> bool:
        return bool(self._target.save_as_tiff() if path is None else self._target.save_as_tiff(os.fspath(path)))

    def saveAsTiffStack(self, path: str | os.PathLike[str] | None = None) -> bool:
        return bool(self._target.save_as_tiff_stack() if path is None else self._target.save_as_tiff_stack(os.fspath(path)))

    def saveAsPng(self, path: str | os.PathLike[str] | None = None) -> bool:
        return bool(self._target.save_as_png() if path is None else self._target.save_as_png(os.fspath(path)))

    def saveAsJpeg(self, path: str | os.PathLike[str] | None = None) -> bool:
        return bool(self._target.save_as_jpeg() if path is None else self._target.save_as_jpeg(os.fspath(path)))

    def saveAsBmp(self, path: str | os.PathLike[str] | None = None) -> bool:
        return bool(self._target.save_as_bmp() if path is None else self._target.save_as_bmp(os.fspath(path)))

    def saveAsGif(self, path: str | os.PathLike[str] | None = None) -> bool:
        return bool(self._target.save_as_gif() if path is None else self._target.save_as_gif(os.fspath(path)))

    def saveAsRaw(self, path: str | os.PathLike[str] | None = None) -> bool:
        return bool(self._target.save_as_raw() if path is None else self._target.save_as_raw(os.fspath(path)))

    def saveAsRawStack(self, path: str | os.PathLike[str] | None = None) -> bool:
        return bool(self._target.save_as_raw_stack() if path is None else self._target.save_as_raw_stack(os.fspath(path)))

    def saveAsText(self, path: str | os.PathLike[str] | None = None) -> bool:
        return bool(self._target.save_as_text() if path is None else self._target.save_as_text(os.fspath(path)))

    def saveAsZip(self, path: str | os.PathLike[str] | None = None) -> bool:
        return bool(self._target.save_as_zip() if path is None else self._target.save_as_zip(os.fspath(path)))

    def saveAsFits(self, path: str | os.PathLike[str] | None = None) -> bool:
        return bool(self._target.save_as_fits() if path is None else self._target.save_as_fits(os.fspath(path)))

    def saveAsLut(self, path: str | os.PathLike[str] | None = None) -> bool:
        return bool(self._target.save_as_lut() if path is None else self._target.save_as_lut(os.fspath(path)))

    def saveAsPgm(self, path: str | os.PathLike[str] | None = None) -> bool:
        return bool(self._target.save_as_pgm() if path is None else self._target.save_as_pgm(os.fspath(path)))


def _build_ij_module() -> types.ModuleType:
    mod = types.ModuleType("ij.IJ")

    def getImage() -> ShimImagePlus | None:
        imp = IJ.get_image()
        return ShimImagePlus(imp) if imp is not None else None

    def openImage(path: str | os.PathLike[str], n: int | None = None) -> ShimImagePlus | None:
        p = os.fspath(path)
        imp = IJ.open_image(p, n) if n is not None else IJ.open_image(p)
        return ShimImagePlus(imp) if imp is not None else None

    def open_(path: str | os.PathLike[str] | None = None, n: int | None = None) -> None:
        if path is None:
            IJ.open()
            return
        p = os.fspath(path)
        if image_plus.show_listener is None and not macro.is_batch_mode() and not IJ.is_macro():
            imp = IJ.open_image(p, n) if n is not None else IJ.open_image(p)
            if imp is not None:
                WindowManager.set_current_image(imp)
            return
        if n is not None:
            IJ.open(p, n)
        else:
            IJ.open(p)

    def saveAs(*args) -> None:
        if len(args) == 2:
            fmt, path = args
            imp = IJ.get_image()
            IJ.save_as(imp, str(fmt), os.fspath(path))
        elif len(args) == 3:
            imp, fmt, path = args
            IJ.save_as(_unwrap(imp), str(fmt), os.fspath(path))
        else:
            raise TypeError(f"IJ.saveAs expects 2 or 3 args, got {len(args)}")

    def saveAsTiff(imp: Any, path: str | os.PathLike[str]) -> None:
        IJ.save_as_tiff(_unwrap(imp), os.fspath(path))

    def save(*args) -> None:
        if len(args) == 1:
            IJ.save_as(IJ.get_image(), "Tiff", os.fspath(args[0]))
        elif len(args) == 2:
            IJ.save_as(_unwrap(args[0]), "Tiff", os.fspath(args[1]))
        else:
            raise TypeError(f"IJ.save expects 1 or 2 args, got {len(args)}")

    def saveString(s: str, path: str | os.PathLike[str]) -> str:
        return IJ.save_string(str(s), os.fspath(path))

    def openAsString(path: str | os.PathLike[str]) -> str:
        return IJ.open_as_string(os.fspath(path))

    def run(*args):
        unwrapped = [_unwrap(a) for a in args]
        return IJ.run(*unwrapped)

    def runMacro(macro_code: str, arg: str = "") -> str | None:
        return IJ.run_macro(macro_code, arg)

    def runMacroFile(name: str, arg: str | None = None) -> str | None:
        return IJ.run_macro_file(name, arg)

    def runPlugIn(*args):
        return IJ.run_plug_in(*[_unwrap(a) for a in args])

    def log(msg: Any) -> None:
        IJ.log(str(msg))

    def error(*args) -> None:
        IJ.error(*args)

    def showMessage(*args) -> None:
        IJ.show_message(*args)

    def showStatus(s: str) -> None:
        IJ.show_status(str(s))

    def showProgress(*args) -> None:
        IJ.show_progress(*args)

    def createImage(title: str, *args) -> ShimImagePlus | None:
        imp = IJ.create_image(title, *args)
        return ShimImagePlus(imp) if imp is not None else None

    def createHyperStack(title: str, type_string: str, width: int, height: int, channels: int, slices: int, frames: int, fill: bool = False) -> ShimImagePlus | None:
        imp = IJ.create_hyper_stack(title, type_string, int(width), int(height), int(channels), int(slices), int(frames), bool(fill))
        return ShimImagePlus(imp) if imp is not None else None

    def newImage(title: str, type_string: str, width: int, height: int, depth: int) -> ShimImagePlus | None:
        imp = IJ.create_image(title, type_string, int(width), int(height), int(depth))
        if imp is None:
            return None
        wrapped = ShimImagePlus(imp)
        wrapped.show()
        return wrapped

    def selectWindow(title_or_id: str | int) -> None:
        if isinstance(title_or_id, str):
            if image_plus.show_listener is None and not Interpreter.is_batch_mode():
                imp = WindowManager.get_image_by_title(title_or_id)
                if imp is not None:
                    WindowManager.set_current_image(imp)
                    return
            IJ.select_window_by_title(title_or_id)
        else:
            if image_plus.show_listener is None and not Interpreter.is_batch_mode():
                imp = WindowManager.get_image(int(title_or_id))
                if imp is not None:
                    WindowManager.set_current_image(imp)
                    return
            IJ.select_window(int(title_or_id))

    def makeRectangle(x: int, y: int, width: int, height: int) -> None:
        IJ.make_rectangle(int(x), int(y), int(width), int(height))

    def makeOval(x: int, y: int, width: int, height: int) -> None:
        imp = IJ.get_image()
        if imp is not None:
            imp.set_roi(Roi(int(x), int(y), int(width), int(height), type=roi_mod.OVAL))

    def makeLine(x1: float, y1: float, x2: float, y2: float) -> None:
        imp = IJ.get_image()
        if imp is not None:
            imp.set_roi(roi_mod.line_roi(float(x1), float(y1), float(x2), float(y2)))

    def makePoint(x: float, y: float) -> None:
        imp = IJ.get_image()
        if imp is not None:
            imp.set_roi(roi_mod.make_point_roi([float(x)], [float(y)]))

    def setAutoThreshold(imp: Any, method: str | None = None) -> None:
        IJ.set_auto_threshold(_unwrap(imp), method)

    def setMinAndMax(*args) -> None:
        if len(args) == 2:
            IJ.set_min_and_max(IJ.get_image(), float(args[0]), float(args[1]))
        elif len(args) == 3:
            IJ.set_min_and_max(_unwrap(args[0]), float(args[1]), float(args[2]))
        elif len(args) == 4:
            IJ.set_min_and_max(_unwrap(args[0]), float(args[1]), float(args[2]), int(args[3]))
        else:
            raise TypeError(f"IJ.setMinAndMax expects 2 to 4 args, got {len(args)}")

    def setThreshold(*args) -> None:
        if len(args) in (2, 3):
            imp = IJ.get_image()
            lo, hi = float(args[0]), float(args[1])
            lut = int(args[2]) if len(args) == 3 else image_processor.RED_LUT
        elif len(args) == 4:
            imp = _unwrap(args[0])
            lo, hi, lut = float(args[1]), float(args[2]), int(args[3])
        else:
            raise TypeError(f"IJ.setThreshold expects 2 to 4 args, got {len(args)}")
        if imp is not None:
            imp.set_threshold(lo, hi, lut)

    def resetThreshold(imp: Any = None) -> None:
        target = IJ.get_image() if imp is None else _unwrap(imp)
        if target is not None:
            target.reset_threshold()

    def setForegroundColor(r: int, g: int, b: int) -> None:
        IJ.set_foreground_color(int(r), int(g), int(b))

    def setBackgroundColor(r: int, g: int, b: int) -> None:
        IJ.set_background_color(int(r), int(g), int(b))

    def d2s(n: float, decimal_places: int = 2) -> str:
        return ij_mod.d2s(n, decimal_places)

    def getLog() -> str | None:
        return "\n".join(IJ.logs) if IJ.logs else None

    attrs = {
        "getImage": getImage,
        "openImage": openImage,
        "open": open_,
        "saveAs": saveAs,
        "saveAsTiff": saveAsTiff,
        "save": save,
        "saveString": saveString,
        "openAsString": openAsString,
        "run": run,
        "runMacro": runMacro,
        "runMacroFile": runMacroFile,
        "runPlugIn": runPlugIn,
        "log": log,
        "error": error,
        "showMessage": showMessage,
        "showStatus": showStatus,
        "showProgress": showProgress,
        "createImage": createImage,
        "createHyperStack": createHyperStack,
        "newImage": newImage,
        "selectWindow": selectWindow,
        "makeRectangle": makeRectangle,
        "makeOval": makeOval,
        "makeLine": makeLine,
        "makePoint": makePoint,
        "setAutoThreshold": setAutoThreshold,
        "setMinAndMax": setMinAndMax,
        "setThreshold": setThreshold,
        "resetThreshold": resetThreshold,
        "setForegroundColor": setForegroundColor,
        "setBackgroundColor": setBackgroundColor,
        "d2s": d2s,
        "getLog": getLog,
        "getVersion": ij_mod.get_version,
        "getFullVersion": ij_mod.get_full_version,
        "isWindows": IJ.is_windows,
        "isMacOSX": IJ.is_mac_osx,
        "isLinux": IJ.is_linux,
        "is64Bit": IJ.is_64_bit,
        "isMacro": IJ.is_macro,
        "macroRunning": IJ.macro_running,
        "getDirectory": ij_mod.get_directory,
        "getDir": ij_mod.get_directory,
        "currentMemory": ij_mod.current_memory,
        "freeMemory": ij_mod.free_memory,
        "maxMemory": ij_mod.max_memory,
        "wait": IJ.wait,
        "beep": IJ.beep,
        "renameResults": IJ.rename_results,
        "escapePressed": IJ.escape_pressed,
        "resetEscape": IJ.reset_escape,
        "CANCELED": IJ.CANCELED,
    }
    mod.__dict__.update(attrs)
    return mod


def _build_window_manager_module() -> types.ModuleType:
    mod = types.ModuleType("ij.WindowManager")

    def getCurrentImage() -> ShimImagePlus | None:
        imp = WindowManager.current_image
        return ShimImagePlus(imp) if imp is not None else None

    def setCurrentImage(imp: Any) -> None:
        WindowManager.set_current_image(_unwrap(imp))

    def getTempCurrentImage() -> ShimImagePlus | None:
        imp = WindowManager.temp_current_image
        return ShimImagePlus(imp) if imp is not None else None

    def setTempCurrentImage(imp: Any) -> None:
        WindowManager.set_temp_current_image(_unwrap(imp))

    def getImageCount() -> int:
        return int(WindowManager.get_image_count())

    def getImageTitles() -> list[str]:
        return list(WindowManager.get_image_titles())

    def getNonImageTitles() -> list[str]:
        return list(WindowManager.get_non_image_titles())

    def getIDList() -> list[int] | None:
        ids = WindowManager.get_id_list()
        return list(ids) if ids is not None else None

    def getImage(id_or_title: int | str) -> ShimImagePlus | None:
        if isinstance(id_or_title, str):
            imp = WindowManager.get_image_by_title(id_or_title)
        else:
            imp = WindowManager.get_image(int(id_or_title))
        return ShimImagePlus(imp) if imp is not None else None

    attrs = {
        "getCurrentImage": getCurrentImage,
        "setCurrentImage": setCurrentImage,
        "getTempCurrentImage": getTempCurrentImage,
        "setTempCurrentImage": setTempCurrentImage,
        "getImageCount": getImageCount,
        "getImageTitles": getImageTitles,
        "getNonImageTitles": getNonImageTitles,
        "getIDList": getIDList,
        "getImage": getImage,
        "getWindow": WindowManager.get_window,
        "getCurrentWindow": lambda: WindowManager.current_window,
        "getActiveWindow": WindowManager.get_active_window,
        "closeAllWindows": WindowManager.close_all_windows,
        "putBehind": WindowManager.put_behind,
        "getUniqueName": WindowManager.get_unique_name,
        "makeUniqueName": WindowManager.make_unique_name,
    }
    mod.__dict__.update(attrs)
    return mod


def _build_shim_modules() -> dict[str, types.ModuleType]:
    ij_pkg = types.ModuleType("ij")
    ij_pkg.__path__ = []
    ij_pkg.__package__ = "ij"

    ij_mod = _build_ij_module()
    wm_mod = _build_window_manager_module()

    gui_mod = types.ModuleType("ij.gui")
    gui_mod.Roi = ShimRoi
    gui_mod.OvalRoi = ShimOvalRoi
    gui_mod.PolygonRoi = ShimPolygonRoi
    gui_mod.Line = ShimLine
    gui_mod.PointRoi = ShimPointRoi
    gui_mod.Overlay = ShimOverlay
    gui_mod.GenericDialog = ShimGenericDialog
    gui_mod.Plot = ShimPlot

    io_mod = types.ModuleType("ij.io")
    io_mod.Opener = ShimOpener
    io_mod.FileSaver = ShimFileSaver

    meas_mod = types.ModuleType("ij.measure")
    meas_mod.__path__ = []
    meas_mod.__package__ = "ij.measure"
    meas_mod.ResultsTable = ShimResultsTable
    meas_mod.Calibration = ShimCalibration
    meas_ns = types.ModuleType("ij.measure.Measurements")
    for name in dir(measurements_mod):
        if name.isupper() or name == "NaN_EMPTY_CELLS":
            setattr(meas_ns, name, getattr(measurements_mod, name))
    meas_mod.Measurements = meas_ns

    plugin_pkg = types.ModuleType("ij.plugin")
    plugin_pkg.__path__ = []
    plugin_pkg.__package__ = "ij.plugin"

    plugin_frame_mod = types.ModuleType("ij.plugin.frame")
    plugin_frame_mod.RoiManager = ShimRoiManager
    plugin_pkg.frame = plugin_frame_mod

    plugin_filter_mod = types.ModuleType("ij.plugin.filter")
    pf_ns = types.ModuleType("ij.plugin.filter.PlugInFilter")
    for name in (
        "DOES_ALL", "DOES_8G", "DOES_8C", "DOES_16", "DOES_32", "DOES_RGB",
        "DOES_STACKS", "NO_CHANGES", "NO_IMAGE_REQUIRED", "DONE",
    ):
        if hasattr(plugin_filter, name):
            setattr(pf_ns, name, getattr(plugin_filter, name))
    plugin_filter_mod.PlugInFilter = pf_ns
    plugin_pkg.filter = plugin_filter_mod

    process_mod = types.ModuleType("ij.process")
    process_mod.ImageProcessor = ShimImageProcessor
    process_mod.ByteProcessor = ShimByteProcessor
    process_mod.ShortProcessor = ShimShortProcessor
    process_mod.FloatProcessor = ShimFloatProcessor
    process_mod.ColorProcessor = ShimColorProcessor
    process_mod.ImageStatistics = _ImageStatisticsProxy

    ij_pkg.IJ = ij_mod
    ij_pkg.WindowManager = wm_mod
    ij_pkg.ImagePlus = ShimImagePlus
    ij_pkg.ImageStack = ShimImageStack
    ij_pkg.gui = gui_mod
    ij_pkg.io = io_mod
    ij_pkg.measure = meas_mod
    ij_pkg.plugin = plugin_pkg
    ij_pkg.process = process_mod

    return {
        "ij": ij_pkg,
        "ij.IJ": ij_mod,
        "ij.WindowManager": wm_mod,
        "ij.gui": gui_mod,
        "ij.io": io_mod,
        "ij.measure": meas_mod,
        "ij.measure.Measurements": meas_ns,
        "ij.plugin": plugin_pkg,
        "ij.plugin.frame": plugin_frame_mod,
        "ij.plugin.filter": plugin_filter_mod,
        "ij.process": process_mod,
    }


class _ShimLoader(importlib.abc.Loader):
    def __init__(self, module: types.ModuleType):
        self._module = module

    def create_module(self, spec):
        return self._module

    def exec_module(self, module):
        return None


class _ShimFinder(importlib.abc.MetaPathFinder):
    def __init__(self, modules: dict[str, types.ModuleType]):
        self._modules = modules

    def find_spec(self, fullname: str, path=None, target=None):
        mod = self._modules.get(fullname)
        if mod is None:
            return None
        is_pkg = hasattr(mod, "__path__")
        spec = importlib.util.spec_from_loader(fullname, _ShimLoader(mod), is_package=is_pkg)
        return spec


def _wrap_param_value(val: Any, declared_type: str) -> Any:
    if isinstance(val, ImagePlus):
        return ShimImagePlus(val)
    if isinstance(val, Roi):
        return ShimRoi(val)
    if isinstance(val, Overlay):
        return ShimOverlay(val)
    if isinstance(val, ResultsTable):
        return ShimResultsTable(val)
    if isinstance(val, Calibration):
        return ShimCalibration(val)
    if isinstance(val, Stack):
        return ShimImageStack(val)
    return _coerce_param_value(val, declared_type)


def run_fiji_python(
    code: str,
    *,
    arg: str = "",
    extra_globals: Mapping[str, Any] | None = None,
    params: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Execute a Fiji-style Python/Jython script with an isolated `ij` module shim.

    Temporarily installs a `sys.meta_path` finder providing `ij`, `ij.IJ`,
    `ij.WindowManager`, `ij.ImagePlus`, `ij.ImageStack`, `ij.gui`, `ij.io`,
    `ij.measure`, `ij.plugin.frame`, and `ij.process`, always restoring `sys.meta_path`
    and `sys.modules` in a `try ... finally` block even if execution raises.

    Populates SciJava `#@` input declarations from `params` (or parameter defaults;
    `#@ ImagePlus` defaults to the active image when present) and returns a dict of
    `#@output` values (or non-private user namespace results if no `#@output` is
    declared).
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
            ns[name] = ShimImagePlus(cur) if cur is not None else None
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

    shim_modules = _build_shim_modules()
    saved_meta_path = list(sys.meta_path)
    saved_ij_modules = {
        k: v for k, v in sys.modules.items() if k == "ij" or k.startswith("ij.")
    }
    for key in list(saved_ij_modules):
        sys.modules.pop(key, None)

    finder = _ShimFinder(shim_modules)
    sys.meta_path.insert(0, finder)
    try:
        compiled = compile(code, "<fiji-script>", "exec")
        exec(compiled, ns)
    finally:
        sys.meta_path[:] = saved_meta_path
        for key in [k for k in sys.modules if k == "ij" or k.startswith("ij.")]:
            sys.modules.pop(key, None)
        sys.modules.update(saved_ij_modules)

    if output_names:
        return {name: _unwrap(ns.get(name)) for name in output_names}

    skip_names = {"__builtins__", "__name__", "__file__", "getArgument"}
    return {
        k: _unwrap(v)
        for k, v in ns.items()
        if k not in skip_names and not k.startswith("__") and not isinstance(v, types.ModuleType)
    }


# ---------------------------------------------------------------------------
# 3. `@macro_extension` Bridge (`PythonMacroExtension`)
# ---------------------------------------------------------------------------

_DECORATED_EXTENSIONS: dict[str, Callable[..., Any]] = {}
_REGISTERED_PLUGIN_NAMES: set[str] = set()
_ACTIVE_EXTENSION: "PythonMacroExtension | None" = None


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
                for idx, val in zip(out_indices, res):
                    args[idx][0] = _coerce_output_box_value(val, effective_types[idx])
                return None
            if len(res) == len(out_indices) + 1:
                for idx, val in zip(out_indices, res[1:]):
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

    # Translate simple macro built-in function calls used inside expressions
    call_rewrites = [
        (r"\bgetTitle\s*\(\s*\)", "api.active_image().title"),
        (r"\bgetWidth\s*\(\s*\)", "api.active_image().width"),
        (r"\bgetHeight\s*\(\s*\)", "api.active_image().height"),
        (r"\bnSlices\s*\(\s*\)", "api.active_image().stack_size()"),
        (r"\bnResults\s*\(\s*\)", "len(api.results_to_dicts())"),
        (r"\bparseInt\s*\(", "int(float("),
        (r"\bparseFloat\s*\(", "float("),
        (r"\blengthOf\s*\(", "len("),
        (r"\bnewArray\s*\(", "_new_array("),
        (r"\bFile\.exists\s*\(", "os.path.exists("),
        (r"\bgetFileList\s*\(", "sorted(os.listdir("),
    ]
    for pattern, repl in call_rewrites:
        if pattern in (r"\bparseInt\s*\(", r"\bgetFileList\s*\("):
            # Keep balanced parens by handling simple single-arg form cleanly
            continue
        masked = re.sub(pattern, repl, masked)

    # Balanced single-arg rewrites for parseInt, getFileList, toLowerCase, toUpperCase, trim, d2s
    masked = re.sub(r"\bparseInt\(([^()]+)\)", r"int(float(\1))", masked)
    masked = re.sub(r"\bgetFileList\(([^()]+)\)", r"sorted(os.listdir(\1))", masked)
    masked = re.sub(r"\btoLowerCase\(([^()]+)\)", r"str(\1).lower()", masked)
    masked = re.sub(r"\btoUpperCase\(([^()]+)\)", r"str(\1).upper()", masked)
    masked = re.sub(r"\btrim\(([^()]+)\)", r"str(\1).strip()", masked)
    masked = re.sub(r"\bnewArray\(([^()]*)\)", r"[\1]", masked)
    masked = re.sub(r"\bgetResult\(([^,()]+),\s*([^()]+)\)", r"analyzer.get_results_table().get_value(\1, int(\2))", masked)
    masked = re.sub(r"\bgetPixel\(([^,()]+),\s*([^()]+)\)", r"float(api.active_image().plane()[int(\2), int(\1)])", masked)
    masked = re.sub(r"\bd2s\(", "_ij_mod.d2s(", masked)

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

    # `return ...`
    if s == "return":
        return ["return"]
    if re.match(r"^return\s+", s):
        return [f"return {_translate_expr(s[6:])}"]

    # Known macro call translations
    parsed = _parse_call_stmt(s)
    if parsed is not None:
        fname, raw_args = parsed
        args = [_translate_expr(a) for a in raw_args]

        if fname == "setBatchMode":
            arg_desc = args[0] if args else "True"
            return [f"# setBatchMode({arg_desc})  # PyFiji runs headlessly by default"]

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

        if fname == "run" and len(args) >= 1:
            cmd_arg = args[0]
            is_measure = False
            try:
                is_measure = str(ast.literal_eval(cmd_arg)).strip().lower() == "measure"
            except Exception:
                is_measure = False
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
    m_cond = re.match(r"^([A-Za-z_]\w*)\s*(<|<=)\s*(.+)$", cond_s)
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
    """Translate an ImageJ 1.x `.ijm` macro string into executable PyFiji Python code.

    Uses `from pyfiji import api` (plus targeted `pyfiji.ij1` imports only when needed),
    converts `//` and `/* ... */` comments to `#` comments, strips trailing semicolons,
    handles string escaping, translates common recorded macro calls (`newImage`, `open`,
    `selectWindow`, `close`, `makeRectangle`, `makeOval`, `setAutoThreshold`,
    `setMinAndMax`, `setThreshold`, `run`, `saveAs`, `rename`, `print`, etc.), and
    guarantees `ast.parse(output)` succeeds.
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
    imports = ["from pyfiji import api"]
    if "os." in body:
        imports.insert(0, "import os")
    ij1_names: list[str] = []
    if "analyzer." in body:
        ij1_names.append("analyzer")
    if "_ij_mod." in body:
        ij1_names.append("ij as _ij_mod")
    if "image_processor." in body:
        ij1_names.append("image_processor")
    if "_roi." in body:
        ij1_names.append("roi as _roi")
    if ij1_names:
        imports.append(f"from pyfiji.ij1 import {', '.join(ij1_names)}")
    if "IJ." in body:
        imports.append("from pyfiji.ij1.ij import IJ")
    if "RoiManager." in body:
        imports.append("from pyfiji.ij1.roi_manager import RoiManager")
    if "WindowManager." in body:
        imports.append("from pyfiji.ij1.window_manager import WindowManager")

    full_code = "\n".join(imports) + ("\n\n" + body if body else "\n")
    if not full_code.endswith("\n"):
        full_code += "\n"

    # Guarantee ast.parse succeeds
    try:
        ast.parse(full_code)
    except SyntaxError:
        safe_lines = list(imports) + [""]
        for ln in body_lines:
            try:
                ast.parse(ln.lstrip())
                safe_lines.append(ln)
            except SyntaxError:
                safe_lines.append(f"# {ln}")
        full_code = "\n".join(safe_lines) + "\n"
        ast.parse(full_code)

    return full_code
