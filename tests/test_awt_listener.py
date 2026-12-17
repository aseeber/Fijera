"""`java.awt.Component`'s six listener registries, and the Qt events that feed them.

[#614](https://github.com/aseeber/PyFiji/issues/614). Two modules and three layers, and the
whole point of the split is that each layer can be driven on its own:

    ij1/awt_listener.py   the registries and the call chain — no toolkit, no events
    ui/awt_events.py      one Qt event into one AWT record — no registry, no dispatch
    ui/canvas.py          the five handlers that decide which callback an event is
    ui/image_window.py    the four that do the same for the window's three registries

WHAT IS GRADED AGAINST WHAT
============================
**The registry's five properties are graded against the JDK's two methods.**
`Component.addMouseListener` is a null test and `AWTEventMulticaster.add(a, b)`; everything
§1 asserts — dispatch order, a double subscription called twice, `remove` taking one by
identity, `remove` of a stranger being free, and the registry being copied before the walk —
is one of those two lines read. There is no reference table because there is nothing to
measure: a listener list is a specification.

**The conversions are graded against ij1's own readers.** `Orthogonal_Views.keyPressed:819`
reads `getKeyCode()` and compares it to `VK_ESCAPE`; `mouseWheelMoved:928` reads
`getWheelRotation()` and adds it to a coordinate. §3 drives real `QKeyEvent`s and
`QWheelEvent`s through the conversions and asserts the values those two statements would
see, because that is the only thing either function is for.

**The disagreements are graded as a set.** §4 asserts every entry of
`ui/awt_events.DISAGREEMENTS` is a sentence and that exactly three are marked *changes an
answer*, reading the count off the dict rather than out of prose — `CLAUDE.md`'s own running
total is the cautionary case for a number written down beside the thing that derives it.

**And §5 drives the real row.** `Orthogonal_Views` subscribes to all six, so a synthetic
drag on the XY canvas has to move the crosshair and a synthetic Escape has to dispose the
views. That is the dynamic half of the row, and nothing in `command-effects.tsv` can reach
it: a cell is one click.
"""
from __future__ import annotations

import pathlib
import sys

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QKeyEvent, QMouseEvent, QWheelEvent

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "src"))

import command_survey as cs

from pyfiji.ij1 import awt_listener, executer, orthogonal_views as ov
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ui import awt_events

LABEL = "Orthogonal Views"


@pytest.fixture(autouse=True)
def _no_ij_sleep(monkeypatch):
    """`IJ.wait` records its argument and then sleeps; nothing here asserts on the clock.

    The sleep is only an AWT-redraw pause the offscreen tests have no use for, so drop it and
    keep the recording, which is what `IJ.waits` readers look at.
    """
    from pyfiji.ij1 import ij as _ij

    def _record_only(self, msecs):
        self.waits.append(msecs)

    monkeypatch.setattr(type(_ij.IJ), "wait", _record_only)


class _Spy:
    """One object implementing all twenty callbacks, writing down what it was handed."""

    def __init__(self, name="spy"):
        self.name = name
        self.seen = []

    def __getattr__(self, callback):
        if callback not in awt_listener._OWNER:
            raise AttributeError(callback)

        def record(event):
            self.seen.append((self.name, callback, event))
        return record


class _Holder(awt_listener.ListenerRegistries):
    """The mixin on a class with no `__init__`, which is the contract `ui/image_window`
    needs: a `QWidget` cannot be asked to call a second base's constructor."""


# ---------------------------------------------------------------------------
# 1. The five properties of AWTEventMulticaster
# ---------------------------------------------------------------------------

def test_registration_order_is_dispatch_order():
    """`AWTEventMulticaster.add` appends on the right and the walk is left-first.

    This is the property a committed cell could disagree about:
    `Orthogonal_Views.mousePressed:653` snapshots `getSrcRect()` and
    `ImageCanvas.<init>:105` has registered the canvas itself before any plug-in can, so
    ij1's own handler is listener zero and the plug-in sees the rectangle after it.
    """
    holder, a, b, c = _Holder(), _Spy("a"), _Spy("b"), _Spy("c")
    for listener in (a, b, c):
        holder.add_mouse_listener(listener)
    holder.dispatch("mouse_pressed", awt_listener.MouseEvent(source=holder))
    assert [name for name, _, _ in a.seen + b.seen + c.seen] == ["a", "b", "c"]
    assert holder.listeners("mouse") == (a, b, c)


def test_a_listener_registered_twice_is_called_twice_and_one_remove_takes_one():
    """`add` tests for null and nothing else; `remove` returns `b` the moment `oldl == a`."""
    holder, spy = _Holder(), _Spy()
    holder.add_key_listener(spy)
    holder.add_key_listener(spy)
    holder.dispatch("key_pressed", awt_listener.KeyEvent(source=holder))
    assert len(spy.seen) == 2
    holder.remove_key_listener(spy)
    assert holder.listeners("key") == (spy,)


def test_removal_is_by_identity_and_not_by_equality():
    """`removeInternal` tests `l == oldl` — reference identity — where `list.remove` would
    use `__eq__`.

    The specimen is a `Roi`, which overrides equality (`Roi.java:2693-2707`) and is the one
    kind of object in this tree where the two answers differ. Nothing registers a `Roi` as a
    listener today; the point is that the registry cannot start doing the wrong thing when
    something does.
    """
    from pyfiji.ij1.roi import Roi

    class _RoiListener(Roi):
        def window_opened(self, event):
            pass

    holder = _Holder()
    first = _RoiListener(0, 0, 4, 4)
    second = _RoiListener(0, 0, 4, 4)
    assert first == second and first is not second
    holder.add_window_listener(first)
    holder.remove_window_listener(second)
    assert holder.listeners("window") == (first,)
    holder.remove_window_listener(first)
    assert holder.listeners("window") == ()


