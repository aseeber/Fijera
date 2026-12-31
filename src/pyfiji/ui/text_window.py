"""TRANSCRIPTION — ij/text/TextWindow.java's frame, and ij/text/TextPanel.java's canvas.

[#483](https://github.com/aseeber/PyFiji/issues/483). The `java.awt.Frame` of
`ij.text.TextWindow` (`TextWindow.java:17-412`) as a Qt top-level window, holding an
`ij1.text_panel.TextPanel` and drawing it with a `QTableWidget`. `ij1/text_window.py` is the
title, geometry and entry-point half and carries the class's findings; this file is what is
on screen and what `WindowManager` sees.

**This is not a `ui/plug_in_frame.PlugInFrame` subclass**, and three statements say so —
`ij1/text_window.py` §IT IS NOT A `PlugInFrame` lists them. The one with teeth is
`processWindowEvent:292`: activation registers the front window **unless the window is
titled `Log`**, where `PlugInFrame.java:45-47` has no guard at all. Inheriting would have
had to delete that, which is the wrong direction to spell a divergence in.

WHAT IS DRAWN, AND WHAT A `QTableWidget` COSTS
===============================================
`TextPanel` paints itself: a `TextCanvas` (`TextCanvas.java`, 154 lines) draws every cell
with `Graphics.drawChars`, two `Scrollbar`s scroll it, and `iColWidth` is recomputed from
`FontMetrics.charsWidth` on every append. None of that is here. `ui/command_finder.py` made
the same choice for `ij.plugin.CommandFinder`'s table and for the same reason: ADR 0002 puts
the toolkit at Qt, the cells are tab-delimited strings either way, and **no committed cell
grades a pixel of this window** — `command-effects.tsv`'s `wins=` term is
`WindowManager.getNonImageTitles()` joined by `|` and never a screenshot. `#201` is the shape
of the ticket that would grade the frame, and it needs the `desktop` lock.

Three things the swap gives up, named rather than absorbed:

* **Column widths are Qt's, not `iColWidth`'s.** ij1 sizes a column to the widest string in
  it and lets the user drag; `QHeaderView.Interactive` with a stretched last section is the
  same *arrangement* and not the same numbers. `ui/command_finder.py:67-70` is the precedent
  and the sentence is copied deliberately.
* **The selection is Qt's rows.** `TextPanel`'s `selStart`/`selEnd` model is transcribed in
  `ij1/text_panel.py` and is **not** wired to the `QTableWidget`'s selection here: nothing in
  this port reads the panel's selection yet — its readers are `copySelection`, `cutSelection`
  and `TextPanel.doCommand`, all of them commands this ticket does not build — so wiring it
  would be two sources of truth for a state with no consumer. `sync_selection_from_model` is
  the one direction that is built, because `setSelection` is the half `ResultsTable` will
  call.
* **The font is one face at one size.** `setFont` (`:218-224`) picks *Monospaced* or
  *SansSerif* off a `CheckboxMenuItem` and `sizes[fontSize]` off a preference; the menu is
  not built, so the item is always unticked and the size is always `SIZES[6]` — 16 point,
  which is what the team's install uses too because
  `docs/wayfinder/ij-prefs-fixture.txt` carries no `.tw.font.size` line.

THE MENU BAR IS FOUR MENUS AND TWENTY-ONE ITEMS, AND NONE OF THEM IS BUILT
==========================================================================
`addMenuBar` (`:156-207`) hangs *File*, *Edit*, *Font* and — only on a Results window —
*Results* off the frame: **twenty-one items**, of which the last seven exist only when
`isResultsTable`. `MENU_CENSUS` below is the whole of it with what each item would need.

It is declared and not drawn, for a reason this port has made before
(`ij1/command_lister.py`'s `WINDOW_WIDTH`): a later reader finding a menu bar absent would
have to guess whether that was a reading or an oversight, and here it is a reading — **every
one of the twenty-one is a command of its own**, seven of them are rows that already refuse
elsewhere in the tree, and a menu bar of twenty-one dead items is the stub ADR 0021 exists
to forbid.

`Menus.getFontSize()` / `Menus.getFont()` at `:158-159` scale the bar on a high-DPI display
and have no counterpart while there is no bar to scale.
"""
from __future__ import annotations

import shiboken6
from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QAction, QGuiApplication, QKeySequence
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHeaderView,
    QMenu,
    QMenuBar,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from pyfiji.ij1 import imagej, text_window
from pyfiji.ij1.text_panel import TextPanel
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui import theme
from pyfiji.ui.command_thread import marshal, run_on_gui_thread
from pyfiji.ui.fonts import ij_font

#: `addMenuBar`, TextWindow.java:156-207 — every item, the menu it hangs off, and what it
#: would need. Four menus and twenty-one items; the fourth menu's seven exist only when
#: `isResultsTable` (`:194-205`).
#:
#: **Read as a debt list, not as a plan.** Seven of the twenty-one are menu rows elsewhere
#: in the bar and already have a refusal of their own — `Set Measurements...`
#: (`ij1/measurements.py`), `Distribution...`, `Summarize`, `Clear Results`, `Options...`,
#: `Sort...` and `Plot...` — so building them here would be building them twice. The other
#: fourteen are `TextPanel`'s own commands, and `TextPanel.doCommand` (`:540-596`) is the
#: switch that dispatches all of them.
MENU_CENSUS = {
    "File": (
        ("Save As...", "TextPanel.saveAs — ij.io.SaveDialog, built since #482"),        # :161
        ("Rename...", "TextPanel.rename:642 — isResultsTable only"),                    # :163
        ("Duplicate...", "TextPanel.duplicate:686 — isResultsTable only"),              # :164
    ),
    "Edit": (
        ("Cut", "TextPanel.cutSelection:824"),                                          # :170
        ("Copy", "TextPanel.copySelection:768 — the system clipboard"),                 # :171
        ("Clear", "TextPanel.doClear:832"),                                             # :172
        ("Select All", "TextPanel.selectAll:908 — the model half is built"),            # :173
        ("Find...", "TextPanel.find:598 — a GenericDialog"),                            # :175
        ("Find Next", "TextPanel.find:598 with the remembered searchString"),           # :176
    ),
    "Font": (
        ("Make Text Smaller", "changeFontSize(false):365 — steps SIZES"),               # :181
        ("Make Text Larger", "changeFontSize(true):365"),                               # :182
        ("Monospaced", "a CheckboxMenuItem over the static `monospaced`"),              # :184
        ("Antialiased", "a CheckboxMenuItem over Prefs tw.font.anti"),                  # :187
        ("Save Settings", "saveSettings:401 — two Prefs.set calls"),                    # :191
    ),
    "Results": (
        ("Clear Results", "a menu row of its own — Analyzer.resetCounter"),             # :196
        ("Summarize", "a menu row of its own"),                                         # :197
        ("Distribution...", "a menu row of its own — ij.plugin.Distribution"),          # :198
        ("Set Measurements...", "a menu row of its own — ij1/measurements.py"),         # :199
        ("Sort...", "a menu row of its own — TextPanel.sort:1207 below it"),            # :200
        ("Plot...", "a menu row of its own"),                                           # :201
        ("Options...", "a menu row of its own"),                                        # :202
    ),
}


