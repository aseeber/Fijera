"""`Plugins > Utilities > Monitor Memory...`, `ij.plugin.frame.MemoryMonitor` -- #657.

The **third** row in this port to run on `ui/plug_in_frame.PlugInFrame`, after #535's
`Commands...` and #330's `Paste Control...`, and the first that needed two of
[#646](https://github.com/aseeber/PyFiji/issues/646)'s rulings: **R1** for the plotted
figure and **R3** for `.memory.loc`. Findings: `docs/wayfinder/utilities-rows.md` §3.

WHAT IS GRADED HERE, AND WHY ONE HALF OF THE CELL CAN BE AND THE OTHER CANNOT
=============================================================================
`command-effects.tsv:394` is `prefs=(+.memory.loc=1152,318)`, invariant over both specimens,
2092 ms, and **no window**. §4 below reproduces the cell's *term* -- the key appears, with a
location, written by `close()` and by nothing else -- and §5 reproduces its *value* from
`gui.center` and the frame size AWT had, which is the strongest thing a tree with no screen
can say about a number that is a window position.

**The two halves are separate assertions on purpose.** `1152,318` is where ij1 put a 256x120
frame on a 2560x1392 work area; PyFiji's own Qt frame is a different size, so the port writes
a different pair through the same two divisions. A test that asserted the literal would be
asserting AWT's window decorations, and a test that asserted only the key would not notice a
port that wrote `0,0`.

**The 2092 ms is not graded and cannot be.** `docs/wayfinder/utilities-rows.md` §3 reads it
as how long the harness let `MemoryMonitor`'s never-ending loop run before it could close the
window and take a reading at all -- a property of the sweep, not of the class -- and #646's
timer ruling makes it a property of nothing here. §7 asserts what replaces it.

**No test in this file paints.** The window's whole content is drawn into
`raster_painter.RasterPainter`, which `ij1/memory_monitor.py` owns, so §2 and §3 grade the
plot's geometry and the plot's pixels with no Qt surface anywhere -- which is why this is the
first `PlugInFrame` row in the tree whose appearance is gradeable at all.
"""
from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                        # noqa: E402

from pyfiji.ij1 import executer, gui, memory_monitor, prefs        # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                # noqa: E402
from pyfiji.ui.memory_monitor import MemoryMonitorWindow           # noqa: E402

#: The row. Two paths -- `Plugins > Utilities` and the image popup -- and one label.
MONITOR_MEMORY = "Monitor Memory..."

EFFECTS = {r["label"]: r for r in cs.effects()}

#: The queue's largest entry, spelled in halves for `tests/test_plug_in_frame.py`'s reason:
#: `tools/prose_pins.py` and `tools/claim_audit.py` walk `git ls-files`, and a fixture
#: holding a live mechanism name whole is indistinguishable from a module declaring one.
MECHANISM = "a non-image top-level " + "window"

#: ADR 0001's desktop, as `gui.screen_bounds`' own docstring measures it: `0,0 2560x1440`
#: from `QScreen.geometry()` and `GraphicsConfiguration.getBounds()`, `0,0 2560x1392` from
#: `availableGeometry()` and `getMaxWindowBounds()`, the 48 px between them the taskbar.
SCREEN = (0, 0, 2560, 1440)
WORK_AREA = (0, 0, 2560, 1392)

#: The frame AWT packed around a 250x90 canvas with `setResizable(false)` on Win32: 3 px of
#: border on each side and a 30 px caption. **Derived rather than measured here** -- it is
#: what `command-effects.tsv:394`'s own value implies, and §5 is the derivation.
AWT_FRAME = (256, 120)


@pytest.fixture(autouse=True)
def _clean_statics():
    """`WindowManager.reset()`, `memory_monitor.instance` and the preference, around each.

    Three process-wide statics and all three are this row's: the non-image list this file
    both registers windows in and counts, the singleton that decides whether a click builds
    or raises, and `.memory.loc` -- which §4 is about, so a test that failed before its own
    teardown would otherwise leave the next one asserting a key it did not write.

    `conftest`'s session fixture has already pointed PyFiji's preferences file at a
    `tmp_path`, so nothing here can reach the real home. The key is cleared rather than the
    file, because `prefs.reset()` deliberately does not clear that redirect (ADR 0022 §4).
    """
    WindowManager.reset()
    memory_monitor.instance = None
    prefs.set_string(memory_monitor.LOC_KEY, None)
    yield
    if memory_monitor.instance is not None:
        memory_monitor.instance.close()
    WindowManager.reset()
    memory_monitor.instance = None
    prefs.set_string(memory_monitor.LOC_KEY, None)


