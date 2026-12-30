"""NOT A TRANSCRIPTION — Fiji-style camelCase compatibility shim for ``ij.process``.

Gives Jython-style scripts the ``ij.process`` names they import — ``ImageProcessor`` and
its four subclasses, ``Blitter``, ``ImageStatistics``, ``StackStatistics``,
``AutoThresholder``, ``LUT`` and ``FloodFiller`` — as explicit ``_Wrapper`` facades that
delegate to ``pyfiji.ij1``. Nothing here computes a pixel: every method is a spelling
change over a ``pyfiji.ij1`` function, and the Java line citations mark which statement of
ImageJ 1.x each delegation stands in for.

ADR 0007 ruled out an ``ImageProcessor`` *object* in Layer A, so ``pyfiji.ij1`` keeps a
frozen ``image_processor.Plane`` and passes the ROI, the mask, the threshold, the fill
value and the interpolation method as arguments. This module is where ij1's object comes
back: the wrapper holds those five fields beside the plane and feeds them to every call,
which is what a script that writes ``ip.setRoi(...); ip.fill()`` expects.

**Mutation is in place.** Layer A's functions answer a new ``Plane``; ``_apply`` below
copies the new pixels back into the array the wrapper started with whenever shape and
dtype allow, so a processor obtained from an ``ImagePlus`` slice writes through to that
slice rather than to a copy.

Imports nothing from ``PySide6``: ``tests/test_ij_compat_process.py`` asserts that in a
subprocess, because a headless script importing ``ij.process`` must not pull in Qt.
"""
from __future__ import annotations

from typing import Any

import numpy as np

from ij._wrap import (
    ImageStatistics as _WrappedStatistics,
    _Wrapper,
    coerce_color,
    unwrap,
    wrap_stack,
)
from pyfiji.ij1 import (
    auto_thresholder as _ij1_at,
    blitter as _ij1_blitter,
    byte_processor as _ij1_bp,
    color_processor as _ij1_cp,
    convolver as _ij1_convolver,
    flood_filler as _ij1_ff,
    image_converter as _ij1_ic,
    image_plus as _ij1_imp,
    image_processor as _ij1_iproc,
    image_statistics as _ij1_stats,
    lut as _ij1_lut,
    measurements as _ij1_measurements,
    roi as _ij1_roi,
    stack_converter as _ij1_sc,
    stack_processor as _ij1_sp,
    thresholder as _ij1_thresholder,
)

__all__ = [
    "LUT",
    "AutoThresholder",
    "Blitter",
    "ByteProcessor",
    "ColorProcessor",
    "FloatProcessor",
    "FloodFiller",
    "ImageConverter",
    "ImageProcessor",
    "ImageStatistics",
    "ShortProcessor",
    "StackConverter",
    "StackProcessor",
    "StackStatistics",
    "wrap_processor",
]


# ---------------------------------------------------------------------------
# Pixel coercion — the four constructors' `int[]`/`byte[]`/`short[]`/`float[]`
# arguments, which ij1 takes flat and `Plane` keeps 2-D.
# ---------------------------------------------------------------------------

def _coerce_pixels(width: int, height: int, pixels, dtype) -> np.ndarray:
    """Return an ``(height, width)`` array of ``dtype`` from ij1's flat or 2-D pixels."""
    if pixels is None:
        return np.zeros((int(height), int(width)), dtype=dtype)
    if isinstance(pixels, (bytes, bytearray, memoryview)):
        arr = np.frombuffer(pixels, dtype=dtype).copy()
    else:
        arr = np.asarray(pixels)
        if arr.dtype != dtype:
            arr = arr.astype(dtype)
    if arr.ndim == 1:
        if arr.size != int(width) * int(height):
            raise ValueError(f"expected {int(width) * int(height)} pixels, got {arr.size}")
        arr = arr.reshape(int(height), int(width))
    elif arr.ndim == 2:
        if arr.shape != (int(height), int(width)):
            raise ValueError(f"expected pixels of shape {(int(height), int(width))}, "
                             f"got {arr.shape}")
    else:
        raise ValueError(f"expected 1-D or 2-D pixels, got {arr.ndim}-D")
    return arr


def _float_to_int_bits(value: float) -> int:
    """``Float.floatToIntBits``, FloatProcessor.java:302-307 — what ``getPixel`` answers."""
    return int(np.float32(value).view(np.int32))


def _int_bits_to_float(bits: int) -> float:
    """``Float.intBitsToFloat``, FloatProcessor.java:383-386 — what ``putPixel`` takes."""
    return float(np.uint32(int(bits) & 0xFFFFFFFF).view(np.float32))


def _rect_of(roi) -> tuple[int, int, int, int]:
    """Return ``(x, y, w, h)`` for a wrapper, a Layer A ``Roi``, or a 4-sequence."""
    inner = unwrap(roi)
    if isinstance(inner, _ij1_roi.Roi):
        x, y, w, h = inner.bounds_rect()
        return (int(x), int(y), int(w), int(h))
    x, y, w, h = inner
    return (int(x), int(y), int(w), int(h))


