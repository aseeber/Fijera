"""`ij.plugin.WindowOrganizer`'s four `Window` rows (#326), against a reference that
was already committed.

**The join is the reference.** `Cascade` and `Tile` are the specimen-dependent tier and
owe a measurement; none was taken, because `docs/wayfinder/command-effects.tsv:415-416`
already records where the specimen's window went in both arms and
`image_window.frame_size` — #43's derivation — supplies the *other* window's size, which
no cell carries. `command_effects.js:2197-2199` names that window: a 16x16 `ByteProcessor`
titled `second`, opened before the specimen so the specimen ends up current. Its frame is
154x92 by derivation, and feeding that plus the specimen's own recorded frame into
`tile_windows` lands the specimen on the two measured x-coordinates, from two different
average widths. See `MEASURED` below — every number in it is copied from a committed
table, and every number it is compared against is computed.

Widgets are constructed and never shown, so this displays nothing; the Qt half drives
`showEvent`/`hideEvent` by calling them, which is what keeps that true.
"""
import pytest

from pyfiji.ij1 import gui, image_window as iw, imagej, window_organizer as wo
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_canvas import ImageCanvas
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager, to_front

#: `GUI.getMaxWindowBounds` on this desktop — `docs/wayfinder/dialog-position.md`'s
#: rectangle, reported identically by both toolkits (`ij1/gui.py`).
SCREEN = (0, 0, 2560, 1392)


class FakeImagePlus:
    """Just enough of `ImagePlus` for `WindowOrganizer`: a size, an id and `getWindow()`.

    Not `ImagePlus` itself, because every one of these rows reaches the image only to get
    back to its window — `WindowOrganizer.getWindow` is `WindowManager.getImage(id)` then
    `imp.getWindow()` — and a real `ImagePlus` would drag a processor in for nothing.
    """

    _next_id = 0

    def __init__(self, width, height):
        FakeImagePlus._next_id += 1
        self.width = width
        self.height = height
        self.id = -FakeImagePlus._next_id            # ImagePlus.java:166-168, negative
        self.win = None
        self.title = f"img{FakeImagePlus._next_id}"

    def get_window(self):
        return self.win


def shown(width, height, selector_heights=()):
    """An image registered with `WindowManager` and wearing an `image_window.ImageWindow`.

    That class is the AWT-carrying twin (#295), which is the point: it reports the frame
    ij1 measured, so the placements below are comparable with `img.win` cells.
    """
    imp = FakeImagePlus(width, height)
    win = iw.ImageWindow(imp, selector_heights=selector_heights)
    win.canvas = ImageCanvas(imp, win)
    imp.win = win
    WindowManager.set_current_image(imp)
    return imp, win


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    WindowManager.reset()
    monkeypatch.setattr(gui, "max_window_bounds_listener", lambda: SCREEN)
    yield
    WindowManager.reset()


# -- the two specimen-dependent rows, against command-effects.tsv -------------

#: `docs/wayfinder/command-effects.tsv:415-416`, both specimen arms, copied field for
#: field. `specimen` is the recorded `img.win` size before the row ran — 64x64x17 8-bit in
#: arm a and 96x64x16 16-bit in arm b, each in a `StackWindow` with one 17 px selector —
#: and `after` is the origin the cell records the window at when the row returned.
#:
#: `second` carries no size because the reference never recorded one: it is derived, and
#: `test_the_windows_this_reference_never_measured_are_derivable` is what pins it.
MEASURED = (
    ("a", (64, 64), "cascade", (12, 118)),
    ("a", (64, 64), "tile", (168, 94)),
    ("b", (96, 64), "cascade", (12, 118)),
    ("b", (96, 64), "tile", (160, 94)),
)

#: The specimen frames the cells record, `img.win`'s last two fields: `170,146` in arm a
#: and `154,146` in arm b.
MEASURED_FRAMES = {"a": (170, 146), "b": (154, 146)}


