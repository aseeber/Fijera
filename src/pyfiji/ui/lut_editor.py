"""SCAFFOLDING — the LUT Editor ColorPanel widget and dialog, Qt over `ij1/lut_editor.py`.

Provides `ColorPanelWidget` (`LUT_Editor.ColorPanel`, `:442-474`) and `LutEditorDialog`
(`LUT_Editor.run`, `:42-60`), headless-safe until shown or executed.
"""
from __future__ import annotations

import threading

import shiboken6
from PySide6.QtCore import QObject, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QApplication,
    QColorDialog,
    QDialog,
    QHBoxLayout,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from pyfiji.ij1 import lut_editor
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui import theme
from pyfiji.ui.generic_dialog import center_on_imagej_screen

_parent = None
_bridge = None


class _LutEditorBridge(QObject):
    """Thread-safe signal bridge from command threads onto the Qt GUI thread."""

    open_requested = Signal(object)


def qt_color_chooser(title: str, initial_rgb: tuple[int, int, int], parent=None):
    """Modal `QColorDialog` stand-in for `ij.gui.ColorChooser` (`:202`, `:210`, `:218`)."""
    r, g, b = initial_rgb
    picked = QColorDialog.getColor(QColor(r, g, b), parent, title)
    if not picked.isValid():
        return None
    return (picked.red(), picked.green(), picked.blue())


class ColorPanelWidget(QWidget):
    """`LUT_Editor.ColorPanel` swatch grid, LUT_Editor.java:92-480."""

    def __init__(self, panel: lut_editor.ColorPanel, color_chooser=None, parent=None):
        super().__init__(parent)
        self.panel = panel
        self.color_chooser = color_chooser
        self.setMouseTracking(True)
        w, h = lut_editor.preferred_size()
        self.setFixedSize(w, h)
        theme.subscribe(self.apply_theme)

    def apply_theme(self, _spec=None) -> None:
        """Repaint swatches when the application theme changes."""
        if not shiboken6.isValid(self):
            return
        self.update()

    def sizeHint(self) -> QSize:
        return QSize(*lut_editor.preferred_size())

    def minimumSizeHint(self) -> QSize:
        return QSize(*lut_editor.minimum_size())

    def paintEvent(self, event) -> None:                         # :442-474
        del event
        if self.panel.update_lut_pending:                        # :443-446
            self.panel.update_lut()
            self.panel.update_lut_pending = False
        painter = QPainter(self)
        spec = theme.current_theme()
        ew = lut_editor.ENTRY_WIDTH
        eh = lut_editor.ENTRY_HEIGHT
        index = 0
        lo = min(self.panel.initial_c, self.panel.final_c)
        hi = max(self.panel.initial_c, self.panel.final_c)
        has_sel = self.panel.initial_c >= 0 and self.panel.final_c >= 0
        for y in range(lut_editor.ROWS):                         # :448
            for x in range(lut_editor.COLUMNS):                  # :449
                px = x * ew
                py = y * eh
                if index >= self.panel.map_size:                 # :450-452
                    painter.fillRect(px, py, ew, eh,
                                     QColor(*spec.lut_empty_bg))
                elif has_sel and lo <= index <= hi:              # :453-461
                    rgb = self.panel.colors[index] or (0, 0, 0)
                    col = QColor(*rgb).lighter(140)
                    painter.fillRect(px, py, ew, eh, col)
                    painter.setPen(QColor(255, 255, 255))
                    painter.drawRect(px, py, ew, eh)
                    painter.setPen(QColor(0, 0, 0))
                    painter.drawLine(px + ew - 1, py, px + ew - 1, py + eh)
                    painter.drawLine(px, py + eh - 1, px + ew - 1, py + eh - 1)
                else:                                            # :462-470
                    rgb = self.panel.colors[index] or (0, 0, 0)
                    r, g, b = (int(v) for v in rgb)
                    painter.fillRect(px, py, ew, eh, QColor(r, g, b))
                    highlight = (QColor(*spec.palette_light)
                                 if spec.name == "dark"
                                 else QColor(255, 255, 255))
                    painter.setPen(highlight)
                    painter.drawRect(px, py, ew - 1, eh - 1)
                    border = (QColor(*spec.image_border)
                              if spec.name == "dark" and r + g + b < 90
                              else QColor(0, 0, 0))
                    painter.setPen(border)
                    painter.drawLine(px, py, px + ew - 1, py)
                    painter.drawLine(px, py, px, py + eh - 1)
                index += 1
        painter.end()

    def mousePressEvent(self, event) -> None:                    # :180-184
        pos = event.position()
        self.panel.mouse_pressed(int(pos.x()), int(pos.y()))
        self.update()

    def mouseMoveEvent(self, event) -> None:                     # :235-254
        pos = event.position()
        if event.buttons() & Qt.LeftButton:
            self.panel.mouse_dragged(int(pos.x()), int(pos.y()))
        else:
            self.panel.mouse_moved(int(pos.x()), int(pos.y()))
        self.update()

    def mouseReleaseEvent(self, event) -> None:                  # :186-229
        pos = event.position()
        chooser = self.color_chooser
        if chooser is None and lut_editor.color_chooser_listener is None:
            def chooser(title, rgb):
                return qt_color_chooser(title, rgb, self)
        self.panel.mouse_released(int(pos.x()), int(pos.y()), color_chooser=chooser)
        self.update()