def test_removing_something_that_was_never_added_costs_nothing():
    """`remove(null, l)` falls through; `list.remove` would raise `ValueError`.

    Live rather than defensive: `dispose:604` and `:618` take a mouse-wheel listener off the
    XZ and YZ **windows**, and `updateViews:293-295`/`:305-307` never put one there. Two
    no-ops in ij1's own teardown, on every disposal.
    """
    holder = _Holder()
    holder.remove_mouse_wheel_listener(_Spy())
    holder.add_mouse_wheel_listener(_Spy())
    holder.remove_mouse_wheel_listener(_Spy())
    assert len(holder.listeners("mouse_wheel")) == 1


def test_a_null_listener_is_dropped_rather_than_stored():
    """`if (l == null) return;` — the whole of `addMouseListener` besides the multicaster."""
    holder = _Holder()
    for add in ("add_mouse_listener", "add_mouse_motion_listener", "add_key_listener",
                "add_window_listener", "add_mouse_wheel_listener", "add_focus_listener"):
        getattr(holder, add)(None)
    assert all(holder.listeners(kind) == () for kind in awt_listener.CALLBACKS)


def test_the_registry_is_copied_before_the_walk():
    """Property 5, and `Orthogonal_Views.windowClosing:904-907` is the live case.

    That body calls `dispose`, which unsubscribes the object being dispatched from eight
    registries. AWT is safe because its multicaster is an immutable tree and
    `Component.processMouseEvent` reads the field once into a local; here it is a `tuple()`.
    A registry walked live would skip whatever followed the remover.
    """
    holder = _Holder()
    order = []

    class _Remover:
        def window_closing(self, event):
            order.append("remover")
            holder.remove_window_listener(self)
            holder.remove_window_listener(after)

    class _After:
        def window_closing(self, event):
            order.append("after")

    remover, after = _Remover(), _After()
    holder.add_window_listener(remover)
    holder.add_window_listener(after)
    holder.dispatch("window_closing", awt_listener.WindowEvent(source=holder))
    assert order == ["remover", "after"]
    assert holder.listeners("window") == ()


def test_an_exception_stops_the_chain_and_leaves_the_registry(monkeypatch):
    """Two statements with nothing between them is what the multicaster is.

    `dispatch` propagates and `ui/awt_events.dispatch` is the layer that catches — which is
    `EventDispatchThread.processException`, not `Component`. #605 settled that shape for
    `GenericDialog`'s buttons after finding the same hole.
    """
    holder, after = _Holder(), _Spy("after")

    class _Refuser:
        def mouse_moved(self, event):
            raise NotTranscribed("a thing this port has not got")

    holder.add_mouse_motion_listener(_Refuser())
    holder.add_mouse_motion_listener(after)
    with pytest.raises(NotTranscribed):
        holder.dispatch("mouse_moved", awt_listener.MouseEvent(source=holder))
    assert after.seen == []

    reported = []
    monkeypatch.setattr(executer, "report_shortfall",
                        lambda command, exc: reported.append((command, str(exc))))
    awt_events.dispatch(holder, "mouse_moved", awt_listener.MouseEvent(source=holder))
    assert len(reported) == 1
    assert reported[0][0] == "_Holder.mouse_moved"
    assert "a thing this port has not got" in reported[0][1]


def test_a_wiring_error_is_not_swallowed(monkeypatch):
    """`ui/screen_grabber._wait`'s rule, #603's: AWT catches every `Throwable` and this
    catches the one class that means *PyFiji has not built this*. A `TypeError` out of a
    listener is a defect in this port and reporting it as ij1's silence is the one answer
    ADR 0018 §3 exists to avoid."""
    holder = _Holder()

    class _Broken:
        def focus_gained(self, event):
            raise TypeError("wired wrong")

    holder.add_focus_listener(_Broken())
    monkeypatch.setattr(executer, "report_shortfall",
                        lambda command, exc: pytest.fail("reported a wiring error"))
    with pytest.raises(TypeError):
        awt_events.dispatch(holder, "focus_gained",
                            awt_listener.FocusEvent(source=holder))


# ---------------------------------------------------------------------------
# 2. The six registries, the twenty callbacks, and who has them
# ---------------------------------------------------------------------------

def test_every_callback_belongs_to_exactly_one_registry():
    """`_OWNER` is derived from `CALLBACKS`, so the two cannot disagree; what this asserts
    is that the tables between them cover the five AWT interfaces without overlap."""
    names = [c for cbs in awt_listener.CALLBACKS.values() for c in cbs]
    assert len(names) == len(set(names))
    assert set(awt_listener._OWNER) == set(names)
    assert sorted(awt_listener.CALLBACKS) == sorted(
        ["focus", "key", "mouse", "mouse_motion", "mouse_wheel", "window"])
    # The interface sizes, which are the JDK's and not a choice here.
    assert [len(awt_listener.CALLBACKS[k]) for k in
            ("mouse", "mouse_motion", "key", "window", "mouse_wheel", "focus")] == \
        [5, 2, 3, 7, 1, 2]


