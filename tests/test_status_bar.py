"""The status row, whose geometry is Fiji's rather than ij1's (ADR 0005).

Every number asserted here was measured live from Fiji 2.14.0 / ij1 1.54p and is
recorded in `pyfiji.fiji_status_bar`. They are asserted because the row is fully
determined — the three right-hand widgets tile exactly into 609 px with no slack —
so a single pixel of drift anywhere breaks the tiling rather than looking slightly
off.

Widgets are constructed but never shown, so this displays nothing.
"""
import pytest

pytest.importorskip("PySide6")

from PySide6.QtGui import QImage, QPainter                 # noqa: E402
from PySide6.QtWidgets import QApplication                 # noqa: E402

from pyfiji import fiji_status_bar as fsb                   # noqa: E402
from pyfiji.ij1 import progress_bar, toolbar                # noqa: E402
from pyfiji.ui.main_window import WINDOW_TITLE, MainWindow  # noqa: E402
from pyfiji.ui.painter import QtPainter                     # noqa: E402
from pyfiji.ui.status_bar import StatusBar                  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


# -- the measured geometry ----------------------------------------------
def test_the_panel_is_six_pixels_taller_than_ij1s():
    """ij1's status panel is ProgressBar.HEIGHT (20); Fiji's is 26, and the 6 px
    is exactly the search field standing taller than the progress bar."""
    assert progress_bar.PROGRESS_H == 20
    assert fsb.STATUS_H == 26
    assert fsb.STATUS_H - progress_bar.PROGRESS_H == 6
    assert fsb.SEARCH_H == fsb.STATUS_H


def test_the_right_hand_widgets_tile_exactly_into_609():
    """327+120 = 447, 447+142 = 589, 589+20 = 609. There is no slack in this row,
    which is why each position is a constant rather than a layout's opinion."""
    assert fsb.PROGRESS_X + progress_bar.PROGRESS_W == fsb.SEARCH_X
    assert fsb.SEARCH_X + fsb.SEARCH_W == fsb.TASK_X
    assert fsb.TASK_X + fsb.TASK_W == toolbar.TOOLBAR_W


def test_the_label_overhangs_the_panel_because_fijis_does():
    """870 px inside a 609 px panel is a Fiji layout defect. ADR 0005 reproduces
    Fiji's defects rather than improving on them, so this asserts the overhang is
    still there — a 'tidied' label would be the deviation."""
    assert fsb.LABEL_W == 870
    assert fsb.LABEL_W > toolbar.TOOLBAR_W
    assert fsb.LABEL_W - toolbar.TOOLBAR_W == 261


def test_status_bar_children_sit_where_fiji_puts_them(app):
    sb = StatusBar()
    assert (sb.width(), sb.height()) == (toolbar.TOOLBAR_W, fsb.STATUS_H)
    assert sb.label.geometry().topLeft().toTuple() == (fsb.LABEL_X, fsb.LABEL_Y)
    assert sb.label.width() == fsb.LABEL_W
    assert sb.pbar.geometry().topLeft().toTuple() == (fsb.PROGRESS_X,
                                                      fsb.PROGRESS_Y)
    assert sb.search.geometry().getRect() == (fsb.SEARCH_X, fsb.SEARCH_Y,
                                              fsb.SEARCH_W, fsb.SEARCH_H)
    assert sb.task.geometry().getRect() == (fsb.TASK_X, fsb.TASK_Y,
                                           fsb.TASK_W, fsb.TASK_H)


def test_the_label_is_added_before_the_widgets_that_paint_over_it(app):
    """Z-order carries the overhang: AWT paints later siblings on top, so the
    label must be constructed first or its 261 px of overhang covers them."""
    sb = StatusBar()
    kids = [type(c).__name__ for c in sb.children()]
    assert kids.index("QLabel") < kids.index("SearchBar")
    assert kids.index("QLabel") < kids.index("TaskMonitor")