class LutEditorDialog(QDialog):
    """`LUT_Editor` dialog holding `ColorPanelWidget`, four action buttons, and OK/Cancel."""

    def __init__(self, editor: lut_editor.LUT_Editor, gd=None,
                 color_chooser=None, parent=None):
        super().__init__(parent)
        self.editor = editor
        self.gd = gd
        if self.editor.color_panel is None:
            imp = self.editor.imp if self.editor.imp is not None else WindowManager.current_image
            self.editor.color_panel = lut_editor.ColorPanel(imp)
        self.setWindowTitle(lut_editor.TITLE)

        outer = QVBoxLayout(self)
        top_row = QHBoxLayout()
        self.color_widget = ColorPanelWidget(
            self.editor.color_panel, color_chooser=color_chooser, parent=self
        )
        top_row.addWidget(self.color_widget)

        btn_col = QVBoxLayout()
        btn_col.setSpacing(5)                                    # :43, GridLayout(4, 1, 0, 5)
        self.buttons: dict[str, QPushButton] = {}
        for label in lut_editor.BUTTONS:                         # :44-55
            btn = QPushButton(label, self)
            btn.clicked.connect(lambda _=False, src=label: self._on_button(src))
            btn_col.addWidget(btn)
            self.buttons[label] = btn
        btn_col.addStretch(1)
        top_row.addLayout(btn_col)
        outer.addLayout(top_row)

        ok_cancel = QHBoxLayout()
        ok_cancel.addStretch(1)
        self.ok_button = QPushButton("OK", self)
        self.cancel_button = QPushButton("Cancel", self)
        self.ok_button.clicked.connect(self._on_ok)
        self.cancel_button.clicked.connect(self._on_cancel)
        ok_cancel.addWidget(self.ok_button)
        ok_cancel.addWidget(self.cancel_button)
        outer.addLayout(ok_cancel)
        self.adjustSize()

    def _on_button(self, label: str) -> None:
        self.editor.action_performed(label)
        self.color_widget.update()

    def _on_ok(self) -> None:
        if self.gd is not None:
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


def create_panel(imp, color_chooser=None, parent=None) -> ColorPanelWidget:
    """Create a standalone headless-safe `ColorPanelWidget` for `imp`."""
    return ColorPanelWidget(lut_editor.ColorPanel(imp), color_chooser=color_chooser, parent=parent)


def run_modal(dlg: LutEditorDialog) -> int:
    """`exec()` behind a hook name so tests can intercept modal loops."""
    return dlg.exec()


def _open(payload) -> None:
    editor, gd, box = payload
    try:
        parent = _parent if (_parent is not None and shiboken6.isValid(_parent)) else None
        dlg = LutEditorDialog(editor, gd, parent=parent)
        center_on_imagej_screen(dlg)
        run_modal(dlg)
        box["dlg"] = dlg
    except BaseException as exc:
        box["error"] = exc
    finally:
        box["done"].set()


def _show(editor, gd):
    box = {"done": threading.Event(), "dlg": None, "error": None}
    if _bridge is not None and shiboken6.isValid(_bridge) and QApplication.instance() is not None:
        _bridge.open_requested.emit((editor, gd, box))
        box["done"].wait()
    else:
        _open((editor, gd, box))
    if box["error"] is not None:
        raise box["error"]
    return box["dlg"]


def install(main_window=None):
    """Thread-safely install `lut_editor.show_listener` onto the GUI thread."""
    global _parent, _bridge
    _parent = main_window
    if _bridge is None or not shiboken6.isValid(_bridge):
        _bridge = _LutEditorBridge()
        _bridge.open_requested.connect(_open)
    lut_editor.show_listener = _show
    return _show


def install_show_listener(auto_accept: bool = False):
    """Install the `lut_editor.show_listener` seam."""
    def _listener(editor, gd):
        dlg = LutEditorDialog(editor, gd)
        if auto_accept:
            dlg._on_ok()
            return dlg
        run_modal(dlg)
        return dlg

    lut_editor.show_listener = _listener
    return _listener