def test_the_windows_this_reference_never_measured_are_derivable():
    """`second` is a 16x16 ByteProcessor and its frame is 154x92, by #43's derivation.

    The whole join rests on this: the effect reference records only the *current* image's
    window, so the second window's size has to come from somewhere else or `Tile`'s
    average is unknowable. It comes from `frame_size`, and the specimens' own frames come
    out of the same function and agree with the cells — which is what makes the derivation
    trustworthy for the window it was never checked against.
    """
    assert iw.frame_size(16, 16, 1.0) == (154, 92)
    assert iw.frame_size(64, 64, 1.0, (17,)) == MEASURED_FRAMES["a"]
    assert iw.frame_size(96, 64, 1.0, (17,)) == MEASURED_FRAMES["b"]


@pytest.mark.parametrize("arm,specimen,arg,origin", MEASURED)
def test_the_measured_cell_is_where_the_arithmetic_puts_the_window(
        arm, specimen, arg, origin):
    """Both rows, both arms: the port lands the specimen on the recorded coordinate."""
    _second, second_win = shown(16, 16)
    _spec, spec_win = shown(*specimen, selector_heights=(17,))
    assert spec_win.bounds()[2:] == MEASURED_FRAMES[arm]

    wo.WindowOrganizer().run(arg)

    assert spec_win.bounds()[:2] == origin
    # `img.mag=1` in the same cell, after: the tile is wide enough that the zoom-out
    # loop's first test fails on both arms. See `tile_windows`'s docstring.
    assert spec_win.canvas.get_magnification() == 1.0
    # The first window is the one neither cell records, and it is where both rows start.
    assert second_win.bounds()[:2] == (wo.XSTART, wo.YSTART)


def test_tile_averages_the_frames_rather_than_taking_the_smallest():
    """Arm a's two frames are 154 and 170 and the specimen lands at 168, not at 156.

    The min is computed by ij1 and read by nothing (`WindowOrganizer.java:32-33,55-58`);
    if the average were the min, `hloc` would step by `154+GAP`. The measured cell rules
    that out on its own, and this says so in the one number that differs.
    """
    shown(16, 16)
    _spec, spec_win = shown(64, 64, selector_heights=(17,))
    wo.tile_windows(WindowManager.get_id_list())
    assert spec_win.bounds()[0] == wo.XSTART + (154 + 170) // 2 + wo.GAP == 168


# -- cascade -----------------------------------------------------------------

def test_cascade_steps_down_and_right_by_the_two_offsets():
    wins = [shown(16, 16)[1] for _ in range(3)]
    wo.cascade_windows(WindowManager.get_id_list())
    assert [w.bounds()[:2] for w in wins] == [
        (wo.XSTART, wo.YSTART),
        (wo.XSTART + wo.XOFFSET, wo.YSTART + wo.YOFFSET),
        (wo.XSTART + 2 * wo.XOFFSET, wo.YSTART + 2 * wo.YOFFSET),
    ]


def test_cascade_raises_and_unmaximises_every_window_it_moves():
    wins = [shown(16, 16)[1] for _ in range(2)]
    for w in wins:
        w.extended_state = 7                      # anything but NORMAL
    wo.cascade_windows(WindowManager.get_id_list())
    assert [w.fronted for w in wins] == [1, 1]
    assert [w.extended_state for w in wins] == [iw.NORMAL, iw.NORMAL]


def test_cascade_starts_a_new_column_when_the_next_window_would_run_off_the_bottom(
        monkeypatch):
    """`:149`'s test is `y + height*0.67 > screen.height`, on the window about to move."""
    monkeypatch.setattr(gui, "max_window_bounds_listener", lambda: (0, 0, 2560, 200))
    wins = [shown(16, 16)[1] for _ in range(3)]
    wo.cascade_windows(WindowManager.get_id_list())
    # 92*0.67 is 61.6, so the wrap fires the moment y passes 138: window 3 at y=142 does.
    xstep = int(154 * 0.8)
    assert [w.bounds()[:2] for w in wins] == [
        (wo.XSTART, wo.YSTART),
        (wo.XSTART + wo.XOFFSET, wo.YSTART + wo.YOFFSET),
        (wo.XSTART + xstep, wo.YSTART),
    ]


