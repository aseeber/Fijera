"""SCAFFOLDING — the ROI Manager window, Qt over `ij1/roi_manager.py`.

Scaffolding rather than measured, and `ui/line_width_adjuster.py`'s distinction applies word
for word: everything that decides *content* is transcribed and lives next door — what the
list holds, what each label says, what a button does to the image, which of the four
`showAll` modes a checkbox selects. What is here is Qt assembling those into a window, and
**the window's own pixels have no reference.** ij1's is an AWT `Frame` holding a
`javax.swing.JList` in a `JScrollPane` west and a `Panel` of eleven `GridLayout` rows east
(`RoiManager.java:121-149`), `pack()`ed and then **narrowed by 40 px** if the pack came out
wider than 270 (`:153-155`); nothing has captured what that comes out as at scale 1.0 on
Windows, which is the standing gap [#201](https://github.com/aseeber/PyFiji/issues/201) is
the shape of.

So `roi_manager.PROTOTYPE_CELL_VALUE`, `PACKED_WIDTH_LIMIT` and `PACKED_WIDTH_TRIM` are
transcribed constants that nothing yet grades, and they live next door rather than here for
#406's reason: when somebody does drive this window and capture it, those three are what the
capture will be compared against, and a measurement that has to start by finding them inside
a layout call is one nobody takes.

THIS IS THE THIRD `PlugInFrame` ROW AND THE FIRST ONE WITH A MODEL UNDER IT
===========================================================================
The two before it — `Line Width` and `Paste Control` — are windows whose whole state is their
widgets, so `ij1/` kept statics and `ui/` kept everything else. This one is
`ij.plugin.frame.RoiManager`, which is a window *and* an `ArrayList` of selections, and ADR
0009 forbids `ij1/` to import Qt. So the object is split, the data half is
`ij1/roi_manager.RoiManager`, and this class is **a view over it**: it owns no ROI, answers
no question about one, and every handler below is one call into the model plus a refresh.

`ui/text_window.TextWindow` over `ij1/text_panel.TextPanel` is the same arrangement and is
the precedent this followed. The one thing it does differently is the direction of the
refresh: a `TextWindow` is handed its lines and re-reads on demand, where a manager mutates
under a button *the window itself* owns, so `update_display` below is called **by the model**
(`RoiManager._display`) and not by the caller.

THE THREE PIECES OF WIDGET STATE THE MODEL CARRIES, AND THE RE-ENTRY GUARD THEY NEED
=====================================================================================
`showAllCheckbox.getState()`, `labelsCheckbox.getState()` and `list.getSelectedIndices()` are
read by methods in `ij1/roi_manager.py`, so the model carries `show_all_state`,
`labels_state` and `selected` and this window mirrors them. That makes a loop — a user click
writes the model, the model calls `update_display`, `update_display` writes the widget, the
widget emits — and `_updating` below is the one flag that breaks it.

**Qt needs the guard where AWT did not**, and the difference is not stylistic:
`java.awt.Checkbox.setState` and `JList.setSelectedIndices` fire no event, because AWT and
Swing deliver only user actions, where `QCheckBox.setChecked` and
`QListWidget.setCurrentRow` emit unconditionally. `ui/paste_controller.py`'s docstring makes
the same observation about `Choice.select` and covers it by *ordering*; there is no ordering
that covers this one, because the write happens every time the model changes rather than once
at construction.

WHAT THE POPUP IS AND WHY IT IS BUILT AT ALL
=============================================
`addPopupMenu:174-202` installs twenty-four items and **every one of them refuses**
(`roi_manager.POPUP_ITEMS`, `BUTTON_REFUSALS`, `POPUP_METHODS`). It is built anyway, for the
reason `ij1/roi_manager.POPUP_ITEMS` gives: the popup is a widget `showWindow:150` makes, a
window that did not make it would be a different window from Fiji's by one menu, and a user
who opens it and is told *which* statement is missing has learned something a greyed-out
button cannot tell them. `mousePressed:2705-2709` shows it on a right-click anywhere in the
frame and `actionPerformed:245-248` shows it under the `More »` button; both are here.
"""
from PySide6.QtCore import QEvent, Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QHBoxLayout,
    QListWidget,
    QMenu,
    QPushButton,
    QVBoxLayout,
)