class ImageProcessor(_Wrapper):
    """camelCase facade over one ``pyfiji.ij1.image_processor.Plane``.

    The ROI rectangle, the mask, the two thresholds, the fill value and the interpolation
    method are ij1 ``ImageProcessor`` fields that ADR 0007 keeps off the ``Plane``; they
    live here and are passed into each Layer A call.
    """

    #: ImageProcessor.java:38-41 — the three interpolation methods and ij1's `NONE` alias.
    NEAREST_NEIGHBOR = _ij1_iproc.NEAREST_NEIGHBOR
    NONE = _ij1_iproc.NONE
    BILINEAR = _ij1_iproc.BILINEAR
    BICUBIC = _ij1_iproc.BICUBIC

    #: ImageProcessor.java:44-47 — `setThreshold`'s `lutUpdate` words.
    RED_LUT = _ij1_iproc.RED_LUT
    BLACK_AND_WHITE_LUT = _ij1_iproc.BLACK_AND_WHITE_LUT
    OVER_UNDER_LUT = _ij1_iproc.OVER_UNDER_LUT
    NO_LUT_UPDATE = _ij1_iproc.NO_LUT_UPDATE

    #: ImageProcessor.java:48 — `NO_THRESHOLD`, and it is a value and not a flag.
    NO_THRESHOLD = _ij1_imp.NO_THRESHOLD

    #: ImageProcessor.java:76-78 — `drawString`'s justification words.
    LEFT_JUSTIFY = _ij1_iproc.LEFT_JUSTIFY
    CENTER_JUSTIFY = _ij1_iproc.CENTER_JUSTIFY
    RIGHT_JUSTIFY = _ij1_iproc.RIGHT_JUSTIFY

    def __init__(self, plane: Any, imp: Any = None, slice_index: int | None = None) -> None:
        _Wrapper.__init__(self, plane)
        self._imp = imp
        self._slice_index = slice_index
        self._roi: tuple[int, int, int, int] | None = None
        self._mask: np.ndarray | None = None
        self._min_threshold = _ij1_imp.NO_THRESHOLD
        self._max_threshold = _ij1_imp.NO_THRESHOLD
        self._value: float | None = None
        self._bg_value: float | None = None
        self._snapshot: np.ndarray | None = None
        self._interpolation = _ij1_iproc.NONE
        self._line_width = 1
        self._cursor_x = 0
        self._cursor_y = 0
        self._font_size = 12
        self._font_style = "PLAIN"
        self._antialiased_text = False
        self._justification = _ij1_iproc.LEFT_JUSTIFY

    # -------------------------------------------------------------- plumbing
    def _apply(self, plane) -> None:
        """Adopt a Layer A result, writing through to the original buffer when it fits."""
        old = self._inner.pixels
        new = plane.pixels
        if new is not old and new.shape == old.shape and new.dtype == old.dtype:
            old[...] = new
            plane = plane.like(old)
        self._inner = plane

    def getPlane(self):
        """The underlying ``pyfiji.ij1.image_processor.Plane``."""
        return self._inner

    @property
    def pixels(self) -> np.ndarray:
        """The 2-D pixel array on the underlying ``Plane``."""
        return self._inner.pixels

    @property
    def image_type(self) -> int:
        """The ``pyfiji.ij1.image_plus`` image type tag of the underlying ``Plane``."""
        return self._inner.image_type

    def _current_value(self) -> float:
        """`fillColor`/`drawingColor`, or `getForegroundValue` when none was set."""
        if self._value is not None:
            return float(self._value)
        return float(_ij1_iproc.foreground_value(self._inner))

    def _fill_rect(self) -> tuple[int, int, int, int]:
        if self._roi is not None:
            return self._roi
        return (0, 0, self._inner.width, self._inner.height)

    def _live_threshold(self) -> tuple[float, float]:
        imp = unwrap(self._imp)
        if imp is not None:
            if imp.is_threshold():
                return float(imp.min_threshold), float(imp.max_threshold)
            return float(_ij1_imp.NO_THRESHOLD), float(_ij1_imp.NO_THRESHOLD)
        return float(self._min_threshold), float(self._max_threshold)

    def _threshold_pair(self):
        lo, hi = self._live_threshold()
        if lo == _ij1_imp.NO_THRESHOLD:
            return None
        return (lo, hi)

    # ---------------------------------------------------- geometry and pixels
    def getWidth(self) -> int:
        return self._inner.width

    def getHeight(self) -> int:
        return self._inner.height

    def getPixelCount(self) -> int:
        return int(self._inner.width * self._inner.height)

    def getBitDepth(self) -> int:
        """`getBitDepth()`, and 24 for RGB — ``Plane.bit_depth``."""
        return self._inner.bit_depth

    def getPixels(self) -> np.ndarray:
        """ij1's flat ``width*height`` pixel array, as a view onto this plane."""
        return self._inner.pixels.reshape(-1)

    def setPixels(self, pixels) -> None:
        arr = _coerce_pixels(self._inner.width, self._inner.height, pixels,
                             self._inner.pixels.dtype)
        self._apply(self._inner.like(arr))

    def toNumpy(self) -> np.ndarray:
        """The 2-D ``(height, width)`` array itself — PyFiji's own spelling."""
        return self._inner.pixels

    def _xy(self, x, y):
        """ij1's two overloads: ``(x, y)`` and the flat ``(index,)``."""
        if y is None:
            index = int(x)
            return index % self._inner.width, index // self._inner.width
        return int(x), int(y)

    def _inside(self, x: int, y: int) -> bool:
        return 0 <= x < self._inner.width and 0 <= y < self._inner.height

    def get(self, x, y=None):
        """`get(int,int)`/`get(int)` — the raw sample, masked to 24 bits for RGB."""
        x, y = self._xy(x, y)
        value = self._inner.pixels[y, x]
        if self._inner.image_type == _ij1_imp.COLOR_RGB:   # ColorProcessor.java:375-379
            return int(value) & 0xFFFFFF
        if self._inner.image_type == _ij1_imp.GRAY32:      # FloatProcessor.java:302-307
            return _float_to_int_bits(value)
        return int(value)

    def set(self, x, y, value=None) -> None:
        """`set(int,int,int)`/`set(int,int)`."""
        if value is None:
            x, y, value = self._xy(x, None)[0], self._xy(x, None)[1], y
        else:
            x, y = int(x), int(y)
        if self._inner.image_type == _ij1_imp.GRAY32:      # FloatProcessor.java:383-386
            self._inner.pixels[y, x] = _int_bits_to_float(value)
        else:
            self._inner.pixels[y, x] = value

    def getPixel(self, x, y=None):
        """`getPixel(int,int)` — **0 outside the image**, ByteProcessor.java:243-248."""
        x, y = self._xy(x, y)
        if not self._inside(x, y):
            return 0
        return self.get(x, y)

    def putPixel(self, x, y, value) -> None:
        """`putPixel(int,int,int)` — a clipped write, ByteProcessor.java:251-256."""
        if not self._inside(int(x), int(y)):
            return
        self.set(int(x), int(y), value)

    def getf(self, x, y=None) -> float:
        """`getf(int,int)`/`getf(int)` — the sample as a float, no calibration."""
        x, y = self._xy(x, y)
        inner = self._inner
        if inner.image_type == _ij1_imp.COLOR_RGB:
            if not (0 <= x < inner.width and 0 <= y < inner.height):
                return 0.0
            packed = int(inner.pixels[y, x])
            r = (packed & 0xFF0000) >> 16
            g = (packed & 0xFF00) >> 8
            b = packed & 0xFF
            third = 1.0 / 3.0
            return float(np.float32(r * third + g * third + b * third))
        return float(inner.pixels[y, x])

    def setf(self, x, y, value=None) -> None:
        """`setf(int,int,float)`/`setf(int,float)`."""
        if value is None:
            index, value = int(x), y
            x, y = self._xy(index, None)
        else:
            x, y = int(x), int(y)
        self._inner.pixels[y, x] = value

    def getPixelValue(self, x, y) -> float:
        """`getPixelValue(int,int)` — the **calibrated** value, 0 outside the image."""
        x, y = int(x), int(y)
        inner = self._inner
        if not (0 <= x < inner.width and 0 <= y < inner.height):
            return 0.0
        img_type = inner.image_type
        val = inner.pixels[y, x]
        if img_type == _ij1_imp.COLOR_RGB:
            packed = int(val)
            r = (packed & 0xFF0000) >> 16
            g = (packed & 0xFF00) >> 8
            b = packed & 0xFF
            third = 1.0 / 3.0
            return float(np.float32(r * third + g * third + b * third))
        if img_type == _ij1_imp.GRAY32:
            return float(np.float32(val))
        c_table = inner.c_table
        if c_table is None:
            return float(np.float32(val))
        return float(np.float32(c_table[int(val)]))

    def putPixelValue(self, x, y, value) -> None:
        """`putPixelValue(int,int,double)` — rounds and clamps on the integer types."""
        x, y = int(x), int(y)
        if not self._inside(x, y):
            return
        if self._inner.image_type == _ij1_imp.GRAY32:
            self._inner.pixels[y, x] = value
            return
        if self._inner.image_type == _ij1_imp.COLOR_RGB:   # ColorProcessor.java:392-395
            self._inner.pixels[y, x] = np.uint32(int(value)) | np.uint32(0xFF000000)
            return
        hi = _ij1_iproc.max_value(self._inner.image_type)
        self._inner.pixels[y, x] = int(min(max(float(value) + 0.5, 0.0), hi))

    def getNChannels(self) -> int:
        """``getNChannels()`` — 3 for RGB, 1 for grayscale/indexed."""
        return int(_ij1_iproc.get_n_channels(self._inner))

    def getSliceNumber(self) -> int:
        """1-based slice index if attached to an ``ImagePlus``, else 1."""
        return 1 if self._slice_index is None else int(self._slice_index)

    def minValue(self) -> float:
        """Lowest representable value for this processor's pixel type."""
        if self._inner.image_type == _ij1_imp.GRAY32:
            return -3.4028235e38
        return 0.0

    def maxValue(self) -> float:
        """Highest representable value for this processor's pixel type."""
        return float(_ij1_iproc.max_value(self._inner.image_type))

    def snapshot(self) -> None:
        """``snapshot()`` — store an undo copy of the pixels on this processor."""
        _, snap = _ij1_iproc.snapshot(self._inner)
        self._snapshot = snap

    def reset(self, mask: Any = None) -> None:
        """``reset()`` or ``reset(ImageProcessor mask)`` — restore snapshot pixels."""
        if self._snapshot is None:
            return
        if mask is None:
            self._apply(_ij1_iproc.reset(self._inner, self._snapshot))
            return
        inner_mask = unwrap(mask)
        mask_arr = np.asarray(getattr(inner_mask, "pixels", inner_mask))
        rx, ry, rw, rh = self._fill_rect()
        out = self._inner.pixels.copy()
        sub_snap = self._snapshot[ry : ry + rh, rx : rx + rw]
        sub_out = out[ry : ry + rh, rx : rx + rw]
        mh = min(rh, mask_arr.shape[0])
        mw = min(rw, mask_arr.shape[1])
        keep = mask_arr[:mh, :mw] == 0
        sub_out[:mh, :mw] = np.where(keep, sub_snap[:mh, :mw], sub_out[:mh, :mw])
        self._apply(self._inner.like(out))

    def getPixelsCopy(self) -> np.ndarray:
        """Return a flat copy of the snapshot if present, else a flat copy of current pixels."""
        src = self._snapshot if self._snapshot is not None else self._inner.pixels
        return src.reshape(-1).copy()

    def getCalibrationTable(self):
        return self._inner.c_table

    def setCalibrationTable(self, cTable: Any) -> None:
        table = None if cTable is None else np.asarray(cTable, dtype=np.float32)
        self._inner = _ij1_iproc.Plane(
            self._inner.pixels,
            self._inner.image_type,
            self._inner.dmin,
            self._inner.dmax,
            self._inner.palette,
            c_table=table,
        )

    def getLine(self, x1: float, y1: float, x2: float, y2: float, interpolate: bool = False) -> np.ndarray:
        """``getLine(double,double,double,double)`` — pixel samples along a line."""
        return _ij1_iproc.get_line(
            self._inner, float(x1), float(y1), float(x2), float(y2), interpolate=bool(interpolate)
        )

    def getRow(self, x: int, y: int, data: Any, length: int) -> None:
        """``getRow(int,int,int[],int)`` — read ``length`` pixels into ``data``."""
        xi, yi, n = int(x), int(y), int(length)
        for i in range(n):
            data[i] = self.getPixel(xi + i, yi)

    def putRow(self, x: int, y: int, data: Any, length: int) -> None:
        """``putRow(int,int,int[],int)`` — write ``length`` pixels from ``data``."""
        xi, yi, n = int(x), int(y), int(length)
        for i in range(n):
            self.putPixel(xi + i, yi, data[i])

    def getColumn(self, x: int, y: int, data: Any = None, length: int | None = None):
        """``getColumn(int,int,int[],int)`` — read ``length`` pixels vertically."""
        xi, yi = int(x), int(y)
        n = (self._inner.height - yi) if length is None else int(length)
        if data is None:
            return [self.getPixel(xi, yi + i) for i in range(n)]
        for i in range(n):
            data[i] = self.getPixel(xi, yi + i)
        return data

    def putColumn(self, x: int, y: int, data: Any, length: int | None = None) -> None:
        """``putColumn(int,int,int[],int)`` — write ``length`` pixels vertically."""
        n = len(data) if length is None else int(length)
        self._apply(_ij1_iproc.put_column(self._inner, int(x), int(y), data, n))

    def getIntArray(self) -> list[list[int]]:
        """``getIntArray()`` — IJ1 ``[x][y]`` nested list of int pixel values."""
        w, h = self._inner.width, self._inner.height
        return [[int(self.get(x, y)) for y in range(h)] for x in range(w)]

    def setIntArray(self, a: Any) -> None:
        """``setIntArray(int[][])`` — write IJ1 ``[x][y]`` 2-D array."""
        w = min(self._inner.width, len(a))
        for x in range(w):
            col = a[x]
            h = min(self._inner.height, len(col))
            for y in range(h):
                self.set(x, y, int(col[y]))

    def getFloatArray(self) -> list[list[float]]:
        """``getFloatArray()`` — IJ1 ``[x][y]`` nested list of float pixel values."""
        w, h = self._inner.width, self._inner.height
        return [[float(self.getf(x, y)) for y in range(h)] for x in range(w)]

    def setFloatArray(self, a: Any) -> None:
        """``setFloatArray(float[][])`` — write IJ1 ``[x][y]`` 2-D float array."""
        w = min(self._inner.width, len(a))
        for x in range(w):
            col = a[x]
            h = min(self._inner.height, len(col))
            for y in range(h):
                self.setf(x, y, float(col[y]))

    def getInterpolatedPixel(self, x, y) -> float:
        """`getInterpolatedPixel(double,double)` — bilinear, uncalibrated."""
        xs = np.array([float(x)], dtype=np.float64)
        ys = np.array([float(y)], dtype=np.float64)
        return float(_ij1_iproc.get_interpolated_pixel(self._inner, xs, ys)[0])

    def getInterpolatedValue(self, x, y) -> float:
        """`getInterpolatedValue(double,double)` — bilinear, calibrated, edge-aware."""
        xs = np.array([float(x)], dtype=np.float64)
        ys = np.array([float(y)], dtype=np.float64)
        return float(_ij1_iproc.get_interpolated_value(self._inner, xs, ys)[0])

    def getPixelInterpolated(self, x: float, y: float) -> float:
        """``getPixelInterpolated(double,double)`` — using current interpolation method."""
        xs = np.array([float(x)], dtype=np.float64)
        ys = np.array([float(y)], dtype=np.float64)
        bg = float(_ij1_iproc.background_value(self._inner, self._bg_value))
        return float(_ij1_iproc.get_pixel_interpolated(self._inner, xs, ys, self._interpolation, bg)[0])

    def getBilinearInterpolatedPixel(self, x: float, y: float) -> float:
        xs = np.array([float(x)], dtype=np.float64)
        ys = np.array([float(y)], dtype=np.float64)
        bg = float(_ij1_iproc.background_value(self._inner, self._bg_value))
        return float(_ij1_iproc.get_bilinear_interpolated_pixel(self._inner, xs, ys, bg)[0])

    def getBicubicInterpolatedPixel(self, x: float, y: float) -> float:
        xs = np.array([float(x)], dtype=np.float64)
        ys = np.array([float(y)], dtype=np.float64)
        bg = float(_ij1_iproc.background_value(self._inner, self._bg_value))
        return float(_ij1_iproc.get_bicubic_interpolated_pixel(self._inner, xs, ys, bg)[0])

    def setInterpolationMethod(self, method: int) -> None:
        """`setInterpolationMethod(int)`, ImageProcessor.java:2277-2282."""
        self._interpolation = _ij1_iproc.set_interpolation_method(int(method))

    def getInterpolationMethod(self) -> int:
        return self._interpolation

    def setLineWidth(self, width: int) -> None:
        self._line_width = int(width)

    def getLineWidth(self) -> int:
        return self._line_width

    # ------------------------------------------------------ roi, mask, range
    def setRoi(self, x, y=None, w=None, h=None) -> None:
        """`setRoi(int,int,int,int)`/`setRoi(Rectangle)`/`setRoi(Roi)`, :844-882."""
        if y is None:
            if x is None:                                   # `setRoi(null)` is `resetRoi`
                self.resetRoi()
                return
            rect = _rect_of(x)
        else:
            rect = (int(x), int(y), int(w), int(h))
        rx, ry, rw, rh = _ij1_iproc.set_roi(self._inner, rect)
        self._roi = (int(rx), int(ry), int(rw), int(rh))
        inner = unwrap(x) if y is None else None
        if isinstance(inner, _ij1_roi.Roi):
            self._mask = _ij1_iproc.roi_mask(self._inner, inner)

    def resetRoi(self) -> None:
        """`resetRoi()`, ImageProcessor.java:952-958 — the whole image and no mask."""
        self._roi = None
        self._mask = None

    def getRoi(self) -> tuple[int, int, int, int]:
        """`getRoi()` as ``(x, y, width, height)``."""
        return self._fill_rect()

    def setMask(self, mask) -> None:
        self._mask = None if mask is None else np.asarray(unwrap(mask))

    def getMask(self):
        return self._mask

    def setThreshold(self, minThreshold, maxThreshold, lutUpdate=NO_LUT_UPDATE) -> None:
        """`setThreshold(double,double,int)` — stored here and pushed to the image."""
        self._min_threshold = float(minThreshold)
        self._max_threshold = float(maxThreshold)
        imp = unwrap(self._imp)
        if imp is not None:
            imp.set_threshold(self._min_threshold, self._max_threshold, int(lutUpdate))
            if imp.is_threshold():
                self._min_threshold = float(imp.min_threshold)
                self._max_threshold = float(imp.max_threshold)

    def resetThreshold(self) -> None:
        """`resetThreshold()` — both bounds back to `NO_THRESHOLD`."""
        self._min_threshold = _ij1_imp.NO_THRESHOLD
        self._max_threshold = _ij1_imp.NO_THRESHOLD
        imp = unwrap(self._imp)
        if imp is not None:
            imp.reset_threshold()

    def getMinThreshold(self) -> float:
        return self._live_threshold()[0]

    def getMaxThreshold(self) -> float:
        return self._live_threshold()[1]

    def isThreshold(self) -> bool:
        return self._live_threshold()[0] != _ij1_imp.NO_THRESHOLD

    def setAutoThreshold(
        self,
        method: str | int,
        darkBackground: bool | None = None,
        lutUpdate: int | None = None,
    ) -> None:
        """``setAutoThreshold(String)`` or ``setAutoThreshold(method, darkBackground, lutUpdate)``."""
        if self._inner.image_type == _ij1_imp.COLOR_RGB:
            raise ValueError("Non-RGB image required")
        arr = self._inner.pixels.reshape(1, 1, 1, self._inner.height, self._inner.width)
        luts = [_ij1_lut.Lut(self._inner.palette)] if self._inner.palette is not None else None
        tmp = _ij1_imp.ImagePlus(
            "",
            _ij1_imp.ArrayPlanes(arr),
            image_type=self._inner.image_type,
            luts=luts,
        )
        if self._inner.dmin is not None and self._inner.dmax is not None:
            tmp.set_display_range(self._inner.dmin, self._inner.dmax)
        if self._roi is not None:
            rx, ry, rw, rh = self._roi
            tmp.set_roi(_ij1_roi.Roi(rx, ry, max(rw, 1), max(rh, 1)), False)
        if darkBackground is None and lutUpdate is None:
            if isinstance(method, str):
                tmp.auto_threshold_from_options(method)
            else:
                method_name = AutoThresholder.METHODS[int(method)] if 0 <= int(method) < len(AutoThresholder.METHODS) else "Default"
                tmp.auto_threshold_from_options(method_name)
        else:
            name = (
                str(method)
                if isinstance(method, str)
                else AutoThresholder.METHODS[int(method)]
            )
            lut_mode = self.RED_LUT if lutUpdate is None else int(lutUpdate)
            dark = bool(darkBackground) if darkBackground is not None else False
            tmp._auto_threshold(name, dark, lut_mode, False, False, True)
        if tmp.is_threshold():
            lut_out = self.NO_LUT_UPDATE if lutUpdate is None else int(lutUpdate)
            self.setThreshold(float(tmp.min_threshold), float(tmp.max_threshold), lut_out)

    def createMask(self) -> ByteProcessor:
        """``createMask()`` — 8-bit 0/255 ``ByteProcessor`` from the current threshold."""
        if not self.isThreshold():
            raise ValueError("Image is not thresholded")
        if self._inner.image_type == _ij1_imp.COLOR_RGB:
            raise ValueError("Non-RGB image required")
        arr = self._inner.pixels.reshape(1, 1, 1, self._inner.height, self._inner.width)
        tmp = _ij1_imp.ImagePlus("", _ij1_imp.ArrayPlanes(arr), image_type=self._inner.image_type)
        lo_t, hi_t = self._live_threshold()
        tmp.set_threshold(lo_t, hi_t, self.NO_LUT_UPDATE)
        plane = _ij1_thresholder.Thresholder.create_mask(tmp)
        return ByteProcessor(plane)

    def getLut(self) -> LUT:
        """``getLut()`` — current ``LUT`` (or default grayscale LUT if none is attached)."""
        if self._inner.palette is not None:
            return LUT(_ij1_lut.Lut(self._inner.palette, self._inner.dmin, self._inner.dmax))
        imp = unwrap(self._imp)
        if imp is not None and getattr(imp, "luts", None):
            c_idx = max(0, imp.position[0] - 1)
            if c_idx < len(imp.luts):
                return LUT(imp.luts[c_idx])
        return LUT(_ij1_lut.grayscale())

    def setLut(self, lut: Any) -> None:
        """``setLut(LUT)`` — install a palette on this processor (and owning ``ImagePlus``)."""
        inner_lut = unwrap(lut)
        palette = None if inner_lut is None else np.asarray(inner_lut.palette, dtype=np.uint8)
        dmin = self._inner.dmin
        dmax = self._inner.dmax
        if inner_lut is not None and inner_lut.is_set:
            dmin = inner_lut.min
            dmax = inner_lut.max
        self._inner = _ij1_iproc.Plane(
            self._inner.pixels,
            self._inner.image_type,
            dmin,
            dmax,
            palette,
        )
        if self._imp is not None and inner_lut is not None:
            self._imp.setLut(lut)

    def invertLut(self) -> None:
        """``invertLut()`` — reverse this processor's LUT palette while preserving its range."""
        cur = self.getLut()._inner
        inv = _ij1_iproc.invert_lut(cur)
        self.setLut(LUT(inv))

    def setMinAndMax(self, minimum, maximum) -> None:
        """`setMinAndMax(double,double)` — the display range, ShortProcessor.java:262-271."""
        self._apply(_ij1_iproc.set_min_and_max(self._inner, float(minimum), float(maximum)))
        imp = unwrap(self._imp)
        if imp is not None:
            imp.set_display_range(float(minimum), float(maximum))

    def resetMinAndMax(self) -> None:
        """`resetMinAndMax()`, ImageProcessor.java:473-477."""
        self._apply(_ij1_iproc.reset_min_and_max(self._inner))
        imp = unwrap(self._imp)
        if imp is not None:
            imp.reset_min_and_max()

    def getMin(self) -> float:
        return self._inner.range()[0]

    def getMax(self) -> float:
        return self._inner.range()[1]

    # ------------------------------------------------- arithmetic and filters
    def _process(self, op: int, value: float) -> None:
        self._apply(_ij1_iproc.process(self._inner, op, float(value), self._roi))

    def invert(self) -> None:
        """`invert()` — `process(INVERT, 0)`, and the range is the seam for 16-bit."""
        self._apply(_ij1_iproc.invert(self._inner, self._roi))

    def add(self, value) -> None:
        self._process(_ij1_iproc.ADD, value)

    def subtract(self, value) -> None:
        """`subtract(double)` — ij1's own `add(-value)`, ImageProcessor.java:1131-1133."""
        self._process(_ij1_iproc.ADD, -float(value))

    def multiply(self, value) -> None:
        self._process(_ij1_iproc.MULT, value)

    def and_(self, value) -> None:
        self._process(_ij1_iproc.AND, value)

    def or_(self, value) -> None:
        self._process(_ij1_iproc.OR, value)

    def xor(self, value) -> None:
        self._process(_ij1_iproc.XOR, value)

    def gamma(self, value) -> None:
        self._process(_ij1_iproc.GAMMA, value)

    def log(self) -> None:
        self._process(_ij1_iproc.LOG, 0.0)

    def exp(self) -> None:
        self._process(_ij1_iproc.EXP, 0.0)

    def sqr(self) -> None:
        self._process(_ij1_iproc.SQR, 0.0)

    def sqrt(self) -> None:
        self._process(_ij1_iproc.SQRT, 0.0)

    def abs(self) -> None:
        self._process(_ij1_iproc.ABS, 0.0)

    def min(self, value) -> None:
        """`min(double)` — raises every pixel below `value` to it (`MINIMUM`)."""
        self._process(_ij1_iproc.MINIMUM, value)

    def max(self, value) -> None:
        """`max(double)` — lowers every pixel above `value` to it (`MAXIMUM`)."""
        self._process(_ij1_iproc.MAXIMUM, value)

    def smooth(self) -> None:
        """`smooth()` — `filter(BLUR_MORE)`, ImageProcessor.java:2152-2155."""
        self._apply(_ij1_iproc.smooth(self._inner, self._roi))

    def sharpen(self) -> None:
        """`sharpen()` — the 3x3 `-1 -1 -1 / -1 12 -1 / -1 -1 -1` kernel, :2158-2165."""
        self._apply(_ij1_iproc.sharpen(self._inner, self._roi))

    def findEdges(self) -> None:
        """`findEdges()` — `filter(FIND_EDGES)`, the Sobel pair."""
        self._apply(_ij1_iproc.find_edges(self._inner, self._roi))

    def convolve(self, kernel: Any, kernelWidth: int, kernelHeight: int) -> None:
        """``convolve(float[],int,int)`` — delegates to ``ij.plugin.filter.Convolver``."""
        self.snapshot()
        conv = _ij1_convolver.Convolver()
        result = conv.convolve(
            self._inner,
            np.asarray(kernel, dtype=np.float32).reshape(-1),
            int(kernelWidth),
            int(kernelHeight),
            roi=self._roi,
            snapshot=self._snapshot,
        )
        if isinstance(result, tuple):
            plane, _ok = result
        else:
            plane = result
        if plane is not None:
            self._apply(plane)

    def convolve3x3(self, kernel: Any) -> None:
        """``convolve3x3(int[])`` — 3x3 integer kernel convolution."""
        self._apply(_ij1_iproc.convolve3x3(self._inner, kernel, self._roi))

    def blurGaussian(self, sigma) -> None:
        """`blurGaussian(double)`, ImageProcessor.java:2196-2201 — via `GaussianBlur`."""
        self._apply(_ij1_iproc.blur_gaussian(self._inner, float(sigma)))

    def noise(self, standardDeviation) -> None:
        """`noise(double)` — Gaussian noise added per pixel."""
        self._apply(_ij1_iproc.noise(self._inner, float(standardDeviation), self._roi))

    def _filter(self, filter_type: int) -> None:
        self._apply(_ij1_iproc.filter_(self._inner, filter_type, self._roi))

    def medianFilter(self) -> None:
        """`medianFilter()` — `filter(MEDIAN_FILTER)`, ByteProcessor.java:865-867."""
        self._filter(_ij1_iproc.MEDIAN_FILTER)

    def _invertedLut(self) -> bool:
        """`isInvertedLut()`, ImageProcessor.java:299-319 — False with no palette."""
        if self._inner.palette is None:
            return False
        return _ij1_lut.Lut(self._inner.palette).is_inverted()

    def erode(self) -> None:
        """`erode()` — `filter(isInvertedLut() ? MIN : MAX)`, ByteProcessor.java:805-808."""
        self._filter(_ij1_iproc.MIN if self._invertedLut() else _ij1_iproc.MAX)

    def dilate(self) -> None:
        """`dilate()` — `filter(isInvertedLut() ? MAX : MIN)`, ByteProcessor.java:812-815."""
        self._filter(_ij1_iproc.MAX if self._invertedLut() else _ij1_iproc.MIN)

    def outline(self) -> None:
        """`outline()` — 8-bit binary outline, ByteProcessor.java:830-832."""
        if self._inner.image_type in (_ij1_imp.GRAY8, _ij1_imp.COLOR_256):
            out = _ij1_bp.outline(self._inner.pixels, self._invertedLut(), self._roi)
            self._apply(self._inner.like(out))

    def skeletonize(self, foreground: int | None = None) -> None:
        """`skeletonize()`/`skeletonize(int)` — 8-bit binary skeletonize, ByteProcessor.java:835-844."""
        if self._inner.image_type in (_ij1_imp.GRAY8, _ij1_imp.COLOR_256):
            fg = (255 if self._invertedLut() else 0) if foreground is None else int(foreground)
            out = _ij1_bp.skeletonize(self._inner.pixels, fg)
            self._apply(self._inner.like(out))

    def autoThreshold(self) -> None:
        """`autoThreshold()`, ImageProcessor.java:2574-2582 — `threshold(ijIsoData(hist))`."""
        hist = _ij1_stats.get_histogram(self._inner, rect=self._roi).tolist()
        level = _ij1_at.ij_iso_data(hist)
        self._apply(_ij1_iproc.threshold(self._inner, level))

    def getAutoThreshold(self, histogram=None) -> int:
        """`getAutoThreshold()`/`getAutoThreshold(int[])`, :2561-2571 — `ijIsoData`."""
        if histogram is None:
            histogram = _ij1_stats.get_histogram(self._inner, rect=self._roi)
        return int(_ij1_at.ij_iso_data(list(histogram)))

    def threshold(self, level) -> None:
        """`threshold(int)` — 0 at or below `level`, 255 above, ByteProcessor.java:842."""
        self._apply(_ij1_iproc.threshold(self._inner, int(level)))

    # ------------------------------------------------------ drawing and value
    def setValue(self, value) -> None:
        """`setValue(double)` — the fill value, uncoloured."""
        self._value = float(value)

    def setColor(self, color) -> None:
        """`setColor(Color)`/`setColor(int)` — the colour as this plane's own value."""
        if isinstance(color, (int, float)) and not isinstance(color, bool):
            self._value = float(color)
            return
        self._value = float(_ij1_iproc.color_value(self._inner, coerce_color(color)))

    def setBackgroundValue(self, value) -> None:
        """`setBackgroundValue(double)`, ImageProcessor.java:2966 — ByteProcessor only."""
        self._bg_value = float(value)
        _ij1_iproc.set_background_value(self._inner, float(value))

    def getBackgroundValue(self) -> float:
        return float(_ij1_iproc.background_value(self._inner, self._bg_value))

    def setBackgroundColor(self, color: Any) -> None:
        val = float(_ij1_iproc.set_background_color(self._inner, coerce_color(color)))
        self._bg_value = val

    def getForegroundValue(self) -> float:
        return float(_ij1_iproc.foreground_value(self._inner))

    def moveTo(self, x: int, y: int) -> None:
        self._cursor_x = int(x)
        self._cursor_y = int(y)

    def lineTo(self, x: int, y: int) -> None:
        nx, ny = int(x), int(y)
        self.drawLine(self._cursor_x, self._cursor_y, nx, ny)
        self._cursor_x = nx
        self._cursor_y = ny

    def drawPolygon(self, p: Any) -> None:
        """``drawPolygon(Polygon)`` — stroke polygon outline."""
        xs = p.xpoints[: p.npoints] if hasattr(p, "xpoints") else p[0]
        ys = p.ypoints[: p.npoints] if hasattr(p, "ypoints") else p[1]
        self._apply(_ij1_iproc.draw_polygon(self._inner, xs, ys, self._current_value(), self._line_width))

    def fillPolygon(self, p: Any) -> None:
        """``fillPolygon(Polygon)`` — fill polygon interior."""
        xs = p.xpoints[: p.npoints] if hasattr(p, "xpoints") else p[0]
        ys = p.ypoints[: p.npoints] if hasattr(p, "ypoints") else p[1]
        self._apply(_ij1_iproc.fill_polygon(self._inner, xs, ys, self._current_value()))

    def setAntialiasedText(self, antialiasedText: bool) -> None:
        self._antialiased_text = bool(antialiasedText)

    def setJustification(self, justification: int) -> None:
        self._justification = int(justification)

    def setFont(self, font: Any) -> None:
        if isinstance(font, tuple) and len(font) >= 3:
            self._font_style = str(font[1])
            self._font_size = int(font[2])
        elif hasattr(font, "size"):
            self._font_size = int(font.size)
            if hasattr(font, "style"):
                self._font_style = str(font.style)

    def getStringWidth(self, s: str) -> int:
        return int(
            _ij1_iproc.get_string_width(
                self._inner,
                str(s),
                self._font_size,
                self._font_style,
                antialiased=self._antialiased_text,
            )
        )

    def fill(self, roi=None) -> None:
        """`fill()` (`:1718-1720`) and `fill(ImageProcessor mask)`/`fill(Roi)`."""
        value = self._current_value()
        if roi is None:
            self._apply(_ij1_iproc.fill(self._inner, self._fill_rect(), value, self._mask))
            return
        inner = unwrap(roi)
        if isinstance(inner, _ij1_roi.Roi):
            rect = _rect_of(inner)
            mask = _ij1_iproc.roi_mask(self._inner, inner)
        else:
            rect = self._fill_rect()
            mask = np.asarray(inner)
        self._apply(_ij1_iproc.fill(self._inner, rect, value, mask))

    def fillOutside(self, roi) -> None:
        """`fillOutside(Roi)`, ImageProcessor.java:1740-1747."""
        self._apply(_ij1_iproc.fill_outside(self._inner, unwrap(roi), self._current_value()))

    def fillRect(self, x, y, width, height) -> None:
        """`fillRect(int,int,int,int)`, ImageProcessor.java:1728-1730."""
        self._apply(_ij1_iproc.fill_rect(self._inner, int(x), int(y), int(width), int(height),
                                         self._current_value()))

    def draw(self, roi) -> None:
        """`draw(Roi)`, ImageProcessor.java:1753-1757 — the selection's own outline."""
        inner = unwrap(roi)
        value = self._current_value()
        if inner.type == _ij1_roi.LINE:                      # Line.java:498-501
            self._apply(_ij1_iproc.draw_line(self._inner, int(inner.x1), int(inner.y1),
                                             int(inner.x2), int(inner.y2), value,
                                             self._line_width))
            return
        xs, ys = inner.polygon()
        if inner.is_area():                                  # PolygonRoi.java:308-336
            self._apply(_ij1_iproc.draw_polygon(self._inner, xs, ys, value, self._line_width))
        else:
            self._apply(_ij1_iproc.draw_polyline(self._inner, xs, ys, value, self._line_width))

    def drawLine(self, x1, y1, x2, y2) -> None:
        """`drawLine(int,int,int,int)`, ImageProcessor.java:1273-1276."""
        self._apply(_ij1_iproc.draw_line(self._inner, int(x1), int(y1), int(x2), int(y2),
                                         self._current_value(), self._line_width))

    def drawRect(self, x, y, width, height) -> None:
        """`drawRect(int,int,int,int)`, ImageProcessor.java:1304-1319."""
        self._apply(_ij1_iproc.draw_rect(self._inner, int(x), int(y), int(width), int(height),
                                         self._current_value(), self._line_width))

    def drawOval(self, x, y, width, height) -> None:
        """`drawOval(int,int,int,int)`, ImageProcessor.java:1334-1337."""
        self._apply(_ij1_iproc.draw_oval(self._inner, int(x), int(y), int(width), int(height),
                                         self._current_value(), self._line_width))

    def fillOval(self, x, y, width, height) -> None:
        """`fillOval(int,int,int,int)`, ImageProcessor.java:1340-1343."""
        self._apply(_ij1_iproc.fill_oval(self._inner, int(x), int(y), int(width), int(height),
                                         self._current_value()))

    def drawDot(self, x, y) -> None:
        """`drawDot(int,int)`, ImageProcessor.java:1377-1383."""
        self._apply(_ij1_iproc.draw_dot(self._inner, int(x), int(y), self._current_value(),
                                        self._line_width))

    def drawString(self, s, x=None, y=None, size: int = 12, style: str = "PLAIN") -> None:
        """`drawString(String,int,int)`, ImageProcessor.java:1425-1435.

        ij1 reads the font off the processor; PyFiji has no font *field* (ADR 0007), so
        `size` and `style` are named arguments defaulting to ij1's own 12-point plain
        `SansSerif` (`ImageProcessor.java:2706-2711`).
        """
        if x is None or y is None:
            raise TypeError("drawString(s, x, y) needs both coordinates")
        plane, _advance = _ij1_iproc.draw_string(self._inner, str(s), int(x), int(y), size,
                                                 style, color=self._drawing_rgb())
        self._apply(plane)

    def _drawing_rgb(self):
        """The drawing colour as an RGB triple — `setColor`'s value read back."""
        if self._inner.image_type == _ij1_imp.COLOR_RGB and self._value is not None:
            packed = int(self._value)
            return ((packed >> 16) & 0xFF, (packed >> 8) & 0xFF, packed & 0xFF)
        value = int(self._current_value())
        return (value, value, value)

    # ------------------------------------------------- geometry and conversion
    def crop(self):
        """`crop()`, ImageProcessor.java:844-882's rectangle — a **new** processor."""
        return wrap_processor(_ij1_iproc.crop(self._inner, self._roi))

    def duplicate(self):
        """`duplicate()` — the whole plane, pixels copied."""
        plane = self._inner.like(self._inner.pixels.copy())
        return wrap_processor(plane)

    def resize(self, dstWidth, dstHeight=None):
        """`resize(int)`/`resize(int,int)` — aspect preserved when height is omitted."""
        if dstHeight is None:                                # ImageProcessor.java:2314-2320
            dstHeight = round(dstWidth * self._inner.height / self._inner.width)
        plane = _ij1_iproc.resize(self._inner, int(dstWidth), int(dstHeight), self._roi,
                                  self._interpolation)
        return wrap_processor(plane)

    def scale(self, xScale, yScale) -> None:
        """`scale(double,double)` — in place, over the roi rectangle."""
        self._apply(_ij1_iproc.scale(self._inner, float(xScale), float(yScale), self._roi,
                                     self._interpolation))

    def rotate(self, angle) -> None:
        """`rotate(double)` — clockwise degrees, in place."""
        self._apply(_ij1_iproc.rotate(self._inner, float(angle), self._roi,
                                      self._interpolation))

    def translate(self, xOffset, yOffset) -> None:
        """`translate(double,double)`, ImageProcessor.java:2455-."""
        self._apply(_ij1_iproc.translate(self._inner, float(xOffset), float(yOffset),
                                         self._roi, self._interpolation))

    def flipHorizontal(self) -> None:
        self._apply(_ij1_iproc.flip_horizontal(self._inner, self._roi))

    def flipVertical(self) -> None:
        self._apply(_ij1_iproc.flip_vertical(self._inner, self._roi))

    def rotateLeft(self):
        """`rotateLeft()` — a **new**, transposed processor."""
        return wrap_processor(_ij1_iproc.rotate_left(self._inner))

    def rotateRight(self):
        """`rotateRight()` — a **new**, transposed processor."""
        return wrap_processor(_ij1_iproc.rotate_right(self._inner))

    def insert(self, ip, xloc, yloc) -> None:
        """`insert(ImageProcessor,int,int)`, :1703-1705 — `copyBits(.., COPY)`."""
        self._apply(_ij1_iproc.insert(self._inner, unwrap(ip), int(xloc), int(yloc)))

    def copyBits(self, ip, xloc, yloc, mode) -> None:
        """`copyBits(ImageProcessor,int,int,int)` — the blitter, four overrides in one."""
        self._apply(_ij1_iproc.copy_bits(self._inner, unwrap(ip), int(xloc), int(yloc),
                                         int(mode)))

    def convertToByte(self, doScaling: bool = True):
        """`convertToByte(boolean)`, ImageProcessor.java:2480-2502 — scaling is a choice."""
        return wrap_processor(_ij1_iproc.convert_to_byte(self._inner, bool(doScaling)))

    def convertToShort(self, doScaling: bool = True):
        """`convertToShort(boolean)` — as above, into 16 bits."""
        return wrap_processor(_ij1_iproc.convert_to_short(self._inner, bool(doScaling)))

    def convertToFloat(self):
        """`convertToFloat()` — `doScaling` is hard-coded **false** and the range is unset."""
        return wrap_processor(_ij1_iproc.convert_to_float(self._inner))

    def convertToRGB(self):
        """`convertToRGB()` — `doScaling` is hard-coded **true**, through the drawn image."""
        return wrap_processor(_ij1_iproc.convert_to_rgb(self._inner))

    def createProcessor(self, width: int, height: int):
        """``createProcessor(int,int)`` — allocate a blank processor of the same type."""
        cls = _PROCESSOR_FOR.get(self._inner.image_type, ByteProcessor)
        return cls(int(width), int(height))

    def convertToByteProcessor(self, scale: bool = True):
        """``convertToByteProcessor(boolean)`` — duplicate or convert to ``ByteProcessor``."""
        if self._inner.image_type in (_ij1_imp.GRAY8, _ij1_imp.COLOR_256):
            return self.duplicate()
        return self.convertToByte(scale)

    def convertToShortProcessor(self, scale: bool = True):
        """``convertToShortProcessor(boolean)`` — duplicate or convert to ``ShortProcessor``."""
        if self._inner.image_type == _ij1_imp.GRAY16:
            return self.duplicate()
        return self.convertToShort(scale)

    def convertToColorProcessor(self):
        """``convertToColorProcessor()`` — duplicate or convert to ``ColorProcessor``."""
        if self._inner.image_type == _ij1_imp.COLOR_RGB:
            return self.duplicate()
        return self.convertToRGB()

    def convertToFloatProcessor(self):
        """`convertToFloatProcessor()`, `:2546-2552` — duplicate-or-convert."""
        return wrap_processor(_ij1_iproc.convert_to_float_processor(self._inner))

    def isBinary(self) -> bool:
        """`isBinary()` — 8-bit with only 0 and 255 present."""
        return bool(_ij1_iproc.is_binary(self._inner))

    def isInvertedLut(self) -> bool:
        return self._invertedLut()

    # --------------------------------------------------------- measurements
    def getStatistics(self):
        """`getStatistics()` — `ImageStatistics.getStatistics(this, ALL_STATS, null)`."""
        return ImageStatistics.getStatistics(self, _ij1_measurements.ALL_STATS, None)

    def getStats(self):
        """Alias for ``getStatistics()``."""
        return self.getStatistics()

    def getHistogram(self) -> np.ndarray:
        """`getHistogram()` — 256 bins for 8-bit/RGB, 65536 for 16-bit."""
        return _ij1_stats.get_histogram(self._inner, rect=self._roi, mask=self._mask)