def test_the_search_field_carries_fijis_prompt(app):
    """And carries it as **text**, which is the mechanism Fiji uses.

    This asserted `placeholderText()` until #15 measured the field: Fiji's
    `getText()` returns `Click here to search` with the foreground greyed and the
    field editable, so the prompt is content in the document rather than a
    placeholder Qt paints when the document is empty. The two look the same at rest
    and differ the moment there is a caret, so the assertion has to name which one.
    """
    # The bar is bound, not just its child: `StatusBar().search` leaves the parent a
    # temporary, and once Python drops it the C++ child goes with it and the next
    # attribute access raises. It only shows up in a test that touches the child more
    # than once, which is why this line changed when the assertions multiplied.
    bar = StatusBar()
    search = bar.search
    assert search.text() == "Click here to search"
    assert search.placeholderText() == ""
    assert search.showing_prompt()
    assert search.isReadOnly() is False          # `isEditable()` was true
    assert fsb.SEARCH_PLACEHOLDER == "Click here to search"


def test_the_task_monitor_is_empty_when_idle(app):
    """Idle is its normal state — and #15 measured that it is its *only* state.

    Fiji's monitor held 0 through 6.1 s of a real ij1 stack filter while ij1's own
    bar ran 0→1, so an empty bar is what a teammate sees while a command runs and
    not merely what they see at rest. `tests/test_search_and_tasks.py` pins that
    across a PyFiji command run.
    """
    assert StatusBar().task.value() == 0


# -- the window ---------------------------------------------------------
def test_the_window_names_itself_rather_than_claiming_to_be_fiji(app):
    """ADR 0005's single deliberate divergence: Fiji's title is
    "(Fiji Is Just) ImageJ", but two identically-titled windows are
    indistinguishable in the taskbar while both are installed."""
    assert WINDOW_TITLE == "PyFiji"
    assert MainWindow().windowTitle() == "PyFiji"


def test_the_main_window_uses_the_measured_status_height(app):
    w = MainWindow()
    assert w.status_bar.height() == fsb.STATUS_H
    # The old QHBoxLayout produced 19 px here, from Qt's sizeHint rather than a
    # measured constant.
    assert w.status_bar.height() != 19


# -- the adapter's stroke control ---------------------------------------
def test_axis_aligned_lines_stay_crisp_while_antialiasing_is_on(app):
    """STROKE_NORMALIZE, which Qt has no hint for. Java2D keeps thin axis-aligned
    strokes on the pixel grid even with ANTIALIAS_ON, so ij1's "more modes"
    triangle is pure (150,0,0) in Fiji's own render. Qt centres a 1 px pen on the
    coordinate instead, which spread that triangle over four rows at 170-209
    until QtPainter started suppressing antialiasing for these.
    """
    img = QImage(12, 12, QImage.Format_RGB32)
    img.fill(0xFFFFFFFF)
    qp = QPainter(img)
    p = QtPainter(qp)
    p.set_antialias(True)
    p.set_color((150, 0, 0))
    p.draw_line(2, 5, 8, 5)        # horizontal
    p.draw_line(5, 8, 5, 10)       # vertical
    qp.end()

    for x in range(2, 9):
        assert img.pixelColor(x, 5).getRgb()[:3] == (150, 0, 0), f"soft at x={x}"
    for y in range(8, 11):
        assert img.pixelColor(5, y).getRgb()[:3] == (150, 0, 0), f"soft at y={y}"
    # and nothing bled into the neighbouring rows
    assert img.pixelColor(4, 4).getRgb()[:3] == (255, 255, 255)
    assert img.pixelColor(4, 6).getRgb()[:3] == (255, 255, 255)


def test_diagonals_are_still_antialiased(app):
    """The other half of the same contract — suppressing antialiasing everywhere
    would make ij1's icon strokes jagged, which is the opposite bug."""
    img = QImage(16, 16, QImage.Format_RGB32)
    img.fill(0xFFFFFFFF)
    qp = QPainter(img)
    p = QtPainter(qp)
    p.set_antialias(True)
    p.set_color((0, 0, 0))
    p.draw_line(2, 2, 12, 9)       # a genuine diagonal
    qp.end()

    shades = {img.pixelColor(x, y).getRgb()[:3]
              for x in range(16) for y in range(16)}
    partial = [c for c in shades if c not in ((0, 0, 0), (255, 255, 255))]
    assert partial, "no intermediate tones: the diagonal was drawn aliased"
