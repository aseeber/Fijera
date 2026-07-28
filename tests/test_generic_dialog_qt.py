"""The Qt half of `GenericDialog`: the widgets, the measurer, and the modal hop.

Separate from `tests/test_generic_dialog.py` because that file must not need Qt — its
measurer is a table of GDI advances, so nothing in it can pass by Qt agreeing with
itself. This file is where the two are tied together, and where ADR 0009's deferred
question — a modal dialog from a command thread — gets its assertion.

Nothing here is `show()`n. `exec()` is driven and dismissed programmatically, so the
suite still puts no window on anyone's screen, which is conftest's standing rule.
"""
from __future__ import annotations

import threading

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QEventLoop, Qt, QTimer                    # noqa: E402
from PySide6.QtGui import QFontInfo, QFontMetrics                    # noqa: E402
from PySide6.QtWidgets import (QApplication, QComboBox, QLabel,      # noqa: E402
                               QLineEdit, QPushButton, QWidget)

from pyfiji.ij1 import generic_dialog as gd                          # noqa: E402
from pyfiji.ij1 import macro                                         # noqa: E402
from pyfiji.ij1.ij import IJ                                         # noqa: E402
from pyfiji.ui import command_thread                                 # noqa: E402
from pyfiji.ui import generic_dialog as gdui                         # noqa: E402
from pyfiji.ui.fonts import ij_font                                  # noqa: E402

from tests.test_generic_dialog import (GDI_ADVANCE_12, METHODS,      # noqa: E402
                                       measure, zprojection)

#: What `docs/wayfinder/stackwin-widgets.tsv` records for the ZProjection dialog,
#: client-relative: the boxes every widget must land in.
EXPECTED = [
    ("Label", QLabel, 23, 5, 71, 23),
    ("TextField", QLineEdit, 94, 5, 52, 23),
    ("Label", QLabel, 23, 31, 71, 23),
    ("TextField", QLineEdit, 94, 31, 52, 23),
    ("Label", QLabel, 0, 62, 94, 23),
    ("Choice", QComboBox, 94, 63, 132, 22),
    ("Panel", QWidget, 115, 105, 111, 23),
]


@pytest.fixture(autouse=True)
def _clean(app):
    saved = gd.show_listener
    macro.reset()
    command_thread._marshal = None
    yield
    gd.show_listener = saved
    macro.reset()
    command_thread._marshal = None


@pytest.fixture
def real_arial(app):
    """Skip loudly rather than measure a substituted face.

    `conftest` explains why the suite is not forced offscreen: without a font
    database every advance here would be a fallback's, and the whole file would pass
    while measuring nothing.
    """
    info = QFontInfo(ij_font(gdui.DIALOG_FONT_SIZE))
    if info.family() not in ("Arial", "Liberation Sans", "Helvetica"):
        pytest.skip(f"Dialog 12 resolved to {info.family()!r}, not Arial")
    return info


def qt_dialog(app):
    d = zprojection()
    return d, gdui.Ij1Dialog(d)


# ------------------------------------------------------------------ the measurer

def test_qt_measures_what_gdi_measures(app, real_arial):
    """The one claim the whole seam rests on, and it is *not* general.

    The AWT peers size themselves from GDI's advances. Qt's `horizontalAdvance` is
    byte-for-byte those at 12 px — every string the two dialogs use — which is what
    makes `QFontMetrics` a legitimate stand-in for the peer's measuring stick.

    At 10 px they diverge by a pixel on three of four sample strings, which is why
    `docs/wayfinder/awt-peer-metrics.tsv`'s sweep showed a pad of 13 there and why
    this is pinned to one size rather than asserted as a property of Qt.
    """
    m = gdui.measurer()
    mismatches = [(s, m(s), want) for s, want in GDI_ADVANCE_12.items()
                  if m(s) != want]
    assert mismatches == []


def test_the_measurer_is_the_font_generic_dialog_actually_gets(app, real_arial):
    """`GenericDialog` takes the ImageJ frame's font (`:107-108`) rather than choosing
    one, and ADR 0001 pins `gui.scale` at 1.0, so 12 px is the only size reachable."""
    assert gdui.DIALOG_FONT_SIZE == 12
    assert QFontMetrics(ij_font(12)).horizontalAdvance("Cancel") == 39


def test_the_client_size_is_the_same_through_qt_as_through_gdi(app, real_arial):
    """Corroboration rather than repetition: `tests/test_generic_dialog.py` reaches
    226x128 from GDI's table, and this reaches it from live Qt metrics. Two measuring
    sticks, one answer, and neither is the other's source."""
    d = gd.GenericDialog("ZProjection", gdui.measurer())
    d.add_numeric_field("Start slice:", 1, 0)
    d.add_numeric_field("Stop slice:", 17, 0)
    d.add_choice("Projection type", METHODS, METHODS[1])
    d._add_buttons()
    assert d.layout() == (226, 128)
    assert d.frame_size() == (262, 187)