class _TableCopyFilter(QObject):
    """Intercept `Ctrl+C` on `TextWindow.table` so Qt copies full selected rows as TSV."""

    def __init__(self, window: TextWindow) -> None:
        super().__init__(window)
        self._window = window

    def eventFilter(self, watched, event) -> bool:
        del watched
        if event.type() == QEvent.KeyPress and event.matches(QKeySequence.StandardKey.Copy):
            win = self._window
            if win is not None and shiboken6.isValid(win):
                _copy_table_tsv(win)
                event.accept()
                return True
        return False


def _format_table_tsv(win: TextWindow) -> tuple[str, int]:
    """Format selected rows (or all rows when nothing is selected) as TSV text."""
    table = win.table
    row_count = table.rowCount()
    if row_count == 0:
        return "", 0
    sel_model = table.selectionModel()
    if sel_model is not None:
        selected_rows = sorted({idx.row() for idx in sel_model.selectedIndexes()})
    else:
        selected_rows = []
    if not selected_rows:
        rows = list(range(row_count))
        all_selected = True
    else:
        rows = selected_rows
        all_selected = len(rows) == row_count and rows[0] == 0 and rows[-1] == row_count - 1

    panel = win.text_panel
    col_count = table.columnCount()
    headings = panel.get_column_headings()
    lines: list[str] = []
    if all_selected and headings:
        lines.append(headings)
    for r in rows:
        if panel.rows is not None and 0 <= r < panel.get_line_count():
            line = panel.get_line(r)
            if line.endswith("\t"):
                line = line[:-1]
            lines.append(line)
        else:
            cells = []
            for c in range(col_count):
                item = table.item(r, c)
                cells.append("" if item is None else item.text())
            lines.append("\t".join(cells))
    return "\n".join(lines), len(rows)


def _copy_table_tsv(win: TextWindow) -> str:
    """`TextPanel.copySelection` (`:768-809`) — write TSV rows to the Qt clipboard."""
    from pyfiji.ij1 import recorder
    from pyfiji.ij1.ij import IJ

    if recorder.recording_enabled() and win.get_title() == text_window.RESULTS_TITLE:
        recorder.record("String.copyResults")
    text, line_count = _format_table_tsv(win)
    board = QGuiApplication.clipboard()
    if board is not None:
        board.setText(text)
    if text:
        IJ.show_status(f"{line_count} lines copied to clipboard")
    return text


def _results_table_for_window(win: TextWindow):
    from pyfiji.ij1 import analyzer

    rt = win.get_results_table()
    if rt is None and win.get_title() == text_window.RESULTS_TITLE:
        rt = analyzer.get_results_table()
    return rt


def _refresh_results_window(win: TextWindow, rt) -> None:
    headings = rt.get_column_headings()
    win.set_column_headings(headings)
    win.text_panel.set_results_table(rt)
    for i in range(rt.size()):
        win.text_panel.append_without_update(rt.get_row_as_string(i))
    win.update_display()
    win.scroll_to_top()


def _action_save_as(win: TextWindow) -> bool:
    saved = win.text_panel.save_as("")
    win.sync_selection_from_model()
    return saved


def _action_select_all(win: TextWindow) -> None:
    panel = win.text_panel
    sel_model = win.table.selectionModel()
    if sel_model is not None and panel.get_line_count() > 0:
        selected = sorted({idx.row() for idx in sel_model.selectedIndexes()})
        if len(selected) == panel.get_line_count():
            panel.set_selection(0, panel.get_line_count() - 1)
    panel.select_all()
    win.sync_selection_from_model()


def _action_clear_results(win: TextWindow) -> None:
    from pyfiji.ij1 import analyzer

    if win.get_title() == text_window.RESULTS_TITLE:
        if not analyzer.reset_counter():
            return
    else:
        rt = win.get_results_table()
        if rt is not None:
            rt.reset()
    win.text_panel.clear()
    win.update_display()


def _action_summarize(win: TextWindow) -> None:
    from pyfiji.ij1 import analyzer, executer
    from pyfiji.ij1.ij import IJ

    rt = _results_table_for_window(win)
    if rt is None or rt.size() < 2:
        return
    if win.get_title() == text_window.RESULTS_TITLE:
        if IJ.get_text_panel() is None:
            IJ.set_text_panel(win.text_panel)
        executer.run("Summarize")
    else:
        analyzer.Analyzer(None, rt).summarize()
    if win.text_panel.get_line_count() != rt.size():
        _refresh_results_window(win, rt)


def _action_distribution(win: TextWindow) -> None:
    from pyfiji.ij1 import distribution, executer

    if win.get_title() == text_window.RESULTS_TITLE:
        executer.run("Distribution...")
        return
    rt = _results_table_for_window(win)
    if rt is not None and rt.size() > 0:
        distribution.Distribution().run_table(rt)


def _action_set_measurements(_win: TextWindow) -> None:
    from pyfiji.ij1 import executer

    executer.run("Set Measurements...")


def _action_sort(win: TextWindow) -> None:
    """`TextPanel.sort()`, `TextPanel.java:1207-1228`."""
    from pyfiji.ij1 import recorder
    from pyfiji.ij1.generic_dialog import GenericDialog

    rt = _results_table_for_window(win)
    if rt is None or rt.size() == 0:
        return
    headers = list(rt.get_headings())
    if headers and headers[0] == "Label":
        headers = headers[1:]
    if not headers:
        return
    gd = GenericDialog("Sort Table")
    gd.add_choice("Column: ", headers, headers[0])
    gd.show_dialog()
    if gd.was_canceled:
        return
    column = gd.get_next_choice()
    rt.sort(column)
    _refresh_results_window(win, rt)
    if recorder.recording_enabled():
        recorder.record("Table.sort", column)


