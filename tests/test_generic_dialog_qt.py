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
                               QLineEdit, QPlainTextEdit, QPushButton,
                               QRadioButton, QWidget)

from pyfiji.ij1 import generic_dialog as gd                          # noqa: E402
from pyfiji.ij1 import macro                                         # noqa: E402
from pyfiji.ij1.ij import IJ                                         # noqa: E402
from pyfiji.ui import command_thread                                 # noqa: E402
from pyfiji.ui import generic_dialog as gdui                         # noqa: E402
from pyfiji.ui.fonts import ij_font                                  # noqa: E402

from tests.test_generic_dialog import (GDI_ADVANCE_10,               # noqa: E402
                                       GDI_ADVANCE_12, METHODS, measure,
                                       zprojection)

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


# ------------------------------------------------------------------ the text area

def text_area_dialog():
    """A dialog `arrange_grid` can lay out **and** that has a text area in it.

    Neither of `addTextAreas`' two running callers is one: every row of `Convolve...`'
    dialog spans both columns and `Calibrate...`' panel is wider than its two, so both
    reach `arrange_grid`'s column-growth raise on a click
    (`docs/wayfinder/column-growth-rows.md`). Without this fixture the `"TextArea"` arm of
    `_widget_for` would be a **false green**: built, and unreachable from any test that
    lays a dialog out.

    So the columns are made wide enough here on purpose — a 40-column `addStringField`
    puts a single-span `Label` and a `REMAINDER` field on one row, and the two text areas
    are 132 px each — and the dialog is this file's invention rather than a row's. That is
    said out loud because every other dialog in this file is one ij1 builds.
    """
    d = gd.GenericDialog("Calibrate...", gdui.measurer())
    d.add_string_field("A rather long label for the first column:", "Gray Value", 40)
    d.add_text_areas("1\n2\n3", "4\n5\n6", 3, 14)
    d._add_buttons()
    d.layout()
    return d


def test_a_text_area_cell_becomes_a_plain_text_edit_at_the_measured_size(app, real_arial):
    """`java.awt.TextArea` (`GenericDialog.java:841`, `:847`) and the three statements
    that make it one rather than a rich-text widget.

    The size is `awt-peer-metrics.tsv`'s and not Qt's: `text_area_size(3, 14)` is
    `14*8 + 20` by `3*16 + 20`, and the widget is given that box by `setGeometry` like
    every other cell in this port — Qt's own sizing never enters it.
    """
    d = text_area_dialog()
    dlg = gdui.Ij1Dialog(d)
    areas = dlg.findChildren(QPlainTextEdit)
    assert len(areas) == 2
    assert [a.toPlainText() for a in areas] == ["1\n2\n3", "4\n5\n6"]
    assert [(a.width(), a.height()) for a in areas] == [(132, 68), (132, 68)]
    for a in areas:
        assert a.lineWrapMode() == QPlainTextEdit.NoWrap, "AWT clips, it does not wrap"
        assert a.horizontalScrollBarPolicy() == Qt.ScrollBarAlwaysOff
        assert a.verticalScrollBarPolicy() == Qt.ScrollBarAlwaysOff
    dlg.deleteLater()


def test_what_the_user_types_reaches_get_next_text_and_a_listener_reaches_the_widget(
        app, real_arial):
    """Both directions of the seam, which is what `_caller_action` brackets a listener
    with: `_read_back` folds the widget's text onto the `Cell` (where `getNextText`
    reads it) and `_write_back` pushes a listener's write back out (which is what
    `Convolver.open` and `Calibrator.open` do to a dialog already packed)."""
    d = text_area_dialog()
    dlg = gdui.Ij1Dialog(d)
    first, second = dlg.findChildren(QPlainTextEdit)

    first.setPlainText("7 8 9")
    dlg._read_back()
    d.reset_counters()
    assert d.get_next_text() == "7 8 9"
    assert d.get_next_text() == "4\n5\n6"

    d.get_text_area2().text = "from a listener"
    dlg._write_back()
    assert second.toPlainText() == "from a listener"
    dlg.deleteLater()


