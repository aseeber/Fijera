"""SCAFFOLDING — the Paste Control window, Qt over `ij1/paste_controller.py`.

Scaffolding rather than measured, and `ui/line_width_adjuster.py`'s distinction applies word
for word: everything that decides *content* is transcribed and lives next door — the fourteen
items, the `Blitter` constant each one selects, which item the window opens on, what a
selection does to `ij.gui.Roi`'s static. What is here is Qt assembling those into a window,
and **the window's own pixels have no reference.** ij1's is an AWT `Frame` holding a
`Label` and a `Choice` in a `FlowLayout` (`PasteController.java:25-45`) and `pack()`ed, and
nothing has captured what that comes out as at scale 1.0 on Windows — the same standing gap
[#201](https://github.com/aseeber/PyFiji/issues/201) is the shape of and
[#406](https://github.com/aseeber/PyFiji/issues/406) declined to close.

So `HGAP` and `VGAP` below are transcribed constants that nothing yet grades, and they are
constants rather than literals for the reason #406 gave: when somebody does drive this window
and capture it, those two numbers are what the capture will be compared against, and a
measurement that has to start by finding them inside a layout call is one nobody takes.

THIS IS THE SECOND `PlugInFrame` ROW AND THE FIRST ONE WITH NO WORKER THREAD
===========================================================================
`ui/line_width_adjuster.py` spends half its length on `LineWidthAdjuster`'s `Runnable` loop,
because a slider dragged across 300 values would otherwise run 300 `updateWideLine`s on the
event thread. `PasteController` implements `ItemListener` and nothing else (`:10`): a
`Choice` emits one event per selection, the handler is an integer assignment, and there is
nothing to move off the event thread. So the two rows that run on this frame are also the two
ends of what a `PlugInFrame` subclass can cost, which is worth having in the tree — the
mechanism is not *a window plus a thread*, it is a window.

WHAT A `QComboBox` DOES THAT A `java.awt.Choice` DOES NOT, AND THE ORDER THAT COVERS IT
=======================================================================================
`Choice.select(String)` **does not fire an `ItemEvent`** — AWT delivers one only for a user
action — where `QComboBox.setCurrentIndex` emits `currentIndexChanged` unconditionally. ij1
selects at `:43` and adds its listener at `:44`, so the two lines are in the one order that
makes the difference invisible, and this file keeps that order rather than blocking signals:
the seed happens before `connect`, so nothing is emitted into a handler that does not exist
yet. Had ij1 written those two lines the other way round, a `blockSignals` would have been
the honest transcription and is what this comment exists to rule out.
"""
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel

from pyfiji.ij1 import gui, imagej, paste_controller
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui.fonts import ij_font
from pyfiji.ui.generic_dialog import _imagej_screen
from pyfiji.ui.plug_in_frame import PlugInFrame

#: `:25`'s `new FlowLayout(FlowLayout.CENTER, 2, 5)` — the horizontal and vertical gaps, in
#: pixels. A `FlowLayout`'s hgap is applied **outside the row as well as between its cells**
#: (`java.awt.FlowLayout.layoutContainer`), which is why the left margin of this window is 2
#: and not 0, and why the string in `paste_controller.TRANSFER_MODE_LABEL` has to carry its
#: own leading space to look like ij1's.
HGAP = 2
VGAP = 5