# ---------------------------------------------------------------------------
# The four subclasses — one `image_type` apiece, and ij1's constructors.
# ---------------------------------------------------------------------------

class ByteProcessor(ImageProcessor):
    """`ByteProcessor(int,int)`/`ByteProcessor(int,int,byte[])`, ByteProcessor.java:38-60."""

    _IMAGE_TYPE = _ij1_imp.GRAY8

    def __init__(self, width, height=None, pixels=None, imp=None, slice_index=None) -> None:
        if isinstance(width, _ij1_iproc.Plane):
            ImageProcessor.__init__(self, width, imp, slice_index)
            return
        arr = _coerce_pixels(width, height, pixels, _ij1_imp.DTYPE[self._IMAGE_TYPE])
        ImageProcessor.__init__(self, _ij1_iproc.Plane(arr, self._IMAGE_TYPE), imp,
                                slice_index)


class ShortProcessor(ImageProcessor):
    """`ShortProcessor(int,int)`/`(int,int,short[],ColorModel)`, ShortProcessor.java:30-56."""

    _IMAGE_TYPE = _ij1_imp.GRAY16

    def __init__(self, width, height=None, pixels=None, imp=None, slice_index=None) -> None:
        if isinstance(width, _ij1_iproc.Plane):
            ImageProcessor.__init__(self, width, imp, slice_index)
            return
        arr = _coerce_pixels(width, height, pixels, _ij1_imp.DTYPE[self._IMAGE_TYPE])
        ImageProcessor.__init__(self, _ij1_iproc.Plane(arr, self._IMAGE_TYPE), imp,
                                slice_index)