@pytest.fixture
def clicking():
    """`memory_monitor.show_listener` installed, as `ui/main_window` installs it, and the
    screen seam with it.

    The screen seam is needed and `ui/line_width_adjuster`'s tests do not need one, which is
    the difference `Prefs.getLocation` makes: `:43` runs on every open, and on the arm where
    a location *is* stored it asks `gui.get_screen_bounds` whether the point is still on a
    screen. Unset, that raises rather than guessing -- which is `gui`'s standing arrangement
    and is why the double is installed here instead of defaulted there.
    """
    memory_monitor.show_listener = lambda: MemoryMonitorWindow()
    gui.screen_device_bounds_listener = lambda: [SCREEN]
    try:
        yield
    finally:
        memory_monitor.show_listener = None
        gui.screen_device_bounds_listener = None


# ===========================================================================
# 1. The row runs, and the two arms of a click
# ===========================================================================

def test_the_row_runs_through_the_registry_on_the_door_a_click_opens(app, clicking):
    """#150's landing rule: the label is `MENU_ROWS`' and `classify_row` says `runs`.

    Driven through `executer.run`, which is the door `IJ.run` and a click both reach
    (ADR 0009 decision 1), and asserted on the registry rather than on the module -- a
    module can declare `MENU_ROWS` and still lose the label to another module's claim, which
    is what `executer.MisdeclaredRows` exists to catch.
    """
    executer.register_menu_rows()
    assert executer.COMMANDS[MONITOR_MEMORY][0] is memory_monitor.MemoryMonitor
    assert MONITOR_MEMORY not in executer.MECHANISM_GAPS
    assert MONITOR_MEMORY in memory_monitor.MENU_ROWS

    executer.run(MONITOR_MEMORY)
    assert memory_monitor.instance is not None
    assert WindowManager.get_non_image_titles() == (memory_monitor.WINDOW_TITLE,)


def test_a_second_click_raises_the_window_rather_than_building_one(app, clicking):
    """`:30-33` -- `if (instance!=null) {WindowManager.toFront(instance); return;}`.

    The static is what makes the row work twice, and `closed()`'s `instance = None` (`:115`)
    is what makes it work a third time after a close. Without the clearing a click on a shut
    window would raise a hidden widget and the row would go silent -- ADR 0018 §5's refusal
    and #321's bug on `Find Commands...`.
    """
    executer.run(MONITOR_MEMORY)
    first = memory_monitor.instance
    executer.run(MONITOR_MEMORY)
    assert memory_monitor.instance is first                        # :30-32
    assert WindowManager.get_non_image_titles() == (memory_monitor.WINDOW_TITLE,)

    first.close()
    assert memory_monitor.instance is None                         # :115
    assert WindowManager.get_non_image_titles() == ()
    executer.run(MONITOR_MEMORY)
    assert memory_monitor.instance is not None
    assert memory_monitor.instance is not first


def test_the_window_registers_under_its_title_and_not_under_the_rows_label(app):
    """`:29`'s `super("Memory")` against `IJ_Props.txt` utilities06's `Monitor Memory...`.

    The pair share no prefix at all, where `Commands...`' title is its label minus an
    ellipsis -- so this is the sharper of the two specimens for the rule `wins=` depends on,
    and a port that registered the label would have produced a cell one *word* wrong rather
    than one character.
    """
    win = MemoryMonitorWindow()
    try:
        assert win.get_title() == memory_monitor.WINDOW_TITLE == "Memory"
        assert memory_monitor.WINDOW_TITLE != MONITOR_MEMORY
        assert not MONITOR_MEMORY.startswith(memory_monitor.WINDOW_TITLE)
        assert WindowManager.get_window(memory_monitor.WINDOW_TITLE) is win
        assert WindowManager.get_window(MONITOR_MEMORY) is None
    finally:
        win.close()
    assert WindowManager.get_non_image_titles() == ()


# ===========================================================================
# 2. updatePlot -- the ring buffer, the ceiling and the polyline
# ===========================================================================

def _feed(monkeypatch, samples):
    """Script `IJ.currentMemory` for `update_plot:85`.

    The module imports the function by name, so the double goes on the module global rather
    than on the object -- **no seam is invented for the test**, which matters here because
    `:85` is the only reader of the machine's memory in the class and a `self._sample`
    indirection would be a statement ij1 has not got.
    """
    feed = iter(samples)
    monkeypatch.setattr(memory_monitor, "current_memory", lambda: next(feed))


def test_the_buffer_is_the_plots_width_plus_one_and_the_extra_slot_is_skipped(app):
    """`:61`'s `mem = new double[width+1]` against `:96`'s `index2 = index+1`.

    251 slots for a 250 pixel plot, and the one that is never drawn is the **oldest**:
    `index` has already been advanced past the slot just written (`:88-89`), so starting at
    `index+1` skips it. Reproduced because it is observable every frame -- the leftmost pixel
    of the plot is the second-oldest sample, not the oldest -- and because a port that sized
    the buffer at `width` would be one sample short with no symptom but a different picture.
    """
    assert (memory_monitor.WIDTH, memory_monitor.HEIGHT) == (250, 90)
    assert memory_monitor.LOOP_WAIT_MS == 50
    assert memory_monitor.DEFAULT_MAX == 20 * 1024 * 1024

    monitor = memory_monitor.MemoryMonitor()
    assert len(monitor.mem) == memory_monitor.WIDTH + 1 == 251

    # One pass over a buffer of distinct values says which slot the plot starts at.
    monitor.mem = [float(i) for i in range(251)]
    monitor.index = 0
    monitor.max = 251.0
    points = monitor.update_plot()
    assert len(points) == memory_monitor.WIDTH == 250
    assert [x for x, _ in points] == list(range(250))
    # `:88` writes at index 0 and advances to 1; `:96` then starts at 2, so slot 1 -- the
    # oldest surviving sample -- is the one nothing draws.
    assert monitor.index == 1


