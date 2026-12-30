"""TRANSCRIPTION — the Qt half of ij/gui/PlotWindow.java's bottom panel and menus.

Provides `PlotWindowWidget` (`PlotWindow.draw:224-250`, the bottom panel with
`" List "`, `"Data >>"`, `"More »"`, `"Live"` buttons + coordinate status label),
`PlotWindow` (`ImageWindow` subclass hosting `PlotWindowWidget` with
`IS_HISTOGRAM_OR_PLOT_WINDOW = True`), and `install()` / `uninstall()` helpers.

Headless-safe until instantiated with a `QApplication`; `ij1/plot_window.py` never
imports `PySide6` (ADR 0002).
"""
from __future__ import annotations

import threading

import shiboken6
from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QAction, QFont, QGuiApplication
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from pyfiji.ij1 import plot_window
from pyfiji.ui import theme
from pyfiji.ui.image_window import ImageWindow

_bridge = None


class _PlotWindowBridge(QObject):
    """Thread-safe signal bridge attaching `PlotWindowWidget` onto the GUI thread."""

    attach_requested = Signal(object)


def _copy_to_clipboard(text: str) -> None:
    """Copy plot text onto the Qt system clipboard (`PlotWindow.java:749-750`)."""
    clipboard = QGuiApplication.clipboard()
    if clipboard is not None:
        clipboard.setText(text)


