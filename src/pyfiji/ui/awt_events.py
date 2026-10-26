"""SCAFFOLDING — one Qt event into one `java.awt.event` record, and nothing else.

`ij1/awt_listener.py` is the six registries and the call chain; this is the other half of
[#614](https://github.com/aseeber/PyFiji/issues/614), the translation. It is split out
rather than written inside `ui/canvas.py`'s handlers for the reason that ticket asked for:
*"put each conversion behind one function the tests can drive with synthetic events"*. A
`QMouseEvent` can be constructed without a screen, so every function here is drivable with
no window and no `exec()`, and `tests/test_awt_listener.py` drives all of them.

**No conversion here dispatches.** A conversion that also called `dispatch` would make the
two halves untestable apart, and it is the Qt handler that has to decide which callback an
event is — AWT's `mouseDragged`/`mouseMoved` split is not a property of the event object.
`dispatch` below is a separate function and is the *other* AWT layer: the one that catches,
which is `EventDispatchThread` and not `Component`.

WHERE QT AND AWT DISAGREE
==========================
`DISAGREEMENTS` below is the list, as data, because a prose count of it would go stale on
the landing that adds one and read green the whole time — `CLAUDE.md`'s own running total
is the cautionary case, and `tests/test_awt_listener.py` reads the length off the dict. The
three that can change an answer are marked `changes an answer` in their own entry and are
the wheel's sign, the move split, and the key codes.

**Two of the twelve are not reconciled here and are declared instead**, because reconciling
either would mean inventing an event Qt did not deliver:

  * `mouseClicked` — AWT synthesises it on the release when press and release landed on the
    same component. Qt has no such event and `ui/canvas.py` does not synthesise one. The one
    `mouseClicked` body in this tree is `Orthogonal_Views.java:642-643` and it is empty, so
    nothing observable waits on it; the day a listener with a body arrives, this is the line
    to change.
  * `mouseExited` **during a drag**. AWT delivers it as soon as the pointer leaves the
    component whether or not a button is down; Qt grabs the mouse on press and withholds
    `leaveEvent` until the release. `ui/canvas.py:leaveEvent` is already wired to
    `ImageCanvas.mouseExited`'s own body and now also dispatches, so the divergence is in
    *when* the registry hears, not in whether.
"""
from PySide6.QtCore import Qt

from pyfiji.ij1 import awt_listener, executer
from pyfiji.ij1.shortfall import NotTranscribed

#: Qt's key code for each `java.awt.event.KeyEvent` constant a listener in this port reads.
#:
#: **Only the non-ASCII ones.** Qt and AWT agree exactly on `0x20`-`0x7e`: `Qt.Key_A` is
#: `0x41` and `VK_A` is 65, `Qt.Key_5` is `0x35` and `VK_5` is 53, and the same for every
#: printable character Qt names. Everything Qt puts above `0x01000000` is its own numbering
#: and needs a row — `Qt.Key_Escape` is `0x01000000` where `VK_ESCAPE` is 27, and the four
#: arrows are `0x01000012`-`0x01000015` where AWT has 37-40 in a different order (AWT runs
#: left, up, right, down; Qt runs left, up, right, down as well, but from a different base).
#:
#: Five rows, because five is what `Orthogonal_Views.keyPressed:818-834` reads. A table of
#: the whole of `KeyEvent`'s 200 constants would be a table nothing checks.
VK_FOR_QT = {
    Qt.Key_Escape: awt_listener.VK_ESCAPE,
    Qt.Key_Left: awt_listener.VK_LEFT,
    Qt.Key_Up: awt_listener.VK_UP,
    Qt.Key_Right: awt_listener.VK_RIGHT,
    Qt.Key_Down: awt_listener.VK_DOWN,
}

#: `MouseEvent.getButton()` for each Qt button. **`BUTTON2` is the middle one.** AWT
#: numbered the buttons in the order a 1995 three-button mouse had them, so AWT's 2 is Qt's
#: `MiddleButton` and AWT's 3 is Qt's `RightButton`; a port that mapped them by ordinal
#: would send every right click to the middle-button arm. `image_canvas.raises_popup_menu`
#: takes a `button3` flag rather than a number and so has never been exposed to this.
BUTTON_FOR_QT = {
    Qt.LeftButton: awt_listener.BUTTON1,
    Qt.MiddleButton: awt_listener.BUTTON2,
    Qt.RightButton: awt_listener.BUTTON3,
}

#: `InputEvent.getModifiersEx()`'s four keyboard bits, from Qt's modifier mask.
#:
#: **The button bits are not here.** AWT's `getModifiersEx` also reports
#: `BUTTON1_DOWN_MASK` and friends for whichever buttons are held; nothing in this tree
#: reads one, and `MouseEvent.button` carries the button that caused the event, which is
#: the question ij1 asks. Declared rather than filled in with a guess about which of Qt's
#: `buttons()` were down at the time.
#:
#: `Qt.KeypadModifier`, `Qt.GroupSwitchModifier` and `Qt.MetaModifier`-on-macOS have no AWT
#: counterpart on this desktop and are dropped; ADR 0001's target is Windows, where Qt's
#: `ControlModifier` is the physical Ctrl key and `MetaModifier` is the Windows key, which
#: is what `META_DOWN_MASK` means to AWT there too.
_MODIFIER_BITS = (
    (Qt.ShiftModifier, awt_listener.SHIFT_DOWN_MASK),
    (Qt.ControlModifier, awt_listener.CTRL_DOWN_MASK),
    (Qt.AltModifier, awt_listener.ALT_DOWN_MASK),
    (Qt.MetaModifier, awt_listener.META_DOWN_MASK),
)