@pytest.mark.parametrize("module,klass", [
    ("pyfiji.ij1.image_canvas", "ImageCanvas"),
    ("pyfiji.ij1.image_window", "ImageWindow"),
    ("pyfiji.ui.image_window", "ImageWindow"),
])
def test_all_six_registries_are_on_every_holder(module, klass):
    """Three implementations of one protocol, and `addListeners:169-174` needs three of the
    six on a canvas and three on a window — but all six go on both, because the JDK gives
    all six to every `Component` and a registry present only where somebody has used one
    would measure this port's history rather than AWT's contract."""
    import importlib

    holder = getattr(importlib.import_module(module), klass)
    for kind in awt_listener.CALLBACKS:
        assert hasattr(holder, f"add_{kind}_listener"), kind
        assert hasattr(holder, f"remove_{kind}_listener"), kind


def test_the_harness_window_answers_the_same_protocol():
    """`command_survey._Window` is the third implementation and the one every committed cell
    is driven through, so `addListeners:172-174` has to reach it. Its own docstring calls
    this the fourth call it has had to grow, after `close()` (#501) and `get_canvas()`
    (#527)."""
    assert issubclass(cs._Window, awt_listener.ListenerRegistries)
    for name in ("bounds", "set_location", "to_front"):
        assert callable(getattr(cs._Window, name)), name


# ---------------------------------------------------------------------------
# 3. Qt into AWT, driven with real Qt events
# ---------------------------------------------------------------------------

def _press(x, y, button=Qt.LeftButton, modifiers=Qt.NoModifier):
    return QMouseEvent(QEvent.MouseButtonPress, QPointF(x, y), QPointF(x, y),
                       button, button, modifiers)


def test_a_qmouseevent_becomes_a_component_relative_awt_event():
    """`getX()`/`getY()` are the component's pixels and so is `QMouseEvent.position()`.

    The conversion's whole content is the narrowing to AWT's `int` and the button map, and
    the entry `DISAGREEMENTS` files this under says the origins **agree** — which is worth
    asserting, because a port that assumed they did not would have added an offset.
    """
    holder = _Holder()
    event = awt_events.mouse_event(holder, _press(12.7, 30.2), click_count=1)
    assert (event.x, event.y) == (12, 30)
    assert event.source is holder
    assert event.button == awt_listener.BUTTON1
    assert event.click_count == 1


def test_awts_button_two_is_the_middle_one():
    """AWT numbered the buttons as a 1995 three-button mouse had them, so `BUTTON2` is the
    middle and `BUTTON3` is the right. A port mapping them by ordinal would send every right
    click to the middle-button arm."""
    holder = _Holder()
    assert awt_events.mouse_event(
        holder, _press(0, 0, Qt.RightButton)).button == awt_listener.BUTTON3
    assert awt_events.mouse_event(
        holder, _press(0, 0, Qt.MiddleButton)).button == awt_listener.BUTTON2
    assert awt_listener.BUTTON2 == 2 and awt_listener.BUTTON3 == 3


def test_a_move_carries_no_button_and_a_click_count_of_zero():
    """AWT's own values for a `mouseMoved`/`mouseDragged`, which is why `click_count`
    defaults to 0 and not to 1."""
    holder = _Holder()
    move = QMouseEvent(QEvent.MouseMove, QPointF(4, 5), QPointF(4, 5),
                       Qt.NoButton, Qt.LeftButton, Qt.NoModifier)
    event = awt_events.mouse_event(holder, move)
    assert event.button == awt_listener.NOBUTTON
    assert event.click_count == 0


def test_the_wheel_arrives_with_awts_sign_and_not_qts():
    """The first of the three entries marked *changes an answer*.

    AWT's `getWheelRotation()` is **positive toward the user** and Qt's `angleDelta().y()`
    is positive the other way. `Orthogonal_Views.mouseWheelMoved:928` adds the rotation
    straight to `crossLoc.y`, so a port that passed Qt's sign through would move the
    crosshair the wrong way on every notch. `ui/canvas.py:228` had already made this
    inversion by hand for the pan arm, which is where the sign was first measured.
    """
    holder = _Holder()
    up = QWheelEvent(QPointF(0, 0), QPointF(0, 0), QPoint(0, 0), QPoint(0, 120),
                     Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False)
    down = QWheelEvent(QPointF(0, 0), QPointF(0, 0), QPoint(0, 0), QPoint(0, -120),
                       Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False)
    assert awt_events.wheel_event(holder, up).wheel_rotation == -1
    assert awt_events.wheel_event(holder, down).wheel_rotation == 1


def test_the_five_key_codes_a_listener_body_reads_are_translated():
    """The third entry marked *changes an answer*: `Qt.Key_Escape` is `0x01000000` and
    `VK_ESCAPE` is 27, so a port comparing Qt's number against AWT's constant would never
    reach `keyPressed:820`'s `dispose()`. The four arrows are the same story for
    `:826-829`.

    Printable ASCII needs no row and is asserted to need none — `Qt.Key_A` is `0x41`, which
    is `VK_A`, which is why `VK_FOR_QT` is five rows and not two hundred.
    """
    holder = _Holder()

    def code(key, text=""):
        return awt_events.key_event(
            holder, QKeyEvent(QEvent.KeyPress, key, Qt.NoModifier, text)).key_code

    assert code(Qt.Key_Escape) == awt_listener.VK_ESCAPE == 27
    assert [code(k) for k in (Qt.Key_Left, Qt.Key_Up, Qt.Key_Right, Qt.Key_Down)] == \
        [awt_listener.VK_LEFT, awt_listener.VK_UP, awt_listener.VK_RIGHT,
         awt_listener.VK_DOWN]
    assert code(Qt.Key_A, "a") == 65 == int(Qt.Key_A)
    assert set(awt_events.VK_FOR_QT) == {Qt.Key_Escape, Qt.Key_Left, Qt.Key_Up,
                                         Qt.Key_Right, Qt.Key_Down}