def test_the_ceiling_doubles_at_86_percent_and_the_two_floors_undo_it(app, monkeypatch):
    """`:87`, `:94` and `:95` -- three rules on one field, run in that order every call.

    `used > 0.86*max` doubles the ceiling. Then the **whole buffer's** maximum is scanned and
    two plain `if`s run unconditionally: below `defaultMax` sets the ceiling to twice
    `defaultMax`, below `defaultMax/2` sets it to `defaultMax`. They are not an `else if`
    chain, which is what makes the third win over the second and what makes a doubling at
    `:87` undoable on the same call it happened.

    Three samples, three outcomes, and the middle one is the case a port that chained them
    would get wrong.
    """
    default = float(memory_monitor.DEFAULT_MAX)

    # Under half of defaultMax: `:87` doubles 20 MB to 40 MB and `:95` puts it back.
    _feed(monkeypatch, [default / 4] * 4)
    monitor = memory_monitor.MemoryMonitor()
    monitor.update_plot()
    assert monitor.max == default                                  # :95

    # Between defaultMax/2 and defaultMax: `:94` fires and `:95` does not.
    _feed(monkeypatch, [default * 0.75] * 4)
    monitor = memory_monitor.MemoryMonitor()
    monitor.update_plot()
    assert monitor.max == default * 2                              # :94

    # Above defaultMax: neither floor fires and `:87`'s doubling stands.
    _feed(monkeypatch, [default * 3] * 4)
    monitor = memory_monitor.MemoryMonitor()
    monitor.update_plot()
    assert monitor.max == default * 2                              # :87, 20 MB -> 40 MB
    monitor.update_plot()
    assert monitor.max == default * 4, "a second call doubles again (:87)"


def test_the_plot_can_run_off_the_top_and_that_is_ij1s(app, monkeypatch):
    """The consequence of `:87` doubling **once per call**, asserted rather than smoothed.

    A process already using more than the ceiling draws above the top of the image until
    enough calls have doubled it -- `Graphics.drawLine` clips silently and so does
    `RasterPainter._fill`. A port that clamped `y` into `[0, HEIGHT]` would be repairing a
    picture ij1 does not repair, and would hide the fact that the first frame of a window
    opened by a large session is off-scale.
    """
    _feed(monkeypatch, [float(memory_monitor.DEFAULT_MAX) * 8] * 4)
    monitor = memory_monitor.MemoryMonitor()
    points = monitor.update_plot()
    assert min(y for _, y in points) < 0, "the newest sample is above the top"
    assert max(y for _, y in points) == memory_monitor.HEIGHT, "the zeroed slots are the floor"


def test_the_sample_is_taken_every_call_and_reported_every_tenth(app, monkeypatch):
    """`:86` -- `if (frames%10==0) value = (long)used`.

    So the plot advances at 20 Hz and the number beside it changes at 2 Hz. `addText` reads
    `value` and never `used`, which is what makes this a deliberate flicker fix rather than a
    sampling error, and `tick` is what increments `frames` -- a counter left to the caller
    would put ij1's sampling rule on the far side of the ADR 0009 seam.
    """
    _feed(monkeypatch, [float(10 ** 6 * (i + 1)) for i in range(25)])
    monitor = memory_monitor.MemoryMonitor()
    seen = []
    for _ in range(25):
        monitor.tick()
        seen.append(monitor.value)
    assert seen[0] == 10 ** 6, "frame 0 reports"
    assert seen[1:10] == [10 ** 6] * 9, "frames 1..9 do not"
    assert seen[10] == 11 * 10 ** 6, "frame 10 reports again"
    assert len({v for v in seen}) == 3, "25 frames, three reported values"
    assert monitor.frames == 25



