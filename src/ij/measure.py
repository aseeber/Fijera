"""NOT A TRANSCRIPTION — Fiji-style camelCase compatibility shim for ``ij.measure``.

Exposes ``ResultsTable``, ``Measurements``, and ``Calibration`` delegating directly to
``pyfiji.ij1.results_table``, ``pyfiji.ij1.measurements``, ``pyfiji.ij1.analyzer``, and
``pyfiji.ij1.calibration``.
"""
from __future__ import annotations

import os
from typing import Any

from ij._wrap import _Wrapper, unwrap, wrap_results_table
from pyfiji.ij1 import (
    analyzer as _ij1_analyzer,
    calibration as _ij1_calibration,
    measurements as _ij1_measurements,
    results_table as _ij1_rt,
)


class Measurements:
    """Bitmask constants matching ``ij.measure.Measurements`` / ``pyfiji.ij1.measurements``."""

    AREA = _ij1_measurements.AREA
    MEAN = _ij1_measurements.MEAN
    STD_DEV = _ij1_measurements.STD_DEV
    MODE = _ij1_measurements.MODE
    MIN_MAX = _ij1_measurements.MIN_MAX
    CENTROID = _ij1_measurements.CENTROID
    CENTER_OF_MASS = _ij1_measurements.CENTER_OF_MASS
    PERIMETER = _ij1_measurements.PERIMETER
    LIMIT = _ij1_measurements.LIMIT
    RECT = _ij1_measurements.RECT
    LABELS = _ij1_measurements.LABELS
    ELLIPSE = _ij1_measurements.ELLIPSE
    INVERT_Y = _ij1_measurements.INVERT_Y
    CIRCULARITY = _ij1_measurements.CIRCULARITY
    SHAPE_DESCRIPTORS = _ij1_measurements.SHAPE_DESCRIPTORS
    FERET = _ij1_measurements.FERET
    INTEGRATED_DENSITY = _ij1_measurements.INTEGRATED_DENSITY
    MEDIAN = _ij1_measurements.MEDIAN
    SKEWNESS = _ij1_measurements.SKEWNESS
    KURTOSIS = _ij1_measurements.KURTOSIS
    AREA_FRACTION = _ij1_measurements.AREA_FRACTION
    SLICE = _ij1_measurements.SLICE
    STACK_POSITION = _ij1_measurements.STACK_POSITION
    SCIENTIFIC_NOTATION = _ij1_measurements.SCIENTIFIC_NOTATION
    ADD_TO_OVERLAY = _ij1_measurements.ADD_TO_OVERLAY
    NaN_EMPTY_CELLS = _ij1_measurements.NaN_EMPTY_CELLS
    MAX_STANDARDS = _ij1_measurements.MAX_STANDARDS
    ALL_STATS = _ij1_measurements.ALL_STATS