def test_enter_does_not_ok_a_dialog_that_has_a_text_area(app, real_arial):
    """`GenericDialog.java:1781`'s middle clause — `keyCode==VK_ENTER && textArea1==null`
    — which #562 made reachable for the first time.

    Two halves, because Qt can OK on Return by **two** routes: the dialog's own
    `keyPressEvent` and `QDialog`'s default-button activation. The first is swallowed and
    the second is never armed, which is why `_ok.setDefault` is conditional.
    """
    from PySide6.QtGui import QKeyEvent

    with_area = gdui.Ij1Dialog(text_area_dialog())
    assert with_area._ok.isDefault() is False
    press = QKeyEvent(QKeyEvent.KeyPress, Qt.Key_Return, Qt.NoModifier)
    with_area.keyPressEvent(press)
    assert with_area.gd.was_oked is False and with_area.gd.was_canceled is False
    with_area.deleteLater()

    # The control: the same key on a dialog with no text area is ij1's OK.
    plain = gdui.Ij1Dialog(zprojection())
    assert plain._ok.isDefault() is True
    plain.keyPressEvent(QKeyEvent(QKeyEvent.KeyPress, Qt.Key_Return, Qt.NoModifier))
    assert plain.gd.was_oked is True
    plain.deleteLater()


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


# ---------------------------------------------------------------------------
# The Import dialog's five new widget kinds (#40)
# ---------------------------------------------------------------------------

def import_qt(app):
    """The Import dialog through live Qt — geometry from `QFontMetrics`, not the table.

    So the 550x376 client is reached twice from two independent measuring sticks, the
    same corroboration `test_the_client_size_is_the_same_through_qt_as_through_gdi`
    gives the ZProjection one.
    """
    from pyfiji.ij1 import folder_opener, prefs

    prefs.set(prefs.IMPORT_SEQUENCE_DIR, import_dir())
    built = {}
    saved = gd.measurer
    gd.show_listener = lambda d: built.setdefault("gd", d)
    gd.measurer = gdui.measurer
    try:
        folder_opener.FolderOpener().show_dialog()
    finally:
        gd.measurer = saved
    d = built["gd"]
    return d, gdui.Ij1Dialog(d)


def test_qt_measures_what_gdi_measures_at_ten_px_too(app, real_arial):
    """`IJ.font10` is the second size a dialog reaches, so the seam's one claim has to
    hold there as well — and it is a *different* claim from the 12 px one.

    `docs/agents/measuring.md` records that **Java2D** and GDI disagree by a pixel at
    10 px; that is what made the peer sweep read a pad of 13. Qt is not Java2D, and
    against GDI's own `GetTextExtentPoint32W` it agrees here as it does at 12.
    """
    m = gdui.measurer()
    mismatches = [(s, m(s, ("SansSerif", 10)), want)
                  for s, want in GDI_ADVANCE_10.items() if m(s, ("SansSerif", 10)) != want]
    assert mismatches == []


def test_the_import_dialogs_client_is_the_same_through_qt(app, real_arial):
    """550x376 from live Qt metrics, against the GDI table's own 550x376."""
    d, _ = import_qt(app)
    assert d.client_size == (550, 376)


def test_every_import_widget_is_the_class_and_box_the_layout_asked_for(app, real_arial):
    """27 widgets, each at its cell's geometry — including the two panels' children.

    The classes matter as much as the boxes: a `Checkbox` cell that built a `QLabel`
    would land in the right rectangle and be unusable.
    """
    from PySide6.QtWidgets import QCheckBox

    d, dlg = import_qt(app)
    want = {"Label": QLabel, "TextField": QLineEdit, "Choice": QComboBox,
            "Checkbox": QCheckBox, "Panel": QWidget, "Button": QPushButton}
    seen = 0
    for cell in _every(d.cells):
        w = dlg._widgets[id(cell)]
        assert isinstance(w, want[cell.kind]), cell
        assert (w.x(), w.y(), w.width(), w.height()) == (
            cell.x, cell.y, cell.w, cell.screen_h), cell
        seen += 1
    assert seen == 27


def test_the_hint_labels_get_font10_and_dark_gray(app, real_arial):
    """`addMessage(text, IJ.font10, Color.darkGray)` — both arguments, on screen.

    A palette entry rather than a stylesheet, so the assertion is on the palette: a
    stylesheet would also have disabled the platform style for the subtree, which is
    the look this dialog is deliberately inheriting.
    """
    from PySide6.QtGui import QPalette

    d, dlg = import_qt(app)
    hints = [c for c in _every(d.cells) if c.fill == gd.HORIZONTAL]
    assert len(hints) == 2
    for hint in hints:
        w = dlg._widgets[id(hint)]
        assert w.font().pixelSize() == 10
        assert w.palette().color(QPalette.WindowText).getRgb()[:3] == (64, 64, 64)
        assert w.height() == 21
    # And every other widget keeps the dialog's own 12.
    others = [c for c in _every(d.cells) if c.fill != gd.HORIZONTAL]
    assert all(dlg._widgets[id(c)].font().pixelSize() == 12 for c in others)


