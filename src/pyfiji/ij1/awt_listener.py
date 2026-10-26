"""TRANSCRIPTION — `java.awt.Component`'s and `java.awt.Window`'s listener registries.

Not an ij1 class. This is the half of AWT that `ImageCanvas` and `ImageWindow` inherit and
that every ij1 plug-in subscribes to, and it is the mechanism
`command_survey.MECHANISM_NAMES` has carried as **`a listener registry`** since
[#321](https://github.com/aseeber/PyFiji/issues/321).
[#538](https://github.com/aseeber/PyFiji/issues/538) built the two registries that are ij1's
own (`ImagePlus.addImageListener`, `Executer.addCommandListener`, both in
`ij1/event_listener.py`) and left the six that are AWT's, which is why that name outlived the
row it was raised for. [#614](https://github.com/aseeber/PyFiji/issues/614) is the other six.

    canvas.addMouseListener(this);          Orthogonal_Views.java:169
    canvas.addMouseMotionListener(this);    :170
    canvas.addKeyListener(this);            :171
    win.addWindowListener (this);           :172
    win.addMouseWheelListener(this);        :173
    win.addFocusListener(this);             :174

Six statements, three on a canvas and three on a window, and **ij1 writes no code for any of
them** — they are `java.awt.Component.addMouseListener`, `addMouseMotionListener`,
`addKeyListener` and `java.awt.Window`'s three. So the thing to transcribe is the JDK's
contract, and the JDK's contract is two classes long: `Component` holds one field per
registry and `AWTEventMulticaster` is the list.

WHAT A REGISTRY IS, IN THE JDK, AND WHY IT IS NOT A PYTHON LIST
================================================================
`Component.addMouseListener(l)` is::

    public synchronized void addMouseListener(MouseListener l) {
        if (l == null) return;
        mouseListener = AWTEventMulticaster.add(mouseListener, l);
        newEventsOnly = true;
    }

and `AWTEventMulticaster.add(a, b)` is `a == null ? b : b == null ? a : new
AWTEventMulticaster(a, b)` — a left-leaning binary tree whose `mousePressed` is
`((MouseListener)a).mousePressed(e); ((MouseListener)b).mousePressed(e);`. Five properties
follow from those two lines, and each one is transcribed below rather than assumed:

**1. Registration order is dispatch order.** The tree is built by appending on the right and
walked left-first, so the first object registered is the first called. That is what decides
whether `Orthogonal_Views.mousePressed` sees the source rectangle before or after
`ImageCanvas.mousePressed` has moved it (`:653`'s `startingSrcRect` is the read), and it is
the one property of the six that a committed cell could ever disagree about.

**2. Registering the same object twice calls it twice.** `add` tests for `null` and for
nothing else, so a double subscription is two leaves. `remove` takes **one** of them off:
`AWTEventMulticaster.remove(oldl)` returns `b` the moment `oldl == a`, so the left-most match
leaves and the other stays. A list-with-a-set would be a different structure, which is why
`_remove_one` below is spelled out.

**3. The comparison is `==`, not `equals`.** `removeInternal` tests `l == oldl` — reference
identity — so an object that compares equal to a registered listener does not unsubscribe it.
Python's `list.remove` uses `==`, so it is the wrong call here and `_remove_one` walks with
`is`. `ImageCanvas` and `ImageWindow` override neither `equals` nor `hashCode`, so for the
six registries this port actually has the two agree; it is `Roi`, which *does* override
`equals` (`Roi.java:2693-2707`), that makes the distinction worth writing down before
somebody registers one.

**4. Removing something that was never added is a no-op**, and so is removing from an empty
registry. `remove(null, l)` and `removeInternal` both fall through to `return l`/`return
oldl`-unchanged; neither raises. `list.remove` raises `ValueError`, which is the second
reason `_remove_one` exists.

**5. Dispatch reads the field once.** `Component.processMouseEvent` does
`MouseListener listener = mouseListener;` and then switches on the event id, so a listener
that unsubscribes a *later* listener from inside its own callback does not stop that one
being called for the event already in flight. This is not a corner: `Orthogonal_Views.
windowClosing:904-907` calls `dispose`, and `dispose:595-633` removes eight listeners —
including the one being dispatched. `dispatch` below copies the registry before walking it,
which is what an immutable tree gives AWT for free.

**AN EXCEPTION STOPS THE REST OF THE CHAIN AND UNWINDS TO THE DISPATCH THREAD.** The
multicaster's two calls are two statements with nothing between them, so a `Throwable` out of
the first means the second never runs; it leaves `Component.processEvent` and arrives at
`EventDispatchThread.processException`, which catches every `Throwable` and pumps the next
event. `dispatch` therefore propagates, and the *caller* — a Qt handler in `ui/` — is where
the catch belongs. [#605](https://github.com/aseeber/PyFiji/issues/605) settled that shape
for `GenericDialog`'s buttons and it is the same one here: unwinding a `NotTranscribed` into
Qt's C++ event loop is the one answer ADR 0018 §3 exists to avoid, and swallowing it inside
the registry would make this module quieter than AWT.

WHERE QT AND AWT DISAGREE
==========================
The registries are toolkit-free and live here; the conversion from a `QMouseEvent` to the
records below is `ui/awt_events.py`, one function per event class, so a test can drive either
side alone. Eleven disagreements are named there and the three that change an answer are:
Qt reports a wheel notch with the **opposite sign** to AWT and in eighths of a degree; Qt
delivers one `mouseMoveEvent` where AWT splits `mouseDragged` from `mouseMoved` on whether a
button is down; and Qt's key codes are not AWT's `VK_` values for anything outside ASCII.

WHAT THIS MODULE IS NOT
========================
**It is not an event queue.** AWT's `EventQueue`, `invokeLater`, the `EventDispatchThread`
and `newEventsOnly`/`enableEvents` are absent and named: PyFiji's events arrive on Qt's
thread already, from a Qt handler, and there is nothing between the widget and the registry
for a queue to be. `ij1/event_listener.py` §2 records the one place that matters — `ImagePlus
.notifyListeners` runs *its* loop inside `invokeLater`, which is why `edt()` is a constant
there and why that bus is the one of six that is not this shape.

**It does not register the two listeners ij1's constructors register.**
`ImageCanvas.<init>:105-107` is `addMouseListener(this); addMouseMotionListener(this);
addKeyListener(ij);` and `ImageWindow.<init>:95-101` is the same move for focus, window,
window-state and wheel. In this port the canvas's own mouse handling is `ui/canvas.py`'s five
`QWidget` overrides and `addKeyListener(ij)` is `ui/image_window.py:670`'s `keyPressEvent`
forwarding, so the registries below start **empty** and hold third-party listeners only. The
overrides run before `dispatch`, which is where AWT's listener zero would have run, so
property 1 above is preserved and the divergence is in `len()` rather than in order. What it
costs: `canvas.remove_mouse_listener(canvas)` is a call ij1 can make meaningfully and this
port cannot, and no caller in ij1 1.54p makes it.
"""
from __future__ import annotations

