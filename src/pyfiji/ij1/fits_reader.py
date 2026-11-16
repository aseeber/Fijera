"""TRANSCRIPTION — ij/plugin/FITS_Reader.java, both classes (191 lines).

`Opener.openImage` routes `FITS` (`getFileType` on `.fits` / `.fts` / `.fits.gz` or
`SIMPLE` magic bytes) here (`Opener.java:364-365`). `File ▸ Save As ▸ FITS...` writes via
`ij1/fits_writer.py`, and this module reads those files — as well as multi-frame (`NAXIS3`)
and gzipped (`.gz`) FITS files — through `FileOpener` and `ImageReader`.

VERTICAL ORIENTATION AND 16-BIT OFFSET
=======================================
FITS stores pixel rows bottom-to-top (`fits_writer.write_data` reverses each plane on the
way out), so `FITS_Reader` defaults `flip_images = True` and flips every decoded plane
vertically (`FITS_Reader.java:34-45`).

Unsigned 16-bit images are written by `FITS_Writer` as big-endian signed 16-bit samples
XORed with `0x8000` (`BITPIX = 16`, `BSCALE = 1.0`, `BZERO = 32768.0`). `ImageReader`
decodes `GRAY16_SIGNED` by adding `32768` back to unsigned `uint16`, and `FileOpener`
attaches a `-32768` signed-16-bit density calibration; `:48-49` clears that calibration
when `bscale == 1.0` and `bzero == 32768.0`, recovering exact `GRAY16` pixels and uncalibrated
gray values.

NOT TRANSCRIBED, one menu-dialog path:

* **The `"flip"` toggle / `Prefs` startup option** is exposed as `FITS_Reader.flip_images`
  and `FITS_Reader.set_flip_images`, matching `:59-61`; `run()` itself does not show an
  image window (PyFiji has no GUI window manager, `:53`).
"""
from __future__ import annotations

import gzip
import os
import pathlib

from pyfiji.ij1 import calibration as cal_mod, file_info as fi_mod
from pyfiji.ij1.file_opener import FileOpener
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.open_dialog import OpenDialog


class FITS_Reader:
    """ij.plugin.FITS_Reader, FITS_Reader.java:16-63."""

    #: `FITS_Reader.java:17` — `private static boolean flipImages = true;`
    flip_images: bool = True

    def __init__(self) -> None:
        self._imp = None

    @staticmethod
    def set_flip_images(flip: bool) -> None:
        """FITS_Reader.flipImages(boolean), FITS_Reader.java:59-61."""
        FITS_Reader.flip_images = bool(flip)

    def get_image_plus(self):
        """Return the last opened ImagePlus, or None if opening failed or was cancelled."""
        return self._imp

    def run(self, arg: str | os.PathLike | None = None):
        """FITS_Reader.run(String), FITS_Reader.java:19-57."""
        if arg is None or str(arg) == "":
            od = OpenDialog("Open FITS...", "")                 # :20
            directory = od.get_directory()                        # :21
            file_name = od.get_file_name()                        # :22
            if file_name is None:                                 # :23
                return None                                       # :24
        else:
            p = pathlib.Path(arg)
            parent = str(p.resolve().parent)
            directory = parent if parent.endswith((os.sep, "/")) else parent + os.sep
            file_name = p.name

        IJ.show_status(f"Opening: {directory}{file_name}")        # :25
        fd = FitsDecoder(directory, file_name)                    # :26
        fi = None                                                 # :27
        try:                                                      # :28
            fi = fd.get_info()                                    # :29
        except OSError:                                           # :30
            fi = None
        if fi is not None and fi.width > 0 and fi.height > 0 and fi.offset > 0:   # :31
            fo = FileOpener(fi)                                   # :32
            imp = fo.open_image()                                 # :33
            if imp is None:
                IJ.show_status("")
                return None
            if FITS_Reader.flip_images:                           # :34-45
                imp.planes._arr[:] = imp.planes._arr[:, :, :, ::-1, :]
            cal = imp.calibration                                 # :47
            if (fi.file_type == fi_mod.GRAY16_SIGNED
                    and fd.bscale == 1.0
                    and fd.bzero == 32768.0):                     # :48
                cal.set_function(cal_mod.NONE, None, "Gray Value")  # :49
            imp.info = fd.get_header_info()                       # :51
            imp.file_info = fi                                    # :52
            self._imp = imp
            IJ.show_status("")                                    # :56
            return imp
        IJ.error("This does not appear to be a FITS file.")       # :55
        IJ.show_status("")                                        # :56
        return None


