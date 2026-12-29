"""SCAFFOLDING — `ij.gui.YesNoCancelDialog` on screen, the host for `ij1/yes_no_cancel_dialog.py`.

`ui/generic_dialog.py`'s arrangement with one layer removed. The transcription builds the
object and calls `show_listener`; this module emits on the `Marshal`, waits on a
`threading.Event`, and the GUI thread builds a `QDialog` and runs it modally. One emit
serves both of ADR 0009's entry points for the reason that module gives: from a worker the
emit is queued and from the GUI thread Qt delivers it directly.

**WHAT IS TRANSCRIBED HERE AND WHAT IS QT'S.** `ui/generic_dialog.py` places every widget
with `setGeometry` from a cell the transcription measured, because `GenericDialog`'s
geometry has an oracle: `docs/wayfinder/awt-peer-metrics.tsv` is a sweep of the Win32
peers' own `getPreferredSize`, driven through a running JVM. **This class has no such
reference** — no ticket has ever measured a `YesNoCancelDialog` on this desktop, and
`docs/wayfinder/command-effects.tsv:10` records its class and title and nothing about its
size. So the child sizes are Qt's, and what is transcribed is the **layout ij1 declares**:

    setLayout(new BorderLayout());                              // :23
    panel.setLayout(new FlowLayout(FlowLayout.LEFT, 10, 10));   // :25   north
    panel.setLayout(new FlowLayout(FlowLayout.RIGHT, 15, 8));   // :32   south

A `FlowLayout`'s gap is at both ends as well as between, which `ij1/generic_dialog
.panel_size` states and which a reading of *"gap between items"* gets wrong by two gaps —
so the hgap is Qt's spacing **and** its left and right content margins, and the vgap is the
top and bottom ones. That is the same reduction `panel_size` makes and it is why the two
numbers appear twice each below.

Inventing peer sizes to reach a pixel-exact frame would be writing down numbers no
measurement in this tree supports; the `create()`/`frameGeometry()` read in
`generic_dialog.center_on_imagej_screen` feeds `GUI.center` whatever frame Qt actually
produced, which is the ruling `place`'s docstring already took for the dialog that *does*
have a reference.

**THE THREE ANSWERS COME BACK ON THE OBJECT, NOT AS A RETURN VALUE.** `exec()`'s int is
discarded: ij1's caller reads `d.cancelPressed()` and `d.yesPressed()` off the dialog after
`show()` returns, and the whole point of the two booleans is that they survive the window.

[#620](https://github.com/aseeber/PyFiji/issues/620).
"""
from __future__ import annotations

import threading

import shiboken6
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from pyfiji.ij1 import yes_no_cancel_dialog
from pyfiji.ui.command_thread import marshal
from pyfiji.ui.fonts import ij_font
from pyfiji.ui.generic_dialog import center_on_imagej_screen

#: `:25` — `new FlowLayout(FlowLayout.LEFT, 10, 10)`, the north panel's gaps.
MESSAGE_HGAP = 10
MESSAGE_VGAP = 10

#: `:32` — `new FlowLayout(FlowLayout.RIGHT, 15, 8)`, the south panel's, and they are
#: **not** the north panel's: ij1 declares two `FlowLayout`s with different numbers in
#: seven lines of each other, which is the one thing about this dialog's geometry that is
#: a statement rather than a peer's opinion.
BUTTON_HGAP = 15
BUTTON_VGAP = 8

#: Qt's key enum to `java.awt.event.KeyEvent`'s codes, for the seven keys the
#: transcription tests. Two Qt keys map to `VK_ENTER` because Qt distinguishes the main
#: Return from the keypad Enter and AWT does not — `KeyEvent.VK_ENTER` is both.
_KEY_CODES = {
    Qt.Key_Return: yes_no_cancel_dialog.VK_ENTER,
    Qt.Key_Enter: yes_no_cancel_dialog.VK_ENTER,
    Qt.Key_Escape: yes_no_cancel_dialog.VK_ESCAPE,
    Qt.Key_C: yes_no_cancel_dialog.VK_C,
    Qt.Key_D: yes_no_cancel_dialog.VK_D,
    Qt.Key_N: yes_no_cancel_dialog.VK_N,
    Qt.Key_S: yes_no_cancel_dialog.VK_S,
    Qt.Key_Y: yes_no_cancel_dialog.VK_Y,
}


