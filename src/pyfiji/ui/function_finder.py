"""SCAFFOLDING — the Macro Function Finder window, Qt over `ij1/function_finder.py`.

Headless-safe Qt presentation of `ij.macro.FunctionFinder` (`FunctionFinder.java:17-228`),
following `ui/command_finder.py`'s layout, keyboard navigation, WindowManager registration,
and live Light/Dark theme support. Construction never calls `.show()`; `MainWindow`
marshals creation onto the GUI thread through `_open_plug_in_frame`.
"""
from __future__ import annotations

import shiboken6
from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from pyfiji.ij1 import function_finder, imagej
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui import theme
from pyfiji.ui.command_thread import marshal
from pyfiji.ui.fonts import ij_font

WINDOW_TITLE = "Built-in Functions"
COLUMNS = ("Function", "Category", "Status")
COLUMN_WIDTHS = (260, 110, 80)
WINDOW_WIDTH = 480
WINDOW_HEIGHT = 380


def _rgb_css(color: tuple[int, int, int]) -> str:
    return f"rgb({color[0]}, {color[1]}, {color[2]})"


class FunctionFinderWindow(QWidget):
    """`ij.macro.FunctionFinder` dialog (`FunctionFinder.java:51-72`), as a Qt window."""

    def __init__(self, finder: function_finder.FunctionFinder, parent=None):
        super().__init__(parent, Qt.Window)
        self.finder = finder
        self.setWindowTitle(WINDOW_TITLE)
        self.pending_front = False
        self.pending_state = None
        self._closing = False

        outer = QVBoxLayout(self)

        north = QHBoxLayout()
        self._search_label = QLabel(" Search:")
        self._search_label.setFont(ij_font(imagej.UI_FONT_SIZE))
        north.addWidget(self._search_label)
        self.prompt = QLineEdit()
        self.prompt.setFont(ij_font(imagej.UI_FONT_SIZE))
        self.prompt.setClearButtonEnabled(True)
        self.prompt.setPlaceholderText("Filter macro functions...")
        self.prompt.textChanged.connect(self._repopulate)
        north.addWidget(self.prompt)
        outer.addLayout(north)

        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels(list(COLUMNS))
        self.table.setFont(ij_font(imagej.UI_FONT_SIZE))
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        header = self.table.horizontalHeader()
        for i, width in enumerate(COLUMN_WIDTHS):
            self.table.setColumnWidth(i, width)
        header.setSectionResizeMode(QHeaderView.Interactive)
        header.setStretchLastSection(True)
        self.table.currentCellChanged.connect(self._on_current_cell_changed)
        self.table.doubleClicked.connect(self._insert_selected)
        outer.addWidget(self.table)

        buttons = QHBoxLayout()
        self.insert_button = QPushButton("Insert")
        self.insert_button.setFont(ij_font(imagej.UI_FONT_SIZE))
        self.insert_button.setEnabled(self.finder.editor is not None)
        self.insert_button.clicked.connect(self._insert_selected)

        self.info_button = QPushButton("Info")
        self.info_button.setFont(ij_font(imagej.UI_FONT_SIZE))
        self.info_button.clicked.connect(self._open_info)

        self.close_button = QPushButton("Close")
        self.close_button.setFont(ij_font(imagej.UI_FONT_SIZE))
        self.close_button.clicked.connect(self.close)

        self.match_label = QLabel("")
        self.match_label.setFont(ij_font(imagej.UI_FONT_SIZE))

        buttons.addWidget(self.insert_button)
        buttons.addWidget(self.info_button)
        buttons.addWidget(self.close_button)
        buttons.addStretch(1)
        buttons.addWidget(self.match_label)
        outer.addLayout(buttons)

        self.prompt.installEventFilter(self)
        self.table.installEventFilter(self)
        self._close_shortcut = QShortcut(QKeySequence("Ctrl+W"), self)
        self._close_shortcut.setContext(Qt.WidgetWithChildrenShortcut)
        self._close_shortcut.activated.connect(self.close)

        self._repopulate("")
        self._themed_dark = False
        theme.subscribe(self.apply_theme)
        self.apply_theme(theme.current_spec())
        self.resize(WINDOW_WIDTH, WINDOW_HEIGHT)

    def apply_theme(self, spec) -> None:
        """`theme.subscribe`'s callback — Light uses native styling; Dark uses AA surfaces."""
        try:
            if not shiboken6.isValid(self):
                return
            if spec.name != "dark":
                if self._themed_dark:
                    self.setStyleSheet("")
                    self._search_label.setStyleSheet("")
                    self.prompt.setStyleSheet("")
                    self.table.setStyleSheet("")
                    self.insert_button.setStyleSheet("")
                    self.info_button.setStyleSheet("")
                    self.close_button.setStyleSheet("")
                    self.match_label.setStyleSheet("")
                    self._themed_dark = False
                return

            win_bg = _rgb_css(spec.palette_window)
            win_fg = _rgb_css(spec.palette_window_text)
            status_fg = _rgb_css(spec.status_text)
            base = _rgb_css(spec.palette_base)
            alt_base = _rgb_css(spec.palette_alternate_base)
            text = _rgb_css(spec.palette_text)
            btn_bg = _rgb_css(spec.palette_button)
            btn_fg = _rgb_css(spec.palette_button_text)
            btn_hover = _rgb_css(spec.palette_midlight)
            mid = _rgb_css(spec.palette_mid)
            light = _rgb_css(spec.palette_light)
            hl = _rgb_css(spec.palette_highlight)
            hl_fg = _rgb_css(spec.palette_highlighted_text)

            self.setStyleSheet(
                f"FunctionFinderWindow {{ background-color: {win_bg}; color: {win_fg}; }}"
            )
            self._search_label.setStyleSheet(f"QLabel {{ color: {win_fg}; }}")
            self.prompt.setStyleSheet(
                f"QLineEdit {{ background-color: {base}; color: {text};"
                f" border: 1px solid {mid}; selection-background-color: {hl};"
                f" selection-color: {hl_fg}; padding: 2px 4px; }}"
                f"QLineEdit:focus {{ border: 1px solid {hl}; }}"
            )
            self.table.setStyleSheet(
                f"QTableWidget {{ background-color: {base}; color: {text};"
                f" alternate-background-color: {alt_base};"
                f" gridline-color: {mid};"
                f" border: 1px solid {mid};"
                f" selection-background-color: {hl};"
                f" selection-color: {hl_fg}; }}"
                f"QHeaderView::section {{ background-color: {btn_bg}; color: {btn_fg};"
                f" border: 1px solid {mid}; padding: 2px 4px; }}"
                f"QTableCornerButton::section {{ background-color: {btn_bg};"
                f" border: 1px solid {mid}; }}"
            )
            button_css = (
                f"QPushButton {{ background-color: {btn_bg}; color: {btn_fg};"
                f" border: 1px solid {light}; padding: 3px 10px; }}"
                f"QPushButton:hover {{ background-color: {btn_hover}; }}"
                f"QPushButton:pressed {{ background-color: {hl}; color: {hl_fg}; }}"
            )
            self.insert_button.setStyleSheet(button_css)
            self.info_button.setStyleSheet(button_css)
            self.close_button.setStyleSheet(button_css)
            self.match_label.setStyleSheet(f"QLabel {{ color: {status_fg}; }}")
            self._themed_dark = True
        except RuntimeError:
            pass

    def showEvent(self, event) -> None:
        super().showEvent(event)
        theme.subscribe(self.apply_theme)
        self.apply_theme(theme.current_spec())
        WindowManager.add_window(self)

    def hideEvent(self, event) -> None:
        super().hideEvent(event)
        WindowManager.remove_window(self)

    def closeEvent(self, event) -> None:
        theme.unsubscribe(self.apply_theme)
        WindowManager.remove_window(self)
        if not self._closing:
            self._closing = True
            self.finder.close()
        super().closeEvent(event)

    def dispose_finder(self) -> None:
        """`dialog.dispose()` (`FunctionFinder.java:143`) when closed from `Editor`."""
        self._closing = True
        theme.unsubscribe(self.apply_theme)
        if shiboken6.isValid(self):
            self.setVisible(False)

    def get_title(self) -> str:
        return self.windowTitle()

    def to_front(self) -> None:
        self.pending_front = True
        marshal().front.emit(self)

    def search(self, text: str) -> None:
        """Set the filter query and repopulate the function table."""
        self.prompt.setText(text)

    def row_count(self) -> int:
        return self.table.rowCount()

    def selected_function(self) -> str | None:
        row = self.table.currentRow()
        if row < 0:
            return None
        item = self.table.item(row, 0)
        return item.text() if item is not None else None

    def _on_current_cell_changed(self, row: int, _col: int, _prev_r: int, _prev_c: int) -> None:
        item = self.table.item(row, 0) if row >= 0 else None
        self.finder.selected = item.text() if item is not None else None

    def _repopulate(self, text: str) -> None:
        matches = self.finder.filter_functions(text)
        self.table.setRowCount(len(matches))
        for r, entry in enumerate(matches):
            category = entry.namespace or entry.category
            status = "Built" if entry.built else "Unbuilt"
            tooltip = f"{entry.name}\nCategory: {category}\nStatus: {status}"
            for c, value in enumerate((entry.name, category, status)):
                item = QTableWidgetItem(value)
                item.setToolTip(tooltip)
                self.table.setItem(r, c, item)
        self.match_label.setText(
            "No matching functions" if not matches else f"{len(matches)} function(s)"
        )
        if matches:
            self.table.selectRow(0)
            self.finder.selected = matches[0].name
        else:
            self.finder.selected = None
        self.prompt.setFocus()

    def _step_selection(self, delta: int) -> None:
        count = self.table.rowCount()
        if count <= 0:
            return
        current = self.table.currentRow()
        if current < 0:
            target = 0 if delta > 0 else count - 1
        else:
            target = (current + delta) % count
        self.table.selectRow(target)
        item = self.table.item(target, 0)
        if item is not None:
            self.table.scrollToItem(item)
            self.finder.selected = item.text()

    def _handle_navigation_key(self, watched, event) -> bool:
        key = event.key()
        mods = event.modifiers()
        if key == Qt.Key_Escape or (
            key == Qt.Key_W and bool(mods & (Qt.ControlModifier | Qt.MetaModifier))
        ):
            self.close()
            return True
        if watched is self.table and key in (Qt.Key_Backspace, Qt.Key_Delete):
            self.prompt.setFocus()
            return True
        if watched in (self.prompt, self.table):
            if key in (Qt.Key_Return, Qt.Key_Enter):
                self._insert_selected()
                return True
            if key == Qt.Key_Down:
                if self.table.rowCount() > 0:
                    if watched is self.prompt:
                        self.table.setFocus()
                    self._step_selection(1)
                return True
            if key == Qt.Key_Up:
                if self.table.rowCount() > 0:
                    if watched is self.prompt:
                        self.table.setFocus()
                    self._step_selection(-1)
                return True
        return False

    def eventFilter(self, watched, event) -> bool:
        if event.type() == QEvent.KeyPress and self._handle_navigation_key(watched, event):
            return True
        return super().eventFilter(watched, event)

    def keyPressEvent(self, event) -> None:
        if self._handle_navigation_key(self, event):
            event.accept()
            return
        super().keyPressEvent(event)

    def _insert_selected(self) -> str | None:
        name = self.selected_function()
        if not name:
            return None
        self.finder.selected = name
        if self.finder.editor is not None:
            return self.finder.insert_selection(self.finder.editor, name)
        return self._open_info()

    def _open_info(self) -> str | None:
        name = self.selected_function()
        self.finder.selected = name
        return self.finder.open_description(name)


def install_show_listener(parent=None):
    """Install a headless-safe `function_finder.show_listener` seam (does not call `.show()`)."""
    function_finder.show_listener = lambda finder: FunctionFinderWindow(finder, parent)
    return function_finder.show_listener