class PasteControllerWindow(PlugInFrame):
    """`Edit ▸ Paste Control...`, and the second window built on
    `ui/plug_in_frame.PlugInFrame`.

    ij1's layout, west to east (`:27-45`): the ` Transfer Mode:` label and a fourteen-item
    `Choice`. `PasteController.java:16-53` is the constructor this is the second half of —
    `ij1/paste_controller.PasteController.run` is the first half and the door a click opens.
    """

    def __init__(self, parent=None):
        super().__init__(paste_controller.WINDOW_TITLE, parent)      # :17

        WindowManager.add_window(self)                     # :22
        # `:23`'s `instance = this` is `ij1/paste_controller.run`'s assignment of what this
        # constructor returns; see that module on why the static is stored there.
        IJ.register(paste_controller.PasteController)      # :24

        self.label = QLabel(paste_controller.TRANSFER_MODE_LABEL, self)   # :27
        self.label.setFont(ij_font(imagej.UI_FONT_SIZE))

        self.mode = QComboBox(self)                        # :28
        for item, _constant in paste_controller.TRANSFER_MODES:       # :29-42
            self.mode.addItem(item)
        self.mode.setFont(ij_font(imagej.UI_FONT_SIZE))
        # `:43`, `pasteMode.select("Copy")` — **by string**, which is what `findText` is here
        # and not `setCurrentIndex(0)`: ij1 names the item, so a reordering of `:29-42` would
        # move ij1's selection and would move this one with it.
        self.mode.setCurrentIndex(self.mode.findText(paste_controller.INITIAL_ITEM))
        # `:44` — after the seed, which is the module docstring's one ordering argument.
        self.mode.currentIndexChanged.connect(self._item_state_changed)

        row = QHBoxLayout(self)                            # :25
        # `FlowLayout(CENTER, hgap, vgap)`: the gap is applied around the row as well as
        # between its two cells, so the contents margins and the spacing are the same number.
        row.setContentsMargins(HGAP, VGAP, HGAP, VGAP)
        row.setSpacing(HGAP)
        row.addStretch(1)                                  # FlowLayout.CENTER
        row.addWidget(self.label)                          # :27
        row.addWidget(self.mode)                           # :45
        row.addStretch(1)

        paste_controller.reset_paste_mode()                # :46

        # `:48`'s `GUI.scale(this)` is declined — `Prefs.getGuiScale()` is 1 on the team's
        # install, which `ij1/gui.py` rules for the whole port.
        self.adjustSize()                                  # :49, pack()
        self._center()                                     # :50
        self.setFixedSize(self.size())                     # :51, setResizable(false)
        # `:52`'s `show()` is `ui/main_window._build_plug_in_frame`, for the reason that file
        # gives: the suite builds these windows and never paints on anybody's desktop.

    def _center(self):
        """`GUI.centerOnImageJScreen(this)`, PasteController.java:50.

        `GUI.centerOnImageJScreen(win)` is `center(win, IJ.getInstance())` (`GUI.java:38-40`),
        i.e. `gui.center` against the screen the **main window** is on. Identical to
        `ui/line_width_adjuster.LineWidthAdjusterWindow._center` and identical for its reason;
        `_imagej_screen` is shared with `ui/generic_dialog.place` rather than copied.

        **This class reads no saved location first**, where `LineWidthAdjuster.java:73-76`
        does — it declares no `LOC_KEY` at all — so the else-arm that port always takes is the
        only arm ij1 has here. One fewer named absence than the row next door, and the reason
        is in `ij1/paste_controller.py`.
        """
        screen = _imagej_screen()
        if screen is None:
            return
        area = screen.availableGeometry()
        loc = gui.center((self.frameGeometry().width(), self.frameGeometry().height()),
                         (area.x(), area.y(), area.width(), area.height()))
        if loc is not None:
            self.move(*loc)

    def _item_state_changed(self, index):
        """`itemStateChanged(ItemEvent)`, PasteController.java:55-78 — the whole handler is
        `ij1/paste_controller.item_state_changed` and what is here is `getSelectedIndex`.

        ij1 reads the index off the widget as its first statement (`:56`); Qt hands it to the
        slot, so the read is the parameter. Nothing comes back into a widget — unlike
        `ui/line_width_adjuster._item_state_changed`, which has to write the checkbox's state
        back — because this handler's only effect is on `ij.gui.Roi`'s static, so there is no
        re-entry to guard against.
        """
        paste_controller.item_state_changed(index)

    def close(self):
        """`close()`, PasteController.java:80-83 — ij1's own two statements.

        `super.close()` first (`:81`) — hide plus `WindowManager.removeWindow` — then
        `ij1/paste_controller.closed`, which is `:82`'s `instance = null` and the one statement
        that outlives the window. There is no third: no preference to save, no worker to wake
        and no `Recorder` bracket, which is what `ui/line_width_adjuster.close` has and this
        does not.
        """
        super().close()                                    # :81
        paste_controller.closed()                          # :82