from dataclasses import dataclass

#: `java.awt.event.KeyEvent`'s codes, for the keys a *listener body* in this port reads —
#: `Orthogonal_Views.keyPressed:818-834` reads these five and nothing else. The accelerator
#: subset lives in `ij1/menus.py:1011-1033` because that is what `Menus.addPlugInItem` is
#: handed; these are what arrives on an event, which is a different question about the same
#: table. The letters and digits are not repeated: `VK_A` is 65 in both AWT and Qt, so an
#: ASCII key code needs no translation and `ui/awt_events.VK_FOR_QT` carries only the rest.
VK_ESCAPE = 27
VK_LEFT = 37
VK_UP = 38
VK_RIGHT = 39
VK_DOWN = 40

#: `KeyEvent.CHAR_UNDEFINED`, `:430` — what `getKeyChar()` answers for a key that produces no
#: character. `keyPressed` for an arrow key carries it; `keyTyped` is the only one of the
#: three that is guaranteed a real char, and the only one of the three with no key *code*.
CHAR_UNDEFINED = "￿"

#: `KeyEvent.VK_UNDEFINED`, `:48` — and the mirror of the line above: `keyTyped` carries this
#: where `keyPressed`/`keyReleased` carry a real code.
VK_UNDEFINED = 0

#: `MouseEvent.NOBUTTON`/`BUTTON1`/`BUTTON2`/`BUTTON3` (`:191-206`). **`BUTTON2` is the
#: middle button and `BUTTON3` is the right one**, which is the order a three-button mouse
#: had in 1995 and not the order Qt names them in; `ui/awt_events.BUTTON_FOR_QT` is the map.
NOBUTTON, BUTTON1, BUTTON2, BUTTON3 = 0, 1, 2, 3