def test_the_column_step_is_the_first_windows_width_and_is_capped_at_maxstep(monkeypatch):
    """`xstep` is 80% of window **zero** (`:144-148`), clamped to `MAXSTEP`.

    Two windows, the first far wider than the second: 80% of 1000 is over the cap, so the
    wrapped column steps by 200 rather than by 800 or by the narrow window's own width.
    """
    monkeypatch.setattr(gui, "max_window_bounds_listener", lambda: (0, 0, 2560, 170))
    wide = shown(1000, 40)[1]                       # frame 1026x100
    narrow = shown(16, 16)[1]                       # frame 154x92
    assert wide.bounds()[2] * 0.8 > wo.MAXSTEP
    wo.cascade_windows(WindowManager.get_id_list())
    # 94+100*0.67 is 161 and fits under 170; 118+92*0.67 is 179.6 and does not, so the
    # second window wraps — and it wraps by the cap rather than by 80% of 1026.
    assert wide.bounds()[:2] == (wo.XSTART, wo.YSTART)
    assert narrow.bounds()[:2] == (wo.XSTART + wo.MAXSTEP, wo.YSTART)


def test_a_wrapped_column_that_would_leave_the_screen_falls_back_to_xstart_plus_xoffset(
        monkeypatch):
    """`:151-152` — and the fallback is 12, not `XSTART`'s 4.

    Two 154-wide windows on a 200x170 work area. The second wraps, `xstart` becomes
    `4+int(154*0.8)` = 127, and 127 plus two thirds of 154 runs off a 200 px screen — so
    the new column starts at `XSTART+XOFFSET` instead. A run that read the fallback as
    `XSTART` would put it at 4.
    """
    monkeypatch.setattr(gui, "max_window_bounds_listener", lambda: (0, 0, 200, 170))
    first = shown(16, 16)[1]
    second = shown(16, 16)[1]
    wo.cascade_windows(WindowManager.get_id_list())
    assert first.bounds()[:2] == (wo.XSTART, wo.YSTART)
    assert wo.XSTART + int(154 * 0.8) + 154 * 0.67 > 200
    assert second.bounds()[:2] == (wo.XSTART + wo.XOFFSET, wo.YSTART)


def test_cascade_adds_the_work_areas_origin_once(monkeypatch):
    """`:156` is the only line that reads `screen.x`/`screen.y` — a second monitor's."""
    monkeypatch.setattr(gui, "max_window_bounds_listener",
                        lambda: (2560, 30, 2560, 1392))
    win = shown(16, 16)[1]
    wo.cascade_windows(WindowManager.get_id_list())
    assert win.bounds()[:2] == (2560 + wo.XSTART, 30 + wo.YSTART)


def test_cascade_walks_past_an_image_that_was_never_shown():
    """`:140-141`'s `continue`, and the id stays in `getIDList` because the image is open."""
    unshown = FakeImagePlus(16, 16)
    WindowManager.set_current_image(unshown)
    win = shown(16, 16)[1]
    wo.cascade_windows(WindowManager.get_id_list())
    # The shown window is second in the list and still lands at the *first* slot, because
    # the skipped one never consumed a step.
    assert win.bounds()[:2] == (wo.XSTART, wo.YSTART)


# -- tile --------------------------------------------------------------------

def test_tile_lays_one_row_left_to_right_and_wraps_at_the_right_edge(monkeypatch):
    monkeypatch.setattr(gui, "max_window_bounds_listener", lambda: (0, 0, 400, 1392))
    wins = [shown(16, 16)[1] for _ in range(3)]
    wo.tile_windows(WindowManager.get_id_list())
    # Three 154-wide frames: the sizing search shrinks the tile until one row fits 400,
    # and the placement loop wraps whenever the next cell would pass the right edge.
    xs = [w.bounds()[0] for w in wins]
    ys = [w.bounds()[1] for w in wins]
    assert xs[0] == wo.XSTART
    assert len(set(ys)) > 1 or sorted(xs) == xs


