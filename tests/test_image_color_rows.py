"""`Image ▸ Color`'s six remaining rows, six ij1 classes, one submenu — #335.

`docs/wayfinder/image-color-rows.md` is the prose; this is what grades it. Three rows ran and
three refused on a mechanism, and the split was drawn by the **reference** rather than by the
classes: the three that ran are the three whose committed cell is an error message.

**Four and two since [#499](https://github.com/aseeber/PyFiji/issues/499)**, and the fourth
breaks that reading rather than extending it: `Color Picker...`' cell is not an error, it is a
window, and the row came back because the window class landed. So the split this file was
written around was a property of the *specimen set* while all six rows were cheap-or-blocked,
and it stops being one the moment a mechanism is paid — which is what §6 now says in two
pieces instead of one.

THE SPECIMENS ARE ONE CHANNEL EACH, AND THAT IS THE WHOLE OF WHY THREE ROWS ARE CHEAP
=====================================================================================
ADR 0014's two are `64x64x17:8bit` and `96x64x16:16bit`, both plain z-stacks. Neither is
composite, neither is RGB, and neither has 2 or 3 slices — so `Split Channels`,
`Arrange Channels...` and `Stack to RGB` are each measured hitting a type guard in their
first four statements, on both specimens, with a `THREW` outcome and a one-line log.
`Image ▸ Type`'s ticket ([#365](https://github.com/aseeber/PyFiji/issues/365)) found five
of seven rows the same way, so the shape is the **specimen set** and not the submenu.

WHAT EACH SECTION GRADES
========================
    §1  the six rows are discharged, and by which route             the registry
    §2  the three guards reproduce their cells' log and abort       command-effects.tsv
    §3  `splitRGB`'s two arms — the one that keeps and the one
        that empties what it was handed                             arithmetic
    §4  `getChannel`'s two guards and its frame-then-slice walk     arithmetic
    §5  `Show LUT`'s frame, derived here and measured there         command-effects.tsv
    §5b `Show LUT`'s picture, every pixel of it but the glyphs      flatten-reference.tsv
    §6  the three refusals, two mechanisms, one of them new         MECHANISM_GAPS
    §7  what the three running rows stop at one call further in     the refusals
    §8  the home `ChannelSplitter.splitRGB` moved to                filters3d
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                        # noqa: E402
import mechanism_reach as mr                                       # noqa: E402

from pyfiji.ij1 import (channel_arranger, channel_splitter, channels,   # noqa: E402
                        color_picker, composite_image, executer, filters3d,
                        image_stack, lut_viewer, macro, rgb_stack_converter)
from pyfiji.ij1.ij import IJ                                       # noqa: E402
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, ImagePlus      # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                    # noqa: E402

ROWS = {r["label"]: r for r in cs.effects()}

#: The six rows this ticket owns, in `IJ_Props.txt`'s order, against the module that
#: answers each and how.
OWNED = {
    "Split Channels": (channel_splitter, "runs"),                 # color01
    "Arrange Channels...": (channel_arranger, "runs"),            # color03
    # **`refuses` -> `runs` with [#535](https://github.com/aseeber/PyFiji/issues/535)**, which
    # writes the `PlugInDialog` subclass body #499 left. The sentence §6 used to read the
    # difference between these two rows by — *"what hangs in this window is 326
    # `ImageProcessor` calls and what hangs in that one is a `GridBagLayout` sized by a
    # `CompositeImage`"* — turns out to have been **wrong about this row**: the sizing is
    # `getNChannels()`, which this port has had since #71, and the one thing the window was
    # hiding is `CompositeImage.getActiveChannels`, which gates a checkbox arm and not a
    # window. So the two rows differed by a ticket rather than by a kind of thing.
    "Channels Tool...": (channels, "runs"),                       # color05
    "Stack to RGB": (rgb_stack_converter, "runs"),                # color07
    # **`refuses` -> `runs` with [#629](https://github.com/aseeber/PyFiji/issues/629)**,
    # which measured the greyscale glyph coverage `:50`'s hint resolves to. With that, all
    # six rows of this submenu run and `OWNED` has no `refuses` left in it — the first time
    # since #335 raised the set.
    "Show LUT": (lut_viewer, "runs"),                             # color09
    # **`refuses` -> `runs` with [#499](https://github.com/aseeber/PyFiji/issues/499)**,
    # which builds `ij.plugin.frame.PlugInDialog` — the class this row and `Channels Tool...`
    # both stop at `super(...)` on. One of the two came back and the other did not, and §6 is
    # where the difference is read: what hangs in this window is 326 `ImageProcessor` calls
    # and what hangs in that one is a `GridBagLayout` sized by a `CompositeImage`.
    "Color Picker...": (color_picker, "runs"),                    # color12
}

#: Each running row's guard, as `label -> the message ij1 logs`. Read off
#: `docs/wayfinder/command-effects.tsv`'s `log=` term in §2 rather than copied — these are
#: the strings the transcriptions write, and the assertion is that the two agree.
GUARDS = {
    "Split Channels": "Split Channels: Multichannel image required",
    "Arrange Channels...": "Channel Arranger: Image must have more than one channel",
    "Stack to RGB": "A 2 or 3 image stack, or a HyperStack, required",
}


@pytest.fixture(autouse=True)
def _clean(sample_row_state):
    """`conftest.sample_row_state`, plus the abort flag and the log.

    `macro.abort()` is a module-level flag and `IJ.error` writes it (`ij.py`'s `error`), so
    every one of §2's rows leaves it set — and a leaked flag makes a *later* file's
    `macro.aborted()` read true for a reason that is not its own.
    """
    yield
    macro.reset()
    IJ.logs.clear()


def logged():
    """The Log's lines with `ij.py`'s `<<error>>` marker stripped.

    `tests/test_import_rows.py`'s helper; the marker is PyFiji's own and `ij.py`'s
    `IJ.error` says why it is there.
    """
    return [line.replace("<<error>> ", "", 1) for line in IJ.logs]


def rgb_image(title="rgb", depth=1, seed=0):
    """An RGB stack whose three channels differ in every plane.

    Built rather than read, because no committed specimen is RGB — which is the same
    absence that makes all three of §2's cells an error. The packed values are
    deterministic so `test_the_three_channels_are_the_packed_bytes` can name them.
    """
    rng = np.random.default_rng(seed)
    packed = (0xFF000000
              | rng.integers(0, 256, (depth, 5, 7)).astype(np.uint32) << 16
              | rng.integers(0, 256, (depth, 5, 7)).astype(np.uint32) << 8
              | rng.integers(0, 256, (depth, 5, 7)).astype(np.uint32))
    return ImagePlus(title, packed.reshape(1, depth, 1, 5, 7).astype(np.uint32),
                     COLOR_RGB)


# ===========================================================================
# 1. The six rows are discharged, and the registry is what says so
# ===========================================================================

def test_all_six_rows_are_discharged_and_each_is_owned_by_one_module():
    """#335's acceptance criterion, asked of the registry rather than of a document.

    A row is discharged when it runs or when it refuses by a mechanism — `NotBuilt` is
    neither, and `NotBuilt` is what all six said before this ticket.
    """
    claimed = executer._register_command_modules()
    for label, (module, outcome) in OWNED.items():
        assert claimed.get(label) == module.__name__, label
        factory = executer.COMMANDS[label][0]
        if outcome == "runs":
            assert factory is module.MENU_COMMAND, label
            assert cs.is_built(factory, label), label
        else:
            assert factory is executer.NeedsMechanism, label
            assert label in executer.MECHANISM_GAPS, label
    assert not [label for label in OWNED
                if executer.COMMANDS[label][0] is executer.NotBuilt]


def test_the_backlog_moves_by_four_where_the_destination_moves_by_six():
    """The two numbers #335's body warns about, asserted against each other.

    A `NeedsMechanism` row stays in the backlog by design (#147), so the rows that *run* are
    the ones that leave it. The assertion is that the difference is exactly the refusals
    rather than some other pair of rows drifting, and it is derived off `OWNED` so that a
    label changing side moves it without anybody editing an arithmetic.

    **Three until [#499](https://github.com/aseeber/PyFiji/issues/499)**, which built
    `ij.plugin.frame.PlugInDialog` and brought `Color Picker...` back — so this submenu is
    four of six and the two left are `Channels Tool...` and `Show LUT`. The name carries the
    number because the pair of numbers *is* what #335's body warned about; the body said the
    destination moves by six and the backlog by three, and the second half has moved once.
    """
    left = {row["path"] for row in cs.backlog_rows(*cs.pyfiji_rows())}
    ours = {f"Image > Color > {label}" for label in OWNED}
    assert {path for path in ours if path in left} == {
        f"Image > Color > {label}" for label, (_m, outcome) in OWNED.items()
        if outcome == "refuses"}


def test_every_one_of_the_six_is_its_own_class_and_its_own_module():
    """The property `IMAGE_COLOR_ROWS_335`'s comment in `tests/test_menus.py` rests on.

    Six labels, six ij1 classes, six files — no class answering two of these labels and no
    label drawn twice. It is what makes this ticket a *submenu* unit in ADR 0014's sense
    rather than a class one, and it is measured off the reference's own `class` column so a
    module claiming somebody else's row would show up here.
    """
    backing = {label: ROWS[label]["klass"] for label in OWNED}
    assert len(set(backing.values())) == len(OWNED) == 6
    assert set(backing.values()) == {
        "ij.plugin.ChannelSplitter", "ij.plugin.ChannelArranger",
        "ij.plugin.frame.Channels", "ij.plugin.RGBStackConverter",
        "ij.plugin.filter.LutViewer", "ij.plugin.frame.ColorPicker"}
    assert len({module.__name__ for module, _outcome in OWNED.values()}) == 6


# ===========================================================================
# 2. The three guards, against the cells that measured them
# ===========================================================================

@pytest.mark.parametrize("label", sorted(GUARDS))
@pytest.mark.parametrize("which", ["a", "b"])
def test_the_recorded_guard_is_this_transcriptions_own_message(tmp_path, label, which):
    """**Six cells, three messages, and both specimens agree on each** — which is what
    `invariant` means here and why these three rows needed no purpose-built reference.

    The recorded value is compared through the reference's own newline escape
    (`command_effects.js:1599`), which is `tests/test_import_rows.py`'s route.

    `Stack to RGB`'s recorded line carries the application's name in front of the message
    and the other two carry a title this class chose. That is ij1's `IJ.error` overloads
    and not a difference between the rows: `RGBStackConverter.java:25` passes one argument,
    so the dialog's title is Fiji's own, and the other two pass two.
    """
    cell = dict(cs.cell_keys(ROWS[label][f"after_{which}"]))
    assert ROWS[label][f"outcome_{which}"] == "THREW"
    assert cell["threw"] == "java.lang.RuntimeException: Macro canceled"
    assert cell["log"].endswith(f"{GUARDS[label]} \\n ")

    cs.precondition(which, tmp_path / which)
    IJ.logs.clear()
    macro.reset()
    executer.run(label)
    assert logged() == [GUARDS[label]]
    assert macro.aborted(), "IJ.error's abort is the cell's `threw` term"
    assert (logged()[0] + "\n").replace("\n", " \\n ") in cell["log"]


@pytest.mark.parametrize("which", ["a", "b"])
def test_neither_specimen_is_a_kind_any_of_the_three_rows_can_work_on(tmp_path, which):
    """The precondition, read rather than assumed — this is the ticket's whole finding.

    Each of the three guards tests a different property and both specimens fail all three:
    not composite, not RGB, and not a 2-or-3-slice stack. A specimen that satisfied any one
    of them would move that row's cell off the guard, which is why a purpose-built reference
    was the alternative ADR 0014:141 offers and why none was needed.
    """
    from pyfiji.ij1.window_manager import WindowManager

    cs.precondition(which, tmp_path / which)
    imp = WindowManager.current_image
    assert not imp.composite, "Split Channels' and Stack to RGB's first test"
    assert imp.n_channels == 1, "Arrange Channels...' test"
    assert imp.image_type != COLOR_RGB, "Split Channels' second test"
    assert imp.stack_size() in (16, 17), "Stack to RGB's size test wants 2 or 3"


def test_the_arranger_refuses_more_than_nine_channels_and_nine_is_the_slice_bound():
    """The second guard, which no cell reaches, and the dead character it leaves behind.

    `"1234567890".substring(0, nChannels)` (`ChannelArranger.java:35`) slices a
    ten-character literal with a number `:31-32` has just bounded to 2..9, so the trailing
    `0` is unreachable through the row and the string is never longer than nine. Asserted
    rather than left in prose, because it is the kind of thing a reader would 'fix'.
    """
    assert channel_arranger.DIGITS == "1234567890"
    assert len(channel_arranger.DIGITS) == channel_arranger.MAX_CHANNELS + 1
    assert channel_arranger.pattern_string(9) == "123456789"
    assert "0" not in "".join(channel_arranger.pattern_string(n)
                              for n in range(2, channel_arranger.MAX_CHANNELS + 1))

    imp = ImagePlus("ten", np.zeros((1, 1, 10, 4, 4), dtype=np.uint8), GRAY8)
    imp.set_dimensions(10, 1, 1)
    from pyfiji.ij1.window_manager import WindowManager
    WindowManager.set_current_image(imp)
    channel_arranger.ChannelArranger().run("")
    assert logged() == [
        "Channel Arranger: This command does not work with more than 9 channels."]


# ===========================================================================
# 3. `splitRGB`, the static — both arms, and only one of them survives the call
# ===========================================================================

def test_the_three_channels_are_the_packed_bytes_in_red_green_blue_order():
    """`ChannelSplitter.java:143-145`, `addSlice(null, r)` then `g` then `b`.

    The stacks come back 8-bit with no palette, which is what `new ImageStack(w,h)` plus
    byte arrays gives — the property `rgb_stack_merge`'s three `isInvertedLut()` tests rest
    on.
    """
    imp = rgb_image(depth=3)
    packed = np.stack([imp.plane(1, z, 1) for z in range(1, 4)]).astype(np.uint32)
    stack = image_stack.stack_of(imp)
    r, g, b = channel_splitter.split_rgb_stack(stack, True)
    for channel, shift in ((r, 16), (g, 8), (b, 0)):
        assert channel.size() == 3
        assert channel.bit_depth == 8
        assert channel.palette is None
        for n in range(1, 4):
            assert np.array_equal(channel.get_pixels(n),
                                  (packed[n - 1] >> shift & 0xFF).astype(np.uint8))


def test_keep_source_decides_whether_the_stack_you_handed_in_survives():
    """`inc = keepSource?1:0` (`:131`) and `deleteSlice(1)` (`:142`) are one mechanism.

    With `keep_source` the cursor advances and the source is untouched; without it the
    cursor stands still and the source is emptied from the front. `n` is read once before
    the loop (`:132`), which is what makes the consuming arm terminate at all.

    #88's *"a public static can consume the object you handed it"* caution, third instance
    — `composite_converter` has the other two.
    """
    kept = image_stack.stack_of(rgb_image(depth=4, seed=1))
    channels_kept = channel_splitter.split_rgb_stack(kept, True)
    assert kept.size() == 4
    assert [c.size() for c in channels_kept] == [4, 4, 4]

    eaten = image_stack.stack_of(rgb_image(depth=4, seed=1))
    channels_eaten = channel_splitter.split_rgb_stack(eaten, False)
    assert eaten.size() == 0, "emptied from the front, one slice per iteration"
    assert [c.size() for c in channels_eaten] == [4, 4, 4]
    for kept_channel, eaten_channel in zip(channels_kept, channels_eaten):
        for n in range(1, 5):
            assert np.array_equal(kept_channel.get_pixels(n),
                                  eaten_channel.get_pixels(n)), (
                "the two arms differ in what they leave behind and in nothing else")


def test_the_status_line_is_the_bare_ratio_and_the_progress_is_the_fraction():
    """`IJ.showStatus(i+"/"+n)` (`:134`), which is not the shape `show_progress_index`
    writes — no space, no label, and one line per slice."""
    IJ.statuses.clear()
    stack = image_stack.stack_of(rgb_image(depth=2, seed=2))
    channel_splitter.split_rgb_stack(stack, True)
    assert IJ.statuses == ["1/2", "2/2"]


def test_the_rgb_row_titles_its_three_images_after_the_source(tmp_path):
    """`title+" (red)"` and its two siblings (`:42`, `:48`, `:54`).

    The **row**'s names, which are not `split`'s: that static titles its three `red`,
    `green` and `blue` with no source title at all (`:65-67`). Two doors into one class,
    two naming conventions, and only the row's carries where the pixels came from.
    """
    from pyfiji.ij1.window_manager import WindowManager

    # The precondition for its **show listener**, which is what `ImagePlus.show` needs and
    # which no bare test has: `command_survey.precondition` installs the frame-arithmetic
    # stand-in every effect cell was measured through.
    cs.precondition("a", tmp_path / "a")
    imp = rgb_image(title="specimen", depth=2, seed=3)
    WindowManager.set_current_image(imp)
    out = channel_splitter.ChannelSplitter().run("")
    assert [i.title for i in out] == [
        "specimen (red)", "specimen (green)", "specimen (blue)"]
    assert [i.title for i in channel_splitter.split(rgb_image(depth=2, seed=3))] == [
        "red", "green", "blue"]


# ===========================================================================
# 4. `getChannel`, the other static
# ===========================================================================

def test_the_channel_getter_guards_rgb_at_three_and_a_hyperstack_at_its_own_count():
    """`:102-103` and `:107-108` — two `IllegalArgumentException`s, two different bounds.

    A `ValueError` here rather than a `NotTranscribed`: ADR 0018's classes are about what
    PyFiji has not built, and this reports a caller's mistake.
    """
    with pytest.raises(ValueError, match="Channel must be 1,2 or 3"):
        channel_splitter.get_channel(rgb_image(), 4)
    imp = ImagePlus("two", np.zeros((1, 1, 2, 3, 3), dtype=np.uint8), GRAY8)
    imp.set_dimensions(2, 1, 1)
    with pytest.raises(ValueError, match="greater than 2"):
        channel_splitter.get_channel(imp, 3)


def test_the_getter_walks_frames_outside_and_slices_inside():
    """`:111-112`'s nesting is `t` outside and `z` inside, so one channel of a 1x2x3
    hyperstack comes back z-major within each frame — the order
    `new ImagePlus(title, stack)` then reads as a plain z-stack.
    """
    volume = np.arange(2 * 3 * 2, dtype=np.uint8).reshape(2, 3, 2, 1, 1)
    imp = ImagePlus("czt", volume.reshape(2, 3, 2, 1, 1), GRAY8)
    imp.set_dimensions(2, 3, 2)
    got = channel_splitter.get_channel(imp, 2)
    assert got.size() == 6
    want = [imp.plane(2, z, t)[0][0]
            for t in range(1, 3) for z in range(1, 4)]
    assert [int(got.get_pixels(n)[0][0]) for n in range(1, 7)] == want


# ===========================================================================
# 5. `Show LUT`'s frame — derived here, measured there
# ===========================================================================

def test_the_derived_frame_is_the_one_the_reference_measured():
    """**The refused row's one checkable claim**, and it checks.

    `imageWidth = width + 2*xMargin` and `imageHeight = height + 3*yMargin`
    (`LutViewer.java:46-47`) over four constants gives 326x188, and
    `command-effects.tsv:173` recorded `img.w=326; img.h=188` on both specimens from a
    running Fiji. Two independent routes to the same pair, which is what makes the
    constants a transcription rather than a copy of the cell.
    """
    assert (lut_viewer.IMAGE_WIDTH, lut_viewer.IMAGE_HEIGHT) == (326, 188)
    for which in ("a", "b"):
        cell = dict(cs.cell_keys(ROWS["Show LUT"][f"after_{which}"]))
        assert (int(cell["img.w"]), int(cell["img.h"])) == (
            lut_viewer.IMAGE_WIDTH, lut_viewer.IMAGE_HEIGHT)
        assert cell["img.title"] == lut_viewer.IMAGE_TITLE
        assert int(cell["img.bd"]) == 24, "an RGB picture, not a LUT"
        assert cell["img.px"] == "2c623b95", (
            "the digest this row's mechanism is named for — a Qt rasterisation would be a "
            "different number for the same drawing")


def test_the_horizontal_geometry_rounds_java_half_up():
    """`scaledX` (`:125-127`), whose two `+0.5`s do two different jobs.

    The plot's **first** call is `scaledX(-0.5)`, which reduces to
    `xMargin + Math.round(0.5)` — and that is where Java's rounding shows: half **up** puts
    the first vertical one pixel inside the frame, and Python's half-to-even would put it
    on the frame. `image_plus.java_round_to_int` is what this calls and the two answers
    differ by exactly that pixel.
    """
    from pyfiji.ij1.image_plus import java_round_to_int

    assert lut_viewer.scaled_x(-0.5) == lut_viewer.X_MARGIN + 1
    assert java_round_to_int(0.5) == 1 and round(0.5) == 0
    assert lut_viewer.scaled_x(255) == lut_viewer.X_MARGIN + lut_viewer.WIDTH
    # 256 entries into 256 pixels: `drawSteps` is `width > mapSize`, which is false here, so
    # every menu row this class can be given draws the plain polyline and never the steps.
    assert not lut_viewer.WIDTH > 256


def test_the_rgb_guard_is_the_one_statement_of_this_row_that_answers():
    """`ip.getNChannels()==3` (`:24`) — an RGB processor has no `IndexColorModel` to show.

    The message has **no title** (`:25`), so it is `IJ.error`'s one-argument overload; the
    row's other arm is the refusal and §6 is where that is graded.
    """
    packed = np.zeros((1, 1, 1, 2, 2), dtype=np.uint32)
    imp = ImagePlus("rgb", packed, COLOR_RGB)
    assert lut_viewer.LutViewer().run(imp.processor()) is None
    assert logged() == ["RGB images do not have LUTs."]

    # The other arm draws the whole picture and finishes. `None` is what `run` answered on
    # the guard's arm and an `ImagePlus` is what it answers here, which is the cheapest
    # statement of the difference the two arms make and the one that would have caught a
    # guard widened by accident.
    from pyfiji.ij1 import lut_window

    IJ.logs.clear()
    grey = ImagePlus("g", np.zeros((1, 1, 1, 2, 2), dtype=np.uint8), GRAY8)
    viewer = lut_viewer.LutViewer()
    viewer.setup("", grey)                      # `:19`, and `:37` reads the field it sets
    saved = lut_window.show_listener
    lut_window.show_listener = lambda window: window
    try:
        produced = viewer.run(grey.processor())
    finally:
        lut_window.show_listener = saved
    assert produced is not None and produced.title == lut_viewer.IMAGE_TITLE
    assert logged() == [], "the guard's arm is the only one that logs"


# ===========================================================================
# 5b. `Show LUT`'s picture — every pixel of it but the glyphs
# ===========================================================================

def _picture():
    """The raster `LutViewer.run` draws, on a grayscale LUT, as a `RasterPainter`.

    The spy is on the constructor because that is the only handle — `run`'s painter is a
    local, exactly as `flatten`'s is — and it is still the way in now that the row finishes:
    `run` returns the `ImagePlus`, and these tests read *the buffer* so that the geometry
    assertions below stay about the drawing rather than about the wrapper.

    `lut_window.show_listener` is given a stand-in for the duration, because `:122` opens a
    window and this file puts none on anybody's screen. It answers nothing: these tests are
    about pixels, and `tests/test_lut_window.py` is where the window is driven.
    """
    from pyfiji import raster_painter
    from pyfiji.ij1 import lut_window

    captured = {}
    original = raster_painter.RasterPainter.__init__

    def spy(self, *args, **kwargs):
        original(self, *args, **kwargs)
        captured["painter"] = self

    raster_painter.RasterPainter.__init__ = spy
    saved = lut_window.show_listener
    lut_window.show_listener = lambda window: window
    try:
        imp = ImagePlus("g", np.zeros((1, 1, 1, 8, 8), dtype=np.uint8), GRAY8)
        viewer = lut_viewer.LutViewer()
        viewer.setup("", imp)
        viewer.run(imp.processor())
    finally:
        raster_painter.RasterPainter.__init__ = original
        lut_window.show_listener = saved
    return captured["painter"]


def test_the_picture_is_drawn_under_the_two_hints_lut_viewer_actually_sets():
    """`:49-51`, which is where the whole of this row's cost turned out to live.

    `KEY_ANTIALIASING` is never named in `LutViewer.java`, so Java2D's own
    `VALUE_ANTIALIAS_OFF` stands and every shape below is in `flatten-reference.tsv`'s
    two-colour column. `KEY_TEXT_ANTIALIASING` *is* named, in the greyscale arm, which is
    the one thing the picture needed and which
    [#629](https://github.com/aseeber/PyFiji/issues/629) measured into
    `src/pyfiji/ij1/glyph_pixels_grey.txt`.
    """
    painter = _picture()
    assert (painter.width, painter.height) == (lut_viewer.IMAGE_WIDTH,
                                               lut_viewer.IMAGE_HEIGHT)
    assert painter.antialias is False
    assert painter.text_antialias is True
    assert painter.text_antialiased() is True


def test_the_white_fill_starts_one_pixel_left_of_the_image_and_so_misses_a_column():
    """`:53`'s `fillRect(-1, 0, imageWidth, imageHeight)` — ij1's own off-by-one.

    326 columns of fill starting at `-1` cover `-1..324`, so column **325** is never
    painted and keeps whatever `IJ.getInstance().createImage` handed over — 188 pixels of
    `command-effects.tsv:173`'s digest.

    **Grey 237 and not black**, which is
    [#629](https://github.com/aseeber/PyFiji/issues/629)'s correction to a reading that had
    stood since this module existed. `Component.createImage` is an `OffScreenImage`, whose
    constructor ends in `initBackground()` and fills the raster with the **component's
    background**; the component is the `ij.ImageJ` frame and that colour is a public static
    of the class, measured `Color[r=237,g=237,b=237]` by `tools/lut_picture_reference.js`.
    The old reading stopped one method short and called the raster zero-filled.
    """
    painter = _picture()
    assert set(np.unique(painter.buffer[:, 325]).tolist()) == \
        {lut_viewer.CREATED_IMAGE_PIXEL}
    assert lut_viewer.CREATED_IMAGE_PIXEL == 0xFFEDEDED
    assert 0xED == 237
    # Column 324 is the last one the fill reaches, and it is white above the frame.
    assert painter.buffer[0, 324] == 0xFFFFFFFF
    assert painter.buffer[0, 0] == 0xFFFFFFFF
    # And the reference measured the same colour from the other end: `frameBackground` is
    # the field read, `digest` is what the picture hashes to with it, and that digest is the
    # cell. A wrong column 325 moves the digest and nothing else here would notice.
    picture = dict(line.rstrip("\n").split("\t", 1)
                   for line in (pathlib.Path(__file__).resolve().parent.parent / "docs"
                                / "wayfinder" / "lut-viewer-picture.tsv")
                   .read_text(encoding="utf-8").splitlines()[1:])
    assert picture["frameBackground"] == "java.awt.Color[r=237,g=237,b=237]"
    assert picture["digest"] == dict(cs.cell_keys(ROWS["Show LUT"]["after_a"]))["img.px"]


def test_the_frame_and_the_colour_bar_land_where_the_arithmetic_says():
    """`:55` and `:112`, read off the raster rather than off the call.

    The frame is `drawRect(35, 19, 257, 129)`, which in Java spans `w+1` by `h+1` — so its
    top edge runs `x=35..292` at `y=19`. The bar is `drawColorBar(g, 35, 150, 256, 12)`,
    whose black box is `width+1` wide and whose colours start **one pixel inside it**
    (`LookUpTable.java:78-81` says so in the javadoc): entry 0 lands at `x=36` and entry
    255 at `x=291`, with the box's own edges at 35 and 292.

    The box is also drawn *after* the blit, so `y=150` is black across the bar rather than
    the first row of colour — eleven rows of LUT in a bar asked for as twelve.
    """
    painter = _picture()
    buf = painter.buffer
    row = buf[19]
    assert [x for x in range(lut_viewer.IMAGE_WIDTH - 1) if row[x] == 0xFF000000] == \
        list(range(35, 293))

    bar_y = lut_viewer.Y_MARGIN + lut_viewer.HEIGHT + 2
    assert bar_y == 150
    assert buf[bar_y, 35] == 0xFF000000 and buf[bar_y, 292] == 0xFF000000
    assert set(np.unique(buf[bar_y, 36:292]).tolist()) == {0xFF000000}, \
        "the box's top edge overwrites the bar's first row"
    for i in (0, 1, 128, 254, 255):
        assert buf[bar_y + 5, 36 + i] == 0xFF000000 | (i << 16) | (i << 8) | i
    assert buf[bar_y + 11, 36] == 0xFF000000, "eleven rows of colour, 151..161"
    assert buf[bar_y + 12, 36] == 0xFF000000, "and the box's bottom edge at 162"


def test_the_grayscale_polyline_is_one_pixel_per_entry_and_the_colour_arms_are_dead():
    """`:62-76`, with `isGray` true — which is both specimens' LUT.

    `command-effects.tsv:173` records `img.lut=256:f3a25aa9` on the image *before* the
    click, and that digest is the identity ramp; `LookUpTable.isGrayscale` is therefore
    true, so `:78-108`'s green and blue passes never run and the plot is drawn once in
    black. `scaledX(i)` advances exactly one pixel per entry, so no segment of this
    polyline has an interior step at all.
    """
    painter = _picture()
    buf = painter.buffer
    inked = {(x, y)
             for y in range(lut_viewer.Y_MARGIN, lut_viewer.Y_MARGIN + lut_viewer.HEIGHT)
             for x in range(lut_viewer.X_MARGIN + 1, lut_viewer.X_MARGIN + 1 + 256)
             if buf[y, x] == 0xFF000000}
    expected = {(lut_viewer.scaled_x(i), lut_viewer._plot_y(i)) for i in range(256)}
    assert inked == expected
    assert lut_viewer._plot_y(0) == 147 and lut_viewer._plot_y(255) == 20
    assert lut_viewer.scaled_x(0) == 36 and lut_viewer.scaled_x(255) == 291
    # Two entries to a row, which is the `/2` in `:65` and the reason a 256-entry ramp
    # fits a 128 pixel box.
    assert len({y for _x, y in expected}) == 128

    import hashlib

    assert hashlib.sha256(bytes(range(256)) * 3).hexdigest()[:8] == "f3a25aa9"


def test_draw_color_bars_bands_tile_the_bar_exactly_at_every_size_it_can_be_asked():
    """The licence for dropping `LookUpTable.java:84`'s scratch `ColorProcessor`.

    ij1 fills bands into a `width` x `height` processor and blits it; this port addresses
    the same bands at the blit's offset. The two agree only if every pixel of that
    processor is written by exactly one band, which is a statement about
    `round(i*scale)` for `i` in `0..mapSize` and is derived here over the whole grid rather
    than asserted at the one size `Show LUT` uses.
    """
    from pyfiji.ij1.image_plus import java_round_to_int

    for map_size in (1, 2, 7, 16, 100, 255, 256):
        for width in (0, 1, 2, 17, 100, 255, 256, 300):
            scale = width / float(map_size)
            covered = []
            for i in range(map_size):
                lo = java_round_to_int(i * scale)
                hi = java_round_to_int((i + 1) * scale)
                assert hi >= lo, (map_size, width, i)
                covered.extend(range(lo, hi))
            assert covered == list(range(width)), (map_size, width)


def test_what_is_left_of_this_row_is_three_strings_and_one_column():
    """**The gap, stated as the two things that are not derived.**

    The strings are known exactly — `"0"` at `(31, 177)`, `"255"` at `(281, 177)` and
    `"255"` at `(7, 24)`, all black on white, SansSerif PLAIN 12 — and their coverage is
    not, because `:50` asks for the greyscale arm and `ij1/glyph_pixels.txt` measured the
    LCD one. The second absence is column 325, above.

    `docs/wayfinder/text-java2d-grey-12.png` is the one greyscale size-12 reference this
    tree holds, and it is asserted here to be the *wrong* sample rather than merely absent:
    it carries no `0`, which is the single character that makes it unusable for this row.
    """
    assert lut_viewer.X_MARGIN - 4 == 31
    assert lut_viewer.X_MARGIN + lut_viewer.WIDTH - 10 == 281
    assert lut_viewer.Y_MARGIN + lut_viewer.HEIGHT + 2 + lut_viewer.BAR_HEIGHT + 15 == 177
    assert lut_viewer.Y_MARGIN + 4 == 24

    reference = (pathlib.Path(__file__).resolve().parent.parent / "docs" / "wayfinder"
                 / "text-java2d-grey-12.png")
    assert reference.exists(), "the greyscale size-12 reference `tools/java_text_ref.js` wrote"
    sample = (pathlib.Path(__file__).resolve().parent.parent / "tools"
              / "java_text_ref.js").read_text(encoding="utf-8")
    assert '[12, "512x512 pixels; 8-bit; 256K"]' in sample
    assert "0" not in "512x512 pixels; 8-bit; 256K", (
        "two of the three characters this row needs are in that sample and the third is "
        "not, which is the whole of what a future headful round has to add")
    for character in "25":
        assert character in "512x512 pixels; 8-bit; 256K"


# ===========================================================================
# 6. The three refusals — two mechanisms, and one of them is new
# ===========================================================================

def test_the_two_refusals_name_two_mechanisms_and_exactly_one_is_new():
    """#331's ticket cost the vocabulary nothing and #321's cost it one; this costs one.

    `Channels Tool...` lands on `a non-image top-level window`, which has had a name since
    this table existed, and `Show LUT` is the twenty-ninth name. The assertion is on the
    mechanism each sentence *names*, read through `command_survey.mechanism_named` — the
    same function the queue ranks by.

    **Three refusals until [#499](https://github.com/aseeber/PyFiji/issues/499)**, when
    `Color Picker...` left — and the vocabulary did not move: the departing label shared its
    name with `Channels Tool...`, which stays, so a landing that freed a row cost this table
    nothing in either direction. The two mechanisms are still two and one of them is still
    the one #335 declared.
    """
    named = {label: cs.mechanism_named(executer.MECHANISM_GAPS[label])
             for label, (_m, outcome) in OWNED.items() if outcome == "refuses"}
    # **And the twenty-ninth name is gone as of
    # [#622](https://github.com/aseeber/PyFiji/issues/622), with the row still refusing.**
    # That landing built everything `LutViewer.run` draws except three `drawString`s, and
    # what is left is the table `Analyze ▸ Tools ▸ Calibration Bar...` waits on — so this
    # submenu's one surviving refusal named a mechanism it did not coin and the vocabulary
    # fell without a row moving.
    #
    # **And the set is empty as of [#629](https://github.com/aseeber/PyFiji/issues/629)**,
    # which measured that table: the submenu that #335 raised with six refusing rows now has
    # none. The assertion is kept as an emptiness rather than deleted, because this file's
    # own history is that labels come *back* into it — `Color Picker...` refused again
    # between #335 and #499 — and an empty dictionary is the cheapest way to notice.
    assert named == {}
    # The name `Show LUT` was last filed under is retired in the same landing and its label
    # count is what retired it: `Java2D's antialiased coverage` held two, one ran and one
    # re-filed, so the vocabulary is flat and the queue fell by one. This submenu's rows
    # account for exactly half of that, which is the fourth angle this table has had on the
    # same fact — the first three are the comment below.
    assert "Java2D's antialiased coverage" not in dict(cs.MECHANISM_NAMES)
    # **One refusal and one mechanism as of #535**, which built `Channels Tool...`' window.
    # The vocabulary did not move in either direction, and that is this table's third reading
    # of the same fact from a third angle: #499's departure shared its name with a label that
    # stayed, #535's departure *was* that label, and the name survives both because fifteen
    # other rows across the tree still wait on it. A table that tracked the vocabulary by its
    # own six rows would have retired the name twice and been wrong twice.
    assert len(set(named.values())) == 0


def test_the_new_mechanism_has_a_site_in_ij1_and_it_is_the_only_call_in_the_tree():
    """#290's rule — a name in `MECHANISM_NAMES` with no site in `mechanism_reach.SITES` is
    a mechanism the ranking is blind to — and this one's site is as narrow as a site gets.

    `ij.LookUpTable.drawColorBar` is the one method on `Show LUT`'s path that ij1 itself
    writes and that takes a `java.awt.Graphics`. The `drawString`s and `drawLine`s are
    Java2D's and have no ij1 node at all, which is why the site under-reports the mechanism
    — said in both tools rather than hidden.

    **[#445](https://github.com/aseeber/PyFiji/issues/445) added the second and third sites
    and the name left `NARROW` with them**, which is why that assertion is now the other way
    round. Nothing about *this* row moved: `drawColorBar` is still its one door and still has
    one call in the tree. What moved is the mechanism — `Image ▸ Stacks ▸ Label...` reaches
    the same rasteriser through `ImageProcessor.getStringWidth` and `drawString`, which are
    ij1's own methods and therefore nodes the walk can point at, where the two paragraphs
    above say `Show LUT`'s are not. The narrowness belonged to the site and not to the name,
    and `mechanism_reach.NARROW`'s own entry is where that is argued.
    """
    #
    # **[#622](https://github.com/aseeber/PyFiji/issues/622) retired the name and
    # `drawColorBar` with it, by building the method.** `ij1/lut.draw_color_bar` is
    # `LookUpTable.java:82-94` drawn through `pyfiji/raster_painter.py`, which is allowed to
    # draw it because `LutViewer.java:49-51` never sets `KEY_ANTIALIASING` and the
    # un-antialiased column of `flatten-reference.tsv` is two colours in every row. So the
    # site set did not shrink — it *went*, and the row's new entry seeds on `scaledX`,
    # which is the nearest node a walk can see on a path whose remaining statement belongs
    # to `java.awt.Graphics2D`. Everything the paragraphs above say about #445's two nodes
    # is still true of `Image ▸ Stacks ▸ Label...`; what changed is that neither of them was
    # still an absence when this entry was re-read.
    #
    # **And [#629](https://github.com/aseeber/PyFiji/issues/629) retired the successor the
    # same way, one ticket later.** `Java2D's antialiased coverage` is gone from both tools
    # and so is the `scaledX` seed; what survives is the *other* two thirds of that site
    # set, under `ij.gui.TextRoi.drawText`, because the label that kept refusing is
    # `Calibration Bar...` and the fork it waits on is `ImageCanvas.drawRoi`. So this row
    # has had three mechanism names and has left all three behind, and each departure took a
    # different part of a site set with it: #622 took all three nodes of one name, #629 took
    # one node of the next.
    #
    # **And [#636](https://github.com/aseeber/PyFiji/issues/636) took the last two.**
    # `ij.gui.TextRoi.drawText` is retired with `Calibration Bar...` running, so
    # `ImageCanvas.drawRoi` and `TextRoi.drawText` leave `SITES` together and this row's
    # three names are now **four**, with nothing of the original set left anywhere in the
    # table. The departure completes a shape the paragraph above could only half state: a
    # site set that was passed down through three names, losing a node at a time, and the
    # thing that finally emptied it is the one event none of the three transfers was --
    # the method being written. #628 found that this table keeps a **built** site until
    # somebody notices; what makes this departure clean is that the key went with the name,
    # and the only reason it did is that a human wrote the retirement out. The derivation
    # would not have raised a hand.
    for name in ("java.awt.Graphics2D's own rasterisation",
                 "Java2D's antialiased coverage",
                 "ij.gui.TextRoi.drawText"):
        assert name not in dict(cs.MECHANISM_NAMES)
        assert name not in mr.SITES
        assert name not in mr.NARROW
    live_sites = {site for sites in mr.SITES.values() for site in sites}
    assert ("ij.plugin.filter.LutViewer", "scaledX") not in live_sites
    assert ("ij.gui.ImageCanvas", "drawRoi") not in live_sites
    assert ("ij.gui.TextRoi", "drawText") not in live_sites

    from pyfiji.ij1 import lut as lut_module

    assert callable(lut_module.draw_color_bar)


def test_the_two_window_rows_are_plug_in_dialogs_and_neither_says_so_any_more():
    """Both rows stopped at `super(...)`, which is `ij.plugin.frame.PlugInDialog`'s
    constructor — the site `a non-image top-level window` named from #321 to #535.

    The window titles are asserted beside them because they are the half a census joining
    rows to windows on the *label* would get wrong: one row draws `Channels Tool...` and
    opens `Channels`, and the other draws `Color Picker...` and opens `CP`. **Both halves
    survive [#499](https://github.com/aseeber/PyFiji/issues/499)** and
    [#535](https://github.com/aseeber/PyFiji/issues/535), which is why the title assertions
    were outside the refusal loop before either landed: a built row's window title is still
    the thing the census would get wrong, and it is now a title a test can watch arrive for
    both of them.

    **The sentence this test was named for is gone from both modules**, and the `getattr`
    probe is the shape this file uses for a departure — an absence somebody looks for rather
    than one nobody does. #499 made that probe apply to one of the two and #535 makes it
    apply to both, so the assertion is now symmetric and the method name says so.

    What is left of `Channels Tool...`' refusal is `ACTIVE_CHANNELS_SENTENCE`, which is not
    the same kind of thing and is asserted as such: it names a `CompositeImage` method, it
    does **not** name a window, and it is not an `executer.MECHANISM_GAPS` entry because the
    row runs. A sentence that moved from a row's door to one arm of one checkbox is the whole
    of what this ticket found here.
    """
    for module in (channels, color_picker):
        assert getattr(module, "NOT_TRANSCRIBED_SENTENCE", None) is None, (
            "the row runs, so the sentence is gone rather than left standing and unread")
    assert "Channels Tool..." not in executer.MECHANISM_GAPS

    assert "CompositeImage.getActiveChannels" in channels.ACTIVE_CHANNELS_SENTENCE
    assert "PlugInDialog" not in channels.ACTIVE_CHANNELS_SENTENCE, (
        "the window is built; what is left is a render cache ADR 0007 declines")
    with pytest.raises(NotTranscribed, match="getActiveChannels"):
        channels._refuse(channels.ACTIVE_CHANNELS_SENTENCE)

    assert channels.WINDOW_TITLE == "Channels"
    assert color_picker.WINDOW_TITLE == "CP"
    for label, title in (("Channels Tool...", "Channels"), ("Color Picker...", "CP")):
        for which in ("a", "b"):
            cell = dict(cs.cell_keys(ROWS[label][f"after_{which}"]))
            assert cell["wins"].endswith(f"|{title}")


def test_this_submenu_has_no_refusing_row_left_and_no_sentence_standing():
    """**The departure, as an absence somebody looks for** — this file's shape for one.

    `Show LUT` was the last of the six to refuse, and the two things a retired refusal
    leaves behind if nobody takes them out are a `MENU_GAPS` entry and a module-level
    sentence. `test_the_two_window_rows_are_plug_in_dialogs_and_neither_says_so_any_more`
    is the same probe over `Channels Tool...` and `Color Picker...`; this generalises it to
    the whole submenu, so a seventh row arriving refused would fail here rather than
    quietly.
    """
    for label, (module, outcome) in OWNED.items():
        assert outcome == "runs", label
        assert label not in executer.MECHANISM_GAPS, label
        assert getattr(module, "NOT_TRANSCRIBED_SENTENCE", None) is None, label
    # `channels._refuse` survives its row running, and that is the one exception worth
    # naming rather than excluding silently: `ACTIVE_CHANNELS_SENTENCE` is an arm of one
    # checkbox and not a door, so the helper has a caller and no `MENU_GAPS` entry. The
    # other five modules have no raiser at all.
    assert hasattr(channels, "_refuse")
    for module in (channel_splitter, channel_arranger, rgb_stack_converter, lut_viewer,
                   color_picker):
        assert not hasattr(module, "_refuse"), module.__name__


# ===========================================================================
# 7. What the three *running* rows stop at, one call further in
# ===========================================================================

def test_the_splitters_composite_arm_names_the_call_it_cannot_make():
    """`split`'s non-RGB branch, which is where this class's own wall is.

    **This test named `HyperStackReducer` until
    [#317](https://github.com/aseeber/PyFiji/issues/317) transcribed that class and the arm
    did not move.** What was in front of it was one statement of `split` itself — `:89`'s
    three-argument `IJ.run(imp2, "Grays", "")` — so #388's rule fired again and the refusal
    went down one more call. The assertion is deliberately in the same shape as before: the
    sentence names the **built** method whose statement needs the absent door, so a reader is
    told where in `split` the wall is rather than that `split` is missing.

    **And [#374](https://github.com/aseeber/PyFiji/issues/374) narrowed the input rather than
    the sentence.** `:89` is under `:88`'s `imp.isComposite() && getMode()==IJ.GRAYSCALE`, so
    the wall is reached by a composite in grayscale mode and by nothing else; a plain
    two-channel hyperstack splits. The image this test builds is therefore wrapped now, and
    that one line is the whole of the change — the sentence it asserts is unmoved.
    """
    imp = ImagePlus("c2", np.zeros((1, 1, 2, 4, 4), dtype=np.uint8), GRAY8)
    imp.set_dimensions(2, 1, 1)
    composite = composite_image.wrap(imp, composite_image.GRAYSCALE)
    with pytest.raises(NotTranscribed, match=r"IJ\.run\(ImagePlus"):
        channel_splitter.split(composite)
    assert "ChannelSplitter.split:89" in channel_splitter.SPLIT_GREYS_ABSENT, (
        "the sentence names the built method to say which call needs the absent door")
    assert "hyper_stack_reducer" in channel_splitter.SPLIT_GREYS_ABSENT, (
        "and it says the class the old sentence named is here, so the next reader of this "
        "arm does not go looking for it again")


def test_the_arrangers_dialog_arm_names_the_panel_and_reaches_it_past_both_guards():
    """A click on a real multi-channel image gets past `:27-34` and stops at `:37-41`.

    The refusal is a **reachable** arm under a built label, which is `gel_analyzer`'s
    `Select First Lane` precedent: what puts a label in the built set is that the click the
    reference recorded completes, not that every arm does.
    """
    from pyfiji.ij1.window_manager import WindowManager

    imp = ImagePlus("c3", np.zeros((1, 1, 3, 4, 4), dtype=np.uint8), GRAY8)
    imp.set_dimensions(3, 1, 1)
    WindowManager.set_current_image(imp)
    with pytest.raises(NotTranscribed, match="ThumbnailsCanvas"):
        channel_arranger.ChannelArranger().run("")
    assert logged() == [], "past both guards, so nothing was logged"


def test_the_converters_three_live_arms_end_at_two_places_and_one_of_them_is_shared():
    """This module's finding: the 8-bit and 16-bit arms are the **same call**.

    Both end at `ImageConverter.convertRGBStackToRGB`, which `ij1/image_converter.py`
    already refuses on `ImagePlus.setImage(Image)` and `ImagePlus.killStack`; only the
    composite arm has an absence of this file's own.
    """
    from pyfiji.ij1.window_manager import WindowManager
    from pyfiji.ij1.image_plus import GRAY16

    for depth, dtype, image_type in ((3, np.uint8, GRAY8), (3, np.uint16, GRAY16)):
        imp = ImagePlus("s", np.zeros((1, depth, 1, 4, 4), dtype=dtype), image_type)
        WindowManager.set_current_image(imp)
        with pytest.raises(NotTranscribed, match="convertRGBStackToRGB"):
            rgb_stack_converter.RGBStackConverter().run("")
        # **Still locked, and that is ij1's own answer**: the raise unwinds past `:48`, and
        # in ij1 an exception out of `run` reaches `Executer`'s catch with the lock still
        # held. A `finally` here would be PyFiji inventing a release ij1 does not do.
        assert imp.locked

    composite = ImagePlus("c", np.zeros((1, 1, 2, 4, 4), dtype=np.uint8), GRAY8,
                          composite=True)
    composite.set_dimensions(2, 1, 1)
    WindowManager.set_current_image(composite)
    # Batch 5 (B5-3) built blended CompositeImage -> RGB conversion (`Stack to RGB`).
    rgb_stack_converter.RGBStackConverter().run("")
    assert WindowManager.current_image.bit_depth() == 24


def test_the_converters_second_guard_refuses_a_32_bit_stack():
    """`:29-30`, the arm no cell reaches: a 2-or-3-slice stack that is neither 8- nor
    16-bit. Both specimens fail the *first* guard, so this one has never been measured, and
    it is transcribed because it is two lines and the alternative is a silent fall-through
    into an arm that would build nonsense."""
    from pyfiji.ij1.window_manager import WindowManager
    from pyfiji.ij1.image_plus import GRAY32

    imp = ImagePlus("f", np.zeros((1, 3, 1, 4, 4), dtype=np.float32), GRAY32)
    WindowManager.set_current_image(imp)
    rgb_stack_converter.RGBStackConverter().run("")
    assert logged() == ["8-bit or 16-bit grayscale stack required"]
    assert not imp.locked, "both guards are above the lock at :33"


# ===========================================================================
# 8. The home `ChannelSplitter.splitRGB` moved to
# ===========================================================================

def test_the_split_moved_out_of_filters3d_and_the_arithmetic_did_not():
    """#90's trade, taken a second time: one rule, one home.

    `filters3d` held `ChannelSplitter.splitRGB` because *"it is the only piece of that
    class anything uses"*, and that ground expired when the class arrived. The assertion is
    that the module no longer has its own copy **and** that what it calls produces what its
    own copy did — the second half is what makes the move a move rather than a rewrite.
    """
    assert not hasattr(filters3d, "split_rgb"), (
        "a second spelling of one rule is the shape #90, #141, #168 and #198 each found")
    stack = image_stack.stack_of(rgb_image(depth=3, seed=4))
    r, g, b = channel_splitter.split_rgb_stack(stack, False)
    assert stack.size() == 0
    assert [s.size() for s in (r, g, b)] == [3, 3, 3]
    assert all(s.bit_depth == 8 and s.palette is None for s in (r, g, b))
