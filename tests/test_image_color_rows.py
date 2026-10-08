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
    "Show LUT": (lut_viewer, "refuses"),                          # color09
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

    grey = ImagePlus("g", np.zeros((1, 1, 1, 2, 2), dtype=np.uint8), GRAY8)
    with pytest.raises(NotTranscribed, match="rasterisation"):
        lut_viewer.LutViewer().run(grey.processor())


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
    assert named == {
        "Show LUT": "java.awt.Graphics2D's own rasterisation",
    }
    # **One refusal and one mechanism as of #535**, which built `Channels Tool...`' window.
    # The vocabulary did not move in either direction, and that is this table's third reading
    # of the same fact from a third angle: #499's departure shared its name with a label that
    # stayed, #535's departure *was* that label, and the name survives both because fifteen
    # other rows across the tree still wait on it. A table that tracked the vocabulary by its
    # own six rows would have retired the name twice and been wrong twice.
    assert len(set(named.values())) == 1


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
    name = "java.awt.Graphics2D's own rasterisation"
    assert dict(cs.MECHANISM_NAMES)[name]
    assert ("ij.LookUpTable", "drawColorBar") in mr.SITES[name]
    assert len(mr.SITES[name]) == 3
    assert name not in mr.NARROW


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


@pytest.mark.parametrize("label", ["Show LUT"])
def test_each_refusing_row_says_the_same_thing_through_both_doors(label):
    """The class door and the row door, one string apart — `gel_analyzer._refuse`'s
    contract. A module whose class raised a different sentence from its `MENU_GAPS` entry
    would give a macro caller and a clicker two different accounts of one absence."""
    module = OWNED[label][0]
    assert executer.MECHANISM_GAPS[label] == module.NOT_TRANSCRIBED_SENTENCE
    with pytest.raises(NotTranscribed) as raised:
        module._refuse()
    assert str(raised.value) == f"PyFiji has no {module.NOT_TRANSCRIBED_SENTENCE} yet"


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
    with pytest.raises(NotTranscribed, match="blended getImage"):
        rgb_stack_converter.RGBStackConverter().run("")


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
