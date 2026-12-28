"""SCAFFOLDING — the Arrange Channels ThumbnailsCanvas widget and dialog, Qt over `ij1/channel_arranger.py`.

Headless-safe Qt presentation of `ChannelArranger.run` (`:37-48`) and `ThumbnailsCanvas`
(`:167-353`). Construction never shows a window on screen unless executed interactively.
"""
from __future__ import annotations

import threading

import numpy as np
import shiboken6
from PySide6.QtCore import QObject, QSize, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from pyfiji.ij1 import browser_launcher, channel_arranger, imagej
from pyfiji.ui import theme
from pyfiji.ui.fonts import ij_font
from pyfiji.ui.generic_dialog import center_on_imagej_screen

_parent = None
_bridge = None


class _ChannelArrangerBridge(QObject):
    """Thread-safe signal bridge from command threads onto the Qt GUI thread."""

    open_requested = Signal(object)


class ThumbnailsCanvasWidget(QWidget):
    """`ChannelArranger.ThumbnailsCanvas`, ChannelArranger.java:167-353."""

    def __init__(self, model: channel_arranger.ThumbnailsCanvas, parent=None):
        super().__init__(parent)
        self.model = model
        self.setMouseTracking(True)
        self.setFixedSize(self.model.preferred_width, self.model.preferred_height)
        theme.subscribe(self.apply_theme)

    def apply_theme(self, _spec=None) -> None:
        """Repaint thumbnails canvas when the active theme changes."""
        try:
            if not shiboken6.isValid(self):
                return
            self.update()
        except RuntimeError:
            pass

    def sizeHint(self) -> QSize:
        return QSize(self.model.preferred_width, self.model.preferred_height)

    def paintEvent(self, event) -> None:                         # :222-271
        del event
        painter = QPainter(self)
        painter.setFont(ij_font(imagej.UI_FONT_SIZE))
        spec = theme.current_theme()
        if spec.name == "dark":
            painter.fillRect(self.rect(), QColor(*spec.palette_window))
        m = self.model
        thumbs = dict(m.render_thumbnails())
        new_slots = dict(m.new_row_slots())
        for chn in range(1, m.n_channels + 1):
            plane = thumbs.get(chn)
            qimg = None
            if plane is not None:
                buf = np.ascontiguousarray(plane.pixels, dtype=np.uint32)
                qimg = QImage(
                    buf.data,
                    plane.width,
                    plane.height,
                    buf.strides[0],
                    QImage.Format_RGB32,
                )
            slots = [chn - 1]
            if chn in new_slots:
                slots.append(new_slots[chn])
            y1 = m.margin_y
            for row, idx in enumerate((chn - 1, new_slots.get(chn, -1))):
                if idx >= 0:
                    xx = idx * m.icon_size + m.margin_x
                    if qimg is not None:
                        painter.drawImage(xx + m.dx, y1 + m.dy, qimg)
                    painter.setPen(QColor(*spec.arranger_border))
                    painter.drawRect(xx, y1, m.icon_size, m.icon_size)
                    painter.setBrush(QColor(*spec.arranger_badge_bg))
                    painter.drawRoundedRect(
                        xx + m.icon_size // 2 - 4,
                        y1 + m.icon_size - 22,
                        18,
                        18,
                        6,
                        6,
                    )
                    painter.setBrush(Qt.NoBrush)
                    painter.setPen(QColor(*spec.arranger_text))
                    painter.drawRoundedRect(
                        xx + m.icon_size // 2 - 4,
                        y1 + m.icon_size - 22,
                        18,
                        18,
                        6,
                        6,
                    )
                    painter.drawText(xx + 52, y1 + m.icon_size - 7, str(chn))
                y1 += m.icon_size + m.separator_y
                del row
        y1 = m.margin_y + m.icon_size - 7
        painter.setPen(QColor(*spec.arranger_text))
        painter.drawText(6, y1, "Old:")
        y1 += m.icon_size + m.separator_y
        painter.drawText(6, y1, "New:")
        painter.end()

    def mouseMoveEvent(self, event) -> None:                     # :303-328
        pos = event.position()
        chn = self.model.mouse_moved(int(pos.x()), int(pos.y()))
        self.setCursor(Qt.PointingHandCursor if chn > 0 else Qt.ArrowCursor)

    def mousePressEvent(self, event) -> None:                    # :333-339
        pos = event.position()
        chn = self.model.mouse_pressed(int(pos.x()), int(pos.y()))
        if chn > 0:
            self._show_lut_popup(event.globalPosition().toPoint())
            self.update()

    def mouseReleaseEvent(self, event) -> None:                  # :341-343
        pos = event.position()
        self.model.mouse_released(int(pos.x()), int(pos.y()))

    def _show_lut_popup(self, global_pos) -> None:               # :273-292
        menu = QMenu(self)
        for item in channel_arranger.POPUP_LUTS:
            if item == "-":
                menu.addSeparator()
            else:
                menu.addAction(
                    item,
                    lambda _=False, cmd=item: self._on_lut_selected(cmd),
                )
        menu.popup(global_pos)
        self.setCursor(Qt.ArrowCursor)

    def _on_lut_selected(self, cmd: str) -> None:
        self.model.action_performed(cmd)
        self.update()