def test_the_checkboxes_carry_their_measured_states(app, real_arial):
    """Ticked, clear, clear — and the first one is ticked because
    `staticSortFileNames` initialises to `true` (`FolderOpener.java:23`), not because
    the dialog says so."""
    d, dlg = import_qt(app)
    boxes = [c for c in _every(d.cells) if c.kind == "Checkbox"]
    assert [(c.text, dlg._widgets[id(c)].isChecked()) for c in boxes] == [
        ("Sort names numerically", True),
        ("Use virtual stack", False),
        ("Open as separate images", False)]


def test_ticking_a_checkbox_reaches_get_next_boolean(app, real_arial):
    """The read-back, through the widget — the same shape as
    `test_typing_in_a_field_reaches_get_next_number` and the reason `_read_back` exists
    at all."""
    d, dlg = import_qt(app)
    boxes = [c for c in _every(d.cells) if c.kind == "Checkbox"]
    dlg._widgets[id(boxes[1])].setChecked(True)      # Use virtual stack
    dlg._ok_clicked()
    d.reset_counters()
    assert [d.get_next_boolean() for _ in range(3)] == [True, True, False]


def test_the_read_back_reaches_the_field_inside_the_directory_panel(app, real_arial):
    """The bug the recursion fixes, asserted from the outside.

    `addDirectoryField` reparents its `TextField` into a `Panel`, so the directory is a
    *child* cell. A flat walk of `gd.cells` read back every other field and silently
    kept the remembered path — which is the one value the whole command is about, and
    the one a Browse or a drop writes.
    """
    d, dlg = import_qt(app)
    field = d.string_field[0]
    assert field not in d.cells                       # it lives inside the panel
    dlg._widgets[id(field)].setText("D:/elsewhere/")
    dlg._ok_clicked()
    d.reset_counters()
    assert d.get_next_string() == "D:/elsewhere/"


def test_the_string_fields_accept_a_dropped_path_and_the_numeric_ones_do_not(
        app, real_arial, tmp_path):
    """`TextDropTarget.drop` (`GenericDialog.java:2008-2015`), with ij1's separator rule.

    A directory that **exists** gains a trailing `/`; a file does not, and neither does
    a path that is not there. Driven by synthesising the drop rather than by dragging,
    which is what a test can do — the gesture is Qt's, the rule is ij1's.
    """
    from PySide6.QtCore import QMimeData, QPoint, QUrl
    from PySide6.QtGui import QDropEvent

    d, dlg = import_qt(app)

    def drop(widget, text):
        mime = QMimeData()
        mime.setText(text)
        e = QDropEvent(QPoint(1, 1), Qt.CopyAction, mime,
                       Qt.LeftButton, Qt.NoModifier)
        widget.dropEvent(e)

    folder = tmp_path / "slices"
    folder.mkdir()
    plain = tmp_path / "one.tif"
    plain.write_bytes(b"x")

    dir_field = dlg._widgets[id(d.string_field[0])]
    drop(dir_field, str(folder))
    assert dir_field.text() == str(folder) + "/"      # :2012-2013
    drop(dir_field, str(plain))
    assert dir_field.text() == str(plain)             # a file gets nothing
    drop(dir_field, "Z:/not/there")
    assert dir_field.text() == "Z:/not/there"         # nor does a missing path

    # A file-URL drop, which is what Explorer actually delivers to Qt. `toLocalFile`
    # hands back forward slashes where the text form is the native `\` — a difference
    # in the payload, not in ij1's rule, so the separator is normalised before
    # comparing rather than asserted twice.
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(folder))])
    dir_field.dropEvent(QDropEvent(QPoint(1, 1), Qt.CopyAction, mime,
                                   Qt.LeftButton, Qt.NoModifier))
    assert dir_field.text().replace("\\", "/") == str(folder).replace("\\", "/") + "/"

    # The numeric fields are plain QLineEdits — no `dropEvent` override at all.
    assert not isinstance(dlg._widgets[id(d.number_field[0])], gdui.PathLineEdit)
    assert isinstance(dir_field, gdui.PathLineEdit)


