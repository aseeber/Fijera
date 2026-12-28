"""SCAFFOLDING — `ij.gui.HTMLDialog` on screen, the Qt host for `ij1/html_dialog.py`."""
from __future__ import annotations

import threading

import shiboken6
from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QHBoxLayout,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
)

from pyfiji.ij1 import html_dialog
from pyfiji.ui import theme
from pyfiji.ui.generic_dialog import center_on_imagej_screen

#: Link colour on the Dark browser base — over 7:1 against `palette_base`.
_DARK_LINK = "#7ab8ff"

_KEY_CODES = {
    Qt.Key_Return: html_dialog.VK_ENTER,
    Qt.Key_Enter: html_dialog.VK_ENTER,
    Qt.Key_Escape: html_dialog.VK_ESCAPE,
    Qt.Key_C: html_dialog.VK_C,
    Qt.Key_W: html_dialog.VK_W,
}

_parent = None
_bridge = None
_ACTIVE_DIALOGS: list[Ij1HtmlDialog] = []


class _HtmlDialogBridge(QObject):
    """Thread-safe signal bridge from command threads onto the Qt GUI thread."""

    open_requested = Signal(object)


class Ij1HtmlDialog(QDialog):
    """Qt viewer for `ij.gui.HTMLDialog` (`HTMLDialog.java:38-145`)."""

    def __init__(self, d: html_dialog.HTMLDialog, parent=None):
        super().__init__(parent)
        self.d = d
        self.setWindowTitle(d.title)
        self.setModal(d.modal)

        outer = QVBoxLayout(self)
        self.browser = QTextBrowser(self)
        self.browser.setReadOnly(True)
        self.browser.setOpenLinks(False)
        self.browser.setOpenExternalLinks(False)
        self.browser.setHtml(d.message)
        self.browser.anchorClicked.connect(self._on_anchor_clicked)
        outer.addWidget(self.browser)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        self.ok_button = QPushButton("OK", self)
        self.ok_button.clicked.connect(self._ok_clicked)
        buttons.addWidget(self.ok_button)
        buttons.addStretch(1)
        outer.addLayout(buttons)

        self.resize(520, 420)
        self._themed_dark = False
        theme.subscribe(self.apply_theme)
        self.apply_theme(theme.current_theme())

    def apply_theme(self, spec) -> None:
        """`theme.subscribe`'s callback. Light is the unstyled browser, restored only if
        Dark had been applied; Dark sets background, text and a high-contrast link colour."""
        try:
            if not shiboken6.isValid(self):
                return
            if spec.name != "dark":
                if self._themed_dark:
                    self.browser.document().setDefaultStyleSheet("")
                    self.browser.setStyleSheet("")
                    self.browser.setHtml(self.d.message)
                    self._themed_dark = False
                return
            base = "rgb({}, {}, {})".format(*spec.palette_base)
            text = "rgb({}, {}, {})".format(*spec.palette_text)
            self.browser.document().setDefaultStyleSheet(
                f"body {{ background-color: {base}; color: {text}; }}"
                f" a {{ color: {_DARK_LINK}; }}")
            self.browser.setStyleSheet(
                f"QTextBrowser {{ background-color: {base}; color: {text}; }}")
            self.browser.setHtml(self.d.message)
            self._themed_dark = True
        except RuntimeError:
            pass

    def _ok_clicked(self) -> None:
        self.d.action_performed("ok")

    def _on_anchor_clicked(self, qurl) -> None:
        url = qurl.toString()
        if url.startswith("#"):
            self.browser.scrollToAnchor(url[1:])
        self.d.hyperlink_update(url)

    def keyPressEvent(self, event) -> None:
        code = _KEY_CODES.get(event.key())
        if code is not None:
            selected = self.browser.textCursor().selectedText() if code == html_dialog.VK_C else None
            self.d.key_pressed(code, selected_text=selected)
            return
        super().keyPressEvent(event)

    def closeEvent(self, event) -> None:
        self.d.window_closing()
        super().closeEvent(event)


def run_modal(dlg: Ij1HtmlDialog) -> int:
    """`exec()` behind a hook name so tests can intercept modal loops."""
    return dlg.exec()


def run_modeless(dlg: Ij1HtmlDialog) -> None:
    """`show()` behind a hook name for non-modal `HTMLDialog(..., modal=False)`."""
    dlg.show()


def _open(payload) -> None:
    d, box = payload
    try:
        parent = _parent if (_parent is not None and shiboken6.isValid(_parent)) else None
        dlg = Ij1HtmlDialog(d, parent)
        center_on_imagej_screen(dlg)
        if d.modal:
            d.disposer = dlg.accept
            run_modal(dlg)
        else:
            d.disposer = dlg.close
            _ACTIVE_DIALOGS.append(dlg)
            dlg.finished.connect(
                lambda _code, w=dlg: _ACTIVE_DIALOGS.remove(w) if w in _ACTIVE_DIALOGS else None
            )
            run_modeless(dlg)
    except BaseException as exc:
        d.dispose()
        box["error"] = exc
    finally:
        box["done"].set()


def _show(d: html_dialog.HTMLDialog) -> None:
    box = {"done": threading.Event(), "error": None}
    if _bridge is not None and shiboken6.isValid(_bridge) and QApplication.instance() is not None:
        _bridge.open_requested.emit((d, box))
        box["done"].wait()
    else:
        _open((d, box))
    if box["error"] is not None:
        raise box["error"]


def install(main_window=None) -> None:
    """Point `ij1/html_dialog.show_listener` at this Qt module."""
    global _parent, _bridge
    _parent = main_window
    if _bridge is None or not shiboken6.isValid(_bridge):
        _bridge = _HtmlDialogBridge()
        _bridge.open_requested.connect(_open)
    html_dialog.install(_show)