class Ij1YesNoCancelDialog(QDialog):
    """The three-button box, laid out as `YesNoCancelDialog.java:23-59` declares it.

    **The key handling goes to the transcription and never to `QDialog`.** Qt's own
    `keyPressEvent` maps Escape to `reject()` and Return to the default button, which are
    two answers this class does not have — `:93-102`'s Enter reads *which button has the
    focus* and its fall-through is Yes, where Qt's default-button rule would always give
    the same answer. So every key this dialog knows is consumed here, and the ones it does
    not know fall through to Qt, which is AWT's arrangement: `keyPressed` is installed on
    the three buttons (`:45-47`) and an unhandled key reaches the peer.
    """

    def __init__(self, d, parent=None):
        super().__init__(parent)
        self.d = d
        self.setWindowTitle(d.title)                         # :18, the Dialog super call

        # `:18`'s third argument, `true` — modal, and this class has no `:17` the way
        # `NonBlockingGenericDialog` does, so there is no arm where it is not.
        self.setModal(True)
        self._buttons = {}

        outer = QVBoxLayout(self)                            # :23, BorderLayout
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # `:24-29` — the North panel, `FlowLayout.LEFT` with 10/10.
        north = QWidget(self)
        message_row = QHBoxLayout(north)
        message_row.setContentsMargins(MESSAGE_HGAP, MESSAGE_VGAP,
                                       MESSAGE_HGAP, MESSAGE_VGAP)
        message_row.setSpacing(MESSAGE_HGAP)
        # `:26-28` — the `MultiLineLabel`, whose lines the transcription split. Rejoined
        # with newlines because a `QLabel` wraps on them and an AWT `MultiLineLabel` draws
        # one `drawString` per line; the two agree for every message in ij1.
        label = QLabel("\n".join(d.message.lines), north)
        label.setFont(ij_font(d.message_font[1]))            # :27
        label.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        message_row.addWidget(label)
        message_row.addStretch(1)
        outer.addWidget(north)

        # `:31-32,59` — the South panel, `FlowLayout.RIGHT` with 15/8.
        south = QWidget(self)
        button_row = QHBoxLayout(south)
        button_row.setContentsMargins(BUTTON_HGAP, BUTTON_VGAP,
                                      BUTTON_HGAP, BUTTON_VGAP)
        button_row.setSpacing(BUTTON_HGAP)
        button_row.addStretch(1)                             # FlowLayout.RIGHT
        labels = {"yes": d.yes_label, "no": d.no_label, "cancel": d.cancel_label}
        for role in d.button_order:                          # :48-56
            button = QPushButton(labels[role], south)
            # `:42-44` — `addActionListener(this)` on each of the three. The role goes
            # with the connection because `actionPerformed` tests `e.getSource()`.
            button.clicked.connect(lambda _checked=False, r=role: d.action_performed(r))
            # Qt's auto-default would make Return press whichever button it picked; ij1's
            # Enter arm reads the focus instead (`:93-102`), so both are cleared.
            button.setAutoDefault(False)
            button.setDefault(False)
            button_row.addWidget(button)
            self._buttons[role] = button
        outer.addWidget(south)

        if not d.resizable:                                  # :57-58, Macintosh only
            self.setFixedSize(self.sizeHint())

    def showEvent(self, e):
        """`:63`'s `requestFocusInWindow` and `:124-127`'s first-paint `requestFocus`.

        Both ask for the same thing and ij1 asks twice because the first can fail on a
        window that is not showing yet. Asking here is asking once, at the point the
        second call is made — the dialog is showing — which is why `firstPaint` is a named
        absence in the transcription rather than a field with one writer.
        """
        super().showEvent(e)
        self._buttons[self.d.focus_owner].setFocus()

    def keyPressEvent(self, e):
        """`keyPressed:90-113`, with Qt's own Escape and Return handling kept out.

        A key the transcription knows is consumed whether or not its arm did anything,
        because in AWT the button's listener runs and the peer still has the event: what
        must not happen is Qt *also* rejecting the dialog on Escape, which would be a
        fourth way out that ij1 has not got.
        """
        code = _KEY_CODES.get(e.key())
        if code is None:
            super().keyPressEvent(e)
            return
        self.d.key_pressed(code)
        e.accept()

    def keyReleaseEvent(self, e):
        """`keyReleased:115-118` — `IJ.setKeyUp(keyCode)`, which this port has not got.

        Subscribed anyway: the transcription carries the method as a whole-body named
        absence and a host that never called it would make that absence unobservable.
        """
        code = _KEY_CODES.get(e.key())
        if code is not None:
            self.d.key_released(code)
        super().keyReleaseEvent(e)

    def closeEvent(self, e):
        """`windowClosing:130-133` — the title bar's X is Cancel.

        Guarded on `disposed` because `close_dialog` reaches `accept()`, which fires this
        too: without the guard a Yes would be overwritten by a Cancel on the way out.
        """
        if not self.d.disposed:
            self.d.window_closing()
        super().closeEvent(e)


