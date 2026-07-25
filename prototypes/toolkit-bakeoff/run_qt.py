"""PROTOTYPE — PySide6/Qt candidate for the toolkit bake-off (PyFiji issue #4).

Run:  .venv/Scripts/python.exe prototypes/toolkit-bakeoff/run_qt.py
Keys: +/-  zoom      arrows pan      r  toggle ROI      p  perf benchmark
      drag with the rectangle tool to draw a ROI; scroll to pan, ctrl+scroll to zoom
"""
import sys
import time

import numpy as np
from PySide6.QtCore import Qt, QRect, QPoint
from PySide6.QtGui import (QPainter, QColor, QImage, QFont, QPolygon, QPen,
                           QFontMetrics, QAction, QKeySequence)
from PySide6.QtWidgets import (QApplication, QWidget, QMenuBar, QLabel,
                               QVBoxLayout, QHBoxLayout, QMenu)

import ij_spec as S


class QtPainter:
    """Painter-protocol adapter. Java drawRect/drawOval span w+1 px; QPainter's
    integer overloads use the same corner-to-corner convention, so these map
    one-to-one with no fudge factor."""

    def __init__(self, qp):
        self.qp = qp
        self._c = QColor(0, 0, 0)

    def set_antialias(self, on):
        """Qt is the only candidate that can switch this per primitive, which is
        what reproducing Java2D's ANTIALIAS_ON + STROKE_NORMALIZE requires:
        crisp 1 px bevels, smoothed diagonal icon strokes."""
        self.qp.setRenderHint(QPainter.Antialiasing, on)

    def set_color(self, rgb):
        self._c = QColor(*rgb)
        self.qp.setPen(QPen(self._c, 1))
        self.qp.setBrush(self._c)

    def fill_rect(self, x, y, w, h):
        self.qp.fillRect(x, y, w, h, self._c)

    def draw_line(self, x1, y1, x2, y2):
        self.qp.drawLine(x1, y1, x2, y2)

    def draw_rect(self, x, y, w, h):
        self.qp.setBrush(Qt.NoBrush)
        self.qp.drawRect(x, y, w, h)
        self.qp.setBrush(self._c)

    def draw_oval(self, x, y, w, h):
        self.qp.setBrush(Qt.NoBrush)
        self.qp.drawEllipse(x, y, w, h)
        self.qp.setBrush(self._c)

    def draw_polyline(self, pts):
        self.qp.setBrush(Qt.NoBrush)
        self.qp.drawPolyline(QPolygon([QPoint(x, y) for x, y in pts]))
        self.qp.setBrush(self._c)

    def fill_polygon(self, pts):
        self.qp.drawPolygon(QPolygon([QPoint(x, y) for x, y in pts]))

    def draw_string(self, s, x, y):
        self.qp.drawText(x, y, s)


class Toolbar(QWidget):
    def __init__(self, app_win):
        super().__init__()
        self.app_win = app_win
        self.current = 0
        self.setFixedSize(S.TOOLBAR_W, S.TOOLBAR_H)
        self.setMouseTracking(True)

    def paintEvent(self, _):
        qp = QPainter(self)
        # Toolbar.java:293-294 — both hints unconditionally on.
        # TEXT_ANTIALIASING is unconditional in ij1; ANTIALIASING is toggled per
        # primitive by draw_toolbar via the adapter's set_antialias.
        qp.setRenderHint(QPainter.TextAntialiasing, True)
        qp.setFont(QFont(S.UI_FONT_FAMILY, 11))
        S.draw_toolbar(QtPainter(qp), self.current)

    def mousePressEvent(self, e):
        t = S.tool_at(e.position().x())
        if t is not None and t in S.TOOL_ICONS:
            self.current = t
            self.update()
            self.app_win.set_status(S.TOOL_STATUS[t])

    def mouseMoveEvent(self, e):
        t = S.tool_at(e.position().x())
        if t is not None and t < len(S.TOOL_NAMES):
            self.app_win.set_status(S.TOOL_STATUS[t])