#: `InputEvent`'s extended modifier masks (`:289-345`), which are what `getModifiersEx()`
#: answers. ij1 reads these off an event in very few places — `Orthogonal_Views` reads none
#: of them, polling `IJ.shiftKeyDown()`/`IJ.spaceBarDown()` instead — so they are carried on
#: the records for the next listener rather than for this one.
SHIFT_DOWN_MASK = 1 << 6
CTRL_DOWN_MASK = 1 << 7
META_DOWN_MASK = 1 << 8
ALT_DOWN_MASK = 1 << 9


@dataclass(frozen=True)
class MouseEvent:
    """`java.awt.event.MouseEvent`, reduced to what a listener in this port reads.

    **`x` and `y` are component coordinates, not image ones.** `getX()`/`getY()` are relative
    to the component the event was delivered to, which for a canvas is the drawn pixel and
    not the pixel of the picture — `ImageCanvas.offScreenX(e.getX())` is the conversion and
    every ij1 caller that wants an image coordinate makes it. `Orthogonal_Views.mouseDragged`
    does not even do that: it reads `canvas.getCursorLoc()`, which the canvas has already
    written from its own `mouseMoved`, so the event's own coordinates reach nothing in this
    row. They are here because they are what the class is.

    `source` is the object the event was delivered to, and it is the field this row's whole
    dispatch turns on: `mouseDragged:660-671` is three `e.getSource().equals(...)` tests
    against three different canvases, which is how one listener object serves three windows.
    `Object.equals` on an `ImageCanvas` is reference identity (the class overrides neither
    `equals` nor `hashCode`), so the Python spelling of those three tests is `is`.
    """

    source: object
    x: int = 0
    y: int = 0
    #: `getModifiersEx()`, a mask of the four `*_DOWN_MASK` constants above.
    modifiers: int = 0
    #: `getButton()` — `NOBUTTON` on a move, one of the three otherwise.
    button: int = NOBUTTON
    #: `getClickCount()`, `:171`. 1 on a press, 2 on the second of a double click; **0 on a
    #: move**, which is the value AWT gives a `mouseMoved`/`mouseDragged`.
    click_count: int = 0
    #: `isPopupTrigger()`, `:182` — platform-dependent, and on Windows it is true on the
    #: *release* of button 3 and false on the press. `ImageCanvas.handlePopupMenu` reads it,
    #: and `image_canvas.raises_popup_menu` is where the rule already lives.
    popup_trigger: bool = False


@dataclass(frozen=True)
class MouseWheelEvent:
    """`java.awt.event.MouseWheelEvent` — a `MouseEvent` subclass, and one more number.

    Kept as its own record rather than as a subclass because the one field that matters is
    the one AWT added: `getWheelRotation()`, `:285-287`, **the number of notches, signed, and
    positive when the wheel rolls toward the user** (i.e. scrolling down). Qt's
    `QWheelEvent.angleDelta().y()` is positive in the other direction and is measured in
    eighths of a degree; `ui/awt_events.wheel_event` is where the two are reconciled and
    `ui/canvas.py:228` had already made the same inversion by hand for the pan arm.

    `Orthogonal_Views.mouseWheelMoved:926-933` reads `getSource()` and this, and nothing else.
    """

    source: object
    wheel_rotation: int = 0
    x: int = 0
    y: int = 0
    modifiers: int = 0


@dataclass(frozen=True)
class KeyEvent:
    """`java.awt.event.KeyEvent`, reduced the same way.

    The three callbacks do not carry the same fields: `keyPressed` and `keyReleased` carry a
    **code** and usually `CHAR_UNDEFINED`, `keyTyped` carries a **char** and
    `VK_UNDEFINED`. A port that filled both on all three would make
    `Editor.java:1135`'s `e.getKeyChar()=='\\n'` test fire on the press as well as on the
    release — which is the defect [#607](https://github.com/aseeber/PyFiji/issues/607) found
    by reading the wrong method name, arrived at from the other side.
    """

    source: object
    key_code: int = VK_UNDEFINED
    key_char: str = CHAR_UNDEFINED
    modifiers: int = 0


@dataclass(frozen=True)
class WindowEvent:
    """`java.awt.event.WindowEvent`. `getWindow()` is the only accessor ij1 uses, and the
    four window listeners in this tree do not use even that — `Orthogonal_Views`' seven
    bodies (`:897-920`) ignore the argument entirely, three of them doing work and four
    being empty. The `source` is carried because the registry's contract is the JDK's, not
    this row's."""

    source: object