class ArrangeChannelsDialog(QDialog):
    """`Arrange Channels` dialog holding `ThumbnailsCanvasWidget` and order field."""

    def __init__(self, arranger: channel_arranger.ChannelArranger, gd=None, parent=None):
        super().__init__(parent)
        self.arranger = arranger
        self.gd = gd
        self.setWindowTitle("Arrange Channels")

        layout = QVBoxLayout(self)
        if self.arranger.thumb_nails is not None:
            self.thumbnails_widget = ThumbnailsCanvasWidget(self.arranger.thumb_nails, self)
            layout.addWidget(self.thumbnails_widget)
        else:
            self.thumbnails_widget = None

        field_row = QHBoxLayout()
        field_row.addWidget(QLabel("New channel order:", self))
        self.order_field = QLineEdit(self.arranger.allowed_digits, self)
        self.order_field.textChanged.connect(self._on_text_changed)
        field_row.addWidget(self.order_field)
        layout.addLayout(field_row)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        self.help_button = QPushButton("Help", self)
        self.ok_button = QPushButton("OK", self)
        self.cancel_button = QPushButton("Cancel", self)
        self.help_button.clicked.connect(self._on_help)
        self.ok_button.clicked.connect(self._on_ok)
        self.cancel_button.clicked.connect(self._on_cancel)
        buttons.addWidget(self.help_button)
        buttons.addWidget(self.ok_button)
        buttons.addWidget(self.cancel_button)
        layout.addLayout(buttons)
        self._themed_dark = False
        theme.subscribe(self.apply_theme)
        self.apply_theme(theme.current_theme())
        self.adjustSize()

    def apply_theme(self, spec=None) -> None:
        """Update dialog palette/stylesheet and thumbnail canvas on theme switch."""
        try:
            if not shiboken6.isValid(self):
                return
            active = theme.current_theme() if spec is None else spec
            if active.name != "dark":
                if self._themed_dark:
                    self.setStyleSheet("")
                    self._themed_dark = False
            else:
                def _rgb(c):
                    return f"rgb({c[0]}, {c[1]}, {c[2]})"

                self.setStyleSheet(
                    f"ArrangeChannelsDialog {{ background-color: {_rgb(active.palette_window)};"
                    f" color: {_rgb(active.palette_window_text)}; }}"
                    f"QLabel {{ color: {_rgb(active.palette_window_text)}; }}"
                    f"QLineEdit {{ background-color: {_rgb(active.palette_base)};"
                    f" color: {_rgb(active.palette_text)};"
                    f" border: 1px solid {_rgb(active.palette_mid)}; padding: 2px 4px; }}"
                    f"QPushButton {{ background-color: {_rgb(active.palette_button)};"
                    f" color: {_rgb(active.palette_button_text)};"
                    f" border: 1px solid {_rgb(active.palette_light)}; padding: 3px 10px; }}"
                )
                self._themed_dark = True
            if self.thumbnails_widget is not None and shiboken6.isValid(self.thumbnails_widget):
                self.thumbnails_widget.update()
            self.update()
        except RuntimeError:
            pass

    def done(self, result: int) -> None:
        theme.unsubscribe(self.apply_theme)
        if self.thumbnails_widget is not None and shiboken6.isValid(self.thumbnails_widget):
            theme.unsubscribe(self.thumbnails_widget.apply_theme)
        super().done(result)

    def _on_text_changed(self, text: str) -> None:               # :140-163
        accepted = self.arranger.filter_order_text(text)
        if accepted != text:
            blocked = self.order_field.blockSignals(True)
            try:
                self.order_field.setText(accepted)
            finally:
                self.order_field.blockSignals(blocked)
        if self.thumbnails_widget is not None:
            self.thumbnails_widget.update()

    def _on_help(self) -> None:
        if self.gd is not None and self.gd.help_url:
            browser_launcher.BrowserLauncher.open(self.gd.help_url)

    def _on_ok(self) -> None:
        if self.gd is not None:
            for cell in self.gd.cells:
                if cell.kind == "TextField":
                    cell.text = self.order_field.text()
                    break
            self.gd.was_canceled = False
            self.gd.was_oked = True
        self.accept()

    def reject(self) -> None:
        if self.gd is not None:
            self.gd.was_canceled = True
            self.gd.was_oked = False
        super().reject()

    def _on_cancel(self) -> None:
        self.reject()