#: Every place the two toolkits report the same gesture differently, as data. The value is
#: what this module does about it; an entry whose value starts with `changes an answer` is
#: one where a port that assumed the two agreed would produce a wrong result rather than a
#: differently-spelled right one.
DISAGREEMENTS = {
    "wheel sign":
        "changes an answer — AWT's getWheelRotation() is POSITIVE when the wheel rolls "
        "toward the user and Qt's angleDelta().y() is positive the other way, so "
        "`wheel_event` negates. `ui/canvas.py:228` had already made this inversion by "
        "hand for the pan arm, which is where the sign was first measured.",
    "wheel units":
        "Qt reports eighths of a degree (120 per notch) where AWT reports notches. "
        "`wheel_event` takes the SIGN and answers -1 or 1, which is `ui/canvas.py:228`'s "
        "rule unchanged — so a two-notch flick AWT would report as 2 arrives here as 1. "
        "Named rather than divided, because changing a built behaviour on an unrelated "
        "row is not this ticket's to do and no committed cell is driven by a wheel.",
    "move split":
        "changes an answer — AWT splits mouseDragged from mouseMoved on whether a button "
        "is down and Qt delivers one mouseMoveEvent for both. The split is the HANDLER's "
        "(`ui/canvas.py` reads e.buttons()), not this module's, because it decides which "
        "callback to dispatch and not what the event says.",
    "key codes":
        "changes an answer — Qt's codes are AWT's for printable ASCII and its own above "
        "0x01000000. VK_FOR_QT is the five rows a listener body in this tree reads.",
    "keyTyped":
        "AWT delivers keyPressed, then keyTyped for a key that produces a character, then "
        "keyReleased; Qt delivers one keyPressEvent carrying text(). `key_event` fills "
        "key_char from text() and the key code from the key, and `ui/canvas.py` dispatches "
        "key_pressed alone — so a listener with a keyTyped body would not hear it. The one "
        "keyTyped in this tree is Orthogonal_Views.java:839-840 and it is empty.",
    "mouseClicked":
        "AWT synthesises it on the release; Qt has no such event and nothing here "
        "synthesises one. See the module docstring.",
    "mouseExited under a drag":
        "AWT delivers it while a button is held; Qt grabs the mouse and withholds "
        "leaveEvent until the release. See the module docstring.",
    "coordinates":
        "AGREE on the origin — both are relative to the widget/component's top-left, and "
        "both are device-independent pixels at ADR 0001's 100% scaling. Qt's position() is "
        "a QPointF, so the only difference is the narrowing to AWT's int.",
    "button numbers":
        "AWT's BUTTON2 is the middle button and BUTTON3 the right one; Qt names them. "
        "BUTTON_FOR_QT is the map.",
    "modifier masks":
        "AWT's getModifiersEx() reports held buttons as well as the four keyboard bits; "
        "_MODIFIER_BITS carries the keyboard four and declares the rest.",
    "window focus":
        "AWT's Window.addFocusListener fires when the WINDOW becomes the focus owner. "
        "Qt's nearest is QEvent.WindowActivate on the top level, NOT QWidget.focusInEvent, "
        "which fires for keyboard focus moving between widgets of an already-active "
        "window. `ui/image_window.py` routes activation, and routes it to BOTH the focus "
        "and the window registries, because AWT delivers windowActivated and focusGained "
        "for the same gesture.",
    "windowOpened and windowClosed":
        "AWT's windowOpened fires once, the first time a window is shown, and Qt's "
        "showEvent fires on every show; AWT's windowClosed fires after dispose() and Qt "
        "spells that destroyed(). Neither is routed: the three window bodies with "
        "anything in them are windowActivated, windowClosing and windowDeiconified "
        "(Orthogonal_Views.java:897-920), and all three ARE routed.",
}


