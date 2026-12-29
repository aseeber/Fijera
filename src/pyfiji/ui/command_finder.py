"""SCAFFOLDING — the Command Finder window, Qt over `ij1/command_finder.py`.

Scaffolding rather than measured, and the distinction is worth being exact about.
Everything that decides *content* is transcribed and lives next door — the row set,
the four columns, their widths, the match rule, the ordering. What is here is Qt
assembling those into a window, and **the window's own pixels have no reference**:
ij1's is a Swing `JFrame` (`CommandFinder.java:476`) laid out by a `BorderLayout`
and `pack()`ed (`:608`), and nothing has captured what that comes out as. So the
table's 640 px width and 18 visible rows are transcribed constants, and the
chrome around them is Qt's.

**This is not what Fiji opens.** Typing in Fiji's search field opens SciJava's
816×339 "Quick Search" dialog; [ADR 0013](../../../docs/adr/0013-search-and-tasks.md)
puts that out of scope and routes the field here instead, to ij1's own finder. The
divergence is deliberate and recorded there.
"""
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

from pyfiji import fiji_menubar
from pyfiji.ij1 import command_finder, imagej, menus
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui import theme
from pyfiji.ui.command_thread import marshal
from pyfiji.ui.fonts import ij_font


def _rgb_css(color: tuple[int, int, int]) -> str:
    return f"rgb({color[0]}, {color[1]}, {color[2]})"


def _shortcut_lookup() -> dict[str, str]:
    """Read-only `label -> formatted shortcut` map built from `menus.shortcuts()`."""
    by_label: dict[str, str] = {}
    for code, label in sorted(menus.shortcuts().items()):
        if not label or label in by_label:
            continue
        shift = code >= 200
        base = code - 200 if shift else code
        if menus.VK_F1 <= base <= menus.VK_F12:
            key = f"F{base - menus.VK_F1 + 1}"
            text = f"Shift+{key}" if shift else key
        else:
            text = fiji_menubar.accelerator_text(menus.shortcut_token(base), shift)
        by_label[label] = text
    return by_label


def _format_row_tooltip(
    command: str,
    menu_location: str,
    class_command: str,
    shortcut: str | None,
) -> str:
    lines = [command]
    if menu_location:
        lines.append(f"Menu: {menu_location}")
    if shortcut:
        lines.append(f"Shortcut: {shortcut}")
    if class_command:
        lines.append(f"Class: {class_command}")
    return "\n".join(lines)