def test_browse_opens_a_directory_chooser_titled_the_way_ij1_titles_it(
        app, real_arial, monkeypatch):
    """`"Select " + label minus its trailing colon` (`GenericDialog.java:2032-2037`),
    seeded from the field, and the chosen path written back into it.

    `QFileDialog.getExistingDirectory` is substituted rather than shown: it is a modal
    OS-ish dialog that waits for a person, which is the same reason `run_modal` is
    behind a name.
    """
    d, dlg = import_qt(app)
    calls = []

    def fake(parent, title, start):
        calls.append((title, start))
        return "E:/chosen"

    monkeypatch.setattr(gdui.QFileDialog, "getExistingDirectory",
                        staticmethod(fake))
    panel = [c for c in d.cells if c.kind == "Panel" and c.children
             and c.children[-1].browse is not None][0]
    dlg._widgets[id(panel.children[-1])].click()
    assert calls == [("Select Dir", import_dir())]
    assert dlg._widgets[id(d.string_field[0])].text() == "E:/chosen"


def test_browse_leaves_the_field_alone_when_the_chooser_is_cancelled(
        app, real_arial, monkeypatch):
    """`if (path!=null)` (`:2054`) — a cancelled chooser must not blank the path."""
    d, dlg = import_qt(app)
    monkeypatch.setattr(gdui.QFileDialog, "getExistingDirectory",
                        staticmethod(lambda *a: ""))
    panel = [c for c in d.cells if c.kind == "Panel" and c.children
             and c.children[-1].browse is not None][0]
    dlg._widgets[id(panel.children[-1])].click()
    assert dlg._widgets[id(d.string_field[0])].text() == import_dir()


def test_help_hands_the_url_to_the_shell_and_makes_no_request(app, real_arial):
    """`showHelp` (`:1917-1929`) runs `BrowserLauncher.open`, which asks the OS to open
    the user's default browser. Neither ij1 nor PyFiji opens a socket.

    **This asserted `QDesktopServices.openUrl`'s argument until
    [#158](https://github.com/aseeber/PyFiji/issues/158)**, which built the class ij1 actually
    calls. So what is asserted now is ij1's own command line — `rundll32
    url.dll,FileProtocolHandler <url>` (`BrowserLauncher.java:92`) — and the URL is one field of
    it rather than the whole claim. Nothing leaves the machine because
    `conftest._no_launch_off_this_suite` replaces the performer for the whole suite; that is
    also the only way this can be a test.
    """
    from pyfiji.ij1 import folder_opener, outside

    d, dlg = import_qt(app)
    help_button = [w for c in _every(d.cells)
                   if c.kind == "Button" and c.text == gd.HELP_LABEL
                   for w in [dlg._widgets[id(c)]]][0]
    help_button.click()
    handoff, = outside.HANDOFFS
    assert handoff.argv == ("rundll32", "url.dll,FileProtocolHandler", folder_opener.HELP_URL)
    assert handoff.argv[-1] == "http://imagej.net/ij/docs/menus/file.html#seq1"
    assert handoff.waits is True, "ij1 waits here too, and on a MacroRunner thread"
    # And it neither accepts nor cancels the dialog, unlike the other three buttons.
    assert d.was_oked is False and d.was_canceled is False


def test_help_with_an_html_url_refuses_by_name(app, real_arial):
    """The other arm of `showHelp` (`:1918-1923`) builds an `ij.gui.HTMLDialog` instead
    of launching anything. No built dialog passes one; the raise is what a future
    caller meets instead of a browser window titled `<html>`."""
    d = zprojection(buttons=False)
    d.add_help("<html>Some help</html>")
    d._add_buttons()
    d.layout()
    dlg = gdui.Ij1Dialog(d)
    with pytest.raises(Exception) as e:
        dlg._help_clicked()
    assert "HTMLDialog" in str(e.value)


def test_an_empty_help_url_gives_a_button_that_does_nothing(app, real_arial):
    """ij1's own documented case: *"If url is an empty String, pressing the Help button
    does nothing"* (`:1909-1910`). So the button exists and is inert **by design**,
    which is the one place inertness is faithful rather than a silent divergence."""
    d = zprojection(buttons=False)
    d.add_help("")
    d._add_buttons()
    d.layout()
    dlg = gdui.Ij1Dialog(d)
    assert [c.text for c in d.cells[-1].children][-1] == gd.HELP_LABEL
    dlg._help_clicked()                       # no raise, no navigation


def _every(cells):
    for cell in cells:
        yield cell
        yield from _every(cell.children)


def import_dir():
    """What the Dir field actually shows: the stored path **plus a separator**.

    `addDirectoryField` runs `IJ.addSeparator` first (`:335`), and the stored path has
    no `\\` in it, so ij1 appends `/` rather than `File.separator` — the two-flavour
    rule `ij.add_separator` records. Imported rather than duplicated so the two test
    files cannot disagree about what makes the field 444 px.
    """
    from pyfiji.ij1.ij import add_separator
    from tests.test_generic_dialog import REDACTED_DIR
    return add_separator(REDACTED_DIR)


