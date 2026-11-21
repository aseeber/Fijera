"""NOT A TRANSCRIPTION — Fiji-style camelCase compatibility shim for ``ij.gui``.

Exposes ``GenericDialog``, ``Roi``, ``OvalRoi``, ``PolygonRoi``, ``Line``,
``PointRoi``, and ``Overlay`` delegating directly to ``pyfiji.ij1.generic_dialog``,
``pyfiji.ij1.roi``, and ``pyfiji.ij1.overlay``.
"""
from __future__ import annotations

from dataclasses import replace as _dc_replace
from typing import Any

from pyfiji.ij1 import generic_dialog as _ij1_gd
from pyfiji.ij1 import overlay as _ij1_overlay
from pyfiji.ij1 import roi as _ij1_roi

from ij._wrap import _Wrapper, coerce_color, unwrap, wrap_roi


class GenericDialog(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.generic_dialog.GenericDialog``."""

    def __init__(self, title: str, measure: Any = None) -> None:
        super().__init__(_ij1_gd.GenericDialog(title, measure=measure))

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

    def getBounds(self) -> tuple[int, int, int, int]:
        return self._inner.bounds_rect()

    def getFloatBounds(self) -> tuple[float, float, float, float]:
        return self._inner.float_bounds()

    def getType(self) -> int:
        return self._inner.type

    def getTypeAsString(self) -> str:
        return self._inner.type_as_string()

    def isArea(self) -> bool:
        return self._inner.is_area()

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

    def clone(self) -> "Roi":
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

    def getPolygon(self) -> tuple[list[int], list[int]]:
        return self._inner.polygon()

    def getFloatPolygon(self) -> tuple[list[float], list[float]]:
        return self._inner.float_polygon()

    def getConvexHull(self) -> tuple[list[int], list[int]]:
        return self._inner.get_convex_hull()

    def getFloatConvexHull(self) -> tuple[list[float], list[float]]:
        return self._inner.get_float_convex_hull()

    def setPosition(self, *args: int) -> None:
        self._inner.set_position(*args)

    def getCPosition(self) -> int:
        return self._inner.c_position()

    def getZPosition(self) -> int:
        return self._inner.z_position()

    def getTPosition(self) -> int:
        return self._inner.t_position()

    def equals(self, other: Any) -> bool:
        return self._inner.equals(unwrap(other))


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
        if len(args) == 3:
            xs, ys, roi_type = args
        elif len(args) == 4:
            xs, ys, n_points, roi_type = args
            xs = xs[:n_points]
            ys = ys[:n_points]
        else:
            raise TypeError(
                "PolygonRoi takes (xs, ys, type) or (xs, ys, nPoints, type); "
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
        box = _ij1_roi.int_bounds(bx, by, bw, bh, line_convention=True)
        inner = _ij1_roi.Roi(
            *box,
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


class Overlay(_Wrapper):
    """camelCase facade over ``list[pyfiji.ij1.roi.Roi]`` and ``pyfiji.ij1.overlay``."""

    def __init__(self, roi: Roi | _ij1_roi.Roi | None = None) -> None:
        items: list[_ij1_roi.Roi] = []
        if roi is not None:
            r = unwrap(roi)
            if r is not None:
                items.append(r)
        super().__init__(items)

    def add(self, roi: Any, name: str | None = None) -> None:
        r = unwrap(roi)
        if r is None:
            return
        if name is not None:
            _ij1_overlay.add_named(self._inner, r, name)
        else:
            self._inner.append(r)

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

    def duplicate(self) -> "Overlay":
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


__all__ = [
    "GenericDialog",
    "Line",
    "OvalRoi",
    "Overlay",
    "PointRoi",
    "PolygonRoi",
    "Roi",
]
