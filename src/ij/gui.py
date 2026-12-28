"""NOT A TRANSCRIPTION — Fiji-style camelCase compatibility shim for ``ij.gui``.

Exposes ``GenericDialog``, ``NonBlockingGenericDialog``, ``WaitForUserDialog``, ``Roi``,
``OvalRoi``, ``PolygonRoi``, ``Line``, ``PointRoi``, ``ShapeRoi``, ``TextRoi``, ``Arrow``,
``Wand``, ``Plot``, ``ProfilePlot``, ``Overlay``, ``Toolbar``, ``Rectangle``,
``FloatRectangle``, ``Polygon``, and ``FloatPolygon`` delegating directly to
``pyfiji.ij1.*``.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace as _dc_replace
from typing import Any

from ij._wrap import _Wrapper, coerce_color, unwrap, wrap_imp, wrap_roi
from pyfiji.ij1 import (
    arrow as _ij1_arrow,
    generic_dialog as _ij1_gd,
    ij as _ij1_ij_mod,
    image_plus as _ij1_ip,
    macro as _ij1_macro,
    non_blocking_generic_dialog as _ij1_nbgd,
    overlay as _ij1_overlay,
    plot as _ij1_plot,
    profile_plot as _ij1_profile,
    roi as _ij1_roi,
    roi_decoder as _ij1_roi_decoder,
    shape_roi as _ij1_shape,
    text_roi as _ij1_text,
    toolbar as _ij1_toolbar,
    wand as _ij1_wand,
    window_manager as _ij1_wm,
)


class Rectangle(tuple):
    """Java-compatible ``java.awt.Rectangle`` that also unpacks as ``(x, y, width, height)``."""

    __slots__ = ()

    def __new__(
        cls,
        x: int = 0,
        y: int = 0,
        width: int = 0,
        height: int = 0,
    ) -> Rectangle:
        return super().__new__(cls, (int(x), int(y), int(width), int(height)))

    @property
    def x(self) -> int:
        return int(self[0])

    @property
    def y(self) -> int:
        return int(self[1])

    @property
    def width(self) -> int:
        return int(self[2])

    @property
    def height(self) -> int:
        return int(self[3])

    def getX(self) -> float:
        return float(self[0])

    def getY(self) -> float:
        return float(self[1])

    def getWidth(self) -> float:
        return float(self[2])

    def getHeight(self) -> float:
        return float(self[3])

    def isEmpty(self) -> bool:
        return self[2] <= 0 or self[3] <= 0

    def contains(self, px: int | float, py: int | float) -> bool:
        x, y, w, h = self
        return w > 0 and h > 0 and x <= px < x + w and y <= py < y + h

    def intersects(self, other: Rectangle | tuple[int, int, int, int]) -> bool:
        x1, y1, w1, h1 = self
        x2, y2, w2, h2 = other
        if w1 <= 0 or h1 <= 0 or w2 <= 0 or h2 <= 0:
            return False
        return x1 < x2 + w2 and x2 < x1 + w1 and y1 < y2 + h2 and y2 < y1 + h1

    def getBounds(self) -> Rectangle:
        return Rectangle(*self)

    def __repr__(self) -> str:
        return f"Rectangle(x={self[0]}, y={self[1]}, width={self[2]}, height={self[3]})"


class FloatRectangle(tuple):
    """Java-compatible ``Rectangle2D.Double`` that also unpacks as ``(x, y, width, height)``."""

    __slots__ = ()

    def __new__(
        cls,
        x: float = 0.0,
        y: float = 0.0,
        width: float = 0.0,
        height: float = 0.0,
    ) -> FloatRectangle:
        return super().__new__(cls, (float(x), float(y), float(width), float(height)))

    @property
    def x(self) -> float:
        return float(self[0])

    @property
    def y(self) -> float:
        return float(self[1])

    @property
    def width(self) -> float:
        return float(self[2])

    @property
    def height(self) -> float:
        return float(self[3])

    def getX(self) -> float:
        return float(self[0])

    def getY(self) -> float:
        return float(self[1])

    def getWidth(self) -> float:
        return float(self[2])

    def getHeight(self) -> float:
        return float(self[3])

    def isEmpty(self) -> bool:
        return self[2] <= 0.0 or self[3] <= 0.0

    def getBounds(self) -> Rectangle:
        return Rectangle(int(self[0]), int(self[1]), int(self[2]), int(self[3]))

    def __repr__(self) -> str:
        return f"FloatRectangle(x={self[0]}, y={self[1]}, width={self[2]}, height={self[3]})"


class Polygon(tuple):
    """Java-compatible ``java.awt.Polygon`` that also unpacks as ``(xpoints, ypoints)``."""

    __slots__ = ()

    def __new__(
        cls,
        xpoints: Sequence[int] = (),
        ypoints: Sequence[int] = (),
        npoints: int | None = None,
    ) -> Polygon:
        xs = [int(v) for v in xpoints]
        ys = [int(v) for v in ypoints]
        if npoints is not None:
            n = int(npoints)
            xs = xs[:n]
            ys = ys[:n]
        return super().__new__(cls, (xs, ys))

    @property
    def xpoints(self) -> list[int]:
        return self[0]

    @property
    def ypoints(self) -> list[int]:
        return self[1]

    @property
    def npoints(self) -> int:
        return min(len(self[0]), len(self[1]))

    def addPoint(self, x: int, y: int) -> None:
        self[0].append(int(x))
        self[1].append(int(y))

    def getBounds(self) -> Rectangle:
        n = self.npoints
        if n == 0:
            return Rectangle(0, 0, 0, 0)
        xs = self[0][:n]
        ys = self[1][:n]
        x0, x1 = min(xs), max(xs)
        y0, y1 = min(ys), max(ys)
        return Rectangle(x0, y0, x1 - x0, y1 - y0)

    def contains(self, x: int | float, y: int | float) -> bool:
        n = self.npoints
        if n < 3:
            return False
        xs, ys = self[0], self[1]
        inside = False
        j = n - 1
        for i in range(n):
            xi, yi = xs[i], ys[i]
            xj, yj = xs[j], ys[j]
            if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi) + xi):
                inside = not inside
            j = i
        return inside

    def __repr__(self) -> str:
        return f"Polygon(npoints={self.npoints})"


class FloatPolygon(tuple):
    """Java-compatible ``ij.process.FloatPolygon`` that also unpacks as ``(xpoints, ypoints)``."""

    __slots__ = ()

    def __new__(
        cls,
        xpoints: Sequence[float] = (),
        ypoints: Sequence[float] = (),
        npoints: int | None = None,
    ) -> FloatPolygon:
        xs = [float(v) for v in xpoints]
        ys = [float(v) for v in ypoints]
        if npoints is not None:
            n = int(npoints)
            xs = xs[:n]
            ys = ys[:n]
        return super().__new__(cls, (xs, ys))

    @property
    def xpoints(self) -> list[float]:
        return self[0]

    @property
    def ypoints(self) -> list[float]:
        return self[1]

    @property
    def npoints(self) -> int:
        return min(len(self[0]), len(self[1]))

    def addPoint(self, x: float, y: float) -> None:
        self[0].append(float(x))
        self[1].append(float(y))

    def getBounds(self) -> Rectangle:
        n = self.npoints
        if n == 0:
            return Rectangle(0, 0, 0, 0)
        xs = self[0][:n]
        ys = self[1][:n]
        x0, x1 = int(min(xs)), int(max(xs))
        y0, y1 = int(min(ys)), int(max(ys))
        return Rectangle(x0, y0, x1 - x0, y1 - y0)

    def getFloatBounds(self) -> FloatRectangle:
        n = self.npoints
        if n == 0:
            return FloatRectangle(0.0, 0.0, 0.0, 0.0)
        xs = self[0][:n]
        ys = self[1][:n]
        x0, x1 = min(xs), max(xs)
        y0, y1 = min(ys), max(ys)
        return FloatRectangle(x0, y0, x1 - x0, y1 - y0)

    def duplicate(self) -> FloatPolygon:
        return FloatPolygon(list(self[0]), list(self[1]))

    def __repr__(self) -> str:
        return f"FloatPolygon(npoints={self.npoints})"


class GenericDialog(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.generic_dialog.GenericDialog``."""

    def __init__(self, title: str | _ij1_gd.GenericDialog = "", measure: Any = None) -> None:
        if isinstance(title, _ij1_gd.GenericDialog):
            super().__init__(title)
        else:
            super().__init__(_ij1_gd.GenericDialog(title, measure=measure))

    def __repr__(self) -> str:
        return f"ij.GenericDialog({self._inner.get_title()!r}, canceled={bool(self._inner.was_canceled)})"

    def addNumericField(
        self,
        label: str,
        default_value: float,
        digits: int | None = None,
        columns: int | None = None,
        units: str | None = None,
    ) -> Any:
        return self._inner.add_numeric_field(
            label, default_value, digits=digits, columns=columns, units=units
        )

    def addStringField(
        self, label: str, default_text: str | None, columns: int = 8
    ) -> Any:
        return self._inner.add_string_field(label, default_text, columns=columns)

    def addCheckbox(self, label: str, default_value: bool) -> Any:
        return self._inner.add_checkbox(label, default_value)

    def addCheckboxGroup(
        self, rows: int, columns: int, labels: list[str], default_values: list[bool]
    ) -> None:
        self._inner.add_checkbox_group(rows, columns, labels, default_values)

    def addRadioButtonGroup(
        self,
        label: str | None,
        items: list[str],
        rows: int,
        columns: int,
        default_item: str | None,
    ) -> None:
        self._inner.add_radio_button_group(label, items, rows, columns, default_item)

    def addChoice(
        self, label: str, items: list[str] | tuple[str, ...], default_item: str | None = None
    ) -> Any:
        return self._inner.add_choice(label, items, default_item=default_item)

    def addMessage(
        self, text: str, font: Any = None, color: Any = None
    ) -> Any:
        c = coerce_color(color) if color is not None else None
        return self._inner.add_message(text, font=font, color=c)

    def addFileField(
        self, label: str, default_path: str | None, columns: int | None = None
    ) -> Any:
        return self._inner.add_file_field(label, default_path, columns=columns)

    def addDirectoryField(
        self, label: str, default_path: str | None, columns: int | None = None
    ) -> Any:
        return self._inner.add_directory_field(label, default_path, columns=columns)

    def addSlider(
        self,
        label: str,
        min_value: float,
        max_value: float,
        default_value: float,
        step_size: float | None = None,
    ) -> Any:
        return self._inner.add_slider(
            label, min_value, max_value, default_value, step_size=step_size
        )

    def addToSameRow(self) -> None:
        self._inner.add_to_same_row()

    def setOKLabel(self, label: str) -> None:
        self._inner.set_ok_label(label)

    def enableYesNoCancel(
        self, yes_label: str = " Yes ", no_label: str = " No "
    ) -> None:
        self._inner.enable_yes_no_cancel(yes_label=yes_label, no_label=no_label)

    def addHelp(self, url: str) -> None:
        self._inner.add_help(url)

    def setLocation(self, x: int, y: int) -> None:
        self._inner.set_location(x, y)

    def setModal(self, modal: bool) -> None:
        self._inner.set_modal(modal)

    def getTitle(self) -> str:
        return self._inner.get_title()

    def showDialog(self) -> None:
        self._inner.show_dialog()

    def wasCanceled(self) -> bool:
        return bool(self._inner.was_canceled)

    def wasOKed(self) -> bool:
        return bool(self._inner.was_oked)

    def getNextNumber(self) -> float:
        return self._inner.get_next_number()

    def getNextString(self) -> str:
        return self._inner.get_next_string()

    def getNextText(self) -> str:
        return self._inner.get_next_text()

    def getNextBoolean(self) -> bool:
        return self._inner.get_next_boolean()

    def getNextChoice(self) -> str:
        return self._inner.get_next_choice()

    def getNextChoiceIndex(self) -> int:
        return self._inner.get_next_choice_index()

    def getNextRadioButton(self) -> str | None:
        return self._inner.get_next_radio_button()