class FloatProcessor(ImageProcessor):
    """`FloatProcessor(int,int)`/`(int,int,float[])`/`(float[][])`, FloatProcessor.java:32-96."""

    _IMAGE_TYPE = _ij1_imp.GRAY32

    def __init__(self, width, height=None, pixels=None, imp=None, slice_index=None) -> None:
        if isinstance(width, _ij1_iproc.Plane):
            ImageProcessor.__init__(self, width, imp, slice_index)
            return
        if height is None:                                   # `FloatProcessor(float[][])`
            arr = np.asarray(width, dtype=np.float32)
            if arr.ndim != 2:
                raise ValueError("FloatProcessor(array) takes a 2-D array")
            height, width = arr.shape
        else:
            arr = _coerce_pixels(width, height, pixels, _ij1_imp.DTYPE[self._IMAGE_TYPE])
        ImageProcessor.__init__(self, _ij1_iproc.Plane(arr, self._IMAGE_TYPE), imp,
                                slice_index)


class ColorProcessor(ImageProcessor):
    """`ColorProcessor(int,int)`/`ColorProcessor(int,int,int[])`, ColorProcessor.java:30-60.

    Accepts packed `0xAARRGGBB` ints and, as a PyFiji convenience, an `(H, W, 3)` uint8
    RGB array — which `color_processor.pack_rgb` is the packing for.
    """

    _IMAGE_TYPE = _ij1_imp.COLOR_RGB

    def __init__(self, width, height=None, pixels=None, imp=None, slice_index=None) -> None:
        if isinstance(width, _ij1_iproc.Plane):
            ImageProcessor.__init__(self, width, imp, slice_index)
            return
        arr = None
        if pixels is not None:
            candidate = np.asarray(pixels)
            if candidate.ndim == 3 and candidate.shape[2] == 3:
                arr = np.asarray(_ij1_cp.pack_rgb(candidate), dtype=np.uint32)
                arr = arr.reshape(int(height), int(width))
        if arr is None:
            arr = _coerce_pixels(width, height, pixels, _ij1_imp.DTYPE[self._IMAGE_TYPE])
        ImageProcessor.__init__(self, _ij1_iproc.Plane(arr, self._IMAGE_TYPE), imp,
                                slice_index)

    def setRGB(self, r, g, b) -> None:
        """`setRGB(byte[],byte[],byte[])`, ColorProcessor.java:171-178."""
        packed = np.asarray(_ij1_cp.set_rgb(r, g, b), dtype=np.uint32)
        self._apply(self._inner.like(packed.reshape(self._inner.pixels.shape)))

    def getRGB(self):
        """`getRGB(byte[],byte[],byte[])` — the three channels, as 2-D arrays."""
        return _ij1_cp.get_rgb(self._inner)

    def getChannel(self, channel, bp=None):
        """`getChannel(int)`/`getChannel(int,ByteProcessor)`, ColorProcessor.java:214-228."""
        pixels = _ij1_cp.get_channel(self._inner, int(channel))
        if bp is None:
            return ByteProcessor(self._inner.width, self._inner.height, pixels)
        bp.setPixels(pixels)
        return bp

    def setChannel(self, channel, bp) -> None:
        """`setChannel(int,ByteProcessor)`, ColorProcessor.java:231-240."""
        pixels = bp.toNumpy() if isinstance(bp, ImageProcessor) else np.asarray(bp)
        packed = np.asarray(_ij1_cp.set_channel(self._inner.pixels, int(channel), pixels),
                            dtype=np.uint32)
        self._apply(self._inner.like(packed.reshape(self._inner.pixels.shape)))

    def getPixel(self, x, y=None, iArray: Any = None):
        """``getPixel(int,int)`` or ``getPixel(int,int,int[])`` returning ``[r, g, b]``."""
        if iArray is not None:
            xi, yi = int(x), int(y)
            if not self._inside(xi, yi):
                r = g = b = 0
            else:
                packed = int(self._inner.pixels[yi, xi])
                r = (packed >> 16) & 0xFF
                g = (packed >> 8) & 0xFF
                b = packed & 0xFF
            iArray[0] = r
            iArray[1] = g
            iArray[2] = b
            return iArray
        return super().getPixel(x, y)

    def putPixel(self, x, y, value) -> None:
        """``putPixel(int,int,int)`` or ``putPixel(int,int,int[])`` for RGB triples."""
        if isinstance(value, (list, tuple, np.ndarray)) and len(value) == 3:
            r, g, b = int(value[0]) & 0xFF, int(value[1]) & 0xFF, int(value[2]) & 0xFF
            packed = (0xFF << 24) | (r << 16) | (g << 8) | b
            super().putPixel(x, y, packed)
            return
        super().putPixel(x, y, value)

    def getBrightness(self):
        """`getBrightness()`, ColorProcessor.java:1234-1241 — a `FloatProcessor`."""
        return wrap_processor(_ij1_cp.get_brightness(self._inner))

    def getHSB(self):
        """``getHSB(byte[],byte[],byte[])`` — return ``(H, S, B)`` uint8 planes."""
        return _ij1_cp.get_hsb(self._inner)

    def isGrayscale(self) -> bool:
        """``isGrayscale()`` — true when every pixel has R == G == B."""
        return bool(_ij1_cp.is_grayscale(self._inner.pixels))