class CommandFinderWindow(QWidget):
    """`Plugins ▸ Utilities ▸ Find Commands…`, and what the search field opens.

    ij1's layout, north to south (`CommandFinder.java:513-580`): a `" Search:"`
    label beside a 20-column text field, the table in the centre, then the buttons.
    Its two checkboxes and its Source/Help/Commands buttons are named absences in
    `ij1/command_finder.py` — none of them has anything to act on here.
    """

    def __init__(self, parent=None):
        super().__init__(parent, Qt.Window)
        self.setWindowTitle("Command Finder")     # CommandFinder.java:476
        self._actions = command_finder.command_actions()
        #: The thread of the last row Run started, for tests to join.
        self.last_thread = None

        outer = QVBoxLayout(self)

        north = QHBoxLayout()
        self._search_label = QLabel(" Search:")   # :515 — the leading space is ij1's
        self._search_label.setFont(ij_font(imagej.UI_FONT_SIZE))
        north.addWidget(self._search_label)
        self.prompt = QLineEdit()
        self.prompt.setAccessibleName("Search commands")
        self.prompt.setFont(ij_font(imagej.UI_FONT_SIZE))
        self.prompt.setClearButtonEnabled(True)
        self.prompt.textChanged.connect(self._repopulate)   # PromptDocumentListener
        north.addWidget(self.prompt)
        outer.addLayout(north)

        self.table = QTableWidget(0, len(command_finder.COLUMNS))
        self.table.setAccessibleName("Matching commands")
        self.table.setHorizontalHeaderLabels(list(command_finder.COLUMNS))
        self.table.setFont(ij_font(imagej.UI_FONT_SIZE))
        self.table.verticalHeader().setVisible(False)
        # :532-533 — row selection, no column selection.
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        header = self.table.horizontalHeader()
        for i, width in enumerate(command_finder.COLUMN_WIDTHS):
            self.table.setColumnWidth(i, width)
        # `setColumnWidths` sets *preferred* widths that then stretch to the table's
        # 640 (`:709-712`), so Interactive-with-stretch is the same arrangement.
        header.setSectionResizeMode(QHeaderView.Interactive)
        header.setStretchLastSection(True)
        self.table.doubleClicked.connect(self._run_selected)   # :16-17 of the header
        outer.addWidget(self.table)

        buttons = QHBoxLayout()
        self.run_button = QPushButton("Run")               # :570
        self.run_button.setAccessibleName("Run selected command")
        self.run_button.setFont(ij_font(imagej.UI_FONT_SIZE))
        self.run_button.clicked.connect(self._run_selected)
        self.close_button = QPushButton("Close")           # :573
        self.close_button.setAccessibleName("Close Command Finder")
        self.close_button.setFont(ij_font(imagej.UI_FONT_SIZE))
        self.close_button.clicked.connect(self.close)
        self.match_label = QLabel("")
        self.match_label.setFont(ij_font(imagej.UI_FONT_SIZE))
        buttons.addWidget(self.run_button)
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
        self.resize(command_finder.TABLE_WIDTH,
                    self.sizeHint().height())
        #: `MainWindow._front` reads these off whatever `Marshal.front` carries. See
        #: `ui/image_window.ImageWindow.__init__`.
        self.pending_front = False
        self.pending_state = None

    def apply_theme(self, spec) -> None:
        """`theme.subscribe`'s callback. Light keeps the unstyled widgets; Dark paints
        WCAG-readable surfaces across the prompt, table, header, buttons, and labels."""
        try:
            if not shiboken6.isValid(self):
                return
            if spec.name != "dark":
                if self._themed_dark:
                    self.setStyleSheet("")
                    self._search_label.setStyleSheet("")
                    self.prompt.setStyleSheet("")
                    self.table.setStyleSheet("")
                    self.run_button.setStyleSheet("")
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
            tip_bg = _rgb_css(spec.palette_tooltip_base)
            tip_fg = _rgb_css(spec.palette_tooltip_text)

            self.setStyleSheet(
                f"CommandFinderWindow {{ background-color: {win_bg}; color: {win_fg}; }}"
                f"QToolTip {{ background-color: {tip_bg}; color: {tip_fg};"
                f" border: 1px solid {mid}; }}"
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
            self.run_button.setStyleSheet(button_css)
            self.close_button.setStyleSheet(button_css)
            self.match_label.setStyleSheet(f"QLabel {{ color: {status_fg}; }}")
            self._themed_dark = True
        except RuntimeError:
            pass

    # -- CommandFinder.java:476-488, the frame's two overrides (#326) -------
    def showEvent(self, e):
        """`setVisible(boolean)`'s `if (visible) WindowManager.addWindow(this)` (`:477-480`).

        **ij1 registers from `setVisible` and not from the constructor**, which is a
        distinction PyFiji had no way to make until it had a list to register in: the
        anonymous `JFrame` at `:476` overrides `setVisible` for this one line. So a finder
        that was built and never shown is not in the `Window` menu and `Window ▸ Show All`
        does not raise it — and this window is built lazily and kept
        (`MainWindow._open_command_finder`), so the two moments really are different.

        `showEvent` rather than an override of `show()`, because `show()` is not the only
        way a `QWidget` becomes visible and `setVisible(true)` is ij1's own hook.
        """
        super().showEvent(e)
        theme.subscribe(self.apply_theme)
        self.apply_theme(theme.current_spec())
        WindowManager.add_window(self)                     # :479

    def closeEvent(self, event):
        """Unsubscribe from live theme updates when the window closes."""
        theme.unsubscribe(self.apply_theme)
        super().closeEvent(event)

    def hideEvent(self, e):
        """`dispose()`'s `WindowManager.removeWindow(this)` (`:483-488`).

        **PyFiji hides where ij1 disposes**, and the difference is the window's lifetime
        rather than the registration: ij1's `dispose` also nulls `frame` so the next search
        rebuilds it, and `search` above already records why one window that re-queries is
        the same visible result. The registration half is the same either way — a finder
        nobody can see is a finder `Show All` must not raise — and it is the half
        [#326](https://github.com/aseeber/PyFiji/issues/326) needs.

        `Prefs.set("command-finder.close", closeWhenRunning)` (`:485`) is the other half of
        `dispose` and is not here: `closeWhenRunning` is one of the two checkboxes
        `ij1/command_finder.py` names as absent, so there is no state to save.

        **`frame = null` (`:486`) is here as of
        [#321](https://github.com/aseeber/PyFiji/issues/321)**, and it is what makes the menu
        row work twice. `CommandFinder.run` raises an existing finder and returns (`:441-442`);
        with the static left set after a hide, the second click would raise a hidden widget and
        the row would go silent — so the half of `dispose` PyFiji *can* honour is the one that
        says there is no window any more.
        """
        super().hideEvent(e)
        WindowManager.remove_window(self)                  # :484
        command_finder.frame = None                        # :486

    def get_title(self):
        """`java.awt.Frame.getTitle()` — the second member of the registered-window protocol.

        `ij1/window_manager.add_window` names it and `get_non_image_titles`, `get_window` and
        `get_frame` read it ([#406](https://github.com/aseeber/PyFiji/issues/406)). This
        window had been registered since #326 with no way to be *found*, which nothing noticed
        because `WindowOrganizer.showAll` walks the list and asks each member for nothing.

        Qt's own `windowTitle()` is the answer and the method exists to keep that name on this
        side of the seam: `ij1/` must not spell a Qt method, which is the same rule
        `ui/image_window.to_front` follows.
        """
        return self.windowTitle()

    def to_front(self):
        """`java.awt.Window.toFront()` — what `Window ▸ Show All` does to a registered window.

        The same seam as `ui/image_window.ImageWindow.to_front` and for the same reason:
        `WindowOrganizer.showAll` runs on a command's thread. This window has no
        `set_extended_state` because nothing calls it — `WindowManager.toFront` carries the
        un-iconify inside `to_front` (see `ij1/window_manager.to_front`) and the two
        organiser rows that call `setExtendedState` walk image windows only.
        """
        self.pending_front = True
        marshal().front.emit(self)

    def search(self, text):
        """Put a query in the prompt, as `run(initialSearch)` does (`:562-563`).

        ij1 rebuilds the whole frame for a new initial search (`:437-444`); one
        window that re-queries is the same visible result with no dispose cycle,
        and the dispose cycle is only there to move the frame to a new location.
        """
        self.prompt.setText(text)

    def _repopulate(self, text):
        """`populateList` then `prompt.requestFocus()` (`:102-123`).

        The focus call is ij1's last line and it is a widget call, which is why it
        lives here and not in the transcription. It matters: without it, typing in
        the field that opened this window would lose the caret on the first
        keystroke.
        """
        rows = command_finder.populate_list(text, self._actions)
        shortcuts_by_label = _shortcut_lookup()
        self.table.setRowCount(len(rows))
        for r, row in enumerate(rows):
            command, menu_location, class_command, _file = row
            tooltip = _format_row_tooltip(
                command,
                menu_location,
                class_command,
                shortcuts_by_label.get(command),
            )
            for c, value in enumerate(row):
                item = QTableWidgetItem(value)
                item.setToolTip(tooltip)
                self.table.setItem(r, c, item)
        self.match_label.setText(
            "No matching commands" if len(rows) == 0 else f"{len(rows)} command(s)"
        )
        if rows:
            self.table.selectRow(0)
        self.prompt.setFocus()

    def _step_selection(self, delta: int) -> None:
        """Move and wrap the table selection by `delta` (`CommandFinder.java:291-305,324-330`)."""
        items = self.table.rowCount()
        if items <= 0:
            return
        current = self.table.currentRow()
        if current < 0:
            target = 0 if delta > 0 else items - 1
        else:
            target = (current + delta) % items
        self.table.selectRow(target)
        item = self.table.item(target, 0)
        if item is not None:
            self.table.scrollToItem(item)

    def _handle_navigation_key(self, watched, event) -> bool:
        key = event.key()
        mods = event.modifiers()
        if key == Qt.Key_Escape or (
            key == Qt.Key_W and bool(mods & (Qt.ControlModifier | Qt.MetaModifier))
        ):                                                 # :276-277
            self.close()
            return True
        if watched is self.table and key in (Qt.Key_Backspace, Qt.Key_Delete):
            self.prompt.setFocus()                         # :306-312
            return True
        if watched in (self.prompt, self.table):
            if key in (Qt.Key_Return, Qt.Key_Enter):       # :283-285, :318-322
                self._run_selected()
                return True
            if key == Qt.Key_Down:                         # :296-305, :327-330
                if self.table.rowCount() > 0:
                    if watched is self.prompt:
                        self.table.setFocus()
                    self._step_selection(1)
                return True
            if key == Qt.Key_Up:                           # :292-295, :301-305, :324-326
                if self.table.rowCount() > 0:
                    if watched is self.prompt:
                        self.table.setFocus()
                    self._step_selection(-1)
                return True
        return False

    def eventFilter(self, watched, event):
        """Route `CommandFinder.java:270-332` keyboard navigation from `prompt` and `table`."""
        if event.type() == QEvent.KeyPress and self._handle_navigation_key(watched, event):
            return True
        return super().eventFilter(watched, event)

    def keyPressEvent(self, event):
        """Close on `Escape` / `Ctrl+W` or run on `Return` when focus is on another child."""
        if self._handle_navigation_key(self, event):
            event.accept()
            return
        super().keyPressEvent(event)

    def _run_selected(self):
        """`actionPerformed`'s Run branch, `:126-133`.

        ij1 errors with *"Please select a command to run"* on no selection; that is
        an `IJ.error` dialog, which PyFiji records rather than draws (`ij1/ij.py`),
        so the guard is here and the message is ij1's.
        """
        row = self.table.currentRow()
        if row < 0:
            from pyfiji.ij1.ij import IJ
            IJ.error("Please select a command to run")
            return
        item = self.table.item(row, 0)
        if item is not None:
            # Kept so a test can join it. The application never waits: ij1's
            # `Executer` is fire-and-forget from a menu, and so is this.
            self.last_thread = command_finder.run_command(item.text())

    def row_count(self):
        """What the table currently shows — the seam a test asserts through."""
        return self.table.rowCount()