def create_panel(imp, parent=None) -> ThumbnailsCanvasWidget:
    """Create a standalone headless-safe `ThumbnailsCanvasWidget` for `imp`."""
    return ThumbnailsCanvasWidget(channel_arranger.ThumbnailsCanvas(imp), parent=parent)


def run_modal(dlg: ArrangeChannelsDialog) -> int:
    """`exec()` behind a hook name so tests can intercept modal loops."""
    return dlg.exec()


def _open(payload) -> None:
    arranger, gd, box = payload
    try:
        parent = _parent if (_parent is not None and shiboken6.isValid(_parent)) else None
        dlg = ArrangeChannelsDialog(arranger, gd, parent=parent)
        center_on_imagej_screen(dlg)
        run_modal(dlg)
        box["dlg"] = dlg
    except BaseException as exc:
        box["error"] = exc
    finally:
        box["done"].set()


def _show(arranger, gd):
    box = {"done": threading.Event(), "dlg": None, "error": None}
    if _bridge is not None and shiboken6.isValid(_bridge) and QApplication.instance() is not None:
        _bridge.open_requested.emit((arranger, gd, box))
        box["done"].wait()
    else:
        _open((arranger, gd, box))
    if box["error"] is not None:
        raise box["error"]
    return box["dlg"]


def install(main_window=None):
    """Thread-safely install `channel_arranger.show_listener` onto the GUI thread."""
    global _parent, _bridge
    _parent = main_window
    if _bridge is None or not shiboken6.isValid(_bridge):
        _bridge = _ChannelArrangerBridge()
        _bridge.open_requested.connect(_open)
    channel_arranger.show_listener = _show
    return _show


def install_show_listener(auto_accept: bool = False):
    """Install the `channel_arranger.show_listener` seam."""
    def _listener(arranger, gd):
        dlg = ArrangeChannelsDialog(arranger, gd)
        if auto_accept:
            dlg._on_ok()
            return dlg
        run_modal(dlg)
        return dlg

    channel_arranger.show_listener = _listener
    return _listener
