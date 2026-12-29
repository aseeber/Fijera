"""NOT A TRANSCRIPTION — Top-level Fiji-style camelCase compatibility package.

Exposes ``IJ``, ``ImagePlus``, ``ImageStack``, ``VirtualStack``, ``CompositeImage``,
``Prefs``, and ``WindowManager``, delegating directly to ``pyfiji.ij1.*`` without copying
ImageJ logic or adding camelCase methods onto ``pyfiji.ij1`` classes.
"""
from __future__ import annotations

import os
from typing import Any

import numpy as np

from ij._wrap import (
    _Wrapper,
    unwrap,
    wrap_calibration,
    wrap_imp,
    wrap_overlay,
    wrap_roi,
    wrap_stack,
    wrap_statistics,
)
from ij.process import wrap_processor as _ij_wrap_processor
from pyfiji.ij1 import (
    composite_image as _ij1_composite,
    ij as _ij1_ij_mod,
    image_plus as _ij1_ip,
    image_processor as _ij1_iproc,
    image_stack as _ij1_stack,
    interpreter as _ij1_interp,
    lut as _ij1_lut,
    macro as _ij1_macro,
    macro_runner as _ij1_macro_runner,
    opener as _ij1_opener,
    prefs as _ij1_prefs,
    roi as _ij1_roi,
    virtual_stack as _ij1_vstack,
    window_manager as _ij1_wm,
)

_SENTINEL = object()

_DISPLAY_MODES = {
    "red": _ij1_iproc.RED_LUT,
    "black": _ij1_iproc.BLACK_AND_WHITE_LUT,
    "over": _ij1_iproc.OVER_UNDER_LUT,
    "no": _ij1_iproc.NO_LUT_UPDATE,
}


def _wrap_processor(plane: Any, imp: Any = None, slice_index: int | None = None):
    """Wrap a ``pyfiji.ij1.image_processor.Plane`` in its ``ij.process`` camelCase facade."""
    if plane is None:
        return None
    proc = _ij_wrap_processor(plane)
    if imp is not None:
        proc._imp = imp
        inner_imp = unwrap(imp)
        if inner_imp is not None and inner_imp.is_threshold():
            proc._min_threshold = float(inner_imp.min_threshold)
            proc._max_threshold = float(inner_imp.max_threshold)
        else:
            proc._min_threshold = _ij1_ip.NO_THRESHOLD
            proc._max_threshold = _ij1_ip.NO_THRESHOLD
    if slice_index is not None:
        proc._slice_index = slice_index
    return proc