def test_a_key_that_produces_no_character_carries_awts_char_undefined():
    """`keyPressed` carries a code and `CHAR_UNDEFINED`; `keyTyped` carries a char and
    `VK_UNDEFINED`. Filling both on all three is how a port makes
    `Editor.java:1135`'s `getKeyChar()=='\\n'` fire on the press as well as the release."""
    holder = _Holder()
    arrow = awt_events.key_event(
        holder, QKeyEvent(QEvent.KeyPress, Qt.Key_Left, Qt.NoModifier, ""))
    assert arrow.key_char == awt_listener.CHAR_UNDEFINED
    typed = awt_events.key_event(
        holder, QKeyEvent(QEvent.KeyPress, Qt.Key_A, Qt.NoModifier, "a"))
    assert typed.key_char == "a"


def test_the_four_keyboard_modifier_bits_are_awts_extended_masks():
    """`getModifiersEx()`'s four, and the button bits are declared absent rather than
    guessed at — nothing in this tree reads one and `MouseEvent.button` is the question ij1
    actually asks."""
    assert awt_events.modifiers(Qt.ShiftModifier | Qt.ControlModifier) == (
        awt_listener.SHIFT_DOWN_MASK | awt_listener.CTRL_DOWN_MASK)
    assert awt_events.modifiers(Qt.AltModifier) == awt_listener.ALT_DOWN_MASK
    assert awt_events.modifiers(Qt.NoModifier) == 0
    assert "button" in awt_events.DISAGREEMENTS["modifier masks"]


# ---------------------------------------------------------------------------
# 4. The disagreements, as a set
# ---------------------------------------------------------------------------

def test_every_disagreement_is_a_sentence_and_three_change_an_answer():
    """Read off the dict rather than out of prose. A count written beside the thing that
    derives it is `CLAUDE.md`'s own cautionary case, and `tools/prose_pins.py` matches
    digits — so the module docstring names the three and states no total."""
    assert len(awt_events.DISAGREEMENTS) >= 10
    for name, reason in awt_events.DISAGREEMENTS.items():
        assert isinstance(reason, str) and len(reason) > 40, name
    changes = [n for n, r in awt_events.DISAGREEMENTS.items()
               if r.startswith("changes an answer")]
    assert sorted(changes) == ["key codes", "move split", "wheel sign"]


def test_the_two_unreconciled_disagreements_are_the_two_the_docstring_names():
    """`mouseClicked` and `mouseExited`-under-a-drag are declared rather than synthesised,
    and the module docstring is where the argument is. Both named entries exist, and
    `mouseClicked`'s claim — that the one body in this tree is empty — is checked against
    the pinned source rather than restated."""
    java = (ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij" / "plugin"
            / "Orthogonal_Views.java").read_text(encoding="utf-8").split("\n")
    assert "public void mouseClicked(MouseEvent e) {" in java[641]
    assert java[642].strip() == "}"
    assert "mouseClicked" in awt_events.DISAGREEMENTS
    assert "mouseExited under a drag" in awt_events.DISAGREEMENTS


# ---------------------------------------------------------------------------
# 5. The row, driven by synthetic events
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def main(app):
    """**One** `MainWindow` for the whole module, and the reason is a process-wide trap.

    `ui/main_window.MainWindow.__init__` connects `self.marshal.show_image` to its own
    `_open_shown_image`, and the `Marshal` is a process singleton — so a second
    `MainWindow` built in the same pytest process leaves **two** slots on that signal, and
    one `ImagePlus.show()` then runs `open_image` twice. The second run reads
    `previous = imp.get_window()`, finds the window the first run just made, and
    `replace_previous_window:433` closes it (`ImageWindow.java:125`).

    That is only reachable from a test, because the application builds one window — and it
    is only reachable from a test that goes through `imp.show()` rather than calling
    `open_image` directly, which is what every other Qt test in this tree does. The row
    below is the first to drive a *label* through a real window, so it is the first to meet
    it. Written down here rather than worked around silently: the next test to show an
    image through a second `MainWindow` will see one of its windows close itself.

    Module-scoped is safe against `conftest._fresh_menu_bar`, which drops the menu *bar*
    and the command registry after every test and leaves the widget alone; nothing here
    reads a menu.

    **And one window of this module's own is not enough**, because the accumulation is
    across *modules*: by the time this file runs in the full suite, three other test
    modules have built a `MainWindow` and every one of them is still on that signal. So
    the fixture disconnects the slot entirely and connects this window alone, then
    disconnects itself on the way out — which leaves the signal **empty** for whatever runs
    next, so the next module's window is the only one on it. That is a repair of
    process-wide state in the shape `conftest`'s `_no_leaked_*` fixtures already use, and
    it is here rather than in `conftest` because this is the one module that needs it: a
    fixture that silently fixed it for everybody would hide the trap from the next person
    to meet it.
    """
    from pyfiji.ui.command_thread import marshal
    from pyfiji.ui.main_window import MainWindow

    window = MainWindow()
    bus = marshal()
    try:
        bus.show_image.disconnect()
    except RuntimeError:
        pass                            # nothing was connected, which is also fine
    bus.show_image.connect(window._open_shown_image)
    yield window
    try:
        bus.show_image.disconnect(window._open_shown_image)
    except RuntimeError:
        pass