# -------------------------------------------------------------------- the widgets

def test_every_widget_lands_in_fijis_box(app, real_arial):
    """The dialog on screen, against the dialog Fiji showed. Client-relative, because
    Qt's `QDialog` client area *is* its geometry — Windows' decoration is outside it,
    which is the same reason the client size is the comparable number."""
    d, dlg = qt_dialog(app)
    assert (dlg.width(), dlg.height()) == (226, 128)
    for cell, (kind, cls, x, y, w, h) in zip(d.cells, EXPECTED):
        widget = dlg._widgets[id(cell)]
        assert cell.kind == kind
        assert isinstance(widget, cls), f"{kind} became a {type(widget).__name__}"
        assert (widget.x(), widget.y(), widget.width(), widget.height()) == \
            (x, y, w, h), kind


def test_the_choice_widget_gets_the_screen_height_not_the_layout_one(app, real_arial):
    """22 on screen, 21 in the arithmetic. A widget built from `cell.h` would be a
    row short of Fiji, and the layout using `screen_h` would put it at y=62 instead
    of 63 — so the two numbers have to stay apart in both directions."""
    d, dlg = qt_dialog(app)
    choice = d.cells[5]
    assert (choice.h, choice.screen_h) == (21, 22)
    assert dlg._widgets[id(choice)].height() == 22
    assert choice.y == 63


def test_the_buttons_are_children_of_the_panel_and_not_of_the_dialog(app, real_arial):
    """`showDialog` adds a `Panel` and puts the buttons in it (`:1515-1546`), which is
    why the measurement records them at `depth=1` with panel-relative coordinates. A
    flat build would place them 115 px to the left."""
    d, dlg = qt_dialog(app)
    panel = dlg._widgets[id(d.cells[-1])]
    buttons = [w for w in panel.children() if isinstance(w, QPushButton)]
    assert len(buttons) == 2
    assert [b.text() for b in buttons] == [gd.OK_LABEL, gd.CANCEL_LABEL]
    assert [(b.x(), b.y(), b.width()) for b in buttons] == [(5, 0, 43), (53, 0, 53)]
    for b in buttons:
        assert b.parent() is panel


def test_ok_comes_before_cancel_because_that_is_the_windows_branch(app, real_arial):
    """`:1533-1538` — OK, No, Cancel, Help on Windows and the reverse everywhere
    else. ADR 0001 pins this arm, and the measured TSV agrees: OK at x=5."""
    d, dlg = qt_dialog(app)
    panel = dlg._widgets[id(d.cells[-1])]
    buttons = sorted((w for w in panel.children() if isinstance(w, QPushButton)),
                     key=lambda b: b.x())
    assert buttons[0].text() == gd.OK_LABEL


def test_the_choice_opens_on_max_intensity(app, real_arial):
    """The team's `.zproject.method=1` reaching the screen. A PyFiji reading no
    preferences would show `Average Intensity`."""
    d, dlg = qt_dialog(app)
    box = dlg._widgets[id(d.cells[5])]
    assert box.count() == 6
    assert box.currentText() == "Max Intensity"
    assert box.currentIndex() == 1


def test_ok_is_the_default_button(app, real_arial):
    """Asserted rather than assumed: `QPushButton` has `autoDefault` in a dialog, so
    it is easy to *believe* Return works. ij1 binds Return to OK explicitly
    (`:1781-1785`), and this pins that PyFiji's does too."""
    d, dlg = qt_dialog(app)
    assert dlg._ok.isDefault()
    assert dlg._ok.text() == gd.OK_LABEL


def test_the_background_is_left_to_the_platform(app, real_arial):
    """The measured background is `SystemColor.control` — Windows' own — and
    `GenericDialog` only assigns it under `Prefs.blackCanvas`, which this team does
    not set. So neither AWT nor PyFiji picks a colour, and a forced literal RGB here
    would replace a value that tracks the user's theme with one that does not."""
    d, dlg = qt_dialog(app)
    assert not dlg.autoFillBackground()
    assert dlg.styleSheet() == ""


# ------------------------------------------------------------------- reading back

def test_typing_in_a_field_reaches_get_next_number(app, real_arial):
    """The whole round trip: the widget's text lands on the cell at dismissal, and
    `get_next_number` reads the cell. It has to happen *before* `accept()`, because
    the widgets die with the dialog and the command reads afterwards."""
    d, dlg = qt_dialog(app)
    dlg._widgets[id(d.cells[1])].setText("4")
    dlg._widgets[id(d.cells[3])].setText("9")
    dlg._widgets[id(d.cells[5])].setCurrentIndex(3)
    dlg._ok_clicked()
    assert d.was_oked and not d.was_canceled
    assert d.get_next_number() == 4.0
    assert d.get_next_number() == 9.0
    assert d.get_next_choice_index() == 3