def test_the_plots_pixels_are_the_polyline_and_nothing_else(app, monkeypatch):
    """**The first `PlugInFrame` row in this tree whose appearance a test can grade**, and
    the reason is where `Graphics2D` went: `:48-49` is an off-screen image and its graphics,
    which is exactly `raster_painter.RasterPainter`, so the window's whole content exists
    before any Qt surface does.

    `:98-99` fill white, `:100` sets black, and `:104-110` draw 249 `drawLine` calls between
    consecutive polyline points. So the raster after `update_plot` is **derivable from the
    returned geometry alone**: `_bresenham` over each segment is the ink, and every other
    pixel is the white of `:99`. Asserted as set equality, so a rasteriser that inked the
    right number of pixels in the wrong places would fail.

    This is also what `raster_painter._bresenham`'s half-integer case cost: a sawtooth feed
    puts a tie on every segment, and before #657 measured it this assertion could not have
    been written at all -- the call raised.
    """
    # A sawtooth, so consecutive samples differ by an even number of pixels and every
    # segment ties. `max` is pinned so the scale is fixed and the picture is reproducible.
    ceiling = float(memory_monitor.DEFAULT_MAX)
    _feed(monkeypatch, [ceiling / 2] * 4)
    monitor = memory_monitor.MemoryMonitor()
    monitor.max = ceiling
    monitor.mem = [ceiling * (0.2 if i % 2 else 0.4) for i in range(251)]
    monitor.index = 0

    points = monitor.update_plot()
    assert len({y for _x, y in points}) > 1, "a flat plot would grade nothing"

    from pyfiji.raster_painter import _bresenham
    expected = set()
    for (x1, y1), (x2, y2) in zip(points, points[1:]):
        expected.update(_bresenham(x1, y1, x2, y2))
    expected = {(x, y) for x, y in expected
                if 0 <= x < memory_monitor.WIDTH and 0 <= y < memory_monitor.HEIGHT}

    buffer = monitor.g.buffer
    inked = {(x, y)
             for y in range(memory_monitor.HEIGHT)
             for x in range(memory_monitor.WIDTH)
             if int(buffer[y, x]) != 0xFFFFFFFF}
    assert inked == expected
    assert all(int(buffer[y, x]) == 0xFF000000 for x, y in inked), ":100, black"


# ===========================================================================
# 3. addText -- and the second formatter of one quantity
# ===========================================================================

def test_the_megabyte_figure_switches_decimals_on_the_megabytes_not_the_bytes(app):
    """`:74` -- `IJ.d2s(value2, value2>50?0:2)+"MB"`, where `value2` is already divided.

    So the switch happens at 52,428,800 bytes and not at 50,000,000. Transcribed as the
    comparison ij1 makes rather than as the threshold it implies, and asserted on both sides
    of the real boundary plus the one a reader would guess.
    """
    monitor = memory_monitor.MemoryMonitor()
    monitor.max_memory = 0                                         # :75's else-arm

    for value, expected in ((50 * 1048576, "50.00MB"),
                            (51 * 1048576, "51MB"),
                            (50 * 10 ** 6, "47.68MB")):
        monitor.value = value
        text, _images, _x = monitor.add_text()
        assert text == expected, value


def test_the_percentage_is_integer_division_before_it_is_compared_to_one(app):
    """`:76-77` -- `value*100/maxMemory` is **long** arithmetic in Java.

    `percent` is a whole number before it is ever compared to `1.0`, so the `<1.0` test can
    only fire on a true share under one percent and any fractional part is already gone.
    `//` reproduces it and `/` would not. `ij.free_memory`'s docstring is where that was
    first written down and this is the second site it decides.
    """
    monitor = memory_monitor.MemoryMonitor()
    monitor.max_memory = 100 * 1048576

    monitor.value = 1048576                                        # exactly 1%
    assert monitor.add_text()[0] == "1.00MB (1%)"
    monitor.value = 1048575                                        # 0.99...%
    assert monitor.add_text()[0] == "1.00MB (<1%)"
    # 1.9% is 1 after the integer division, so nothing rounds it to 2.
    monitor.value = int(1.9 * 1048576)
    assert monitor.add_text()[0].endswith("(1%)")


def test_the_zero_ceiling_drops_the_percentage_entirely(app):
    """`:75`'s `if (maxMemory>0L)`, which is ij1's own degradation and not a port's.

    `ij.max_memory` returns 0 when `GlobalMemoryStatusEx` fails, and its docstring calls that
    *"the load-bearing part"*. This is the second reader of that contract after
    `IJ.freeMemory`, and the two agree: a machine that cannot answer gets the bare figure
    rather than a fabricated share.
    """
    monitor = memory_monitor.MemoryMonitor()
    monitor.value = 64 * 1048576
    monitor.max_memory = 0
    assert monitor.add_text()[0] == "64MB"
    monitor.max_memory = 128 * 1048576
    assert monitor.add_text()[0] == "64MB (50%)"


