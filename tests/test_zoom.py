"""`Image ▸ Zoom`'s eight rows, against #43's two specimens and against the source.

The headline is `test_the_reference_cells`: every one of the eight rows is run on both
of the effect reference's specimens and the resulting `img.mag`/`img.win`/`img.roi` is
compared to the cell Fiji recorded, cell for cell. Sixteen comparisons, no display, no
Fiji — the arithmetic is `ij1/image_canvas.py`'s and `ij1/image_window.py`'s, and
`image_window.ImageWindow` is the AWT-shaped window that lets it be asked.

That is ADR 0014's assertion in the form it asks for: PyFiji's observable on specimen A
equals the reference's value for A, and likewise B. Cross-specimen identity is Fiji's
property and is never re-derived here.
"""
import csv
import io
import pathlib

import numpy as np
import pytest

from pyfiji.ij1 import (executer, image_canvas, image_plus, image_window, macro,
                        roi, zoom)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.window_manager import WindowManager

EFFECTS = pathlib.Path(__file__).resolve().parents[1] / "docs" / "wayfinder" / \
    "command-effects.tsv"

#: The two images #43's harness reset before every row, read off the CONTROL row's
#: precondition: `img=64x64x17:8bit` and `img=96x64x16:16bit`, both with
#: `slice=1 mag=1 roi=32,32,16,16`.
SPECIMENS = {"a": (64, 64, 17, np.uint8), "b": (96, 64, 16, np.uint16)}

#: `wpos=reset` put every window at the cascade's base, which the reference records as
#: `1564,137` on every Zoom row's precondition.
ORIGIN = (1564, 137)

#: `GUI.getMaxWindowBounds` on the desktop #43 ran on — `dialogpos-env.tsv`'s work area,
#: which `ij1/gui.py` records both toolkits reporting identically.
MAX_WINDOW = (0, 0, 2560, 1392)

#: One slice slider, so the band is `SELECTOR_HEIGHT + VGAP`. Both specimens are stacks.
SELECTORS = (image_window.SELECTOR_HEIGHT,)

#: The arguments in `Zoom.run`'s own chain order.
ARGS = ("in", "out", "orig", "100%", "to", "set", "max", "scale")


def specimen(which, selection=True):
    """One of #43's two preconditions, as an image, a window and a canvas."""
    w, h, n, dtype = SPECIMENS[which]
    imp = image_plus.ImagePlus(
        "s.tif", np.zeros((n, h, w), dtype=dtype))
    if selection:
        imp.roi = roi.Roi(x=32, y=32, width=16, height=16)
    win = image_window.ImageWindow(imp, ORIGIN, MAX_WINDOW, SELECTORS, 1.0)
    canvas = image_canvas.ImageCanvas(imp, win, imp.width, imp.height)
    win.canvas = canvas
    imp.win = win
    return imp, win, canvas


def observable(imp, win, canvas, before_roi, before_mag, before_bounds):
    """The three columns #43's harness prints for an image, in its order and spelling.

    `-` is its "nothing moved". The magnification is formatted the way
    `Double.toString` does — shortest round-trip, and an integral value with no
    fraction at all — which is `repr` for every value the ladder can produce. The two
    disagree only on exponents, and no magnification here is near one.
    """
    parts = []
    if before_roi is not None and imp.roi is None:
        parts.append("img.roi=none")
    if canvas.magnification != before_mag:
        mag = canvas.magnification
        parts.append("img.mag=" + (f"{int(mag)}" if mag == int(mag) else repr(mag)))
    if win.bounds() != before_bounds:
        parts.append("img.win=" + ",".join(str(v) for v in win.bounds()))
    return "; ".join(parts) or "-"


def reference_rows():
    """`command-effects.tsv`'s eight `ij.plugin.Zoom` rows, keyed by argument."""
    with io.open(EFFECTS, encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle, delimiter="\t"))
    return {r["arg"]: r for r in rows if r["klass"] == "ij.plugin.Zoom"}