class Roi(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.roi.Roi``."""

    RECTANGLE = _ij1_roi.RECTANGLE
    OVAL = _ij1_roi.OVAL
    POLYGON = _ij1_roi.POLYGON
    FREEROI = _ij1_roi.FREEROI
    TRACED_ROI = _ij1_roi.TRACED_ROI
    LINE = _ij1_roi.LINE
    POLYLINE = _ij1_roi.POLYLINE
    FREELINE = _ij1_roi.FREELINE
    ANGLE = _ij1_roi.ANGLE
    COMPOSITE = _ij1_roi.COMPOSITE
    POINT = _ij1_roi.POINT

    CONSTRUCTING = _ij1_roi.CONSTRUCTING
    MOVING = _ij1_roi.MOVING
    RESIZING = _ij1_roi.RESIZING
    NORMAL = _ij1_roi.NORMAL
    MOVING_HANDLE = _ij1_roi.MOVING_HANDLE

    NOT_PASTING = _ij1_roi.NOT_PASTING

    def __init__(self, *args: Any) -> None:
        if len(args) == 1 and isinstance(args[0], _ij1_roi.Roi):
            super().__init__(args[0])
            return
        if len(args) in (4, 5):
            x, y, width, height = args[:4]
            corner_diameter = int(args[4]) if len(args) == 5 else 0
            if any(isinstance(v, float) for v in (x, y, width, height)):
                inner = _ij1_roi.of_doubles(x, y, width, height, corner_diameter)
            else:
                inner = _ij1_roi.Roi(
                    int(x),
                    int(y),
                    max(int(width), 1),
                    max(int(height), 1),
                    type=_ij1_roi.RECTANGLE,
                    corner_diameter=corner_diameter,
                )
            super().__init__(inner)
            return
        raise TypeError(
            "Roi takes (x, y, width, height[, cornerDiameter]) or an ij1 Roi; "
            f"got {len(args)} arguments"
        )

    def getBounds(self) -> Rectangle:
        return Rectangle(*self._inner.bounds_rect())

    def getFloatBounds(self) -> FloatRectangle:
        return FloatRectangle(*self._inner.float_bounds())

    def getXBase(self) -> float:
        return float(self._inner.float_bounds()[0])

    def getYBase(self) -> float:
        return float(self._inner.float_bounds()[1])

    def getFloatWidth(self) -> float:
        return float(self._inner.float_bounds()[2])

    def getFloatHeight(self) -> float:
        return float(self._inner.float_bounds()[3])

    def getType(self) -> int:
        return self._inner.type

    def getTypeAsString(self) -> str:
        return self._inner.type_as_string()

    def isArea(self) -> bool:
        return self._inner.is_area()

    def isLine(self) -> bool:
        return bool(self._inner.is_line())

    def getLength(self, cal: Any = None) -> float:
        return self._inner.get_length(unwrap(cal))

    def getFeretsDiameter(self, imp: Any = None) -> float:
        return self._inner.get_ferets_diameter(imp=unwrap(imp))

    def getFeretValues(self, imp: Any = None) -> list[float] | None:
        return self._inner.get_feret_values(imp=unwrap(imp))

    def contains(self, x: int, y: int) -> bool:
        return self._inner.contains(x, y)

    def setLocation(self, x: int | float, y: int | float) -> None:
        if isinstance(x, float) or isinstance(y, float):
            self._inner.set_location_double(float(x), float(y))
        else:
            self._inner.set_location(int(x), int(y))

    def translate(self, dx: int, dy: int) -> None:
        self._inner.translate(dx, dy)

    def clone(self) -> Roi:
        return wrap_roi(self._inner.clone())

    def setName(self, name: str | None) -> None:
        self._inner.name = name

    def getName(self) -> str | None:
        return self._inner.name

    def setStrokeColor(self, color: Any) -> None:
        self._inner.stroke_color = coerce_color(color)

    def getStrokeColor(self) -> tuple[int, int, int] | None:
        return self._inner.stroke_color

    def setFillColor(self, color: Any) -> None:
        self._inner.set_fill_color(coerce_color(color))

    def getFillColor(self) -> tuple[int, int, int] | None:
        return self._inner.fill_color

    def setStrokeWidth(self, width: float) -> None:
        self._inner.set_stroke_width(width)

    def getStrokeWidth(self) -> float:
        return float(self._inner.stroke_width)

    def getPolygon(self) -> Polygon:
        xs, ys = self._inner.polygon()
        return Polygon(xs, ys)

    def getFloatPolygon(self) -> FloatPolygon:
        xs, ys = self._inner.float_polygon()
        return FloatPolygon(xs, ys)

    def getConvexHull(self) -> Polygon:
        xs, ys = self._inner.get_convex_hull()
        return Polygon(xs, ys)

    def getFloatConvexHull(self) -> FloatPolygon:
        xs, ys = self._inner.get_float_convex_hull()
        return FloatPolygon(xs, ys)

    def setPosition(self, *args: int) -> None:
        self._inner.set_position(*args)

    def getPosition(self) -> int:
        return int(self._inner.get_position())

    def getCPosition(self) -> int:
        return self._inner.c_position()

    def getZPosition(self) -> int:
        return self._inner.z_position()

    def getTPosition(self) -> int:
        return self._inner.t_position()

    def equals(self, other: Any) -> bool:
        return self._inner.equals(unwrap(other))

    def __repr__(self) -> str:
        name = self._inner.name
        if name:
            return (
                f"ij.{type(self).__name__}({self._inner.type_as_string()!r}, "
                f"bounds={self._inner.bounds_rect()!r}, name={name!r})"
            )
        return f"ij.{type(self).__name__}({self._inner.type_as_string()!r}, bounds={self._inner.bounds_rect()!r})"


class OvalRoi(Roi):
    """camelCase facade for elliptical ROIs backed by ``pyfiji.ij1.roi.Roi(type=OVAL)``."""

    def __init__(self, x: int | float, y: int | float, width: int | float, height: int | float) -> None:
        if any(isinstance(v, float) for v in (x, y, width, height)):
            inner = _dc_replace(_ij1_roi.of_doubles(x, y, width, height), type=_ij1_roi.OVAL)
        else:
            inner = _ij1_roi.Roi(
                int(x),
                int(y),
                max(int(width), 1),
                max(int(height), 1),
                type=_ij1_roi.OVAL,
            )
        _Wrapper.__init__(self, inner)


_VALID_POLYGON_TYPES = (
    _ij1_roi.POLYGON,
    _ij1_roi.FREEROI,
    _ij1_roi.TRACED_ROI,
    _ij1_roi.POLYLINE,
    _ij1_roi.FREELINE,
    _ij1_roi.ANGLE,
    _ij1_roi.POINT,
)


class PolygonRoi(Roi):
    """camelCase facade for polygon/polyline ROIs over ``pyfiji.ij1.roi.polygon_roi_from_points``."""

    def __init__(self, *args: Any) -> None:
        if len(args) == 2 and hasattr(args[0], "xpoints") and hasattr(args[0], "ypoints"):
            poly, roi_type = args
            xs = poly.xpoints[: poly.npoints] if hasattr(poly, "npoints") else poly.xpoints
            ys = poly.ypoints[: poly.npoints] if hasattr(poly, "npoints") else poly.ypoints
        elif len(args) == 3:
            xs, ys, roi_type = args
        elif len(args) == 4:
            xs, ys, n_points, roi_type = args
            xs = xs[:n_points]
            ys = ys[:n_points]
        else:
            raise TypeError(
                "PolygonRoi takes (polygon, type), (xs, ys, type), or (xs, ys, nPoints, type); "
                f"got {len(args)} arguments"
            )
        if roi_type not in _VALID_POLYGON_TYPES:
            raise ValueError("PolygonRoi: Invalid type")
        inner = _ij1_roi.polygon_roi_from_points(xs, ys, roi_type)
        _Wrapper.__init__(self, inner)


class Line(Roi):
    """camelCase facade for straight-line ROIs backed by ``pyfiji.ij1.roi.Roi(type=LINE)``."""

    def __init__(
        self, x1: int | float, y1: int | float, x2: int | float, y2: int | float
    ) -> None:
        x1f, y1f, x2f, y2f = float(x1), float(y1), float(x2), float(y2)
        bx = min(x1f, x2f)
        by = min(y1f, y2f)
        bw = abs(x2f - x1f)
        bh = abs(y2f - y1f)
        ix, iy, iw, ih = _ij1_roi.int_bounds(bx, by, bw, bh, line_convention=True)
        inner = _ij1_roi.Roi(
            ix,
            iy,
            iw,
            ih,
            type=_ij1_roi.LINE,
            bounds=(x1f, y1f, x2f, y2f),
            sub_pixel=True,
        )
        _Wrapper.__init__(self, inner)


class PointRoi(PolygonRoi):
    """camelCase facade for point ROIs backed by ``pyfiji.ij1.roi.Roi(type=POINT)``."""

    def __init__(self, *args: Any) -> None:
        if len(args) == 2:
            a, b = args
            if isinstance(a, (int, float)) and isinstance(b, (int, float)):
                inner = _ij1_roi.polygon_roi_from_points(
                    [float(a)], [float(b)], _ij1_roi.POINT, sub_pixel=True
                )
            else:
                inner = _ij1_roi.polygon_roi_from_points(a, b, _ij1_roi.POINT)
        elif len(args) == 3:
            xs, ys, n_points = args
            inner = _ij1_roi.polygon_roi_from_points(
                xs[:n_points], ys[:n_points], _ij1_roi.POINT
            )
        else:
            raise TypeError(
                "PointRoi takes (x, y), (xs, ys), or (xs, ys, nPoints); "
                f"got {len(args)} arguments"
            )
        _Wrapper.__init__(self, inner)


class ShapeRoi(Roi):
    """camelCase facade for composite ROIs over ``pyfiji.ij1.shape_roi``."""

    OR = _ij1_shape.OR
    AND = _ij1_shape.AND
    XOR = _ij1_shape.XOR
    NOT = _ij1_shape.NOT

    def __init__(self, roi: Any) -> None:
        r = unwrap(roi)
        if isinstance(r, _ij1_roi.Roi) and r.type == _ij1_roi.COMPOSITE:
            _Wrapper.__init__(self, r)
            return
        # ``ShapeRoi(Roi)``, ShapeRoi.java:103-111: the ROI becomes a path, and
        # ``shape_roi.new`` is the constructor that stamps ``type = COMPOSITE``.
        shape = _ij1_shape.get_shape(r)
        if shape is None:
            xs, ys = r.float_polygon()
            shape = _ij1_shape.Path()
            shape.append_polygon(xs, ys, len(xs))
            shape.close_path()
        _Wrapper.__init__(self, _ij1_shape.new(shape))

    def _combine(self, other: Any, op: int) -> ShapeRoi:
        result = _ij1_shape.unary_op(self._inner, unwrap(other), op)
        if result is not None:
            self._inner = result
        return self

    def or_(self, sr: Any) -> ShapeRoi:
        return self._combine(sr, _ij1_shape.OR)

    def and_(self, sr: Any) -> ShapeRoi:
        return self._combine(sr, _ij1_shape.AND)

    def xor(self, sr: Any) -> ShapeRoi:
        return self._combine(sr, _ij1_shape.XOR)

    def not_(self, sr: Any) -> ShapeRoi:
        return self._combine(sr, _ij1_shape.NOT)

    def getRois(self) -> list[Roi]:
        return [wrap_roi(r) for r in _ij1_shape.get_rois(self._inner)]

    def getShapeAsArray(self):
        return _ij1_shape.get_shape_as_array(self._inner)

    def trySimplify(self) -> Roi:
        return wrap_roi(_ij1_shape.try_simplify(self._inner))

    def getMask(self):
        return _ij1_shape.get_mask(self._inner)


# Jython spells these ``s1.and(s2)`` / ``s1.or(s2)`` / ``s1.not(s2)``; those are Python
# keywords, so the only reach is ``getattr(s1, "and")(s2)`` — which needs the names bound.
setattr(ShapeRoi, "and", ShapeRoi.and_)
setattr(ShapeRoi, "or", ShapeRoi.or_)
setattr(ShapeRoi, "not", ShapeRoi.not_)


class TextRoi(Roi):
    """camelCase facade for text ROIs over ``pyfiji.ij1.text_roi``."""

    LEFT = _ij1_text.LEFT
    CENTER = _ij1_text.CENTER
    RIGHT = _ij1_text.RIGHT

    def __init__(self, x: int, y: int, text: str, font: Any = None) -> None:
        _Wrapper.__init__(self, _ij1_text.create(int(x), int(y), text, font=font))

    def getText(self) -> str | None:
        return self._inner.text

    def setText(self, text: str) -> None:
        self._inner.text = text

    def getJustification(self) -> int:
        return self._inner.justification

    def setJustification(self, j: int) -> None:
        self._inner.justification = int(j)

    def getAngle(self) -> float:
        return self._inner.angle

    def setAngle(self, a: float) -> None:
        self._inner.angle = float(a)

    def setAntiAlias(self, b: bool) -> None:
        self._inner.anti_alias = bool(b)

    def getAntiAlias(self) -> bool:
        return bool(self._inner.anti_alias)

    def getCurrentFont(self):
        return self._inner.text_font


class Arrow(Line):
    """camelCase facade for arrow ROIs over ``pyfiji.ij1.arrow``."""

    FILLED = _ij1_arrow.FILLED
    NOTCHED = _ij1_arrow.NOTCHED
    OPEN = _ij1_arrow.OPEN
    HEADLESS = _ij1_arrow.HEADLESS
    BAR = _ij1_arrow.BAR

    def __init__(
        self, x1: int | float, y1: int | float, x2: int | float, y2: int | float
    ) -> None:
        Line.__init__(self, x1, y1, x2, y2)
        self._inner.subtype = _ij1_roi_decoder.SUBTYPE_ARROW
        self._inner.head_size = _ij1_arrow.DEFAULT_HEAD_SIZE

    def setStyle(self, style: int) -> None:
        self._inner.arrow_style = int(style)

    def getStyle(self) -> int:
        return self._inner.arrow_style

    def setHeadSize(self, head_size: float) -> None:
        self._inner.head_size = float(head_size)

    def getHeadSize(self) -> float:
        return float(self._inner.head_size)

    def setDoubleHeaded(self, b: bool) -> None:
        self._inner.double_headed = bool(b)

    def getDoubleHeaded(self) -> bool:
        return bool(self._inner.double_headed)

    def getPoints(self):
        x1, y1, x2, y2 = self._inner.bounds
        return _ij1_arrow.calculate_points(
            x1,
            y1,
            x2,
            y2,
            style=self._inner.arrow_style,
            head_size=self._inner.head_size,
            double_headed=self._inner.double_headed,
        )


class Wand(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.wand.Wand``."""

    FOUR_CONNECTED = _ij1_wand.FOUR_CONNECTED
    EIGHT_CONNECTED = _ij1_wand.EIGHT_CONNECTED
    LEGACY_MODE = _ij1_wand.LEGACY_MODE
    THRESHOLDED_MODE = _ij1_wand.THRESHOLDED_MODE

    def __init__(self, ip: Any) -> None:
        super().__init__(_ij1_wand.Wand(unwrap(ip)))

    def autoOutline(self, startX: int, startY: int, *args: Any) -> None:
        if len(args) == 0:
            self._inner.auto_outline(startX, startY)
        elif len(args) == 1:
            self._inner.auto_outline(startX, startY, tolerance=args[0])
        elif len(args) == 2 and isinstance(args[1], int) and args[1] >= _ij1_wand.LEGACY_MODE:
            # ``autoOutline(x, y, double tolerance, int mode)`` with the mode folded in.
            self._inner.auto_outline_mode(startX, startY, args[0], args[1])
        elif len(args) == 2:
            self._inner.auto_outline(startX, startY, args[0], args[1])
        elif len(args) == 3:
            self._inner.auto_outline(startX, startY, args[0], args[1], mode=args[2])
        else:
            raise TypeError(f"Wand.autoOutline takes 2 to 5 arguments, got {2 + len(args)}")

    @property
    def npoints(self) -> int:
        return self._inner.npoints

    @property
    def xpoints(self) -> list[int]:
        return self._inner.xpoints

    @property
    def ypoints(self) -> list[int]:
        return self._inner.ypoints


class Plot(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.plot.Plot``."""

    CIRCLE = _ij1_plot.CIRCLE
    LINE = _ij1_plot.LINE
    BOX = _ij1_plot.BOX
    TRIANGLE = _ij1_plot.TRIANGLE
    CROSS = _ij1_plot.CROSS
    DOT = _ij1_plot.DOT
    CONNECTED_CIRCLES = _ij1_plot.CONNECTED_CIRCLES

    def __init__(
        self,
        title: str | _ij1_plot.Plot = "Plot",
        xLabel: str = "",
        yLabel: str = "",
        xValues: Any = None,
        yValues: Any = None,
        flags: Any = None,
    ) -> None:
        if isinstance(title, _ij1_plot.Plot):
            super().__init__(title)
            return
        super().__init__(
            _ij1_plot.Plot(title, xLabel, yLabel, x_values=xValues, y_values=yValues, flags=flags)
        )

    def __repr__(self) -> str:
        return f"ij.Plot({self._inner.title!r})"

    def add(self, type_str: str, xValues: Any, yValues: Any = None) -> None:
        self._inner.add(type_str, xValues, yValues)

    def addPoints(self, x: Any, y: Any, shape: Any = _ij1_plot.LINE) -> None:
        self._inner.add_points(x, y, shape=shape)

    def setColor(self, c: Any, c2: Any = None) -> None:
        if c2 is None:
            self._inner.set_color(coerce_color(c))
        else:
            self._inner.set_color(coerce_color(c), coerce_color(c2))

    def setLineWidth(self, w: float) -> None:
        self._inner.set_line_width(w)

    def setLimits(self, xMin: float, xMax: float, yMin: float, yMax: float) -> None:
        self._inner.set_limits(xMin, xMax, yMin, yMax)

    def addLegend(self, labels: Any, options: str = "auto") -> None:
        self._inner.add_legend(labels, options)

    def setLegend(self, labels: Any, options: str = "") -> None:
        self._inner.set_legend(labels, options)

    def draw(self) -> None:
        self._inner.draw()

    def addText(self, label: str, x: float, y: float) -> None:
        self._inner.add_text(label, x, y)

    def addLabel(self, x: float, y: float, label: str) -> None:
        self._inner.add_label(x, y, label)

    def setJustification(self, justification: int) -> None:
        self._inner.set_justification(justification)

    def setSize(self, width: int, height: int) -> None:
        self._inner.set_size(width, height)

    def setFrameSize(self, width: int, height: int) -> None:
        self._inner.set_frame_size(width, height)

    def setXYLabels(self, xLabel: str, yLabel: str) -> None:
        self._inner.set_xy_labels(xLabel, yLabel)

    def setLogScaleX(self, flag: bool = True) -> None:
        self._inner.set_log_scale_x(flag)

    def setLogScaleY(self, flag: bool = True) -> None:
        self._inner.set_log_scale_y(flag)

    def getProcessor(self):
        from ij import _wrap_processor

        return _wrap_processor(self._inner.get_processor())

    def getImagePlus(self):
        return wrap_imp(self._inner.get_image_plus())

    def show(self):
        if (
            _ij1_ip.show_listener is not None
            or _ij1_macro.is_batch_mode()
            or _ij1_ij_mod.IJ.is_macro()
        ):
            return self._inner.show()
        imp = self._inner.get_image_plus()
        _ij1_wm.WindowManager.set_current_image(imp)
        return None

    def makeHighResolution(
        self, title: str, scale: float, antialiasedText: bool = True, showIt: bool = False
    ):
        """``Plot.makeHighResolution``, Plot.java:1757-1782, as a rescaled re-render."""
        inner = self._inner
        width, height = inner.pp.width, inner.pp.height
        saved_ip, saved_imp = inner.ip, inner.imp
        inner.imp = None
        try:
            inner.set_size(int(width * scale), int(height * scale))
            imp = wrap_imp(inner.get_image_plus())
        finally:
            inner.imp = saved_imp
            inner.set_size(width, height)
            inner.ip = saved_ip
        imp.setTitle(title)
        if showIt:
            imp.show()
        return imp


class ProfilePlot(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.profile_plot.ProfilePlot``."""

    def __init__(self, imp: Any, averageHorizontally: bool = False) -> None:
        super().__init__(_ij1_profile.ProfilePlot(unwrap(imp), averageHorizontally))

    def getProfile(self):
        return self._inner.get_profile()

    def getPlot(self) -> Plot:
        return Plot._from_inner(self._inner.get_plot())

    def getMin(self) -> float:
        return self._inner.get_min()

    def getMax(self) -> float:
        return self._inner.get_max()

    def createWindow(self):
        return self._inner.create_window()

    def setMinAndMax(self, minValue: float, maxValue: float) -> None:
        _ij1_profile.set_min_and_max(minValue, maxValue)

    def getFixedMin(self) -> float:
        return _ij1_profile.get_fixed_min()

    def getFixedMax(self) -> float:
        return _ij1_profile.get_fixed_max()


class NonBlockingGenericDialog(GenericDialog):
    """camelCase facade over ``pyfiji.ij1.non_blocking_generic_dialog``."""

    def __init__(self, title: str, measure: Any = None) -> None:
        _Wrapper.__init__(self, _ij1_nbgd.NonBlockingGenericDialog(title, measure=measure))

    def dispose(self) -> None:
        self._inner.dispose()


class WaitForUserDialog(_Wrapper):
    """camelCase facade for ``ij.gui.WaitForUserDialog``, which ``pyfiji.ij1.gui`` names.

    Headless: ``show()`` records the call and returns rather than blocking on a window, so a
    Jython script that pauses for the user runs to completion under the test harness.
    """

    def __init__(self, title: str, text: str | None = None) -> None:
        if text is None:
            title, text = "Action Required", title
        super().__init__({"title": title, "text": text, "shown": False, "esc": False})

    def getTitle(self) -> str:
        return self._inner["title"]

    def getText(self) -> str:
        return self._inner["text"]

    def show(self) -> None:
        self._inner["shown"] = True

    def wasShown(self) -> bool:
        return self._inner["shown"]

    def escPressed(self) -> bool:
        return self._inner["esc"]

    def close(self) -> None:
        self._inner["shown"] = False


class Overlay(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.overlay.Overlay``."""

    def __init__(self, roi: Roi | _ij1_roi.Roi | None = None) -> None:
        super().__init__(_ij1_overlay.Overlay(unwrap(roi)))

    def __repr__(self) -> str:
        return f"ij.Overlay(size={len(self._inner)})"

    def add(self, roi: Any, name: str | None = None) -> None:
        r = unwrap(roi)
        if r is None:
            return
        if name is not None:
            _ij1_overlay.add_named(self._inner, r, name)
        else:
            self._inner.append(r)

    def addElement(self, roi: Any) -> None:
        r = unwrap(roi)
        if r is not None:
            self._inner.append(r)

    def contains(self, roi: Any) -> bool:
        r = unwrap(roi)
        return any(item is r or item == r for item in self._inner)

    def setStrokeColor(self, color: Any) -> None:
        c = coerce_color(color)
        for item in self._inner:
            item.stroke_color = c

    def setStrokeWidth(self, width: float) -> None:
        w = float(width)
        for item in self._inner:
            item.set_stroke_width(w)

    def setFillColor(self, color: Any) -> None:
        c = coerce_color(color)
        for item in self._inner:
            item.set_fill_color(c)

    def drawLabels(self, b: bool) -> None:
        if hasattr(self._inner, "draw_labels"):
            self._inner.draw_labels(bool(b))

    def drawNames(self, b: bool) -> None:
        if hasattr(self._inner, "draw_names"):
            self._inner.draw_names(bool(b))

    def drawBackgrounds(self, b: bool) -> None:
        if hasattr(self._inner, "draw_backgrounds"):
            self._inner.draw_backgrounds(bool(b))

    def size(self) -> int:
        return len(self._inner)

    def get(self, index: int) -> Roi:
        return wrap_roi(self._inner[index])

    def clear(self) -> None:
        self._inner.clear()

    def remove(self, target: int | str | Roi) -> None:
        if isinstance(target, str):
            _ij1_overlay.remove_named(self._inner, target)
            return
        if isinstance(target, int) and not isinstance(target, bool):
            if 0 <= target < len(self._inner):
                del self._inner[target]
            return
        r = unwrap(target)
        for i, item in enumerate(self._inner):
            if item is r:
                del self._inner[i]
                return

    def getIndex(self, name: str | None) -> int:
        return _ij1_overlay.get_index(self._inner, name)

    def duplicate(self) -> Overlay:
        return Overlay._from_inner(_ij1_overlay.duplicate(self._inner))

    def toArray(self) -> list[Roi]:
        return [wrap_roi(r) for r in self._inner]

    def __len__(self) -> int:
        return len(self._inner)

    def __iter__(self):
        return (wrap_roi(r) for r in self._inner)

    def __getitem__(self, index: int | slice):
        if isinstance(index, slice):
            return [wrap_roi(r) for r in self._inner[index]]
        return wrap_roi(self._inner[index])


class Toolbar:
    """camelCase facade over ``pyfiji.ij1.toolbar`` (constants and tool state)."""

    RECTANGLE = _ij1_toolbar.RECTANGLE
    OVAL = _ij1_toolbar.OVAL
    POLYGON = _ij1_toolbar.POLYGON
    FREEROI = _ij1_toolbar.FREEROI
    LINE = _ij1_toolbar.LINE
    POLYLINE = _ij1_toolbar.POLYLINE
    FREELINE = _ij1_toolbar.FREELINE
    POINT = _ij1_toolbar.POINT
    CROSSHAIR = _ij1_toolbar.CROSSHAIR
    WAND = _ij1_toolbar.WAND
    TEXT = _ij1_toolbar.TEXT
    UNUSED = _ij1_toolbar.UNUSED
    MAGNIFIER = _ij1_toolbar.MAGNIFIER
    HAND = _ij1_toolbar.HAND
    DROPPER = _ij1_toolbar.DROPPER
    ANGLE = _ij1_toolbar.ANGLE
    CUSTOM1 = _ij1_toolbar.CUSTOM1
    CUSTOM2 = _ij1_toolbar.CUSTOM2
    CUSTOM3 = _ij1_toolbar.CUSTOM3
    CUSTOM4 = _ij1_toolbar.CUSTOM4
    CUSTOM5 = _ij1_toolbar.CUSTOM5
    CUSTOM6 = _ij1_toolbar.CUSTOM6
    CUSTOM7 = _ij1_toolbar.CUSTOM7

    RECT_ROI = _ij1_toolbar.RECT_ROI
    ROUNDED_RECT_ROI = _ij1_toolbar.ROUNDED_RECT_ROI
    ROTATED_RECT_ROI = _ij1_toolbar.ROTATED_RECT_ROI
    OVAL_ROI = _ij1_toolbar.OVAL_ROI
    ELLIPSE_ROI = _ij1_toolbar.ELLIPSE_ROI
    BRUSH_ROI = _ij1_toolbar.BRUSH_ROI
    NUM_TOOLS = _ij1_toolbar.NUM_TOOLS

    @classmethod
    def getInstance(cls) -> Toolbar:
        return cls()

    @staticmethod
    def getToolId() -> int:
        return int(_ij1_toolbar.get_tool_id())

    @staticmethod
    def getToolName() -> str:
        return str(_ij1_toolbar.get_tool_name())

    @staticmethod
    def setTool(tool: int | str) -> Any:
        if isinstance(tool, str):
            return _ij1_toolbar.set_tool_by_name(tool)
        return _ij1_toolbar.set_tool(int(tool))

    @staticmethod
    def getForegroundColor() -> tuple[int, int, int]:
        return _ij1_toolbar.get_foreground_color()

    @staticmethod
    def setForegroundColor(color: Any) -> None:
        _ij1_toolbar.set_foreground_color(coerce_color(color))

    @staticmethod
    def getBackgroundColor() -> tuple[int, int, int]:
        return _ij1_toolbar.get_background_color()

    @staticmethod
    def setBackgroundColor(color: Any) -> None:
        _ij1_toolbar.set_background_color(coerce_color(color))

    @staticmethod
    def getNumTools() -> int:
        return int(_ij1_toolbar.get_num_tools())

    @staticmethod
    def addPlugInTool(tool: Any) -> None:
        _ij1_toolbar.add_plug_in_tool(unwrap(tool))

    @staticmethod
    def restoreTools() -> None:
        _ij1_toolbar.restore_tools()


__all__ = [
    "Arrow",
    "FloatPolygon",
    "FloatRectangle",
    "GenericDialog",
    "Line",
    "NonBlockingGenericDialog",
    "OvalRoi",
    "Overlay",
    "Plot",
    "PointRoi",
    "Polygon",
    "PolygonRoi",
    "ProfilePlot",
    "Rectangle",
    "Roi",
    "ShapeRoi",
    "TextRoi",
    "Toolbar",
    "WaitForUserDialog",
    "Wand",
]