def test_cancelling_leaves_the_values_alone_and_says_so(app, real_arial):
    """`actionPerformed` sets `wasCanceled` and disposes (`:1704-1708`); the command
    returns before reading anything, so an edit made before Cancel must not be read
    back as though it had been accepted."""
    d, dlg = qt_dialog(app)
    dlg._widgets[id(d.cells[1])].setText("99")
    dlg._cancel_clicked()
    assert d.was_canceled and not d.was_oked
    assert d.get_next_number() == 1.0            # the default, not 99


def test_escape_cancels_and_clears_the_escape_flag(app, real_arial):
    """`:1786-1788`. The `IJ.resetEscape()` is the part worth having: a command that
    polls `IJ.escape_pressed()` after its dialog must not see one left over from
    dismissing it — every transcribed loop in PyFiji polls that flag (ADR 0009)."""
    d, dlg = qt_dialog(app)
    IJ._escape_pressed = True                # what a real Escape sets, IJ.java:1120
    assert IJ.escape_pressed() is True       # the control: it was set before
    dlg.keyPressEvent(_key(Qt.Key_Escape))
    assert d.was_canceled
    assert IJ.escape_pressed() is False


def test_control_w_cancels_where_qt_would_not(app, real_arial):
    """`:1789-1792`. Qt binds Escape and Return by itself; Ctrl+W it does not, so
    this one is a real addition rather than a restatement of Qt's default —
    `CONTEXT.md`'s twelfth caution, applied before writing the line."""
    d, dlg = qt_dialog(app)
    dlg.keyPressEvent(_key(Qt.Key_W, Qt.ControlModifier))
    assert d.was_canceled


def test_return_accepts(app, real_arial):
    d, dlg = qt_dialog(app)
    dlg._widgets[id(d.cells[1])].setText("7")
    dlg.keyPressEvent(_key(Qt.Key_Return))
    assert d.was_oked
    assert d.get_next_number() == 7.0


def test_closing_the_window_is_a_cancel(app, real_arial):
    """`windowClosing` disposes without OK-ing (`:1846-1848`), so the title-bar X
    must not read as acceptance — the difference between cancelling a projection and
    running one."""
    d, dlg = qt_dialog(app)
    dlg.close()
    assert d.was_canceled and not d.was_oked


def _key(key, mods=Qt.NoModifier):
    from PySide6.QtGui import QKeyEvent
    from PySide6.QtCore import QEvent
    return QKeyEvent(QEvent.KeyPress, key, mods)


# --------------------------------------------------- the modality, ADR 0009's gap

@pytest.fixture
def answered(monkeypatch):
    """Substitute `run_modal` with a caller that answers the dialog and returns.

    **Nothing in the suite may call `exec()`**: it shows a window and then waits for a
    person, so a test reaching it *hangs* rather than fails — which `CONTEXT.md` has
    now met three times, and every time the durable fix was upstream rather than a
    timeout in the runner. Substituting here still exercises the whole hop: the emit,
    the `Event`, the real `Ij1Dialog` build, the widget edit and the read-back. The
    only thing stubbed is Qt's own nested loop, which is not ours to test.
    """
    def make(text="5", index=None, cancel=False, order=None, boom=False):
        def fake_run_modal(dlg):
            if order is not None:
                order.append("answered")
            if boom:
                raise RuntimeError("exploded inside the modal run")
            if cancel:
                dlg._cancel_clicked()
                return 0
            dlg._widgets[id(dlg.gd.cells[1])].setText(text)
            if index is not None:
                dlg._widgets[id(dlg.gd.cells[5])].setCurrentIndex(index)
            dlg._ok_clicked()
            return 1
        monkeypatch.setattr(gdui, "run_modal", fake_run_modal)
    return make


def test_show_dialog_runs_the_dialog_inside_the_emit_on_the_gui_thread(
        app, real_arial, answered):
    """ADR 0009's synchronous entry point — `executer.run`, `IJ.run`, the suite.

    The Marshal's `AutoConnection` delivers a same-thread emit **directly**, so the
    dialog is built, answered and finished *inside* `show_dialog`, and the `Event` is
    already set when the wait is reached. That is AWT's `setVisible(true)` exactly, and
    it is why there is no second code path for the two entry points.

    The ordering list is the assertion. Were the connection queued instead, `wait()`
    on the GUI thread would never be reached past a slot that had not run — which is
    the deadlock this arrangement exists to avoid.
    """
    gdui.install(None)
    order = ["before"]
    answered(text="5", index=3, order=order)
    d = zprojection()
    d.show_dialog()
    order.append("after")
    assert order == ["before", "answered", "after"]
    assert d.was_oked and not d.was_canceled
    assert d.get_next_number() == 5.0
    d.reset_counters()
    assert d.get_next_choice_index() == 3