def _window(main):
    """One real `ui/image_window.ImageWindow` over a small stack, not shown."""
    import numpy as np

    from pyfiji.ij1.image_plus import ImagePlus

    imp = ImagePlus("qt.tif", np.zeros((3, 16, 12), np.uint8))
    return main.open_image(imp, show=False), imp


def test_the_qt_handlers_split_a_move_into_awts_two_callbacks(main):
    """`ui/canvas.py:mouseMoveEvent`, the second entry marked *changes an answer*.

    Qt delivers one `mouseMoveEvent` whichever buttons are down and AWT delivers
    `mouseDragged` from one interface and `mouseMoved` from another. `Orthogonal_Views`
    implements both and its `mouseMoved:815-816` is empty, so a port that dispatched the
    wrong one would move the crosshair under a pointer with no button held.

    Driven through the real widget, with a real `QMouseEvent`, so the split is asserted
    where it is made.
    """
    win, _imp = _window(main)
    spy = _Spy()
    win.canvas.state.add_mouse_motion_listener(spy)
    held = QMouseEvent(QEvent.MouseMove, QPointF(2, 3), QPointF(2, 3),
                       Qt.NoButton, Qt.LeftButton, Qt.NoModifier)
    free = QMouseEvent(QEvent.MouseMove, QPointF(2, 3), QPointF(2, 3),
                       Qt.NoButton, Qt.NoButton, Qt.NoModifier)
    win.canvas.mouseMoveEvent(held)
    win.canvas.mouseMoveEvent(free)
    assert [callback for _, callback, _ in spy.seen] == ["mouse_dragged", "mouse_moved"]
    assert all(event.source is win.canvas.state for _, _, event in spy.seen)


def test_the_canvas_runs_its_own_body_before_the_chain(main):
    """AWT's order, and `ImageCanvas.<init>:105` is why it is not a choice.

    The canvas registers *itself* before any plug-in can, so ij1's own handler is listener
    zero. `_pressed`'s three `return`s are each a return out of `ImageCanvas.mousePressed`
    alone — the multicaster calls the next listener regardless — which is the reason that
    body is a separate method from the Qt handler.
    """
    win, _imp = _window(main)
    seen = []
    spy = _Spy()
    win.canvas.state.add_mouse_listener(spy)
    win.canvas._pressed = lambda e: seen.append(("own", len(spy.seen)))
    win.canvas.mousePressEvent(_press(1, 1))
    # The body ran, and it ran while the chain had delivered nothing.
    assert seen == [("own", 0)]
    assert [c for _, c, _ in spy.seen] == ["mouse_pressed"]


def test_a_custom_roi_canvas_starts_no_selection_and_still_dispatches(main):
    """`ImageCanvas.mousePressed:1161-1162` — `setCustomRoi`'s whole effect.

    `if (customRoi && imp.getOverlay()!=null) return;` is a return out of ij1's own handler,
    so the plug-in that set the flag still gets the press. That is the statement which makes
    a drag on an orthogonal view move the crosshair instead of rubber-banding a rectangle,
    and the `return` being inside `_pressed` rather than inside `mousePressEvent` is what
    keeps both halves true.
    """
    from pyfiji.ij1.roi import Roi

    win, imp = _window(main)
    imp.overlay = [Roi(0, 0, 4, 4)]
    win.canvas.state.set_custom_roi(True)
    spy = _Spy()
    win.canvas.state.add_mouse_listener(spy)
    win.canvas.mousePressEvent(_press(5, 5))
    assert win.canvas._drag_from is None                           # :1162, no anchor
    assert [c for _, c, _ in spy.seen] == ["mouse_pressed"]


def test_a_wheel_over_the_canvas_is_retargeted_to_the_window(main):
    """`Container.dispatchEventImpl` walks a `MOUSE_WHEEL` up to the first ancestor with a
    wheel listener and **rebuilds the event with that ancestor as its source**.

    That retarget is the only reason `Orthogonal_Views.mouseWheelMoved:927` can ask
    `e.getSource().equals(xz_image.getWindow())` about a flick the pointer made over a
    canvas. Qt does not propagate a handled `wheelEvent`, so the walk is one line in
    `ui/canvas.py` and the source is named rather than inherited.
    """
    win, _imp = _window(main)
    spy = _Spy()
    win.add_mouse_wheel_listener(spy)
    win.canvas.wheelEvent(QWheelEvent(
        QPointF(1, 1), QPointF(1, 1), QPoint(0, 0), QPoint(0, 120),
        Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False))
    assert len(spy.seen) == 1
    _, callback, event = spy.seen[0]
    assert callback == "mouse_wheel_moved"
    assert event.source is win and event.wheel_rotation == -1


def test_a_key_over_the_window_reaches_the_canvass_registry(main):
    """The divergence `ui/image_window.keyPressEvent` names, asserted.

    `Orthogonal_Views.java:171` registers its `KeyListener` on the **canvas**, and in ij1
    the canvas holds the focus — `focusGained:937`'s `canvas.requestFocus()` is there to
    make it so. `ui/canvas.Canvas` sets no focus policy, so a key over an image window
    arrives at the window, and dispatching to the canvas's registry from there is what makes
    `:171` reachable at all. The window's own key registry is dispatched too and is empty on
    every window in this tree, because `addKeyListener(ij)` is the body above and not a
    subscription.
    """
    win, _imp = _window(main)
    on_canvas, on_window = _Spy("canvas"), _Spy("window")
    win.canvas.state.add_key_listener(on_canvas)
    win.add_key_listener(on_window)
    win.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Escape, Qt.NoModifier, ""))
    assert [c for _, c, _ in on_canvas.seen] == ["key_pressed"]
    assert on_canvas.seen[0][2].key_code == awt_listener.VK_ESCAPE
    assert [c for _, c, _ in on_window.seen] == ["key_pressed"]


