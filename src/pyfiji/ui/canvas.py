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
import numpy as np
from PySide6.QtCore import QRect, Qt, QTimer
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import QWidget

from pyfiji.ij1 import awt_listener, image_canvas, image_plus, roi
from pyfiji.ij1 import toolbar as image_canvas_toolbar
from pyfiji.ij1.ij import IJ
from pyfiji.ui import awt_events
from pyfiji.ui.awt_events import dispatch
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
        self.roi = None                       # image coords (x, y, w, h)
        self._drag_from = None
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
    def _cursor(self):
        return self.state.get_cursor_loc()

    @_cursor.setter
    def _cursor(self, value):
        self.state.x_mouse, self.state.y_mouse = value

    def _rebuild(self):
        """Rebuild the drawn bytes from the image's current type and range.

        For 16-bit this is a LUT rewrite and never a pixel change (trap #2) — the
        source samples are untouched, so widening the range recovers everything.
        **After a conversion it is a pixel change**, because the conversion already
        rewrote the samples; that is the whole point of `Image ▸ Type ▸ 8-bit` and
        why this has to be re-run rather than merely repainted.

        The **format** can move too, not just the bytes: `Image ▸ Type ▸ 8-bit` on an RGB
        image takes the buffer from 4 bytes per pixel to 1, so the `QImage` is rebuilt
        from the colour model every time rather than being reconfigured in place.
        """
        pixels, color_model = self.imp.display_image()
        disp = np.ascontiguousarray(pixels)
        self._disp = disp                     # keep the buffer alive for QImage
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

    def paintEvent(self, _):
        qp = QPainter(self)
        # Smooth zooming OUT, nearest-neighbour zooming IN, nothing at 1.0.
        if self.mag < 1.0 and image_canvas.SMOOTH_BELOW_1X:
            qp.setRenderHint(QPainter.SmoothPixmapTransform, True)
        sx, sy, sw, sh = self.src
        dw = int(sw * self.mag + 0.5)
        dh = int(sh * self.mag + 0.5)
        qp.drawImage(QRect(0, 0, dw, dh), self._qimg, QRect(sx, sy, sw, sh))
        if self.roi:
            # Antialiasing MUST be off here. A 1 px axis-aligned line on integer
            # coordinates straddles two pixel rows at 50% each, and #FFFF00 at
            # 50% coverage renders as olive rather than yellow.
            qp.setRenderHint(QPainter.Antialiasing, False)
            rx, ry, rw, rh = self.roi
            roi.draw_roi(QtPainter(qp),
                         image_canvas.screen_x(sx, rx, self.mag),
                         image_canvas.screen_x(sy, ry, self.mag),
                         int(rw * self.mag), int(rh * self.mag), self.mag)
        if sw < self.iw or sh < self.ih:
            self._zoom_indicator(qp)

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
            self.zoom(rot < 0, e.position().x(), e.position().y())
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
        """`ImagePlus.getRoi()` — the selection as ij1's value object, or `None`.

        This canvas holds a box, because a rectangle drag is the one selection it can make.
        The `Roi` it hands out is therefore always `RECTANGLE` and always `NORMAL`, which is
        why two of `image_canvas.popup_for`'s four arms and two clauses of
        `long_click_outcome`'s `unchanged` are reachable through those functions' parameters
        and not from anything a user can do here. Named rather than left implicit: the rules
        are complete and the *tools* that would reach the rest are what is missing.
        """
        if self.roi is None:
            return None
        x, y, w, h = self.roi
        return roi.Roi(x=x, y=y, width=w, height=h)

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
        return (e.position().x(), e.position().y(), at.x(), at.y(),
                bool(mods & Qt.AltModifier), bool(mods & Qt.ShiftModifier))

    def handle_popup_menu(self, click):
        """`ImageCanvas.handlePopupMenu`, `:1304-1334` — which popup, or neither.

        Two coordinate spaces, as ij1 has: the gate is tested in **image** coordinates
        (`offScreenX/Y` of the click, `:1307-1308`) and the popup is raised at the
        **screen** point. `image_canvas.popup_for` is the rule; this is the wiring, and what
        it can supply is a rectangle, a tool id and the two modifiers.

        The two arms it can reach have no work to do here beyond returning: PyFiji has no
        brush tool, so `BRUSH_TOOL` cannot arrive, and no polygon tool, so
        `FINALISE_POLYGON`'s two `handleMouseUp` calls have nothing to finalise. Both are
        left as a bare return **with the verdict named**, so the day either tool lands the
        line that has to change is this one rather than a rule buried in `ij1/`.
        """
        sx, sy, gx, gy, alt, shift = click
        tool = image_canvas_toolbar.tool_id(self.win.app.toolbar.current)
        ox = image_canvas.off_screen_x(self.src[0], sx, self.mag)
        oy = image_canvas.off_screen_x(self.src[1], sy, self.mag)
        verdict = image_canvas.popup_for(
            self.selection(), ox, oy, tool,
            # `Toolbar.getBrushSize()`, which is 0 unless the oval tool's own brush option
            # is on (measured; `docs/wayfinder/roi-popup-env.tsv`). PyFiji has no such
            # option, so this is the one input here that is a constant rather than a read.
            brush_size=0, alt=alt, shift=shift)
        if verdict == image_canvas.ROI_POPUP:
            return self.win.app.show_roi_popup(self, gx, gy)
        if verdict == image_canvas.IMAGE_POPUP:
            return self.win.app.show_image_popup(self, gx, gy)
        return None                       # BRUSH_TOOL, FINALISE_POLYGON — see above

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
        tool = image_canvas_toolbar.tool_id(self.win.app.toolbar.current)
        if image_canvas.raises_popup_menu(tool, e.button() == Qt.RightButton):
            self.handle_popup_menu(self._click(e))
            return
        # `:1305`'s `if (disablePopupMenu) return;` has no counterpart and is named rather
        # than added: the flag's **only writer in all of ij1** is
        # `Functions.java:4717`, the `setOption("DisablePopupMenu", …)` macro function. A
        # field PyFiji could never set would be a guard that cannot change an answer, which
        # is `CONTEXT.md`'s twelfth caution and the shape mutation testing kills.
        self._drag_from = (
            image_canvas.off_screen_x2(self.src[0], e.position().x(), self.mag),
            image_canvas.off_screen_x2(self.src[1], e.position().y(), self.mag))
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
        tool = image_canvas_toolbar.tool_id(self.win.app.toolbar.current)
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

    def _moved(self, e):
        """The body of ij1's own `ImageCanvas.mouseMoved`. See `mouseMoveEvent`."""
        ox = image_canvas.off_screen_x(self.src[0], e.position().x(), self.mag)
        oy = image_canvas.off_screen_x(self.src[1], e.position().y(), self.mag)
        # `ImageCanvas.setCursor`'s first three lines, `:614-617`: written on every
        # move whether or not the pointer is over the image, because `getCursorLoc`
        # has no in-bounds test either. `mouseExited` goes false in the same three,
        # and `cursorOverImage()` is what `Zoom.run` reads it through.
        self._cursor = (ox, oy)
        self.state.mouse_exited = False                       # :617
        if 0 <= ox < self.iw and 0 <= oy < self.ih:
            self.win.app.set_status(
                f"x={ox}, y={oy}, value={self.imp.plane()[oy, ox]}")
        if self._drag_from and (e.buttons() & Qt.LeftButton):
            x0, y0 = self._drag_from
            x1 = image_canvas.off_screen_x2(self.src[0], e.position().x(), self.mag)
            y1 = image_canvas.off_screen_x2(self.src[1], e.position().y(), self.mag)
            self.roi = (min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0))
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
        self._drag_from = None