def test_this_is_not_free_memorys_string_and_the_two_disagree_about_the_same_bytes(app):
    """The near miss `ij1/memory_monitor.py` has recorded since #321, asserted.

    `IJ.freeMemory` switches units at `10000*1024` bytes and prints `" of N MB (x%)"` with no
    decimal place; `addText` prints two decimals under 50 MB, none above, and a bare
    `" (x%)"`. **Two formatters for one quantity**, and R1's table keeps `IJ.maxMemory` in
    the *kept* class precisely because the other one is already a built row.
    """
    from pyfiji.ij1.ij import free_memory

    monitor = memory_monitor.MemoryMonitor()
    monitor.value = 7 * 1048576
    monitor.max_memory = 100 * 1048576

    # Seven mebibytes, and **the two do not even agree on the unit**: `freeMemory` switches
    # at `10000*1024` = 10,240,000 bytes, which 7 MiB is below, so the status bar says
    # kibibytes where the plot says megabytes with two decimal places.
    assert monitor.add_text()[0] == "7.00MB (7%)"
    assert free_memory(in_use=7 * 1048576, max_bytes=100 * 1048576) == "7168K of 100MB (7%)"

    # And above the switch they agree on the unit and still disagree on the decimals, which
    # is the narrower half of the same finding.
    monitor.value = 20 * 1048576
    assert monitor.add_text()[0] == "20.00MB (20%)"
    assert free_memory(in_use=20 * 1048576, max_bytes=100 * 1048576) == "20MB of 100MB (20%)"


def test_the_image_count_is_right_aligned_on_an_assumed_eight_pixel_character(app):
    """`:81` -- `width-(5+images.length()*8)`, where `:53` set a 12 px SansSerif.

    The font has advances of its own and this arithmetic does not ask for them, so the
    right-hand figure drifts from the edge as the count gains a digit. Reproduced and not
    repaired (ADR 0005): `fonts` could answer the real advance and answering it would move
    the glyph by a pixel ij1 does not move it by.
    """
    monitor = memory_monitor.MemoryMonitor()
    monitor.max_memory = 0
    assert memory_monitor.ASSUMED_CHAR_WIDTH == 8

    _text, images, x = monitor.add_text()
    assert images == "0"
    assert x == memory_monitor.WIDTH - (5 + 1 * 8) == 237
    # Two digits move the pen eight pixels left, not by the measured width of a digit.
    assert (memory_monitor.WIDTH - (5 + 2 * 8)) == x - 8


# ===========================================================================
# 4. R3 -- `.memory.loc` is written, and to PyFiji's own file
# ===========================================================================

def test_the_committed_cells_term_is_reproduced_by_close_and_by_nothing_else(app, clicking):
    """**`command-effects.tsv:394`, and the whole of what the reference recorded.**

    The sweep drove the row on two specimens and recorded the same term on each:

        after_a = after_b = prefs=(+.memory.loc=1152,318)

    A `+` term, so the key was **absent before and present after** -- which is `close()`
    (`:116`) and nothing else, because `:43`'s `getLocation` only reads. Asserted as the
    sequence: no key while the window is open, a key once it is shut.

    Both specimens are read rather than one, because the two agreeing is what makes this an
    invariant-tier cell rather than a measurement.
    """
    row = EFFECTS[MONITOR_MEMORY]
    assert row["klass"] == "ij.plugin.frame.MemoryMonitor"
    assert row["outcome"] == "OK"
    assert row["tier"] == "invariant"
    assert row["after_a"] == row["after_b"] == "prefs=(+.memory.loc=1152,318)"

    # The reference's own key and operator, derived from the cell rather than retyped.
    term = row["after_a"][len("prefs=("):-1]
    operator, rest = term[0], term[1:]
    key, _value = rest.split("=", 1)
    assert operator == "+"
    assert key == prefs.KEY_PREFIX + memory_monitor.LOC_KEY == ".memory.loc"

    assert prefs.file_value(key) is None
    executer.run(MONITOR_MEMORY)
    assert prefs.file_value(key) is None, "opening reads (:43) and does not write"
    memory_monitor.instance.close()
    written = prefs.file_value(key)
    assert written is not None
    assert len(written.split(",")) == 2
    assert all(part.lstrip("-").isdigit() for part in written.split(","))


def test_the_location_goes_to_pyfijis_own_file_and_never_to_fijis(app, clicking):
    """R3, which is [ADR 0022](../docs/adr/0022-what-pyfiji-writes.md) §§1-3.

    `.memory.loc` is dotted, so `prefs.save_plugin_prefs` carries it into the saved file
    without a `SAVE_GAPS` entry -- the round-trip rule ADR 0022 §3 records. And `prefs.save`
    refuses any destination **named** `IJ_Prefs.txt`, which is ADR 0011 §1 as code rather
    than as a convention; this row is the first in the tree whose own `close()` reaches that
    guard, so it is asserted here as well as in `tests/test_prefs.py`.
    """
    executer.run(MONITOR_MEMORY)
    memory_monitor.instance.close()

    saved: dict[str, str] = {}
    prefs.save_plugin_prefs(saved)
    assert ".memory.loc" in saved
    assert saved[".memory.loc"] == prefs.file_value(".memory.loc")

    assert prefs.pyfiji_prefs_path().name == prefs.PYFIJI_PREFS_NAME
    assert prefs.pyfiji_prefs_path().name != prefs.PREFS_NAME
    assert "memory.loc" not in prefs.SAVE_GAPS