def test_the_close_box_dispatches_window_closing_before_the_row_runs(main, monkeypatch):
    """The one handler whose chain runs **before** ij1's own body, and the reason is stated.

    Everywhere else the widget's body is listener zero, which is AWT's order. Here the body
    runs `File ▸ Close`, which flushes the image and tears the window down, and
    `Orthogonal_Views.windowClosing:904-907` calls `dispose` — which needs the image still
    to be there.
    """
    from pyfiji.ij1 import executer as ex

    win, _imp = _window(main)
    order = []

    class _Watcher:
        def window_closing(self, event):
            order.append(("listener", win.imp is not None))

    win.add_window_listener(_Watcher())
    monkeypatch.setattr(ex, "do_command", lambda name: order.append(("body", name)))

    class _Accepts:
        def accept(self):
            pass

    win.closeEvent(_Accepts())
    assert order == [("listener", True), ("body", "Close")]


def test_a_click_opens_three_real_qt_windows(main):
    """**#525's rule**: a row runs when a *click* reaches it, and a click shows a window.

    Everything else in this file and in `tests/test_orthogonal_views.py` is driven through
    `command_survey`'s windowless harness, which is what lets a committed cell be asserted
    at all — and what that harness cannot witness is whether `ui/` could build anything
    (`command_survey.precondition`'s `show` has the whole argument, and CONTEXT.md's
    thirty-fifth caution is the incident it was written for). So this one drives the label
    through a real `MainWindow`, and asserts what only a widget can answer: three Qt
    windows exist, the two derived ones carry real `ui/image_window.ImageWindow`s, and the
    listener subscriptions `updateViews:293-295` makes landed on their canvases.

    **The crosshair is on the source and the slice is 1**, which is the one thing here that
    differs from the harness run — and it is ij1's. `arrangeWindows:321` compares the
    window's origin against `xyX`/`xyY`, which `:42` initialises to **0**, and a window
    opened with `show=False` is at `(0, 0)`: the test compares equal, the whole method is a
    no-op, and `:346`'s `setSlice(getNSlices()/2)` never runs. A user cannot produce that —
    `ImageWindow`'s cascade starts beside the main window — and this test can, which is why
    it asserts it rather than working around it.
    """
    import numpy as np

    from pyfiji.ij1 import image_plus
    from pyfiji.ij1.window_manager import WindowManager

    # The module-scoped window has opened one image per Qt test above and
    # `WindowManager`'s list is process-wide, so the assertion below would read six
    # bystanders. `cs.precondition` resets it for the same reason.
    WindowManager.reset()
    imp = image_plus.ImagePlus(
        "qt.tif", np.arange(5 * 16 * 12, dtype=np.uint8).reshape(5, 16, 12))
    main.open_image(imp, show=False)
    WindowManager.set_current_image(imp)
    executer.run(LABEL)

    plugin = ov.Orthogonal_Views.instance
    assert plugin is not None
    assert [i.title for i in WindowManager.images] == ["qt.tif", "YZ 6", "XZ 8"]
    from pyfiji.ui.image_window import ImageWindow

    for image in (plugin.xz_image, plugin.yz_image):
        assert isinstance(image.get_window(), ImageWindow)
        # `:293-295`, on a canvas that did not exist when `addListeners` ran.
        assert image.get_canvas().listeners("mouse") == (plugin,)
        assert image.get_canvas().get_custom_roi() is True       # :296, :308
    assert [r.name for r in imp.overlay] == [ov.CROSS]           # exec:764
    assert imp.current_slice == 1                                # see the docstring


@pytest.fixture
def running(tmp_path):
    """`Orthogonal Views` run on specimen a, with the live plug-in instance."""
    cs.precondition("a", tmp_path / "a")
    executer.run(LABEL)
    plugin = ov.Orthogonal_Views.instance
    assert plugin is not None
    return plugin


def test_the_six_registries_hold_the_plugin_after_a_click(running):
    """`addListeners:169-174`, asserted on the objects ij1 registers them on.

    Three on the XY canvas and three on its window, plus — and this is the half
    `addListeners` does not do — three more on **each** derived canvas, from
    `updateViews:293-295` and `:305-307`. Nine canvas subscriptions for one object, which is
    what lets `mouseDragged:660-671` tell three windows apart by `getSource()`.
    """
    canvas = running.imp.get_canvas()
    for kind in ("mouse", "mouse_motion", "key"):
        assert canvas.listeners(kind) == (running,), kind
    for kind in ("window", "mouse_wheel", "focus"):
        assert running.imp.get_window().listeners(kind) == (running,), kind
    for image in (running.xz_image, running.yz_image):
        for kind in ("mouse", "mouse_motion", "key"):
            assert image.get_canvas().listeners(kind) == (running,), kind


def test_a_synthetic_drag_on_the_xy_canvas_moves_the_crosshair(running):
    """`mouseDragged:660-661`, through the registry rather than by calling the method.

    The crosshair is `canvas.getCursorLoc()` — the canvas's own `xMouse`/`yMouse`, which
    `ui/canvas.py:_moved` wrote one handler earlier — so the event's own coordinates reach
    nothing on this arm, and that is what the assertion has to respect: the cursor is moved
    on the canvas and then the drag is dispatched.

    And the redraw follows: `:687`'s `update()` reaches `exec`, which re-titles both output
    images off the new point. `XZ <y>` and `YZ <x>` is the whole of how they are named.
    """
    canvas = running.imp.get_canvas()
    canvas.x_mouse, canvas.y_mouse = 10, 41
    canvas.dispatch("mouse_dragged", awt_listener.MouseEvent(source=canvas, x=10, y=41))
    assert running.cross_loc == [10, 41]
    assert running.xz_image.title == "XZ 41"
    assert running.yz_image.title == "YZ 10"