def run_row(arg, which):
    """Click one row on one specimen and return `(cell, imp, win, canvas)`.

    Macro options are set for the duration, which is how #43's harness suppressed
    `Set... `'s dialog: under options `GenericDialog.show_dialog` disposes and every
    `get_next_*` reads the field's own default back. The string carries no key any
    field's label would match, so every value read is the default — and in particular
    no `x=`, which is what `set_zoom`'s legacy-macro guard tests for.
    """
    imp, win, canvas = specimen(which)
    WindowManager.set_current_image(imp)
    before = imp.roi, canvas.magnification, win.bounds()
    macro.set_options("pyfiji-suppresses-the-dialog")
    try:
        zoom.Zoom().run(arg)
    finally:
        macro.set_options(None)
        WindowManager.set_current_image(None)
    return observable(imp, win, canvas, *before), imp, win, canvas


@pytest.mark.parametrize("arg", ARGS)
@pytest.mark.parametrize("which", ("a", "b"))
def test_the_reference_cells(arg, which):
    """PyFiji's observable equals the cell Fiji recorded, for both specimens.

    Sixteen of these, and they are the ticket's oracle. Six are non-trivial: `in`,
    `out` and `to` move the frame by changing the small-image margins as well as the
    canvas, `to` on the 96x64 specimen ends six rungs above the last window the
    ladder could enlarge, and `max` on the two specimens takes opposite sides of
    `getMaximumBounds`' 0.75 aspect test.
    """
    row = reference_rows()[arg]
    cell, *_ = run_row(arg, which)
    assert cell == row["after_" + which]


@pytest.mark.parametrize("arg", ARGS)
def test_the_recorded_tier_is_what_the_two_cells_say(arg):
    """The reference's `tier` column agrees with its own two cells.

    Not a claim about PyFiji: it re-reads the file, and it is here because
    `test_the_reference_cells` above is asserted *per specimen* and a reader will ask
    what makes the pair a tier. A row whose two cells differ is specimen-dependent by
    ADR 0014's definition, and `Set... ` is the one that is invariant only because
    both its answers were clamped — see `test_set_zoom_asks_for_two_widths`.
    """
    row = reference_rows()[arg]
    differ = row["after_a"] != row["after_b"]
    assert row["tier"] == ("specimen-dependent" if differ else "invariant")


def test_set_zoom_asks_for_two_widths_and_the_platform_returns_one():
    """`Set... `'s frame is specimen-dependent arithmetic behind a platform floor.

    The requested width is `srcWidth*mag + insets.left + insets.right + HGAP*2` with
    the *current* magnification's margins, which is 122 on the 64x64 specimen and 90
    on the 96x64 one. Both rows recorded 136. This derives the two requests rather
    than quoting the recorded number twice, so the day either margin moves the
    disagreement is visible — and it is the whole evidence for `MIN_FRAME_WIDTH`.
    """
    requested = {}
    for which in ("a", "b"):
        imp, win, canvas = specimen(which)
        top, left, bottom, right = win.insets()
        # `Zoom.setZoom`'s area-selection branch, with the dialog's defaults: the
        # selection is 16 wide and the zoom field's default is `magnification*200`.
        requested[which] = int(16 * 2.0 + right + left + 2 * image_window.HGAP)
    assert requested == {"a": 122, "b": 90}
    assert max(requested.values()) < image_window.MIN_FRAME_WIDTH
    for which in ("a", "b"):
        _cell, _imp, win, _canvas = run_row("set", which)
        assert win.bounds()[2] == image_window.MIN_FRAME_WIDTH


def test_only_a_size_below_the_floor_is_clamped():
    """`MIN_FRAME_WIDTH` is a floor and not a width: a bigger request comes back whole.

    A clamp that always fired would reproduce the recorded 136 and be wrong about
    every other row, so both directions are asserted.
    """
    _imp, win, _canvas = specimen("a")
    win.set_size(90, 114)
    assert win.bounds()[2] == image_window.MIN_FRAME_WIDTH
    win.set_size(300, 114)
    assert win.bounds()[2] == 300


# -- the two rows that moved nothing, and why -----------------------------------

@pytest.mark.parametrize("which", ("a", "b"))
def test_original_scale_is_inert_only_because_the_precondition_was_at_one(which):
    """`unzoom` returns early at the initial magnification — and moves at any other.

    The reference recorded `-` for this row on both specimens, and the fifteenth
    caution's shape is a cell that is inert for a reason nobody checked. So the
    control: with the canvas stepped up one rung first, the row moves it back.
    """
    imp, win, canvas = specimen(which)
    WindowManager.set_current_image(imp)
    try:
        canvas.zoom_in(0, 0)
        assert canvas.magnification == 1.5
        zoom.Zoom().run("orig")
        assert canvas.magnification == win.initial_magnification()
        assert canvas.get_src_rect() == (0, 0, imp.width, imp.height)
    finally:
        WindowManager.set_current_image(None)


