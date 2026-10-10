"""SCAFFOLDING — the Synchronize Windows window, Qt over `ij1/sync_windows.py`.

Scaffolding rather than measured, and `ui/frame_commands.py`'s distinction applies word for
word: everything that decides *content* is transcribed and lives next door — which images the
list holds, which of them are ticked, what a slice change broadcasts and to whom — and what is
here is Qt assembling those into a window. **The window's own pixels have no reference.**
ij1's is an AWT `Frame` holding a `java.awt.List` over a `Panel` of six `Checkbox`es and two
`Button`s in a `BorderLayout`/`GridLayout` pair (`SyncWindows.java:634-755`) and `pack()`ed;
nothing has captured what that comes out as at scale 1.0 on Windows, and a frame's pixels
against Fiji's are [#201](https://github.com/aseeber/PyFiji/issues/201)'s shape rather than
[#547](https://github.com/aseeber/PyFiji/issues/547)'s.

THE LIST HAS TWO FORMS AND ij1 SWAPS THE WIDGET
================================================
`buildWindowList` (`:646-697`) returns a `java.awt.List` when something is open and a
`java.awt.Label` reading *"No windows to select."* when nothing is, and `updateWindowList`
(`:782-791`) is `panel.remove(0); panel.add(newWindowList, NORTH, 0); pack();` — **a component
swap on every image event**, with ij1's own comment at `:783-785` explaining why it may not be
done in place: a `StackWindow` replaced by an `OpenStackWindow` re-enters `updateWindowList`
and would otherwise remove the controls underneath it.

Both widgets exist here from the start and one of them is visible, which is the same two
states reached without a reparent. The Qt reason is narrower than ij1's: `QListWidget.clear()`
is safe to call from inside the signal that `addItems` raises, so the re-entrance ij1 guards
against is not a hazard — but a window that *builds* its list widget fresh would lose the
selection model's identity on every `imageOpened`, and every connection with it.

The `java.awt.List(size, true)` at `:662` is **multiple mode**, which AWT means literally: a
click toggles one row and leaves the rest alone, with no modifier. `QAbstractItemView
.MultiSelection` is that behaviour and `ExtendedSelection` — Qt's default for a multi-select
view, and what a desktop user expects — is not, because it clears the others. AWT's is
transcribed, because the two buttons underneath exist to make bulk selection cheap and would
be pointless against a view where a plain click already replaces the selection.

`size` is the open-image count capped at ten (`:655-659`), and it is a **height**: the list
holds every open image and scrolls past the tenth. `sizeHint` below is where that number
becomes pixels, `ui/frame_commands.CommandsWindow.sizeHint`'s argument at a count that moves.

WHAT RUNS ON WHICH THREAD
=========================
Two registries reach this window from wherever a command is running: `imageOpened` and
`imageClosed` (`ImagePlus.java:3049-3066`, called inline — ADR 0009 §4's declared divergence
from ij1's `EventQueue.invokeLater`) and `commandExecuting` (`Executer.java:57-63`, which is
synchronous **and reads the return value**). So the shape is `ui/frame_commands.py`'s and for
its reason: the model is computed on the calling thread, only the widget write is posted, and
`command_executing` returns the command it was handed.

`_list_changed` is this window's private signal rather than a `Marshal` member, because
nothing in `ij1/` emits it — `ui/frame_commands.py:58-66` is the precedent and the whole of
the argument.

**`display_changed` is the exception and it is not marshalled**, because it does not touch a
widget: `ij1/sync_windows.display_changed` writes positions onto other `ImagePlus` objects and
`ImagePlus.set_slice` raises the repaint listener, which crosses the `Marshal` the way every
other slice change in this port does. It also arrives on the GUI thread already — its one
publisher is a selector drag.
"""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QGridLayout, QLabel,
                               QListWidget, QPushButton, QVBoxLayout, QWidget)

from pyfiji.ij1 import executer, image_plus, imagej, sync_windows
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui.fonts import ij_font
from pyfiji.ui.plug_in_frame import PlugInFrame

#: `:691`, the `java.awt.Label` that stands where the list does when nothing is open.
EMPTY_LABEL = "No windows to select."

#: `:1014-1017`'s `getInsets()` override — `super.getInsets()` plus ten on every side. The one
#: window in this submenu that pads itself, and the only statement of the class that is purely
#: a margin.
INSET_MARGIN = 10

