"""The Qt half of `GenericDialog`: the widgets, and the hop that makes it modal.

`ij1/generic_dialog.py` computed every coordinate. This module puts a widget at each
one and supplies the one thing the transcription asked for — a text measurer — so the
seam between them is a function of one argument. Nothing here decides geometry.


THE MODALITY, WHICH IS THE PART ADR 0009 LEFT OPEN
==================================================

ADR 0009 closed with this as its sharpest unanswered question: *"`GenericDialog`'s
modality from a worker thread, which is milestone 2's and is where the AWT-to-Qt
difference will be sharpest."* ij1 gets it free. `Dialog.setVisible(true)` on a modal
AWT dialog starts a **nested event pump** on the calling thread and returns when the
dialog is disposed, so `ZProjector.run2` can read `gd.getNextNumber()` on the line
after `gd.showDialog()` and it just works — on whichever thread the command is
running. Qt does not work that way: a widget may only be touched from the GUI thread.

**One mechanism covers both of ADR 0009's entry points, and it is the Marshal's
`AutoConnection` that makes it one and not two.** `show_dialog` emits and then waits
on a `threading.Event`:

  * From a **worker** (`executer.do_command`, every menu click) the emit is
    cross-thread, so Qt queues it and returns at once; the worker blocks on the
    Event while the GUI thread builds the dialog and runs `exec()`. The GUI stays
    live, and `exec()` is application-modal, so the user cannot start a second
    command meanwhile — which is what AWT's modal dialog also prevents.
  * From the **GUI thread** (`executer.run`, what `IJ.run` and the test suite use)
    the emit is same-thread, so Qt delivers it **directly**: `exec()` opens its
    nested loop *inside* the emit, and by the time `wait()` is reached the Event is
    already set. That is AWT's nested pump exactly, and it is why there is no second
    code path and no deadlock.

That is measured rather than reasoned: the probe emitted from both threads and
recorded the ordering — `exec()` returned *before* the emit did on the GUI thread, and
after it on the worker. Forcing `QueuedConnection` would break the synchronous case,
which is the same reason `command_thread.py` gives for leaving every other seam on
`AutoConnection`.


WHAT MATCHES AND WHAT DOES NOT
==============================

**The boxes match exactly** — every component's x, y, width and height is Fiji's own,
asserted against `docs/wayfinder/stackwin-widgets.tsv`. What is *not* matched, and
cannot be from the evidence available: where the glyphs sit inside those boxes, and
the borders. These are AWT components with **native Win32 peers**, so
`zprojection-dialog-fiji-262x187.png` is a review asset for eyes rather than a diff
target — a `QLineEdit`'s frame is Qt's, an AWT `TextField`'s is Windows' 3D sunken
edge, and no reference here can settle the difference. Said plainly because
`CONTEXT.md`'s twentieth caution is about claims that outrun their evidence, and
"the dialog matches Fiji" would be one.

**The background is deliberately not set.** The measured value is
`java.awt.SystemColor[i=17]` — `SystemColor.control`, Windows' own — and
`GenericDialog` only *assigns* it under `Prefs.blackCanvas`, which this team does not
set (`stackwin-geometry.tsv`). So AWT is inheriting the platform colour, and a Qt
dialog inherits the same palette entry. Forcing a literal RGB here would replace a
platform value that tracks the user's theme with one that does not.

NOT TRANSCRIBED: `GUI.centerOnImageJScreen` (`GenericDialog.java:1566`) — the
measured position is `1149,301`, whose x is exactly `(2560-262)//2` on the monitor at
the desktop origin but whose y is not the screen centre, so the *rule* is unmeasured
and Qt's parent-centring stands in with the divergence named rather than a guessed
formula dressed as a transcription. Also absent: resizability's consequence — the real
dialog is resizable and `GridBagLayout` would re-centre the grid, which nothing
measured shows.
"""
from __future__ import annotations

import threading

from PySide6.QtCore import Qt
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import (QComboBox, QDialog, QLabel, QLineEdit,
                               QPushButton, QWidget)

from pyfiji.ij1 import generic_dialog
from pyfiji.ij1.ij import IJ
from pyfiji.ui.command_thread import marshal
from pyfiji.ui.fonts import ij_font