@pytest.mark.parametrize("which", ("a", "b"))
def test_view_100_percent_is_inert_only_because_the_precondition_was_at_one(which):
    """`zoom100Percent` returns at `magnification==1.0`, and works from anywhere else."""
    imp, win, canvas = specimen(which)
    WindowManager.set_current_image(imp)
    try:
        canvas.zoom_in(0, 0)
        canvas.zoom_in(0, 0)
        assert canvas.magnification == 2.0
        zoom.Zoom().run("100%")
        assert canvas.magnification == 1.0
    finally:
        WindowManager.set_current_image(None)


def test_scale_to_fit_is_a_toggle_the_reference_cannot_see():
    """The flag moves on both clicks; no column of the effect reference records it.

    That is why the row reads `-` twice: `fitToWindow` finds the frame already packed
    for its magnification and returns before touching the source rectangle, and the
    flag it set is invisible to the harness. An effect the instrument cannot observe.
    """
    imp, _win, canvas = specimen("a")
    WindowManager.set_current_image(imp)
    try:
        assert canvas.get_scale_to_fit() is False
        zoom.Zoom().run("scale")
        assert canvas.get_scale_to_fit() is True
        zoom.Zoom().run("scale")
        assert canvas.get_scale_to_fit() is False
    finally:
        WindowManager.set_current_image(None)


def test_zooming_in_clears_scale_to_fit():
    """`zoomIn`'s second line, and the third of the flag's four readers."""
    imp, _win, canvas = specimen("a")
    canvas.set_scale_to_fit(True)
    canvas.zoom_in(0, 0)
    assert canvas.get_scale_to_fit() is False


# -- the dispatcher's two guards ------------------------------------------------

@pytest.mark.parametrize("arg", ARGS)
def test_every_row_is_silent_with_no_image(arg, monkeypatch):
    """`IJ.noImage()` and a return — the same for all eight, because it is above the chain."""
    said = []
    monkeypatch.setattr(IJ, "no_image", lambda: said.append(arg))
    WindowManager.set_current_image(None)
    zoom.Zoom().run(arg)
    assert said == [arg]


@pytest.mark.parametrize("arg", ARGS)
def test_every_row_is_silent_with_an_image_that_has_no_window(arg):
    """`ImagePlus.getCanvas()` is `None` without a window, and every row just returns.

    Not a refusal and not an error: it is what ij1 does, and it is the state most of
    this suite's images are in. A row that raised here would make every unrelated
    test that happens to have an image open fail on a zoom it never asked for.
    """
    imp = image_plus.ImagePlus("no window", np.zeros((8, 8), dtype=np.uint8))
    WindowManager.set_current_image(imp)
    try:
        assert imp.get_canvas() is None
        zoom.Zoom().run(arg)                 # no exception, nothing to assert about
    finally:
        WindowManager.set_current_image(None)


def test_to_selection_with_no_selection_is_original_scale():
    """`zoomToSelection` calls `unzoom()` **before** it tests for a selection.

    The one thing about that method a reading gets backwards, so it gets a test of
    its own: with the canvas zoomed in and no selection, the row unzooms.
    """
    imp, win, canvas = specimen("a", selection=False)
    WindowManager.set_current_image(imp)
    try:
        canvas.zoom_in(0, 0)
        canvas.zoom_in(0, 0)
        assert canvas.magnification == 2.0
        zoom.Zoom().run("to")
        assert canvas.magnification == win.initial_magnification()
    finally:
        WindowManager.set_current_image(None)


# -- the canvas's own arithmetic ------------------------------------------------

def test_set_magnification_clamps_at_both_ends_of_the_ladder():
    """`setMagnification2`'s two clamps — against the ends, not against the rungs.

    `fitToWindow` and `setZoom` both hand it an arbitrary double, so a magnification
    that is not one of the 23 is legal and 33 and 0 are not.
    """
    _imp, _win, canvas = specimen("a")
    canvas.set_magnification(33.0)
    assert canvas.magnification == 32.0
    canvas.set_magnification(0.0)
    assert canvas.magnification == image_canvas.ZOOM_LEVELS[0]
    canvas.set_magnification(1.234)
    assert canvas.magnification == 1.234