@dataclass(frozen=True)
class FocusEvent:
    """`java.awt.event.FocusEvent`. `Orthogonal_Views.focusGained:935-939` and
    `focusLost:941-943` ignore it too."""

    source: object


#: The six registries, by the name AWT gives each `add…Listener` call, and the callbacks each
#: one dispatches. The callback spellings are PyFiji's snake_case for ij1's camelCase, as
#: every other transcription in `ij1/` spells a method.
#:
#: **The order within each tuple is the interface's own declaration order** (`MouseListener
#: .java:40-72`, `MouseMotionListener.java:39-55`, `KeyListener.java:48-68`, `WindowListener
#: .java:46-104`, `MouseWheelListener.java:81-86`, `FocusListener.java:35-45`), so a reader
#: diffing this against the JDK is not asked to hold a permutation. Nothing dispatches by
#: position; `_OWNER` below is the lookup.
CALLBACKS = {
    "mouse": ("mouse_clicked", "mouse_pressed", "mouse_released",
              "mouse_entered", "mouse_exited"),
    "mouse_motion": ("mouse_dragged", "mouse_moved"),
    "key": ("key_typed", "key_pressed", "key_released"),
    "window": ("window_opened", "window_closing", "window_closed",
               "window_iconified", "window_deiconified",
               "window_activated", "window_deactivated"),
    "mouse_wheel": ("mouse_wheel_moved",),
    "focus": ("focus_gained", "focus_lost"),
}

#: Which registry each callback is dispatched from. Derived from `CALLBACKS` so the two
#: cannot disagree — a hand-written inverse is the kind of table that goes stale on the
#: landing that adds a callback and is green the whole time.
_OWNER = {callback: kind
          for kind, callbacks in CALLBACKS.items()
          for callback in callbacks}


def _remove_one(registry, listener):
    """`AWTEventMulticaster.remove(oldl)` — the left-most **identical** entry, or nothing.

    Three JDK properties in four lines, and each one is a thing `list.remove` would get
    wrong: the walk is by `is` and not by `==` (property 3 of the module docstring), exactly
    one entry leaves even if the object was registered twice (property 2), and an object that
    is not there costs nothing and raises nothing (property 4).
    """
    for index, registered in enumerate(registry):
        if registered is listener:
            del registry[index]
            return