class PlotWindowWidget(QWidget):
    """Bottom button bar and coordinate status label for `ij1.plot_window.PlotWindow`."""

    live_state_changed = Signal(bool)
    status_changed = Signal(str)

    def __init__(self, window: plot_window.PlotWindow, parent=None):
        super().__init__(parent)
        self.window = window
        self._signals_connected = True

        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)

        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(5)                                     # :226, hgap on Windows
        row.addStretch(1)                                     # :231, FlowLayout.RIGHT

        self.buttons: list[QPushButton] = []

        self.list_button = QPushButton(" List ", self)        # :228
        self.list_button.setAccessibleName("List plot values")
        self.list_button.clicked.connect(
            lambda _checked=False: self._pressed(" List ")
        )
        row.addWidget(self.list_button)
        self.buttons.append(self.list_button)

        self.data_button = QPushButton("Data >>", self)       # :232
        self.data_button.setAccessibleName("Plot data menu")
        self.data_menu = self._build_data_menu()              # :248
        self.data_menu.aboutToShow.connect(self._sync_menu_states)
        self.data_button.setMenu(self.data_menu)
        row.addWidget(self.data_button)
        self.buttons.append(self.data_button)

        self.more_button = QPushButton("More \u00bb", self)   # :235
        self.more_button.setAccessibleName("More plot options")
        self.more_menu = self._build_more_menu()              # :249
        self.more_menu.aboutToShow.connect(self._sync_menu_states)
        self.more_button.setMenu(self.more_menu)
        row.addWidget(self.more_button)
        self.buttons.append(self.more_button)

        self.live_button: QPushButton | None = None
        if (
            self.window.plot is not None
            and getattr(self.window.plot, "plot_maker", None) is not None
        ):                                                    # :238-242
            self.live_button = QPushButton("Live", self)
            self.live_button.setAccessibleName("Toggle live plot")
            self.live_button.clicked.connect(
                lambda _checked=False: self._pressed("Live")
            )
            row.addWidget(self.live_button)
            self.buttons.append(self.live_button)

        self.status_label = QLabel("", self)                  # :243-246
        self.status_label.setFont(QFont("Monospaced", 12))
        self._live_active = False
        self._style_status_label(theme.current_theme())
        self._style_live_button(theme.current_theme())
        self.status_label.setMinimumWidth(140)
        row.addWidget(self.status_label)

        column.addLayout(row)
        self.adjustSize()

        self.live_state_changed.connect(self._update_live_button)
        self.status_changed.connect(self._set_status_text)
        self.window.live_state_listener = self.live_state_changed.emit
        self.window.status_listener = self.status_changed.emit
        if self.window.live_plot:
            self._update_live_button(True)
        theme.subscribe(self.apply_theme)

    def _build_data_menu(self) -> QMenu:
        """`PlotWindow.getDataPopupMenu()`, `PlotWindow.java:345-357`."""
        menu = QMenu(self)
        self._data_actions: dict[str, QAction] = {}
        for item in (
            "Save Data...",
            "Copy 1st Data Set",
            "Copy All Data",
            "List (Simple Headings)",
        ):
            act = menu.addAction(item)
            act.triggered.connect(
                lambda _checked=False, cmd=item: self.window.data_menu_action(cmd)
            )
            self._data_actions[item] = act
        menu.addSeparator()
        for item in ("Add from Table...", "Add from Plot...", "Add Fit...", "Add from Manager"):
            act = menu.addAction(item)
            act.triggered.connect(
                lambda _checked=False, cmd=item: self.window.data_menu_action(cmd)
            )
            self._data_actions[item] = act
        return menu

    def _build_more_menu(self) -> QMenu:
        """`PlotWindow.getMorePopupMenu()`, `PlotWindow.java:360-379`."""
        menu = QMenu(self)
        self._more_actions: dict[str, QAction] = {}
        for item in (
            "Set Range...",
            "Previous Range",
            "Reset Range",
            "Set Range to Fit All",
            "Zoom to Selection",
        ):
            act = menu.addAction(item)
            act.triggered.connect(
                lambda _checked=False, cmd=item: self.window.more_menu_action(cmd)
            )
            self._more_actions[item] = act
        menu.addSeparator()
        for item in (
            "Axis Options...",
            "Legend...",
            "Contents Style...",
            "Use Template...",
            "Reset Format",
        ):
            act = menu.addAction(item)
            act.triggered.connect(
                lambda _checked=False, cmd=item: self.window.more_menu_action(cmd)
            )
            self._more_actions[item] = act
        freeze_act = menu.addAction("Freeze Plot")
        freeze_act.setCheckable(True)
        freeze_act.triggered.connect(
            lambda checked=False: self.window.more_menu_action("Freeze Plot", frozen=checked)
        )
        self._more_actions["Freeze Plot"] = freeze_act
        for item in ("High-Resolution Plot...", "Save Plot...", "Stack Statistics"):
            act = menu.addAction(item)
            act.triggered.connect(
                lambda _checked=False, cmd=item: self.window.more_menu_action(cmd)
            )
            self._more_actions[item] = act
        menu.addSeparator()
        defaults_act = menu.addAction("Plot Defaults...")
        defaults_act.triggered.connect(
            lambda _checked=False: self.window.more_menu_action("Plot Defaults...")
        )
        self._more_actions["Plot Defaults..."] = defaults_act
        return menu

    def _sync_menu_states(self) -> None:
        """`PlotWindow.enableDisableMenuItems()`, `PlotWindow.java:459-468`."""
        if self.window.plot is None:
            return
        frozen = self.window.plot.is_frozen()
        freeze_act = self._more_actions.get("Freeze Plot")
        if freeze_act is not None:
            freeze_act.setChecked(frozen)
        for cmd in ("Add from Table...", "Add from Plot...", "Add Fit..."):
            act = self._data_actions.get(cmd)
            if act is not None:
                act.setEnabled(not frozen)
        for cmd in (
            "Set Range...",
            "Previous Range",
            "Reset Range",
            "Set Range to Fit All",
            "Zoom to Selection",
            "Axis Options...",
            "Legend...",
            "Contents Style...",
            "Reset Format",
        ):
            act = self._more_actions.get(cmd)
            if act is not None:
                act.setEnabled(not frozen)

    def _pressed(self, label: str):
        return self.window.action_performed(label)

    def _update_live_button(self, active: bool) -> None:
        """`enableLivePlot:824-826` / `disableLivePlot:839-843` — bold + red when live."""
        if not shiboken6.isValid(self):
            return
        if self.live_button is None or not shiboken6.isValid(self.live_button):
            return
        font = self.live_button.font()
        font.setBold(bool(active))
        self.live_button.setFont(font)
        self._live_active = bool(active)
        self._style_live_button(theme.current_theme())

    def _style_live_button(self, spec) -> None:
        if self.live_button is not None and shiboken6.isValid(self.live_button):
            self.live_button.setStyleSheet(
                spec.live_active_css if self._live_active else spec.live_inactive_css)

    def _style_status_label(self, spec) -> None:
        if self.status_label is not None and shiboken6.isValid(self.status_label):
            self.status_label.setStyleSheet(
                f"background-color: rgb{spec.plot_status_bg}; "
                f"color: rgb{spec.plot_status_fg}; padding: 0 4px;"
            )

    def apply_theme(self, spec) -> None:
        """Restyle the status label and the `Live` button."""
        if not shiboken6.isValid(self):
            return
        self._style_status_label(spec)
        self._style_live_button(spec)

    def _set_status_text(self, text: str) -> None:
        if shiboken6.isValid(self) and shiboken6.isValid(self.status_label):
            self.status_label.setText(text)

    def show_status(self, text: str | None) -> None:
        """Set status text on the model and status label (`PlotWindow.showStatus:329-333`)."""
        self.window.show_status(text)
        if shiboken6.isValid(self) and shiboken6.isValid(self.status_label):
            self.status_label.setText("" if text is None else str(text))

    def update_coordinates(self, x: int, y: int) -> str:
        """Update coordinate readout for canvas pixel `(x, y)`."""
        text = self.window.mouse_moved(x, y)
        if shiboken6.isValid(self) and shiboken6.isValid(self.status_label):
            self.status_label.setText(text)
        return text

    def cleanup(self) -> None:
        """Disconnect signals and clear callbacks on the ij1 `PlotWindow`."""
        if self._signals_connected:
            self._signals_connected = False
            if shiboken6.isValid(self):
                try:
                    self.live_state_changed.disconnect(self._update_live_button)
                except (RuntimeError, TypeError):
                    pass
                try:
                    self.status_changed.disconnect(self._set_status_text)
                except (RuntimeError, TypeError):
                    pass
        if self.window is not None:
            self.window.live_state_listener = None
            self.window.status_listener = None
            self.window.close()

    def closeEvent(self, event) -> None:
        self.cleanup()
        super().closeEvent(event)