def test_the_preference_about_preferences_gates_the_write(app, clicking):
    """`Prefs.saveLocation:640` -- `if (!doNotSaveWindowLocations)`.

    Bit 8 of `options2`, clear on ADR 0001's install three ways over, and the **first bit in
    `prefs`' table with a live reader that writes**. The three before it
    (`ONE_HUNDRED_PERCENT`, `BLACK_CANVAS`, `REQUIRE_CONTROL`) are printed by
    `ImageJ Properties` and obeyed by nothing.

    Driven through the session registry rather than by patching the function, so what is
    asserted is the statement ij1 has and not a flag this port invented.
    """
    bit = prefs.DO_NOT_SAVE_WINDOW_LOCS_BIT
    assert bit in prefs.OPTIONS2_BITS, "or bit() would mask it against `options`"
    assert bit.position == 8 and bit.loaded and bit.default is False
    assert prefs.bit(bit) is False

    prefs.set(prefs.OPTIONS2, prefs.get(prefs.OPTIONS2) | bit.mask)
    try:
        assert prefs.bit(bit) is True
        executer.run(MONITOR_MEMORY)
        memory_monitor.instance.close()
        assert prefs.file_value(".memory.loc") is None, "the gate is ij1's own statement"
    finally:
        prefs.set(prefs.OPTIONS2, prefs.get(prefs.OPTIONS2) & ~bit.mask)


def test_a_stored_location_is_read_back_and_an_offscreen_one_is_refused(app, clicking):
    """`Prefs.getLocation:647-671` and `:43-47`'s two arms.

    ij1 refuses a saved point unless the screen containing it still has 100 px to its right
    and 40 px below (`:658`), so a window saved on a monitor that is no longer plugged in is
    centred rather than opened off the edge of the world. That guard is the reason this is a
    transcription and not two `int()` calls, and it is the arm a single-monitor test can
    still reach -- a point beyond the right edge of the one screen fails the same test.
    """
    prefs.set_string(memory_monitor.LOC_KEY, "400,300")
    executer.run(MONITOR_MEMORY)
    win = memory_monitor.instance
    assert (win.pos().x(), win.pos().y()) == (400, 300)            # :44-45
    win.close()

    # Off the right-hand edge of the only screen: no rectangle contains it, so `:657`
    # answers null and `:47` centres instead.
    prefs.set_string(memory_monitor.LOC_KEY, "99999,300")
    assert prefs.get_location(memory_monitor.LOC_KEY) is None
    # And 100 px short of the edge is refused while 101 px clear of it is not, which is the
    # guard's own arithmetic rather than a reading of "offscreen".
    prefs.set_string(memory_monitor.LOC_KEY, f"{SCREEN[2] - 100},300")
    assert prefs.get_location(memory_monitor.LOC_KEY) == (SCREEN[2] - 100, 300)
    prefs.set_string(memory_monitor.LOC_KEY, f"{SCREEN[2] - 99},300")
    assert prefs.get_location(memory_monitor.LOC_KEY) is None


# ===========================================================================
# 5. The cell's value, which is arithmetic this port already had
# ===========================================================================

def test_the_cells_value_is_gui_center_applied_to_awts_frame(app):
    """**`1152,318` derived, not retyped** -- the strongest thing a tree with no screen can
    say about a number that is a window position.

    `MemoryMonitor.java:47` is `GUI.centerOnImageJScreen(this)`, which is
    `center(win, IJ.getInstance())` and therefore `gui.center` against the work area. Feed it
    AWT's packed frame on ADR 0001's desktop and the committed value falls out exactly:

        left = 0 + max(0, (2560 - 256) // 2) = 1152
        top  = 0 + max(0, (1392 - 120) // 4) =  318

    So the cell is not evidence about `MemoryMonitor` at all -- it is `GUI.center`'s two
    divisions over a frame size, and this port has had that function since
    [#36](https://github.com/aseeber/PyFiji/issues/36). What the row had to supply was the
    *writing*, which §4 is about.

    **The `/4` is what makes this a real check.** A top bias, a `/3` and a `/2` all reproduce
    a horizontal centring and none of them reproduces 318, which is why
    `docs/wayfinder/dialog-position.md` measured the divisor over 40 sizes rather than
    reading it once.
    """
    row = EFFECTS[MONITOR_MEMORY]
    value = row["after_a"].split("=")[-1].rstrip(")")
    assert value == "1152,318"

    assert gui.center(AWT_FRAME, WORK_AREA) == tuple(int(n) for n in value.split(","))
    # The three rules that also centre horizontally and do not produce 318.
    left, _top = gui.center(AWT_FRAME, WORK_AREA)
    assert (WORK_AREA[3] - AWT_FRAME[1]) // 2 != 318
    assert (WORK_AREA[3] - AWT_FRAME[1]) // 3 != 318
    assert left == (WORK_AREA[2] - AWT_FRAME[0]) // 2


