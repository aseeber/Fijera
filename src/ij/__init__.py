"""NOT A TRANSCRIPTION — Top-level Fiji-style camelCase compatibility package.

Delegates directly to ``pyfiji.ij1.*`` without copying ImageJ logic or adding
camelCase methods onto ``pyfiji.ij1`` classes.
"""
from __future__ import annotations

import os
from typing import Any

import numpy as np
from pyfiji.ij1 import executer as _ij1_executer
from pyfiji.ij1 import ij as _ij1_ij_mod
from pyfiji.ij1 import image_plus as _ij1_ip
from pyfiji.ij1 import image_processor as _ij1_iproc
from pyfiji.ij1 import interpreter as _ij1_interp
from pyfiji.ij1 import macro_runner as _ij1_macro_runner
from pyfiji.ij1 import opener as _ij1_opener
from pyfiji.ij1 import prefs as _ij1_prefs
from pyfiji.ij1 import window_manager as _ij1_wm

from ij._wrap import (
    _Wrapper,
    unwrap,
    wrap_calibration,
    wrap_imp,
    wrap_overlay,
    wrap_roi,
    wrap_statistics,
)

_SENTINEL = object()

_DISPLAY_MODES = {
    "red": _ij1_iproc.RED_LUT,
    "black": _ij1_iproc.BLACK_AND_WHITE_LUT,
    "over": _ij1_iproc.OVER_UNDER_LUT,
    "no": _ij1_iproc.NO_LUT_UPDATE,
}


class ImagePlus(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.image_plus.ImagePlus``."""

    GRAY8 = _ij1_ip.GRAY8
    GRAY16 = _ij1_ip.GRAY16
    GRAY32 = _ij1_ip.GRAY32
    COLOR_256 = _ij1_ip.COLOR_256
    COLOR_RGB = _ij1_ip.COLOR_RGB

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        if len(args) == 1 and not kwargs:
            arg = args[0]
            if isinstance(arg, _ij1_ip.ImagePlus):
                super().__init__(arg)
                return
            if isinstance(arg, ImagePlus):
                super().__init__(arg._inner)
                return
            if isinstance(arg, str):
                super().__init__(_ij1_ip.ImagePlus.from_path_or_url(arg))
                return
        if len(args) == 2 and isinstance(args[1], np.ndarray):
            super().__init__(_ij1_ip.ImagePlus.from_array(args[0], args[1], **kwargs))
            return
        if len(args) >= 2:
            super().__init__(_ij1_ip.ImagePlus(*args, **kwargs))
            return
        raise TypeError(
            "ImagePlus takes (title, np.ndarray), (path_or_url), (pyfiji ImagePlus), "
            "or (title, planes, ...)"
        )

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

    def getChannel(self) -> int:
        return self._inner.position[0]

    def getSlice(self) -> int:
        return self._inner.position[1]

    def getFrame(self) -> int:
        return self._inner.position[2]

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

    def flatten(self) -> "ImagePlus":
        return wrap_imp(self._inner.flatten())

    def duplicate(self) -> "ImagePlus":
        return wrap_imp(self._inner.duplicate())

    def crop(self) -> "ImagePlus":
        return wrap_imp(self._inner.crop())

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
        self._inner.show(status_message)

    def close(self) -> None:
        self._inner.close()

    def hide(self) -> None:
        self._inner.hide()

    def getID(self) -> int:
        return self._inner.id

    def getProp(self, key: str) -> str | None:
        return self._inner.get_prop(key)

    def setProp(self, key: str, value: Any) -> None:
        self._inner.set_prop(key, value)

    def updateAndDraw(self) -> None:
        self._inner.update_and_draw()

    def draw(self) -> None:
        self._inner.draw()

    def isVisible(self) -> bool:
        return self._inner.is_visible()

    def isInvertedLut(self) -> bool:
        return self._inner.is_inverted_lut()

    def getNDimensions(self) -> int:
        return self._inner.n_dimensions()

    def isHyperStack(self) -> bool:
        return self._inner.is_hyperstack()


class _WindowManager:
    """camelCase facade over ``pyfiji.ij1.window_manager.WindowManager``."""

    def getCurrentImage(self) -> ImagePlus | None:
        return wrap_imp(_ij1_wm.WindowManager.current_image)

    def getCurrentWindow(self):
        return _ij1_wm.WindowManager.current_window

    def setCurrentWindow(self, win: Any) -> None:
        _ij1_wm.WindowManager.set_current_window(unwrap(win))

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

    def getString(self, key: str, default: str | None = _SENTINEL) -> str | None:
        raw = _ij1_prefs.get_string(key)
        if raw is None:
            return None if default is _SENTINEL else default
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

    def run(self, *args: Any) -> None:
        if len(args) == 1:
            _ij1_executer.run(args[0])
        elif len(args) == 2:
            _ij1_executer.run_with_options(args[0], args[1])
        elif len(args) == 3:
            _ij1_executer.run_with_options(args[1], args[2], imp=unwrap(args[0]))
        else:
            raise TypeError(f"IJ.run takes 1, 2, or 3 arguments, got {len(args)}")

    def doCommand(self, *args: Any) -> Any:
        if len(args) == 1:
            return _ij1_executer.do_command(args[0])
        if len(args) == 2:
            return _ij1_executer.do_command(args[1], imp=unwrap(args[0]))
        raise TypeError(f"IJ.doCommand takes 1 or 2 arguments, got {len(args)}")

    def open(self, path: str | None = None) -> ImagePlus | None:
        return wrap_imp(_ij1_opener.open(path))

    def openImage(self, path: str | None = None) -> ImagePlus | None:
        if path:
            return wrap_imp(_ij1_ij_mod.IJ.open_image(path))
        return wrap_imp(_ij1_opener.open())

    def openAsString(self, path: str) -> str:
        return _ij1_ij_mod.IJ.open_as_string(path)

    def save(self, *args: Any) -> None:
        if len(args) == 1:
            imp = None
            path = args[0]
        elif len(args) == 2:
            imp = unwrap(args[0])
            path = args[1]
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
            _ij1_ij_mod.IJ.save_as(_ij1_wm.WindowManager.current_image, fmt, path)
        elif len(args) == 3:
            imp, fmt, path = args
            _ij1_ij_mod.IJ.save_as(unwrap(imp), fmt, path)
        else:
            raise TypeError(f"IJ.saveAs takes 2 or 3 arguments, got {len(args)}")

    def saveAsTiff(self, imp: Any, path: str) -> bool:
        return _ij1_ij_mod.IJ.save_as_tiff(unwrap(imp), path)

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

    def selectWindow(self, title_or_id: int | str) -> None:
        if isinstance(title_or_id, int) and not isinstance(title_or_id, bool):
            _ij1_ij_mod.IJ.select_window(title_or_id)
        elif isinstance(title_or_id, str):
            _ij1_ij_mod.IJ.select_window_by_title(title_or_id)
        else:
            raise TypeError(
                f"IJ.selectWindow expects int ID or str title, got {type(title_or_id).__name__}"
            )

    def log(self, s: str) -> None:
        _ij1_ij_mod.IJ.log(s)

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

    def resetThreshold(self, imp: Any = None) -> None:
        target = _ij1_ij_mod.IJ.get_image() if imp is None else unwrap(imp)
        target.reset_threshold()

    def makeRectangle(
        self, x: int | float, y: int | float, width: int | float, height: int | float
    ) -> None:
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


IJ = _IJ()

__all__ = ["IJ", "ImagePlus", "Prefs", "WindowManager"]