#: `GenericDialog` takes the ImageJ frame's font rather than choosing one
#: (`GenericDialog.java:107-108`), and ADR 0001 pins `gui.scale` at 1.0, so the frame
#: font is the only size reachable: `Dialog 12`, which
#: `docs/wayfinder/font-faces.md:143` resolves to **Arial at 12 px**.
DIALOG_FONT_SIZE = 12


def measurer(font=None):
    """The `measure(text) -> px` callable `ij1/generic_dialog.py` lays out against.

    `QFontMetrics.horizontalAdvance` is the right source because Qt's advances **are**
    GDI's at this size — twelve of twelve sample strings exact, measured — and GDI's
    are what the AWT peers size themselves from. That equality is not general: at
    10 px Java2D and GDI disagree by a pixel on three of four strings, which is why
    `ui/fonts.hinting_for` exists and why this is pinned to one size.
    """
    fm = QFontMetrics(font or ij_font(DIALOG_FONT_SIZE))
    return fm.horizontalAdvance


class Ij1Dialog(QDialog):
    """A `GenericDialog` on screen, at the geometry the transcription computed.

    **No layout manager.** Every widget is placed with `setGeometry` from a
    `generic_dialog.Cell`, because the point of forcing the measured geometry is that
    Qt's own sizing does not reach it — a `QLabel` asked to size itself would not
    produce 71×23.
    """

    def __init__(self, gd, parent=None):
        super().__init__(parent)
        self.gd = gd
        self.setWindowTitle(gd.title)
        self.setFont(ij_font(DIALOG_FONT_SIZE))
        self.setModal(True)                     # `super(parent, title, true)`, :106
        self._widgets = {}                      # id(cell) -> widget
        for cell in gd.cells:
            self._build(cell, self)
        w, h = gd.client_size
        self.setFixedSize(w, h)
        self._ok.setDefault(True)

    def _build(self, cell, parent):
        w = self._widget_for(cell, parent)
        if w is None:
            return
        # `screen_h`, not `h`: the Choice's peer reports 21 and occupies 22, and this
        # is the number that covers the screen. `ij1/generic_dialog.py` keeps both.
        w.setGeometry(cell.x, cell.y, cell.w, cell.screen_h)
        w.setFont(ij_font(DIALOG_FONT_SIZE))
        self._widgets[id(cell)] = w
        for child in cell.children:
            self._build(child, w)

    def _widget_for(self, cell, parent):
        if cell.kind == "Label":
            lab = QLabel(cell.text, parent)
            # `anchor=EAST` positioned the box; inside it an AWT Label is LEFT-aligned
            # by default (`java.awt.Label.LEFT`) and ij1 never calls setAlignment.
            lab.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            return lab
        if cell.kind == "TextField":
            return QLineEdit(cell.text, parent)
        if cell.kind == "Choice":
            box = QComboBox(parent)
            box.addItems(cell.items)
            box.setCurrentIndex(cell.selected)
            return box
        if cell.kind == "Panel":
            return QWidget(parent)
        if cell.kind == "Button":
            b = QPushButton(cell.text, parent)
            if cell.text == generic_dialog.OK_LABEL:
                b.clicked.connect(self._ok_clicked)
                self._ok = b
            else:
                b.clicked.connect(self._cancel_clicked)
            return b
        return None

    # -- actionPerformed, GenericDialog.java:1702-1723 ----------------------
    def _ok_clicked(self):
        self.gd.was_oked = True
        self.gd.was_canceled = False
        self._read_back()
        self.accept()

    def _cancel_clicked(self):
        self.gd.was_canceled = True
        self.gd.was_oked = False
        self.reject()

    def _read_back(self):
        """Put what the user typed back on the cells, which is what `getNext*` reads.

        ij1 has no equivalent because its `getNextNumber` reads `tf.getText()` from
        the live `TextField`. The cells *are* PyFiji's field objects, so copying the
        widget's state onto them at dismissal is the same read one step earlier — and
        it has to happen before `accept()`, because the widgets are destroyed with
        the dialog and the command reads its values afterwards.
        """
        for cell in self.gd.cells:
            w = self._widgets.get(id(cell))
            if cell.kind == "TextField":
                cell.text = w.text()
            elif cell.kind == "Choice":
                cell.selected = w.currentIndex()

    def keyPressEvent(self, e):
        """keyPressed, GenericDialog.java:1758-1794 — the three keys ij1 binds.

        Qt already maps Escape to `reject()` and gives the default button Return, so
        what is added here is (a) ij1's `IJ.resetEscape()` on Escape (`:1787`), which
        matters because a command polling the escape flag afterwards must not see one
        left over from dismissing a dialog, (b) the `wasCanceled`/`wasOKed` bookkeeping,
        and (c) **Ctrl+W**, which Qt does not bind (`:1790-1793`).
        """
        if e.key() == Qt.Key_Escape:                                # :1786
            self._cancel_clicked()
            IJ.reset_escape()                                       # :1789
            return
        if e.key() == Qt.Key_W and e.modifiers() & Qt.ControlModifier:
            self._cancel_clicked()                                  # :1790-1793
            return
        if e.key() in (Qt.Key_Return, Qt.Key_Enter):                # :1781-1785
            self._ok_clicked()
            return
        super().keyPressEvent(e)

    def closeEvent(self, e):
        """The window's own close button. `windowClosing` disposes without OK-ing
        (`GenericDialog.java:1900-1902`), so it is a cancel."""
        self.gd.was_canceled = True
        self.gd.was_oked = False
        super().closeEvent(e)