def _action_plot(win: TextWindow):
    """Plot a `ResultsTable` column pair through `GenericDialog` and `Plot.show()`."""
    from pyfiji.ij1.generic_dialog import GenericDialog
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.plot import Plot

    rt = _results_table_for_window(win)
    if rt is None or rt.size() == 0:
        IJ.error("Plot", "The table is empty")
        return None
    headers = [h for h in rt.get_headings() if h != "Label"]
    if not headers:
        IJ.error("Plot", "No numeric columns to plot")
        return None
    gd = GenericDialog("Plot Table")
    gd.add_choice("X:", ["---", *headers], "---")
    gd.add_choice("Y:", headers, headers[min(1, len(headers) - 1)])
    gd.show_dialog()
    if gd.was_canceled:
        return None
    x_choice = gd.get_next_choice()
    y_choice = gd.get_next_choice()
    y_idx = rt.get_column_index(y_choice)
    y_vals = rt.get_column(y_idx) if y_idx >= 0 else None
    if y_vals is None or len(y_vals) == 0:
        return None
    if x_choice == "---":
        x_vals = [float(i) for i in range(len(y_vals))]
        x_label = "Row"
    else:
        x_idx = rt.get_column_index(x_choice)
        x_vals = (
            rt.get_column(x_idx)
            if x_idx >= 0
            else [float(i) for i in range(len(y_vals))]
        )
        x_label = x_choice
    plot = Plot(f"Plot of {win.get_title()}", x_label, y_choice, x_vals, y_vals)
    return plot.show()