_PROCESSOR_FOR = {
    _ij1_imp.GRAY8: ByteProcessor,
    _ij1_imp.COLOR_256: ByteProcessor,
    _ij1_imp.GRAY16: ShortProcessor,
    _ij1_imp.GRAY32: FloatProcessor,
    _ij1_imp.COLOR_RGB: ColorProcessor,
}


def wrap_processor(plane, imp=None, slice_index=None):
    """Wrap a ``pyfiji.ij1.image_processor.Plane`` as the matching processor subclass.

    ``imp``/``slice_index`` record which image the plane came from, so
    ``ImagePlus.getProcessor()`` and ``ImageStack.getProcessor(n)`` can hand back a
    processor whose edits land on that slice. ``None`` in, ``None`` out.
    """
    if plane is None:
        return None
    if isinstance(plane, ImageProcessor):
        return plane
    cls = _PROCESSOR_FOR.get(plane.image_type, ImageProcessor)
    return cls(plane, imp=imp, slice_index=slice_index)


class Blitter:
    """`ij.process.Blitter`'s fifteen transfer modes, Blitter.java:8-50."""

    COPY = _ij1_blitter.COPY                                  # Blitter.java:8
    COPY_INVERTED = _ij1_blitter.COPY_INVERTED                # :11
    COPY_TRANSPARENT = _ij1_blitter.COPY_TRANSPARENT          # :14
    ADD = _ij1_blitter.ADD                                    # :17
    SUBTRACT = _ij1_blitter.SUBTRACT                          # :20
    MULTIPLY = _ij1_blitter.MULTIPLY                          # :23
    DIVIDE = _ij1_blitter.DIVIDE                              # :26
    AVERAGE = _ij1_blitter.AVERAGE                            # :29
    DIFFERENCE = _ij1_blitter.DIFFERENCE                      # :32
    AND = _ij1_blitter.AND                                    # :35
    OR = _ij1_blitter.OR                                      # :38
    XOR = _ij1_blitter.XOR                                    # :41
    MIN = _ij1_blitter.MIN                                    # :44
    MAX = _ij1_blitter.MAX                                    # :47
    COPY_ZERO_TRANSPARENT = _ij1_blitter.COPY_ZERO_TRANSPARENT  # :50