#: Qt's `QWIDGETSIZE_MAX`, which **PySide6 does not export** — `from PySide6.QtWidgets import
#: QWIDGETSIZE_MAX` is an `ImportError` and `dir(QtWidgets)` has no name holding it. It is the
#: value a widget's `maximumSize()` opens at, so `_repack` below is undoing `setFixedSize` by
#: writing back the default rather than by naming a number; `tests/test_sync_windows.py` reads
#: a bare `QWidget` to say the two are the same.
#:
#: Needed here and in no other window of this port because this is the only one whose contents
#: change after `pack()`: `updateWindowList` (`:790`) packs again on every image event, and
#: `setResizable(false)` does not stop an AWT `pack()` the way `setFixedSize` stops Qt's.
UNFIXED = 16777215


class SyncWindowsWindow(PlugInFrame):
    """`Analyze ▸ Tools ▸ Synchronize Windows`, the constructor's widget half.

    `SyncWindows.java:91-114` is the constructor and `ij1/sync_windows.SyncWindows.run` is its
    first three statements; everything from `:98`'s `instance = this` to `:113`'s `show()` is
    here, in ij1's own order.

    **It carries ij1's instance fields**, because this object is ij1's `this`: `vwins`
    (`:38`), `vListMap` (`:63`), and `currentMag`/`currentSrcRect` (`:72-73`). The functions in
    `ij1/sync_windows.py` take it as their first argument for exactly that reason — `ij1/`
    names the attributes and `ui/` supplies them, which is `window_manager.add_window`'s
    arrangement rather than a new one.
    """

    #: The widget write `imageOpened`/`imageClosed` make, posted from whatever thread the
    #: image event fired on. See the module docstring.
    _list_changed = Signal()

    def __init__(self, parent=None):
        super().__init__(sync_windows.WINDOW_TITLE, parent)         # :92, super(s)

        # `:93`'s `ijInstance = IJ.getInstance()` caches the main window so eight
        # `addKeyListener` calls need not re-fetch it; those calls are absent here
        # (`ij1/sync_windows.py` names them), so the cache has nothing to hold.
        #
        # `:98`'s `instance = this` is the assignment in `sync_windows.SyncWindows.run`: ij1
        # stores the frame it *is*, and that stores the frame this listener made.

        #: `protected Vector vwins` (`:38`) — the **ids** of the ticked images, `None` until
        #: something is ticked. ij1 keeps `Integer`s and never a title, so a renamed image
        #: stays synced; `window_list` is what drops a closed one.
        self.vwins = None                                           # :38
        #: `protected Vector vListMap` (`:63`) — the image id behind each row of the list.
        self.v_list_map = None                                      # :63
        #: `:72-73`, written by `store_canvas_state` on every broadcast and read by the
        #: coordinate translation, which is absent. See `ij1/sync_windows.py`.
        self.current_mag = 1                                        # :72
        self.current_src_rect = (0, 0, 400, 400)                    # :73

        # -- `controlPanel()`, :634-642 ------------------------------------
        self.list = QListWidget(self)                               # :662
        # `:662`'s `new java.awt.List(size, true)`. See the module docstring on why this is
        # `MultiSelection` and not Qt's default.
        self.list.setSelectionMode(QAbstractItemView.MultiSelection)
        self.list.setFont(ij_font(imagej.UI_FONT_SIZE))             # :101, :787, GUI.scale
        self.empty = QLabel(EMPTY_LABEL, self)                      # :691
        self.empty.setFont(ij_font(imagej.UI_FONT_SIZE))
        self.empty.hide()

        self.checkboxes = {}
        controls = QWidget(self)                                    # :704
        grid = QGridLayout(controls)                                # :701, GridLayout(4,2)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(sync_windows.CONTROL_GAP)         # :703, setHgap(2)
        grid.setVerticalSpacing(sync_windows.CONTROL_GAP)           # :702, setVgap(2)
        cells = list(sync_windows.CONTROL_CHECKBOXES) + [
            (name, None) for name in sync_windows.CONTROL_BUTTONS]
        # `:701`'s `new GridLayout(4,2)`; only the column count is arithmetic here, the row
        # count being whatever eight widgets two to a line come to.
        columns = sync_windows.CONTROL_GRID[1]
        for index, (name, state) in enumerate(cells):               # :707-752
            if state is None:
                widget = QPushButton(name, controls)                # :743, :749
                widget.clicked.connect(                             # :744, :750
                    lambda _checked, button=name: self._action_performed(button))
            else:
                widget = QCheckBox(name, controls)                  # :707-735
                widget.setChecked(state)
                self.checkboxes[name] = widget
            widget.setFont(ij_font(imagej.UI_FONT_SIZE))
            # A `java.awt.GridLayout` fills **by row**, which is why the eight widgets of a
            # (4, 2) grid come out two to a line in construction order.
            grid.addWidget(widget, index // columns, index % columns)
        # `:730`, `:736` — the two boxes that listen to themselves. The other four have no
        # `ItemListener` at all: nothing reads them until a broadcast asks.
        self.checkboxes["Image coordinates"].toggled.connect(self._coords_toggled)
        self.checkboxes["Image scaling"].toggled.connect(self._scaling_toggled)

        # `:635-641` — a `BorderLayout` with `setVgap(3)`, the list NORTH and the controls
        # CENTER. `:1014-1017`'s `getInsets()` override is the ten-pixel margin.
        panel = QVBoxLayout(self)                                   # :636
        panel.setContentsMargins(INSET_MARGIN, INSET_MARGIN,        # :1016
                                 INSET_MARGIN, INSET_MARGIN)
        panel.setSpacing(sync_windows.PANEL_VGAP)                   # :637, layout.setVgap(3)
        panel.addWidget(self.list)                                  # :639
        panel.addWidget(self.empty)
        panel.addWidget(controls)                                   # :640

        # `:685-686` — the list's two listeners, hung after the widget exists and before
        # anything fills it. ij1 attaches them inside `buildWindowList`, i.e. to a component
        # it throws away on the next image event; here they outlive the rebuild, which is why
        # `update_window_list` blocks them rather than relying on a fresh widget.
        self.list.itemSelectionChanged.connect(self._selection_changed)   # :685
        self.list.itemDoubleClicked.connect(self._double_clicked)         # :686
        # `:687`'s `wList.addKeyListener(ijInstance)` is commented out in ij1, with its own
        # reason beside it — it *"would cause ImageJ to zoom when up/down arrows are
        # pressed"* — so the absence here is ij1's own and not this port's.

        # `:102`'s `pack()` and `:103`'s `setResizable(false)`, in ij1's order and over an
        # empty list — ij1 packs here and packs again inside `updateWindowList` nine lines
        # later, which is why `_repack` exists at all.
        self._repack()                                              # :102-103
        IJ.register(sync_windows.SyncWindows)                       # :104
        self._place()                                               # :105-108
        self._list_changed.connect(self.update_window_list)
        self.update_window_list()                                   # :109
        WindowManager.add_window(self)                              # :110
        image_plus.add_image_listener(self)                         # :111
        executer.add_command_listener(self)                         # :112
        # `:113`'s `show()` is `ui/main_window._build_plug_in_frame`, for the reason that file
        # gives: the suite builds these windows and never paints on anybody's desktop.

    # -- geometry ----------------------------------------------------------
    def _repack(self):
        """`pack()` (`:102`, `:790`) under `setResizable(false)` (`:103`).

        AWT's `setResizable(false)` stops the **user** dragging an edge and leaves `pack()`
        free to resize; Qt's `setFixedSize` stops both, so a window that packs twice has to
        put the maximum back before the second one. See `UNFIXED` above.

        Three statements rather than one because this is the only window in this port whose
        contents change after the constructor, and `ui/channels.py:161`'s one-line
        `setFixedSize(self.size())` is the shape every other one needs.
        """
        self.setMinimumSize(0, 0)
        self.setMaximumSize(UNFIXED, UNFIXED)
        self.adjustSize()                                           # :102, :790, pack()
        self.setFixedSize(self.size())                              # :103

    def _position(self):
        """`getLocation()`, as `ij1/sync_windows.close_position` takes it."""
        return (self.frameGeometry().x(), self.frameGeometry().y())

    def _place(self):
        """`:105-108` — recorded the first time, restored after that.

            if (location==null) location = getLocation();
            else                setLocation(location);

        **Neither arm centres**, which is the difference from `ui/channels.py:354-380`'s
        identical-looking pair: that window's null arm calls `GUI.centerOnImageJScreen` and
        this one calls `getLocation()`. So Synchronize Windows opens wherever the window
        manager puts it and goes back there for the rest of the session, and it is the one
        row in this submenu that does. `ij1/sync_windows.py`'s module docstring carries the
        reading.
        """
        if sync_windows.location is not None:                       # :105
            self.move(*sync_windows.location)                       # :108
            return
        sync_windows.close_position(self._position())               # :106

    def sizeHint(self):
        """`pack()`'s input — the list's **visible** row count, not its contents.

        `java.awt.List(size, true)` at `:662` asks its peer for the height of `size` rows and
        Qt's `QListWidget` asks its contents, so a seventeen-image session would open a window
        seven rows taller than Fiji's if this were left alone. `ui/frame_commands.py:161-177`
        is the same override against a constant; here the count moves with every image event,
        which is why `update_window_list` ends in `adjustSize`.
        """
        hint = super().sizeHint()
        row = self.list.sizeHintForRow(0)
        # `isVisibleTo(self)` and not `isVisible()`: a window the suite builds and never
        # shows has `isVisible()` false on every child, so the override would be live in the
        # application and dead under test — the one difference `tests/conftest.py`'s
        # never-`show()` rule is not allowed to make.
        if row > 0 and self.list.isVisibleTo(self):
            visible = sync_windows.visible_rows(
                [self.list.item(i) for i in range(self.list.count())])
            hint.setHeight(hint.height()
                           - self.list.height()
                           + row * max(visible, 1) + 2 * self.list.frameWidth())
        return hint

    # -- the list ----------------------------------------------------------
    def update_window_list(self):
        """`updateWindowList()`, SyncWindows.java:782-791.

            Component newWindowList = buildWindowList();
            GUI.scale(newWindowList);
            panel.remove(0);
            panel.add(newWindowList,BorderLayout.NORTH,0);
            pack();

        `ij1/sync_windows.window_list` is `buildWindowList` without the widget, and it cleans
        `vwins` of closed images in place as ij1 does. What is left here is the swap — which
        is a visibility change rather than a reparent; see the module docstring — and the
        `pack()`.

        **The selection is written with signals blocked.** `wList.select(n)` at `:672` happens
        while ij1 is still building the component, so no `ItemEvent` reaches
        `itemStateChanged`; `QListWidget.setSelected` emits `itemSelectionChanged`
        unconditionally, and letting it through would run `_selection_changed` — which unticks
        every window and re-ticks from the widget — once per restored row, during a rebuild.
        Same end state, and the blocked signal is what makes it the same *path*.
        """
        titles, list_map, selected, vwins = sync_windows.window_list(self.vwins)   # :786
        self.vwins = vwins                                          # :694, and :676-682
        self.v_list_map = list_map                                  # :663, :693

        blocked = self.list.blockSignals(True)
        try:
            self.list.clear()
            if titles is None:                                      # :690, the Label arm
                self.list.hide()
                self.empty.show()                                   # :691
            else:
                self.empty.hide()
                self.list.addItems(list(titles))                    # :670
                self.list.show()
                for n in selected:                                  # :671-673
                    self.list.item(n).setSelected(True)             # :672
        finally:
            self.list.blockSignals(blocked)
        self._repack()                                              # :790, pack()

    def _selection_changed(self):
        """`itemStateChanged(ItemEvent)`'s list arm, SyncWindows.java:581-592.

            if (wList != null && e.getSource() == wList) {
                if (vwins != null) {
                    for (n) removeWindow((Integer)vwins.elementAt(n));
                    vwins.removeAllElements();
                }
                addSelections();
            }

        ij1's own comment at `:577-579` is the whole of why it is written this way:
        *"safest way to get matching of selected windows in plugin: deselect all windows in
        plugin and then select all in list. A List often does not do what you expect."* So the
        handler does not read the event's item at all — it rebuilds `vwins` from the widget,
        and both AWT edges take the same path. `QListWidget.itemSelectionChanged` carries
        nothing either, which makes the two a match rather than a collapse.
        """
        if self.v_list_map is None:                                 # :581, wList != null
            return
        if self.vwins is not None:                                  # :582
            for image_id in list(self.vwins):                       # :585
                sync_windows.remove_window(self, image_id)          # :587
            self.vwins.clear()                                      # :589
        sync_windows.add_selections(                                # :591
            self, [index.row() for index in self.list.selectedIndexes()])

    def _double_clicked(self):
        """`actionPerformed`'s list arm, SyncWindows.java:567-570.

            } else if (wList != null && source == wList) {
                // Doubleclick on entry in wList
                addSelections();

        A `java.awt.List` fires an `ActionEvent` on a double click and an `ItemEvent` on a
        single one, so ij1 gets here *after* `itemStateChanged` has already rebuilt `vwins` —
        and `addSelections` runs a second time over the same indices, where `add_windows`'
        `if(!vwins.contains(I))` makes it a no-op. Transcribed, including the second call,
        because the method is reachable and doing nothing is its answer rather than its
        absence.
        """
        sync_windows.add_selections(                                # :569
            self, [index.row() for index in self.list.selectedIndexes()])

    def _action_performed(self, button):
        """`actionPerformed(ActionEvent)`'s two button arms, SyncWindows.java:547-566.

        *Synchronize All* (`:553-563`) selects every row and ticks every id;
        *Unsynchronize All* (`:564-565`) is `removeAllWindows`, which unticks and then
        deselects. `ij1/sync_windows.remove_all_windows` returns whether the widget half of
        that is owed — `:852`'s `if (wList == null) return` read as a value.

        Both write the widget, and both do it with signals blocked for
        `update_window_list`'s reason: `wList.select(i)` at `:559` raises no `ItemEvent` while
        `setSelected` raises `itemSelectionChanged`, and a selection change arriving in the
        middle of `addWindows` would rebuild `vwins` from a half-written widget.
        """
        if self.v_list_map is None:                                 # :554, wList == null
            if button == sync_windows.CONTROL_BUTTONS[1]:
                sync_windows.remove_all_windows(self)               # :565
            return
        blocked = self.list.blockSignals(True)
        try:
            if button == sync_windows.CONTROL_BUTTONS[0]:           # :553
                for i in range(self.list.count()):                  # :558
                    self.list.item(i).setSelected(True)             # :559
                sync_windows.add_windows(self, list(self.v_list_map))   # :560-563
            else:                                                   # :564
                if sync_windows.remove_all_windows(self):           # :565
                    for i in range(self.list.count()):              # :853
                        self.list.item(i).setSelected(False)        # :854
        finally:
            self.list.blockSignals(blocked)

    # -- the two coupled checkboxes, :594-602 ------------------------------
    def _coords_toggled(self, selected):
        """`itemStateChanged`'s `cCoords` arm, SyncWindows.java:594-597.

        The guard is `selected` rather than a state change id: ij1 acts on `DESELECTED` only,
        and Qt's `toggled(bool)` carries which edge it is.

        The write re-enters — `setChecked` emits `toggled` — so it is guarded against the
        value the box already holds, which is the guard AWT's `setState` gives ij1 for free.
        `ui/line_width_adjuster._item_state_changed` carries the same note.
        """
        if selected:                                                # :595, DESELECTED
            return
        scaling = self.checkboxes["Image scaling"]
        state = sync_windows.coords_cleared(scaling.isChecked())
        if state != scaling.isChecked():
            scaling.setChecked(state)                               # :596

    def _scaling_toggled(self, selected):
        """`itemStateChanged`'s `cScaling` arm, SyncWindows.java:599-602 — the other edge.

        `SELECTED` here against `DESELECTED` above, which is the asymmetry
        `ij1/sync_windows.scaling_set` carries: scaling implies coordinates, and clearing
        scaling says nothing.
        """
        if not selected:                                            # :600, SELECTED
            return
        coords = self.checkboxes["Image coordinates"]
        state = sync_windows.scaling_set(coords.isChecked())
        if state != coords.isChecked():
            coords.setChecked(state)                                # :601

    # -- the six states `ij1/sync_windows.py` reads ------------------------
    @property
    def sync_cursor(self):
        """`cCursor.getState()` (`:707`) — the gate on all seven mouse methods, none of which
        is transcribed. Here because `ij1/sync_windows.MOUSE_SYNC_ABSENT` names a registry and
        not a checkbox: the box is real, the user can clear it, and nothing reads it yet."""
        return self.checkboxes["Sync cursor"].isChecked()

    @property
    def sync_slices(self):
        """`cSlice.getState()` (`:712`), read at `:184`."""
        return self.checkboxes["Sync z-slices"].isChecked()

    @property
    def sync_channels(self):
        """`cChannel.getState()` (`:719`), read at `:172`."""
        return self.checkboxes["Sync channels"].isChecked()

    @property
    def sync_frames(self):
        """`cFrame.getState()` (`:724`), read at `:200`."""
        return self.checkboxes["Sync t-frames"].isChecked()

    @property
    def image_coordinates(self):
        """`cCoords.getState()` (`:729`), read by the mouse half only."""
        return self.checkboxes["Image coordinates"].isChecked()

    @property
    def image_scaling(self):
        """`cScaling.getState()` (`:735`), read at `:991` and at `:1030`.

        **The only box that opens clear, and the only one that gates something that runs.**
        See `ij1/sync_windows.command_executing`.
        """
        return self.checkboxes["Image scaling"].isChecked()

    # -- ImageListener, :619-629 -------------------------------------------
    def image_opened(self, imp):
        """`imageOpened(ImagePlus)`, SyncWindows.java:619-621 — `updateWindowList()`.

        The argument is never read; the list is rebuilt from `WindowManager` either way, which
        is why ij1 wrote the same one-statement body twice rather than sharing it.

        Posted rather than called, because `ImagePlus.notify_listeners` runs its listeners
        inline on whatever thread opened the image and this rebuilds a widget. See the module
        docstring.
        """
        self._list_changed.emit()                                   # :620

    def image_closed(self, imp):
        """`imageClosed(ImagePlus)`, SyncWindows.java:624-626 — the same statement again.

        **This is the one that matters to `vwins`**: `window_list` drops the ids of images
        that are no longer open (`:676-682`), so closing a synced window unticks it rather
        than leaving a broadcast aimed at nothing.
        """
        self._list_changed.emit()                                   # :625

    def image_updated(self, imp):
        """`imageUpdated(ImagePlus)`, SyncWindows.java:628-629 — **empty in ij1**.

        Not a stub: the body is `{}`. The interface requires the method and this class has
        nothing to do with an update, which is worth having here rather than inherited because
        a reader looking for the title-change handler would otherwise go on looking.
        """

    # -- CommandListener, :1029-1060 ---------------------------------------
    def command_executing(self, command):
        """`commandExecuting(String)`, SyncWindows.java:1029-1060 — the zoom broadcast.

        `ij1/sync_windows.command_executing` is the whole of it; this is the registry's end of
        the wire. **Returns the command unchanged**, which `Executer.java:57-63` requires —
        see that function, and `ui/frame_commands.CommandsWindow.command_executing` for the
        same contract stated at the other site.

        No marshal: every statement under it writes an `ImageCanvas` and an `ImagePlus`, both
        of which live in `ij1/`, and the repaint crosses the seam the way every other repaint
        in this port does.
        """
        return sync_windows.command_executing(self, command)        # :1030-1059

    # -- PlugInFrame.close's override, :609-616 and :1019-1023 -------------
    def close(self):
        """`windowClosing` (`:609-616`) and `close()` (`:1019-1023`), which are two halves.

            public void windowClosing(WindowEvent e) {
                if(e.getSource() == this) {
                    removeAllWindows();
                    ImagePlus.removeImageListener(this);
                    Executer.removeCommandListener(this);
                    close(); } }

            public void close() {
                super.close();
                instance = null;
                location = getLocation(); }

        **ij1 splits the unsubscribe from the close and PyFiji cannot.** `windowClosing` is the
        title-bar X alone; `close()` is what a second click on the row would reach through
        `WindowManager`, and ij1's `close()` does *not* unsubscribe — so an ij1 Synchronize
        Windows closed by anything other than its own X stays in both registries for the rest
        of the session, broadcasting into a disposed frame. That is ij1's defect and this port
        does not inherit it: `ui/plug_in_frame.closeEvent` calls `close()`, which is the one
        door here, so the four statements are in one place and in ij1's order.

        **The three removals are load-bearing.** A window left in `executer._command_listeners`
        or `image_plus._listeners` outlives its own close, and a `vwins` left full aims a
        broadcast at a hidden window — `tests/conftest.py`'s `_no_leaked_event_listeners` is
        the suite-wide form of the first two and `remove_all_windows` is the only form of the
        third.

        `:1022` reads the location **after** `super.close()` has disposed the frame, which is
        legal in AWT — a disposed `Window` keeps its bounds — and is why the order here is the
        same.
        """
        sync_windows.remove_all_windows(self)                       # :611
        image_plus.remove_image_listener(self)                      # :612
        executer.remove_command_listener(self)                      # :613
        super().close()                                             # :1020
        sync_windows.closed()                                       # :1021
        sync_windows.close_position(self._position())               # :1022