class ResultsTable(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.results_table.ResultsTable``."""

    COLUMN_NOT_FOUND = _ij1_rt.COLUMN_NOT_FOUND
    COLUMN_IN_USE = _ij1_rt.COLUMN_IN_USE
    TABLE_FULL = _ij1_rt.TABLE_FULL
    AUTO_FORMAT = _ij1_rt.AUTO_FORMAT

    AREA = _ij1_rt.AREA
    MEAN = _ij1_rt.MEAN
    STD_DEV = _ij1_rt.STD_DEV
    MODE = _ij1_rt.MODE
    MIN = _ij1_rt.MIN
    MAX = _ij1_rt.MAX
    X_CENTROID = _ij1_rt.X_CENTROID
    Y_CENTROID = _ij1_rt.Y_CENTROID
    X_CENTER_OF_MASS = _ij1_rt.X_CENTER_OF_MASS
    Y_CENTER_OF_MASS = _ij1_rt.Y_CENTER_OF_MASS
    PERIMETER = _ij1_rt.PERIMETER
    ROI_X = _ij1_rt.ROI_X
    ROI_Y = _ij1_rt.ROI_Y
    ROI_WIDTH = _ij1_rt.ROI_WIDTH
    ROI_HEIGHT = _ij1_rt.ROI_HEIGHT
    MAJOR = _ij1_rt.MAJOR
    MINOR = _ij1_rt.MINOR
    ANGLE = _ij1_rt.ANGLE
    CIRCULARITY = _ij1_rt.CIRCULARITY
    FERET = _ij1_rt.FERET
    INTEGRATED_DENSITY = _ij1_rt.INTEGRATED_DENSITY
    MEDIAN = _ij1_rt.MEDIAN
    SKEWNESS = _ij1_rt.SKEWNESS
    KURTOSIS = _ij1_rt.KURTOSIS
    AREA_FRACTION = _ij1_rt.AREA_FRACTION
    RAW_INTEGRATED_DENSITY = _ij1_rt.RAW_INTEGRATED_DENSITY
    CHANNEL = _ij1_rt.CHANNEL
    SLICE = _ij1_rt.SLICE
    FRAME = _ij1_rt.FRAME
    FERET_X = _ij1_rt.FERET_X
    FERET_Y = _ij1_rt.FERET_Y
    FERET_ANGLE = _ij1_rt.FERET_ANGLE
    MIN_FERET = _ij1_rt.MIN_FERET
    ASPECT_RATIO = _ij1_rt.ASPECT_RATIO
    ROUNDNESS = _ij1_rt.ROUNDNESS
    SOLIDITY = _ij1_rt.SOLIDITY
    MIN_THRESHOLD = _ij1_rt.MIN_THRESHOLD
    MAX_THRESHOLD = _ij1_rt.MAX_THRESHOLD
    LAST_HEADING = _ij1_rt.LAST_HEADING

    def __init__(self, n_rows: int | _ij1_rt.ResultsTable | None = None) -> None:
        if isinstance(n_rows, _ij1_rt.ResultsTable):
            super().__init__(n_rows)
        else:
            super().__init__(_ij1_rt.ResultsTable(n_rows))

    def __repr__(self) -> str:
        return f"ij.ResultsTable(rows={self._inner.size()}, cols={len(self._inner.get_headings())})"

    @staticmethod
    def getResultsTable(window_title: str | None = None) -> ResultsTable:
        if window_title is not None:
            from pyfiji.ij1.window_manager import WindowManager

            win = WindowManager.get_window(window_title)
            if win is not None and hasattr(win, "get_results_table"):
                rt = win.get_results_table()
                if rt is not None:
                    return wrap_results_table(rt)
        return wrap_results_table(_ij1_analyzer.get_results_table())

    @staticmethod
    def open(path: str | os.PathLike[str]) -> ResultsTable | None:
        return wrap_results_table(_ij1_rt.ResultsTable.open(os.fspath(path)))

    @staticmethod
    def open2(path: str | os.PathLike[str]) -> ResultsTable | None:
        return wrap_results_table(_ij1_rt.ResultsTable.open2(os.fspath(path)))

    def incrementCounter(self) -> None:
        self._inner.increment_counter()

    def addRow(self) -> None:
        self._inner.add_row()

    def addValue(self, column: str | int, value: float | str) -> None:
        self._inner.add_value(column, value)

    def setValue(self, column: str | int, row: int, value: float | str | None) -> None:
        self._inner.set_value(column, row, value)

    def getValue(self, column: str | int, row: int) -> float:
        if isinstance(column, str):
            return self._inner.get_value(column, row)
        return self._inner.get_value_as_double(column, row)

    def getValueAsDouble(self, column: int, row: int) -> float:
        return self._inner.get_value_as_double(column, row)

    def getStringValue(self, column: str | int, row: int) -> str:
        return self._inner.get_string_value(column, row)

    def getCounter(self) -> int:
        return self._inner.get_counter()

    def size(self) -> int:
        return self._inner.size()

    def nResults(self) -> int:
        return self._inner.size()

    def updateResults(self) -> None:
        self._inner.update_results()

    def getColumnHeadings(self) -> str:
        return self._inner.get_column_headings()

    def getHeadings(self) -> list[str]:
        return self._inner.get_headings()

    def columnExists(self, column: int) -> bool:
        return self._inner.column_exists(column)

    def getColumnIndex(self, heading: str) -> int:
        return self._inner.get_column_index(heading)

    def getColumn(self, column: str | int) -> list[float] | None:
        return self._inner.get_column(column)

    def getLastColumn(self) -> int:
        return self._inner.get_last_column()

    def addLabel(self, *args: str) -> None:
        if len(args) == 1:
            self._inner.add_label(args[0])
        elif len(args) == 2:
            self._inner.add_label(args[0], args[1])
        else:
            raise TypeError(f"ResultsTable.addLabel takes 1 or 2 arguments, got {len(args)}")

    def setLabel(self, label: str, row: int) -> None:
        self._inner.set_label(label, row)

    def getLabel(self, row: int) -> str | None:
        return self._inner.get_label(row)

    def deleteRow(self, row_index: int) -> None:
        self._inner.delete_row(row_index)

    def reset(self) -> None:
        self._inner.reset()

    def show(self, window_title: str = "Results") -> None:
        self._inner.show(window_title)

    def save(self, path: str | os.PathLike[str]) -> bool:
        return self._inner.save(os.fspath(path))

    def saveAs(self, path: str | os.PathLike[str]) -> None:
        self._inner.save_as(os.fspath(path))

    def clone(self) -> ResultsTable:
        return wrap_results_table(self._inner.clone())

    def setPrecision(self, precision: int) -> None:
        self._inner.set_precision(precision)

    def setNaNEmptyCells(self, nan_empty_cells: bool) -> None:
        self._inner.set_nan_empty_cells(nan_empty_cells)

    def showRowNumbers(self, show_numbers: bool) -> None:
        self._inner.show_row_numbers(show_numbers)

    def getRowAsString(self, row: int) -> str:
        return self._inner.get_row_as_string(row)

    def getTitle(self) -> str | None:
        return self._inner.get_title()


class Calibration(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.calibration.Calibration``."""

    NONE = _ij1_calibration.NONE
    STRAIGHT_LINE = _ij1_calibration.STRAIGHT_LINE
    EXP_RECOVERY = _ij1_calibration.EXP_RECOVERY
    UNCALIBRATED_OD = _ij1_calibration.UNCALIBRATED_OD
    CUSTOM = _ij1_calibration.CUSTOM

    def __init__(self, imp: Any = None) -> None:
        cal = _ij1_calibration.Calibration()
        if imp is not None:
            cal.set_image(unwrap(imp))
        super().__init__(cal)

    @property
    def pixelWidth(self) -> float:
        return self._inner.pixel_width

    @pixelWidth.setter
    def pixelWidth(self, value: float) -> None:
        self._inner.pixel_width = float(value)

    @property
    def pixelHeight(self) -> float:
        return self._inner.pixel_height

    @pixelHeight.setter
    def pixelHeight(self, value: float) -> None:
        self._inner.pixel_height = float(value)

    @property
    def pixelDepth(self) -> float:
        return self._inner.pixel_depth

    @pixelDepth.setter
    def pixelDepth(self, value: float) -> None:
        self._inner.pixel_depth = float(value)

    @property
    def frameInterval(self) -> float:
        return self._inner.frame_interval

    @frameInterval.setter
    def frameInterval(self, value: float) -> None:
        self._inner.frame_interval = float(value)

    @property
    def fps(self) -> float:
        return self._inner.fps

    @fps.setter
    def fps(self, value: float) -> None:
        self._inner.fps = float(value)

    @property
    def loop(self) -> bool:
        return self._inner.loop

    @loop.setter
    def loop(self, value: bool) -> None:
        self._inner.loop = bool(value)

    @property
    def xOrigin(self) -> float:
        return self._inner.x_origin

    @xOrigin.setter
    def xOrigin(self, value: float) -> None:
        self._inner.x_origin = float(value)

    @property
    def yOrigin(self) -> float:
        return self._inner.y_origin

    @yOrigin.setter
    def yOrigin(self, value: float) -> None:
        self._inner.y_origin = float(value)

    @property
    def zOrigin(self) -> float:
        return self._inner.z_origin

    @zOrigin.setter
    def zOrigin(self, value: float) -> None:
        self._inner.z_origin = float(value)

    @property
    def info(self) -> str | None:
        return self._inner.info

    @info.setter
    def info(self, value: str | None) -> None:
        self._inner.info = value

    def setUnit(self, unit: str) -> None:
        self._inner.set_unit(unit)

    def getUnit(self) -> str:
        return self._inner.get_unit()

    def getUnits(self) -> str:
        return self._inner.get_units()

    def setXUnit(self, unit: str) -> None:
        self._inner.set_x_unit(unit)

    def getXUnit(self) -> str:
        return self._inner.get_x_unit()

    def setYUnit(self, unit: str) -> None:
        self._inner.set_y_unit(unit)

    def getYUnit(self) -> str:
        return self._inner.get_y_unit()

    def setZUnit(self, unit: str) -> None:
        self._inner.set_z_unit(unit)

    def getZUnit(self) -> str:
        return self._inner.get_z_unit()

    def setTimeUnit(self, unit: str) -> None:
        self._inner.set_time_unit(unit)

    def getTimeUnit(self) -> str:
        return self._inner.get_time_unit()

    def setValueUnit(self, unit: str) -> None:
        self._inner.set_value_unit(unit)

    def scaled(self) -> bool:
        return self._inner.scaled()

    def calibrated(self) -> bool:
        return self._inner.calibrated()

    def getX(self, x: float) -> float:
        return self._inner.get_x(x)

    def getY(self, y: float, image_height: int | None = None) -> float:
        if image_height is None:
            return self._inner.get_y(y)
        return self._inner.get_y_with_height(y, image_height)

    def getZ(self, z: float) -> float:
        return self._inner.get_z(z)

    def getRawX(self, x: float) -> float:
        return self._inner.get_raw_x(x)

    def getRawY(self, y: float) -> float:
        return self._inner.get_raw_y(y)

    def getCValue(self, value: int | float) -> float:
        if isinstance(value, int) and not isinstance(value, bool):
            return self._inner.get_c_value_int(value)
        return self._inner.get_c_value(value)

    def getRawValue(self, value: float) -> float:
        return self._inner.get_raw_value(value)

    def setInvertY(self, invert_y_coordinates: bool) -> None:
        self._inner.set_invert_y(invert_y_coordinates)

    def getInvertY(self) -> bool:
        return self._inner.get_invert_y()

    def isSigned16Bit(self) -> bool:
        return self._inner.is_signed_16bit()

    def setSigned16Bit(self) -> None:
        self._inner.set_signed_16bit()

    def disableDensityCalibration(self) -> None:
        self._inner.disable_density_calibration()

    def copy(self) -> Calibration:
        return Calibration._from_inner(self._inner.copy())

    def equals(self, cal: Calibration | None) -> bool:
        return self._inner.equals(unwrap(cal))


__all__ = ["Calibration", "Measurements", "ResultsTable"]