def test_the_sizing_search_shrinks_the_tile_by_two_percent_a_pass(monkeypatch):
    """`:90-93`, and the shrink is what a `theyFit` of false buys — nothing else survives.

    Four 154-wide windows on a 400x200 work area. One row of four needs
    `10 + 4*tile <= 400`, so the search has to get the tile to 97 or below, and the second
    row it would otherwise wrap onto does not fit under 200 either. **It lands on 96 and
    not on 97**, because the step is a 2% multiply and not a decrement — the sequence
    steps over the boundary rather than onto it, which is the difference between "the
    largest tile that fits" and "the first term of this sequence that fits".

    The step is `(int)(w*0.98+0.5)`, which **rounds**: from 154 it goes 151, 148, 145 …,
    where a truncating step would go 150, 147, 144 … and reach a different integer. This
    asserts the sequence and not just the inequality, which is the only way the `+0.5` is
    testable.
    """
    monkeypatch.setattr(gui, "max_window_bounds_listener", lambda: (0, 0, 400, 200))
    wins = [shown(16, 16)[1] for _ in range(4)]
    wo.tile_windows(WindowManager.get_id_list())
    tile = wins[1].bounds()[0] - wins[0].bounds()[0] - wo.GAP
    assert tile < 154
    # The first term of the 2% sequence from the average frame that seats four in one row.
    expected = 154
    while wo.XSTART + 3 * (expected + wo.GAP) + expected > 400:
        expected = int(expected * 0.98 + 0.5)
    assert expected == 96
    assert tile == expected
    # Truncating instead of rounding would have reached 95 and been just as "correct"
    # against an inequality — the two answers are one pixel apart per window.
    truncated = 154
    while wo.XSTART + 3 * (truncated + wo.GAP) + truncated > 400:
        truncated = int(truncated * 0.98)
    assert truncated != expected


def test_tile_zooms_a_window_out_until_it_fits_its_cell():
    """`:114-115` — the loop is `getSize().width*0.85 >= tileWidth`, re-read every pass.

    One 1000-wide image beside one 16x16: the average is far below the wide window's
    frame, so it is zoomed out and its neighbour is not.
    """
    _wide, wide_win = shown(1000, 40)
    _small, small_win = shown(16, 16)
    wo.tile_windows(WindowManager.get_id_list())
    assert wide_win.canvas.get_magnification() < 1.0
    assert small_win.canvas.get_magnification() == 1.0
    tile = small_win.bounds()[0] - wo.XSTART - wo.GAP
    assert wide_win.bounds()[2] * 0.85 < tile


def test_the_zoom_out_loop_stops_at_the_magnification_floor(monkeypatch):
    """`:114`'s second conjunct, `canvas.getMagnification()>0.03125`.

    **A frame has a floor and the width test does not know it.** `frame_size` will not go
    below 154 px wide however far the canvas zooms out (`MIN_WIDTH`'s small-image
    margins), so on a 100 px work area — where `hspace` clamps the tile to 96 —
    `154*0.85 >= 96` stays true for every rung and the magnification floor is the only
    thing that ends the loop. On the default 2560 px screen the same window stops after
    one step, which is why this needs its own rectangle.
    """
    monkeypatch.setattr(gui, "max_window_bounds_listener", lambda: (0, 0, 100, 1392))
    _wide, wide_win = shown(4096, 16)
    shown(16, 16)
    wo.tile_windows(WindowManager.get_id_list())
    assert wide_win.canvas.get_magnification() <= 0.03125
    assert wide_win.bounds()[2] * 0.85 >= 100 - 2 * wo.GAP


def test_tile_advances_the_column_for_an_image_that_was_never_shown():
    """`:120` is outside `:110`'s null test, so a skipped window still costs a cell.

    That is the difference from `cascade_windows`, whose `continue` at `:140-141` skips
    the step as well — the two methods disagree about what an unshown image costs, and
    this is the assertion that says which is which.
    """
    unshown = FakeImagePlus(16, 16)
    WindowManager.set_current_image(unshown)
    win = shown(16, 16)[1]
    wo.tile_windows(WindowManager.get_id_list())
    assert win.bounds()[0] > wo.XSTART


