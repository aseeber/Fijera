"""NOT A TRANSCRIPTION — Fiji-style camelCase compatibility shim for ``ij.io``.

Exposes ``Opener``, ``FileSaver``, ``OpenDialog``, ``SaveDialog``, ``DirectoryChooser``,
``RoiEncoder``, ``RoiDecoder``, and ``FileInfo`` delegating directly to
``pyfiji.ij1.opener``, ``pyfiji.ij1.file_saver``, ``pyfiji.ij1.open_dialog``,
``pyfiji.ij1.save_dialog``, ``pyfiji.ij1.directory_chooser``,
``pyfiji.ij1.roi_encoder``, ``pyfiji.ij1.roi_decoder``, and ``pyfiji.ij1.file_info``.
"""
from __future__ import annotations

import os
import pathlib
from typing import Any

from ij._wrap import _Wrapper, unwrap, wrap_imp, wrap_roi
from pyfiji.ij1 import (
    directory_chooser as _ij1_dc,
    file_info as _ij1_fi,
    file_saver as _ij1_fs,
    open_dialog as _ij1_od,
    opener as _ij1_opener,
    roi_decoder as _ij1_roi_dec,
    roi_encoder as _ij1_roi_enc,
    save_dialog as _ij1_sd,
)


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

    def open(self, path: str | os.PathLike[str] | None = None):
        return wrap_imp(_ij1_opener.open(os.fspath(path) if path is not None else None))

    def openImage(self, path: str | os.PathLike[str] | None = None, n: int | None = None):
        if path is None or path == "":
            return wrap_imp(_ij1_opener.open(None))
        p = os.fspath(path)
        imp = (
            _ij1_opener.open_image(p, n, silent_mode=self._silent_mode)
            if n is not None
            else _ij1_opener.open_image(p, silent_mode=self._silent_mode)
        )
        return wrap_imp(imp)

    def openTiff(self, path: str | os.PathLike[str], name: str | None = None):
        p = os.fspath(path)
        imp = _ij1_opener.open_tiff(p, name) if name is not None else _ij1_opener.open_tiff(p)
        return wrap_imp(imp)

    def openZip(self, path: str | os.PathLike[str]):
        return wrap_imp(_ij1_opener.open_zip(os.fspath(path)))

    def openTable(self, path: str | os.PathLike[str]):
        from ij._wrap import wrap_results_table

        return wrap_results_table(_ij1_opener.open_table(os.fspath(path)))

    def openURL(self, url: str):
        return wrap_imp(_ij1_opener.open_url(url))

    def getFileType(self, path: str | os.PathLike[str]) -> int:
        return _ij1_opener.get_file_type(os.fspath(path))