class ImageStatistics(_WrappedStatistics):
    """``ij._wrap.ImageStatistics`` plus ij1's measurement words and its static factory.

    Subclassed rather than extended in place: `src/ij/_wrap.py` is a sibling brief's file
    and the constants belong to `ij.process.ImageStatistics` in ij1 anyway.
    """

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
    ALL_STATS = _ij1_measurements.ALL_STATS

    @staticmethod
    def getStatistics(ip, mOptions=_ij1_measurements.MIN_MAX, cal=None):
        """`ImageStatistics.getStatistics(ImageProcessor,int,Calibration)`, `:92-104`.

        The four-way dispatch on the pixel array's type is `image_statistics`' own; what
        this adds is the processor's roi, mask and threshold band, which ij1 reads off the
        processor and Layer A takes as arguments.
        """
        rect = mask = threshold = None
        if isinstance(ip, ImageProcessor):
            rect = ip._roi
            mask = ip._mask
            threshold = ip._threshold_pair()
        plane = unwrap(ip)
        inner = _ij1_stats.get_statistics(plane, int(mOptions), unwrap(cal), rect=rect,
                                          mask=mask, threshold=threshold)
        return ImageStatistics._from_inner(inner)


class StackStatistics(ImageStatistics):
    """`StackStatistics(ImagePlus)` and `(ImagePlus,int,double,double)`, `:13-28`."""

    def __init__(self, imp, nBins: int = 256, histMin: float = 0.0,
                 histMax: float = 0.0) -> None:
        inner_imp = unwrap(imp)
        if nBins == 256 and histMin == 0.0 and histMax == 0.0:
            # ij1's one-argument constructor, which is the `nBins==256 && xMin==0 &&
            # xMax==0` arm `sum16BitHistograms` is reached through.
            inner = _ij1_stats.stack_statistics(inner_imp)
        else:
            inner = _ij1_stats.stack_statistics(inner_imp, int(nBins), float(histMin),
                                                float(histMax))
        _Wrapper.__init__(self, inner)