from pyfiji.ij1 import executer, gui, imagej, roi_manager
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui.fonts import ij_font
from pyfiji.ui.generic_dialog import _imagej_screen
from pyfiji.ui.plug_in_frame import PlugInFrame

#: `:135`, `new GridLayout(nButtons, 1, 5, 0)` — the horizontal and vertical gaps between the
#: eleven cells of the button column. A `GridLayout`'s gaps are applied **between** cells and
#: not around them, which is the opposite of the `FlowLayout`
#: `ui/paste_controller.HGAP` documents, so these are a spacing and not a margin.
GRID_HGAP = 5
GRID_VGAP = 0


class RoiManagerWindow(PlugInFrame):
    """`Analyze ▸ Tools ▸ ROI Manager...`, and the third window built on
    `ui/plug_in_frame.PlugInFrame`.

    ij1's layout (`:121-149`): a `BorderLayout` with the list in a `JScrollPane` at `Center`
    and an eleven-row `GridLayout` panel at `East`. `RoiManager.showWindow:114-163` is the
    method this is the second half of — `ij1/roi_manager.RoiManager.run` is the first half
    and the door a click opens.
    """

    def __init__(self, manager, parent=None):
        """`showWindow()`, RoiManager.java:114-163.

        `manager` is the model, which exists before this window does — see
        `ij1/roi_manager.show_listener` on why that argument is not a convenience. ij1 has one
        object and reaches both halves through `this`.
        """
        super().__init__(roi_manager.WINDOW_TITLE, parent)       # :88, super("ROI Manager")

        #: The data half. Every handler below is one call into it.
        self.manager = manager
        #: The re-entry guard — see the module docstring. Set for the duration of
        #: `update_display` and tested by the three handlers that a programmatic widget write
        #: would otherwise re-enter.
        self._updating = False

        # `:115-118` — `addKeyListener(ij)` on the frame, `addMouseListener(this)` and
        # `addMouseWheelListener(this)`. The key listener is the main window's accelerator
        # table, which `ij1/line_width_adjuster.py` already names as absent for every
        # `PlugInFrame`; the wheel listener is `mouseWheelMoved:2711-2733`, which scrolls the
        # *image*'s stack from this window and is not built.
        WindowManager.add_window(self)                           # :119

        self.list = QListWidget(self)                            # :100, new JList()
        self.list.setAccessibleName("ROI list")
        self.list.setFont(ij_font(imagej.UI_FONT_SIZE))          # :124, GUI.scale(list)
        # `:125`'s `setPrototypeCellValue` is Swing measuring its preferred width from a
        # string. Qt has no prototype; the same arithmetic is the advance of that string in
        # the list's own font, which is what Swing's renderer would have measured.
        advance = self.list.fontMetrics().horizontalAdvance(
            roi_manager.PROTOTYPE_CELL_VALUE)
        self.list.setMinimumWidth(advance)
        # `:40`'s `allowMultipleSelections = true`, which `showWindow` leaves at its default.
        self.list.setSelectionMode(QAbstractItemView.ExtendedSelection)
        # `:131` — `VERTICAL_SCROLLBAR_ALWAYS, HORIZONTAL_SCROLLBAR_NEVER`.
        self.list.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOn)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        # `:130`'s `if (IJ.isLinux()) list.setBackground(Color.white)` is ADR 0001's platform
        # arm and is not taken. `:126-129` are the four listeners; the one that is built is
        # the selection listener, `valueChanged:2838-2880`.
        self.list.itemSelectionChanged.connect(self._value_changed)   # :126
        self.list.installEventFilter(self)

        #: `:52`'s `Button moreButton`, kept because `actionPerformed:243-246` reads its
        #: location to place the popup under it.
        self.more_button = None
        #: The nine buttons by label, so that a test can press one by name rather than by
        #: index into a layout.
        self.buttons = {}
        column = QVBoxLayout()                                   # :135, GridLayout
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(GRID_VGAP)
        for label in roi_manager.BUTTON_LABELS:                  # :136-144
            button = self._add_button(label)
            column.addWidget(button)

        self.show_all_checkbox = QCheckBox("Show All", self)     # :53
        self.show_all_checkbox.setAccessibleName("Show all ROIs")
        self.show_all_checkbox.setFont(ij_font(imagej.UI_FONT_SIZE))
        self.show_all_checkbox.toggled.connect(self._show_all_toggled)   # :145
        column.addWidget(self.show_all_checkbox)                 # :146

        self.labels_checkbox = QCheckBox("Labels", self)         # :54
        self.labels_checkbox.setAccessibleName("Show ROI labels")
        self.labels_checkbox.setFont(ij_font(imagej.UI_FONT_SIZE))
        self.labels_checkbox.toggled.connect(self._labels_toggled)       # :147
        column.addWidget(self.labels_checkbox)                   # :148

        row = QHBoxLayout(self)                                  # :121, BorderLayout
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(GRID_HGAP)
        row.addWidget(self.list, 1)                              # :132, add("Center", ...)
        row.addLayout(column)                                    # :149, add("East", panel)

        self.popup = self._add_popup_menu()                      # :150
        self.setContextMenuPolicy(Qt.CustomContextMenu)          # :117, addMouseListener
        self.customContextMenuRequested.connect(self._mouse_pressed)     # :2705-2709

        # `:151`'s `GUI.scale(this)` is declined — `Prefs.getGuiScale()` is 1 on the team's
        # install, which `ij1/gui.py` rules for the whole port.
        self.adjustSize()                                        # :152, pack()
        self._trim_packed_width()                                # :153-155
        # `:156`'s `list.remove(0)` removes the *AWT* component at index 0 from the JList,
        # which has none — the model is empty at this point and `JList.remove(int)` is
        # `Container.remove`. It is a no-op in ij1 and there is nothing here to make.
        self._center()                                           # :157-161
        # `:162`'s `show()` is `ui/main_window._build_plug_in_frame`, for the reason that file
        # gives: the suite builds these windows and never paints on anybody's desktop.

    def _add_button(self, label):
        """addButton(String), RoiManager.java:165-172.

            Button b = new Button(label);
            b.addActionListener(this);
            b.addKeyListener(IJ.getInstance());
            b.addMouseListener(this);
            if (label.equals(moreButtonLabel)) moreButton = b;
            panel.add(b);

        The key listener is the main window's accelerator table (named absent on the frame
        above) and the mouse listener is the right-click popup, which is installed on the
        frame here rather than per widget because Qt's context-menu policy inherits.
        """
        button = QPushButton(label, self)                        # :166
        button.setFont(ij_font(imagej.UI_FONT_SIZE))
        button.clicked.connect(lambda _checked=False, text=label:
                               self._action_performed(text))     # :167
        if label == roi_manager.BUTTON_LABELS[-1]:               # :170
            self.more_button = button
        self.buttons[label] = button                             # :171
        return button

    def _add_popup_menu(self):
        """addPopupMenu(), RoiManager.java:174-202 — twenty-four items, all refusing.

        `GUI.scalePopupMenu(pm)` (`:176`) is declined with the rest of `GUI.scale`. The items
        come from `roi_manager.POPUP_ITEMS` rather than from twenty-four `addPopupItem` calls,
        because the order is the only thing those calls carry and a tuple carries it where a
        test can read it.
        """
        menu = QMenu(self)                                       # :175
        menu.setFont(ij_font(imagej.UI_FONT_SIZE))
        for label in roi_manager.POPUP_ITEMS:                    # :177-200
            action = menu.addAction(label)                       # :204-208
            action.triggered.connect(lambda _checked=False, text=label:
                                     self._action_performed(text))   # :206
        return menu

    def _trim_packed_width(self):
        """`:153-155` — `if (size.width>270) setSize(size.width-40, size.height)`.

        ij1 packs and then takes 40 px back, which makes the window **narrower than its own
        preferred size**: the `JScrollPane` gives the 40 up and the list scrolls sooner. Qt's
        `resize` will not go below a layout's minimum, so the list's minimum width is lowered
        by the same amount first — the one place in this file where the transcription needs a
        second statement to mean what ij1's one statement means.
        """
        width = self.width()
        if width > roi_manager.PACKED_WIDTH_LIMIT:               # :154
            trim = roi_manager.PACKED_WIDTH_TRIM
            self.list.setMinimumWidth(max(self.list.minimumWidth() - trim, 0))
            self.resize(width - trim, self.height())             # :155

    def _center(self):
        """`:157-161` — `Prefs.getLocation(LOC_KEY)`, else `GUI.centerOnImageJScreen(this)`.

        This port always takes the else-arm — `line_width_adjuster`'s reading exactly, and
        `ij1/roi_manager.LOC_KEY` carries the evidence that the key really is in the team's
        `IJ_Prefs.txt`. The reason used to be that `ij1/prefs.py` had no location family;
        [#657](https://github.com/aseeber/PyFiji/issues/657) built one, and what is absent
        now is this window's own call, on ADR 0022's clause that each geometry key arrives
        with the window that writes it.

        **This is the one of the four whose key the team's file really holds**, so it is
        the one where the two arms would differ on a real launch — `.manager.loc` is in
        `ij-prefs-fixture.txt` and `.line.loc`, `.b&c.loc`'s sibling and `.threshold.loc`
        are a different story at each site. Worth the line now that the else-arm is a
        choice rather than the only reachable one.

        `GUI.centerOnImageJScreen(win)` is `center(win, IJ.getInstance())` (`GUI.java:38-40`),
        i.e. `gui.center` against the screen the **main window** is on; `_imagej_screen` is
        shared with `ui/generic_dialog.place` rather than copied.
        """
        screen = _imagej_screen()
        if screen is None:
            return
        area = screen.availableGeometry()
        loc = gui.center((self.frameGeometry().width(), self.frameGeometry().height()),
                         (area.x(), area.y(), area.width(), area.height()))
        if loc is not None:
            self.move(*loc)

    # -- the model's half of the seam -------------------------------------
    def update_display(self):
        """Take the model's three pieces of widget state into the widgets.

        Called by `RoiManager._display`, which every mutating method of the model ends on;
        see the module docstring on why the direction is that way round and why `_updating`
        has to exist.

        The list is rebuilt rather than diffed. ij1's `DefaultListModel` is the widget's own
        storage, so an `addElement` *is* the update and there is no diff to make; rebuilding
        is the cheapest thing that cannot drift, and the list this window shows is bounded by
        what a user has clicked *Add* on.
        """
        if self._updating:
            return
        self._updating = True
        try:
            labels = list(self.manager.list_model)
            if labels != [self.list.item(i).text() for i in range(self.list.count())]:
                self.list.clear()
                self.list.addItems(labels)
            selected = set(self.manager.selected)
            for i in range(self.list.count()):
                self.list.item(i).setSelected(i in selected)
            self.show_all_checkbox.setChecked(self.manager.show_all_state)
            self.labels_checkbox.setChecked(self.manager.labels_state)
        finally:
            self._updating = False

    # -- the input paths, :210-293, :301-340, :2705-2709 and :2838-2880 ---
    def _action_performed(self, label):
        """`actionPerformed(ActionEvent)`'s near end — `e.getActionCommand()` is the label.

        `More »` is the one arm that does not reach the model: `:243-246` reads the panel's
        and the button's locations and shows the popup there, which is a widget placement and
        is therefore here. Every other label goes next door.

        **The `NotTranscribed` catch is load-bearing and is a third caller of
        `executer.report_shortfall`.** Twenty-nine of this window's thirty-one widgets
        refuse, and a `NotTranscribed` raised inside a Qt slot is *printed to stderr and
        swallowed* — the silent row ADR 0018 §3 refuses to have, arriving through a door
        with no `Executer` in it. `ui/main_window._popup_action_performed` is the second
        caller and is here for exactly the same reason, which is #72's finding: a refusal
        reached by a path that is not a menu click still owes the user PyFiji's two
        sentences.
        """
        if label == roi_manager.BUTTON_LABELS[-1]:               # :243
            if self.more_button is not None:
                # `:244-245` — the popup opens at the panel's x and the button's y.
                corner = self.more_button.mapToGlobal(
                    self.more_button.rect().topLeft())
                self.popup.popup(corner)                         # :246
            return
        try:
            self.manager.action_performed(label)
        except NotTranscribed as e:
            executer.report_shortfall(label, e)

    def _mouse_pressed(self, position):
        """mousePressed(MouseEvent), RoiManager.java:2705-2709.

            if (e.isPopupTrigger() || e.isMetaDown())
                pm.show(e.getComponent(), x, y);

        `isMetaDown()` is the macOS right-click and ADR 0001 pins the target at Windows, so
        the live test is the popup trigger — which is what Qt's `CustomContextMenu` policy
        already is. The other three `MouseListener` methods ij1 declares are empty except
        `mouseClicked:2863-2873`, which runs a user's *ROI Manager Action* macro on a
        double-click and is named absent in `ij1/roi_manager.py`'s popup table.
        """
        self.popup.popup(self.mapToGlobal(position))             # :2707

    def _show_all_toggled(self, state):
        """The *Show All* half of `itemStateChanged`, RoiManager.java:303-316."""
        if self._updating:
            return
        self.manager.item_state_changed("show all", state)

    def _labels_toggled(self, state):
        """The *Labels* half of `itemStateChanged`, RoiManager.java:317-338."""
        if self._updating:
            return
        self.manager.item_state_changed("labels", state)

    def eventFilter(self, obj, event):
        """Delete selected ROIs on `Delete`/`Backspace` when the list has focus."""
        if (obj is self.list
                and event.type() == QEvent.KeyPress
                and event.key() in (Qt.Key_Delete, Qt.Key_Backspace)
                and not (event.modifiers()
                         & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier))):
            if self.list.count() > 0 and bool(self.list.selectedItems()):
                self._action_performed("Delete")
            return True
        return super().eventFilter(obj, event)

    def _value_changed(self):
        """`valueChanged(ListSelectionEvent)`'s near end, RoiManager.java:2838-2880.

        `getValueIsAdjusting()` (`:2839`) has no counterpart: Qt emits
        `itemSelectionChanged` once per settled selection where Swing emits twice per drag.
        """
        if self._updating:
            return
        selected = [self.list.row(item) for item in self.list.selectedItems()]
        self.manager.value_changed(selected)
        if len(selected) > 1:
            IJ.show_status(f"{len(selected)}/{self.list.count()} ROIs selected")

    # -- the two `PlugInFrame` overrides, :2660-2683 and :2884-2892 -------
    def close(self):
        """close(), RoiManager.java:2660-2683 — `super.close()` and then the model's five.

        The order is ij1's: the frame goes first (`:2661`), so `instance = null` at `:2662`
        happens with the window already out of `WindowManager`. `ui/line_width_adjuster.
        LineWidthAdjusterWindow.close` is the same two lines for the same reason.
        """
        super().close()                                          # :2661
        self.manager.close()                                     # :2662-2682

    def window_activated(self):
        """windowActivated(WindowEvent), RoiManager.java:2884-2892.

        `super.windowActivated(e)` (`:2885`) then the model's, which drops the *Show All*
        overlay when a different image has come forward. The reason
        `ui/plug_in_frame.PlugInFrame.window_activated` is a method and not the Qt handler is
        this override and `LineWidthAdjusterWindow`'s.
        """
        super().window_activated()                               # :2885
        self.manager.window_activated()                          # :2886-2892
        self.update_display()
