"""SCAFFOLDING — the image canvas, standing in for ij.gui.ImageCanvas.

Paints one 2D slice at a time. That is not a simplification pending a data model:
ij1's canvas paints a single slice by construction — ImagePlus.getImage() returns
the current slice even for a hyperstack — so this contract survived the data model
arriving (ADR 0007) and survives the type changing under it (#29).

**It takes an `ImagePlus`, not an array.** It used to take a bare `uint16` plane,
which was fine while nothing could change an image's type; `Image ▸ Type ▸ 8-bit`
can, so the canvas has to be able to ask what type it is now. The bytes to draw
come from `imp.display_image()`, which does the per-type dispatch in the
transcription layer.

**And the buffer format is per type, which is #63's half of the work.** This used to
build every `QImage` as `Format_Grayscale8` — one buffer format for one kind of pixel —
so a colour image could be read and not shown, and the failure was a `NotImplementedError`
rather than a wrong picture. ij1 gets the format from the `ColorModel` its processor
wraps the buffer in, and there are exactly two of those on this path
(`ImagePlus.INDEX_COLOR_MODEL` / `DIRECT_COLOR_MODEL`), so `QIMAGE_FORMAT` is a
two-row table and not a branch.

WHAT THAT LEAVES OPEN, deliberately and by name:

* **The palette.** `Format_Grayscale8` draws the *index* as the grey, which is right
  only while the `IndexColorModel` is the ramp `getDefaultColorModel` builds. It is not
  the ramp for a `COLOR_256` image, for `blobs.gif`'s inverting LUT, or for any channel
  of a composite — `Format_Indexed8` with `setColorTable` is the shape that fixes it.
  The gap predates #63 and is wider than it: `ij1/composite_image.py` names it for the
  blend and `docs/wayfinder/composite-image.md` for the LUT. Recorded here too because
  this is now the line of code that decides it.
* **The status bar's `value=`.** `ImageCanvas` shows an RGB pixel as `r,g,b` and a
  calibrated one through `ImagePlus.getValueAsString`; `mouseMoveEvent` below prints the
  raw sample, so a colour image reads `value=4283782485`. Wrong, visible, and a
  different transcription — `getValueAsString` carries the calibration function with it.
"""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
from PySide6.QtCore import QPoint, QRect, Qt, QTimer
from PySide6.QtGui import QColor, QFontMetrics, QImage, QPainter, QPen, QPixmap, QPolygon
from PySide6.QtWidgets import QWidget