class PlotWindow(ImageWindow):
    """`ImageWindow` subclass hosting `PlotWindowWidget` below the plot canvas."""

    IS_HISTOGRAM_OR_PLOT_WINDOW = True

    def __init__(self, app, window: plot_window.PlotWindow):
        self.window = window
        super().__init__(app, window.imp)
        if plot_window.copy_text_listener is None:
            plot_window.copy_text_listener = _copy_to_clipboard
        self.panel = PlotWindowWidget(window, self)
        self.list_button = self.panel.list_button
        self.data_button = self.panel.data_button
        self.more_button = self.panel.more_button
        self.live_button = self.panel.live_button
        self.status_label = self.panel.status_label
        self.panel.adjustSize()
        self.selectors.append(self.panel)
        from pyfiji.ij1 import image_window as iw

        self.set_slider_height(self.panel.height() + iw.VGAP)
        self._place()
        self.refresh()

    def apply_theme(self, spec):
        """`ImageWindow`'s, then the panel's. Called once from `ImageWindow.__init__`
        before the panel exists, which the guard is for."""
        if not shiboken6.isValid(self):
            return
        super().apply_theme(spec)
        panel = getattr(self, "panel", None)
        if panel is not None:
            panel.apply_theme(spec)

    def closeEvent(self, event):
        panel = getattr(self, "panel", None)
        if panel is not None and shiboken6.isValid(panel):
            panel.cleanup()
        super().closeEvent(event)

    def close(self):
        panel = getattr(self, "panel", None)
        if panel is not None and shiboken6.isValid(panel):
            panel.cleanup()
        return super().close()

    def _dispose(self):
        panel = getattr(self, "panel", None)
        if panel is not None and shiboken6.isValid(panel):
            panel.cleanup()
        super()._dispose()


def _attach_panel(payload) -> None:
    """GUI-thread end for attaching `PlotWindowWidget` to an existing `ImageWindow`."""
    window, existing_win, box = payload
    try:
        if not shiboken6.isValid(existing_win):
            box["panel"] = None
            return
        stale = [s for s in existing_win.selectors if isinstance(s, PlotWindowWidget)]
        for old in stale:
            existing_win.selectors.remove(old)
            if shiboken6.isValid(old):
                old.cleanup()
                old.hide()
                old.deleteLater()
        panel = PlotWindowWidget(window, existing_win)
        panel.adjustSize()
        existing_win.selectors.append(panel)
        existing_win.IS_HISTOGRAM_OR_PLOT_WINDOW = True
        from pyfiji.ij1 import image_window as iw

        existing_win.set_slider_height(
            iw.slider_height([s.height() for s in existing_win.selectors])
        )
        existing_win._place()
        panel.show()
        box["panel"] = panel
    except BaseException as exc:
        box["error"] = exc
    finally:
        box["done"].set()


def install(main_window=None):
    """Install `plot_window.show_listener` and `plot_window.copy_text_listener`."""
    global _bridge
    if QApplication.instance() is not None and (_bridge is None or not shiboken6.isValid(_bridge)):
        _bridge = _PlotWindowBridge()
        _bridge.attach_requested.connect(_attach_panel)

    def _show(window: plot_window.PlotWindow):
        if plot_window.copy_text_listener is None:
            plot_window.copy_text_listener = _copy_to_clipboard
        existing_win = window.imp.win if window.imp is not None else None
        if (
            existing_win is not None
            and hasattr(existing_win, "selectors")
            and hasattr(existing_win, "set_slider_height")
        ):
            box = {"done": threading.Event(), "panel": None, "error": None}
            if (
                _bridge is not None
                and shiboken6.isValid(_bridge)
                and QApplication.instance() is not None
            ):
                _bridge.attach_requested.emit((window, existing_win, box))
                box["done"].wait()
            else:
                _attach_panel((window, existing_win, box))
            if box["error"] is not None:
                raise box["error"]
            return box["panel"]
        if main_window is not None and hasattr(main_window, "_show_image"):
            return main_window._show_image(
                window.imp, factory=lambda app, _imp: PlotWindow(app, window)
            )
        return PlotWindowWidget(window)

    plot_window.copy_text_listener = _copy_to_clipboard
    plot_window.show_listener = _show
    return _show


def uninstall() -> None:
    """Clear `plot_window.show_listener` and `plot_window.copy_text_listener`."""
    plot_window.show_listener = None
    plot_window.copy_text_listener = None