def test_set_source_rect_clamps_into_the_image_and_recomputes_the_magnification():
    """The clamps, and the line a reading drops: `magnification = dstWidth/srcRect.width`."""
    _imp, _win, canvas = specimen("a")             # 64x64, drawn 64x64
    canvas.set_source_rect((-10, -10, 200, 200))
    assert canvas.get_src_rect() == (0, 0, 64, 64)
    canvas.set_source_rect((60, 60, 16, 16))
    assert canvas.get_src_rect() == (48, 48, 16, 16)
    assert canvas.magnification == 4.0             # 64 drawn / 16 source
    canvas.set_source_rect((0, 0, 0, 0))
    assert canvas.get_src_rect() == (0, 0, 1, 1)


def test_the_zoom_target_is_sticky_until_the_pointer_moves():
    """`zoomIn`'s `mouseMoved` test, which is what makes holding `+` enlarge one point.

    Two steps within `MAX_MOUSEMOVE_ZOOM` of each other keep the first step's target;
    a step beyond it re-reads. Driven through the private reader rather than through
    two zooms, because a zoom that enlarges the window changes the transform under it.
    """
    _imp, _win, canvas = specimen("a")
    canvas.set_source_rect((16, 16, 32, 32))
    canvas._read_zoom_target(20, 20)
    first = canvas.zoom_target_ox, canvas.zoom_target_oy
    canvas._read_zoom_target(24, 24)               # 4,4 away — inside the radius
    assert (canvas.zoom_target_ox, canvas.zoom_target_oy) == first
    canvas._read_zoom_target(60, 60)               # well outside it
    assert (canvas.zoom_target_ox, canvas.zoom_target_oy) != first