from pyfiji.ij1 import (
    awt_listener,
    composite_image,
    image_canvas,
    image_plus,
    recorder,
    rect_tool_options,
    roi,
    roi_decoder,
    text_roi,
    toolbar as image_canvas_toolbar,
    wand_tool_options,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ui import awt_events
from pyfiji.ui.awt_events import dispatch
from pyfiji.ui.fonts import ij_font
from pyfiji.ui.painter import QtPainter

#: Which Qt buffer format each of ij1's two drawn colour models is.
#:
#: `Format_RGB32` is `0xffRRGGBB` in a 32-bit native-endian word, which is exactly
#: `DirectColorModel(24, 0xff0000, 0xff00, 0xff)` over an `int[]` — same masks, same
#: word, and Qt ignores the top byte just as `hasAlpha()==false` does. So the packed
#: array goes to Qt untouched, which is the point: `ColorProcessor.createBufferedImage`
#: does not copy either.
#:
#: **Not `Format_ARGB32`.** That one *blends* the top byte, so a pixel whose alpha the
#: reader left at something other than 0xff would come out translucent over the widget
#: rather than opaque — a difference no digest of the buffer can see, because the buffer
#: is identical and only the compositing differs.
QIMAGE_FORMAT = {
    image_plus.INDEX_COLOR_MODEL: QImage.Format_Grayscale8,
    image_plus.DIRECT_COLOR_MODEL: QImage.Format_RGB32,
}


def effective_dpr(widget) -> float:
    """Return the widget or paint device's pixel ratio, clamped to ``>= 1.0``.

    Safe on headless/offscreen Qt backends and test doubles where
    ``devicePixelRatioF()`` may be absent, zero, negative, or non-finite.
    """
    if widget is None:
        return 1.0
    getter = getattr(widget, "devicePixelRatioF", None)
    if getter is None:
        getter = getattr(widget, "devicePixelRatio", None)
    if getter is None:
        return 1.0
    try:
        dpr = float(getter())
    except (TypeError, ValueError):
        return 1.0
    if not math.isfinite(dpr) or dpr < 1.0:
        return 1.0
    return dpr


class Canvas(QWidget):
    def __init__(self, win, imp):
        super().__init__()
        self.win = win
        self.imp = imp
        self.ih, self.iw = imp.height, imp.width
        #: `ImageCanvas`'s own fields, in `ij1/` where the arithmetic is (#295).
        #: `Image ▸ Zoom`'s eight rows read and write these through
        #: `imp.get_canvas()`, so a magnification the menu set and one the wheel set
        #: are the same number in the same place. `mag` and `src` below are views on
        #: it: five methods here and one in `ui/image_window.py` spell them, and
        #: renaming those would be churn against a rule that has not moved.
        self.state = image_canvas.ImageCanvas(imp, win, imp.width, imp.height)
        self._drag_from = None
        self._drag_tool = None
        self._drag_mode = None
        self._active_handle = -1
        self._move_base_roi = None
        self._resize_base_roi = None
        self._free_pts = None
        self._scroll_start = None
        self._space_down = False
        self._text_placeholder = False
        self._qimg = None
        #: `ImageCanvas.pressTimer` (`:89`) and the two values its `TimerTask` closes over
        #: at the press — `roi1` and `cursorLoc` (`:1240-1246`). A `QTimer` rather than
        #: `singleShot` for the one reason ij1 keeps a field: `mouseReleased` has to be able
        #: to cancel it (`:1600-1602`), and a fired-and-forgotten single shot is a long
        #: click that always happens.
        self._press_timer = None
        self._press_roi = None
        self._press_cursor = None
        self._press_click = None
        #: `ImageCanvas.xMouse`/`yMouse`, which `getCursorLoc` returns (`:595-597`) — the
        #: last position in **image** coordinates, so a wander inside one pixel is not a
        #: move. Written by `mouseMoveEvent`, read by the long click's own test **and**
        #: by `Zoom.run`, which is why the pair lives on `state` since #295 and this is
        #: a view onto it.
        self._rebuild()
        self.setMouseTracking(True)

    # -- the two views onto `state` ---------------------------------------
    # `mag` and `src` were this widget's own fields until #295 moved the arithmetic
    # into `ij1/image_canvas.ImageCanvas`. They stay as properties rather than being
    # renamed at every read: `src` in particular is **mutated in place** by `pan`, and
    # the property returns the state's own list so that keeps working.
    @property
    def mag(self):
        return self.state.magnification

    @mag.setter
    def mag(self, value):
        self.state.magnification = value

    @property
    def src(self):
        return self.state.src_rect

    @property
    def roi(self):
        """Image coordinates ``(x, y, w, h)`` of ``self.imp.roi``, or ``None``."""
        if self.imp.roi is None:
            return None
        return self.imp.roi.bounds_rect()

    @roi.setter
    def roi(self, value):
        if value is None:
            self.imp.set_roi(None, update_display=False)
        elif isinstance(value, roi.Roi):
            self.imp.set_roi(value, update_display=False)
        else:
            x, y, w, h = value
            self.imp.set_roi(
                roi.Roi(x=int(x), y=int(y), width=int(w), height=int(h)),
                update_display=False,
            )

    @property
    def _cursor(self):
        return self.state.get_cursor_loc()

    @_cursor.setter
    def _cursor(self, value):
        self.state.x_mouse, self.state.y_mouse = value

    def _rebuild(self):
        """Rebuild the drawn bytes from the image's current type, range, mode, and LUT.

        For 16-bit this is a LUT rewrite and never a pixel change (trap #2) — the
        source samples are untouched, so widening the range recovers everything.
        **After a conversion it is a pixel change**, because the conversion already
        rewrote the samples; that is the whole point of `Image ▸ Type ▸ 8-bit` and
        why this has to be re-run rather than merely repainted.

        The **format** can move too, not just the bytes: `Image ▸ Type ▸ 8-bit` on an RGB
        image takes the buffer from 4 bytes per pixel to 1, a `COMPOSITE`-mode multi-channel
        image blends into packed `Format_RGB32`, and any non-default palette (custom LUT,
        inverted LUT, `COLOR`-mode channel LUT, or painted threshold overlay) renders via
        `Format_Indexed8` + `setColorTable`, while default grayscale images stay on
        `QIMAGE_FORMAT[INDEX_COLOR_MODEL]` (`Format_Grayscale8`).
        """
        if (self.imp.composite
                and self.imp.display_mode == composite_image.COMPOSITE):
            rgb = composite_image.update_image(self.imp)
            disp = np.ascontiguousarray(rgb)
            self._disp = disp
            self._qimg = QImage(disp.data, self.iw, self.ih, disp.strides[0],
                                QIMAGE_FORMAT[image_plus.DIRECT_COLOR_MODEL])
            return
        pixels, color_model = self.imp.display_image()
        disp = np.ascontiguousarray(pixels)
        self._disp = disp                     # keep the buffer alive for QImage
        if color_model == image_plus.INDEX_COLOR_MODEL:
            if self.imp.base_color_model is not None:
                cm = self.imp.color_model
            elif (self.imp.composite
                  and self.imp.display_mode == composite_image.COLOR):
                cm = self.imp.luts[self.imp.position[0] - 1]
            else:
                cm = self.imp.color_model
            if cm is not None and not cm.is_default():
                pal = cm.palette
                if cm.is_grayscale():
                    if disp.dtype == np.uint8 and len(pal) >= 256:
                        disp = np.ascontiguousarray(pal[:, 0][disp])
                    else:
                        disp = np.ascontiguousarray(pal[np.clip(disp, 0, len(pal) - 1), 0])
                    self._disp = disp
                    self._qimg = QImage(disp.data, self.iw, self.ih, disp.strides[0],
                                        QIMAGE_FORMAT[color_model])
                    return
                pal_key = (len(pal), pal.tobytes())
                cached_key = getattr(cm, "_qt_color_table_key", None)
                if cached_key == pal_key:
                    table = cm._qt_color_table
                else:
                    table = [
                        (0xFF << 24) | (int(r) << 16) | (int(g) << 8) | int(b)
                        for r, g, b in pal
                    ]
                    if len(table) < 256:
                        table.extend([0xFF000000] * (256 - len(table)))
                    cm._qt_color_table_key = pal_key
                    cm._qt_color_table = table
                qimg = QImage(disp.data, self.iw, self.ih, disp.strides[0],
                              QImage.Format_Indexed8)
                qimg.setColorTable(table)
                self._qimg = qimg
                return
        self._qimg = QImage(disp.data, self.iw, self.ih, disp.strides[0],
                            QIMAGE_FORMAT[color_model])

    def refresh_pixels(self):
        """Re-read the image after a command changed it, and repaint."""
        self.ih, self.iw = self.imp.height, self.imp.width
        # `ImageCanvas.setSourceRect`'s `:139-140` is where ij1 re-reads the image's
        # size; a command that resized the image (`Image ▸ Crop`) is the case, and the
        # zoom ladder reads `image_width`/`image_height` on every step.
        self.state.image_width, self.state.image_height = self.iw, self.ih
        self._rebuild()
        self.update()

    def fit(self, dst_w, dst_h):
        """`ImageCanvas.setSize`, ImageCanvas.java:188-192 — both halves.

        `super.setSize` is the widget's and the two fields are the state's, which is
        the split `image_canvas.ImageCanvas.set_size` names. Called both ways round:
        by the window at construction (widget first) and by `_geometry_changed` after
        a zoom step has already moved the state (state first, idempotently).
        """
        self.state.set_size(dst_w, dst_h)
        self.setFixedSize(dst_w, dst_h)

    def render_to_image(
        self,
        dpr: float | None = None,
        image_format: QImage.Format = QImage.Format_RGB32,
    ) -> QImage:
        """Render this canvas into a HiDPI-aware backing ``QImage`` snapshot.

        Logical dimensions match the widget's ``(width, height)``; physical
        pixel dimensions are ``round(width * dpr) x round(height * dpr)`` with
        ``setDevicePixelRatio(dpr)`` applied whenever ``dpr > 1.0`` so Qt
        rasterises vector ROIs and overlays crisply at native DPR.
        """
        target_dpr = effective_dpr(self) if dpr is None else float(dpr)
        if not math.isfinite(target_dpr) or target_dpr < 1.0:
            target_dpr = 1.0
        lw = max(1, int(self.width()))
        lh = max(1, int(self.height()))
        pw = max(1, round(lw * target_dpr))
        ph = max(1, round(lh * target_dpr))
        img = QImage(pw, ph, image_format)
        if target_dpr > 1.0:
            img.setDevicePixelRatio(target_dpr)
        img.fill(0)
        self.render(img)
        return img

    def render_to_pixmap(self, dpr: float | None = None) -> QPixmap:
        """Render this canvas into a HiDPI-aware ``QPixmap`` snapshot."""
        img = self.render_to_image(dpr=dpr)
        pix = QPixmap.fromImage(img)
        if img.devicePixelRatio() > 1.0:
            pix.setDevicePixelRatio(img.devicePixelRatio())
        return pix

    def paintEvent(self, _):
        qp = QPainter(self)
        # Smooth zooming OUT, nearest-neighbour zooming IN (and at 1.0) so
        # microscopy pixels stay crisp across every display DPR (1.0-2.0).
        smooth = bool(self.mag < 1.0 and image_canvas.SMOOTH_BELOW_1X)
        qp.setRenderHint(QPainter.SmoothPixmapTransform, smooth)
        sx, sy, sw, sh = self.src
        dw = int(sw * self.mag + 0.5)
        dh = int(sh * self.mag + 0.5)
        qp.drawImage(QRect(0, 0, dw, dh), self._qimg, QRect(sx, sy, sw, sh))
        overlay = getattr(self.imp, "overlay", None)
        if overlay and not self.imp.get_hide_overlay():
            self._paint_overlay(qp, overlay)
        show_all = getattr(self.state, "show_all_list", None)
        if show_all:
            self._paint_overlay(qp, show_all)
        if self.imp.roi is not None:
            self._paint_roi(qp, self.imp.roi)
        if sw < self.iw or sh < self.ih:
            self._zoom_indicator(qp)

    def _paint_overlay(self, qp, overlay):
        """Paint non-destructive overlay ROIs and optional labels in logical canvas coordinates.

        Follows ``ImageCanvas.drawOverlay`` (``ImageCanvas.java:294-374``), ``initGraphics``
        (``:380-408``), and ``drawRoiLabel`` (``:436-502``): overlay elements paint below the
        active selection and without resize handles, rasterised crisply at the paint device's
        native DPR, and draw index/name labels when ``overlay.get_draw_labels()`` is true.
        """
        single = self.imp.stack_size() == 1
        current = self.imp.position
        draw_labels = bool(
            overlay.get_draw_labels() if hasattr(overlay, "get_draw_labels") else False
        )
        draw_names = draw_labels and bool(
            overlay.get_draw_names() if hasattr(overlay, "get_draw_names") else False
        )
        draw_backgrounds = bool(
            overlay.get_draw_backgrounds() if hasattr(overlay, "get_draw_backgrounds") else False
        )
        label_color = (
            overlay.get_label_color() if hasattr(overlay, "get_label_color") else None
        )
        if label_color is None:
            label_color = (255, 255, 255)
        if draw_backgrounds:
            brightness = (label_color[0] + label_color[1] + label_color[2]) / 3.0
            if tuple(label_color[:3]) == (0, 255, 0):
                brightness = 255.0
            bg_color = (255, 255, 255) if brightness <= 85 else (0, 0, 0)
        else:
            bg_color = None
        ovl_font = (
            overlay.get_label_font() if hasattr(overlay, "get_label_font") else None
        )
        scalable = bool(
            overlay.scalable_labels() if hasattr(overlay, "scalable_labels") else False
        )
        self.state.label_rects = [None] * len(overlay) if draw_labels else None
        font_cache: dict[tuple[int, bool], tuple] = {}
        sx0, sy0, sw, sh = self.src
        mag = self.mag if self.mag > 0 else 1.0
        do_cull = sw > 0 and sh > 0 and len(overlay) > 32
        if do_cull:
            cull_margin = max(16.0, 64.0 / mag)
            vx0 = sx0 - cull_margin
            vy0 = sy0 - cull_margin
            vx1 = sx0 + sw + cull_margin
            vy1 = sy0 + sh + cull_margin
        for i, element in enumerate(overlay):
            if not single and not image_canvas.ImageCanvas._on_this_plane(
                    element, current):
                continue
            if do_cull and getattr(element, "sub_type", 0) != roi.SUBTYPE_TEXT:
                rx, ry, rw, rh = element.bounds_rect()
                x_lo, x_hi = (rx, rx + rw) if rw >= 0 else (rx + rw, rx)
                y_lo, y_hi = (ry, ry + rh) if rh >= 0 else (ry + rh, ry)
                sw_pad = float(getattr(element, "stroke_width", 0.0) or 0.0)
                if (
                    x_hi + sw_pad < vx0
                    or x_lo - sw_pad > vx1
                    or y_hi + sw_pad < vy0
                    or y_lo - sw_pad > vy1
                ):
                    continue
            self._paint_roi(qp, element, show_handles=False)
            if draw_labels:
                self._paint_overlay_label(
                    qp, i, element, draw_names=draw_names,
                    label_color=label_color, bg_color=bg_color,
                    ovl_font=ovl_font, scalable=scalable,
                    font_cache=font_cache,
                )

    def _paint_overlay_label(
        self, qp, index, element, *, draw_names, label_color, bg_color, ovl_font, scalable,
        font_cache=None,
    ):
        """Paint one overlay ROI label onto ``qp`` (`ImageCanvas.drawRoiLabel`, `:436-502`)."""
        if getattr(element, "is_cursor", False):
            return
        label = element.name if draw_names else str(index + 1)
        if label is None:
            return
        point_roi = element.type == roi.POINT
        rx, ry, rw, rh = element.bounds_rect()
        mag = self.mag
        x = image_canvas.screen_x(self.src[0], rx, mag)
        y = image_canvas.screen_x(self.src[1], ry, mag)
        width = int(rw * mag)
        height = int(rh * mag)
        size = 12 if (width > 40 or height > 40) else 9
        point_size = 0
        cross_size = 0
        if point_roi:
            point_size = int(getattr(element, "point_size", 1))
            if point_size in (0, 1):
                size = 9
            elif point_size in (2, 3):
                size = 10
            elif point_size == 4:
                size = 12
            cross_size = point_size + 10 + 2 * point_size
        bold = False
        scaled_font_size = None
        if ovl_font is not None:
            _, style, fsize = image_canvas._unpack_font(ovl_font)
            bold = style in ("BOLD", 1)
            eff = float(fsize) * mag if (scalable and mag != 1.0) else float(fsize)
            size = max(1, int(eff))
            scaled_font_size = eff
        fkey = (size, bold)
        if font_cache is not None and fkey in font_cache:
            qfont, fm = font_cache[fkey]
        else:
            qfont = ij_font(size, bold=bold)
            fm = QFontMetrics(qfont)
            if font_cache is not None:
                font_cache[fkey] = (qfont, fm)
        w = fm.horizontalAdvance(label)
        h = fm.ascent() + fm.descent()
        x = x + int(width / 2) - int(w / 2)
        y = y + int(height / 2) + max(int(size / 2), 6)
        xoffset = (6 + point_size) if point_roi else 0
        yoffset = (h - 6 + point_size) if point_roi else 0
        qp.save()
        try:
            qp.setFont(qfont)
            if scaled_font_size is not None and scaled_font_size > 12:
                qp.setRenderHint(QPainter.TextAntialiasing, True)
            if bg_color is not None:
                h2 = int(h * 0.8) if (scaled_font_size is not None and scaled_font_size > 14) else h
                qp.setPen(Qt.NoPen)
                qp.setBrush(QColor(*bg_color))
                qp.drawRoundedRect(
                    x - 1 + xoffset, y - h2 + 2 + yoffset,
                    w + 1, max(1, h2 - 2), 2.5, 2.5,
                )
            if self.state.label_rects is not None and index < len(self.state.label_rects):
                if point_roi:
                    x2 = image_canvas.screen_x(self.src[0], rx, mag)
                    y2 = image_canvas.screen_x(self.src[1], ry, mag)
                    cs2 = cross_size // 2
                    self.state.label_rects[index] = (x2 - cs2, y2 - cs2, cross_size, cross_size)
                else:
                    self.state.label_rects[index] = (x - 3, y - h + 1, w + 4, h)
            qp.setPen(QColor(*label_color))
            qp.drawText(x + xoffset, y - 2 + yoffset, label)
        finally:
            qp.restore()

    @staticmethod
    def _draw_handle(qp, hx, hy, outer, inner):
        x = int(hx) - outer // 2
        y = int(hy) - outer // 2
        qp.fillRect(x, y, outer, outer, QColor(*roi.HANDLE_OUTER))
        off = (outer - inner) // 2
        qp.fillRect(x + off, y + off, inner, inner, QColor(*roi.HANDLE_INNER))

    @staticmethod
    def _line_handle_size(length, mag):
        """``Roi.drawHandle`` line branch (``Roi.java:1441-1444``)."""
        size = length * mag
        if size > 150:
            return 7, 5
        if size > 50:
            return 5, 3
        return 3, 1

    def _paint_roi(self, qp, sel, *, show_handles=True):
        """Paint ``sel`` onto ``qp`` in logical screen coordinates."""
        sx, sy = self.src[0], self.src[1]
        mag = self.mag
        if (getattr(sel, "text", None) is not None and sel.subtype == roi_decoder.SUBTYPE_TEXT) or getattr(sel, "text", None):
            qp.save()
            try:
                color = QColor(*(sel.stroke_color or roi.get_color()))
                qp.setPen(color)
                qp.setRenderHint(
                    QPainter.TextAntialiasing,
                    bool(getattr(sel, "anti_alias", True)),
                )
                tfont = getattr(sel, "text_font", None)
                if tfont is not None and len(tfont) >= 3:
                    _fam, style, fsize = tfont[0], tfont[1], tfont[2]
                    bold = style in ("BOLD", 1, 3, "BOLD_ITALIC")
                    italic = style in ("ITALIC", 2, 3, "BOLD_ITALIC")
                    qfont = ij_font(max(1, int(round(float(fsize) * mag))), bold=bold)
                    if italic:
                        qfont.setItalic(True)
                    qp.setFont(qfont)
                just = getattr(sel, "justification", text_roi.LEFT)
                if just == text_roi.CENTER:
                    h_align = Qt.AlignHCenter
                elif just == text_roi.RIGHT:
                    h_align = Qt.AlignRight
                else:
                    h_align = Qt.AlignLeft
                rx, ry, rw, rh = sel.bounds_rect()
                sx1 = image_canvas.screen_x(sx, rx, mag)
                sy1 = image_canvas.screen_x(sy, ry, mag)
                if sel.fill_color is not None:
                    qp.fillRect(sx1, sy1, max(1, int(rw * mag)), max(1, int(rh * mag)),
                                QColor(*sel.fill_color))
                qp.drawText(
                    QRect(sx1, sy1, max(1, int(rw * mag)), max(1, int(rh * mag))),
                    h_align | Qt.AlignTop | Qt.TextDontClip,
                    sel.text or "",
                )
            finally:
                qp.restore()
            return
        if sel.type == roi.RECTANGLE:
            # Antialiasing MUST be off here. A 1 px axis-aligned line on integer
            # coordinates straddles two pixel rows at 50% each, and #FFFF00 at
            # 50% coverage renders as olive rather than yellow.
            qp.setRenderHint(QPainter.Antialiasing, False)
            rx, ry, rw, rh = sel.bounds_rect()
            sx1 = image_canvas.screen_x(sx, rx, mag)
            sy1 = image_canvas.screen_x(sy, ry, mag)
            sw = int(rw * mag)
            sh = int(rh * mag)
            if show_handles and sel.stroke_color is None and sel.fill_color is None:
                roi.draw_roi(QtPainter(qp), sx1, sy1, sw, sh, mag)
                return
            if sel.fill_color is not None:
                qp.fillRect(sx1, sy1, sw, sh, QColor(*sel.fill_color))
            color = QColor(*(sel.stroke_color or roi.get_color()))
            stroke_w = sel.stroke_width if sel.stroke_width > 0 else 1
            qp.setPen(QPen(color, stroke_w))
            qp.setBrush(Qt.NoBrush)
            qp.drawRect(sx1, sy1, sw, sh)
            if show_handles:
                outer, inner = roi.handle_size_for(rw, rh, mag)
                roi._rect_handles(QtPainter(qp), sx1, sy1, sw, sh, outer, inner)
            return

        color = QColor(*(sel.stroke_color or roi.get_color()))
        stroke_w = sel.stroke_width if sel.stroke_width > 0 else 1
        qp.setRenderHint(QPainter.Antialiasing, False)
        qp.setPen(QPen(color, stroke_w))
        qp.setBrush(Qt.NoBrush)

        if sel.type == roi.OVAL:
            self._paint_oval_roi(qp, sel, sx, sy, mag, show_handles=show_handles)
        elif sel.type == roi.LINE:
            self._paint_line_roi(qp, sel, sx, sy, mag, show_handles=show_handles)
        elif sel.type == roi.POINT:
            self._paint_point_roi(qp, sel, sx, sy, mag, color)
        elif sel.type in (roi.POLYGON, roi.FREEROI, roi.TRACED_ROI,
                          roi.POLYLINE, roi.FREELINE, roi.ANGLE):
            self._paint_polygon_roi(qp, sel, sx, sy, mag, show_handles=show_handles)
        else:
            rx, ry, rw, rh = sel.bounds_rect()
            qp.drawRect(image_canvas.screen_x(sx, rx, mag),
                        image_canvas.screen_x(sy, ry, mag),
                        int(rw * mag), int(rh * mag))

    def _paint_oval_roi(self, qp, sel, sx, sy, mag, *, show_handles=True):
        rx, ry, rw, rh = sel.bounds_rect()
        sx1 = image_canvas.screen_x(sx, rx, mag)
        sy1 = image_canvas.screen_x(sy, ry, mag)
        sw = int(rw * mag)
        sh = int(rh * mag)
        if sel.fill_color is not None:
            qp.setBrush(QColor(*sel.fill_color))
        qp.drawEllipse(sx1, sy1, sw, sh)
        if not show_handles:
            return
        outer, inner = roi.handle_size_for(rw, rh, mag)
        sw2 = int(0.14645 * rw * mag)
        sh2 = int(0.14645 * rh * mag)
        sx2 = sx1 + sw // 2
        sy2 = sy1 + sh // 2
        sx3 = sx1 + sw
        sy3 = sy1 + sh
        for hx, hy in ((sx1 + sw2, sy1 + sh2), (sx3 - sw2, sy1 + sh2),
                       (sx3 - sw2, sy3 - sh2), (sx1 + sw2, sy3 - sh2),
                       (sx2, sy1), (sx3, sy2), (sx2, sy3), (sx1, sy2)):
            self._draw_handle(qp, hx, hy, outer, inner)

    def _paint_line_roi(self, qp, sel, sx, sy, mag, *, show_handles=True):
        x1, y1, x2, y2 = roi.line_ends(sel)
        sx1 = image_canvas.screen_x(sx, x1, mag)
        sy1 = image_canvas.screen_x(sy, y1, mag)
        sx2 = image_canvas.screen_x(sx, x2, mag)
        sy2 = image_canvas.screen_x(sy, y2, mag)
        qp.drawLine(sx1, sy1, sx2, sy2)
        if not show_handles:
            return
        outer, inner = self._line_handle_size(math.hypot(x2 - x1, y2 - y1), mag)
        sx3 = sx1 + (sx2 - sx1) // 2
        sy3 = sy1 + (sy2 - sy1) // 2
        for hx, hy in ((sx1, sy1), (sx2, sy2), (sx3, sy3)):
            self._draw_handle(qp, hx, hy, outer, inner)

    def _paint_point_roi(self, qp, sel, sx, sy, mag, color):
        xs = sel.xs if sel.xs else (sel.x,)
        ys = sel.ys if sel.ys else (sel.y,)
        for px, py in zip(xs, ys, strict=False):
            cx = image_canvas.screen_x(sx, px, mag)
            cy = image_canvas.screen_x(sy, py, mag)
            qp.drawLine(cx - 4, cy, cx + 4, cy)
            qp.drawLine(cx, cy - 4, cx, cy + 4)
            qp.fillRect(cx - 1, cy - 1, 3, 3, color)

    def _paint_polygon_roi(self, qp, sel, sx, sy, mag, *, show_handles=True):
        pts_x = sel.x_spline if sel.x_spline is not None else sel.xs
        pts_y = sel.y_spline if sel.y_spline is not None else sel.ys
        if not pts_x or not pts_y:
            return
        qpts = [QPoint(image_canvas.screen_x(sx, px, mag),
                       image_canvas.screen_x(sy, py, mag))
                for px, py in zip(pts_x, pts_y, strict=False)]
        poly = QPolygon(qpts)
        closed = (sel.type in (roi.POLYGON, roi.FREEROI, roi.TRACED_ROI)
                  and sel.state != roi.CONSTRUCTING)
        if len(qpts) == 1:
            qp.drawPoint(qpts[0])
        elif closed:
            qp.drawPolygon(poly)
        else:
            qp.drawPolyline(poly)
        if show_handles and sel.type in (roi.POLYGON, roi.POLYLINE, roi.ANGLE):
            outer, inner = ((7, 5) if sel.state == roi.CONSTRUCTING
                            else roi.handle_size_for(sel.width, sel.height, mag))
            for pt in qpts:
                self._draw_handle(qp, pt.x(), pt.y(), outer, inner)

    def _zoom_indicator(self, qp):
        """ImageCanvas.drawZoomIndicator — a 64 px box in the top-left showing
        which part of the image the canvas is looking at."""
        size = 64
        w = int(size * self.iw / max(self.iw, self.ih))
        h = int(size * self.ih / max(self.iw, self.ih))
        qp.setPen(QPen(QColor(128, 128, 128), 1))
        qp.setBrush(Qt.NoBrush)
        qp.drawRect(10, 10, w, h)
        sx, sy, sw, sh = self.src
        qp.setPen(QPen(QColor(*roi.ROI_COLOR), 1))
        qp.drawRect(10 + int(w * sx / self.iw), 10 + int(h * sy / self.ih),
                    max(1, int(w * sw / self.iw)), max(1, int(h * sh / self.ih)))

    # -- coordinate conversion (Qt6 logical <-> ImageJ image pixels) ------
    @staticmethod
    def event_logical_pos(event) -> tuple[float, float]:
        """Extract logical ``(sx, sy)`` coordinates from a Qt6 pointer event.

        Qt6's ``QSinglePointEvent.position()`` returns device-independent
        logical widget coordinates across every display DPR (1.0, 1.25, 1.5,
        2.0). Keeping this single conversion point prevents double-scaling by
        ``devicePixelRatioF()`` and avoids premature integer truncation before
        ``ImageCanvas.off_screen_x`` / ``off_screen_x2``.
        """
        pos = event.position()
        return float(pos.x()), float(pos.y())

    def logical_to_image(self, sx: float, sy: float) -> tuple[int, int]:
        """Convert logical canvas coordinates ``(sx, sy)`` to image ``(ox, oy)``."""
        return (
            image_canvas.off_screen_x(self.src[0], sx, self.mag),
            image_canvas.off_screen_x(self.src[1], sy, self.mag),
        )

    def image_to_logical(self, ox: int, oy: int) -> tuple[int, int]:
        """Convert image coordinates ``(ox, oy)`` to logical canvas ``(sx, sy)``."""
        return (
            image_canvas.screen_x(self.src[0], ox, self.mag),
            image_canvas.screen_x(self.src[1], oy, self.mag),
        )

    # -- interaction ------------------------------------------------------
    def zoom(self, factor_up, cx=None, cy=None):
        """`ImageCanvas.zoomIn`/`zoomOut` at a screen point — the wheel's and `+`/`-`'s door.

        **This used to be a rule of its own and is now the same one the menu takes**
        (#295). The old body recentred the source rectangle and never resized the
        window, which is `zoomIn`'s `canEnlarge==null` arm and only that arm — so
        `Image ▸ Zoom ▸ In [+]` and the `+` key, which are the *same row* in ij1
        (`In [+]`'s accelerator is `+`), disagreed about whether the frame grows.
        There is one ladder now and both doors walk it.

        `cx`/`cy` default to the middle of the **drawn area**, which is what
        `_read_zoom_target` falls back to for a point outside it — so the default and
        the fallback agree rather than being two centres.
        """
        cx = self.width() // 2 if cx is None else cx
        cy = self.height() // 2 if cy is None else cy
        if factor_up:
            self.state.zoom_in(int(cx), int(cy))
        else:
            self.state.zoom_out(int(cx), int(cy))
        self.update()

    def pan(self, dx, dy):
        self.src[0] = max(0, min(self.src[0] + dx, self.iw - self.src[2]))
        self.src[1] = max(0, min(self.src[1] + dy, self.ih - self.src[3]))
        self.update()

    def wheelEvent(self, e):
        # ImageWindow.java:646-685 — ctrl or shift zooms, otherwise it pans.
        rot = -1 if e.angleDelta().y() > 0 else 1
        if e.modifiers() & (Qt.ControlModifier | Qt.ShiftModifier):
            sx, sy = self.event_logical_pos(e)
            self.zoom(rot < 0, sx, sy)
        else:
            self.pan(0, rot * max(self.ih // 200, 1))
        # **The wheel registry is the WINDOW's, and the event is retargeted to it.** AWT
        # has no wheel listener on an `ImageCanvas`: `Container.dispatchEventImpl` walks a
        # `MOUSE_WHEEL` up to the first ancestor that has one and **rebuilds the event with
        # that ancestor as its source**, which is what makes
        # `Orthogonal_Views.mouseWheelMoved:927` able to ask `e.getSource().equals(
        # xz_image.getWindow())` about a flick the pointer made over a canvas. Qt does not
        # propagate a handled `wheelEvent`, so the walk is this one line and the source is
        # named rather than inherited.
        dispatch(self.win, "mouse_wheel_moved", awt_events.wheel_event(self.win, e))

    def selection(self):
        """`ImagePlus.getRoi()` — the active selection ``Roi``, or ``None``."""
        return self.imp.roi

    @staticmethod
    def _click(e):
        """The four numbers and two flags `handlePopupMenu` reads off a `MouseEvent`.

        **Values rather than the event**, and that is not tidiness. ij1 closes over
        `final MouseEvent e` and hands it to `handlePopupMenu` a second later from the
        long-click timer; a `QMouseEvent` is owned by Qt for the duration of the handler
        and reading one after that is undefined. A first draft did exactly that and the
        suite grew a `Windows fatal exception: code 0x8001010d` — COM refusing a call-out
        during an input-synchronous call, which is what a popup raised off a dead event
        looks like from the outside.
        """
        at = e.globalPosition().toPoint()
        mods = e.modifiers()
        sx, sy = Canvas.event_logical_pos(e)
        return (sx, sy, at.x(), at.y(),
                bool(mods & Qt.AltModifier), bool(mods & Qt.ShiftModifier))

    def _active_tool_id(self) -> int:
        """Read the active tool in ij1's **id** space without collapsing slot 4 sub-tools."""
        tb = getattr(getattr(self.win, "app", None), "toolbar", None)
        if tb is not None and hasattr(tb, "current_tool_id"):
            return int(tb.current_tool_id)
        if tb is not None and hasattr(tb, "current"):
            return int(image_canvas_toolbar.tool_id(tb.current))
        return int(image_canvas_toolbar.get_tool_id())

    def _record_created_roi(self, sel) -> None:
        """Record interactive ROI creation when the Macro Recorder is active."""
        if not IJ.recording() or sel is None:
            return
        if sel.type == roi.RECTANGLE:
            if sel.subtype == roi_decoder.SUBTYPE_TEXT:
                return
            rx, ry, rw, rh = sel.bounds_rect()
            arc = int(getattr(sel, "corner_diameter", 0) or 0)
            if arc > 0:
                if recorder.script_mode():
                    recorder.record_call(
                        f"imp.setRoi(new Roi({int(rx)},{int(ry)},{int(rw)},{int(rh)},{arc}));"
                    )
                else:
                    recorder.record("makeRectangle", int(rx), int(ry), int(rw), int(rh), arc)
            else:
                recorder.record("makeRectangle", int(rx), int(ry), int(rw), int(rh))
        elif sel.type == roi.OVAL:
            rx, ry, rw, rh = sel.bounds_rect()
            recorder.record("makeOval", int(rx), int(ry), int(rw), int(rh))
        elif sel.type == roi.LINE:
            x1, y1, x2, y2 = roi.line_ends(sel)
            method = "makeArrow" if sel.subtype == roi_decoder.SUBTYPE_ARROW else "makeLine"
            recorder.record(method, int(round(x1)), int(round(y1)), int(round(x2)), int(round(y2)))
        elif sel.type in (roi.POLYGON, roi.FREEROI, roi.POLYLINE, roi.FREELINE, roi.ANGLE):
            recorder.record_roi(sel)
        elif sel.type == roi.POINT:
            xs = tuple(int(round(v)) for v in (sel.xs if sel.xs else (sel.x,)))
            ys = tuple(int(round(v)) for v in (sel.ys if sel.ys else (sel.y,)))
            if len(xs) == 1:
                if recorder.script_mode():
                    recorder.record_call(f"imp.setRoi(new PointRoi({xs[0]},{ys[0]}));")
                else:
                    recorder.record("makePoint", xs[0], ys[0])
            elif len(xs) > 1:
                if recorder.script_mode():
                    recorder.record_script_roi((xs, ys), roi.POINT)
                else:
                    coords = ",".join(f"{x},{y}" for x, y in zip(xs, ys, strict=False))
                    recorder.record_string(f"makePoint({coords});\n")

    def _sample_dropper(self, ox: int, oy: int, *, set_background: bool = False) -> tuple[int, int, int]:
        """`ImageCanvas.setDrawingColor(int, int, boolean)`, `ImageCanvas.java:1058-1114`."""
        imp = self.imp
        rgb = (0, 0, 0)
        if 0 <= ox < self.iw and 0 <= oy < self.ih:
            raw = imp.plane()[oy, ox]
            itype = getattr(imp, "image_type", image_plus.GRAY8)
            if itype == image_plus.COLOR_RGB:
                packed = int(raw) & 0xFFFFFFFF
                rgb = ((packed >> 16) & 0xFF, (packed >> 8) & 0xFF, packed & 0xFF)
            else:
                if itype in (image_plus.GRAY16, image_plus.GRAY32):
                    dmin, dmax = imp.display_range()
                    val = float(raw)
                    if math.isnan(val) or dmax == dmin:
                        idx = 0
                    else:
                        idx = max(0, min(255, int(255.0 * ((val - dmin) / (dmax - dmin)))))
                else:
                    idx = max(0, min(255, int(raw) & 0xFF))
                cm = imp.get_color_model() if hasattr(imp, "get_color_model") else getattr(imp, "color_model", None)
                if cm is not None and getattr(cm, "palette", None) is not None and idx < len(cm.palette):
                    entry = cm.palette[idx]
                    rgb = (int(entry[0]), int(entry[1]), int(entry[2]))
                else:
                    rgb = (idx, idx, idx)
        if set_background:
            image_canvas_toolbar.set_background_color(rgb)
            if IJ.recording():
                recorder.record("setBackgroundColor", rgb[0], rgb[1], rgb[2])
        else:
            image_canvas_toolbar.set_foreground_color(rgb)
            if IJ.recording():
                recorder.record("setForegroundColor", rgb[0], rgb[1], rgb[2])
        status = f"({rgb[0]}, {rgb[1]}, {rgb[2]})"
        IJ.show_status(status)
        app = getattr(self.win, "app", None)
        if app is not None and hasattr(app, "set_status"):
            app.set_status(status)
        return rgb

    def _place_text_roi(self, ox: int, oy: int, text: str = "Enter text...") -> roi.Roi:
        """Create and attach a `SUBTYPE_TEXT` `Roi` at image coordinates `(ox, oy)`."""
        family = text_roi.get_default_font_name()
        size = text_roi.get_default_font_size()
        style = text_roi.get_default_font_style()
        try:
            tr = text_roi.create(ox, oy, text, font=(family, style, size))
        except text_roi.NotTranscribed:
            style_str = text_roi._STYLE_NAMES.get(style, text_roi.DEFAULT_STYLE)
            fm = QFontMetrics(ij_font(size, bold=(style_str == "BOLD")))
            lines = text_roi.split_lines(text) or [text]
            w = max((fm.horizontalAdvance(ln) for ln in lines), default=10) + 2
            h = max(1, len(lines)) * max(1, fm.height()) + 2
            tr = roi.Roi(
                int(ox), int(oy), int(w), int(h),
                type=roi.RECTANGLE,
                subtype=roi_decoder.SUBTYPE_TEXT,
                text=text,
                text_font=(family, style_str, size),
                justification=text_roi.get_global_justification(),
                anti_alias=text_roi.is_antialiased(),
            )
        tr = replace(
            tr,
            stroke_color=image_canvas_toolbar.get_foreground_color(),
            fill_color=text_roi.get_default_fill_color(),
            justification=text_roi.get_global_justification(),
            angle=text_roi.get_default_angle(),
            state=roi.NORMAL,
        )
        self._text_placeholder = (text == "Enter text...")
        self.imp.set_roi(tr, update_display=False)
        self.update()
        return tr

    def handle_text_key(self, event) -> bool:
        """Accept keyboard typing when an active `SUBTYPE_TEXT` ROI is selected."""
        cur = self.imp.roi
        if cur is None or cur.subtype != roi_decoder.SUBTYPE_TEXT:
            return False
        mods = event.modifiers()
        if mods & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier):
            return False
        key = event.key()
        cur_text = "" if self._text_placeholder else (cur.text or "")
        if key == Qt.Key_Backspace:
            new_text = cur_text[:-1]
            self._text_placeholder = False
        elif key in (Qt.Key_Return, Qt.Key_Enter):
            new_text = cur_text + "\n"
            self._text_placeholder = False
        else:
            ch = event.text()
            if not ch or not ch.isprintable():
                return False
            new_text = cur_text + ch
            self._text_placeholder = False
        tfont = cur.text_font or (
            text_roi.get_default_font_name(),
            text_roi.DEFAULT_STYLE,
            text_roi.get_default_font_size(),
        )
        size = int(tfont[2]) if len(tfont) >= 3 else text_roi.get_default_font_size()
        style = tfont[1] if len(tfont) >= 2 else text_roi.DEFAULT_STYLE
        bold = style in ("BOLD", 1, 3, "BOLD_ITALIC")
        fm = QFontMetrics(ij_font(max(1, size), bold=bold))
        lines = text_roi.split_lines(new_text) or [new_text or " "]
        w = max((fm.horizontalAdvance(ln) for ln in lines), default=10) + 4
        h = max(1, len(lines)) * max(1, fm.height()) + 2
        updated = replace(cur, text=new_text, width=int(w), height=int(h))
        self.imp.set_roi(updated, update_display=False)
        self.update()
        return True

    def handle_popup_menu(self, click):
        """`ImageCanvas.handlePopupMenu`, `:1304-1334` — which popup, or neither.

        Two coordinate spaces, as ij1 has: the gate is tested in **image** coordinates
        (`offScreenX/Y` of the click, `:1307-1308`) and the popup is raised at the
        **screen** point. `image_canvas.popup_for` is the rule; this is the wiring, and what
        it can supply is a rectangle, a tool id and the two modifiers.
        """
        sx, sy, gx, gy, alt, shift = click
        tool = self._active_tool_id()
        ox = image_canvas.off_screen_x(self.src[0], sx, self.mag)
        oy = image_canvas.off_screen_x(self.src[1], sy, self.mag)
        verdict = image_canvas.popup_for(
            self.selection(), ox, oy, tool,
            brush_size=0, alt=alt, shift=shift)
        if verdict == image_canvas.FINALISE_POLYGON:
            self._finalize_polygon()
            return None
        if verdict == image_canvas.ROI_POPUP:
            return self.win.app.show_roi_popup(self, gx, gy)
        if verdict == image_canvas.IMAGE_POPUP:
            return self.win.app.show_image_popup(self, gx, gy)
        return None                       # BRUSH_TOOL — see above

    def _finalize_polygon(self, *, drop_trailing_dup=False):
        """Finalize an in-progress ``POLYGON``, ``POLYLINE``, or ``ANGLE`` selection."""
        cur = self.imp.roi
        if (cur is None
                or cur.type not in (roi.POLYGON, roi.POLYLINE, roi.ANGLE)
                or cur.state != roi.CONSTRUCTING):
            return
        xs = tuple(cur.xs)
        ys = tuple(cur.ys)
        if drop_trailing_dup and len(xs) >= 2 and (xs[-1], ys[-1]) == (xs[-2], ys[-2]):
            xs = xs[:-1]
            ys = ys[:-1]
        min_pts = 2 if cur.type == roi.POLYLINE else 3
        if len(xs) >= min_pts:
            if cur.type == roi.ANGLE:
                xs = xs[:3]
                ys = ys[:3]
            finalized = replace(
                roi.polygon_roi_from_points(xs, ys, cur.type),
                state=roi.NORMAL,
            )
            self.imp.set_roi(finalized, update_display=False)
            self._record_created_roi(finalized)
        else:
            self.imp.delete_roi()
        self.update()

    def mouseDoubleClickEvent(self, e):
        """Finalize an in-progress polygon/polyline/angle on double-click (`PolygonRoi.java`)."""
        cur = self.imp.roi
        if (cur is not None
                and cur.type in (roi.POLYGON, roi.POLYLINE, roi.ANGLE)
                and cur.state == roi.CONSTRUCTING):
            self._finalize_polygon(drop_trailing_dup=True)
            return
        super().mouseDoubleClickEvent(e)

    def mousePressEvent(self, e):
        """`ImageCanvas.mousePressed`, and then `addMouseListener`'s chain.

        **The canvas's own work runs first and the registry second**, which is AWT's order
        rather than a choice ([#614](https://github.com/aseeber/PyFiji/issues/614)):
        `ImageCanvas.<init>:105` registers `this` before any plug-in can register anything,
        and `AWTEventMulticaster` walks left-first, so ij1's own handler is listener zero.
        `Orthogonal_Views.mousePressed:653` reads `xyCanvas.getSrcRect()` into
        `startingSrcRect` and would record a different rectangle on the other order. Every
        one of the five handlers below has this shape, and `_pressed`'s three `return`s are
        the reason it is a separate method: **each of them is a return out of
        `ImageCanvas.mousePressed` alone**, and the multicaster calls the next listener
        regardless — a `return` placed in this method would have swallowed the chain.
        """
        self._pressed(e)
        dispatch(self.state, "mouse_pressed",
                 awt_events.mouse_event(self.state, e, click_count=1))

    def _pressed(self, e):
        """The body of ij1's own `ImageCanvas.mousePressed`. See `mousePressEvent`."""
        # `:1161-1162` — `if (customRoi && imp.getOverlay()!=null) return;`, and this is the
        # whole effect of `setCustomRoi`. A press on a canvas whose overlay a plug-in is
        # driving starts no selection, so the drag belongs to that plug-in's own
        # `mouseDragged` and not to the rubber band below. **Above the tool branch**, which
        # is where ij1 has it (`:1156-1162` precedes `:1164`), so a press on an orthogonal
        # view reaches neither the popup nor the anchor.
        if self.state.get_custom_roi() and self.imp.overlay:
            return
        # `ImageCanvas.mousePressed`'s first branch, `:1127-1131`, and it **returns** — a
        # right click that raises the popup starts no ROI, which is why this is here rather
        # than after the drag anchor. `raises_popup_menu` is the rule; the tool comes from
        # the toolbar widget, which holds the strip *index* where ij1's `getToolId()` speaks
        # ids (`toolbar.tool_id`).
        tool = self._active_tool_id()
        cur = self.imp.roi
        constructing_poly = (
            cur is not None
            and cur.type in (roi.POLYGON, roi.POLYLINE, roi.ANGLE)
            and cur.state == roi.CONSTRUCTING
        )
        # Finalize an in-progress polygon/polyline/angle on right-click before the popup check
        # (`ImageCanvas.java:1314-1319`).
        if constructing_poly and e.button() == Qt.RightButton:
            self._finalize_polygon()
            return
        if image_canvas.raises_popup_menu(tool, e.button() == Qt.RightButton):
            self.handle_popup_menu(self._click(e))
            return
        # `:1305`'s `if (disablePopupMenu) return;` has no counterpart and is named rather
        # than added: the flag's **only writer in all of ij1** is
        # `Functions.java:4717`, the `setOption("DisablePopupMenu", …)` macro function. A
        # field PyFiji could never set would be a guard that cannot change an answer, which
        # is `CONTEXT.md`'s twelfth caution and the shape mutation testing kills.
        sx, sy = self.event_logical_pos(e)
        if self._space_down or tool == image_canvas_toolbar.HAND:    # :1136-1140, :1190-1192
            if e.button() == Qt.LeftButton or self._space_down:
                self._scroll_start = (sx, sy, self.src[0], self.src[1])  # :1297-1302
            self._drag_from = None
            self._drag_tool = None
            self._drag_mode = None
            return
        if tool == image_canvas_toolbar.MAGNIFIER:                   # :1177-1189
            if (e.button() == Qt.RightButton
                    or (e.modifiers() & (Qt.AltModifier | Qt.ControlModifier))):
                self.zoom(False, sx, sy)
            elif e.button() == Qt.LeftButton:
                self.zoom(True, sx, sy)
            self._drag_from = None
            self._drag_tool = None
            self._drag_mode = None
            return
        if e.button() != Qt.LeftButton:
            return
        ox_i = image_canvas.off_screen_x(self.src[0], sx, self.mag)
        oy_i = image_canvas.off_screen_x(self.src[1], sy, self.mag)
        if tool == image_canvas_toolbar.DROPPER:                     # :1193-1195
            self._drag_from = None
            self._drag_tool = None
            self._drag_mode = None
            self._sample_dropper(
                ox_i, oy_i, set_background=bool(e.modifiers() & Qt.AltModifier)
            )
            return
        # Priority 1: resize an existing NORMAL selection by dragging a handle
        # (`ImageCanvas.java:1420-1424`).
        if (tool not in (image_canvas_toolbar.WAND, image_canvas_toolbar.POINT,
                         image_canvas_toolbar.TEXT)
                and not constructing_poly
                and cur is not None
                and cur.state == roi.NORMAL):
            handle = roi.is_handle(cur, sx, sy, self.src[0], self.src[1], self.mag)
            if handle >= 0:
                if cur.type in (roi.RECTANGLE, roi.OVAL):
                    hx = image_canvas.off_screen_x2(self.src[0], sx, self.mag)
                    hy = image_canvas.off_screen_x2(self.src[1], sy, self.mag)
                else:
                    hx, hy = ox_i, oy_i
                self._drag_mode = "resize"
                self._active_handle = handle
                self._resize_base_roi = cur
                self._drag_from = (hx, hy)
                self._drag_tool = tool
                self._start_long_click(e)
                return
        # Priority 2: move an existing NORMAL selection when clicking inside it
        # (`ImageCanvas.java:1432-1440`).
        if (tool not in (image_canvas_toolbar.WAND, image_canvas_toolbar.POINT,
                         image_canvas_toolbar.TEXT)
                and not constructing_poly
                and cur is not None
                and cur.state == roi.NORMAL
                and cur.contains(ox_i, oy_i)):
            self._drag_mode = "move"
            self._move_base_roi = cur
            self._drag_from = (ox_i, oy_i)
            self._drag_tool = tool
            self._start_long_click(e)
            return
        if tool == image_canvas_toolbar.WAND:                        # :1196-1232
            self._drag_from = None
            self._drag_tool = None
            self._drag_mode = None
            tol = wand_tool_options.get_tolerance()
            mode = wand_tool_options.get_mode()
            IJ.do_wand(self.imp, ox_i, oy_i, tol, mode)
            if IJ.recording() and self.imp.roi is not None:
                if recorder.script_mode():
                    recorder.record_call(
                        f'IJ.doWand(imp, {ox_i}, {oy_i}, {tol}, "{mode}");'
                    )
                elif tol == 0.0 and mode == "Legacy":
                    recorder.record("doWand", ox_i, oy_i)
                else:
                    recorder.record_string(f'doWand({ox_i}, {oy_i}, {tol}, "{mode}");\n')
            self._start_long_click(e)
            self.update()
            return
        if tool == image_canvas_toolbar.TEXT:
            self._drag_from = None
            self._drag_tool = None
            self._drag_mode = None
            self._place_text_roi(ox_i, oy_i)
            self._start_long_click(e)
            return
        if tool == image_canvas_toolbar.POINT:
            self._drag_from = None
            self._drag_tool = None
            self._drag_mode = None
            multi_mode = image_canvas_toolbar.get_multi_point_mode()
            shift = bool(e.modifiers() & Qt.ShiftModifier)
            alt = bool(e.modifiers() & Qt.AltModifier)
            if alt and cur is not None and cur.type == roi.POINT:
                pxs = tuple(cur.xs) if cur.xs else (cur.x,)
                pys = tuple(cur.ys) if cur.ys else (cur.y,)
                hit_idx = -1
                best_d = 6.0
                for idx, (px, py) in enumerate(zip(pxs, pys, strict=False)):
                    psx = image_canvas.screen_x(self.src[0], px, self.mag)
                    psy = image_canvas.screen_x(self.src[1], py, self.mag)
                    dist = math.hypot(sx - psx, sy - psy)
                    if dist <= best_d:
                        best_d = dist
                        hit_idx = idx
                if hit_idx >= 0:
                    new_xs = pxs[:hit_idx] + pxs[hit_idx + 1:]
                    new_ys = pys[:hit_idx] + pys[hit_idx + 1:]
                    if new_xs:
                        updated = replace(
                            roi.polygon_roi_from_points(new_xs, new_ys, roi.POINT),
                            state=roi.NORMAL,
                        )
                        self.imp.set_roi(updated, update_display=False)
                        self._record_created_roi(updated)
                    else:
                        self.imp.delete_roi()
                self._start_long_click(e)
                self.update()
                return
            if cur is not None and cur.type == roi.POINT and (multi_mode or shift):
                pxs = tuple(cur.xs) if cur.xs else (cur.x,)
                pys = tuple(cur.ys) if cur.ys else (cur.y,)
                new_roi = replace(
                    roi.polygon_roi_from_points((*pxs, ox_i), (*pys, oy_i), roi.POINT),
                    state=roi.NORMAL,
                )
            else:
                new_roi = roi.Roi(
                    x=ox_i, y=oy_i, width=1, height=1,
                    type=roi.POINT, xs=(ox_i,), ys=(oy_i,), state=roi.NORMAL,
                )
            self.imp.set_roi(new_roi, update_display=False)
            self._record_created_roi(new_roi)
            self._start_long_click(e)
            self.update()
            return
        if tool in (image_canvas_toolbar.POLYGON, image_canvas_toolbar.POLYLINE):
            self._drag_from = None
            self._drag_tool = None
            self._drag_mode = None
            target_type = (roi.POLYGON if tool == image_canvas_toolbar.POLYGON
                           else roi.POLYLINE)
            min_close = 3 if target_type == roi.POLYGON else 2
            if constructing_poly and cur.type == target_type:
                xs, ys = cur.xs, cur.ys
                v0x = image_canvas.screen_x(self.src[0], xs[0], self.mag)
                v0y = image_canvas.screen_x(self.src[1], ys[0], self.mag)
                if len(xs) >= min_close and math.hypot(sx - v0x, sy - v0y) <= 6.0:
                    self._finalize_polygon()
                    return
                self.imp.roi = replace(
                    roi.polygon_roi_from_points(
                        (*xs, ox_i), (*ys, oy_i), target_type,
                    ),
                    state=roi.CONSTRUCTING,
                )
                self.update()
                return
            self.imp.roi = replace(
                roi.polygon_roi_from_points((ox_i,), (oy_i,), target_type),
                state=roi.CONSTRUCTING,
            )
            self.update()
            return
        if tool == image_canvas_toolbar.ANGLE:
            self._drag_from = None
            self._drag_tool = None
            self._drag_mode = None
            if constructing_poly and cur.type == roi.ANGLE:
                xs = (*cur.xs, ox_i)
                ys = (*cur.ys, oy_i)
                if len(xs) >= 3:
                    finalized = replace(
                        roi.polygon_roi_from_points(xs[:3], ys[:3], roi.ANGLE),
                        state=roi.NORMAL,
                    )
                    self.imp.set_roi(finalized, update_display=False)
                    self._record_created_roi(finalized)
                    self.update()
                    return
                self.imp.roi = replace(
                    roi.polygon_roi_from_points(xs, ys, roi.ANGLE),
                    state=roi.CONSTRUCTING,
                )
                self.update()
                return
            self.imp.roi = replace(
                roi.polygon_roi_from_points((ox_i,), (oy_i,), roi.ANGLE),
                state=roi.CONSTRUCTING,
            )
            self.update()
            return
        if tool in (image_canvas_toolbar.FREEROI, image_canvas_toolbar.FREELINE):
            self._drag_mode = "create"
            self._drag_tool = tool
            self._drag_from = (ox_i, oy_i)
            self._free_pts = [(ox_i, oy_i)]
            self._start_long_click(e)
            return
        if tool == image_canvas_toolbar.LINE:
            self._drag_mode = "create"
            self._drag_from = (ox_i, oy_i)
            self._drag_tool = tool
            self._start_long_click(e)
            return
        self._drag_mode = "create"
        self._drag_from = (
            image_canvas.off_screen_x2(self.src[0], sx, self.mag),
            image_canvas.off_screen_x2(self.src[1], sy, self.mag),
        )
        self._drag_tool = tool
        self._start_long_click(e)

    def _start_long_click(self, e):
        """`mousePressed`'s own tail, `:1243-1269` — schedule the fourth door.

        The two values captured here are the ones ij1 makes `final` at the press: the
        selection as it is now and the cursor location. ij1 needs `r1`/`size1` as copies
        because its `Roi` mutates in place; `selection()` returns a value object, so the
        snapshot is the value (ADR 0007).

        **After the drag anchor, not before**, which is where ij1 has it — a press that
        raises a popup has already returned by `:1131` and never reaches this.
        """
        self._press_roi = self.selection()
        self._press_cursor = self._cursor
        self._press_click = self._click(e)
        if self._press_timer is None:
            self._press_timer = QTimer(self)
            self._press_timer.setSingleShot(True)
            self._press_timer.timeout.connect(self._long_click)
        self._press_timer.start(image_canvas.LONG_CLICK_DELAY_MS)

    def _long_click(self):
        """The `TimerTask`'s body, `:1248-1268`. `long_click_outcome` is the rule."""
        # `:1249-1252` — the task's own first act is to cancel and null the timer. ij1's is a
        # `java.util.Timer`, which owns a thread and must not be leaked; a `QTimer` is not,
        # so this stops it and keeps the object. **Not redundant with `setSingleShot`**: it
        # is what makes a direct call idempotent, and a test that drove the body by hand left
        # the timer armed to fire on a desktop 1000 ms later.
        if self._press_timer is not None:
            self._press_timer.stop()
        tool = self._active_tool_id()
        delete, raise_popup = image_canvas.long_click_outcome(
            self._press_roi, self.selection(),
            self._cursor != self._press_cursor, tool)
        if delete:                                    # :1265, `imp.deleteRoi()`
            self.roi = None
            self.update()
        if raise_popup:                               # :1267
            self.handle_popup_menu(self._press_click)

    def mouseMoveEvent(self, e):
        """`ImageCanvas.mouseMoved`/`mouseDragged`, and **the split is this method's**.

        Qt delivers one `mouseMoveEvent` whichever buttons are down; AWT delivers
        `mouseDragged` while a button is held and `mouseMoved` otherwise, from two
        different interfaces. `ui/awt_events.DISAGREEMENTS["move split"]` is the entry and
        it is marked *changes an answer*, because `Orthogonal_Views` implements both and
        its `mouseMoved:815-816` is empty while `mouseDragged:657-688` is the method that
        moves the crosshair — a port that dispatched the wrong one would draw a view that
        followed the pointer with no button held.

        **The canvas's own body is first**, `mousePressEvent`'s reason, and ij1's own
        `mouseMoved` is the three statements below plus the status line.
        """
        self._moved(e)
        if e.buttons():
            dispatch(self.state, "mouse_dragged",
                     awt_events.mouse_event(self.state, e))
        else:
            dispatch(self.state, "mouse_moved", awt_events.mouse_event(self.state, e))

    @staticmethod
    def _format_hover_status(imp, ox: int, oy: int) -> str:
        """Format the hover status readout for pixel `(ox, oy)`.

        Preserves `x={ox}, y={oy}, value={val}` for uncalibrated single-plane
        grayscale images; adds physical coordinates for calibrated images,
        `c`/`z`/`t` indices for stacks/hyperstacks, `(r,g,b)` unpacking for
        packed `COLOR_RGB`, and safe `NaN`/`Inf`/`-Inf` formatting for floats.
        """
        raw = imp.plane()[oy, ox]
        if getattr(imp, "image_type", None) == image_plus.COLOR_RGB:
            packed = int(raw) & 0xFFFFFFFF
            val_str = (
                f"({(packed >> 16) & 0xFF},"
                f"{(packed >> 8) & 0xFF},"
                f"{packed & 0xFF})"
            )
        elif isinstance(raw, (float, np.floating)):
            fv = float(raw)
            if math.isnan(fv):
                val_str = "NaN"
            elif math.isinf(fv):
                val_str = "-Inf" if fv < 0 else "Inf"
            else:
                val_str = f"{raw}"
        else:
            val_str = f"{raw}"

        x_part = f"x={ox}"
        y_part = f"y={oy}"
        cal = getattr(imp, "calibration", None)
        if cal is not None:
            unit = (getattr(cal, "unit", None) or "").strip()
            try:
                pw = float(getattr(cal, "pixel_width", 1.0))
                ph = float(getattr(cal, "pixel_height", 1.0))
            except (TypeError, ValueError):
                pw = ph = float("nan")
            if (unit and unit != "pixel"
                    and math.isfinite(pw) and pw > 0.0
                    and math.isfinite(ph) and ph > 0.0):
                px = (cal.get_x(ox) if hasattr(cal, "get_x")
                      else (ox - getattr(cal, "x_origin", 0.0)) * pw)
                py = (cal.get_y(oy) if hasattr(cal, "get_y")
                      else (oy - getattr(cal, "y_origin", 0.0)) * ph)
                y_unit = (cal.get_y_unit() if hasattr(cal, "get_y_unit") else unit) or unit
                if math.isfinite(px) and math.isfinite(py):
                    x_part = f"x={ox} ({px:.2f} {unit})"
                    y_part = f"y={oy} ({py:.2f} {y_unit})"

        parts = [x_part, y_part]
        nc = int(getattr(imp, "n_channels", 1) or 1)
        nz = int(getattr(imp, "n_slices", 1) or 1)
        nt = int(getattr(imp, "n_frames", 1) or 1)
        if nc > 1 or nz > 1 or nt > 1:
            pos = getattr(imp, "position", (1, 1, 1))
            if nc > 1:
                parts.append(f"c={int(pos[0])}/{nc}")
            if nz > 1:
                parts.append(f"z={int(pos[1])}/{nz}")
            if nt > 1:
                parts.append(f"t={int(pos[2])}/{nt}")
        parts.append(f"value={val_str}")
        return ", ".join(parts)

    def _moved(self, e):
        """The body of ij1's own `ImageCanvas.mouseMoved`. See `mouseMoveEvent`."""
        sx, sy = self.event_logical_pos(e)
        ox, oy = self.logical_to_image(sx, sy)
        # `ImageCanvas.setCursor`'s first three lines, `:614-617`: written on every
        # move whether or not the pointer is over the image, because `getCursorLoc`
        # has no in-bounds test either. `mouseExited` goes false in the same three,
        # and `cursorOverImage()` is what `Zoom.run` reads it through.
        self._cursor = (ox, oy)
        self.state.mouse_exited = False                       # :617
        if 0 <= ox < self.iw and 0 <= oy < self.ih:
            self.win.app.set_status(
                self._format_hover_status(self.imp, ox, oy))
        if not (e.buttons() & Qt.LeftButton):
            return
        if self._scroll_start is not None:                    # scroll, :1033-1048
            sx0, sy0, src_x0, src_y0 = self._scroll_start
            dx = int((sx0 - sx) / self.mag)
            dy = int((sy0 - sy) / self.mag)
            self.src[0] = max(0, min(src_x0 + dx, self.iw - self.src[2]))
            self.src[1] = max(0, min(src_y0 + dy, self.ih - self.src[3]))
            self.update()
            return
        if self._drag_mode == "resize":                       # :1369-1371, Roi.moveHandle
            if self._resize_base_roi is not None and self._active_handle >= 0:
                if self._resize_base_roi.type in (roi.RECTANGLE, roi.OVAL):
                    rx = image_canvas.off_screen_x2(self.src[0], sx, self.mag)
                    ry = image_canvas.off_screen_x2(self.src[1], sy, self.mag)
                else:
                    rx, ry = ox, oy
                self.imp.roi = replace(
                    roi.resize_roi_by_handle(
                        self._resize_base_roi, self._active_handle, rx, ry,
                    ),
                    state=roi.MOVING_HANDLE,
                )
                self.update()
            return
        if self._drag_mode == "move":                         # :1369-1371, Roi.move
            if self._move_base_roi is not None and self._drag_from is not None:
                dx = ox - self._drag_from[0]
                dy = oy - self._drag_from[1]
                self.imp.roi = replace(
                    roi.move_roi(self._move_base_roi, dx, dy),
                    state=roi.MOVING,
                )
                self.update()
            return
        if self._drag_from is None:
            return
        if self._drag_tool in (image_canvas_toolbar.RECTANGLE,
                               image_canvas_toolbar.OVAL):
            x0, y0 = self._drag_from
            x1 = image_canvas.off_screen_x2(self.src[0], sx, self.mag)
            y1 = image_canvas.off_screen_x2(self.src[1], sy, self.mag)
            roi_type = (roi.OVAL if self._drag_tool == image_canvas_toolbar.OVAL
                        else roi.RECTANGLE)
            corner_d = (
                (rect_tool_options._arc_size or 20)
                if (roi_type == roi.RECTANGLE
                    and image_canvas_toolbar.rect_type == image_canvas_toolbar.ROUNDED_RECT_ROI)
                else 0
            )
            self.imp.roi = roi.Roi(
                x=min(x0, x1), y=min(y0, y1),
                width=abs(x1 - x0), height=abs(y1 - y0),
                type=roi_type, corner_diameter=corner_d, state=roi.CONSTRUCTING,
            )
            self.update()
        elif self._drag_tool == image_canvas_toolbar.LINE:
            x0, y0 = self._drag_from
            x1 = image_canvas.off_screen_x(self.src[0], sx, self.mag)
            y1 = image_canvas.off_screen_x(self.src[1], sy, self.mag)
            subtype = (roi_decoder.SUBTYPE_ARROW
                       if image_canvas_toolbar.arrow_mode else 0)
            self.imp.roi = roi.Roi(
                x=min(x0, x1), y=min(y0, y1),
                width=abs(x1 - x0), height=abs(y1 - y0),
                type=roi.LINE, subtype=subtype,
                bounds=(float(x0), float(y0), float(x1), float(y1)),
                state=roi.CONSTRUCTING,
            )
            self.update()
        elif (self._drag_mode == "create"
              and self._drag_tool in (image_canvas_toolbar.FREEROI,
                                      image_canvas_toolbar.FREELINE)
              and self._free_pts is not None):
            if (ox, oy) != self._free_pts[-1]:
                self._free_pts.append((ox, oy))
            xs = [p[0] for p in self._free_pts]
            ys = [p[1] for p in self._free_pts]
            free_type = (roi.FREEROI
                         if self._drag_tool == image_canvas_toolbar.FREEROI
                         else roi.FREELINE)
            self.imp.roi = replace(
                roi.polygon_roi_from_points(xs, ys, free_type),
                state=roi.CONSTRUCTING,
            )
            self.update()

    def enterEvent(self, e):
        """`ImageCanvas.mouseEntered`'s chain, and ij1's own body is a plug-in tool hook.

        `ImageCanvas.mouseEntered:1352-1359` is `PlugInTool.mouseEntered` and then
        `setCursor`; PyFiji has no plug-in tools and Qt sets the cursor from the widget's
        own property, so there is nothing of ij1's to run before the dispatch and no
        `_entered` to split out. The registry is the whole of what this method does, and it
        exists because `MouseListener` declares five callbacks and a registry that
        delivered four would be a registry with a hole in it.

        `QEnterEvent` is a `QSinglePointEvent` and carries `position()`, so the
        `mouse_event` conversion is the same one; `button()` answers `NoButton`, which
        `BUTTON_FOR_QT.get` turns into AWT's `NOBUTTON` — the value AWT gives an enter too.
        """
        dispatch(self.state, "mouse_entered", awt_events.mouse_event(self.state, e))

    def leaveEvent(self, _):
        """`ImageCanvas.mouseExited`, ImageCanvas.java:1337-1348 — its last line.

        The three above it are the plug-in tool hook (PyFiji has no tools),
        `setCursor(defaultCursor)` (Qt restores the parent's cursor on its own) and
        `IJ.showStatus("")`, which is transcribed because a stale `x=…, y=…` readout
        under a pointer that has left the image is a wrong reading, not a stale one.

        **`QLeaveEvent` carries no position**, which is why this one builds its record from
        the canvas's own last cursor rather than from the event, and why the parameter
        stays unread. AWT's `mouseExited` does carry a point — the one just outside the
        component — and `ui/awt_events.DISAGREEMENTS` records the bigger half of the same
        entry, that Qt withholds this event entirely while a button is held.
        """
        IJ.show_status("")                                    # :1346
        self.state.mouse_exited = True                        # :1347
        ox, oy = self.state.get_cursor_loc()
        dispatch(self.state, "mouse_exited", awt_listener.MouseEvent(
            source=self.state, x=self.state.screen_x(ox), y=self.state.screen_y(oy)))

    def mouseReleaseEvent(self, e):
        """`ImageCanvas.mouseReleased`'s first statement, and then the chain.

        `Orthogonal_Views.mouseReleased:690-722` is the listener that needs this: it
        compares the XY canvas's source rectangle against the one its own `mousePressed`
        saved and scrolls the two derived views by the same delta, so a port that
        dispatched the press and not the release would pan the main image and leave the
        other two where they were.
        """
        self._released()
        dispatch(self.state, "mouse_released",
                 awt_events.mouse_event(self.state, e, click_count=1))

    def _released(self):
        """The body of ij1's own `ImageCanvas.mouseReleased`. See `mouseReleaseEvent`."""
        # `mouseReleased`'s first statement, `:1600-1602`, and it is what makes the timer a
        # *long* click: without the cancel every press would raise a popup a second later.
        if self._press_timer is not None:
            self._press_timer.stop()
        cur = self.imp.roi
        if self._drag_mode == "resize":
            if cur is not None and cur.state == roi.MOVING_HANDLE:
                self.imp.set_roi(replace(cur, state=roi.NORMAL),
                                 update_display=False)
        elif self._drag_mode == "move":
            if cur is not None and cur.state == roi.MOVING:
                self.imp.set_roi(replace(cur, state=roi.NORMAL),
                                 update_display=False)
        elif cur is not None and cur.state == roi.CONSTRUCTING:
            if self._drag_tool in (image_canvas_toolbar.RECTANGLE,
                                   image_canvas_toolbar.OVAL):
                if cur.width == 0 or cur.height == 0:         # :1636-1641
                    self.imp.delete_roi()
                else:
                    finalized = replace(cur, state=roi.NORMAL)
                    self.imp.set_roi(finalized, update_display=False)
                    self._record_created_roi(finalized)
            elif (self._drag_tool == image_canvas_toolbar.LINE
                  and cur.type == roi.LINE):
                finalized = replace(cur, state=roi.NORMAL)
                self.imp.set_roi(finalized, update_display=False)
                self._record_created_roi(finalized)
            elif (self._drag_tool == image_canvas_toolbar.FREEROI
                  and cur.type == roi.FREEROI):
                if (self._free_pts is not None
                        and len(self._free_pts) >= 3
                        and (cur.width > 0 or cur.height > 0)):
                    finalized = replace(cur, state=roi.NORMAL)
                    self.imp.set_roi(finalized, update_display=False)
                    self._record_created_roi(finalized)
                else:
                    self.imp.delete_roi()
            elif (self._drag_tool == image_canvas_toolbar.FREELINE
                  and cur.type == roi.FREELINE):
                if self._free_pts is not None and len(self._free_pts) >= 2:
                    finalized = replace(cur, state=roi.NORMAL)
                    self.imp.set_roi(finalized, update_display=False)
                    self._record_created_roi(finalized)
                else:
                    self.imp.delete_roi()
        self._drag_mode = None
        self._active_handle = -1
        self._move_base_roi = None
        self._resize_base_roi = None
        self._free_pts = None
        self._drag_from = None
        self._drag_tool = None
        self._scroll_start = None
        self.update()