def test_the_import_command_runs_end_to_end_through_the_installed_application(
        app, monkeypatch, real_arial, tmp_path):
    """The whole production path for `Image Sequence...`, with nothing substituted but
    Qt's nested loop — `install`'s measurer, the Marshal hop, the real widgets, the
    read-back through a reparented field, and `run`'s refusal.

    This is the shape `CONTEXT.md`'s twenty-second caution asks for. Every live bug #39
    found was a path only tests had driven, and #40's own three near-misses were the
    same: the units branch that raised on `""`, the missing measurer, and a read-back
    that skipped the one field inside a panel. A test that builds the dialog itself
    would have missed all three.
    """
    from pyfiji.ij1 import executer, folder_opener, prefs
    from pyfiji.ui import generic_dialog as gdui_mod
    from pyfiji.ui.main_window import MainWindow

    # Real PGMs, because #41 made the command open what the dialog names: a `b"x"`
    # placeholder would now reach the reader and be skipped as a non-image.
    for name in ("a.pgm", "b.pgm"):
        (tmp_path / name).write_bytes(b"P5\n2 1\n255\n\x07\x09")
    prefs.set(prefs.IMPORT_SEQUENCE_DIR, str(tmp_path))

    MainWindow()                        # installs the measurer and the show listener
    assert gd.measurer is gdui_mod.measurer

    chosen = str(tmp_path) + "/"
    seen = {}

    def fake_run_modal(dlg):
        seen["client"] = dlg.gd.client_size
        seen["count"] = dlg._widgets[id(dlg.gd.string_field[2])].text()
        dlg._widgets[id(dlg.gd.string_field[0])].setText(chosen)
        dlg._widgets[id(dlg.gd.string_field[1])].setText(".pgm")
        dlg._widgets[id(dlg.gd.checkbox[1])].setChecked(True)   # Use virtual stack
        dlg._ok_clicked()
        return 1

    monkeypatch.setattr(gdui, "run_modal", fake_run_modal)
    with pytest.raises(Exception) as e:
        executer.run("Image Sequence...")

    # The dialog was real: it counted the folder and it was Fiji's own size for a path
    # this long. 25 columns, not 60 — a short remembered path gives a narrower dialog,
    # which `add_directory_field`'s docstring says and this is the case that shows it.
    assert seen["count"] == "2"
    assert seen["client"][1] == 376                     # height does not depend on it
    # And every answer reached the command, including the one inside the Browse panel.
    # `Use virtual stack` is what this asserts through now: #40 refused the whole
    # opening, so any answer would have shown up in that message; #41 opens the folder,
    # so the surviving refusal has to be one of the four that are still unbuilt, and
    # the ticked checkbox is the one that proves the panel's field was read as well.
    msg = str(e.value)
    assert "Use virtual stack" in msg
    # The sentence names `VirtualStack.getProcessor` and not `FilePlanes` as of
    # [#581](https://github.com/aseeber/PyFiji/issues/581), which built
    # `ij1/virtual_stack.py` — the flat half only, where a folder wants the names arm.
    # Asserted on the method, because the bare class is now transcribed and a claim at
    # class granularity would read to `claim_audit` as a paid debt.
    assert "VirtualStack.getProcessor" in msg
    assert "forced on by" not in msg     # the checkbox itself, not the separate-images
    assert folder_opener.HELP_URL not in msg


# ---------------------------------------------------------------------------
# addFileField's Browse, whose arm does more than change which dialog appears (#103)
# ---------------------------------------------------------------------------
def file_field_dialog(app, label="Mapping JSON file:", default="D:/runs/spots.json",
                      door="file"):
    """A one-row dialog with a real file field, built through live Qt.

    Hand-built rather than taken from a command, because no PyFiji command has an
    `addFileField` row yet: the four that want one are smFRETanalyzer's, which is
    [#102](https://github.com/aseeber/PyFiji/issues/102)'s plugin contract. The
    geometry is the reference's already (`docs/wayfinder/file-field-widgets.tsv`), so
    what these tests are for is the *click*.
    """
    d = gd.GenericDialog("browse", gdui.measurer())
    field = (d.add_file_field(label, default) if door == "file"
             else d.add_directory_field(label, default))
    # `_add_buttons` before `layout`, which is the order `show_dialog` uses — and
    # `Ij1Dialog` requires it: the constructor ends `self._ok.setDefault(True)`, so a
    # dialog with no button row cannot be built at all. The panel is 111 px inside a
    # wider client, so it moves the height and nothing else.
    d._add_buttons()
    d.layout()
    return d, gdui.Ij1Dialog(d), field


