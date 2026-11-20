"""NOT A TRANSCRIPTION — Fiji-style camelCase compatibility shim for ``ij.io``.

Exposes ``Opener``, ``FileSaver``, ``OpenDialog``, ``SaveDialog``, and
``DirectoryChooser`` delegating directly to ``pyfiji.ij1.opener``,
``pyfiji.ij1.file_saver``, ``pyfiji.ij1.open_dialog``, ``pyfiji.ij1.save_dialog``,
and ``pyfiji.ij1.directory_chooser``.
"""
from __future__ import annotations

from typing import Any

from pyfiji.ij1 import directory_chooser as _ij1_dc
from pyfiji.ij1 import file_saver as _ij1_fs
from pyfiji.ij1 import open_dialog as _ij1_od
from pyfiji.ij1 import opener as _ij1_opener
from pyfiji.ij1 import save_dialog as _ij1_sd

from ij._wrap import _Wrapper, unwrap, wrap_imp


class Opener:
    """camelCase facade over ``pyfiji.ij1.opener``."""

    UNKNOWN = _ij1_opener.UNKNOWN
    TIFF = _ij1_opener.TIFF
    DICOM = _ij1_opener.DICOM
    FITS = _ij1_opener.FITS
    PGM = _ij1_opener.PGM
    JPEG = _ij1_opener.JPEG
    GIF = _ij1_opener.GIF
    LUT = _ij1_opener.LUT
    BMP = _ij1_opener.BMP
    ZIP = _ij1_opener.ZIP
    JAVA_OR_TEXT = _ij1_opener.JAVA_OR_TEXT
    ROI = _ij1_opener.ROI
    TEXT = _ij1_opener.TEXT
    PNG = _ij1_opener.PNG
    TIFF_AND_DICOM = _ij1_opener.TIFF_AND_DICOM
    CUSTOM = _ij1_opener.CUSTOM
    AVI = _ij1_opener.AVI
    OJJ = _ij1_opener.OJJ
    TABLE = _ij1_opener.TABLE
    RAW = _ij1_opener.RAW

    def __init__(self, silent_mode: bool = False) -> None:
        self._silent_mode = bool(silent_mode)

    def setSilentMode(self, mode: bool) -> None:
        self._silent_mode = bool(mode)

    def open(self, path: str | None = None):
        return wrap_imp(_ij1_opener.open(path))

    def openImage(self, path: str | None = None):
        if path is None or path == "":
            return wrap_imp(_ij1_opener.open(None))
        return wrap_imp(_ij1_opener.open_image(path, silent_mode=self._silent_mode))

    def openURL(self, url: str):
        return wrap_imp(_ij1_opener.open_url(url))

    def getFileType(self, path: str) -> int:
        return _ij1_opener.get_file_type(path)


class FileSaver(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.file_saver.FileSaver``."""

    def __init__(self, imp: Any) -> None:
        super().__init__(_ij1_fs.FileSaver(unwrap(imp)))

    def save(self) -> bool:
        return self._inner.save()

    def saveAsTiff(self, path: str | None = None) -> bool:
        return self._inner.save_as_tiff(path)

    def saveAsTiffStack(self, path: str) -> bool:
        return self._inner.save_as_tiff_stack(path)

    def saveAsPng(self, path: str | None = None) -> bool:
        return self._inner.save_as_png(path)

    def saveAsJpeg(self, path: str | None = None) -> bool:
        return self._inner.save_as_jpeg(path)

    def saveAsGif(self, path: str | None = None) -> bool:
        return self._inner.save_as_gif(path)

    def saveAsBmp(self, path: str | None = None) -> bool:
        return self._inner.save_as_bmp(path)

    def saveAsText(self, path: str | None = None) -> bool:
        return self._inner.save_as_text(path)

    def saveAsRaw(self, path: str | None = None) -> bool:
        return self._inner.save_as_raw(path)

    def saveAsRawStack(self, path: str) -> bool:
        return self._inner.save_as_raw_stack(path)

    def saveAsZip(self, path: str | None = None) -> bool:
        return self._inner.save_as_zip(path)

    def saveAsFits(self, path: str | None = None) -> bool:
        return self._inner.save_as_fits(path)

    def saveAsPgm(self, path: str | None = None) -> bool:
        return self._inner.save_as_pgm(path)

    def saveAsLut(self, path: str | None = None) -> bool:
        return self._inner.save_as_lut(path)

    def getDescriptionString(self) -> str:
        return self._inner.get_description_string()

    @staticmethod
    def getDefaultJpegQuality() -> int:
        return _ij1_fs.get_jpeg_quality()

    @staticmethod
    def setJpegQuality(quality: int) -> None:
        _ij1_fs.set_jpeg_quality(quality)


class OpenDialog(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.open_dialog.OpenDialog``."""

    def __init__(self, title: str, *args: str | None) -> None:
        if len(args) == 0:
            inner = _ij1_od.OpenDialog(title)
        elif len(args) == 1:
            inner = _ij1_od.OpenDialog(title, args[0])
        elif len(args) == 2:
            inner = _ij1_od.OpenDialog.with_default_dir(title, args[0], args[1])
        else:
            raise TypeError(
                "OpenDialog takes (title[, path]) or (title, defaultDir, defaultName); "
                f"got {len(args) + 1} arguments"
            )
        super().__init__(inner)

    def getDirectory(self) -> str | None:
        return self._inner.get_directory()

    def getFileName(self) -> str | None:
        return self._inner.get_file_name()

    def getPath(self) -> str | None:
        return self._inner.get_path()

    @staticmethod
    def getDefaultDirectory() -> str:
        return _ij1_od.get_default_directory()

    @staticmethod
    def setDefaultDirectory(directory: str | None) -> None:
        _ij1_od.set_default_directory(directory)

    @staticmethod
    def getLastDirectory() -> str | None:
        return _ij1_od.get_last_directory()

    @staticmethod
    def setLastDirectory(directory: str | None) -> None:
        _ij1_od.set_last_directory(directory)

    @staticmethod
    def getLastName() -> str | None:
        return _ij1_od.get_last_name()

    @staticmethod
    def setLastName(name: str | None) -> None:
        _ij1_od.set_last_name(name)


class SaveDialog(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.save_dialog.SaveDialog``."""

    def __init__(self, title: str, *args: str | None) -> None:
        if len(args) == 2:
            inner = _ij1_sd.SaveDialog(title, args[0], args[1])
        elif len(args) == 3:
            inner = _ij1_sd.SaveDialog.with_default_dir(title, args[0], args[1], args[2])
        else:
            raise TypeError(
                "SaveDialog takes (title, defaultName, extension) or "
                f"(title, defaultDir, defaultName, extension); got {len(args) + 1} arguments"
            )
        super().__init__(inner)

    def getDirectory(self) -> str | None:
        return self._inner.get_directory()

    def getFileName(self) -> str | None:
        return self._inner.get_file_name()

    @staticmethod
    def getPath(imp: Any, extension: str) -> str | None:
        return _ij1_sd.SaveDialog.get_path(unwrap(imp), extension)


class DirectoryChooser(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.directory_chooser.DirectoryChooser``."""

    def __init__(self, title: str) -> None:
        super().__init__(_ij1_dc.DirectoryChooser(title))

    def getDirectory(self) -> str | None:
        return self._inner.get_directory()

    @staticmethod
    def setDefaultDirectory(directory: str | None) -> None:
        _ij1_dc.set_default_directory(directory)


__all__ = [
    "DirectoryChooser",
    "FileSaver",
    "OpenDialog",
    "Opener",
    "SaveDialog",
]