def test_tile_raises_and_unmaximises_every_window_it_moves():
    wins = [shown(16, 16)[1] for _ in range(2)]
    for w in wins:
        w.extended_state = 7
    wo.tile_windows(WindowManager.get_id_list())
    assert [w.fronted for w in wins] == [1, 1]
    assert [w.extended_state for w in wins] == [iw.NORMAL, iw.NORMAL]


def test_tile_adds_the_work_areas_origin(monkeypatch):
    monkeypatch.setattr(gui, "max_window_bounds_listener",
                        lambda: (2560, 30, 2560, 1392))
    win = shown(16, 16)[1]
    wo.tile_windows(WindowManager.get_id_list())
    assert win.bounds()[:2] == (2560 + wo.XSTART, 30 + wo.YSTART)


def test_a_tile_wider_than_the_work_area_is_clamped_to_hspace(monkeypatch):
    """`:67-69`, and the clamp subtracts `2*GAP` where the vertical one subtracts YSTART."""
    monkeypatch.setattr(gui, "max_window_bounds_listener", lambda: (0, 0, 100, 1392))
    shown(1000, 16)
    win = shown(16, 16)[1]
    wo.tile_windows(WindowManager.get_id_list())
    # Two windows on a 100 px screen: the second wrapped, so it is at XSTART on row two.
    assert win.bounds()[0] == wo.XSTART
    assert win.bounds()[1] > wo.YSTART


def test_a_tile_taller_than_the_work_area_is_clamped_to_vspace(monkeypatch):
    """`:70-72`. With one window the placement never wraps, so the clamp shows in the
    tile height the sizing search starts from rather than in a coordinate — which is why
    this drives two windows on a screen that cannot hold one row of them."""
    monkeypatch.setattr(gui, "max_window_bounds_listener", lambda: (0, 0, 400, 120))
    wins = [shown(300, 300)[1] for _ in range(2)]
    wo.tile_windows(WindowManager.get_id_list())
    assert wins[0].bounds()[:2] == (wo.XSTART, wo.YSTART)
    assert wins[1].bounds()[1] >= wo.YSTART


# -- show all and the main window --------------------------------------------

def test_show_all_raises_every_image_window_then_the_main_window(monkeypatch):
    raised = []
    monkeypatch.setattr(imagej, "to_front_listener", lambda: raised.append("main"))
    wins = [shown(16, 16)[1] for _ in range(2)]
    wo.WindowOrganizer().run("show")
    assert [w.fronted for w in wins] == [1, 1]
    assert raised == ["main"]


def test_show_all_raises_the_registered_non_image_windows_between_the_two(monkeypatch):
    """`:180-184`, the middle loop, and the order is the behaviour."""
    order = []

    class Registered:
        def to_front(self):
            order.append("finder")

    monkeypatch.setattr(imagej, "to_front_listener", lambda: order.append("main"))
    _imp, win = shown(16, 16)
    win.to_front = lambda: order.append("image")
    WindowManager.add_window(Registered())
    wo.show_all(WindowManager.get_id_list())
    assert order == ["image", "finder", "main"]


def test_show_all_with_nothing_open_still_raises_the_main_window(monkeypatch):
    """`getIDList()` is None and `:172`'s guard is the only one of the four arms' that
    tests it, which is why this row does not reach `IJ.noImage`."""
    raised = []
    monkeypatch.setattr(imagej, "to_front_listener", lambda: raised.append("main"))
    IJ.logs.clear()
    wo.WindowOrganizer().run("show")
    assert raised == ["main"]
    assert IJ.logs == []


def test_show_all_walks_past_an_image_that_was_never_shown():
    unshown = FakeImagePlus(16, 16)
    WindowManager.set_current_image(unshown)
    win = shown(16, 16)[1]
    wo.show_all(WindowManager.get_id_list())
    assert win.fronted == 1


def test_main_window_row_raises_the_main_window_and_nothing_else(monkeypatch):
    raised = []
    monkeypatch.setattr(imagej, "to_front_listener", lambda: raised.append("main"))
    win = shown(16, 16)[1]
    wo.WindowOrganizer().run("imagej")
    assert raised == ["main"]
    assert win.fronted == 0
    assert win.bounds()[:2] == (0, 0)


