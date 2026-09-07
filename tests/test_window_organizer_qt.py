"""The Qt half of #326: three `java.awt` calls that have to cross a thread boundary.

`tests/test_window_organizer.py` drives the transcription with no toolkit, against
`image_window.ImageWindow` — the twin that carries AWT's frame so the measured `img.win`
cells can be compared. This file drives the other implementation of the same protocol, and
the question is the one `tests/test_command_marshal.py` asks for the other five seams:
**does the call reach a real widget, from the thread a command is on?** Qt aborts or
silently ignores a widget touched off the GUI thread, so nothing here can be checked by
arithmetic.

Widgets are constructed and never shown. `showEvent`/`hideEvent` are called rather than
provoked, which is the only way to test the Command Finder's registration without putting
a window on somebody's desktop.
"""
import numpy as np
import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import Qt                                 # noqa: E402
from PySide6.QtGui import QHideEvent, QShowEvent              # noqa: E402

from pyfiji.ij1 import executer, gui, imagej, prefs         # noqa: E402
from pyfiji.ij1 import image_window as iw                   # noqa: E402
from pyfiji.ij1.ij import IJ                                  # noqa: E402
from pyfiji.ij1.image_plus import GRAY8, ImagePlus            # noqa: E402
from pyfiji.ij1.undo import NOTHING, Undo                     # noqa: E402
from pyfiji.ij1.window_manager import WindowManager           # noqa: E402
from pyfiji.ui import command_thread                          # noqa: E402
from pyfiji.ui.main_window import MainWindow                  # noqa: E402


@pytest.fixture(autouse=True)
def _clean(app):
    """A fresh Marshal per test — `tests/test_command_marshal.py` says why."""
    prefs.reset()
    WindowManager.reset()
    Undo.setup(NOTHING, None)
    command_thread._marshal = None
    IJ.statuses.clear()
    IJ.logs.clear()
    yield
    command_thread._marshal = None
    WindowManager.reset()
    imagej.to_front_listener = None
    gui.max_window_bounds_listener = None


def opened(win, width=16, height=16):
    """An `ImagePlus` in a real Qt window, registered and not shown."""
    imp = ImagePlus("x", np.zeros((height, width), dtype=np.uint8), GRAY8)
    return imp, win.open_image(imp, show=False)


def test_the_main_window_installs_both_of_the_seams_this_ticket_added():
    """Neither is optional: `Window ▸ Cascade` asks for a screen rectangle before it has a
    window to ask, and `Window ▸ Main Window [enter]` has nothing else to call."""
    win = MainWindow()
    assert imagej.to_front_listener == win.to_front
    x, y, w, h = gui.max_window_bounds()
    assert w > 0 and h > 0


def test_set_location_moves_the_real_widget():
    """The move is queued and `_geometry_changed` applies it — and the mirror `bounds()`
    answers off is written at once, because a command reads it on the next line."""
    win = MainWindow()
    _imp, iw_qt = opened(win)
    iw_qt.set_location(37, 41)
    assert iw_qt.frame_origin == (37, 41)
    assert iw_qt.bounds()[:2] == (37, 41)
    assert (iw_qt.pos().x(), iw_qt.pos().y()) == (37, 41)


def test_a_second_geometry_emit_does_not_drag_the_window_back():
    """The pending move is **consumed**. A `pack()` from a later zoom re-lays-out and
    `_place` re-reads `self.pos()`, so a move that was not cleared would snap a window the
    user had dragged back to wherever the last row put it."""
    win = MainWindow()
    _imp, iw_qt = opened(win)
    iw_qt.set_location(37, 41)
    iw_qt.move(200, 200)
    iw_qt.pack()
    assert (iw_qt.pos().x(), iw_qt.pos().y()) == (200, 200)


def test_set_bounds_now_moves_where_it_used_to_only_claim_to():
    """The defect #326 found in `ui/image_window.set_bounds`: it wrote `frame_origin` and
    nothing ever called Qt's `move`, so the window stayed put and `bounds()` agreed with it.
    One of its two callers passes the origin the window is already at, which is half of why
    nothing noticed — the other half is the test below."""
    win = MainWindow()
    _imp, iw_qt = opened(win)
    iw_qt.set_bounds(21, 22, 300, 200)
    assert iw_qt.bounds() == (21, 22, 300, 200)
    assert (iw_qt.pos().x(), iw_qt.pos().y()) == (21, 22)


def test_maximize_moves_the_window_where_it_used_to_only_resize_it():
    """`Image ▸ Zoom ▸ Maximize` is `set_bounds`' other caller, and it passes an origin the
    window is **not** at — `maximum_bounds`' `xloc, maxWindow.y` (`ImageWindow.java:578`).
    ij1's `setLocationAndSize` (`:727-731`) moves and resizes; this window only resized.

    The ij1 twin never had the bug, because `image_window.ImageWindow.set_bounds` assigns
    `self.x`. So the two implementations of #295's protocol disagreed on a row that runs, and
    this asserts they now agree on the origin.
    """
    win = MainWindow()
    imp, iw_qt = opened(win, 64, 64)
    iw_qt.move(700, 500)
    iw_qt.frame_origin = (700, 500)
    wanted = iw.maximum_bounds(imp.width, imp.height, iw_qt.insets(),
                               iw_qt.max_window, iw_qt.slider_height)
    executer.run("Maximize")
    assert (iw_qt.pos().x(), iw_qt.pos().y()) == wanted[:2] != (700, 500)