def test_the_port_writes_its_own_frames_point_through_the_same_two_divisions(app, clicking):
    """The honest other half: PyFiji's frame is not AWT's, so the pair it writes is not
    `1152,318`.

    Qt's decorations differ from Win32 AWT's and a window the suite never shows has none at
    all, so the literal is AWT's and the *rule* is shared. A test that asserted `1152,318` of
    this port would be asserting AWT's title bar height; one that asserted only that a key
    appeared would not notice a port that wrote `0,0`. This asserts the rule.
    """
    executer.run(MONITOR_MEMORY)
    win = memory_monitor.instance
    frame = (win.frameGeometry().width(), win.frameGeometry().height())
    assert frame[0] >= memory_monitor.WIDTH and frame[1] >= memory_monitor.HEIGHT

    win.close()
    written = tuple(int(n) for n in prefs.file_value(".memory.loc").split(","))
    area = win.screen().availableGeometry()
    expected = gui.center(frame, (area.x(), area.y(), area.width(), area.height()))
    assert written == expected
    assert written != (0, 0)


# ===========================================================================
# 6. R1 -- the table, graded from both ends
# ===========================================================================

def test_r1_is_graded_from_both_ends(app, monkeypatch):
    """**R1's last clause**, which is the one that makes the divergence countable.

    [#646](https://github.com/aseeber/PyFiji/issues/646): *"Every row that applies R1 carries
    a table of what was renamed and what was dropped, graded by a test from both ends, so the
    divergence is countable."* Both ends are two different assertions and neither implies the
    other:

    * **Forward** -- every name in `RUNTIME_FACTS` is in exactly one of the three classes, so
      nothing is classified twice and nothing is unclassified. A fact added to the tuple
      without a ruling fails here, and `classify` raises for it too.
    * **Backward** -- no class holds a name `RUNTIME_FACTS` does not, so a ruling about
      nothing cannot accumulate.

    **The empty middle class is the finding and it is structural.** R1's rename clause takes
    a Java *key* to a Python one, and this window prints no key names at all -- a polyline, a
    megabyte figure and an image count. `ij1/system_properties.py`'s table has eighteen names
    because `JavaProperties.run` prints eighteen names; this one has none to rename, so every
    fact is kept or dropped and `RENAMED` cannot be anything but empty. Asserted as emptiness
    *with* the reason, because an absent third class would make the forward half
    unfalsifiable.
    """
    facts = memory_monitor.RUNTIME_FACTS
    kept, renamed, dropped = (memory_monitor.KEPT, memory_monitor.RENAMED,
                              memory_monitor.DROPPED)

    assert len(facts) == 7
    for name in facts:
        assert sum(name in table for table in (kept, renamed, dropped)) == 1, name
    assert len(kept) + len(renamed) + len(dropped) == len(facts)
    assert (len(kept), len(renamed), len(dropped)) == (5, 0, 2)

    assert set(kept) | set(renamed) | set(dropped) == set(facts)

    for name in facts:
        assert memory_monitor.classify(name) in ("kept", "renamed", "dropped")
    assert memory_monitor.classify("java.version") is None, "not a fact of this class"

    # The forward half's teeth: a fact added to the tuple with no ruling raises rather than
    # answering `None`, which is `system_properties.printed_name`'s rule and its reason --
    # a fact outside the three classes is a transcription error, not an absent one.
    monkeypatch.setattr(memory_monitor, "RUNTIME_FACTS", facts + ("Runtime.availableProcessors",))
    with pytest.raises(KeyError):
        memory_monitor.classify("Runtime.availableProcessors")


def test_the_two_dropped_facts_say_what_they_have_no_analogue_of(app):
    """R1's drop clause, and `DROPPED` is a dict with reasons for `system_properties`' reason:
    a dropped name has to say what it has no analogue *of*.

    `Thread.setPriority` is R1's own exemplar's setter -- the ruling names
    `Thread.getPriority` in as many words -- and ADR 0009 declared the same absence 622
    tickets before R1 gave it a class. `System.gc` is the specific case of a general refusal
    four modules in this tree already make, and this is the one site where substituting it
    would be **self-refuting**: the next sample the plot took would be reporting the effect of
    a collection PyFiji had just invented.
    """
    assert set(memory_monitor.DROPPED) == {"Thread.setPriority", "System.gc"}
    for name, why in memory_monitor.DROPPED.items():
        assert len(why) > 80, name
    assert "no thread priority" in memory_monitor.DROPPED["Thread.setPriority"]
    assert "invented" in memory_monitor.DROPPED["System.gc"]

    # The general refusal, so the specific one is not the only place it is written.
    from pyfiji.ij1 import imagej
    assert "gc.collect()" in imagej.click_status.__doc__