class AutoThresholder:
    """`ij.process.AutoThresholder` — seventeen methods over a 256-bin histogram."""

    #: `AutoThresholder.getMethods()`, in ij1's own order.
    METHODS = tuple(_ij1_at.get_methods())

    @staticmethod
    def getMethods():
        """`public static String[] getMethods()` — a fresh list, as ij1 hands out an array."""
        return list(_ij1_at.get_methods())

    @staticmethod
    def getThreshold(method, histogram):
        """`getThreshold(Method,int[])`/`getThreshold(String,int[])` — the bin index."""
        if isinstance(method, (int, np.integer)) and not isinstance(method, bool):
            method = AutoThresholder.METHODS[int(method)]
        return int(_ij1_at.get_threshold(str(method), list(histogram)))


class LUT(_Wrapper):
    """`ij.process.LUT(byte[],byte[],byte[])`, LUT.java:15-17 — a 256-entry palette."""

    def __init__(self, reds, greens=None, blues=None) -> None:
        if isinstance(reds, _ij1_lut.Lut):
            _Wrapper.__init__(self, reds)
            return

        def _channel(ch) -> np.ndarray:
            if isinstance(ch, (bytes, bytearray, memoryview)):
                return np.frombuffer(ch, dtype=np.uint8).copy()
            return np.asarray(ch, dtype=np.uint8).reshape(-1)

        palette = np.stack([_channel(reds), _channel(greens), _channel(blues)], axis=1)
        _Wrapper.__init__(self, _ij1_lut.Lut(palette))

    @staticmethod
    def createLutFromColor(color):
        """`createLutFromColor(Color)`, LUT.java:83-98 — black to `color` in 256 steps.

            double rIncr = ((double)red)/255d;
            for (int i=0; i<256; ++i) rLut[i] = (byte)(i*rIncr);

        The cast truncates toward zero, so entry 255 is the colour itself and entry 254 is
        one step short of it.
        """
        r, g, b = coerce_color(color)
        steps = np.arange(_ij1_lut.SIZE, dtype=np.float64)
        ramp = [np.asarray(steps * (float(c) / 255.0), dtype=np.uint8) for c in (r, g, b)]
        return LUT(ramp[0], ramp[1], ramp[2])

    def getMapSize(self) -> int:
        """`getMapSize()` — 1..256, because ij1's second constructor allows short maps."""
        return len(self._inner.palette)

    def getRed(self, index) -> int:
        return int(self._inner.palette[int(index), 0])

    def getGreen(self, index) -> int:
        return int(self._inner.palette[int(index), 1])

    def getBlue(self, index) -> int:
        return int(self._inner.palette[int(index), 2])

    def getRGB(self, index) -> int:
        """The entry as an opaque `0xFFRRGGBB` int, which is `Color.getRGB()`'s packing."""
        i = int(index)
        return (0xFF << 24) | (self.getRed(i) << 16) | (self.getGreen(i) << 8) | self.getBlue(i)

    def getBytes(self):
        """`getBytes()`, LUT.java:53-61 — 768 bytes, **channel by channel**, or `None`.

            if (size!=256) return null;
            for (int i=0; i<256; i++) bytes[i] = (byte)getRed(i);
            for (int i=0; i<256; i++) bytes[256+i] = (byte)getGreen(i);
            for (int i=0; i<256; i++) bytes[512+i] = (byte)getBlue(i);
        """
        if self.getMapSize() != _ij1_lut.SIZE:               # :55
            return None
        return np.concatenate([self._inner.palette[:, 0],
                               self._inner.palette[:, 1],
                               self._inner.palette[:, 2]])

    def isInvertedLut(self) -> bool:
        """`ImageProcessor.isInvertedLut`, ImageProcessor.java:299-319."""
        return self._inner.is_inverted()

    def isGrayscale(self) -> bool:
        """`LookUpTable.isGrayscale`, LookUpTable.java:67-75."""
        return self._inner.is_grayscale()


