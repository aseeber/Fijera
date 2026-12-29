"""SCAFFOLDING in dialog, TRANSCRIPTION in layout — Qt print dialog and Printable callback for ij/plugin/filter/Printer.java.

`ij1/printer.py` holds the `PlugInFilter` entry point, `Page Setup...` statics, and
`Printer.print` (`:69-79`) without importing `PySide6` (ADR 0002). This module is the
Layer-B / UI half installed onto `ij1/printer.print_listener` by `ui/main_window`:

  * `show_print_dialog_and_paint` implements `PrinterJob.getPrinterJob()`,
    `pj.printDialog()`, and `pj.print()` via `QPrinter`, `QPrintDialog`, `QPageLayout`,
    and `QPainter`.
  * `render_page` transcribes `Printer.print(Graphics, PageFormat, int)` (`:82-152`) in
    IJ1's exact statement order: overlay flatten, unconditional crop (including `:92-94`'s
    indentation bug), `rotateLeft`, scaling / `actualSize` / `center` / scale-to-fit,
    pixel rendering for 8-bit, 16-bit, 32-bit, and RGB images, `drawBorder`, and `label`
    title text at `fontSize`.

Coordinate system
=================
Java `PageFormat` gives `getImageableX/Y/Width/Height` in 1/72-inch **points**, and
`:122-123`'s `actualSize` arithmetic multiplies centimetres by `72 * 0.3937` for the same
unit. `QPrinter` paints at `printer.resolution()` DPI (96 DPI in `ScreenResolution` mode),
so `paint_to_printer` reads `pageLayout().paintRect(QPageLayout.Unit.Point)` and scales the
`QPainter` by `printer.resolution() / 72.0` before calling `render_page`. When
`printer.fullPage()` is false (Qt's default), `QPainter(printer)` already has `(0, 0)` at
`paintRect.topLeft()`, so `page_x=0, page_y=0` avoids double-offsetting the hardware
margin; when `fullPage()` is true, `page_x, page_y` take `paintRect.x(), paintRect.y()`.
"""
from __future__ import annotations

import threading

import numpy as np
import shiboken6
from PySide6.QtCore import QObject, QRect, Qt, QThread, Signal
from PySide6.QtGui import QColor, QImage, QPageLayout, QPageSize, QPainter, QPen
from PySide6.QtPrintSupport import QPrintDialog, QPrinter
from PySide6.QtWidgets import QApplication

from pyfiji.ij1 import (
    byte_processor,
    float_processor,
    image_processor,
    image_properties,
    printer as printer_ij1,
    short_processor,
)
from pyfiji.ij1.image_plus import COLOR_256, COLOR_RGB, GRAY8, GRAY16, GRAY32
from pyfiji.ui.fonts import ij_font

#: `java.awt.print.Printable` constants (`Printer.java:84, 151`).
PAGE_EXISTS = 0
NO_SUCH_PAGE = 1

#: Set by `install`; the main window passed as `QPrintDialog`'s Qt parent.
_parent = None

#: Single GUI-thread bridge for marshalling worker-thread clicks (`executer.do_command`)
#: onto the GUI thread without touching `Marshal` in `ui/command_thread.py`.
_bridge: _PrintBridge | None = None


class _PrintBridge(QObject):
    """AutoConnection hop so `File > Print...` on a worker thread shows `QPrintDialog` on the GUI thread."""

    requested = Signal(object)


def install(main_window=None):
    """Point `ij1/printer.print_listener` at this module's marshalled Qt printer hook."""
    global _parent, _bridge
    _parent = main_window
    if _bridge is None or not shiboken6.isValid(_bridge):
        _bridge = _PrintBridge()
        app = QApplication.instance()
        if app is not None and _bridge.thread() is not app.thread():
            _bridge.moveToThread(app.thread())
        _bridge.requested.connect(_on_requested)
    printer_ij1.print_listener = _show


def _valid_parent():
    return _parent if _parent is not None and shiboken6.isValid(_parent) else None


def _on_requested(payload):
    """GUI-thread slot for `_PrintBridge.requested`."""
    imp, macro_running, box = payload
    try:
        box["printed"] = show_print_dialog_and_paint(
            imp, parent=_valid_parent(), macro_running=macro_running
        )
    except BaseException as exc:
        box["error"] = exc
    finally:
        box["done"].set()