def dispatch(holder, callback, event):
    """`Component.processEvent` with `EventDispatchThread.processException` behind it.

    `awt_listener.ListenerRegistries.dispatch` is the call chain and it **propagates**,
    because `AWTEventMulticaster`'s two calls are two statements with nothing between them.
    This is the layer above, and it is AWT's own: `EventDispatchThread.run` wraps every
    `dispatchEvent` in `catch (Throwable)` and `processException` prints it and pumps the
    next event, so a listener that throws does not take the application down and does not
    stop the next gesture being delivered. [#605](https://github.com/aseeber/PyFiji/issues/605)
    settled this for `GenericDialog`'s buttons after finding the same hole — a refusing
    listener unwinding into Qt's C++ event loop is the one answer ADR 0018 §3 exists to
    avoid.

    **`NotTranscribed` only.** AWT catches every `Throwable`; this catches the one class
    that means *PyFiji has not built this yet* and lets a `TypeError` out, because the
    second is a wiring error in this port and swallowing it would report a defect as ij1's
    silence — `ui/screen_grabber._wait`'s rule, and #603's.

    **The report names the component and the gesture, not a row.** There is no `Executer`
    on this path and no menu label: a mouse press is not a command. `executer
    .report_shortfall` is still the writer, because that function exists so `ui/` does not
    grow a second wording for *this is not built* (its own docstring, *"two callers, one
    wording"*), and a name `COMMANDS` has never held takes its *the row is the gap* arm —
    which is the truth here. The informative half is the exception's own sentence, which
    names the absent arm.
    """
    try:
        holder.dispatch(callback, event)
    except NotTranscribed as exc:
        executer.report_shortfall(f"{type(holder).__name__}.{callback}", exc)


def modifiers(qt_modifiers):
    """`InputEvent.getModifiersEx()`'s keyboard bits, from `QInputEvent.modifiers()`."""
    mask = 0
    for qt_bit, awt_bit in _MODIFIER_BITS:
        if qt_modifiers & qt_bit:
            mask |= awt_bit
    return mask


def mouse_event(source, event, *, click_count=0):
    """One `QMouseEvent` as a `java.awt.event.MouseEvent`.

    `click_count` is a parameter rather than a read because Qt does not carry one: a
    `QMouseEvent` knows it is a `MouseButtonDblClick` by its *type*, which is a different
    event the handler sees, where AWT delivers one `mousePressed` with `getClickCount()==2`.
    The handler therefore knows the count and the event does not, and AWT's own value for a
    move is **0** — which is why that is the default and not 1.

    `isPopupTrigger()` is left false: on Windows AWT raises it on the release of button 3,
    and the rule PyFiji already has for the same question is `image_canvas
    .raises_popup_menu`, which takes the button rather than the flag. Filling this in from
    the button would be inventing a second rule for a decision that already has one.
    """
    position = event.position()
    return awt_listener.MouseEvent(
        source=source,
        x=int(position.x()),
        y=int(position.y()),
        modifiers=modifiers(event.modifiers()),
        button=BUTTON_FOR_QT.get(event.button(), awt_listener.NOBUTTON),
        click_count=click_count)


def wheel_event(source, event):
    """One `QWheelEvent` as a `java.awt.event.MouseWheelEvent`.

    The sign is inverted and the magnitude is dropped — the two entries `DISAGREEMENTS`
    marks `wheel sign` and `wheel units`, and the arithmetic is `ui/canvas.py:228`'s
    unchanged, so the pan arm and the registry report the same notch for the same flick.

    A `QWheelEvent` with a zero vertical delta — a horizontal-only scroll, or a
    high-resolution trackpad below one step — answers `1`, because the expression is a test
    for `> 0`. That is ij1's own behaviour at the other end: `getWheelRotation()` rounds
    toward zero and a sub-notch scroll reaches `mouseWheelMoved` with a rotation of 0, which
    moves the crosshair by nothing. The two disagree on a gesture ADR 0001's mouse cannot
    make, and it is named here rather than guarded.
    """
    position = event.position()
    return awt_listener.MouseWheelEvent(
        source=source,
        wheel_rotation=-1 if event.angleDelta().y() > 0 else 1,
        x=int(position.x()),
        y=int(position.y()),
        modifiers=modifiers(event.modifiers()))


def key_event(source, event):
    """One `QKeyEvent` as a `java.awt.event.KeyEvent`.

    `key_code` falls back to Qt's own number when the key is not in `VK_FOR_QT`, which is
    right for every printable ASCII key — Qt and AWT agree there — and is a Qt number for
    anything else above `0x01000000`. That is a reading a listener could act on wrongly, so
    it is the third of `DISAGREEMENTS`' three marked `changes an answer`, and the
    containment is that the table carries every code a listener body in this tree reads.

    `key_char` is `QKeyEvent.text()`, or `CHAR_UNDEFINED` when the key produced none —
    which is AWT's own value and the thing `Editor.java:1135`'s `getKeyChar()=='\\n'` test
    distinguishes a Return from an arrow by.
    """
    text = event.text()
    return awt_listener.KeyEvent(
        source=source,
        key_code=VK_FOR_QT.get(event.key(), event.key()),
        key_char=text if text else awt_listener.CHAR_UNDEFINED,
        modifiers=modifiers(event.modifiers()))


def window_event(source):
    """`java.awt.event.WindowEvent`. Takes no Qt event: a `QEvent.WindowActivate` and a
    `QCloseEvent` carry nothing AWT's `getWindow()` does not already have, and the four
    bodies in this tree read none of it (`awt_listener.WindowEvent`'s docstring)."""
    return awt_listener.WindowEvent(source=source)


def focus_event(source):
    """`java.awt.event.FocusEvent`. `window_event`'s reason, and the same two bodies."""
    return awt_listener.FocusEvent(source=source)
