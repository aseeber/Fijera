"""NOT A TRANSCRIPTION — Fiji-style camelCase compatibility wrapper helpers over ``pyfiji.ij1``.

Provides ``_Wrapper``, ``unwrap``, ``wrap_imp``, ``wrap_roi``, and sibling wrap/unwrap
helpers so top-level ``ij.*`` objects delegate equality, hashing, and representation
cleanly while passing underlying ``pyfiji.ij1`` instances down without altering ``pyfiji``.
"""
from __future__ import annotations

from typing import Any

from pyfiji.ij1 import colors as _colors, roi as _ij1_roi, roi_decoder as _roi_decoder

_MISSING_COLOR = object()


class _Wrapper:
    """Base for explicit camelCase wrappers around ``pyfiji.ij1`` objects.

    Does NOT define ``__getattr__``: unmapped attributes raise ``AttributeError``.
    """

    def __init__(self, inner: Any) -> None:
        self._inner = inner

    @classmethod
    def _from_inner(cls, inner: Any):
        obj = cls.__new__(cls)
        _Wrapper.__init__(obj, inner)
        return obj

    def __eq__(self, other: object) -> bool:
        if isinstance(other, _Wrapper):
            return self._inner == other._inner
        return self._inner == other

    def __ne__(self, other: object) -> bool:
        return not self.__eq__(other)

    def __hash__(self) -> int:
        return hash(self._inner)

    def __repr__(self) -> str:
        return f"ij.{type(self).__name__}({self._inner!r})"


def unwrap(obj: Any) -> Any:
    """Return the underlying ``pyfiji.ij1`` instance for a wrapper, else ``obj``."""
    if obj is None:
        return None
    if isinstance(obj, _Wrapper):
        return obj._inner
    return obj


def coerce_color(color: Any) -> tuple[int, int, int] | None:
    """Convert an RGB tuple/sequence or IJ color string to ``(r, g, b)`` or ``None``."""
    if color is None:
        return None
    if isinstance(color, str):
        decoded = _colors.decode(color, _MISSING_COLOR)
        if decoded is _MISSING_COLOR:
            raise ValueError(f"Unknown color: {color!r}")
        return decoded
    if isinstance(color, (tuple, list)) and len(color) in (3, 4):
        return (int(color[0]), int(color[1]), int(color[2]))
    raise TypeError(f"Expected color tuple, string, or None; got {type(color).__name__}")