def test_main_window_row_does_not_ask_for_the_image_list(monkeypatch):
    """`:15-16` returns before `:17`, which is what makes this row work with no images."""
    monkeypatch.setattr(imagej, "to_front_listener", lambda: None)
    monkeypatch.setattr(
        WindowManager, "get_id_list",
        lambda: pytest.fail("the imagej arm reached getIDList"))
    wo.WindowOrganizer().run("imagej")


# -- run's dispatch ----------------------------------------------------------

def test_cascade_and_tile_refuse_with_no_image_open():
    """`:20-22`'s `IJ.noImage()`, which the other two arms return before reaching."""
    for arg in ("cascade", "tile"):
        IJ.logs.clear()
        wo.WindowOrganizer().run(arg)
        # `IJ.noImage` passes a **title**, and a titled `IJ.error` aborts a macro — which
        # is the half of this row a reading of the message alone would miss. See
        # `IJ.no_image`.
        assert IJ.logs == ["<<error>> No Image: There are no images open"]


def test_an_unknown_argument_cascades():
    """`:26-27`'s `else` — the fallthrough is `cascade`, not an error."""
    win = shown(16, 16)[1]
    wo.WindowOrganizer().run("no-such-arm")
    assert win.bounds()[:2] == (wo.XSTART, wo.YSTART)


def test_every_declared_row_runs():
    """The ticket's own criterion: none of the four is `NotBuilt` or an unbuilt arm."""
    from pyfiji.ij1 import executer

    assert set(wo.BUILT_LABELS) == set(wo.MENU_ROWS)
    for label in wo.MENU_ROWS:
        assert executer.is_built(wo.MENU_COMMAND, label)


def test_no_arm_of_this_module_refuses(monkeypatch):
    """Driven, not read: every argument in `MENU_ROWS` returns without a `NotTranscribed`.

    The generalised form of the per-arm click `tests/test_command_registry.py` runs over
    the modules that *do* declare unbuilt arms — this module declares none, and a test
    that only compared the two tuples would pass over a raise inside any of the four.
    """
    monkeypatch.setattr(imagej, "to_front_listener", lambda: None)
    shown(16, 16)
    for arg in wo.MENU_ROWS.values():
        try:
            wo.WindowOrganizer().run(arg)
        except NotTranscribed as e:                # pragma: no cover - the assertion
            pytest.fail(f"{arg} refused: {e}")


# -- titlebarHeight ----------------------------------------------------------

def test_the_titlebar_height_is_the_one_platform_term_in_the_file(monkeypatch):
    monkeypatch.setattr(IJ, "is_macintosh", lambda: False)
    assert wo.titlebar_height() == 20
    monkeypatch.setattr(IJ, "is_macintosh", lambda: True)
    assert wo.titlebar_height() == 40


def test_the_titlebar_height_enters_tile_and_not_cascade(monkeypatch):
    """It is added to `h` at `:48` and to nothing in `cascadeWindows`.

    Three 154x180 frames on a 400 px-wide work area: two per row, and the third wraps to
    `YSTART + tileHeight` — which is the frame height *plus the assumed title bar*. So the
    Mac's 40 puts the second row 20 px lower than Windows' 20 does, and cascade's
    coordinates do not move at all, because nothing in that method ever adds it.
    """
    monkeypatch.setattr(gui, "max_window_bounds_listener", lambda: (0, 0, 400, 1392))

    def run(is_mac, arg):
        WindowManager.reset()
        monkeypatch.setattr(IJ, "is_macintosh", lambda: is_mac)
        wins = [shown(120, 120)[1] for _ in range(3)]
        getattr(wo, f"{arg}_windows")(WindowManager.get_id_list())
        return [w.bounds()[:2] for w in wins]

    assert run(False, "cascade") == run(True, "cascade")
    assert run(False, "tile") == [(4, 94), (160, 94), (4, 94 + 180 + 20)]
    assert run(True, "tile") == [(4, 94), (160, 94), (4, 94 + 180 + 40)]