class FileSaver(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.file_saver.FileSaver``."""

    def __init__(self, imp: Any) -> None:
        super().__init__(_ij1_fs.FileSaver(unwrap(imp)))

    def save(self) -> bool:
        return self._inner.save()

    def saveAsTiff(self, path: str | os.PathLike[str] | None = None) -> bool:
        return self._inner.save_as_tiff(os.fspath(path) if path is not None else None)

    def saveAsTiffStack(self, path: str | os.PathLike[str]) -> bool:
        return self._inner.save_as_tiff_stack(os.fspath(path))

    def saveAsPng(self, path: str | os.PathLike[str] | None = None) -> bool:
        return self._inner.save_as_png(os.fspath(path) if path is not None else None)

    def saveAsJpeg(self, path: str | os.PathLike[str] | None = None) -> bool:
        return self._inner.save_as_jpeg(os.fspath(path) if path is not None else None)

    def saveAsGif(self, path: str | os.PathLike[str] | None = None) -> bool:
        return self._inner.save_as_gif(os.fspath(path) if path is not None else None)

    def saveAsBmp(self, path: str | os.PathLike[str] | None = None) -> bool:
        return self._inner.save_as_bmp(os.fspath(path) if path is not None else None)

    def saveAsText(self, path: str | os.PathLike[str] | None = None) -> bool:
        return self._inner.save_as_text(os.fspath(path) if path is not None else None)

    def saveAsRaw(self, path: str | os.PathLike[str] | None = None) -> bool:
        return self._inner.save_as_raw(os.fspath(path) if path is not None else None)

    def saveAsRawStack(self, path: str | os.PathLike[str]) -> bool:
        return self._inner.save_as_raw_stack(os.fspath(path))

    def saveAsZip(self, path: str | os.PathLike[str] | None = None) -> bool:
        return self._inner.save_as_zip(os.fspath(path) if path is not None else None)

    def saveAsFits(self, path: str | os.PathLike[str] | None = None) -> bool:
        return self._inner.save_as_fits(os.fspath(path) if path is not None else None)

    def saveAsPgm(self, path: str | os.PathLike[str] | None = None) -> bool:
        return self._inner.save_as_pgm(os.fspath(path) if path is not None else None)

    def saveAsLut(self, path: str | os.PathLike[str] | None = None) -> bool:
        return self._inner.save_as_lut(os.fspath(path) if path is not None else None)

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
    def getDefaultDirectory() -> str | None:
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


class RoiEncoder:
    """camelCase facade over ``pyfiji.ij1.roi_encoder``."""

    def __init__(self, path: str | os.PathLike[str]) -> None:
        self._path = os.fspath(path)

    def write(self, roi: Any) -> bytes:
        return _ij1_roi_enc.write(unwrap(roi), self._path)

    @staticmethod
    def save(roi: Any, path: str | os.PathLike[str]) -> bool:
        _ij1_roi_enc.write(unwrap(roi), os.fspath(path))
        return True

    @staticmethod
    def saveAsByteArray(roi: Any) -> bytes | None:
        return _ij1_roi_enc.save_as_byte_array(unwrap(roi))


class RoiDecoder:
    """camelCase facade over ``pyfiji.ij1.roi_decoder``."""

    def __init__(
        self,
        path_or_bytes: str | os.PathLike[str] | bytes | bytearray | memoryview,
        name: str | None = None,
    ) -> None:
        if isinstance(path_or_bytes, (bytes, bytearray, memoryview)):
            self._path: str | None = None
            self._data: bytes | None = bytes(path_or_bytes)
            self._name = name
        else:
            self._path = os.fspath(path_or_bytes)
            self._data = None
            self._name = name if name is not None else pathlib.Path(self._path).stem

    def getRoi(self):
        if self._data is not None:
            data = self._data
        else:
            assert self._path is not None
            data = pathlib.Path(self._path).read_bytes()
        return wrap_roi(_ij1_roi_dec.decode(data, name=self._name))

    @staticmethod
    def open(path: str | os.PathLike[str]):
        return RoiDecoder(path).getRoi()

    @staticmethod
    def openFromByteArray(data: bytes | bytearray | memoryview):
        return wrap_roi(_ij1_roi_dec.decode(bytes(data)))


class FileInfo(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.file_info.FileInfo``."""

    GRAY8 = _ij1_fi.GRAY8
    GRAY16_SIGNED = _ij1_fi.GRAY16_SIGNED
    GRAY16_UNSIGNED = _ij1_fi.GRAY16_UNSIGNED
    GRAY32_INT = _ij1_fi.GRAY32_INT
    GRAY32_FLOAT = _ij1_fi.GRAY32_FLOAT
    COLOR8 = _ij1_fi.COLOR8
    RGB = _ij1_fi.RGB
    RGB_PLANAR = _ij1_fi.RGB_PLANAR
    BITMAP = _ij1_fi.BITMAP
    ARGB = _ij1_fi.ARGB
    BGR = _ij1_fi.BGR
    GRAY32_UNSIGNED = _ij1_fi.GRAY32_UNSIGNED
    RGB48 = _ij1_fi.RGB48
    GRAY12_UNSIGNED = _ij1_fi.GRAY12_UNSIGNED
    GRAY24_UNSIGNED = _ij1_fi.GRAY24_UNSIGNED
    BARG = _ij1_fi.BARG
    GRAY64_FLOAT = _ij1_fi.GRAY64_FLOAT
    RGB48_PLANAR = _ij1_fi.RGB48_PLANAR
    ABGR = _ij1_fi.ABGR
    CMYK = _ij1_fi.CMYK
    GRAY10_UNSIGNED = _ij1_fi.GRAY10_UNSIGNED

    UNKNOWN = _ij1_fi.UNKNOWN
    RAW = _ij1_fi.RAW
    TIFF = _ij1_fi.TIFF
    GIF_OR_JPG = _ij1_fi.GIF_OR_JPG
    FITS = _ij1_fi.FITS
    BMP = _ij1_fi.BMP
    DICOM = _ij1_fi.DICOM
    ZIP_ARCHIVE = _ij1_fi.ZIP_ARCHIVE
    PGM = _ij1_fi.PGM
    IMAGEIO = _ij1_fi.IMAGEIO

    COMPRESSION_UNKNOWN = _ij1_fi.COMPRESSION_UNKNOWN
    COMPRESSION_NONE = _ij1_fi.COMPRESSION_NONE
    LZW = _ij1_fi.LZW
    LZW_WITH_DIFFERENCING = _ij1_fi.LZW_WITH_DIFFERENCING
    JPEG = _ij1_fi.JPEG
    PACK_BITS = _ij1_fi.PACK_BITS
    ZIP = _ij1_fi.ZIP
    ZIP_WITH_DIFFERENCING = _ij1_fi.ZIP_WITH_DIFFERENCING

    def __init__(self, inner: _ij1_fi.FileInfo | None = None, **kwargs: Any) -> None:
        if isinstance(inner, _ij1_fi.FileInfo):
            super().__init__(inner)
        elif isinstance(inner, FileInfo):
            super().__init__(inner._inner)
        else:
            super().__init__(_ij1_fi.FileInfo(**kwargs))

    @property
    def fileFormat(self) -> int:
        return int(self._inner.file_format)

    @fileFormat.setter
    def fileFormat(self, value: int) -> None:
        self._inner.file_format = int(value)

    @property
    def fileType(self) -> int:
        return int(self._inner.file_type)

    @fileType.setter
    def fileType(self, value: int) -> None:
        self._inner.file_type = int(value)

    @property
    def fileName(self) -> str | None:
        return self._inner.file_name

    @fileName.setter
    def fileName(self, value: str | None) -> None:
        self._inner.file_name = value

    @property
    def directory(self) -> str | None:
        return self._inner.directory

    @directory.setter
    def directory(self, value: str | None) -> None:
        self._inner.directory = value

    @property
    def url(self) -> str | None:
        return self._inner.url

    @url.setter
    def url(self, value: str | None) -> None:
        self._inner.url = value

    @property
    def width(self) -> int:
        return int(self._inner.width)

    @width.setter
    def width(self, value: int) -> None:
        self._inner.width = int(value)

    @property
    def height(self) -> int:
        return int(self._inner.height)

    @height.setter
    def height(self, value: int) -> None:
        self._inner.height = int(value)

    @property
    def nImages(self) -> int:
        return int(self._inner.n_images)

    @nImages.setter
    def nImages(self, value: int) -> None:
        self._inner.n_images = int(value)

    @property
    def offset(self) -> int:
        return int(self._inner.offset)

    @offset.setter
    def offset(self, value: int) -> None:
        self._inner.offset = int(value)

    @property
    def gapBetweenImages(self) -> int:
        return int(self._inner.gap_between_images)

    @gapBetweenImages.setter
    def gapBetweenImages(self, value: int) -> None:
        self._inner.gap_between_images = int(value)

    @property
    def whiteIsZero(self) -> bool:
        return bool(self._inner.white_is_zero)

    @whiteIsZero.setter
    def whiteIsZero(self, value: bool) -> None:
        self._inner.white_is_zero = bool(value)

    @property
    def intelByteOrder(self) -> bool:
        return bool(self._inner.intel_byte_order)

    @intelByteOrder.setter
    def intelByteOrder(self, value: bool) -> None:
        self._inner.intel_byte_order = bool(value)

    @property
    def compression(self) -> int:
        return int(self._inner.compression)

    @compression.setter
    def compression(self, value: int) -> None:
        self._inner.compression = int(value)

    @property
    def pixelWidth(self) -> float:
        return float(self._inner.pixel_width)

    @pixelWidth.setter
    def pixelWidth(self, value: float) -> None:
        self._inner.pixel_width = float(value)

    @property
    def pixelHeight(self) -> float:
        return float(self._inner.pixel_height)

    @pixelHeight.setter
    def pixelHeight(self, value: float) -> None:
        self._inner.pixel_height = float(value)

    @property
    def pixelDepth(self) -> float:
        return float(self._inner.pixel_depth)

    @pixelDepth.setter
    def pixelDepth(self, value: float) -> None:
        self._inner.pixel_depth = float(value)

    @property
    def unit(self) -> str | None:
        return self._inner.unit

    @unit.setter
    def unit(self, value: str | None) -> None:
        self._inner.unit = value

    @property
    def frameInterval(self) -> float:
        return float(self._inner.frame_interval)

    @frameInterval.setter
    def frameInterval(self, value: float) -> None:
        self._inner.frame_interval = float(value)

    @property
    def samplesPerPixel(self) -> int:
        return int(self._inner.samples_per_pixel)

    @property
    def lutSize(self) -> int:
        return int(self._inner.lut_size)

    @property
    def description(self) -> str | None:
        return self._inner.description

    @property
    def info(self) -> str | None:
        return self._inner.info

    def getBytesPerPixel(self) -> int:
        return int(self._inner.bytes_per_pixel())

    def getFilePath(self) -> str:
        return str(self._inner.file_path())

    def getOffset(self) -> int:
        return int(self._inner.get_offset())

    def getGap(self) -> int:
        return int(self._inner.get_gap())


__all__ = [
    "DirectoryChooser",
    "FileInfo",
    "FileSaver",
    "OpenDialog",
    "Opener",
    "RoiDecoder",
    "RoiEncoder",
    "SaveDialog",
]