class TextWindow(QWidget):
    """`TextWindow`, TextWindow.java:17-412 — a registered top-level window over a table.

    `QWidget` with the `Qt.Window` flag, which is `ui/plug_in_frame.PlugInFrame`'s and
    `ui/command_finder.CommandFinderWindow`'s choice and for their reason: `QMainWindow`
    brings a menu bar, a status bar and a central-widget contract, and the menu bar it would
    bring is not the one `addMenuBar` builds.
    """

    #: True while the Dark stylesheet is on the table, so Light clears it only when needed.
    _themed_dark = False

    def __init__(self, title, headings, lines, width, height, parent=None):
        """`TextWindow(String title, String headings, ArrayList text, int w, int h)`,
        TextWindow.java:73-80, and `create` (`:82-133`) inlined below it.

            super(title);
            textPanel = new TextPanel(title);
            textPanel.setColumnHeadings(headings);
            if (text!=null) textPanel.append(text);
            create(title, textPanel, width, height);

        **`:57`'s `super(title)` happens before the panel exists**, which is what lets
        `create:97` read the title back off the frame rather than off its own argument —
        and `ij1/text_window.is_results_title` records that `create`'s *other* three title
        tests read the argument instead. Both are made here, in ij1's order, and the field
        the window reports as its title is the folded one.

        `parent` is Qt's and has no AWT counterpart; `ui/plug_in_frame.PlugInFrame.__init__`
        states the reason and it is unchanged here.
        """
        super().__init__(parent, Qt.Window)
        from pyfiji.ui.app_icon import fijera_icon

        self.setWindowIcon(fijera_icon())
        self.setWindowTitle(title)                              # :74, super(title)
        self.text_panel = TextPanel(title)                      # :75
        self.text_panel.set_column_headings(headings)           # :76
        if lines is not None:                                   # :77
            self.text_panel.append_list(lines)                  # :78
        #: `ui/main_window._front` reads these off whatever `Marshal.front` carries.
        self.pending_front = False
        self.pending_state = None
        self._create(title, width, height)                      # :79

    def _create(self, title, width, height):
        """create, TextWindow.java:82-133 — the private method all three constructors end in.

        Eighteen statements. Nine have no counterpart and each says why below; the nine that
        remain are the window, the title fold, the registration and the size.

        **`show()` (`:131`) is the one statement moved out of here**, into
        `ui/main_window._build_text_window`, and it is moved for the reason
        `ui/main_window._build_plug_in_frame` already gives: `tests/conftest.py`'s rule is
        that nothing in the suite paints on anybody's desktop. `WindowManager.setWindow`
        (`:132`) stays, so the pair either side of the removed statement is not reordered —
        a window built and not shown is registered, front, and answers
        `get_non_image_titles()`, which is ij1's own order and is why the committed cell is
        gradeable with no screen at all.
        """
        # `:83` enableEvents(AWTEvent.WINDOW_EVENT_MASK) — AWT asking to be delivered events
        # Qt delivers unasked. `ui/plug_in_frame.py` states the reading in full.
        # `:84` if (IJ.isLinux()) setBackground(...) — ADR 0001 pins the target at Windows.
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.table = self._build_table()                        # :85, add("Center", textPanel)
        outer.addWidget(self.table)
        self.text_panel.parent = self                           # :85, and AWT's getParent()
        # `:86`, `:89` addKeyListener(textPanel) / textPanel.addKeyListener(ij) — AWT routing
        # a key press from the frame to the panel and from the panel to the main window.
        # `ui/main_window` owns the application's shortcuts and Qt delivers to the focused
        # widget, so there is no chain to build.
        # `:87-95` the ImageJ icon. PyFiji has none at all — `grep -rn setWindowIcon
        # src/pyfiji/` finds nothing — which is a gap in `ui/main_window.py` and is
        # `docs/wayfinder/non-image-windows.md` §2's, unchanged by this ticket.
        # `:96` addFocusListener(this) — and `focusGained` (`:407-408`) is EMPTY, so the
        # listener exists to receive nothing. `ui/plug_in_frame.PlugInFrame.focus_gained`
        # calls `WindowManager.setWindow`; this class does not, and `focusInEvent` is
        # therefore not overridden here. See the module docstring.
        title2, is_results_table = text_window.is_results_title(   # :97-104
            self.windowTitle())
        #: `:15`'s field in `PlugInFrame` and `getTitle()` here — the **folded** title, which
        #: is what `WindowManager.get_non_image_titles` reports and what every `wins=` term
        #: in `docs/wayfinder/command-effects.tsv` was recorded from.
        self.title = title2
        if title2 != self.windowTitle():                        # :99
            self.setWindowTitle(title2)                         # :102
            self.text_panel.set_title(title2)                   # :103
        #: `:35` — `private boolean isResultsTable`, read by `addMenuBar:162,194` and by
        #: nothing else. Kept because `MENU_CENSUS`' fourth menu is conditional on it and a
        #: reader needs to see the condition evaluated somewhere.
        self.is_results_table = is_results_table
        self.menubar = None
        self._menus: list[QMenu] = []
        self._menu_actions: dict[str, QAction] = {}
        self._add_menu_bar()                                    # :105
        self._set_font()                                        # :106
        theme.subscribe(self.apply_theme)                       # weakly held; no counterpart
        self.apply_theme(theme.current_theme())
        WindowManager.add_window(self)                          # :107
        geometry = text_window.remembered_geometry(title)       # :108-122
        if geometry is not None:                                # :123
            w, h, loc = geometry
            self.resize(w, h)                                   # :124
            self.move(*loc)                                     # :125
        else:
            self.resize(width, height)                          # :127
            # `:128-129` GUI.centerOnImageJScreen(this), guarded on !IJ.debugMode. Centring
            # is `ui/main_window`'s to do when it shows the window, for `show()`'s reason;
            # `ij1/gui.py` is where the method itself lives.
        # `:131` show() — moved to ui/main_window._build_text_window. See the docstring.
        WindowManager.set_window(self)                          # :132

    @classmethod
    def from_file(cls, path, width, height, parent=None):
        """`TextWindow(String path, int width, int height)`, TextWindow.java:141-154 — and it
        is **not** `create`.

            super("");                                           :142
            enableEvents(AWTEvent.WINDOW_EVENT_MASK);            :143
            textPanel = new TextPanel();                         :144
            textPanel.addKeyListener(IJ.getInstance());          :145
            add("Center", textPanel);                            :146
            if (openFile(path)) {                                :147
                WindowManager.addWindow(this);                   :148
                setSize(width, height);                          :149
                show();                                          :150
                WindowManager.setWindow(this);                   :151
            } else
                dispose();                                       :153

        Answers the window, or `None` when `openFile` said false — which is a cancelled
        chooser and nothing else, because the failed-read arm returns true
        (`ij1/text_window.open_file`'s contract). A `None` here is `:153`'s `dispose()`, and
        the Qt object is dropped unregistered exactly as the AWT one is.

        **A classmethod and not a fourth spelling of `__init__`**, which is
        `ij1/open_dialog.OpenDialog.with_default_dir`'s arrangement for ij1's own overloads
        and for its reason: the two constructors are not one method with a default, and
        `ij1/text_window.py`'s §THE FOURTH CONSTRUCTOR IS NOT `create` is nine statements of
        difference to hide behind an argument's presence. No menu bar, no font, no title fold,
        no geometry lookup, no `is_results_table`, and a `TextPanel()` with no title.

        **`show()` at `:150` is the one statement moved out**, into
        `ui/main_window._build_text_window`, for `_create`'s reason — and it is moved from
        *between* `setSize` and `WindowManager.setWindow`, where `create` has it after both.
        So the registration pair either side of it is not reordered here either.
        """
        self = cls.__new__(cls)
        QWidget.__init__(self, parent, Qt.Window)
        from pyfiji.ui.app_icon import fijera_icon

        self.setWindowIcon(fijera_icon())
        self.setWindowTitle("")                                 # :142, super("")
        #: `:97-104` is not reached, so there is no fold and the field and the widget's title
        #: are the same string from here on. `openFile` writes both at `:248-249`.
        self.title = ""
        # `:143` enableEvents(AWTEvent.WINDOW_EVENT_MASK) — see `_create`.
        self.text_panel = TextPanel()                           # :144, and no title
        self.pending_front = False
        self.pending_state = None
        #: `:144` builds no `create`, so `isResultsTable` is never evaluated. False rather
        #: than absent, because `_add_menu_bar`'s census reads it and a window without the
        #: field would raise where ij1 answers `false`.
        self.is_results_table = False
        self.menubar = None
        self._menus = []
        self._menu_actions = {}
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.table = self._build_table()                        # :146, add("Center", ...)
        outer.addWidget(self.table)
        self.text_panel.parent = self                           # :146, and AWT's getParent()
        theme.subscribe(self.apply_theme)
        self.apply_theme(theme.current_theme())
        # `:145` textPanel.addKeyListener(IJ.getInstance()) — AWT routing a key press to the
        # main window. `_create`'s comment on `:86`/`:89` is the same reading.
        opened, name = text_window.open_file(self.text_panel, path)      # :147
        if not opened:                                          # :152
            self.deleteLater()                                  # :153, dispose()
            return None
        if name is not None:                                    # :249
            self.setWindowTitle(name)
            self.title = name
        self._sync_columns(self.table)                          # the load's repaint
        self._fill(self.table)
        WindowManager.add_window(self)                          # :148
        self.resize(width, height)                              # :149
        # `:150` show() — moved to ui/main_window._build_text_window. See the docstring.
        WindowManager.set_window(self)                          # :151
        return self

    def set_title(self, title):
        """`java.awt.Frame.setTitle(String)` — the widget's title **and** the cached field.

        Two statements for one fact, because `get_title()` reads the field (`:315`'s reason)
        and `WindowManager.get_non_image_titles` reads `get_title()`. `_create:102-103` makes
        the same pair inline for the `(Results)` fold; this is the method
        `TextPanel.saveAs:1032` calls after `ResultsTable.saveAndRename` has renamed the
        table, which is the one path in this port where a window's title moves after it was
        registered.

        **It does not move the panel's title.** `TextPanel.saveAs:1034` writes
        `this.title = title2` itself, one statement later, so the panel's copy is the
        *caller's* to set — unlike `_create:103`, where the window sets both. ij1's, and the
        asymmetry is the reason this is not a two-line convenience.
        """
        self.setWindowTitle(title)
        self.title = title

    def _build_table(self):
        """`add("Center", textPanel)` (`:85`) — the panel, as a `QTableWidget`.

        `ui/command_finder.py:56-72`'s arrangement, minus the double-click handler: this
        window's double click is `TextPanel.handleDoubleClick:344`, which selects a row's ROI
        in the front image and is not built.

        The widget's own settings are made once here; the two that are re-read off the panel
        whenever it changes — the columns and the cells — are `_sync_columns` and `_fill`, so
        that `update_display` can make the same pair of statements without rebuilding the
        table underneath a window that is already on screen.
        """
        table = QTableWidget(0, max(1, self.text_panel.col_count))
        table.setFont(ij_font(text_window.SIZES[
            text_window.DEFAULT_FONT_SIZE_INDEX]))
        table.verticalHeader().setVisible(False)
        table.setSelectionBehavior(QAbstractItemView.SelectRows)
        table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        header = table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.Interactive)
        header.setStretchLastSection(True)
        self._copy_filter = _TableCopyFilter(self)
        table.installEventFilter(self._copy_filter)
        self._sync_columns(table)
        self._fill(table)
        return table

    def apply_theme(self, spec):
        """`theme.subscribe`'s callback. Light clears the sheet, so it is exactly the
        unstyled table; Dark dresses the cells, header, corner, selection and menu bar
        from the palette so `Log` and `Results` read at AA contrast and flip live."""
        try:
            if not shiboken6.isValid(self):
                return
            table = self.table
            menubar = getattr(self, "menubar", None)
            if spec.name != "dark":
                if self._themed_dark:
                    self.setStyleSheet("")
                    table.setStyleSheet("")
                    if menubar is not None and shiboken6.isValid(menubar):
                        menubar.setStyleSheet("")
                    self._themed_dark = False
                return

            def rgb(c):
                return f"rgb({c[0]}, {c[1]}, {c[2]})"

            base, text = rgb(spec.palette_base), rgb(spec.palette_text)
            head, head_text = rgb(spec.palette_button), rgb(spec.palette_button_text)
            win_bg, win_fg = rgb(spec.palette_window), rgb(spec.palette_window_text)
            hl, hl_fg = rgb(spec.palette_highlight), rgb(spec.palette_highlighted_text)
            mid = rgb(spec.palette_mid)
            self.setStyleSheet(
                f"TextWindow {{ background-color: {win_bg}; color: {win_fg}; }}"
            )
            table.setStyleSheet(
                f"QTableWidget {{ background-color: {base}; color: {text};"
                f" alternate-background-color: {rgb(spec.palette_alternate_base)};"
                f" gridline-color: {mid};"
                f" selection-background-color: {hl};"
                f" selection-color: {hl_fg}; }}"
                f"QHeaderView::section {{ background-color: {head}; color: {head_text};"
                f" border: 1px solid {mid}; padding: 2px 4px; }}"
                f"QTableCornerButton::section {{ background-color: {head};"
                f" border: 1px solid {mid}; }}"
            )
            if menubar is not None and shiboken6.isValid(menubar):
                menubar.setStyleSheet(
                    f"QMenuBar {{ background-color: {rgb(spec.menubar_bg)};"
                    f" color: {rgb(spec.menubar_text)}; }}"
                    f"QMenuBar::item {{ background-color: {rgb(spec.menubar_bg)};"
                    f" color: {rgb(spec.menubar_text)}; padding: 2px 8px; }}"
                    f"QMenuBar::item:selected {{ background-color: {rgb(spec.menubar_highlight_bg)};"
                    f" color: {rgb(spec.menubar_highlight_text)}; }}"
                    f"QMenu {{ background-color: {rgb(spec.popup_bg)};"
                    f" color: {rgb(spec.popup_text)};"
                    f" border: 1px solid {rgb(spec.popup_border)}; }}"
                    f"QMenu::item:selected {{ background-color: {rgb(spec.popup_highlight_bg)};"
                    f" color: {rgb(spec.popup_highlight_text)}; }}"
                )
            self._themed_dark = True
        except RuntimeError:
            pass

    def _sync_columns(self, table):
        """The columns, re-read off the panel — `TextCanvas.paint`'s `iColCount`/`sColHead`.

        Split out of `_build_table` by
        [#493](https://github.com/aseeber/PyFiji/issues/493), because
        `ResultsTable.show:1121` calls `setColumnHeadings` on a panel whose window already
        exists: the non-Results arm builds the window with `""` headings (`:1117`) and gives it
        the table's real ones two statements later. ij1 needs no equivalent — its canvas reads
        `iColCount` and `sColHead` on **every** paint, so a repaint after `setColumnHeadings`
        redraws the new columns by construction — and a `QTableWidget` holds its column count
        as widget state, so the re-read has to be a statement.

        The heading row is hidden when there are no headings, which is ij1's
        `TextPanel.headings` field (`:44`) read the only way the canvas reads it: a panel whose
        `setColumnHeadings("")` gave it one nameless column draws no heading row, and that is
        every single-column window this class makes.
        """
        panel = self.text_panel
        table.setColumnCount(max(1, panel.col_count))
        header = table.horizontalHeader()
        if panel.get_column_headings() == "":
            header.setVisible(False)
        else:
            header.setVisible(True)
            table.setHorizontalHeaderLabels(list(panel.col_head))

    def _fill(self, table):
        """`TextCanvas.paint`'s loop, as cells — `TextPanel.getCell(column, row)` per cell.

        The **same accessor the canvas uses** (`TextCanvas.java`'s `drawColumn` asks
        `tp.getCell`), so every quirk `ij1/text_panel.get_chars` transcribes shows up here:
        an empty field answers `None` and is drawn as nothing, and a single-column panel
        hands back the whole line undivided including any tabs in it.
        """
        panel = self.text_panel
        table.setRowCount(panel.get_line_count())
        for row in range(panel.get_line_count()):
            for column in range(panel.col_count):
                value = panel.get_cell(column, row)
                if value is None:
                    continue
                table.setItem(row, column, QTableWidgetItem(value))

    def _add_menu_bar(self):
        """`addMenuBar`, `TextWindow.java:156-207` — live menus for every built action.

        `MENU_CENSUS` keeps the full 21-item IJ1 census for reference; this bar exposes
        only actions backed by working implementations (zero dead items, ADR 0021):
        `File > Save As...`, `Edit > Copy` / `Select All`, and — when `is_results_table`
        holds — `Results > Clear Results`, `Summarize`, `Distribution...`,
        `Set Measurements...`, `Sort...`, and `Plot...`.
        """
        menubar = QMenuBar(self)
        menubar.setNativeMenuBar(False)
        menubar.setFont(ij_font(imagej.UI_FONT_SIZE))
        menus_list: list[QMenu] = []
        actions: dict[str, QAction] = {}

        def _make_menu(title: str) -> QMenu:
            menu = QMenu(title, menubar)
            menubar.addMenu(menu)
            menus_list.append(menu)
            return menu

        def _add(menu, label, handler, shortcut=None):
            act = QAction(label, self)
            if shortcut is not None:
                act.setShortcut(shortcut)
                act.setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            act.triggered.connect(lambda _checked=False, fn=handler: fn(self))
            menu.addAction(act)
            actions[label] = act
            return act

        file_menu = _make_menu("File")
        _add(file_menu, "Save As...", _action_save_as, QKeySequence.StandardKey.Save)

        edit_menu = _make_menu("Edit")
        _add(edit_menu, "Copy", _copy_table_tsv, QKeySequence.StandardKey.Copy)
        _add(edit_menu, "Select All", _action_select_all, QKeySequence.StandardKey.SelectAll)

        if self.is_results_table:
            results_menu = _make_menu("Results")
            _add(results_menu, "Clear Results", _action_clear_results)
            _add(results_menu, "Summarize", _action_summarize)
            _add(results_menu, "Distribution...", _action_distribution)
            _add(results_menu, "Set Measurements...", _action_set_measurements)
            _add(results_menu, "Sort...", _action_sort)
            _add(results_menu, "Plot...", _action_plot)

        self.menubar = menubar
        self._menus = menus_list
        self._menu_actions = actions
        layout = self.layout()
        if layout is not None:
            layout.setMenuBar(menubar)

    def _set_font(self):
        """setFont, TextWindow.java:218-224 — one face at one size, and both are defaults.

            if (font!=null) textPanel.setFont(font, antialiasedButton.getState());
            else textPanel.setFont(new Font(getFontName(), Font.PLAIN, sizes[fontSize]), ...);

        `font` is a **static** (`:33`), written only by `TextWindow.setFont(String,int,int)`
        (`:381-386`) — a public API with no menu row and no caller in this tree — so the
        `else` is the arm every window takes. `getFontName()` (`:226-228`) reads the
        *Monospaced* checkbox, which is not built and is therefore unticked, giving
        `SansSerif`; `sizes[fontSize]` is `SIZES[6]` = 16 point because the fixture carries
        no `.tw.font.size` line. `_build_table` applies both.

        The antialiasing argument has no counterpart: Qt antialiases text by default and
        `ui/fonts.hinting_for` is where this port's one font-rendering decision is made.
        """

    # -- the registered-window protocol, WindowManager.java:20,209-230 -----
    def get_title(self):
        """`java.awt.Frame.getTitle()` — the **folded** title. See `_create`.

        The field and not `windowTitle()`, for `ui/plug_in_frame.PlugInFrame.get_title`'s
        reason: the two can differ and the difference is worth being able to see. Here they
        are assigned together at `:102-103` and `rename` (`:342-344`) is the method that
        would move one without the other; it is not built.
        """
        return self.title

    def to_front(self):
        """`java.awt.Window.toFront()` — the other protocol member.

        `ui/plug_in_frame.PlugInFrame.to_front`, identically and for its reason:
        `WindowOrganizer.showAll` runs on a command's thread and Qt forbids touching a widget
        from there, so the flag is set here and the raise happens in `ui/main_window._front`.
        """
        self.pending_front = True
        marshal().front.emit(self)

    # -- append, TextWindow.java:214-216 -----------------------------------
    def append(self, text):
        """append, TextWindow.java:214-216 — `textPanel.append(text)`, then the redraw.

        ij1's is one statement because the panel repaints itself. Here the model and the
        table are two objects, so the refill is this method's second statement and is the
        `updateDisplay()` `TextPanel.append:208` would have called.
        """
        self.text_panel.append(text)                            # :215
        run_on_gui_thread(
            lambda: shiboken6.isValid(self) and shiboken6.isValid(self.table)
            and self._fill(self.table)
        )

    # -- the three repaints `ResultsTable.show` calls, TextPanel.java ------
    def set_column_headings(self, headings):
        """`TextPanel.setColumnHeadings`, `:124-148` — **the model call and its repaint.**

        `append` above, one seam over and for its reason: ij1's panel *is* the widget, so
        `:146-147`'s `adjustHScroll(); tc.repaint()` are the last two statements of the model
        method. Here the model is `ij1/text_panel.py` and the widget is this class, and
        `ij1/text_panel.py`'s header puts `tc` on this side of the line in as many words — so
        the repaint is this method's second statement.

        **It is a `_sync_columns` and not a `_fill`**, because this is the one panel method
        that changes how many columns there are: it clears the rows (`:138-139`, ij1's own
        javadoc says *"Clears this TextPanel"*), so filling is `_sync_columns`' own
        `setColumnCount` truncating the table to nothing and the empty model agreeing.

        `ResultsTable.show:1121` is the caller that needed this
        ([#493](https://github.com/aseeber/PyFiji/issues/493)); `TextWindow`'s own three
        constructors reach `set_column_headings` on a panel whose widget does not exist yet
        and are therefore **not** this method's callers.
        """
        self.text_panel.set_column_headings(headings)           # :124-145

        def _sync() -> None:
            if shiboken6.isValid(self) and shiboken6.isValid(self.table):
                self._sync_columns(self.table)                  # :146-147
                self._fill(self.table)

        run_on_gui_thread(_sync)

    def update_display(self):
        """`TextPanel.updateDisplay`, `:234-241` — the repaint, with nothing model-side in it.

            iY = iRowHeight*(iRowCount+1);
            adjustVScroll();
            if (iColCount>1 && iRowCount<=10 && !columnsManuallyAdjusted) iColWidth[0] = 0;
            tc.repaint();

        **All four statements are the widget's**: a scroll offset, the vertical scrollbar, the
        column-width cache and the repaint. `ij1/text_panel.py` has none of the four fields —
        its header lists `iY` and `iColWidth` among the eight it does not keep — so the method
        has no model half at all and lives here rather than there.

        `ResultsTable.show:1130` is the caller: `appendWithoutUpdate` (`:226-232`) is the one
        append that does **not** repaint, so a table redrawn row by row is one `updateDisplay`
        at the end rather than `size()` of them.
        """
        run_on_gui_thread(
            lambda: shiboken6.isValid(self) and shiboken6.isValid(self.table)
            and self._fill(self.table)
        )                                                       # :240, tc.repaint()

    def scroll_to_top(self):
        """`TextPanel.scrollToTop`, `:1192-1199` — five statements, and **all five are pixels.**

            sbVert.setValue(0);
            iY = 0;
            for (int i=0; i<iColCount; i++) tc.calcAutoWidth(i);
            adjustHScroll();
            tc.repaint();

        The vertical scrollbar, the scroll offset, the per-column auto-width pass, the
        horizontal scrollbar and the repaint. `QTableWidget` owns every one of those, so what
        survives is the *observable* half — the view is scrolled back to the first row — and
        `scrollToItem` on row 0 is how Qt is asked for it.

        `ResultsTable.show:1132` calls it **only for a window whose panel was empty when the
        table arrived** (`newWindow`), which is ij1's way of saying that a table appended into
        an existing window keeps the reader's scroll position and a fresh one does not.

        **The selection is not touched**, which is worth stating because `scrollToItem` and
        `setCurrentCell` would both have moved it and neither is what `sbVert.setValue(0)`
        does. Nothing is drawn by the suite (`_create` says why `show()` is elsewhere), so the
        assertion available to a test is the scrollbar's value.
        """
        run_on_gui_thread(
            lambda: shiboken6.isValid(self) and shiboken6.isValid(self.table)
            and self.table.verticalScrollBar().setValue(0)
        )                                                       # :1193
        # `:1194-1197` iY, calcAutoWidth per column, adjustHScroll — the three the
        # `QTableWidget` owns; `:1198`'s tc.repaint() has nothing new to draw, because this
        # method changes no cell. `update_display` is the one that does.

    def sync_selection_from_model(self):
        """`TextPanel.setSelection`'s repaint (`:953`), as a `QTableWidget` selection.

        The one direction that is wired. `ResultsTable.show` and `TextPanel.showRow` both
        select a row from the model side; nothing in this port reads a selection the user
        made, so the other direction is not built and the module docstring says why.

        `NO_SELECTION` on either end clears, which is `resetSelection`'s `:928-929` repaint.
        """
        from pyfiji.ij1.text_panel import NO_SELECTION

        def _sync_sel() -> None:
            if not shiboken6.isValid(self) or not shiboken6.isValid(self.table):
                return
            panel = self.text_panel
            self.table.clearSelection()
            if panel.sel_start == NO_SELECTION or panel.sel_end == NO_SELECTION:
                return
            for row in range(panel.sel_start, panel.sel_end + 1):
                if 0 <= row < self.table.rowCount():
                    self.table.selectRow(row)

        run_on_gui_thread(_sync_sel)

    # -- closing, TextWindow.java:308-340 ----------------------------------
    def close(self, show_dialog=True):
        """close(boolean), TextWindow.java:308-340 — **a switch on the window's title.**

        `close()` (`:308-310`) is `close(true)`; the flag reaches exactly one statement,
        `:316`'s `if (showDialog && !Analyzer.resetCounter()) return`, and is otherwise
        unread.

        `ij1/text_window.py` §CLOSE IS A TITLE SWITCH is the reading: four arms chosen on
        `getTitle()`. **#483 could reach exactly one of them** — the `else` at `:333`, with
        `textPanel.rt` null, so `saveContents` was not called and nothing could refuse the
        close — and [#493](https://github.com/aseeber/PyFiji/issues/493) woke the other two
        that are ij1's to wake, because `ResultsTable.show` is what puts a table on a panel
        (`:1124`) and a window titled `Results` on the registry (`IJ.java:549`):

        * `:315`'s **`Results`** arm is live for a table shown under that title. Its
          `Analyzer.resetCounter()` can still return false in ij1 and cannot here
          (`ij1/analyzer.reset_counter` has the six-conjunct reading), and `IJ.setTextPanel
          (null)` at `:318` is now a real statement — it is what makes the *next*
          `IJ.getTextPanel()` build a new window instead of appending into a closed one.
        * `:333`'s **`else`** arm now reaches `saveContents` on every window `show` built,
          because every one of them has `tp.setResultsTable(...)` behind it. `save_contents`
          below is that method.

        `Debug` stays dormant, and so do three of the `Log` arm's four statements: `IJ.log`
        does not use this class, there is no `IJ.setDebugMode`, and `:329`'s
        `IJ.log("\\Closed")` is a `TextPanel` **directive** — the string tells the Log window
        to close — which is circular inside the close itself and which this port has no
        directive parser to read.

        **`:330` is live as of [#538](https://github.com/aseeber/PyFiji/issues/538)** and is
        the second of the five `IJEventListener` events to get a publisher here. It is also
        the one that *unsubscribes* a listener: `EventListener.event_occurred`'s
        `LOG_WINDOW_CLOSED` arm (`EventListener.java:41-47`) removes itself from all four
        registries and shows a status line, so this one statement is the only way a
        `Monitor Events...` session ends — and the only call in the tree that exercises the
        four `remove_*` methods. Three of the four dormant statements above it and the one
        live statement is the one with a reader, which is the ordinary shape of this port
        rather than a convenience: what gets built is what something asks for.

        The three unconditional statements at the bottom run on every path.
        **`textPanel.flush()` (`:339`) is the one with an observable afterlife**: it nulls
        the row vector and leaves `iRowCount` standing, so a closed window's panel answers
        `get_line_count()` with a number and `get_text()` with `""`. `ij1/text_panel.flush`
        is where that is written down.

        Overrides `QWidget.close()` on purpose, which is `ui/plug_in_frame.PlugInFrame.close`'s
        arrangement and carries its hazard: the hide is done directly rather than through
        `QWidget.close()`, which would re-enter `closeEvent` and back into here.
        """
        from pyfiji.ij1 import analyzer, event_listener
        from pyfiji.ij1.ij import IJ

        title = self.get_title()
        if title == text_window.RESULTS_TITLE:                  # :315
            if show_dialog and not analyzer.reset_counter():    # :316
                return                                          # :317
            IJ.set_text_panel(None)                             # :318
            # `:319-322` saveLocation and the two Prefs.set. PyFiji writes no preferences;
            # `ij1/text_window.remembered_geometry` is the other end of the same absence.
        elif title == text_window.LOG_TITLE:                    # :323
            # `:324-327` two Prefs writes; `:328` IJ.setDebugMode(false); `:329`
            # IJ.log("\\Closed"), the TextPanel directive that closes the window — circular
            # at this point and with no directive parser here to read it. All four stay
            # dormant; `:330` is live as of #538. See the docstring.
            IJ.notify_event_listeners(event_listener.LOG_WINDOW_CLOSED)   # :330
        elif title == text_window.DEBUG_TITLE:                  # :331
            # `:332` Prefs.saveLocation(DEBUG_LOC_KEY, getLocation()). Dormant.
            pass
        elif self.text_panel is not None and self.text_panel.rt is not None:   # :333
            if not self.save_contents():                        # :334
                return
        run_on_gui_thread(lambda: shiboken6.isValid(self) and self.hide())  # :337, dispose()
        WindowManager.remove_window(self)                       # :338
        self.text_panel.flush()                                 # :339

    def save_contents(self):
        """saveContents, TextWindow.java:346-363 — **the prompt, and the reset underneath it.**

            int lineCount = textPanel.getLineCount();
            if (!textPanel.unsavedLines) lineCount = 0;
            ...
            if (lineCount>0 && !macro && ij!=null && !ij.quitting() && isResults) { ... }
            textPanel.rt.reset();
            return true;

        **Five conjuncts guard the dialog and this port falsifies three of them**, which is
        `ij1/analyzer.reset_counter`'s arrangement one class over and the same reading:
        `IJ.getInstance()` is null here for the reason `ij1/commands.py` gives about
        `File ▸ Quit`, so `ij!=null` and `!ij.quitting()` are both dead, and `isResults` is
        `getTitle().contains("Results")` on the **folded** title — which
        `ij1/text_window.is_results_title` has already stripped a `(Results)` suffix off, so
        the only title that can satisfy it is `Results` itself and that title never reaches
        this arm (`close:315` took it four lines earlier). The arm is therefore unreachable
        rather than unbuilt, and `TextPanel.saveAs` is named here instead of stubbed —
        `ij.gui.YesNoCancelDialog` was named beside it until
        [#620](https://github.com/aseeber/PyFiji/issues/620) built it, and the arm did not
        move, because every conjunct that stops it is a title or a null and none is a widget.

        **`unsavedLines` decides the first conjunct and `ResultsTable.show` never sets it.**
        `appendWithoutUpdate` (`TextPanel.java:226-232`) is the one append that leaves the flag
        alone, and it is the only one `show`'s tail uses (`:1134`) — so a window this port
        built by showing a table reports zero unsaved lines however many rows it holds, and
        `lineCount` is zeroed at `:348` before any conjunct is evaluated. That is ij1's
        behaviour and not a shortfall: ij1 offers to save a *typed-into* Results window, not a
        redrawn one.

        **`textPanel.rt.reset()` at `:361` is the statement with the effect**, and it is
        outside the `if`: closing a window that `show` built empties the table the panel is
        holding. For the non-Results arm that table is a `clone()` (`ResultsTable.java:1124`),
        so the reset falls on the copy and the caller's table is untouched — which is the whole
        reason `cloneNeeded` exists.
        """
        line_count = self.text_panel.get_line_count()           # :347
        if not self.text_panel.unsaved_lines:                   # :348
            line_count = 0                                      # :348
        # `:349-351` the ImageJ instance, IJ.macroRunning()/Interpreter.isBatchMode(), and
        # the title test; `:352-360` the YesNoCancelDialog and TextPanel.saveAs behind them.
        # See the docstring for which conjuncts this port falsifies.
        del line_count                                          # :352
        self.text_panel.rt.reset()                              # :361
        return True                                             # :362

    def closeEvent(self, event):
        """`processWindowEvent`'s `WINDOW_CLOSING` arm, TextWindow.java:290-291 — the title-bar X.

            if (id==WindowEvent.WINDOW_CLOSING) close();

        `close()` and not `close(false)`, so the Results window's save prompt is on this
        path. `ui/plug_in_frame.PlugInFrame.closeEvent` also records
        `Recorder.record("run", "Close")` as a named absence; **this class does not make that
        call at all** (`processWindowEvent` has no `Recorder` line), so closing a text window
        writes no macro line in ij1 either, and the absence is not one PyFiji owes.
        """
        self.close()                                            # :291
        super().closeEvent(event)

    def changeEvent(self, event):
        """`processWindowEvent`'s `WINDOW_ACTIVATED` arm, TextWindow.java:292-293.

            else if (id==WindowEvent.WINDOW_ACTIVATED && !"Log".equals(getTitle()))
                WindowManager.setWindow(this);

        **The title test is the finding.** `"Log".equals(getTitle())` — written in that
        order, so it is null-safe on a frame with no title — excludes exactly one window from
        ever becoming the front window by being clicked on, and `WindowManager.getFrontWindow`
        is what `TextWriter.saveText:18` reads. `ui/plug_in_frame.PlugInFrame.changeEvent`
        has no such guard; see the module docstring.

        `QEvent.ActivationChange` fires on both edges, so `isActiveWindow()` is what makes
        this the *activated* half — `windowDeactivated` has no arm in ij1's switch.
        """
        if (event.type() == QEvent.ActivationChange
                and self.isActiveWindow()
                and self.get_title() != text_window.LOG_TITLE):   # :292
            WindowManager.set_window(self)                      # :293
        super().changeEvent(event)

    # -- the two accessors rows reach, TextWindow.java:254-262 -------------
    def get_text_panel(self):
        """getTextPanel, TextWindow.java:254-257 — the panel, for `TextWriter.saveText:20`.

        ij1's javadoc is *"Returns a reference to this TextWindow's TextPanel"*, and the
        reference is the point: `tp.saveAs("")` at `:21` writes through it. That row still
        refuses — `ij1/text_writer.py` says on what — and this accessor is what it will reach
        when it stops.
        """
        return self.text_panel                                  # :256

    def get_results_table(self):
        """getResultsTable, TextWindow.java:260-262 — the panel's table, or null.

            return textPanel!=null?textPanel.getResultsTable():null;

        The null-check is on the **panel** and not on the table, and `textPanel` is assigned
        in every constructor before `create` runs, so it is null only between `super(title)`
        and `:75` — a window no caller can hold. Transcribed as ij1 wrote it.
        """
        return (self.text_panel.get_results_table()             # :261
                if self.text_panel is not None else None)