def test_the_same_thread_emit_is_delivered_directly_and_not_queued(app):
    """The property the test above depends on, asserted where it cannot deadlock.

    A queued emit would sit in the receiver's queue until the loop ran, so `seen`
    would still be empty here. This is the one-line version of the claim, kept
    separate so that a regression in Qt's connection type fails *this* test with an
    empty list rather than hanging the one above.
    """
    m = command_thread.marshal()
    seen = []
    m.dialog.connect(lambda payload: seen.append(payload))
    d = zprojection()
    m.dialog.emit((d, {"done": threading.Event()}))
    assert seen and seen[0][0] is d


def test_show_dialog_blocks_a_worker_while_the_gui_thread_runs_it(
        app, real_arial, answered):
    """ADR 0009's threaded entry point — every menu click, via `executer.do_command`.

    The emit is cross-thread, so Qt queues it and the worker parks on the `Event`
    while the GUI thread does the work. The load-bearing assertion is that the worker
    is **still alive and waiting** at the moment the dialog is being answered: a
    worker that had already returned would mean `show_dialog` never blocked, which is
    the whole bug this mechanism exists to prevent, and a test that only checked the
    final value would pass anyway.
    """
    gdui.install(None)
    state = {}
    d = zprojection()

    def fake_run_modal(dlg):
        state["worker_alive_while_dialog_up"] = t.is_alive()
        state["worker_returned_early"] = state.get("returned", False)
        dlg._widgets[id(dlg.gd.cells[1])].setText("8")
        dlg._ok_clicked()
        return 1

    def worker():
        d.show_dialog()
        state["returned"] = True
        state["value"] = d.get_next_number()

    import unittest.mock
    with unittest.mock.patch.object(gdui, "run_modal", fake_run_modal):
        t = threading.Thread(target=worker, daemon=True)
        t.start()
        spins = 0
        while t.is_alive() and spins < 500:
            QApplication.processEvents(QEventLoop.AllEvents, 10)
            spins += 1
        t.join(timeout=3)
    assert not t.is_alive(), "the worker never woke: the Event was not set"
    assert state["worker_alive_while_dialog_up"] is True
    assert state["worker_returned_early"] is False
    assert state["value"] == 8.0


def test_a_throw_inside_the_modal_run_still_wakes_the_worker(
        app, real_arial, answered):
    """The `finally` in `_open`, which is load-bearing rather than hygiene.

    Without it a failure leaves the command thread parked for the rest of the session
    with no window on screen to explain why — indistinguishable from a command that is
    merely slow. The dialog is also marked cancelled, so the command returns rather
    than reading half-answered fields.
    """
    gdui.install(None)
    answered(boom=True)
    d = zprojection()
    box = {"done": threading.Event()}
    with pytest.raises(RuntimeError):
        gdui._open((d, box))
    assert box["done"].is_set()
    assert d.was_canceled and not d.was_oked


def test_cancelling_through_the_hop_reaches_the_command(app, real_arial, answered):
    """`wasCanceled` is what every ij1 command checks on the line after `showDialog`
    — `ZProjector.run2` returns immediately on it (`ZProjector.java:160`) — so it has
    to survive the round trip and not just the button click."""
    gdui.install(None)
    answered(cancel=True)
    d = zprojection()
    d.show_dialog()
    assert d.was_canceled and not d.was_oked
    assert d.get_next_number() == 1.0        # the default, untouched


def test_install_wires_both_ends(app):
    """Asserted on identity so a rename cannot leave the listener unset while the
    signal is still connected — which would look like a dialog that never opens."""
    gdui.install(None)
    assert gd.show_listener is gdui._show


def test_the_dialog_seam_is_a_marshal_signal_like_the_others(app):
    """It belongs on the Marshal for the same reason the other six do — and it is the
    only one that runs *backwards*, asking the UI a question rather than telling it
    something. `test_the_same_thread_emit_is_delivered_directly_and_not_queued` above
    pins the delivery semantics that makes the asking work."""
    m = command_thread.marshal()
    assert hasattr(m, "dialog")
    assert "dialog" in [s.name().data().decode() for s in
                        (m.metaObject().method(i) for i in
                         range(m.metaObject().methodCount()))
                        if s.methodType() == s.methodType().Signal]