class FitsDecoder:
    """FitsDecoder, FITS_Reader.java:65-191."""

    def __init__(self, directory: str, file_name: str) -> None:
        self.directory = directory                                # :72
        self.file_name = file_name                                # :73
        self._info: list[str] = []                                # :68
        self.bscale: float = 0.0                                  # :69
        self.bzero: float = 0.0                                   # :69

    def get_info(self) -> fi_mod.FileInfo | None:
        """FitsDecoder.getInfo(), FITS_Reader.java:76-166."""
        fi = fi_mod.FileInfo(                                     # :77-83
            file_format=fi_mod.FITS,
            file_name=self.file_name,
            directory=self.directory,
            width=0,
            height=0,
            offset=0,
        )
        full_path = os.path.join(self.directory, self.file_name)
        if self.file_name.lower().endswith(".gz"):                # :86
            stream = gzip.open(full_path, "rb")
        else:
            stream = open(full_path, "rb")                        # :85

        with stream as f:
            line = _read_card(f)                                  # :88
            if line is None:
                return None
            self._info.append(line + "\n")                        # :89
            if not line.startswith("SIMPLE"):                     # :90
                return None                                       # :91
            count = 1                                             # :92
            while True:                                           # :93
                count += 1                                        # :94
                line = _read_card(f)                              # :95
                if line is None:
                    return None
                self._info.append(line + "\n")                    # :96

                index = line.find("=")                            # :99
                comment_index = line.find("/", index) if index >= 0 else -1  # :102
                if comment_index < 0:                             # :103
                    comment_index = len(line)                     # :104

                if index >= 0:                                    # :109
                    key = line[:index].strip()                    # :110
                    value = line[index + 1:comment_index].strip()  # :111
                else:
                    key = line.strip()                            # :113
                    value = ""                                    # :114

                if key == "END":                                  # :118
                    break

                if key == "BITPIX":                               # :121
                    bits_per_pixel = int(value)                   # :122
                    if bits_per_pixel == 8:                       # :123
                        fi.file_type = fi_mod.GRAY8               # :124
                    elif bits_per_pixel == 16:                    # :125
                        fi.file_type = fi_mod.GRAY16_SIGNED       # :126
                    elif bits_per_pixel == 32:                    # :127
                        fi.file_type = fi_mod.GRAY32_INT          # :128
                    elif bits_per_pixel == -32:                   # :129
                        fi.file_type = fi_mod.GRAY32_FLOAT        # :130
                    elif bits_per_pixel == -64:                   # :131
                        fi.file_type = fi_mod.GRAY64_FLOAT        # :132
                    else:
                        IJ.error(                                 # :134
                            "BITPIX must be 8, 16, 32, -32 (float) or -64 (double)."
                        )
                        return None                               # :136
                elif key == "NAXIS1":                             # :138
                    fi.width = int(value)                         # :139
                elif key == "NAXIS2":                             # :140
                    fi.height = int(value)                        # :141
                elif key == "NAXIS3":                             # :142
                    fi.n_images = int(value)                      # :143
                elif key == "BSCALE":                             # :144
                    self.bscale = float(value)                    # :145
                elif key == "BZERO":                              # :146
                    self.bzero = float(value)                     # :147
                elif key == "CDELT1":                             # :148
                    fi.pixel_width = float(value)                 # :149
                elif key == "CDELT2":                             # :150
                    fi.pixel_height = float(value)                # :151
                elif key == "CDELT3":                             # :152
                    fi.pixel_depth = float(value)                 # :153
                elif key == "CTYPE1":                             # :154
                    fi.unit = value                               # :155

                if count > 360 and fi.width == 0:                 # :157
                    return None                                   # :158

        if fi.pixel_width == 1.0 and fi.pixel_depth == 1:         # :160
            fi.unit = "pixel"                                     # :161
        fi.offset = 2880 + 2880 * (((count * 80) - 1) // 2880)    # :164
        return fi                                                 # :165

    def get_header_info(self) -> str:
        """FitsDecoder.getHeaderInfo(), FITS_Reader.java:187-189."""
        return "".join(self._info)


def _read_card(f) -> str | None:
    """Read one 80-byte FITS header card (`FitsDecoder.getString(80)`, :168-174)."""
    chunks: list[bytes] = []
    remaining = 80
    while remaining > 0:
        chunk = f.read(remaining)
        if not chunk:
            return None
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks).decode("latin-1")


def run(path: str | os.PathLike) -> object:
    """Module entry point matching `IJ.runPlugIn("ij.plugin.FITS_Reader", path)`."""
    return FITS_Reader().run(path)