def _show(imp, *, macro_running: bool = False) -> bool:
    """Marshal-safe `print_listener` target installed by `install()`."""
    if _bridge is None or not shiboken6.isValid(_bridge):
        return show_print_dialog_and_paint(
            imp, parent=_valid_parent(), macro_running=macro_running
        )
    box: dict = {"done": threading.Event(), "printed": False, "error": None}
    _bridge.requested.emit((imp, macro_running, box))
    if _bridge.thread() is QThread.currentThread() and not box["done"].is_set():
        raise RuntimeError(
            "_PrintBridge.requested was emitted on its own thread and nothing "
            "received it; ui/printer_qt.install has not connected cleanly"
        )
    box["done"].wait()
    if box["error"] is not None:
        raise box["error"]
    return bool(box["printed"])


def _plane_to_qimage(ip: image_processor.Plane) -> QImage:
    """Convert an `image_processor.Plane` (`ip.createImage()`, `Printer.java:108`) to an owned `QImage`."""
    w, h = ip.width, ip.height
    if w <= 0 or h <= 0:
        return QImage()
    if ip.image_type == COLOR_RGB:
        arr = np.ascontiguousarray(ip.pixels, dtype=np.uint32)
        return QImage(arr.data, w, h, arr.strides[0], QImage.Format.Format_RGB32).copy()

    lo, hi = ip.range()
    if ip.image_type == GRAY32:
        disp = float_processor.to_display(ip.pixels, lo, hi)
    elif ip.image_type == GRAY16:
        disp = short_processor.to_display(ip.pixels, lo, hi)
    elif ip.image_type in (GRAY8, COLOR_256):
        disp = byte_processor.to_display(ip.pixels, lo, hi)
    else:
        raise NotImplementedError(f"Unsupported image type for printing: {ip.image_type}")

    if ip.palette is not None:
        rgb = np.asarray(ip.palette)[np.asarray(disp, dtype=np.intp)]
        argb = (
            0xFF000000
            | (rgb[..., 0].astype(np.uint32) << 16)
            | (rgb[..., 1].astype(np.uint32) << 8)
            | rgb[..., 2].astype(np.uint32)
        ).astype(np.uint32)
        arr = np.ascontiguousarray(argb)
        return QImage(arr.data, w, h, arr.strides[0], QImage.Format.Format_RGB32).copy()

    arr = np.ascontiguousarray(disp, dtype=np.uint8)
    return QImage(arr.data, w, h, arr.strides[0], QImage.Format.Format_Grayscale8).copy()