class ImageStack(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.image_stack.Stack``."""

    def __init__(self, *args: Any) -> None:
        if len(args) == 1 and isinstance(args[0], ImageStack):
            super().__init__(args[0]._inner)
            return
        if len(args) == 1 and isinstance(args[0], _ij1_stack.Stack):
            super().__init__(args[0])
            return
        if len(args) == 1 and isinstance(args[0], ImagePlus):
            super().__init__(_ij1_stack.stack_of(args[0]._inner))
            return
        if len(args) == 2:
            width, height = args
            super().__init__(_ij1_stack.Stack(int(width), int(height), None))
            return
        if len(args) == 3:
            width, height, size = args
            # ``new ImageStack(w,h,n)`` allocates ``n`` blank slices; ``image_stack.create``
            # is PyFiji's allocator and wants a bit depth, so an 8-bit stack stands in for
            # ij1's untyped ``null`` planes.
            super().__init__(
                _ij1_stack.create(int(width), int(height), int(size), 8)
                if int(size) > 0
                else _ij1_stack.Stack(int(width), int(height), None)
            )
            return
        raise TypeError(
            "ImageStack takes (width, height[, size]), an ij1 Stack, or an ij.ImagePlus; "
            f"got {len(args)} arguments"
        )

    def getWidth(self) -> int:
        return self._inner.width

    def getHeight(self) -> int:
        return self._inner.height

    def getSize(self) -> int:
        return self._inner.size()

    def size(self) -> int:
        return self._inner.size()

    def getBitDepth(self) -> int:
        return self._inner.bit_depth()

    def getPixels(self, n: int):
        return self._inner.get_pixels(n)

    def setPixels(self, pixels: Any, n: int) -> None:
        self._inner.set_pixels(pixels, n)

    def getProcessor(self, n: int):
        return _wrap_processor(self._inner.get_processor(n))

    def getSliceLabel(self, n: int) -> str | None:
        return self._inner.get_slice_label(n)

    def setSliceLabel(self, label: str | None, n: int) -> None:
        self._inner.set_slice_label(label, n)

    def getShortSliceLabel(self, n: int) -> str | None:
        return self._inner.get_short_slice_label(n)

    def getSliceLabels(self) -> list[str | None] | None:
        if self._inner.size() == 0:
            return None
        return list(self._inner.labels)

    def _adopt_type(self, pixels: np.ndarray) -> None:
        """ij1's ``addSlice(Object)`` derives ``getBitDepth()`` from the array it stored.

        ``image_stack.Stack`` refuses to guess, so the first raw array handed to a typeless
        stack fixes its type here instead.
        """
        if self._inner.image_type is not None:
            return
        for bit_depth, dtype in _ij1_stack.DTYPE.items():
            if pixels.dtype == dtype:
                self._inner.image_type = _ij1_stack.IMAGE_TYPE[bit_depth]
                return
        raise ValueError(f"ImageStack.addSlice: unsupported dtype {pixels.dtype}")

    def addSlice(self, *args: Any) -> None:
        if len(args) == 1:
            if isinstance(args[0], np.ndarray):
                self._adopt_type(args[0])
                self._inner.add_slice(args[0], None)
                return
            self._inner.add_slice_processor(unwrap(args[0]), None)
            return
        if len(args) in (2, 3):
            label, payload = args[0], args[1]
            if isinstance(label, str) or label is None:
                if isinstance(payload, np.ndarray):
                    self._adopt_type(payload)
                    self._inner.add_slice(payload, label)
                elif len(args) == 3:
                    self._inner.insert_slice_processor(
                        unwrap(payload), label, int(args[2]) + 1
                    )
                else:
                    self._inner.add_slice_processor(unwrap(payload), label)
                return
            raise TypeError("ImageStack.addSlice: first of two arguments must be a label")
        raise TypeError(f"ImageStack.addSlice takes 1, 2, or 3 arguments, got {len(args)}")

    def deleteSlice(self, n: int) -> None:
        self._inner.delete_slice(n)

    def deleteLastSlice(self) -> None:
        self._inner.delete_last_slice()

    def trim(self) -> None:
        self._inner.trim()

    def update(self, ip: Any) -> None:
        self._inner.update(unwrap(ip))

    def setOptions(self, options: str | None) -> None:
        self._inner.set_options(options)

    def duplicate(self) -> ImageStack:
        return wrap_stack(self._inner.duplicate())

    def crop(self, x: int, y: int, z: int, width: int, height: int, depth: int) -> ImageStack:
        inner = self._inner
        out = _ij1_stack.Stack(
            int(width),
            int(height),
            inner.image_type,
            [
                np.array(inner.slices[i][y : y + height, x : x + width], copy=True)
                for i in range(z, z + depth)
            ],
            inner.dmin,
            inner.dmax,
            inner.palette,
        )
        out.labels = list(inner.labels[z : z + depth])
        return wrap_stack(out)

    def isRGB(self) -> bool:
        return self._inner.is_rgb()

    def isHSB(self) -> bool:
        return self._inner.is_hsb()

    def isLab(self) -> bool:
        return self._inner.is_lab()

    def isVirtual(self) -> bool:
        return self._inner.is_virtual()

    def getVoxel(self, x: int, y: int, z: int) -> float:
        return self._inner.get_voxel(x, y, z)

    def setVoxel(self, x: int, y: int, z: int, value: float) -> None:
        self._inner.set_voxel(x, y, z, value)

    def __len__(self) -> int:
        return self._inner.size()


class VirtualStack(ImageStack):
    """camelCase facade over ``pyfiji.ij1.virtual_stack.VirtualStack``."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        if len(args) == 1 and isinstance(args[0], _ij1_vstack.VirtualStack):
            _Wrapper.__init__(self, args[0])
            return
        _Wrapper.__init__(self, _ij1_vstack.VirtualStack(*args, **kwargs))

    def getProcessor(self, n: int):
        return _wrap_processor(self._inner.get_processor(n))

    def getDirectory(self) -> str | None:
        return self._inner.get_directory()

    def getFileName(self, n: int) -> str | None:
        return self._inner.get_file_name(n)

    def setBitDepth(self, bit_depth: int) -> None:
        self._inner.set_bit_depth(bit_depth)

    def isVirtual(self) -> bool:
        return True

    def duplicate(self) -> ImageStack:
        raise NotImplementedError("ij.VirtualStack.duplicate: a virtual stack has no copy")

    def crop(self, x: int, y: int, z: int, width: int, height: int, depth: int):
        raise NotImplementedError("ij.VirtualStack.crop: a virtual stack has no crop")


class ImagePlus(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.image_plus.ImagePlus``."""

    GRAY8 = _ij1_ip.GRAY8
    GRAY16 = _ij1_ip.GRAY16
    GRAY32 = _ij1_ip.GRAY32
    COLOR_256 = _ij1_ip.COLOR_256
    COLOR_RGB = _ij1_ip.COLOR_RGB

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        if len(args) == 0 and not kwargs:
            arr = np.zeros((1, 1, 1, 1, 1), dtype=np.uint8)
            super().__init__(_ij1_ip.ImagePlus("Untitled", _ij1_ip.ArrayPlanes(arr), image_type=_ij1_ip.GRAY8))
            return
        if len(args) == 1 and not kwargs:
            arg = args[0]
            if isinstance(arg, _ij1_ip.ImagePlus):
                super().__init__(arg)
                return
            if isinstance(arg, ImagePlus):
                super().__init__(arg._inner)
                return
            if isinstance(arg, (str, os.PathLike)):
                super().__init__(_ij1_ip.ImagePlus.from_path_or_url(os.fspath(arg)))
                return
        if len(args) == 2:
            title, payload = args
            inner = unwrap(payload)
            if isinstance(inner, np.ndarray):
                super().__init__(_ij1_ip.ImagePlus.from_array(title, inner, **kwargs))
                return
            if isinstance(inner, _ij1_iproc.Plane):
                arr = inner.pixels.reshape(1, 1, 1, inner.height, inner.width)
                luts = [_ij1_lut.Lut(inner.palette)] if inner.palette is not None else None
                imp = _ij1_ip.ImagePlus(
                    title,
                    _ij1_ip.ArrayPlanes(arr),
                    image_type=inner.image_type,
                    luts=luts,
                    **kwargs,
                )
                if inner.dmin is not None and inner.dmax is not None:
                    imp.set_display_range(inner.dmin, inner.dmax)
                min_t = getattr(payload, "_min_threshold", _ij1_ip.NO_THRESHOLD)
                max_t = getattr(payload, "_max_threshold", _ij1_ip.NO_THRESHOLD)
                if min_t != _ij1_ip.NO_THRESHOLD:
                    imp.set_threshold(min_t, max_t, _ij1_iproc.NO_LUT_UPDATE)
                super().__init__(imp)
                if hasattr(payload, "_imp") and payload._imp is None:
                    payload._imp = self
                return
            if isinstance(inner, _ij1_stack.Stack):
                super().__init__(_ij1_stack.image_of(title, inner))
                return
            if isinstance(inner, _ij1_ip.PlaneSource):
                image_type = kwargs.pop("image_type", None)
                if image_type is None and isinstance(inner, _ij1_vstack.VirtualStack):
                    image_type = inner.image_type_tag
                imp = _ij1_ip.ImagePlus(title, inner, image_type=image_type, **kwargs)
                if isinstance(inner, _ij1_vstack.VirtualStack):
                    imp.set_has_stack()
                super().__init__(imp)
                return
        if len(args) >= 2:
            super().__init__(_ij1_ip.ImagePlus(*args, **kwargs))
            return
        raise TypeError(
            "ImagePlus takes (title, np.ndarray | ImageProcessor | ImageStack), "
            "(path_or_url), (Fijera ImagePlus), or (title, planes, ...)"
        )

    def __enter__(self) -> ImagePlus:
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()

    def __array__(self, dtype: Any = None, copy: bool | None = None) -> np.ndarray:
        from pyfiji import api

        planes = self._inner.planes
        is_array_planes = isinstance(planes, _ij1_ip.ArrayPlanes)
        if not is_array_planes:
            if copy is False:
                raise ValueError("Unable to avoid copy for virtual or non-array ImagePlus")
            arr = api.to_numpy(self._inner, copy=True)
            if dtype is not None:
                target_dtype = np.dtype(dtype)
                if target_dtype != arr.dtype:
                    return arr.astype(target_dtype)
            return arr

        arr = api.to_numpy(self._inner, copy=False)
        is_view = np.shares_memory(arr, planes.array)
        if dtype is not None:
            target_dtype = np.dtype(dtype)
            if target_dtype != arr.dtype:
                if copy is False:
                    raise ValueError(
                        f"Cannot convert ImagePlus array from {arr.dtype} to {target_dtype} with copy=False"
                    )
                return np.array(arr, dtype=target_dtype, copy=True)
        if copy is True:
            return np.array(arr, copy=True)
        if copy is False and not is_view:
            raise ValueError("Unable to avoid copy for non-contiguous ImagePlus planes")
        return arr

    @property
    def planes(self):
        return self._inner.planes

    def plane(self, c: int | None = None, z: int | None = None, t: int | None = None):
        return self._inner.plane(c=c, z=z, t=t)

    def getTitle(self) -> str:
        return self._inner.title

    def setTitle(self, title: str) -> None:
        self._inner.set_title(title)

    def getShortTitle(self) -> str:
        return self._inner.short_title()

    def getWidth(self) -> int:
        return self._inner.width

    def getHeight(self) -> int:
        return self._inner.height

    def getBitDepth(self) -> int:
        return self._inner.bit_depth()

    def getBytesPerPixel(self) -> int:
        return int(self._inner.bytes_per_pixel())

    def getType(self) -> int:
        return self._inner.image_type

    def getStackSize(self) -> int:
        return self._inner.stack_size()

    def getImageStackSize(self) -> int:
        return self._inner.image_stack_size()

    def getNChannels(self) -> int:
        return self._inner.n_channels

    def getNSlices(self) -> int:
        return self._inner.n_slices

    def getNFrames(self) -> int:
        return self._inner.n_frames

    def getDimensions(self) -> tuple[int, int, int, int, int]:
        return self._inner.dimensions()

    def setDimensions(self, nChannels: int, nSlices: int, nFrames: int) -> None:
        self._inner.set_dimensions(nChannels, nSlices, nFrames)

    def getCurrentSlice(self) -> int:
        return self._inner.current_slice

    def setSlice(self, n: int) -> None:
        self._inner.set_slice(n)

    def setPosition(self, *args: int) -> None:
        if len(args) == 1:
            pos = self._inner.position_from_index(args[0])
            self._inner.set_position(*pos)
        elif len(args) == 3:
            self._inner.set_position(*args)
        else:
            raise TypeError(f"ImagePlus.setPosition takes 1 or 3 arguments, got {len(args)}")

    def setPositionWithoutUpdate(self, c: int, z: int, t: int) -> None:
        self._inner.set_position(int(c), int(z), int(t))

    def getStackIndex(self, channel: int, slice_: int, frame: int) -> int:
        return int(self._inner.stack_index(int(channel), int(slice_), int(frame)))

    def getChannel(self) -> int:
        return self._inner.position[0]

    def getSlice(self) -> int:
        return self._inner.position[1]

    def getFrame(self) -> int:
        return self._inner.position[2]

    def getC(self) -> int:
        return int(self._inner.position[0])

    def getZ(self) -> int:
        return int(self._inner.position[1])

    def getT(self) -> int:
        return int(self._inner.position[2])

    def setC(self, channel: int) -> None:
        _, z, t = self._inner.position
        self._inner.set_position(int(channel), z, t)

    def setZ(self, slice_: int) -> None:
        c, _, t = self._inner.position
        self._inner.set_position(c, int(slice_), t)

    def setT(self, frame: int) -> None:
        c, z, _ = self._inner.position
        self._inner.set_position(c, z, int(frame))

    def getDisplayMode(self) -> int:
        mode = self._inner.display_mode
        if mode is not None:
            return int(mode)
        return int(_ij1_composite.GRAYSCALE)

    def setDisplayMode(self, mode: int | str) -> None:
        if isinstance(mode, str):
            mode_map = {
                "composite": _ij1_composite.COMPOSITE,
                "color": _ij1_composite.COLOR,
                "grayscale": _ij1_composite.GRAYSCALE,
                "gray": _ij1_composite.GRAYSCALE,
            }
            key = mode.strip().lower()
            if key not in mode_map:
                raise ValueError(f"Unknown display mode: {mode!r}")
            mode_int = mode_map[key]
        else:
            mode_int = int(mode)
        if self._inner.composite:
            _ij1_composite.set_mode(self._inner, mode_int)
        elif _ij1_composite.COMPOSITE <= mode_int <= _ij1_composite.GRAYSCALE:
            self._inner.display_mode = mode_int

    def getRoi(self):
        return wrap_roi(self._inner.roi)

    def setRoi(self, *args: Any) -> None:
        if len(args) == 1:
            self._inner.set_roi(unwrap(args[0]))
        elif len(args) == 2:
            self._inner.set_roi(unwrap(args[0]), args[1])
        elif len(args) == 4:
            self._inner.set_roi_rect(*args)
        else:
            raise TypeError(f"ImagePlus.setRoi takes 1, 2, or 4 arguments, got {len(args)}")

    def deleteRoi(self) -> None:
        self._inner.delete_roi()

    def killRoi(self) -> None:
        self._inner.delete_roi()

    def getOverlay(self):
        return wrap_overlay(self._inner.overlay)

    def setOverlay(self, overlay: Any) -> None:
        self._inner.set_overlay(unwrap(overlay))

    def getHideOverlay(self) -> bool:
        return bool(self._inner.get_hide_overlay())

    def setHideOverlay(self, b: bool) -> None:
        self._inner.set_hide_overlay(bool(b))

    def flatten(self) -> ImagePlus:
        return wrap_imp(self._inner.flatten())

    def duplicate(self) -> ImagePlus:
        return wrap_imp(self._inner.duplicate())

    def crop(self, options: str = "") -> ImagePlus:
        return wrap_imp(self._inner.crop(options) if options else self._inner.crop())

    def getRawStatistics(self):
        return wrap_statistics(self._inner.get_raw_statistics())

    def getCalibration(self):
        return wrap_calibration(self._inner.calibration)

    def setCalibration(self, cal: Any) -> None:
        self._inner.set_calibration(unwrap(cal))

    def getStatistics(
        self,
        m_options: int | None = None,
        n_bins: int = 256,
        hist_min: float = 0.0,
        hist_max: float = 0.0,
    ):
        return wrap_statistics(
            self._inner.get_statistics(
                m_options=m_options, n_bins=n_bins, hist_min=hist_min, hist_max=hist_max
            )
        )

    def isThreshold(self) -> bool:
        return self._inner.is_threshold()

    def getDisplayRangeMin(self) -> float:
        return self._inner.display_range()[0]

    def getDisplayRangeMax(self) -> float:
        return self._inner.display_range()[1]

    def setDisplayRange(self, lo: float, hi: float) -> None:
        self._inner.set_display_range(lo, hi)

    def resetDisplayRange(self) -> None:
        self._inner.reset_display_range()

    def show(self, status_message: str = "") -> None:
        if (
            _ij1_ip.show_listener is not None
            or _ij1_macro.is_batch_mode()
            or _ij1_ij_mod.IJ.is_macro()
        ):
            self._inner.show(status_message)
        else:
            _ij1_wm.WindowManager.set_current_image(self._inner)

    def close(self) -> None:
        self._inner.close()

    def hide(self) -> None:
        self._inner.hide()

    def flush(self) -> None:
        self._inner.flush()

    def getID(self) -> int:
        return self._inner.id

    def getProp(self, key: str) -> str | None:
        return self._inner.get_prop(key)

    def setProp(self, key: str, value: Any) -> None:
        self._inner.set_prop(key, value)

    def getProperty(self, key: str) -> Any:
        return self._inner.get_property(key)

    def setProperty(self, key: str, value: Any) -> None:
        self._inner.set_property(key, value)

    def updateAndDraw(self) -> None:
        self._inner.update_and_draw()

    def repaintWindow(self) -> None:
        self._inner.repaint_window()

    def draw(self) -> None:
        self._inner.draw()

    def isVisible(self) -> bool:
        return self._inner.is_visible()

    def isInvertedLut(self) -> bool:
        return self._inner.is_inverted_lut()

    def getNDimensions(self) -> int:
        return self._inner.n_dimensions()

    def isHyperStack(self) -> bool:
        return bool(self._inner.is_hyperstack())

    def isHyperstack(self) -> bool:
        return bool(self._inner.is_hyperstack())

    def getStack(self) -> ImageStack:
        return wrap_stack(_ij1_stack.stack_of(self._inner))

    def getImageStack(self) -> ImageStack:
        return wrap_stack(_ij1_stack.stack_of(self._inner))

    def createEmptyStack(self) -> ImageStack:
        return ImageStack(self._inner.width, self._inner.height)

    def setStack(self, title_or_stack: Any, stack: Any = None) -> None:
        if stack is None:
            target = unwrap(title_or_stack)
            if isinstance(target, _ij1_stack.Stack):
                _ij1_stack.set_stack(self._inner, target)
                return
            raise TypeError("ImagePlus.setStack: expected an ImageStack")
        target = unwrap(stack)
        _ij1_stack.set_stack(self._inner, target)
        if title_or_stack is not None:
            self._inner.set_title(title_or_stack)

    def getProcessor(self):
        return _wrap_processor(
            self._inner.processor(), imp=self, slice_index=self._inner.current_slice
        )

    def getChannelProcessor(self):
        return _wrap_processor(
            self._inner.processor(), imp=self, slice_index=self._inner.current_slice
        )

    def setProcessor(self, title_or_ip: Any, ip: Any = None) -> None:
        if ip is None:
            title, ip_obj = None, title_or_ip
        else:
            title, ip_obj = title_or_ip, ip
        proc = unwrap(ip_obj)
        pixels = getattr(proc, "pixels", proc)
        self._inner.set_processor(title, pixels)
        min_t = getattr(ip_obj, "_min_threshold", _ij1_ip.NO_THRESHOLD)
        max_t = getattr(ip_obj, "_max_threshold", _ij1_ip.NO_THRESHOLD)
        if min_t != _ij1_ip.NO_THRESHOLD:
            self._inner.set_threshold(float(min_t), float(max_t), _ij1_iproc.NO_LUT_UPDATE)
        if hasattr(ip_obj, "_imp"):
            ip_obj._imp = self

    def getFileInfo(self):
        fi = self._inner.get_file_info()
        if fi is None:
            return None
        from ij.io import FileInfo

        return FileInfo(fi)

    def getOriginalFileInfo(self):
        fi = self._inner.original_file_info
        if fi is None:
            return None
        from ij.io import FileInfo

        return FileInfo(fi)

    def setLut(self, lut: Any) -> None:
        inner_lut = unwrap(lut)
        if self._inner.composite:
            _ij1_composite.set_current_channel_lut(self._inner, inner_lut)
            if self._inner.win is not None:
                self._inner.color_model = self._inner.luts[self._inner.position[0] - 1]
            return
        existing = self._inner.luts[0]
        self._inner.color_model = inner_lut
        if inner_lut is not None:
            if inner_lut.is_set and not (inner_lut.min == 0.0 and inner_lut.max == 0.0):
                self._inner.luts[0] = inner_lut.copy()
            else:
                self._inner.luts[0] = _ij1_lut.Lut(
                    inner_lut.palette, existing.min, existing.max
                )

    def getLuts(self):
        return self._inner.get_luts()

    def isComposite(self) -> bool:
        return bool(self._inner.composite)

    def lock(self) -> bool:
        return bool(self._inner.lock())

    def lockSilently(self) -> bool:
        return bool(self._inner.lock_silently())

    def unlock(self) -> None:
        self._inner.unlock()

    def isLocked(self) -> bool:
        return bool(self._inner.locked)

    @property
    def changes(self) -> bool:
        return bool(self._inner.changes)

    @changes.setter
    def changes(self, value: bool) -> None:
        self._inner.changes = bool(value)


class CompositeImage(ImagePlus):
    """camelCase facade for composite images over ``pyfiji.ij1.composite_image``."""

    COMPOSITE = _ij1_composite.COMPOSITE
    COLOR = _ij1_composite.COLOR
    GRAYSCALE = _ij1_composite.GRAYSCALE
    TRANSPARENT = _ij1_composite.TRANSPARENT
    MAX_CHANNELS = _ij1_composite.MAX_CHANNELS

    def __init__(self, imp: Any, mode: int = _ij1_composite.COLOR, channels: Any = None) -> None:
        inner = unwrap(imp)
        _Wrapper.__init__(self, _ij1_composite.wrap(inner, mode=mode, channels=channels))

    def getMode(self) -> int:
        return self._inner.display_mode

    def getModeAsString(self) -> str:
        return _ij1_composite.mode_as_string(self._inner)

    def setMode(self, mode: int) -> None:
        _ij1_composite.set_mode(self._inner, mode)

    def getChannelLut(self, channel: int | None = None):
        return _ij1_composite.get_channel_lut(self._inner, channel)

    def setChannelLut(self, lut: Any, channel: int | None = None) -> None:
        inner_lut = unwrap(lut)
        if channel is None:
            _ij1_composite.set_current_channel_lut(self._inner, inner_lut)
            if self._inner.win is not None:
                self._inner.color_model = self._inner.luts[self._inner.position[0] - 1]
        else:
            _ij1_composite.set_channel_lut(self._inner, inner_lut, channel)

    def setLut(self, lut: Any) -> None:
        self.setChannelLut(lut)

    def getChannelProcessor(self, c: int | None = None):
        if c is None:
            return _wrap_processor(
                self._inner.processor(), imp=self, slice_index=self._inner.current_slice
            )
        _, z, t = self._inner.position
        return _wrap_processor(
            self._inner.processor(c=c, z=z, t=t),
            imp=self,
            slice_index=self._inner.stack_index(c, z, t),
        )

    def getActiveChannels(self) -> list[bool]:
        return _ij1_composite.get_active_channels(self._inner)

    def setActiveChannels(self, flags: str | Any) -> list[bool]:
        if isinstance(flags, str):
            flags = [ch == "1" for ch in flags]
        return _ij1_composite.set_active_channels(self._inner, flags)

    def hasCustomLuts(self) -> bool:
        return bool(_ij1_composite.has_custom_luts(self._inner))

    def reset(self) -> None:
        _ij1_composite.reset(self._inner)

    def resetDisplayRanges(self) -> None:
        _ij1_composite.reset_display_ranges(self._inner)

    def copyLuts(self, source: Any) -> None:
        _ij1_composite.copy_luts(self._inner, unwrap(source))

    def isComposite(self) -> bool:
        return True


class _WindowManager:
    """camelCase facade over ``pyfiji.ij1.window_manager.WindowManager``."""

    def getCurrentImage(self) -> ImagePlus | None:
        return wrap_imp(_ij1_wm.WindowManager.current_image)

    def getCurrentWindow(self):
        return _ij1_wm.WindowManager.current_window

    def setCurrentWindow(self, win: Any) -> None:
        _ij1_wm.WindowManager.set_current_window(unwrap(win))

    def setCurrentImage(self, imp: Any) -> None:
        _ij1_wm.WindowManager.set_current_image(unwrap(imp))

    def getWindow(self, title: str):
        return _ij1_wm.WindowManager.get_window(title)

    def getActiveWindow(self):
        return _ij1_wm.WindowManager.get_active_window()

    def makeUniqueName(self, proposed_name: str) -> str:
        return _ij1_wm.WindowManager.make_unique_name(proposed_name)

    def getImage(self, id_or_title: int | str) -> ImagePlus | None:
        if isinstance(id_or_title, str):
            return wrap_imp(_ij1_wm.WindowManager.get_image_by_title(id_or_title))
        return wrap_imp(_ij1_wm.WindowManager.get_image(id_or_title))

    def getImageCount(self) -> int:
        return _ij1_wm.WindowManager.get_image_count()

    def getIDList(self) -> list[int] | None:
        return _ij1_wm.WindowManager.get_id_list()

    def getImageTitles(self) -> list[str]:
        return _ij1_wm.WindowManager.get_image_titles()

    def getNonImageTitles(self) -> list[str]:
        return _ij1_wm.WindowManager.get_non_image_titles()

    def getUniqueName(self, *args: Any) -> str:
        if len(args) == 1:
            return _ij1_wm.WindowManager.get_unique_name(unwrap(args[0]))
        if len(args) == 2:
            return _ij1_wm.WindowManager.get_unique_name(unwrap(args[0]), args[1])
        raise TypeError(f"WindowManager.getUniqueName takes 1 or 2 arguments, got {len(args)}")

    def setTempCurrentImage(self, imp: Any, thread: Any = None) -> None:
        _ij1_wm.WindowManager.set_temp_current_image(unwrap(imp), thread=thread)

    def getTempCurrentImage(self) -> ImagePlus | None:
        return wrap_imp(_ij1_wm.WindowManager.temp_current_image)

    def putBehind(self) -> None:
        _ij1_wm.WindowManager.put_behind()

    def closeAllWindows(self) -> bool:
        return _ij1_wm.WindowManager.close_all_windows()


WindowManager = _WindowManager()


class _Prefs:
    """camelCase facade over ``pyfiji.ij1.prefs``."""

    separator = os.sep

    @property
    def blackBackground(self) -> bool:
        return _ij1_prefs.black_background()

    @blackBackground.setter
    def blackBackground(self, value: bool) -> None:
        _ij1_prefs.set_black_background(bool(value))

    def set(self, key: str, value: Any) -> None:
        if value is None:
            text = None
        elif isinstance(value, bool):
            text = "true" if value else "false"
        else:
            text = str(value)
        _ij1_prefs.set_string(key, text)

    def get(self, key: str, default: Any) -> Any:
        raw = _ij1_prefs.file_value(_ij1_prefs.KEY_PREFIX + key)
        if raw is None:
            return default
        if isinstance(default, bool):
            return raw == "true"
        if isinstance(default, (int, float)):
            try:
                return _ij1_prefs.parse_double(raw)
            except ValueError:
                return float(default)
        return raw

    def getString(self, key: str, default: str | None = None) -> str | None:
        raw = _ij1_prefs.get_string(key)
        if raw is None:
            return default
        return raw

    def getInt(self, key: str, default: int) -> int:
        raw = _ij1_prefs.get_string(key)
        if raw is None:
            return default
        try:
            return int(raw.strip(), 0)
        except ValueError:
            return default

    def getDouble(self, key: str, default: float) -> float:
        raw = _ij1_prefs.get_string(key)
        if raw is None:
            return default
        try:
            return _ij1_prefs.parse_double(raw)
        except ValueError:
            return default

    def getBoolean(self, key: str, default: bool) -> bool:
        raw = _ij1_prefs.get_string(key)
        if raw is None:
            return default
        return raw == "true"

    def getHomeDir(self) -> str:
        return _ij1_prefs.home_dir()

    def getPrefsDir(self) -> str:
        return _ij1_prefs.prefs_dir()

    def getThreads(self) -> int:
        return _ij1_prefs.get_threads()


Prefs = _Prefs()


def _parse_lut_mode(display_mode: Any) -> int:
    if isinstance(display_mode, int) and not isinstance(display_mode, bool):
        return display_mode
    if display_mode is None:
        return _ij1_iproc.RED_LUT
    low = str(display_mode).lower()
    for token, mode in _DISPLAY_MODES.items():
        if token in low and token != "red":
            return mode
    return _ij1_iproc.RED_LUT


class _IJ:
    """camelCase facade over ``pyfiji.ij1.ij.IJ`` and ``pyfiji.ij1.executer``."""

    CANCELED = _ij1_ij_mod.IJ.CANCELED
    COMPOSITE = _ij1_composite.COMPOSITE
    COLOR = _ij1_composite.COLOR
    GRAYSCALE = _ij1_composite.GRAYSCALE

    def run(self, *args: Any) -> Any:
        from pyfiji.ij1 import executer as _ij1_executer

        if len(args) == 1:
            return _ij1_executer.run(args[0])
        if len(args) == 2:
            return _ij1_executer.run_with_options(args[0], args[1])
        if len(args) == 3:
            return _ij1_executer.run_with_options(args[1], args[2], imp=unwrap(args[0]))
        raise TypeError(f"IJ.run takes 1, 2, or 3 arguments, got {len(args)}")

    def runPlugIn(self, *args: Any) -> Any:
        return _ij1_ij_mod.IJ.run_plug_in(*[unwrap(a) for a in args])

    def doCommand(self, *args: Any) -> Any:
        from pyfiji.ij1 import executer as _ij1_executer

        if len(args) == 1:
            return _ij1_executer.do_command(args[0])
        if len(args) == 2:
            return _ij1_executer.do_command(args[1], imp=unwrap(args[0]))
        raise TypeError(f"IJ.doCommand takes 1 or 2 arguments, got {len(args)}")

    def open(self, path: str | os.PathLike[str] | None = None, n: int | None = None) -> ImagePlus | None:
        if path is None:
            return wrap_imp(_ij1_opener.open(None))
        p = os.fspath(path)
        if n is not None:
            imp = _ij1_ij_mod.IJ.open_image(p, n)
            if imp is not None:
                if (
                    _ij1_ip.show_listener is None
                    and not _ij1_macro.is_batch_mode()
                    and not _ij1_ij_mod.IJ.is_macro()
                ):
                    _ij1_wm.WindowManager.set_current_image(imp)
                else:
                    imp.show()
            return wrap_imp(imp)
        if (
            _ij1_ip.show_listener is None
            and not _ij1_macro.is_batch_mode()
            and not _ij1_ij_mod.IJ.is_macro()
        ):
            imp = _ij1_ij_mod.IJ.open_image(p)
            if imp is not None:
                _ij1_wm.WindowManager.set_current_image(imp)
            return wrap_imp(imp)
        return wrap_imp(_ij1_opener.open(p))

    def openImage(self, path: str | os.PathLike[str] | None = None, n: int | None = None) -> ImagePlus | None:
        if path:
            p = os.fspath(path)
            imp = _ij1_ij_mod.IJ.open_image(p, n) if n is not None else _ij1_ij_mod.IJ.open_image(p)
            return wrap_imp(imp)
        return wrap_imp(_ij1_opener.open())

    def openAsString(self, path: str | os.PathLike[str]) -> str:
        return _ij1_ij_mod.IJ.open_as_string(os.fspath(path))

    def saveString(self, s: str, path: str | os.PathLike[str] = "") -> str:
        return _ij1_ij_mod.IJ.save_string(str(s), os.fspath(path) if path else "")

    def save(self, *args: Any) -> None:
        if len(args) == 1:
            imp = None
            path = os.fspath(args[0])
        elif len(args) == 2:
            imp = unwrap(args[0])
            path = os.fspath(args[1])
        else:
            raise TypeError(f"IJ.save takes 1 or 2 arguments, got {len(args)}")
        imp2 = imp if imp is not None else _ij1_wm.WindowManager.current_image
        dot_loc = path.rfind(".")
        if dot_loc == -1 and imp2 is not None:
            path = path + ".tif"
            dot_loc = path.rfind(".")
        if dot_loc != -1:
            title = imp2.title if imp2 is not None else None
            _ij1_ij_mod.IJ.save_as(imp, path[dot_loc + 1 :], path)
            if title is not None:
                imp2.set_title(title)
        else:
            _ij1_ij_mod.IJ.error(
                "The file path passed to IJ.save() method or save()\n"
                f'macro function is missing the required extension.\n \n"{path}"'
            )

    def saveAs(self, *args: Any) -> None:
        if len(args) == 2:
            fmt, path = args
            _ij1_ij_mod.IJ.save_as(_ij1_wm.WindowManager.current_image, fmt, os.fspath(path))
        elif len(args) == 3:
            imp, fmt, path = args
            _ij1_ij_mod.IJ.save_as(unwrap(imp), fmt, os.fspath(path))
        else:
            raise TypeError(f"IJ.saveAs takes 2 or 3 arguments, got {len(args)}")

    def saveAsTiff(self, imp: Any, path: str | os.PathLike[str]) -> bool:
        return _ij1_ij_mod.IJ.save_as_tiff(unwrap(imp), os.fspath(path))

    def createImage(self, title: str, *args: Any) -> ImagePlus:
        if len(args) == 6 and isinstance(args[0], str):
            return wrap_imp(_ij1_ij_mod.IJ.create_image_hyperstack(title, *args))
        return wrap_imp(_ij1_ij_mod.IJ.create_image(title, *args))

    def newImage(
        self, title: str, type_str: str, width: int, height: int, depth: int
    ) -> ImagePlus:
        return wrap_imp(_ij1_ij_mod.IJ.new_image(title, type_str, width, height, depth))

    def createHyperStack(
        self,
        title: str,
        width: int,
        height: int,
        channels: int,
        slices: int,
        frames: int,
        bitdepth: int,
    ) -> ImagePlus:
        return wrap_imp(
            _ij1_ij_mod.IJ.create_hyper_stack(
                title, width, height, channels, slices, frames, bitdepth
            )
        )

    def getImage(self) -> ImagePlus | None:
        return wrap_imp(_ij1_ij_mod.IJ.get_image())

    def selectWindow(self, title_or_id: Any) -> None:
        if isinstance(title_or_id, int) and not isinstance(title_or_id, bool):
            if _ij1_ip.show_listener is None and not _ij1_macro.is_batch_mode():
                imp = _ij1_wm.WindowManager.get_image(title_or_id)
                if imp is not None:
                    _ij1_wm.WindowManager.set_current_image(imp)
                    return
            _ij1_ij_mod.IJ.select_window(title_or_id)
        elif isinstance(title_or_id, str):
            if _ij1_ip.show_listener is None and not _ij1_macro.is_batch_mode():
                imp = _ij1_wm.WindowManager.get_image_by_title(title_or_id)
                if imp is not None:
                    _ij1_wm.WindowManager.set_current_image(imp)
                    return
            _ij1_ij_mod.IJ.select_window_by_title(title_or_id)
        else:
            _ij1_ij_mod.IJ.select_window_obj(unwrap(title_or_id))

    def log(self, s: Any) -> None:
        _ij1_ij_mod.IJ.log(str(s))

    def getLog(self) -> str | None:
        return "\n".join(_ij1_ij_mod.IJ.logs) if _ij1_ij_mod.IJ.logs else None

    def error(self, *args: Any) -> None:
        if len(args) == 1:
            _ij1_ij_mod.IJ.error(args[0])
        elif len(args) == 2:
            _ij1_ij_mod.IJ.error(args[0], args[1])
        else:
            raise TypeError(f"IJ.error takes 1 or 2 arguments, got {len(args)}")

    def showMessage(self, title_or_msg: str, msg: Any = _SENTINEL) -> None:
        if msg is _SENTINEL:
            _ij1_ij_mod.IJ.show_message(title_or_msg)
        else:
            _ij1_ij_mod.IJ.show_message(title_or_msg, msg)

    def showMessageWithCancel(self, title: str, msg: str) -> bool:
        return _ij1_ij_mod.IJ.show_message_with_cancel(title, msg)

    def showStatus(self, s: str) -> None:
        _ij1_ij_mod.IJ.show_status(s)

    def showProgress(self, *args: Any) -> None:
        if len(args) == 1:
            _ij1_ij_mod.IJ.show_progress(args[0])
        elif len(args) == 2:
            _ij1_ij_mod.IJ.show_progress_index(args[0], args[1])
        else:
            raise TypeError(f"IJ.showProgress takes 1 or 2 arguments, got {len(args)}")

    def beep(self) -> None:
        _ij1_ij_mod.IJ.beep()

    def wait(self, msecs: int) -> None:
        _ij1_ij_mod.IJ.wait(msecs)

    def noImage(self) -> None:
        _ij1_ij_mod.IJ.no_image()

    def getErrorMessage(self) -> str | None:
        return _ij1_ij_mod.IJ.get_error_message()

    def runMacro(self, macro: str, arg: str = "") -> str | None:
        return _ij1_macro_runner.Macro_Runner().run_macro(macro, arg)

    def runMacroFile(self, name: str, arg: str | None = None) -> str | None:
        return _ij1_ij_mod.IJ.run_macro_file(name, arg)

    def setAutoThreshold(self, imp: Any, method: str) -> None:
        _ij1_ij_mod.IJ.set_auto_threshold(unwrap(imp), method)

    def setMinAndMax(self, *args: Any) -> None:
        if len(args) == 2:
            lo, hi = args
            _ij1_ij_mod.IJ.set_min_and_max(_ij1_ij_mod.IJ.get_image(), lo, hi)
        elif len(args) == 3:
            if isinstance(args[0], (int, float)) and not isinstance(args[0], bool):
                lo, hi, channels = args
                _ij1_ij_mod.IJ.set_min_and_max(
                    _ij1_ij_mod.IJ.get_image(), lo, hi, channels
                )
            else:
                imp, lo, hi = args
                _ij1_ij_mod.IJ.set_min_and_max(unwrap(imp), lo, hi)
        elif len(args) == 4:
            imp, lo, hi, channels = args
            _ij1_ij_mod.IJ.set_min_and_max(unwrap(imp), lo, hi, channels)
        else:
            raise TypeError(f"IJ.setMinAndMax takes 2, 3, or 4 arguments, got {len(args)}")

    def resetMinAndMax(self, imp: Any = None) -> None:
        target = _ij1_ij_mod.IJ.get_image() if imp is None else unwrap(imp)
        target.reset_display_range()

    def setThreshold(self, *args: Any) -> None:
        display_mode: Any = "Red"
        if len(args) == 2:
            imp = _ij1_ij_mod.IJ.get_image()
            lo, hi = args
        elif len(args) == 3:
            if isinstance(args[0], (int, float)) and not isinstance(args[0], bool):
                imp = _ij1_ij_mod.IJ.get_image()
                lo, hi, display_mode = args
            else:
                imp = unwrap(args[0])
                lo, hi = args[1], args[2]
        elif len(args) == 4:
            imp = unwrap(args[0])
            lo, hi, display_mode = args[1], args[2], args[3]
        else:
            raise TypeError(f"IJ.setThreshold takes 2, 3, or 4 arguments, got {len(args)}")
        if not (isinstance(display_mode, str) and "raw" in display_mode.lower()):
            cal = imp.calibration
            lo = cal.get_raw_value(lo)
            hi = cal.get_raw_value(hi)
        imp.set_threshold(lo, hi, _parse_lut_mode(display_mode))

    def setRawThreshold(self, *args: Any) -> None:
        display_mode: Any = "Red"
        if len(args) == 2:
            imp = _ij1_ij_mod.IJ.get_image()
            lo, hi = args
        elif len(args) == 3:
            if isinstance(args[0], (int, float)) and not isinstance(args[0], bool):
                imp = _ij1_ij_mod.IJ.get_image()
                lo, hi, display_mode = args
            else:
                imp = unwrap(args[0])
                lo, hi = args[1], args[2]
        elif len(args) == 4:
            imp = unwrap(args[0])
            lo, hi, display_mode = args[1], args[2], args[3]
        else:
            raise TypeError(f"IJ.setRawThreshold takes 2, 3, or 4 arguments, got {len(args)}")
        imp.set_threshold(float(lo), float(hi), _parse_lut_mode(display_mode))

    def resetThreshold(self, imp: Any = None) -> None:
        target = _ij1_ij_mod.IJ.get_image() if imp is None else unwrap(imp)
        target.reset_threshold()

    def pad(self, n: int | str, length: int) -> str:
        s = str(int(n)) if isinstance(n, int) and not isinstance(n, bool) else str(n)
        return s.rjust(int(length), "0")

    def setTool(self, tool: int | str) -> Any:
        from pyfiji.ij1 import toolbar as _ij1_toolbar

        return _ij1_toolbar.set_tool(tool)

    def getToolName(self) -> str:
        return str(_ij1_ij_mod.IJ.get_tool_name())

    def makeRectangle(self, *args: Any) -> None:
        if len(args) == 5 and isinstance(args[0], (ImagePlus, _ij1_ip.ImagePlus)):
            img = unwrap(args[0])
            x, y, width, height = args[1:]
            from ij.gui import Roi

            if width <= 0 or height < 0:
                img.delete_roi()
            else:
                img.set_roi(
                    unwrap(Roi(x, y, width, height)),
                    not _ij1_interp.Interpreter.is_batch_mode(),
                )
            return
        if len(args) != 4:
            raise TypeError(f"IJ.makeRectangle takes 4 or 5 arguments, got {len(args)}")
        x, y, width, height = args
        if any(isinstance(v, float) for v in (x, y, width, height)):
            from ij.gui import Roi

            img = _ij1_ij_mod.IJ.get_image()
            if width <= 0 or height < 0:
                img.delete_roi()
            else:
                img.set_roi(
                    unwrap(Roi(x, y, width, height)),
                    not _ij1_interp.Interpreter.is_batch_mode(),
                )
        else:
            _ij1_ij_mod.IJ.make_rectangle(x, y, width, height)

    def makeOval(
        self, x: int | float, y: int | float, width: int | float, height: int | float
    ) -> None:
        from ij.gui import OvalRoi

        img = _ij1_ij_mod.IJ.get_image()
        if width <= 0 or height < 0:
            img.delete_roi()
        else:
            img.set_roi(
                unwrap(OvalRoi(x, y, width, height)),
                not _ij1_interp.Interpreter.is_batch_mode(),
            )

    def makeLine(
        self, x1: int | float, y1: int | float, x2: int | float, y2: int | float
    ) -> None:
        from ij.gui import Line

        img = _ij1_ij_mod.IJ.get_image()
        img.set_roi(
            unwrap(Line(x1, y1, x2, y2)),
            not _ij1_interp.Interpreter.is_batch_mode(),
        )

    def makePolygon(self, *args: Any) -> None:
        from ij.gui import PolygonRoi, Roi

        if len(args) == 2 and not isinstance(args[0], (int, float)):
            xs, ys = args
            poly = PolygonRoi(xs, ys, Roi.POLYGON)
        elif len(args) == 3 and not isinstance(args[0], (int, float)):
            xs, ys, n_points = args
            poly = PolygonRoi(xs, ys, n_points, Roi.POLYGON)
        elif len(args) >= 4 and len(args) % 2 == 0:
            xs = list(args[0::2])
            ys = list(args[1::2])
            poly = PolygonRoi(xs, ys, Roi.POLYGON)
        else:
            raise TypeError(
                "IJ.makePolygon takes (xs, ys), (xs, ys, nPoints), or even coordinate pairs"
            )
        img = _ij1_ij_mod.IJ.get_image()
        img.set_roi(unwrap(poly), not _ij1_interp.Interpreter.is_batch_mode())

    def makePoint(self, *args: Any) -> None:
        from ij.gui import PointRoi

        if len(args) == 2 and isinstance(args[0], (int, float)) and isinstance(args[1], (int, float)):
            pt = PointRoi(float(args[0]), float(args[1]))
        elif len(args) == 2:
            pt = PointRoi(args[0], args[1])
        else:
            raise TypeError(f"IJ.makePoint takes 2 arguments, got {len(args)}")
        img = _ij1_ij_mod.IJ.get_image()
        img.set_roi(unwrap(pt), not _ij1_interp.Interpreter.is_batch_mode())

    def doWand(self, *args: Any, **kwargs: Any) -> int:
        """``IJ.doWand(x, y)``, ``doWand(x, y, tol, mode)`` or ``doWand(imp, x, y, tol, mode)``."""
        if args and isinstance(args[0], (ImagePlus, _ij1_ip.ImagePlus)):
            return _ij1_ij_mod.IJ.do_wand(unwrap(args[0]), *args[1:], **kwargs)
        return _ij1_ij_mod.IJ.do_wand(*args, **kwargs)

    def setPasteMode(self, mode: str | int) -> None:
        if isinstance(mode, str):
            from pyfiji.ij1.macro_builtins_image_io import string_to_paste_mode

            mode = string_to_paste_mode(mode)
        _ij1_roi.set_paste_mode(mode)

    def setForegroundColor(self, r: int, g: int, b: int) -> None:
        _ij1_ij_mod.IJ.set_foreground_color(r, g, b)

    def setBackgroundColor(self, r: int, g: int, b: int) -> None:
        _ij1_ij_mod.IJ.set_background_color(r, g, b)

    def getDirectory(self, title: str) -> str | None:
        return _ij1_ij_mod.get_directory(title)

    def getDir(self, title: str) -> str | None:
        return _ij1_ij_mod.get_directory(title)

    def d2s(self, n: float, decimals: int = 2) -> str:
        return _ij1_ij_mod.d2s(n, decimals)

    def getVersion(self) -> str:
        return _ij1_ij_mod.get_version()

    def getFullVersion(self) -> str:
        return _ij1_ij_mod.get_full_version()

    def currentMemory(self) -> int:
        return _ij1_ij_mod.current_memory()

    def freeMemory(self) -> int:
        return _ij1_ij_mod.free_memory()

    def maxMemory(self) -> int:
        return _ij1_ij_mod.max_memory()

    def renameResults(self, *args: Any) -> None:
        _ij1_ij_mod.IJ.rename_results(*args)

    def escapePressed(self) -> bool:
        return _ij1_ij_mod.IJ.escape_pressed()

    def resetEscape(self) -> None:
        _ij1_ij_mod.IJ.reset_escape()

    def setEscapePressed(self) -> None:
        _ij1_ij_mod.IJ.set_escape_pressed()

    def isMacro(self) -> bool:
        return _ij1_ij_mod.IJ.is_macro()

    def macroRunning(self) -> bool:
        return _ij1_ij_mod.IJ.macro_running()

    def isWindows(self) -> bool:
        return _ij1_ij_mod.IJ.is_windows()

    def isMacintosh(self) -> bool:
        return _ij1_ij_mod.IJ.is_macintosh()

    def isMacOSX(self) -> bool:
        return _ij1_ij_mod.IJ.is_mac_osx()

    def isLinux(self) -> bool:
        return _ij1_ij_mod.IJ.is_linux()

    def is64Bit(self) -> bool:
        return _ij1_ij_mod.IJ.is_64_bit()


class Macro:
    """camelCase facade over ``pyfiji.ij1.macro`` matching ``ij.Macro``."""

    MACRO_CANCELED = _ij1_macro.MACRO_CANCELED

    @staticmethod
    def open(path: str | os.PathLike[str] | None) -> bool:
        if path is None or os.fspath(path) == "":
            return True
        imp = IJ.openImage(path)
        if imp is None:
            return False
        imp.show()
        return True

    @staticmethod
    def saveAs(path: str | os.PathLike[str] | None) -> bool:
        imp = WindowManager.getCurrentImage()
        if imp is None:
            return False
        from ij.io import FileSaver

        fs = FileSaver(imp)
        if path is None or os.fspath(path) == "":
            return bool(fs.saveAsTiff())
        p = os.fspath(path)
        if imp.getStackSize() > 1:
            return bool(fs.saveAsTiffStack(p))
        return bool(fs.saveAsTiff(p))

    @staticmethod
    def getName(path: str) -> str:
        s = str(path)
        i = s.rfind("/")
        if i == -1:
            i = s.rfind("\\")
        return s[i + 1 :] if i > 0 else s

    @staticmethod
    def getDir(path: str) -> str:
        s = str(path)
        i = s.rfind("/")
        if i == -1:
            i = s.rfind("\\")
        return s[: i + 1] if i > 0 else ""

    @staticmethod
    def abort() -> None:
        _ij1_macro.abort()

    @staticmethod
    def getOptions() -> str | None:
        return _ij1_macro.get_options()

    @staticmethod
    def setOptions(*args: Any) -> None:
        if len(args) == 1:
            _ij1_macro.set_options(args[0])
        elif len(args) == 2:
            _ij1_macro.set_options(args[1], thread=args[0])
        else:
            raise TypeError(f"Macro.setOptions takes 1 or 2 arguments, got {len(args)}")

    @staticmethod
    def getValue(options: str | None, key: str, defaultValue: str | None = None) -> str | None:
        if options is None:
            return defaultValue
        return _ij1_macro.get_value(options, key, defaultValue)

    @staticmethod
    def trimKey(key: str) -> str:
        return _ij1_macro.trim_key(key)

    @staticmethod
    def eval(code: str) -> str | None:
        return _ij1_interp.Interpreter().eval(str(code))


IJ = _IJ()

__all__ = [
    "IJ",
    "CompositeImage",
    "ImagePlus",
    "ImageStack",
    "Macro",
    "Prefs",
    "VirtualStack",
    "WindowManager",
]