class ProgressBar(QWidget):
    def __init__(self):
        super().__init__()
        self.progress = None
        self.setFixedSize(S.PROGRESS_W, S.PROGRESS_H)

    def paintEvent(self, _):
        qp = QPainter(self)
        S.draw_progress_bar(QtPainter(qp), self.progress)


class MainWindow(QWidget):
    """ij.ImageJ is an AWT Frame with BorderLayout: toolbar Center, status
    South, and the menu bar as the frame's *native* menu bar."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("ImageJ")
        self.setStyleSheet(f"background-color: rgb{S.BACKGROUND};")
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)

        self.menubar = QMenuBar()
        self.menubar.setFont(QFont(S.MENU_FONT_FAMILY, S.MENU_FONT_SIZE))
        # Qt's default QMenuBar item padding is wider than Win32's and forces the
        # main window to 723 px, against ij1's 609. Tightening the padding brings
        # the client width to exactly 609 — see probe_menufont.py. This is the
        # divergence that makes Qt's menu bar *tunable* where Tk's and wx's
        # unsettable menu font is not.
        self.menubar.setStyleSheet(
            "QMenuBar { padding: 0px; margin: 0px; spacing: 0px; }"
            "QMenuBar::item { padding: 2px 6px; margin: 0px; }")
        self._build_menus()
        v.addWidget(self.menubar)

        self.toolbar = Toolbar(self)
        v.addWidget(self.toolbar)

        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        self.status = QLabel("ImageJ 1.54u8; Java 1.8.0_322 [64-bit]; "
                             "638 commands; 92 macros")
        self.status.setFont(QFont(S.UI_FONT_FAMILY, S.STATUS_FONT_SIZE - 2))
        row.addWidget(self.status, 1)
        self.pbar = ProgressBar()
        row.addWidget(self.pbar)
        v.addLayout(row)

        self.setFixedSize(self.sizeHint())
        self.image_windows = []

    def _build_menus(self):
        for name, items in S.MENUS:
            m = self.menubar.addMenu(name)
            m.setFont(QFont(S.MENU_FONT_FAMILY, S.MENU_FONT_SIZE))
            for label in items:
                if label == "-":
                    m.addSeparator()
                elif label.endswith(">"):
                    sub = m.addMenu(label[:-1])
                    sub.setFont(QFont(S.MENU_FONT_FAMILY, S.MENU_FONT_SIZE))
                    for si in S.SUBMENU_ITEMS.get(label, ["(contents)"]):
                        sub.addAction(si)
                else:
                    txt, _, sc = label.rpartition(" ^")
                    act = QAction(txt or label, self)
                    if txt:      # "^^X" in the spec means Ctrl+Shift+X
                        mods = "Ctrl+Shift+" if sc.startswith("^") else "Ctrl+"
                        act.setShortcut(QKeySequence(mods + sc.lstrip("^")))
                    m.addAction(act)

    def set_status(self, s):
        self.status.setText(s)

    def open_image(self, img16, name):
        w = ImageWindow(self, img16, name)
        self.image_windows.append(w)
        w.show()
        return w


class Canvas(QWidget):
    """ij.gui.ImageCanvas — sole owner of the image->screen mapping."""

    def __init__(self, win, img16):
        super().__init__()
        self.win = win
        self.img16 = img16
        self.ih, self.iw = img16.shape
        self.mag = 1.0
        self.src = [0, 0, self.iw, self.ih]
        self.dmin, self.dmax = S.auto_range(img16)
        self.roi = None                       # image coords (x, y, w, h)
        self._drag_from = None
        self._qimg = None
        self._rebuild()
        self.setMouseTracking(True)

    def _rebuild(self):
        disp = S.to_display(self.img16, self.dmin, self.dmax)
        disp = np.ascontiguousarray(disp)
        self._disp = disp
        self._qimg = QImage(disp.data, self.iw, self.ih, disp.strides[0],
                            QImage.Format_Grayscale8)

    def fit(self, dst_w, dst_h):
        self.setFixedSize(dst_w, dst_h)

    def paintEvent(self, _):
        qp = QPainter(self)
        # ImageCanvas.java:249-259 — nearest-neighbour zooming IN, quality
        # rendering zooming OUT, and no hint at all at exactly 1.0.
        if self.mag < 1.0:
            qp.setRenderHint(QPainter.SmoothPixmapTransform, True)
        sx, sy, sw, sh = self.src
        dw = int(sw * self.mag + 0.5)
        dh = int(sh * self.mag + 0.5)
        qp.drawImage(QRect(0, 0, dw, dh), self._qimg, QRect(sx, sy, sw, sh))
        if self.roi:
            # Antialiasing MUST be off for the ROI. A 1 px axis-aligned line on
            # integer coords straddles two pixel rows at 50% each, so #FFFF00
            # renders as olive rather than yellow. Qt can do either; Tk can only
            # do crisp; Dear PyGui always antialiases.
            qp.setRenderHint(QPainter.Antialiasing, False)
            rx, ry, rw, rh = self.roi
            S.draw_roi(QtPainter(qp),
                       S.screen_x(sx, rx, self.mag), S.screen_x(sy, ry, self.mag),
                       int(rw * self.mag), int(rh * self.mag), self.mag)
        if sw < self.iw or sh < self.ih:
            self._zoom_indicator(qp)

    def _zoom_indicator(self, qp):
        """ImageCanvas.drawZoomIndicator — a 64 px box in the top-left."""
        size = 64
        w = int(size * self.iw / max(self.iw, self.ih))
        h = int(size * self.ih / max(self.iw, self.ih))
        qp.setPen(QPen(QColor(128, 128, 128), 1))
        qp.setBrush(Qt.NoBrush)
        qp.drawRect(10, 10, w, h)
        sx, sy, sw, sh = self.src
        qp.setPen(QPen(QColor(*S.ROI_COLOR), 1))
        qp.drawRect(10 + int(w * sx / self.iw), 10 + int(h * sy / self.ih),
                    max(1, int(w * sw / self.iw)), max(1, int(h * sh / self.ih)))

    # -- interaction ------------------------------------------------------
    def zoom(self, factor_up, cx=None, cy=None):
        new = S.higher_zoom(self.mag) if factor_up else S.lower_zoom(self.mag)
        if new == self.mag:
            return
        cx = self.width() // 2 if cx is None else cx
        cy = self.height() // 2 if cy is None else cy
        ox = S.off_screen_x(self.src[0], cx, self.mag)
        oy = S.off_screen_x(self.src[1], cy, self.mag)
        self.mag = new
        self.src = list(S.adjust_source_rect(new, ox, oy, self.width(),
                                             self.height(), self.iw, self.ih))
        self.win.refresh()
        self.update()

    def pan(self, dx, dy):
        self.src[0] = max(0, min(self.src[0] + dx, self.iw - self.src[2]))
        self.src[1] = max(0, min(self.src[1] + dy, self.ih - self.src[3]))
        self.update()

    def wheelEvent(self, e):
        # ImageWindow.java:646-685 — ctrl/shift zooms, otherwise it pans.
        rot = -1 if e.angleDelta().y() > 0 else 1
        if e.modifiers() & (Qt.ControlModifier | Qt.ShiftModifier):
            self.zoom(rot < 0, e.position().x(), e.position().y())
        else:
            self.pan(0, rot * max(self.ih // 200, 1))

    def mousePressEvent(self, e):
        self._drag_from = (S.off_screen_x2(self.src[0], e.position().x(), self.mag),
                           S.off_screen_x2(self.src[1], e.position().y(), self.mag))

    def mouseMoveEvent(self, e):
        ox = S.off_screen_x(self.src[0], e.position().x(), self.mag)
        oy = S.off_screen_x(self.src[1], e.position().y(), self.mag)
        if 0 <= ox < self.iw and 0 <= oy < self.ih:
            self.win.app.set_status(f"x={ox}, y={oy}, value={self.img16[oy, ox]}")
        if self._drag_from and (e.buttons() & Qt.LeftButton):
            x0, y0 = self._drag_from
            x1 = S.off_screen_x2(self.src[0], e.position().x(), self.mag)
            y1 = S.off_screen_x2(self.src[1], e.position().y(), self.mag)
            self.roi = (min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0))
            self.update()

    def mouseReleaseEvent(self, _):
        self._drag_from = None

    def benchmark(self, frames=120):
        """Force `frames` full repaints with the overlay present — the
        double-buffered path — and report ms/frame."""
        had = self.roi
        if not self.roi:
            self.roi = (self.src[0] + 20, self.src[1] + 20, 300, 200)
        t0 = time.perf_counter()
        for i in range(frames):
            self.pan(1 if i % 2 == 0 else -1, 0)
            self.repaint()
        dt = (time.perf_counter() - t0) / frames * 1000
        self.roi = had
        return dt


class ImageWindow(QWidget):
    """ij.gui.ImageWindow. The info line is NOT a widget: getInsets() is
    overridden to add TEXT_GAP to insets.top and paint() draws text into that
    band (trap #5). Reproduced here as a hand-painted band, not a QLabel."""

    def __init__(self, app, img16, name):
        super().__init__()
        self.app = app
        self.name = name
        self.canvas = Canvas(self, img16)
        self.canvas.setParent(self)
        ih, iw = img16.shape
        scr = QApplication.primaryScreen().availableGeometry()
        mag = S.initial_mag(iw, ih, scr.width(), scr.height())
        self.canvas.mag = mag
        self.canvas.fit(int(iw * mag), int(ih * mag))
        self._place()
        self.setStyleSheet(f"background-color: rgb{S.IMAGE_WINDOW_BG};")
        self.refresh()

    def _place(self):
        cw, ch = self.canvas.width(), self.canvas.height()
        # ImageLayout: canvas at insets.left+hgap, insets.top+vgap, where
        # insets.top already includes the 11 px text gap.
        self.canvas.move(S.HGAP, S.TEXT_GAP + S.VGAP)
        self.resize(cw + 2 * S.HGAP, ch + S.TEXT_GAP + 2 * S.VGAP)

    def refresh(self):
        self._place()
        self.setWindowTitle(S.title_bar(self.name, self.canvas.mag))
        self.update()

    def paintEvent(self, _):
        qp = QPainter(self)
        qp.fillRect(self.rect(), QColor(*S.IMAGE_WINDOW_BG))
        # MultiLineLabel.java:95 — antialiased on Windows, skipped only on Linux
        qp.setRenderHint(QPainter.TextAntialiasing, True)
        qp.setFont(QFont(S.MENU_FONT_FAMILY, 9))
        qp.setPen(QColor(*S.IMAGE_WINDOW_FG))
        ih, iw = self.canvas.img16.shape
        qp.drawText(5, S.TEXT_GAP, S.subtitle(iw, ih, 16))
        # ImageWindow.java:404-411 — 1 px border, drawn by the WINDOW not the
        # canvas, and only on the Windows/mac branch.
        c = self.canvas
        qp.setPen(QColor(*S.IMAGE_WINDOW_FG))
        qp.drawRect(c.x() - 1, c.y() - 1, c.width() + 1, c.height() + 1)

    def keyPressEvent(self, e):
        k = e.text()
        if k in "+=":
            self.canvas.zoom(True)
        elif k == "-":
            self.canvas.zoom(False)
        elif k == "r":
            self.canvas.roi = None if self.canvas.roi else (100, 100, 400, 260)
            self.canvas.update()
        elif k == "p":
            ms = self.canvas.benchmark()
            self.app.set_status(f"Qt: {ms:.2f} ms/frame at "
                                f"{self.canvas.mag:.3g}x ({1000/ms:.0f} fps)")
            print(f"[qt] {ms:.2f} ms/frame  mag={self.canvas.mag:.3g}  "
                  f"canvas={self.canvas.width()}x{self.canvas.height()}")
        elif e.key() == Qt.Key_Left:
            self.canvas.pan(-10, 0)
        elif e.key() == Qt.Key_Right:
            self.canvas.pan(10, 0)
        elif e.key() == Qt.Key_Up:
            self.canvas.pan(0, -10)
        elif e.key() == Qt.Key_Down:
            self.canvas.pan(0, 10)


def main():
    shot = "--shot" in sys.argv
    app = QApplication(sys.argv)
    win = MainWindow()
    win.move(60, 60)
    win.show()
    img = S.make_test_image(2048, 2048)
    iw = win.open_image(img, "cam0_green_z35250.tif")
    iw.move(60, win.y() + win.frameGeometry().height() + 5)
    iw.canvas.roi = (60, 40, 300, 190)
    iw.canvas.update()

    fm = QFontMetrics(QFont(S.MENU_FONT_FAMILY, S.MENU_FONT_SIZE))
    if not shot:
        sys.exit(app.exec())

    import shots

    def capture():
        ms1 = iw.canvas.benchmark(60)
        iw.canvas.zoom(True)              # 1.0 -> 1.5, nearest-neighbour path
        iw.canvas.zoom(True)              # -> 2.0
        app.processEvents()
        ms2 = iw.canvas.benchmark(60)
        for _ in range(6):
            iw.canvas.zoom(False)         # down past 1.0 into quality rendering
        app.processEvents()
        ms3 = iw.canvas.benchmark(60)
        for _ in range(4):
            iw.canvas.zoom(True)
        iw.canvas.roi = (60, 40, 300, 190)
        iw.refresh()
        app.processEvents()
        def render(widget):
            def go():
                from PIL import Image
                pm = widget.grab()
                im = pm.toImage().convertToFormat(QImage.Format_RGB888)
                ptr = im.constBits()
                return Image.frombytes("RGB", (im.width(), im.height()),
                                       bytes(ptr), "raw", "RGB",
                                       im.bytesPerLine())
            return go

        # Qt's own stay-on-top, so this candidate is captured the same way as
        # the other three (real screen grab, OS title bar included) rather than
        # via the in-process render, which shows the client area only.
        for w in (win, iw):
            w.setWindowFlag(Qt.WindowStaysOnTopHint, True)
            w.show()
            w.raise_()
        app.processEvents()
        hwnd_main, hwnd_img = int(win.winId()), int(iw.winId())
        shots.grab(hwnd_main, "qt-main", app.processEvents, render(win),
                   validate=shots.make_validator(shots.TOOLBAR_FACE, 0.01),
                   move=lambda x, y: win.move(x, y))
        shots.grab(hwnd_img, "qt-image", app.processEvents, render(iw),
                   validate=shots.make_validator(shots.ROI_YELLOW, 0.0001),
                   move=lambda x, y: iw.move(x, y))
        shots.record("qt", {
            "toolkit": f"PySide6 {__import__('PySide6').__version__} (Qt 6)",
            "license": "LGPLv3 / commercial",
            "toolbar_size": f"{win.toolbar.width()}x{win.toolbar.height()}",
            "toolbar_target": f"{S.TOOLBAR_W}x{S.TOOLBAR_H}",
            "main_window_client": f"{win.width()}x{win.height()}",
            "menubar_height": win.menubar.height(),
            "menu_native_win32": shots.has_native_menu(hwnd_main),
            "win32_menu_row_height": shots.native_menu_metrics()["SM_CYMENU"],
            "menu_15pt_advance_n": fm.horizontalAdvance("n"),
            "menu_15pt_ascent": fm.ascent(),
            "menu_15pt_height": fm.height(),
            "device_pixel_ratio": win.devicePixelRatio(),
            "ms_per_frame_mag1": round(ms1, 2),
            "ms_per_frame_mag2": round(ms2, 2),
            "ms_per_frame_zoomed_out": round(ms3, 2),
            "image": "2048x2048 16-bit, ROI overlay present (double-buffered path)",
        })
        app.quit()

    from PySide6.QtCore import QTimer
    QTimer.singleShot(1200, capture)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