class ImageStatistics(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.image_statistics.ImageStatistics``."""

    @property
    def histogram(self):
        return self._inner.histogram

    @property
    def histogram16(self):
        return self._inner.histogram16

    @property
    def longHistogram(self):
        return self._inner.long_histogram

    @property
    def pixelCount(self) -> int:
        return self._inner.pixel_count

    @property
    def longPixelCount(self) -> int:
        return self._inner.long_pixel_count

    @property
    def mode(self) -> int:
        return self._inner.mode

    @property
    def dmode(self) -> float:
        return self._inner.dmode

    @property
    def area(self) -> float:
        return self._inner.area

    @property
    def min(self) -> float:
        return self._inner.min

    @property
    def max(self) -> float:
        return self._inner.max

    @property
    def mean(self) -> float:
        return self._inner.mean

    @property
    def median(self) -> float:
        return self._inner.median

    @property
    def stdDev(self) -> float:
        return self._inner.std_dev

    @property
    def umean(self) -> float:
        return self._inner.umean

    @property
    def xstart(self) -> int:
        return self._inner.xstart

    @property
    def ystart(self) -> int:
        return self._inner.ystart

    @property
    def xCentroid(self) -> float:
        return self._inner.x_centroid

    @property
    def yCentroid(self) -> float:
        return self._inner.y_centroid

    @property
    def xCenterOfMass(self) -> float:
        return self._inner.x_center_of_mass

    @property
    def yCenterOfMass(self) -> float:
        return self._inner.y_center_of_mass

    @property
    def skewness(self) -> float:
        return self._inner.skewness

    @property
    def kurtosis(self) -> float:
        return self._inner.kurtosis

    @property
    def major(self) -> float:
        return self._inner.major

    @property
    def minor(self) -> float:
        return self._inner.minor

    @property
    def angle(self) -> float:
        return self._inner.angle

    @property
    def areaFraction(self) -> float:
        return self._inner.area_fraction

    @property
    def lowerThreshold(self) -> float:
        return self._inner.lower_threshold

    @property
    def upperThreshold(self) -> float:
        return self._inner.upper_threshold

    @property
    def histMin(self) -> float:
        return self._inner.hist_min

    @property
    def histMax(self) -> float:
        return self._inner.hist_max

    @property
    def maxCount(self) -> int:
        return self._inner.max_count

    @property
    def nBins(self) -> int:
        return self._inner.n_bins

    @property
    def binSize(self) -> float:
        return self._inner.bin_size

    @property
    def stackStatistics(self) -> bool:
        return self._inner.stack_statistics

    @property
    def histYMax(self) -> int:
        return self._inner.hist_y_max

    @property
    def width(self) -> int:
        return self._inner.width

    @property
    def height(self) -> int:
        return self._inner.height

    @property
    def roiX(self) -> float:
        return self._inner.roi_x

    @property
    def roiY(self) -> float:
        return self._inner.roi_y

    @property
    def roiWidth(self) -> float:
        return self._inner.roi_width

    @property
    def roiHeight(self) -> float:
        return self._inner.roi_height


def wrap_imp(imp: Any):
    """Wrap a ``pyfiji.ij1.image_plus.ImagePlus`` as ``ij.ImagePlus`` (or ``CompositeImage``)."""
    if imp is None:
        return None
    from ij import CompositeImage, ImagePlus

    if isinstance(imp, ImagePlus):
        if getattr(imp._inner, "composite", False) and not isinstance(imp, CompositeImage):
            return CompositeImage._from_inner(imp._inner)
        return imp
    if getattr(imp, "composite", False):
        return CompositeImage._from_inner(imp)
    return ImagePlus._from_inner(imp)


#: ``roi_decoder.SUBTYPE_TEXT`` / ``SUBTYPE_ARROW`` (``RoiDecoder.java:177-178``), read
#: here so ``wrap_roi`` can pick ``TextRoi``/``Arrow`` without importing ``ij.gui``.
_SUBTYPE_TEXT = _roi_decoder.SUBTYPE_TEXT
_SUBTYPE_ARROW = _roi_decoder.SUBTYPE_ARROW

_POLYGON_FAMILY_TYPES = (
    _ij1_roi.POLYGON,
    _ij1_roi.FREEROI,
    _ij1_roi.TRACED_ROI,
    _ij1_roi.POLYLINE,
    _ij1_roi.FREELINE,
    _ij1_roi.ANGLE,
)


def wrap_roi(r: Any):
    """Wrap a ``pyfiji.ij1.roi.Roi`` into the matching ``ij.gui`` subclass, preserving ``None``."""
    if r is None:
        return None
    from ij.gui import Arrow, Line, OvalRoi, PointRoi, PolygonRoi, Roi, ShapeRoi, TextRoi

    if isinstance(r, Roi):
        return r
    subtype = getattr(r, "subtype", 0)
    if subtype == _SUBTYPE_TEXT:
        return TextRoi._from_inner(r)
    if subtype == _SUBTYPE_ARROW:
        return Arrow._from_inner(r)
    rtype = r.type
    if rtype == _ij1_roi.COMPOSITE:
        return ShapeRoi._from_inner(r)
    if rtype == _ij1_roi.OVAL:
        return OvalRoi._from_inner(r)
    if rtype == _ij1_roi.LINE:
        return Line._from_inner(r)
    if rtype == _ij1_roi.POINT:
        return PointRoi._from_inner(r)
    if rtype in _POLYGON_FAMILY_TYPES:
        return PolygonRoi._from_inner(r)
    return Roi._from_inner(r)


def wrap_stack(stack: Any):
    """Wrap a ``pyfiji.ij1.image_stack.Stack`` as ``ij.ImageStack``, preserving ``None``."""
    if stack is None:
        return None
    from ij import ImageStack, VirtualStack

    if isinstance(stack, ImageStack):
        return stack
    if type(stack).__name__ == "VirtualStack":
        return VirtualStack._from_inner(stack)
    return ImageStack._from_inner(stack)


def wrap_overlay(ovl: Any):
    """Wrap a ``list[pyfiji.ij1.roi.Roi]`` as ``ij.gui.Overlay``, preserving ``None``."""
    if ovl is None:
        return None
    from ij.gui import Overlay

    if isinstance(ovl, Overlay):
        return ovl
    return Overlay._from_inner(ovl)


def wrap_results_table(rt: Any):
    """Wrap a ``pyfiji.ij1.results_table.ResultsTable`` as ``ij.measure.ResultsTable``."""
    if rt is None:
        return None
    from ij.measure import ResultsTable

    if isinstance(rt, ResultsTable):
        return rt
    return ResultsTable._from_inner(rt)


def wrap_calibration(cal: Any):
    """Wrap a ``pyfiji.ij1.calibration.Calibration`` as ``ij.measure.Calibration``."""
    if cal is None:
        return None
    from ij.measure import Calibration

    if isinstance(cal, Calibration):
        return cal
    return Calibration._from_inner(cal)


def wrap_statistics(stats: Any):
    """Wrap a ``pyfiji.ij1.image_statistics.ImageStatistics`` as ``ij._wrap.ImageStatistics``."""
    if stats is None:
        return None
    if isinstance(stats, ImageStatistics):
        return stats
    return ImageStatistics._from_inner(stats)


def wrap_roi_manager(rm: Any):
    """Wrap a ``pyfiji.ij1.roi_manager.RoiManager`` as ``ij.plugin.frame.RoiManager``."""
    if rm is None:
        return None
    from ij.plugin.frame import RoiManager

    if isinstance(rm, RoiManager):
        return rm
    return RoiManager._from_inner(rm)