def test_the_zoom_target_falls_back_to_the_middle_of_the_drawn_area():
    """A screen point outside the canvas reads `dstWidth/2`, not the image's centre."""
    _imp, _win, canvas = specimen("a")
    canvas.set_source_rect((32, 32, 32, 32))       # looking at the bottom-right quarter
    canvas._read_zoom_target(-5, -5)
    inside = canvas.off_screen_x(canvas.dst_width // 2)
    assert canvas.zoom_target_ox == inside


def test_can_enlarge_returns_none_when_the_window_cannot_grow():
    """`canEnlarge`'s fourth arm, reached by asking for a canvas wider than the screen."""
    _imp, _win, canvas = specimen("a")
    assert canvas.can_enlarge(96, 96) == (96, 96)
    assert canvas.can_enlarge(4000, 4000) is None


def test_can_enlarge_is_none_with_no_window_at_all():
    """`imp.getWindow()==null` — the arm an unshown image takes."""
    imp = image_plus.ImagePlus("bare", np.zeros((8, 8), dtype=np.uint8))
    canvas = image_canvas.ImageCanvas(imp)
    assert canvas.window is None
    assert canvas.can_enlarge(16, 16) is None


def test_java_round_is_not_pythons_round():
    """`Math.round` is `floor(x+0.5)`; Python's `round` is banker's rounding.

    `zoomOut`'s source-rectangle scale and `setZoom`'s `size/mag` both land on a half
    at every rung of the ladder that is a power of two, so the two disagree there.
    """
    assert image_canvas.java_round(0.5) == 1
    assert round(0.5) == 0
    assert image_canvas.java_round(2.5) == 3
    assert round(2.5) == 2
    assert image_canvas.java_round(-0.5) == 0


def test_zoom_100_percent_passes_screen_coordinates_where_image_ones_are_wanted():
    """ij1's own defect, transcribed as written and asserted so nobody tidies it.

    `zoom100Percent`'s last three lines compute `screenX(x)`, `screenY(y)` and hand
    them to `adjustSourceRect`, whose javadoc says it centres on *offscreen (image)*
    coordinates. With the pointer off the canvas the target becomes
    `screenX(imageWidth/2)`, which above 1:1 is a bigger number than the image
    coordinate and gets clamped to the far edge — so a wide image ends looking at its
    right-hand side rather than its middle.

    The plant is the correction: passing image coordinates instead lands the source
    rectangle somewhere else, and this pins which of the two PyFiji does.

    A 4000 px image opened at 1/2 in a window near the right edge of the work area:
    the ladder climbs to 1:1 without ever fitting the whole image, so the tail runs
    with a source rectangle well to the right and a canvas smaller than the image —
    the only state where the two candidate rules differ, since `screenX(x)` is
    `x - srcRect.x` at 1:1.
    """
    imp = image_plus.ImagePlus("wide", np.zeros((64, 4000), dtype=np.uint8))
    win = image_window.ImageWindow(imp, (2000, 0), MAX_WINDOW, (), 0.5)
    canvas = image_canvas.ImageCanvas(imp, win, 800, 32)
    win.canvas = canvas
    canvas.set_magnification(0.5)
    canvas.set_source_rect((1600, 0, 1600, 64))
    assert canvas.mouse_exited is True              # nothing has pointed at it
    canvas.zoom_100_percent()
    x, _y, w, _h = canvas.get_src_rect()
    assert canvas.magnification == 1.0
    assert w < imp.width                            # the tail's clamp is reachable
    # The image-coordinate reading would have centred on the middle of the image.
    assert 2000 - w // 2 == 1600
    assert x == 0                                   # what the screen-coordinate one gives


# -- the window's arithmetic ----------------------------------------------------

def test_maximum_bounds_uncovers_the_menu_bar_for_one_specimen_and_not_the_other():
    """`getMaximumBounds`' 0.75 aspect test, which is the whole difference between the
    two `Maximize` cells: `y=0` on the square specimen and `y=22` on the wide one."""
    square = image_window.maximum_bounds(64, 64, (42, 40, 8, 40), MAX_WINDOW, 22)
    wide = image_window.maximum_bounds(96, 64, (42, 24, 8, 24), MAX_WINDOW, 22)
    assert square[1] == 0
    assert wide[1] == 22
    assert wide[3] == MAX_WINDOW[3] - 22


def test_extra_size_substitutes_42_on_one_inset_sum_and_neither_window_has_it():
    """`if (extraHeight==20) extraHeight = 42` fires on `top+bottom == 10`, exactly.

    Written here first as *"20 is what an all-zero inset gives"* and that was wrong —
    an all-zero inset gives 10. The branch is narrower than it reads, and both windows
    miss it from opposite sides: AWT's insets sum to 50 and PyFiji's to 11. Asserting
    the inputs rather than the inertness is the point — a guard nobody can reach is
    only inert while the numbers going into it are the ones somebody checked.
    """
    assert image_window.extra_size((5, 0, 5, 0))[1] == 42        # the sum that fires
    assert image_window.extra_size((0, 0, 0, 0))[1] == 10
    awt_insets = image_window.frame_insets(64, 64, 1.0)
    assert awt_insets[0] + awt_insets[2] == 50
    assert image_window.TEXT_GAP + 0 == 11
    assert image_window.extra_size(awt_insets, 22) == (90, 82)
    assert image_window.extra_size((image_window.TEXT_GAP, 0, 0, 0))[1] == 21


def test_packed_frame_size_is_frame_size_when_the_canvas_shows_everything():
    """The general form and the special one agree on every case `frame_size` was
    verified against, which is what makes splitting them safe."""
    for img_w, img_h, mag, selectors in ((64, 64, 1.0, (17,)), (1434, 1434, 1 / 3, (17,)),
                                         (16, 16, 1.0, ()), (121, 157, 1.0, ())):
        assert image_window.frame_size(img_w, img_h, mag, selectors) == \
            image_window.packed_frame_size(img_w, img_h, mag, int(img_w * mag),
                                           int(img_h * mag), selectors)


def test_packed_frame_size_differs_when_the_canvas_shows_less():
    """`To Selection` on the 96x64 specimen: the canvas is 768x512 at `mag=24`, and a
    frame computed from `96*24` would be 2330 px wide instead of the recorded 794."""
    assert image_window.packed_frame_size(96, 64, 24, 768, 512, SELECTORS) == (794, 594)
    assert image_window.frame_size(96, 64, 24, SELECTORS)[0] == 2330


def test_pack_drops_a_forced_size():
    """`setBounds` overrules the layout and `pack()` is what gives it back."""
    imp, win, canvas = specimen("a")
    packed = win.bounds()
    win.set_bounds(10, 20, 300, 400)
    assert win.bounds() == (10, 20, 300, 400)
    win.pack()
    assert win.bounds() == (10, 20) + packed[2:]


# -- the registry ---------------------------------------------------------------

def test_all_eight_labels_register_to_this_module():
    """One class, eight arguments, eight rows — and the count is the ticket's unit."""
    for label, arg in zoom.MENU_ROWS.items():
        assert executer.COMMANDS[label] == (zoom.Zoom, arg)
    assert len(zoom.MENU_ROWS) == 8


def test_built_labels_covers_every_row():
    """No arm of `Zoom` refuses, so the declaration names all eight."""
    assert set(zoom.BUILT_LABELS) == set(zoom.MENU_ROWS)
    for label in zoom.MENU_ROWS:
        assert executer.is_built(zoom.Zoom, label)


def test_the_trailing_space_separates_this_row_from_process_math():
    """`Set... ` is this module's and `Set...` is `ij.plugin.filter.ImageMath`'s.

    Two labels, one visible spelling, different rows on the bar — and trimming either
    would make two modules claim one label, which `executer._claim` raises on.
    """
    assert "Set... " in zoom.MENU_ROWS
    assert "Set..." not in zoom.MENU_ROWS
    assert executer.COMMANDS["Set..."][0] is not zoom.Zoom


def test_no_zoom_row_owes_a_ticket_any_more():
    """The destination oracle, asked from inside the program.

    `owes_a_ticket` is what `ui/menu_style.py` marks a row on and what
    `command_survey.backlog_rows` counts from the other side; all eight are out of it.
    """
    for label in zoom.MENU_ROWS:
        assert executer.owes_a_ticket(label) is False


# -- and the same eight rows through Qt ------------------------------------------

def test_a_zoom_row_moves_a_real_window(app):
    """The whole path, once: a real `ui/image_window.ImageWindow`, a menu click's own
    entry point, and the frame that comes out.

    The other tests here drive the arithmetic against the AWT-shaped window, which is
    what the reference can be compared to. This one checks the wiring — that
    `imp.get_canvas()` reaches the widget's state, that `pack()` gets back to the GUI
    thread through the Marshal, and that the canvas the user sees is the size the
    ladder decided. **PyFiji's frame is not Fiji's** and the numbers here say so: no
    decoration and no small-image margins, so a 64x64 image at 1.5 is `96 + 2*HGAP`
    wide where Fiji's is 154.
    """
    from pyfiji.ui.main_window import MainWindow

    imp = image_plus.ImagePlus("zoomed", np.zeros((64, 64), dtype=np.uint8))
    win = MainWindow().open_image(imp, show=False)
    assert win is not None
    assert win.get_canvas() is win.canvas.state
    WindowManager.set_current_image(imp)
    try:
        zoom.Zoom().run("in")
    finally:
        WindowManager.set_current_image(None)
    assert win.canvas.mag == 1.5
    assert (win.canvas.width(), win.canvas.height()) == (96, 96)
    assert win.bounds()[2] == 96 + 2 * image_window.HGAP
    assert win.width() == 96 + 2 * image_window.HGAP


def test_the_keyboard_and_the_menu_row_take_one_ladder(app):
    """`+` is `In [+]`'s accelerator in ij1, so the two doors must agree.

    They did not before this ticket: the widget had a zoom rule of its own that never
    resized the window, which is `zoomIn`'s cannot-enlarge arm and only that arm.
    """
    from pyfiji.ui.main_window import MainWindow

    by_key = MainWindow().open_image(
        image_plus.ImagePlus("k", np.zeros((64, 64), dtype=np.uint8)), show=False)
    by_row = MainWindow().open_image(
        image_plus.ImagePlus("r", np.zeros((64, 64), dtype=np.uint8)), show=False)
    by_key.canvas.zoom(True)
    WindowManager.set_current_image(by_row.imp)
    try:
        zoom.Zoom().run("in")
    finally:
        WindowManager.set_current_image(None)
    assert by_key.canvas.mag == by_row.canvas.mag
    assert by_key.canvas.state.get_src_rect() == by_row.canvas.state.get_src_rect()
    assert by_key.canvas.size() == by_row.canvas.size()


def test_the_module_is_the_sole_owner_of_ij_plugin_zoom():
    """No other module registers a `Zoom` label, which is `--pane tickets`' own
    property: one class, one ticket, one module to edit."""
    owners = {label for label, entry in executer.COMMANDS.items()
              if entry[0] is zoom.Zoom}
    assert owners == set(zoom.MENU_ROWS)