class ListenerRegistries:
    """The six registries `java.awt.Component` and `java.awt.Window` hold between them.

    A mixin rather than a base class, because the three objects that need it are a
    transcription (`ij1/image_canvas.ImageCanvas`), a second transcription
    (`ij1/image_window.ImageWindow`) and a `QWidget` (`ui/image_window.ImageWindow`), and
    only the first two could share an ancestor. It carries no `__init__`: the registries are
    made on first touch, so a class that inherits this does not have to cooperate with it and
    `QWidget.__init__` keeps the only call on its own constructor.

    **Three on the component and three on the window, and the split is AWT's rather than a
    choice here.** `Component` declares mouse, mouse-motion, key, focus and wheel;
    `Window extends Container extends Component` adds window, window-state and window-focus.
    So a *canvas* could in principle take a focus or a wheel listener and no ij1 class
    registers one on an `ImageCanvas` — `grep -rn "getCanvas().add" ij/` over the pinned tree
    is `SyncWindows.java:830-831` and `Orthogonal_Views.java:294-295,:306-307`, mouse and
    mouse-motion and key, every time. All six methods are given to both holders anyway,
    because the JDK gives both to both and a registry that exists only where somebody has
    used it is a registry that reports the port's history instead of AWT's contract.
    """

    def _registry(self, kind):
        """The list behind one `add…Listener`, made on first touch.

        `Component`'s fields are `null` until the first `add` and `AWTEventMulticaster.add`
        treats `null` as the empty chain, so a never-subscribed registry costs AWT one null
        field. It costs this nothing at all until somebody asks, which is what keeps the
        mixin free of an `__init__` the `QWidget` would have had to call.
        """
        registries = self.__dict__.get("_awt_listeners")
        if registries is None:
            registries = self.__dict__["_awt_listeners"] = {
                name: [] for name in CALLBACKS}
        return registries[kind]

    def listeners(self, kind):
        """One registry, as a tuple — a reader, so a caller cannot append behind `add`.

        The parameter is the registry's AWT name (`"mouse"`, `"window"`, …) rather than six
        named readers, because every caller of this is a *test* or `dispatch` below: ij1 has
        `getMouseListeners()` and the six siblings, and nothing in 1.54p calls any of them.
        Transcribing six accessors no row reaches, to avoid one argument, is the shape ADR
        0018 §2 calls worse than the refusal.
        """
        return tuple(self._registry(kind))

    # -- java.awt.Component's five -----------------------------------------

    def add_mouse_listener(self, listener):
        """`Component.addMouseListener`, and the `null` guard is the whole of the method
        besides the multicaster call. `Orthogonal_Views.java:169`."""
        if listener is None:
            return
        self._registry("mouse").append(listener)

    def remove_mouse_listener(self, listener):
        """`Component.removeMouseListener`. `Orthogonal_Views.java:596`."""
        _remove_one(self._registry("mouse"), listener)

    def add_mouse_motion_listener(self, listener):
        """`Component.addMouseMotionListener`. `Orthogonal_Views.java:170`."""
        if listener is None:
            return
        self._registry("mouse_motion").append(listener)

    def remove_mouse_motion_listener(self, listener):
        """`Component.removeMouseMotionListener`. `Orthogonal_Views.java:597`."""
        _remove_one(self._registry("mouse_motion"), listener)

    def add_key_listener(self, listener):
        """`Component.addKeyListener`. `Orthogonal_Views.java:171`."""
        if listener is None:
            return
        self._registry("key").append(listener)

    def remove_key_listener(self, listener):
        """`Component.removeKeyListener`. `Orthogonal_Views.java:598`."""
        _remove_one(self._registry("key"), listener)

    def add_mouse_wheel_listener(self, listener):
        """`Component.addMouseWheelListener`. `Orthogonal_Views.java:173`.

        On a `Component` in the JDK, and registered on a `Window` by every ij1 caller —
        `ImageWindow.<init>:100-101` adds itself unless it is a `StackWindow`, and
        `StackWindow.<init>` adds itself instead, so an image window always has exactly one
        of its own and `Orthogonal_Views:173` stacks a second on top of it."""
        if listener is None:
            return
        self._registry("mouse_wheel").append(listener)

    def remove_mouse_wheel_listener(self, listener):
        """`Component.removeMouseWheelListener`. `Orthogonal_Views.java:604`, `:618`, `:632`
        — and two of those three are no-ops in ij1 itself, because `dispose` takes a wheel
        listener off the XZ and YZ *windows* and `updateViews:293-295`/`:305-307` never put
        one there. Transcribed as the no-op it is; property 4 is what makes it harmless."""
        _remove_one(self._registry("mouse_wheel"), listener)

    def add_focus_listener(self, listener):
        """`Component.addFocusListener`. `Orthogonal_Views.java:174`."""
        if listener is None:
            return
        self._registry("focus").append(listener)

    def remove_focus_listener(self, listener):
        """`Component.removeFocusListener`. `Orthogonal_Views.java:633`."""
        _remove_one(self._registry("focus"), listener)

    # -- java.awt.Window's one that is not Component's ----------------------

    def add_window_listener(self, listener):
        """`Window.addWindowListener`. `Orthogonal_Views.java:172`."""
        if listener is None:
            return
        self._registry("window").append(listener)

    def remove_window_listener(self, listener):
        """`Window.removeWindowListener`. `Orthogonal_Views.java:631`."""
        _remove_one(self._registry("window"), listener)

    # -- dispatch -----------------------------------------------------------

    def dispatch(self, callback, event):
        """`AWTEventMulticaster`'s call chain for one event, in registration order.

        One method and a table rather than twenty named dispatchers, for `listeners`' reason:
        the chain is the same four lines whichever interface it walks, and AWT's own spelling
        of it is one class with twenty two-statement methods because Java has no other way to
        write it.

        **The registry is copied before the walk** — property 5 of the module docstring —
        which is the behaviour `Orthogonal_Views.windowClosing:904-907` depends on without
        saying so: it calls `dispose`, and `dispose:595-633` unsubscribes the object being
        dispatched from eight registries including this one.

        **An exception propagates.** Two statements with nothing between them is what the
        multicaster is, so the listeners after the raiser do not run, and
        `EventDispatchThread.processException` is a layer up. In this port that layer is the
        Qt handler in `ui/` that called this, which is #605's ruling and not a new one.
        """
        for listener in tuple(self._registry(_OWNER[callback])):
            getattr(listener, callback)(event)