def test_a_synthetic_drag_on_the_xz_canvas_changes_the_slice(running):
    """`mouseDragged:662-670` — the derived view's vertical position **is** the slice.

    `z = round(pos/az)` and `slice = z+1` unflipped, so dragging to row 5 of the XZ view
    selects slice 6 of the source. `az` is 1.0 on specimen a, which is what makes the
    arithmetic readable here; the calibrated specimens are graded by the reference.
    """
    xz_canvas = running.xz_image.get_canvas()
    xz_canvas.x_mouse, xz_canvas.y_mouse = 20, 5
    xz_canvas.dispatch("mouse_dragged",
                       awt_listener.MouseEvent(source=xz_canvas, x=20, y=5))
    assert running.cross_loc[0] == 20
    assert running.imp.current_slice == 6                          # :666, :670


def test_both_arms_of_the_wheel_handler_are_unreachable_in_ij1(running):
    """`mouseWheelMoved:927-930` tests for two windows nothing ever subscribes it to.

    This object is a `MouseWheelListener` on exactly one window — `addListeners:173`'s
    `win`, the **XY** one — and the two arms are for the XZ and YZ windows.
    `updateViews:293-295`/`:305-307` give the derived **canvases** key, mouse and
    mouse-motion listeners and give nothing a wheel listener. So a notch over the source
    reaches `:932`'s bare `update()` and a notch over either derived window reaches this
    method not at all.

    The matching evidence is in the teardown: `dispose:604`/`:618` remove a wheel listener
    from each derived window, two no-ops on subscriptions that were never made.

    Asserted as what it is — the registries are empty and the crosshair does not move —
    rather than by calling the method, because calling it would be measuring a transcription
    against itself.
    """
    before = list(running.cross_loc)
    for image in (running.xz_image, running.yz_image):
        assert image.get_window().listeners("mouse_wheel") == ()
    window = running.imp.get_window()
    assert window.listeners("mouse_wheel") == (running,)           # :173
    window.dispatch("mouse_wheel_moved",
                    awt_listener.MouseWheelEvent(source=window, wheel_rotation=3))
    assert running.cross_loc == before                             # neither :928 nor :930


def test_the_wheel_body_still_does_what_ij1_wrote_when_it_is_handed_its_own_source():
    """The arms themselves, driven by hand, because nothing can drive them through a click.

    Two statements, and the one that matters is the **sign**: `crossLoc.y += rotation` with
    AWT's convention, which `ui/awt_events.wheel_event` is what supplies. Driven on a bare
    instance rather than through a registry, so the test says plainly that it is grading the
    body and not the reach — `test_both_arms_of_the_wheel_handler_are_unreachable_in_ij1` is
    the reach.
    """
    import numpy as np

    from pyfiji.ij1 import image_plus

    plugin = ov.Orthogonal_Views()
    plugin.cross_loc = [10, 20]
    plugin.done = True                                             # so `update` is a no-op
    plugin.xz_image = image_plus.ImagePlus("XZ", np.zeros((4, 4), np.uint8))
    plugin.yz_image = image_plus.ImagePlus("YZ", np.zeros((4, 4), np.uint8))

    class _Win:
        def __init__(self, imp):
            self.imp = imp

    plugin.xz_image.win = _Win(plugin.xz_image)
    plugin.yz_image.win = _Win(plugin.yz_image)
    plugin.mouse_wheel_moved(awt_listener.MouseWheelEvent(
        source=plugin.xz_image.win, wheel_rotation=3))
    assert plugin.cross_loc == [10, 23]                            # :928
    plugin.mouse_wheel_moved(awt_listener.MouseWheelEvent(
        source=plugin.yz_image.win, wheel_rotation=-2))
    assert plugin.cross_loc == [8, 23]                             # :930


def test_escape_over_the_canvas_disposes_the_views(running):
    """`keyPressed:818-822`, dispatched through the canvas's key registry.

    In ij1 that registry is reached because the canvas holds the focus —
    `focusGained:937`'s `canvas.requestFocus()` is there to make it so. In this port the
    window holds the keys and `ui/image_window.keyPressEvent` dispatches to the canvas's
    registry, which is the divergence that file names; either way `:171` is what the key
    arrives at.
    """
    beeps = []
    from pyfiji.ij1.ij import IJ

    original = IJ.beep_listener
    IJ.beep_listener = lambda: beeps.append(1)
    try:
        canvas = running.imp.get_canvas()
        canvas.dispatch("key_pressed", awt_listener.KeyEvent(
            source=canvas, key_code=awt_listener.VK_ESCAPE))
    finally:
        IJ.beep_listener = original
    assert beeps == [1]                                            # :821
    assert ov.Orthogonal_Views.instance is None                    # :635
    assert cs.snapshot()["nimg"] == "2"