#: Set by `install`; the main window. `ui/generic_dialog._parent`'s two jobs, and here it
#: has only the first — the Qt parent, so the box stacks above the application. The
#: screen is read by `generic_dialog.center_on_imagej_screen`, which has its own.
_parent = None

#: The `Marshal` `install` last put `_open` on, or `None`. The *object* and not a boolean,
#: because the suite replaces the singleton between tests: a flag would say *connected*
#: about a signal that no longer exists and the disconnect would warn on stderr. Read by
#: `install` alone — see its docstring for what a second connection to the **same** one
#: does.
_connected_to = None


def install(main_window=None):
    """Point `ij1/yes_no_cancel_dialog.show_listener` at this module.

    Called once, by the main window, beside `ui/generic_dialog.install`. A test that wants
    no window on screen never calls it, and the transcription's constructor then says so
    by name — which for this class is the only possible answer, because it has neither a
    macro arm nor an `ij==null` arm to fall back on.

    **The disconnect is not hygiene and this seam is where it had to be learned.** The
    `Marshal` is process-wide and `connect` *appends*, so a second `install` — a second
    `MainWindow` in one process, which is a test session and not a user's desktop — leaves
    two `_open` slots on one signal, and one emit then builds **two** dialogs and runs both
    modally. `ui/image_window.close` already disconnects for the mirror-image reason (Qt
    keeps a closed widget's connections alive), and this is the same fact arriving from the
    other end: a bus with one signal per *kind* of payload cannot also be a bus with one
    subscriber per window unless somebody says which.

    Measured rather than reasoned: `tests/test_yes_no_cancel_dialog.py`'s host test asserts
    that **one** box is built per constructor, and it fails with `2 == 1` the moment any
    earlier test in the same process has built a `MainWindow`. `ui/generic_dialog.install`
    has the same shape and no guard; it is left alone here because changing it is a sweep
    over every seam the `Marshal` carries and this ticket is not that sweep — stated so the
    difference reads as a declared debt rather than an inconsistency.
    """
    global _parent, _connected_to
    _parent = main_window
    yes_no_cancel_dialog.show_listener = _show
    # Recorded rather than attempted — PySide answers a disconnect of something never
    # connected with a `RuntimeWarning` on stderr and a `False` return, so the
    # exception-shaped version warns on every first install instead of raising.
    bus = marshal()
    if _connected_to is bus:
        bus.yes_no_cancel.disconnect(_open)
    bus.yes_no_cancel.connect(_open)
    _connected_to = bus


def _show(d):
    """`show()` at `YesNoCancelDialog.java:65` — blocks until the box is dismissed.

    `ui/generic_dialog._show`'s body, and the `Event` is not a timeout for the same
    reason: a modal dialog waits for a person, and a wait that gave up would hand the
    caller an object whose two booleans are both still false — which is the **No** answer,
    the one arm that discards an edited image.
    """
    box = {"done": threading.Event()}
    marshal().yes_no_cancel.emit((d, box))
    box["done"].wait()


def run_modal(dlg):
    """`exec()`, behind a name so the suite can substitute it.

    `ui/generic_dialog.run_modal`'s contract exactly: the test suite must not show
    windows, so a test that reached `exec()` would hang rather than fail. With the modal
    run behind a name a test exercises the whole hop — the emit, the `Event`, the widget
    build, the key handling — with nothing displayed.
    """
    return dlg.exec()


def _open(payload):
    """The GUI-thread end. Always sets the Event, however the dialog ends.

    The `finally`-shaped `except` is load-bearing rather than hygiene, for
    `ui/generic_dialog._open`'s reason: a throw while building the widget would otherwise
    park the command thread on `wait()` for the session with no window to explain why.
    **Cancel is what it leaves behind**, because cancel is this class's own answer to a
    dialog that went away without being answered (`windowClosing:131`).
    """
    d, box = payload
    try:
        parent = _parent if _parent is not None and shiboken6.isValid(_parent) else None
        dlg = Ij1YesNoCancelDialog(d, parent)
        # ij1's order: `pack()`, then `centerOnImageJScreen(this)`, then `show()`
        # (`:62-65`). Placing after the modal run would be placing after dismissal.
        center_on_imagej_screen(dlg)
        # `closeDialog`'s `dispose()` (`:87`), supplied now that there is a window to
        # dispose. `accept()` rather than `close()`, so `exec()` returns from inside the
        # answer exactly as AWT's `dispose()` ends the nested pump.
        d.disposer = dlg.accept
        run_modal(dlg)
        box["done"].set()
    except Exception:
        d.cancel_pressed = True
        d.yes_pressed = False
        d.disposed = True
        box["done"].set()
        raise