#: Set by `install`; the window a dialog is centred on. See the docstring on why
#: this stands in for `GUI.centerOnImageJScreen` rather than reproducing it.
_parent = None


def install(main_window=None):
    """Point `ij1/generic_dialog.show_listener` at this module.

    Called once, by the main window, alongside `Marshal.install_ij`. A test that
    wants no dialog on screen simply never calls it, and `show_dialog` then says so
    by name instead of failing inside Qt.
    """
    global _parent
    _parent = main_window
    generic_dialog.show_listener = _show
    # The measurer, which #37 left to callers and no *command* is one: `layout` runs
    # inside `show_dialog`, so a dialog a command built had nothing to measure with
    # until this line. A factory, so each `layout` gets its own `QFontMetrics` —
    # `layout` runs on the command's thread and Qt's metrics are reentrant per
    # instance, not shared.
    generic_dialog.measurer = measurer
    marshal().dialog.connect(_open)


def _show(gd):
    """`Dialog.setVisible(true)`'s contract, over the Marshal. Blocks until dismissed.

    The `Event` is the whole mechanism; see the module docstring for why one emit
    serves both of ADR 0009's entry points. Not a timeout: a modal dialog waits for a
    person, and a wait that gave up would return a half-answered dialog to a command
    that is about to read it.
    """
    box = {"done": threading.Event()}
    marshal().dialog.emit((gd, box))
    box["done"].wait()


def run_modal(dlg):
    """`Dialog.setVisible(true)` — Qt's nested event loop, and the only line that
    puts a window on screen.

    Factored out of `_open` for one reason: **the test suite must not show
    windows** (`tests/conftest.py`). `exec()` shows one and then waits for a person,
    so a test that reached it would hang rather than fail — `CONTEXT.md` has met that
    twice now, and both times the durable fix was upstream in the tests rather than a
    timeout in the runner. With the modal run behind a name, a test substitutes it and
    exercises the *whole* hop — the emit, the `Event`, the widget build, the read-back
    — with nothing displayed.
    """
    return dlg.exec()


def _open(payload):
    """The GUI-thread end. Always sets the Event, however the dialog ends.

    The `finally` is load-bearing rather than hygiene: a throw while building the
    dialog would otherwise leave the command thread parked on `wait()` for the rest
    of the session, with no window on screen to explain why — indistinguishable from
    a command that is merely slow, which is the worst outcome available. Cancelling on
    the way out is what `Executer.run`'s handler would have done had the exception
    reached it.
    """
    gd, box = payload
    try:
        run_modal(Ij1Dialog(gd, _parent))
    except Exception:
        gd.was_canceled = True
        gd.was_oked = False
        raise
    finally:
        box["done"].set()