def test_to_front_reaches_the_widget_and_clears_its_flag():
    win = MainWindow()
    _imp, iw_qt = opened(win)
    raised = []
    iw_qt.raise_ = lambda: raised.append("raise")
    iw_qt.activateWindow = lambda: raised.append("activate")
    iw_qt.to_front()
    assert raised == ["raise", "activate"]
    assert iw_qt.pending_front is False


def test_set_extended_state_restores_the_window_without_raising_it():
    """The two flags ride one signal and the slot reads them separately — a slot that
    raised on every emit would reorder every window a `Tile` un-maximises before it has
    been moved."""
    win = MainWindow()
    _imp, iw_qt = opened(win)
    iw_qt.setWindowState(Qt.WindowMaximized)
    raised = []
    iw_qt.raise_ = lambda: raised.append("raise")
    iw_qt.set_extended_state(iw.NORMAL)
    assert raised == []
    assert iw_qt.windowState() == Qt.WindowNoState
    assert iw_qt.pending_state is None


def test_the_main_window_raises_itself_through_the_same_signal():
    win = MainWindow()
    raised = []
    win.raise_ = lambda: raised.append("raise")
    win.activateWindow = lambda: raised.append("activate")
    imagej.to_front()
    assert raised == ["raise", "activate"]
    assert win.pending_front is False


def test_the_command_finder_registers_when_it_is_shown_and_not_when_it_is_built():
    """`CommandFinder.java:476-481` overrides `setVisible` for exactly this line, so a
    finder that was built and never shown is not in the list `Window ▸ Show All` walks."""
    from pyfiji.ui.command_finder import CommandFinderWindow

    MainWindow()
    finder = CommandFinderWindow()
    assert WindowManager.get_all_non_image_windows() == ()
    CommandFinderWindow.showEvent(finder, QShowEvent())
    assert WindowManager.get_all_non_image_windows() == (finder,)
    CommandFinderWindow.hideEvent(finder, QHideEvent())
    assert WindowManager.get_all_non_image_windows() == ()


def test_show_all_raises_the_registered_finder_and_the_main_window():
    """The row's middle loop, end to end, with the one window this port registers."""
    from pyfiji.ui.command_finder import CommandFinderWindow

    win = MainWindow()
    finder = CommandFinderWindow()
    CommandFinderWindow.showEvent(finder, QShowEvent())
    _imp, iw_qt = opened(win)
    order = []
    for w, name in ((iw_qt, "image"), (finder, "finder"), (win, "main")):
        w.raise_ = (lambda n: lambda: order.append(n))(name)
        w.activateWindow = lambda: None
    executer.run("Show All")
    assert order == ["image", "finder", "main"]


def test_cascade_moves_two_real_windows_from_a_commands_own_thread():
    """The whole row, through `executer.run`, against widgets rather than arithmetic.

    The coordinates are PyFiji's and not Fiji's — this window is frameless, so its frame
    size is `ij1/image_window.window_height`'s and not AWT's — which is why the measured
    cells are asserted against the other implementation and this asserts the *step*.
    """
    win = MainWindow()
    _a, first = opened(win)
    _b, second = opened(win, 32, 32)
    executer.run("Cascade")
    from pyfiji.ij1.window_organizer import XOFFSET, XSTART, YOFFSET, YSTART

    assert (first.pos().x(), first.pos().y()) == (XSTART, YSTART)
    assert (second.pos().x(), second.pos().y()) == (XSTART + XOFFSET, YSTART + YOFFSET)


def test_tile_moves_two_real_windows_and_zooms_the_wide_one_out():
    """The frames have to be read **before** the row runs, and that is the finding.

    26 and 42 average to 34, so the second window's cell is 34 and its own frame is 42 —
    `42*0.85 >= 34` fires the zoom-out loop, one rung, and it comes back 34 wide. Reading
    the widths afterwards and averaging them reproduces the tile by accident and would
    have passed with the loop deleted.
    """
    win = MainWindow()
    _a, first = opened(win)
    _b, second = opened(win, 32, 32)
    from pyfiji.ij1.window_organizer import GAP, XSTART, YSTART

    before = first.bounds()[2], second.bounds()[2]
    executer.run("Tile")

    assert (first.pos().x(), first.pos().y()) == (XSTART, YSTART)
    assert second.pos().y() == YSTART
    assert second.pos().x() == XSTART + sum(before) // 2 + GAP
    assert second.get_canvas().get_magnification() < 1.0
    assert first.get_canvas().get_magnification() == 1.0