def browse_button(d, dlg):
    """The `Browse` widget — found by `Cell.browse`, so OK/Cancel cannot match."""
    panel = [c for c in d.cells if c.kind == "Panel" and c.children
             and c.children[-1].browse is not None][0]
    return dlg._widgets[id(panel.children[-1])]


@pytest.fixture
def file_picks(monkeypatch):
    """Substitute `ui/open_dialog.run_open`, the way `tests/test_open_dialog.py` does.

    The file arm of `BrowseButtonListener` goes through the whole of `OpenDialog`, so
    this is the same seam #61 built and the same thing it cannot witness: no shell
    dialog appears, so nothing here says the window would have looked like Fiji's.
    What it witnesses is everything on both sides of it.
    """
    from pyfiji.ij1 import open_dialog
    from pyfiji.ui import open_dialog as open_dialog_ui

    state: dict = {"calls": [], "answer": None}

    def stub(parent, title, directory, file_name):
        # One joined path back, which is what `QFileDialog.getOpenFileName` returns and
        # what `split_picked` exists to take apart — not the `(dir, name)` pair
        # `FileDialog` reports. Getting that backwards is the first thing this fixture
        # got wrong.
        state["calls"].append((title, directory, file_name))
        return state["answer"]

    open_dialog.reset()
    monkeypatch.setattr(open_dialog_ui, "run_open", stub)
    open_dialog_ui.install(None)
    yield state
    open_dialog.reset()


def test_browsing_for_a_file_goes_through_open_dialog_and_not_straight_to_qt(
        app, real_arial, file_picks):
    """`new OpenDialog(dialogTitle, null)` (`:2048`), then `directory + name` (`:2052`).

    Three things the obvious `QFileDialog.getOpenFileName` shortcut would have got wrong,
    and all three are in the one call:

      * the **title** is `"Select "` plus the label minus its colon, so
        `"Mapping JSON file:"` gives `"Select Mapping JSON file"`;
      * the **seed is `null`**, so `OpenDialog` supplies `getDefaultDirectory()` and the
        field's own path is *not* consulted — a file field pointing at `D:/runs` opens
        wherever the application last was; and
      * the path written back is `getDirectory() + getFileName()` concatenated with
        nothing between, because `getDirectory` already ends in the separator.
    """
    from pyfiji.ij1 import open_dialog

    open_dialog.set_default_directory("E:/last/place")
    d, dlg, field = file_field_dialog(app)
    file_picks["answer"] = "E:/chosen/picked.json"
    browse_button(d, dlg).click()

    # `E:\last\place\` and not `E:/last/place/`: the stored default gained its separator
    # from `IJ.addSeparator` (which appends `/` here, because the path has no backslash in
    # it) and then `OpenDialog.open`'s `:174-175` rewrote the slashes, which is the
    # `FileDialog.setDirectory` workaround transcribed rather than tidied. The field's own
    # `D:/runs/spots.json` appears nowhere, which is the claim.
    assert file_picks["calls"] == [
        ("Select Mapping JSON file", "E:\\last\\place\\", None)]
    assert "D:/runs" not in str(file_picks["calls"])
    assert dlg._widgets[id(field)].text() == "E:\\chosen\\picked.json"


def test_a_file_browse_moves_three_statics_where_a_folder_browse_moves_none(
        app, real_arial, file_picks, monkeypatch):
    """The half of `mode` that is not about which window appears — and it is measurable.

    The `dir` arm brackets its chooser with `setDefaultDirectory(field)` /
    `setDefaultDirectory(what it was)` (`:2039-2046`), so nothing is left moved. The
    `file` arm has no such bracket: `OpenDialog`'s constructor calls
    `setDefaultDirectory(dir)` on success (`OpenDialog.java:53-54`), `getDirectory()`
    writes `lastDir` on every call (`:205`) and `getFileName()` writes `lastName` when the
    name is non-null (`:211-214`). So one browse for a file moves where `File ▸ Open...`
    will next point and one browse for a folder deliberately does not.

    Asserted as the pair, because either arm alone reads like an accident.
    """
    from pyfiji.ij1 import open_dialog

    open_dialog.set_default_directory("E:/before")
    before = (open_dialog.get_default_directory(), open_dialog.get_last_directory(),
              open_dialog.get_last_name())
    # `/` and not `\`, because `IJ.addSeparator` appends `File.separator` only when the
    # path already contains one — the two-flavour rule `ij.add_separator` records.
    assert before == ("E:/before/", None, None)

    # The folder arm: Qt's own chooser, and the statics untouched.
    d, dlg, field = file_field_dialog(app, label="Dir:", default="D:/runs/", door="dir")
    monkeypatch.setattr(gdui.QFileDialog, "getExistingDirectory",
                        staticmethod(lambda *a: "E:/folder"))
    browse_button(d, dlg).click()
    assert dlg._widgets[id(field)].text() == "E:/folder"
    assert (open_dialog.get_default_directory(), open_dialog.get_last_directory(),
            open_dialog.get_last_name()) == before

    # The file arm: all three moved. `split_picked` normalises Qt's forward slashes to the
    # platform's, which is what AWT's `FileDialog` reports on each platform and why the
    # values below are backslashed.
    d2, dlg2, field2 = file_field_dialog(app)
    file_picks["answer"] = "E:/chosen/picked.json"
    browse_button(d2, dlg2).click()
    assert dlg2._widgets[id(field2)].text() == "E:\\chosen\\picked.json"
    assert open_dialog.get_default_directory() == "E:\\chosen\\"
    assert open_dialog.get_last_directory() == "E:\\chosen\\"
    assert open_dialog.get_last_name() == "picked.json"