class FloodFiller(_Wrapper):
    """`ij.process.FloodFiller(ImageProcessor)`, FloodFiller.java:21-24.

    ij1's `FloodFiller` holds the processor and reads its fill colour at each call;
    `pyfiji.ij1.flood_filler.FloodFiller` holds the pixels and takes the colour as an
    argument, so this wrapper is where the processor's `setValue`/`setColor` is read.
    """

    def __init__(self, ip) -> None:
        self._ip = ip
        _Wrapper.__init__(self, _ij1_ff.FloodFiller(ip.toNumpy()))

    def _color(self) -> float:
        value = self._ip._current_value()
        if self._ip.getPlane().image_type == _ij1_imp.GRAY32:
            # `put_pixel` restores a float from its bits (FloatProcessor.java:383-386).
            return _float_to_int_bits(value)
        return value

    def fill(self, x, y) -> bool:
        """`fill(int,int)`, FloodFiller.java:28-64 — 4-connected."""
        return bool(self._inner.fill(int(x), int(y), self._color()))

    def fill8(self, x, y) -> bool:
        """`fill8(int,int)`, FloodFiller.java:68-131 — 8-connected."""
        return bool(self._inner.fill8(int(x), int(y), self._color()))


class ImageConverter(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.image_converter.ImageConverter``."""

    def __init__(self, imp: Any) -> None:
        _Wrapper.__init__(self, _ij1_ic.ImageConverter(unwrap(imp)))

    @staticmethod
    def setDoScaling(b: bool) -> None:
        _ij1_ic.set_do_scaling(bool(b))

    @staticmethod
    def getDoScaling() -> bool:
        return bool(_ij1_ic.get_do_scaling())

    def convertToGray8(self) -> None:
        self._inner.convert_to_gray8()

    def convertToGray16(self) -> None:
        self._inner.convert_to_gray16()

    def convertToGray32(self) -> None:
        self._inner.convert_to_gray32()

    def convertToRGB(self) -> None:
        self._inner.convert_to_rgb()

    def convertToRGBStack(self) -> None:
        self._inner.convert_to_rgb_stack()

    def convertToHSB(self) -> None:
        self._inner.convert_to_hsb()

    def convertToHSB32(self) -> None:
        self._inner.convert_to_hsb32()

    def convertToLab(self) -> None:
        self._inner.convert_to_lab()

    def convertRGBStackToRGB(self) -> None:
        self._inner.convert_rgb_stack_to_rgb()

    def convertHSBToRGB(self) -> None:
        self._inner.convert_hsb_to_rgb()

    def convertHSB32ToRGB(self) -> None:
        self._inner.convert_hsb32_to_rgb()

    def convertLabToRGB(self) -> None:
        self._inner.convert_lab_to_rgb()

    def convertRGBtoIndexedColor(self, nColors: int) -> None:
        self._inner.convert_rgb_to_indexed_color(int(nColors))


class StackConverter(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.stack_converter.StackConverter``."""

    def __init__(self, imp: Any) -> None:
        _Wrapper.__init__(self, _ij1_sc.StackConverter(unwrap(imp)))

    def convertToGray8(self) -> None:
        self._inner.convert_to_gray8()

    def convertToGray16(self) -> None:
        self._inner.convert_to_gray16()

    def convertToGray32(self) -> None:
        self._inner.convert_to_gray32()

    def convertToRGB(self) -> None:
        self._inner.convert_to_rgb()

    def convertRGBToGray8(self) -> None:
        self._inner.convert_rgb_to_gray8()

    def convertToRGBHyperstack(self) -> None:
        self._inner.convert_to_rgb_hyperstack()

    def convertToHSBHyperstack(self) -> None:
        self._inner.convert_to_hsb_hyperstack()

    def convertToHSB32Hyperstack(self) -> None:
        self._inner.convert_to_hsb32_hyperstack()

    def convertToLabHyperstack(self) -> None:
        self._inner.convert_to_lab_hyperstack()

    def convertToIndexedColor(self, nColors: int) -> None:
        self._inner.convert_to_indexed_color(int(nColors))


class StackProcessor(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.stack_processor.StackProcessor``."""

    def __init__(self, stack: Any, ip: Any = None) -> None:
        _Wrapper.__init__(self, _ij1_sp.StackProcessor(unwrap(stack), unwrap(ip)))

    def crop(self, x: int, y: int, width: int, height: int):
        return wrap_stack(self._inner.crop(int(x), int(y), int(width), int(height)))

    def resize(
        self,
        newWidth: int,
        newHeight: int,
        averageWhenDownsizing: bool = False,
    ):
        return wrap_stack(
            self._inner.resize(int(newWidth), int(newHeight), bool(averageWhenDownsizing))
        )

    def scale(self, xScale: float, yScale: float, fillValue: float = 0.0):
        return wrap_stack(self._inner.scale(float(xScale), float(yScale), float(fillValue)))

    def rotateLeft(self):
        return wrap_stack(self._inner.rotate_left())

    def rotateRight(self):
        return wrap_stack(self._inner.rotate_right())

    def rotate90Degrees(self, clockwise: bool):
        return wrap_stack(self._inner.rotate_90_degrees(bool(clockwise)))

    def applyTable(self, table: Any) -> None:
        self._inner.apply_table(table)

    def filter3D(
        self,
        out: Any,
        radx: float,
        rady: float,
        radz: float,
        zmin: int,
        zmax: int,
        which: int,
    ) -> None:
        self._inner.filter3D(unwrap(out), radx, rady, radz, int(zmin), int(zmax), int(which))