def test_a_shifted_arrow_reaches_the_nudge_only_because_nothing_presses_shift(running):
    """`keyPressed:823-832` is live, reads false, and is written out rather than inlined.

    `IJ.shiftKeyDown()` is false for every gesture this port can make — `IJ.setKeyDown` has
    no caller, which `ij1/ij.py` names — so the arm is unreachable from a click and the
    crosshair does not move. Patching the one read is what makes it reachable, and that is
    the measure of how far the arm is from working: one function.
    """
    canvas = running.imp.get_canvas()
    before = list(running.cross_loc)
    canvas.dispatch("key_pressed", awt_listener.KeyEvent(
        source=canvas, key_code=awt_listener.VK_LEFT))
    assert running.cross_loc == before

    from pyfiji.ij1.ij import IJ

    original = type(IJ).shift_key_down
    type(IJ).shift_key_down = lambda self: True
    try:
        canvas.dispatch("key_pressed", awt_listener.KeyEvent(
            source=canvas, key_code=awt_listener.VK_LEFT))
    finally:
        type(IJ).shift_key_down = original
    assert running.cross_loc == [before[0] - 1, before[1]]          # :826


def test_a_held_space_bar_turns_every_drag_into_nothing(running):
    """`mouseDragged:658-659`, the pan guard, and the same shape as the shift arm: a live
    read of a flag nothing in this port sets. In ij1 a held space bar scrolls the image and
    a crosshair that moved under one would fight the scroll."""
    canvas = running.imp.get_canvas()
    canvas.x_mouse, canvas.y_mouse = 3, 4
    from pyfiji.ij1.ij import IJ

    original = type(IJ).space_bar_down
    type(IJ).space_bar_down = lambda self: True
    try:
        canvas.dispatch("mouse_dragged",
                        awt_listener.MouseEvent(source=canvas, x=3, y=4))
    finally:
        type(IJ).space_bar_down = original
    assert running.cross_loc != [3, 4]


def test_the_press_snapshots_the_source_rectangle_the_release_compares_against(running):
    """`mousePressed:653` and `mouseReleased:693`, the pair that scrolls the two views when
    the user pans the source.

    `clone()` is why the snapshot is a copy: `get_src_rect` hands back the canvas's own
    mutable list, so a reference would track the pan and leave the release comparing a
    rectangle with itself.
    """
    canvas = running.imp.get_canvas()
    canvas.dispatch("mouse_pressed", awt_listener.MouseEvent(source=canvas))
    assert running.starting_src_rect == list(canvas.get_src_rect())
    canvas.src_rect[0] += 2                                        # a pan, by hand
    assert running.starting_src_rect != list(canvas.get_src_rect())


def test_the_release_scrolls_the_two_views_by_the_pan_the_press_did_not_see(running):
    """`mouseReleased:693-720`, and the half of it that is a PyFiji decision.

    ij1's `getSrcRect()` hands back the canvas's own `Rectangle`, so `yzSrcRect.y += dy` at
    `:705` **scrolls the view**. This port's `get_src_rect` returns a 4-tuple copy — that is
    `image_canvas.ImageCanvas`' own split, the field being a list and the accessor not — so
    the three writing sites have to reach `canvas.src_rect` and the one comparing site keeps
    the accessor. A transcription that used the accessor everywhere would compile, run, and
    scroll nothing; this pair of events is the only thing that can tell.
    """
    canvas = running.imp.get_canvas()
    canvas.dispatch("mouse_pressed", awt_listener.MouseEvent(source=canvas))
    yz_before = list(running.yz_image.get_canvas().src_rect)
    xz_before = list(running.xz_image.get_canvas().src_rect)
    canvas.src_rect[0] += 3                                        # the user scrolled x
    canvas.src_rect[1] += 5                                        # and y
    canvas.dispatch("mouse_released", awt_listener.MouseEvent(source=canvas))
    # `:705` moves YZ by dy and `:715` moves XZ by dx, each clamped to its own image.
    assert running.yz_image.get_canvas().src_rect[1] == min(
        yz_before[1] + 5, running.yz_image.height - yz_before[3])
    assert running.xz_image.get_canvas().src_rect[0] == min(
        xz_before[0] + 3, running.xz_image.width - xz_before[2])


def test_the_zoom_rows_are_intercepted_before_the_executer_runs_them(running):
    """`commandExecuting:862-880` — a `CommandListener` returning `None` swallows the row.

    That is how `Image ▸ Zoom ▸ In [+]` over the source zooms about the **crosshair**
    instead of about the pointer. The registry it arrives through is `Executer`'s, which
    #538 built; `addListeners:176` is the subscription and this landing is what finally put
    a body on the far side of it.

    **Three of the four arms are driven here and the fourth is named.** `:866-880` ends in
    `ic.zoomIn(x, y)`, which reaches `image_canvas.can_enlarge` and asks the window for its
    insets — a reading `command_survey._Window` has no screen to make, which is why
    `Image ▸ Zoom`'s own eight rows are driven against `image_window.ImageWindow` in
    `tests/test_zoom.py`. The arm's *dispatch* is what this file is about and the arms that
    choose it are all here.
    """
    from pyfiji.ij1.window_manager import WindowManager

    assert running in executer._command_listeners                  # :176
    assert running.command_executing("Measure") == "Measure"       # :894
    WindowManager.set_current_image(running.xz_image)
    assert running.command_executing("In") == "In"                 # :883
    assert running.sync_zoom is False                              # :882, and permanently
    # `:886-890` — flipping the XZ view is a row this class swallows and redraws itself.
    before = running.flip_xz
    assert running.command_executing("Flip Vertically") is None    # :890
    assert running.flip_xz is not before                           # :888
    WindowManager.set_current_image(running.yz_image)
    assert running.command_executing("Flip Vertically") == "Flip Vertically"   # :892