def test_browsing_for_a_file_leaves_the_field_alone_when_cancelled(
        app, real_arial, file_picks):
    """`if (name!=null)` (`:2051`) then `if (path!=null)` (`:2054`) — two guards, one
    outcome: a cancelled chooser must not blank the path the user already had.

    And the asymmetry `open_dialog.py` records is live on the way past: `getDirectory()`
    writes `lastDir` even on a cancel, so a cancelled file browse still moves *one*
    static. Stated here because it looks like a bug and is ij1's.
    """
    from pyfiji.ij1 import open_dialog

    d, dlg, field = file_field_dialog(app)
    file_picks["answer"] = None                    # getFile() came back null
    browse_button(d, dlg).click()

    assert dlg._widgets[id(field)].text() == "D:/runs/spots.json"
    assert open_dialog.get_last_name() is None
    assert open_dialog.get_last_directory() is None       # written, and written as null


def test_an_empty_name_is_not_a_cancel_and_writes_the_directory_back(
        app, real_arial, file_picks):
    """`if (name!=null)` (`:2051`) and not `if (name)` — one character, and reachable here
    where it is not in ij1.

    `FileDialog.getFile()` is either null or a real name, so ij1 cannot produce an empty
    one. PyFiji's seam can: `run_open` hands back a joined path and `split_picked` cuts at
    the last separator, so a pick ending in one gives `name == ""` and
    `directory + name == directory`. The faithful reading writes that directory into the
    field; the truthy reading would treat it as a cancel and leave the field alone.

    Pinned rather than argued, because a mutation to `is not None` survived every other
    test in this file.
    """
    d, dlg, field = file_field_dialog(app)
    file_picks["answer"] = "E:/chosen/"
    browse_button(d, dlg).click()
    assert dlg._widgets[id(field)].text() == "E:\\chosen\\"


def test_the_browse_panels_two_children_are_the_field_and_the_button_on_screen(
        app, real_arial):
    """The reparent, through live Qt: a `QWidget` panel holding a `PathLineEdit` and a
    `QPushButton`, at the reference's own boxes.

    `PathLineEdit` and not a plain `QLineEdit`, because ij1 installs its `DropTarget` in
    `addStringField` (`:308-309`) and so **every** string field has one — including the
    one inside a file panel. So a file field accepts a drop as well as a Browse, which is
    faithful and, for once, useful.
    """
    from PySide6.QtWidgets import QPushButton, QWidget

    d, dlg, field = file_field_dialog(app, label="File:", default=r"C:\a\b.tif")
    panel = d.cells[1]
    assert isinstance(dlg._widgets[id(panel)], QWidget)
    assert isinstance(dlg._widgets[id(field)], gdui.PathLineEdit)
    assert isinstance(dlg._widgets[id(panel.children[-1])], QPushButton)
    # The reference's `file25` boxes, reached through QFontMetrics instead of AWT's.
    assert (panel.w, panel.h) == (255, 23)
    assert (field.x, field.y, field.w, field.h) == (0, 0, 199, 23)
    assert (panel.children[-1].x, panel.children[-1].w) == (199, 56)


# ------------------------------------------------- the radio group, #604