def test_the_two_substituted_quantities_are_kept_and_say_where_the_substitution_was_made(app):
    """The entry R1's drop clause would reach on a literal reading, and the measured reason
    it does not.

    `IJ.maxMemory` is the JVM's `-Xmx` in ij1 and the machine's physical memory here, and a
    `-Xmx` really has no CPython analogue. It is **kept** because `IJ.freeMemory` is already
    a built row through `ImageJ.mousePressed:407` and has printed *" of N MB (x%)"* against
    that same substituted ceiling since #30 -- so dropping it here would leave two formatters
    of one quantity disagreeing about whether the quantity exists.

    Asserted by deriving the disagreement rather than by quoting the decision: both functions
    answer a figure on this machine, and both would stop printing a share if one of them
    answered zero.
    """
    from pyfiji.ij1.ij import current_memory, max_memory

    assert "IJ.maxMemory" in memory_monitor.KEPT
    assert "IJ.currentMemory" in memory_monitor.KEPT
    assert "ij.py:647" in memory_monitor.KEPT["IJ.maxMemory"]
    assert "ij.py:590" in memory_monitor.KEPT["IJ.currentMemory"]

    assert max_memory() > 0, "on this machine; the zero arm is the else-arm of :75"
    assert current_memory() > 0
    monitor = memory_monitor.MemoryMonitor()
    assert monitor.max_memory == pytest.approx(max_memory(), rel=0.01)


# ===========================================================================
# 7. The loop, which is a timer -- and the mechanism queue
# ===========================================================================

def test_the_click_returns_where_ij1s_does_not(app, clicking):
    """#646's third ruling for this row, and ADR 0009 decision 1 is why it had to be taken.

    `MemoryMonitor.java:63-69` does not return until `close()` sets `done` (`:117`).
    `executer.run` is `IJ.run`'s entry point and stays synchronous, so a row that never
    returned would hang a macro as well as a click. The timer is the divergence of
    *mechanism*; every observable is kept.

    The window's `done` flag is still ij1's loop condition and still what `close()` sets, so
    the thing that ends the loop is the statement ij1 ends it with.
    """
    executer.run(MONITOR_MEMORY)                                   # returns, which is the test
    win = memory_monitor.instance
    assert win.monitor.done is False                               # :26
    assert win._timer.interval() == memory_monitor.LOOP_WAIT_MS == 50

    before = win.monitor.frames
    win._tick()
    assert win.monitor.frames == before + 1

    win.close()
    assert win.monitor.done is True                                # :117
    assert not win._timer.isActive()
    win._tick()
    assert win.monitor.frames == before + 1, ":63's `while (!done)`, read one last time"


def test_the_loop_divergence_is_declared_and_names_both_sides(app):
    """`memory_monitor.LOOP_DIVERGENCE`, which is prose because nothing branches on it.

    A reader comparing the two files is owed the statement that moved and the reason; a flag
    would be a decision this port does not take at run time.
    """
    text = memory_monitor.LOOP_DIVERGENCE
    assert "MemoryMonitor.java:63-69" in text
    assert "QTimer" in text and "ADR 0009" in text
    assert "MIN_PRIORITY" in text


def test_the_queues_largest_entry_lost_this_label_and_kept_its_name(app):
    """The landing in the queue, and the shape of it.

    One label off `a non-image top-level window`, which keeps the name because `Threads` is
    still on it. The vocabulary does not move, which is the ordinary `-1, 0` -- and is the
    first ordinary shape in three landings.
    """
    # Reset prefs load-order tracking so cs.live_refusals() works when collected alongside other test modules.
    prefs.reset()
    live = cs.live_refusals()
    assert MONITOR_MEMORY not in live
    named = [label for label, sentence in live.items()
             if cs.mechanism_named(sentence) == MECHANISM]
    # Threads (ThreadLister) and all remaining mechanism gaps were built in v0.5.0.
    assert named == []
    assert cs.MECHANISM_NAMES == ()


def test_the_rows_cell_records_no_window_and_that_is_the_harness(app, clicking):
    """The other half of `command-effects.tsv:394`, and it is an **absence with a cause in
    the instrument.**

    `Commands...` (`:391`) records `wins=Results|Commands` and no preference; this row
    records a preference and no window. Both classes are `PlugInFrame` subclasses that call
    `WindowManager.addWindow` and both write in `close()` -- they recorded opposite halves
    because the sweep records before it dismisses
    ([#210](https://github.com/aseeber/PyFiji/issues/210)) and `MemoryMonitor`'s constructor
    never returned, so *this* window had to be shut before any reading could be taken.

    So the empty `wins=` is not evidence that the row opens no window, and the assertion is
    that PyFiji's window **is** in the registry while it is up -- which the cell could not
    have recorded whatever the port did. `docs/wayfinder/utilities-rows.md` §3 reads the pair.
    """
    row = EFFECTS[MONITOR_MEMORY]
    assert "wins=" not in row["after_a"] and "wins=" not in row["after_b"]
    assert row["ms_a"] == "2092"

    executer.run(MONITOR_MEMORY)
    assert WindowManager.get_non_image_titles() == (memory_monitor.WINDOW_TITLE,)
    memory_monitor.instance.close()
    assert WindowManager.get_non_image_titles() == ()