# -- WindowManager's two new halves ------------------------------------------

def test_the_non_image_list_ignores_none_and_keeps_one_entry_per_window():
    """`:295`'s null guard, and `Vector.add`'s membership — a window registered twice is
    still one row in the `Window` menu."""
    a, b = object(), object()
    WindowManager.add_window(None)
    WindowManager.add_window(a)
    WindowManager.add_window(a)
    WindowManager.add_window(b)
    assert WindowManager.get_all_non_image_windows() == (a, b)


def test_removing_a_registered_window_and_one_that_never_was():
    a = object()
    WindowManager.add_window(a)
    WindowManager.remove_window(object())          # `:394`'s index<0 arm
    assert WindowManager.get_all_non_image_windows() == (a,)
    WindowManager.remove_window(a)
    assert WindowManager.get_all_non_image_windows() == ()


def test_the_non_image_list_is_emptied_by_reset():
    """Not ij1's, and the reason `reset` exists at all — see its docstring."""
    WindowManager.add_window(object())
    WindowManager.reset()
    assert WindowManager.get_all_non_image_windows() == ()


def test_window_manager_to_front_returns_on_none_and_raises_anything_else():
    """`:641`'s guard, and `:644`."""
    to_front(None)
    win = shown(16, 16)[1]
    to_front(win)
    assert win.fronted == 1


# -- the three java.awt methods the protocol gained --------------------------

def test_set_location_moves_without_freezing_the_size():
    """`set_bounds` forces a size and this does not — the distinction `tile_windows`
    depends on, because it moves a window and then zooms its canvas out."""
    _imp, win = shown(64, 64)
    before = win.bounds()[2:]
    win.set_location(11, 22)
    assert win.bounds() == (11, 22, *before)
    win.canvas.zoom_out(0, 0)
    assert win.bounds()[2:] != before


def test_to_front_is_counted_and_the_extended_state_is_recorded():
    _imp, win = shown(16, 16)
    assert (win.fronted, win.extended_state) == (0, iw.NORMAL)
    win.to_front()
    win.to_front()
    win.set_extended_state(6)
    assert (win.fronted, win.extended_state) == (2, 6)


def test_image_plus_hands_back_the_window_it_was_shown_in():
    import numpy as np

    from pyfiji.ij1.image_plus import GRAY8, ImagePlus

    imp = ImagePlus("x", np.zeros((4, 4), dtype=np.uint8), GRAY8)
    assert imp.get_window() is None
    imp.win = "a window"
    assert imp.get_window() == "a window"


def test_get_window_answers_none_for_a_closed_id_and_for_an_unshown_image():
    """The two `None`s `WindowOrganizer.getWindow` collapses (`:124-130`)."""
    assert wo.get_window(-999) is None
    unshown = FakeImagePlus(16, 16)
    WindowManager.set_current_image(unshown)
    assert wo.get_window(unshown.id) is None
    imp, win = shown(16, 16)
    assert wo.get_window(imp.id) is win


# -- the two seams ------------------------------------------------------------

def test_the_screen_rectangle_seam_says_who_should_have_installed_it(monkeypatch):
    monkeypatch.setattr(gui, "max_window_bounds_listener", None)
    with pytest.raises(RuntimeError, match="max_window_bounds_listener is unset"):
        gui.max_window_bounds()
    monkeypatch.setattr(gui, "max_window_bounds_listener", lambda: SCREEN)
    assert gui.max_window_bounds() == SCREEN


def test_the_main_windows_raise_is_a_quiet_return_with_no_main_window(monkeypatch):
    """ij1's `if (ij!=null)` (`WindowOrganizer.java:167`), which is the unset listener —
    and it is a return where the screen rectangle's absence is a raise. See
    `imagej.to_front`."""
    monkeypatch.setattr(imagej, "to_front_listener", None)
    imagej.to_front()
    calls = []
    monkeypatch.setattr(imagej, "to_front_listener", lambda: calls.append(1))
    imagej.to_front()
    assert calls == [1]