def radio_group_dialog():
    """`macros/Search.txt:23-32` minus the two cells that make it unlayoutable.

    This file's own standing rule, stated by `text_area_dialog` above: a new
    `_widget_for` arm that no test lays out is a **false green**, built and unreachable.
    `"RadioButton"` is that arm as of
    [#604](https://github.com/aseeber/PyFiji/issues/604), and this is the dialog that
    reaches it.

    **`Plugins > Utilities > Search...`'s own dialog cannot be used here, and that is a
    finding rather than an inconvenience.** Its `addMessage` is two lines spanning both
    columns and wider than they are, so it reaches `arrange_grid`'s column-growth
    refusal -- `docs/wayfinder/column-growth-rows.md`, the pass
    [#502](https://github.com/aseeber/PyFiji/issues/502) found seven labels sitting behind
    and gating none of them, because the wall is in front of a **click** and every
    committed cell is a macro-arm cell. `tests/test_search_row.py` asserts that refusal
    directly, so the fact is checked rather than merely avoided; what is dropped here is
    the message and the string field, which leaves the radio group exactly as the macro
    builds it.
    """
    d = gd.GenericDialog("Search", gdui.measurer())
    # One single-span row, for `arrange_grid`'s sake: with nothing but `REMAINDER` cells
    # both columns are zero wide and even the group's own 76 px label overflows them.
    # `Search.txt:24`'s field is 20 columns and its label is one space; this one is the
    # same field with a label long enough to make the two columns wider than the group.
    d.add_string_field("A rather long label for the first column:", "", 20)
    d.set_insets(2, 20, 0)
    d.add_radio_button_group(
        "Search:", ["Macros", "Scripts", "Java", "ImageJ folder", "Choose..."],
        5, 1, "Macros")
    d.set_insets(0, 20, 0)
    d.add_checkbox("Search_contents", True)
    d.add_checkbox("Ignore case", False)
    d._add_buttons()
    d.layout()
    return d


def test_a_radio_group_becomes_five_exclusive_radio_buttons_and_not_five_checkboxes(
        app, real_arial):
    """ADR 0002 splitting what AWT fuses.

    ij1 builds `new Checkbox(item, cg, state)` — **the same class** as an ordinary
    checkbox, drawn round because it has a `CheckboxGroup` — so a port that reused the
    `"Checkbox"` cell kind would lay the group out correctly and draw the wrong widget.
    The two kinds exist to keep `QRadioButton` and `QCheckBox` apart, and this is the
    assertion that says the split reached Qt.

    **Exclusivity is asked for and not inherited.** AWT's `CheckboxGroup` enforces it;
    Qt's `QRadioButton` is auto-exclusive among *siblings with the same parent*, and the
    parent here is the `QWidget` built for the `Panel` cell — the same scope, because
    `addRadioButtonGroup` builds one panel per group and puts nothing else in it. That
    equivalence is the whole of the mapping and it is driven below rather than asserted
    from the documentation.
    """
    d = radio_group_dialog()
    dlg = gdui.Ij1Dialog(d)
    radios = dlg.findChildren(QRadioButton)
    assert [r.text() for r in radios] == [
        "Macros", "Scripts", "Java", "ImageJ folder", "Choose..."]
    assert [r.isChecked() for r in radios] == [True, False, False, False, False]
    # The two real checkboxes are a different widget class, which is the point.
    boxes = [c for c in dlg.findChildren(gdui.QCheckBox)]
    assert sorted(b.text() for b in boxes) == ["Ignore case", "Search contents"]
    assert not any(isinstance(b, QRadioButton) for b in boxes)

    # One parent for the five, so Qt's auto-exclusivity has the group's scope.
    assert len({r.parent() for r in radios}) == 1
    radios[3].setChecked(True)
    assert [r.isChecked() for r in radios] == [False, False, False, True, False]
    dlg.deleteLater()


def test_clicking_a_radio_button_reaches_get_next_radio_button(app, real_arial):
    """The read-back, which is what `macros/Search.txt:37` asks for.

    `ui/generic_dialog._read_back` copies **every** button's state onto its cell, and
    that is what keeps `GenericDialog._selected_radio`'s invariant true: Qt has already
    unchecked the siblings, so the exclusivity arrives with the copy rather than having
    to be re-derived. A read-back that only wrote the checked one would leave the
    previous selection set and `_selected_radio` would answer the first of two.
    """
    d = radio_group_dialog()
    dlg = gdui.Ij1Dialog(d)
    for r in dlg.findChildren(QRadioButton):
        if r.text() == "ImageJ folder":
            r.setChecked(True)
    dlg._read_back()
    assert d.get_next_radio_button() == "ImageJ folder"
    panel = next(c for c in d.cells if c.kind == "Panel" and c.children)
    assert [c.state for c in panel.children] == [False, False, False, True, False]
    dlg.deleteLater()