def render_page(
    qp: QPainter,
    imp,
    *,
    page_x: float = 0.0,
    page_y: float = 0.0,
    page_width: float,
    page_height: float,
    page_index: int = 0,
) -> int:
    """`Printer.print(Graphics, PageFormat, int)` (`Printer.java:82-152`) onto a `QPainter`.

    Statements execute in IJ1's exact order, including `:92-94`'s unconditional crop
    outside the `if (printSelection && roi!=null && roi.isArea())` guard and `:111`'s
    `pageWidth - dstWidth < fontSize + 5` title-offset check.
    """
    if page_index != 0:                                         # :84
        return NO_SUCH_PAGE
    roi = imp.roi                                               # :85
    imp2 = imp                                                  # :86
    if imp2.overlay is not None and not imp2.get_hide_overlay():  # :87
        imp2.delete_roi()                                       # :88
        imp2 = imp2.flatten()                                   # :89
    ip = imp2.processor()                                       # :91
    rect = None
    if printer_ij1.PRINT_SELECTION and roi is not None and roi.is_area():  # :92
        rect = roi.bounds_rect()                                # :93
    ip = image_processor.crop(ip, rect)                         # :94 (outside the if)
    if printer_ij1.ROTATE:                                      # :95
        ip = image_processor.rotate_left(ip)                    # :96
    width = ip.width                                            # :97
    height = ip.height                                          # :98
    margin = 1 if printer_ij1.DRAW_BORDER else 0                # :99-100
    scale = printer_ij1.SCALING / 100.0                         # :101
    dst_width = int(width * scale)                              # :102
    dst_height = int(height * scale)                            # :103
    px = int(page_x)                                            # :104
    py = int(page_y)                                            # :105
    dst_x = px + margin                                         # :106
    dst_y = py + margin                                         # :107
    qimg = _plane_to_qimage(ip)                                 # :108
    pw = float(page_width) - 2 * margin                         # :109
    ph = float(page_height) - 2 * margin                        # :110
    font_size = printer_ij1.FONT_SIZE
    label = printer_ij1.PRINT_TITLE
    if label and pw - dst_width < font_size + 5:                # :111
        dst_y += font_size + 5                                  # :112
        ph -= font_size + 5                                     # :113
    if printer_ij1.ACTUAL_SIZE:                                 # :115
        cal = imp.calibration                                   # :116
        unit_index = image_properties.get_unit_index(cal.get_unit())  # :117
        if unit_index != image_properties.OTHER_UNIT:           # :118
            units_per_cm = image_properties.get_units_per_cm(unit_index)  # :119
            width_in_cm = width * cal.pixel_width / units_per_cm          # :120
            height_in_cm = height * cal.pixel_height / units_per_cm       # :121
            dst_width = int((width_in_cm * (72 * 0.3937)) * scale)        # :122
            dst_height = int((height_in_cm * (72 * 0.3937)) * scale)      # :123
        if printer_ij1.CENTER and dst_width < pw and dst_height < ph:     # :125
            dst_x = int(dst_x + (pw - dst_width) / 2)                     # :126
            dst_y = int(dst_y + (ph - dst_height) / 2)                    # :127
    elif dst_width > pw or dst_height > ph:                     # :129
        hscale = pw / dst_width                                 # :131
        vscale = ph / dst_height                                # :132
        scale2 = hscale if hscale <= vscale else vscale         # :133
        dst_width = int(dst_width * scale2)                     # :134
        dst_height = int(dst_height * scale2)                   # :135
    elif printer_ij1.CENTER:                                    # :136
        dst_x = int(dst_x + (pw - dst_width) / 2)               # :137
        dst_y = int(dst_y + (ph - dst_height) / 2)              # :138

    if not qimg.isNull() and dst_width > 0 and dst_height > 0:
        qp.drawImage(
            QRect(dst_x, dst_y, dst_width, dst_height),
            qimg,
            QRect(0, 0, width, height),
        )                                                       # :140-143
    if printer_ij1.DRAW_BORDER:                                 # :144
        qp.setPen(QPen(QColor(0, 0, 0), 1))
        qp.setBrush(Qt.BrushStyle.NoBrush)
        qp.drawRect(dst_x - 1, dst_y - 1, dst_width + 1, dst_height + 1)  # :145
    if label:                                                   # :146
        qp.setFont(ij_font(font_size))                          # :147
        qp.setPen(QColor(0, 0, 0))                              # :148
        qp.drawText(px + 5, py + font_size, imp.title)          # :149
    return PAGE_EXISTS                                          # :151


def paint_to_printer(printer: QPrinter, imp, *, page_index: int = 0) -> int:
    """Open a `QPainter` on `printer`, scale from points (72 DPI) to device DPI, and call `render_page`."""
    page_layout = printer.pageLayout()
    paint_rect = page_layout.paintRect(QPageLayout.Unit.Point)
    if paint_rect.width() <= 0 or paint_rect.height() <= 0:
        size_pts = page_layout.pageSize().sizePoints()
        if size_pts.width() <= 0 or size_pts.height() <= 0:
            size_pts = QPageSize(QPageSize.PageSizeId.Letter).sizePoints()
        pw, ph = float(size_pts.width()), float(size_pts.height())
        px, py = 0.0, 0.0
    else:
        pw, ph = float(paint_rect.width()), float(paint_rect.height())
        if printer.fullPage():
            px, py = float(paint_rect.x()), float(paint_rect.y())
        else:
            px, py = 0.0, 0.0

    qp = QPainter()
    if not qp.begin(printer):
        raise OSError("QPainter.begin(QPrinter) failed")
    try:
        dpi_scale = printer.resolution() / 72.0
        if dpi_scale != 1.0:
            qp.scale(dpi_scale, dpi_scale)
        return render_page(
            qp,
            imp,
            page_x=px,
            page_y=py,
            page_width=pw,
            page_height=ph,
            page_index=page_index,
        )
    finally:
        qp.end()


def show_print_dialog_and_paint(
    imp,
    *,
    parent=None,
    printer: QPrinter | None = None,
    macro_running: bool = False,
) -> bool:
    """`Printer.print(ImagePlus)` Qt backend (`Printer.java:70-79`): `QPrintDialog` + `paint_to_printer`."""
    if printer is None:
        printer = QPrinter()
    if not macro_running:                                       # :73
        dlg = QPrintDialog(printer, parent)
        if dlg.exec() != QPrintDialog.DialogCode.Accepted:
            return False
    paint_to_printer(printer, imp)                              # :75
    return True
