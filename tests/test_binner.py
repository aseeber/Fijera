"""One class, one row, and a cell that grades it to the pixel — #353.

`ij.plugin.Binner` backs `Image ▸ Transform ▸ Bin...` and nothing else.
`docs/wayfinder/command-effects.tsv:224` recorded it `OK` on both of ADR 0014's specimens
with a digest of every resulting slice, taken off a running Fiji before PyFiji held a line
of the class — so `test_the_whole_cell_matches_fijis_own` is six keys per specimen against
a measurement that cannot move to fit. It agreed on the first run of both.

Findings: `docs/wayfinder/binner-rows.md`.

WHAT THE ROW NEEDED THAT PYFIJI DID NOT HAVE, AND IT WAS NOT THE ARITHMETIC
===========================================================================
The bin itself is forty lines. What the cell asks for beyond it is three statements of
`ImagePlus.setProcessor2` that `set_stack` had never carried: the ROI goes when the slices
change size (`ImagePlus.java:792`), the threshold goes because the processor that held it
was replaced (`:846`), and the window re-packs (`:879-880`). §2 and §3 below are those
three, and the third of them needed a method on all three implementations of #295's window
protocol.

THE FRAME GETS WIDER AS THE IMAGE GETS SMALLER, AND THE ARITHMETIC WAS ALREADY HERE
====================================================================================
`img.win=1564,137,170,146 > 1564,137,202,114` is the strangest term in the cell: same
origin, 32 px shorter and 32 px **wider**, for an image that halved in both directions.
`image_window.frame_size` — #43's derivation — answers `(202, 114)` for a 32x32 image with
one selector, and `(186, 114)` for specimen b's 48x32. So the whole term is derived rather
than copied, and `test_the_recorded_frame_is_the_derivations_own` is that join.

THE DIALOG LAYS OUT UNDER THE FONT AND REFUSES UNDER THE ZERO MEASURER
======================================================================
The other four dialogs this project has driven refuse under a real text measurer, and
`Page Setup...` is the one that refuses under a real measurer and lays out under a zero
one. This dialog goes the other way — §7 — and the arm that decides it is the *stack*
arm, which is the state both specimens are in. Its single-image arm does refuse, on the
one conditional widget the row adds there.
"""
from __future__ import annotations

import pathlib
import sys
import threading

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                        # noqa: E402

from pyfiji.ij1 import (binner, executer, fonts, generic_dialog,   # noqa: E402
                        image_canvas, image_plus, image_stack, image_window,
                        macro)
from pyfiji.ij1.calibration import Calibration                     # noqa: E402
from pyfiji.ij1.ij import IJ                                       # noqa: E402
from pyfiji.ij1.image_plus import GRAY8, GRAY16, GRAY32, ImagePlus  # noqa: E402
from pyfiji.ij1.image_processor import Plane                       # noqa: E402
from pyfiji.ij1.lut import Lut                                     # noqa: E402
from pyfiji.ij1.roi import Roi                                     # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                    # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                # noqa: E402

LABEL = "Bin..."

ROW = {r["label"]: r for r in cs.effects()}[LABEL]

#: `command_effects.js`'s two specimen frames, as the precondition builds them: one slice
#: selector each, because both are plain stacks.
SELECTORS = (image_window.SELECTOR_HEIGHT,)

#: `test_zoom.py`'s two, read off the same CONTROL row.
ORIGIN = (1564, 137)
MAX_WINDOW = (0, 0, 2560, 1392)


def real(text):
    """ij1's own measured advances at `Dialog 12`, which is the font a `GenericDialog` has.

    `tests/test_printer.py`'s measurer, and the closest thing to the geometry a click would
    get with no toolkit installed.
    """
    return fonts.java_string_bounds_width(text, 12)


def zero(_text):
    """0 px for every string — the device the four refusing dialogs are checked under."""
    return 0


@pytest.fixture(autouse=True)
def _clean(sample_row_state):
    """`conftest.sample_row_state`, plus the dialog seams and the macro table.

    The thread name goes back for `tests/test_fft.py`'s reason: `macro.get_options` gates on
    it (`Macro.java:86-95`) and a leaked `Run$_` name makes a *later* file's dialog take the
    macro fork.
    """
    saved_name = threading.current_thread().name
    yield
    macro.set_options(None)
    macro.reset_abort()
    threading.current_thread().name = saved_name
    generic_dialog.measurer = None
    generic_dialog.show_listener = None


@pytest.fixture
def staged(request, tmp_path):
    """One specimen's precondition, with no row run yet. Returns the front `ImagePlus`."""
    which = getattr(request, "param", "a")
    directory = tmp_path / which
    directory.mkdir(parents=True, exist_ok=True)
    cs.precondition(which, directory)
    IJ.logs.clear()
    macro.reset_abort()
    return WindowManager.current_image


@pytest.fixture
def ran(request, tmp_path):
    """The precondition for one specimen, then the row, on the arm the reference drove.

    The options string carries no key any of the dialog's four labels would match, so every
    `get_next_*` reads its own default back — which is `command_effects.js`'s own way of
    suppressing a dialog and what makes this the *macro* arm of `the-macro-fork.md`.
    Returns the specimen letter.
    """
    which = request.param
    cs.precondition(which, tmp_path / which)
    threading.current_thread().name = "Run$_test_binner"
    macro.set_options("pyfiji-suppresses-the-dialog")
    try:
        executer.run(LABEL)
    finally:
        macro.set_options(None)
    return which


def cell(key, specimen="a"):
    """The `key=value` this row's `after_<specimen>` recorded, or None."""
    for part in ROW[f"after_{specimen}"].split("; "):
        name, _, value = part.partition("=")
        if name.strip() == key:
            return value
    return None


def shown(width, height, depth, dtype=np.uint8, selectors=SELECTORS):
    """An image with a real `ImageWindow` and canvas behind it, `test_zoom.specimen`'s pair.

    The window matters here rather than being scenery: §2's three assertions are about what
    `ImagePlus.set_stack` does to a window, and the stand-in `command_survey._Window` answers
    only the one call.
    """
    imp = ImagePlus.from_array("s", np.zeros((depth, height, width), dtype=dtype))
    win = image_window.ImageWindow(imp, ORIGIN, MAX_WINDOW, selectors, 1.0)
    canvas = image_canvas.ImageCanvas(imp, win, imp.width, imp.height)
    win.canvas = canvas
    imp.win = win
    return imp, win, canvas


def plane(values, image_type=GRAY32):
    """A `Plane` over a 2-D list, in the dtype the type names."""
    return Plane(np.array(values, dtype=image_plus.DTYPE[image_type]), image_type)


# ===========================================================================
# 1. The row, and the cell
# ===========================================================================

def test_this_class_owns_the_one_row_and_the_registry_calls_it_built():
    """One label, one class, and `is_built` true — counted off the live registry.

    `command_survey.classify_row` files a row as `runs` on its **registration** alone, so
    this assertion is necessary and nowhere near sufficient; every test below it is the
    sufficiency.
    """
    assert binner.MENU_ROWS == {"Bin...": ""}
    assert binner.BUILT_LABELS == ("Bin...",)
    factory, argument = executer.COMMANDS[LABEL]
    assert factory is binner.Binner and argument == ""
    assert executer.is_built(factory, LABEL)


def test_the_specimen_is_fijis_own_before_the_row_runs(staged):
    """The starting point, so a matching `after` digest cannot be two errors cancelling.

    `tests/test_fft.py` and `tests/test_analyzer.py` both open this way and the reason is
    the same: `d3ad2131` is Fiji's own reading of the pre-state, pixel edit included, and a
    specimen built wrong could still bin to something that happened to agree.
    """
    assert cs.stack_digest(staged) == "d3ad2131"
    assert (staged.width, staged.height, staged.stack_size()) == (64, 64, 17)


@pytest.mark.parametrize("ran", ["a", "b"], indirect=True)
def test_the_whole_cell_matches_fijis_own(ran):
    """**The ticket.** Six keys, byte for byte, in the reference's own order, per specimen.

    `after_a`/`after_b` and not `obs_a`/`obs_b`: the `obs` columns are the readable diff and
    a before-value belongs to the precondition, which differs by construction — ADR 0014's
    *What running it moved* is the after-side for that reason.

    The six are the two dimensions, the stack digest, the ROI, the threshold and the frame.
    Three of them are `setProcessor2` statements `set_stack` did not carry before this
    ticket, which is what makes this one assertion cover §2 as well as the arithmetic.
    """
    recorded = ROW["after_a" if ran == "a" else "after_b"]
    keys = [key for key, _ in cs.cell_keys(recorded)]
    assert len(keys) == 6
    assert cs.observable(keys) == recorded


@pytest.mark.parametrize("ran", ["a", "b"], indirect=True)
def test_the_slice_count_is_untouched_and_the_cell_says_so_by_omission(ran):
    """`img.n` is in neither `after` column, and a merged column keeps only what moved.

    That is the evidence for the Z factor being 1 on the arm the reference drove: 17 slices
    in and 17 out for specimen a, 16 and 16 for b. Asserted from both ends — the cell's
    silence and the live count — because the silence alone would also be what an unread key
    looks like.
    """
    assert cell("img.n", ran) is None
    imp = WindowManager.current_image
    assert imp.stack_size() == (17 if ran == "a" else 16)
    assert imp.n_slices == imp.stack_size()


@pytest.mark.parametrize("ran", ["a", "b"], indirect=True)
def test_the_row_logs_nothing_and_aborts_nothing(ran):
    """`IJ.showTime` writes the status bar and not the log, so the cell carries no `log`
    term — and neither column has one."""
    assert IJ.logs == []
    assert not macro.aborted()
    assert cell("log", ran) is None


# ===========================================================================
# 2. The three `setProcessor2` statements the cell needed
# ===========================================================================

def test_set_stack_drops_the_roi_only_when_the_slices_change_size():
    """`if (dimensionsChanged) roi = null;` — ImagePlus.java:792, through `setStack`.

    `set_processor` already transcribed this line; `set_stack` reaches the same
    `setProcessor2` (`:852`) and did not. Both directions are asserted, because a `roi =
    None` with no condition on it would pass the first half alone.
    """
    imp, _win, _canvas = shown(64, 64, 4)
    imp.roi = Roi(8, 8, 16, 16)
    image_stack.set_stack(imp, image_stack.Stack.of(
        np.zeros((4, 64, 64), np.uint8), GRAY8))
    assert imp.roi is not None, "same size, so :792 does not fire"
    image_stack.set_stack(imp, image_stack.Stack.of(
        np.zeros((4, 32, 32), np.uint8), GRAY8))
    assert imp.roi is None


def test_set_stack_drops_the_threshold_whatever_the_dimensions():
    """The threshold goes because the processor that held it was replaced.

    `setStack` installs `newStack.getProcessor(currentSlice)` (`ImagePlus.java:846`) and
    `ImageStack.getProcessor` builds a fresh one carrying a colour model and a display range
    and nothing else (`ImageStack.java:307-335`) — so there is no condition on this one, and
    a same-size stack loses the threshold exactly as a resized one does. ADR 0007 keeps the
    pair on the image here, which is why what is a consequence there is an assignment in
    `ImagePlus.set_stack`.
    """
    from pyfiji.ij1.image_processor import NO_LUT_UPDATE

    imp, _win, _canvas = shown(64, 64, 4)
    imp.set_threshold(51.0, 199.0, NO_LUT_UPDATE)
    assert imp.is_threshold()
    image_stack.set_stack(imp, image_stack.Stack.of(
        np.zeros((4, 64, 64), np.uint8), GRAY8))
    assert not imp.is_threshold(), "no dimension change, and it still goes"


def test_set_stack_repacks_the_window_only_when_the_slices_change_size():
    """`win.updateImage(this)`, ImagePlus.java:879-880 — and `:245-246` withholds the move.

    The frame's *origin* is what says the transcription took `setLocationAndSize(true)`
    rather than a fresh placement: ij1 advances the cascade and then declines to apply it.
    """
    imp, win, _canvas = shown(64, 64, 17)
    before = win.bounds()
    image_stack.set_stack(imp, image_stack.Stack.of(
        np.zeros((17, 64, 64), np.uint8), GRAY8))
    assert win.bounds() == before
    image_stack.set_stack(imp, image_stack.Stack.of(
        np.zeros((17, 32, 32), np.uint8), GRAY8))
    assert win.bounds()[:2] == ORIGIN
    assert win.bounds() == ORIGIN + image_window.frame_size(32, 32, 1.0, SELECTORS)


def test_the_recorded_frame_is_the_derivations_own(staged):
    """`img.win`'s two sizes, from `frame_size` rather than from the cell.

    The strange half is that the frame gets **wider**: `small_image_margins` pads anything
    under `MIN_WIDTH` out to it, so a 32 px image is given 48 px of margin a side where a
    64 px one is given 32. Both specimens' before-and-after sizes are checked, which is four
    numbers from one derivation against four Fiji recorded.
    """
    assert image_window.frame_size(64, 64, 1.0, SELECTORS) == (170, 146)
    assert image_window.frame_size(32, 32, 1.0, SELECTORS) == (202, 114)
    assert image_window.frame_size(96, 64, 1.0, SELECTORS) == (154, 146)
    assert image_window.frame_size(48, 32, 1.0, SELECTORS) == (186, 114)
    for which, size in (("a", (202, 114)), ("b", (186, 114))):
        recorded = tuple(int(v) for v in cell("img.win", which).split(","))
        assert recorded == ORIGIN + size


def test_the_canvas_re_reads_the_image_and_drops_back_to_1x():
    """`ImageCanvas.updateImage`, ImageCanvas.java:112-121 — five fields, one call.

    Without it the canvas would draw a 32x32 image through a 64x64 source rectangle, which
    is a state no assertion on the frame would catch.
    """
    imp, win, canvas = shown(64, 64, 17)
    canvas.set_magnification(2.0)
    canvas.set_source_rect((8, 8, 16, 16))
    image_stack.set_stack(imp, image_stack.Stack.of(
        np.zeros((17, 32, 32), np.uint8), GRAY8))
    assert canvas.get_src_rect() == (0, 0, 32, 32)
    assert (canvas.image_width, canvas.image_height) == (32, 32)
    assert (canvas.dst_width, canvas.dst_height) == (32, 32)
    assert canvas.magnification == 1.0
    assert win.bounds()[2:] == image_window.frame_size(32, 32, 1.0, SELECTORS)


def test_update_image_refuses_a_different_image():
    """`if (imp!=this.imp) throw`, ImageWindow.java:485-486 — a guard, transcribed."""
    imp, win, _canvas = shown(16, 16, 1)
    other = ImagePlus.from_array("other", np.zeros((16, 16), np.uint8))
    with pytest.raises(ValueError, match="imp!=this.imp"):
        win.update_image(other)


def test_a_stack_binned_to_one_slice_loses_its_selector():
    """`:490-498`'s band block, on the arm a z-factor equal to the depth reaches.

    ij1 gates it on `this instanceof StackWindow` and this class is both windows, which the
    method's docstring records; the effect asserted here is ij1's either way.
    """
    imp, win, _canvas = shown(32, 32, 4)
    assert win.get_slider_height() > 0
    # `ImagePlus.set_stack` and not the `image_stack` adapter: that one reshapes the new
    # slices against the counts the image still reports, so it cannot express a stack of a
    # different depth at all.
    imp.set_stack(None, np.zeros((1, 1, 1, 16, 16), np.uint8))
    assert imp.stack_size() == 1
    assert win.selector_heights == ()
    assert win.bounds()[2:] == image_window.frame_size(16, 16, 1.0, ())


# ===========================================================================
# 3. The arithmetic, on the four methods no cell reaches
# ===========================================================================

def test_average_rounds_half_up_and_the_sum_is_single_precision():
    """`(byte)(value+0.5f)` — ByteProcessor.java:270-272, over `getAverage`'s float divide.

    `0+1+2+2` is 1.25 and `1+2+2+3` is 2.0; the block that matters is the one averaging to
    exactly `.5`, which rounds **up** because the cast truncates `x+0.5` rather than
    rounding `x`.
    """
    ip = plane([[0, 1, 4, 5],
                [2, 2, 6, 6]], GRAY8)
    out = binner.Binner().shrink_processor(ip, 2, 1, binner.AVERAGE)
    #   (0+1)/2 = 0.5 -> 1     (4+5)/2 = 4.5 -> 5
    #   (2+2)/2 = 2.0 -> 2     (6+6)/2 = 6.0 -> 6
    assert out.pixels.tolist() == [[1, 5], [2, 6]]


def test_the_remainder_is_dropped():
    """`ip.getWidth()/xshrink` is integer division, Binner.java:149-150.

    A 5-wide image binned by 2 is 2 wide and the last column is never read — there is no
    partial block and no edge rule, which is the thing a reader would otherwise invent.
    """
    ip = plane([[1, 1, 9, 9, 100],
                [1, 1, 9, 9, 100]], GRAY8)
    out = binner.Binner().shrink_processor(ip, 2, 2, binner.AVERAGE)
    assert out.pixels.tolist() == [[1, 9]]


def test_min_and_max_take_the_block():
    """getMin/getMax, Binner.java:218-242 — the two that are what their names say."""
    ip = plane([[3, 9], [1, 7]], GRAY8)
    assert binner.Binner().shrink_processor(
        ip, 2, 2, binner.MIN).pixels.tolist() == [[1]]
    assert binner.Binner().shrink_processor(
        ip, 2, 2, binner.MAX).pixels.tolist() == [[9]]


def test_median_of_a_2x2_block_is_the_smallest_of_the_four():
    """getMedian, Binner.java:188-216 — the name is off by one and this is the measurement.

    `halfsize` is `4/2` and the removal loop runs `i<=halfsize`, so **three** of four are
    zeroed and the survivor is the minimum. Any block whose four values are distinct shows
    it; this one is chosen so that the median, the mean and the minimum are three different
    numbers, which is what makes the assertion discriminate.
    """
    ip = plane([[1, 8], [9, 10]], GRAY8)
    out = binner.Binner().shrink_processor(ip, 2, 2, binner.MEDIAN)
    assert out.pixels.tolist() == [[1]]


def test_median_of_a_3x3_block_is_one_below_the_median():
    """`shrinksize` 9, `halfsize` 4, five removed — so it returns the **4th** largest.

    A true median of 1..9 is 5. This returns 4, and the gap is the `<=` in the removal
    loop's condition.
    """
    ip = plane([[1, 2, 3], [4, 5, 6], [7, 8, 9]], GRAY8)
    out = binner.Binner().shrink_processor(ip, 3, 3, binner.MEDIAN)
    assert out.pixels.tolist() == [[4]]


def test_an_all_negative_block_bins_to_a_value_it_does_not_contain():
    """`float max=0f` at `:200` is the search's floor, and a 32-bit image can be under it.

    With no member above zero the removal loop never selects anything: `mj` stays 0, so
    `pixels[0]` is overwritten with 0 on all three passes. The final scan starts at
    `-Float.MAX_VALUE` and finds that **0**, which no member of the block held — a real
    median here would be -3.5 and the minimum -9.

    This is the assertion that decides the transcription: writing the loop with a
    `-Float.MAX_VALUE` floor, which is what a reader fixing an apparent slip would do,
    returns -2 instead and every 8-bit test above still passes.
    """
    ip = plane([[-1.0, -2.0], [-5.0, -9.0]], GRAY32)
    out = binner.Binner().shrink_processor(ip, 2, 2, binner.MEDIAN)
    assert out.pixels.tolist() == [[0.0]]


def test_sum_saturates_through_the_image_door_and_wraps_through_the_processor_one():
    """`maxValue` is set by `shrink(ImagePlus, …)` alone, Binner.java:50-58.

    Four white pixels sum to 1020. Through the row's own door the clamp is 255 and the
    answer is 255; through `shrink_processor` the field is still 0, the clamp is off, and
    `(byte)(int)1020.5` keeps the low eight bits — **252**, not a saturated 255. Both are
    ij1's, and the pair is the reason `_to_pixels` transcribes the wrap.
    """
    white = np.full((2, 2), 255, np.uint8)
    imp = ImagePlus.from_array("white", white)
    binned = binner.Binner().shrink(imp, 2, 2, 1, binner.SUM)
    assert binned.processor().pixels.tolist() == [[255]]

    bare = binner.Binner().shrink_processor(plane(white, GRAY8), 2, 2, binner.SUM)
    assert bare.pixels.tolist() == [[252]]


def test_a_16_bit_sum_saturates_at_65535_through_the_image_door():
    """The `bitDepth==16` arm of the same three-way, `:54-55`."""
    imp = ImagePlus.from_array("grey", np.full((2, 2), 40000, np.uint16))
    binned = binner.Binner().shrink(imp, 2, 2, 1, binner.SUM)
    assert binned.processor().pixels.tolist() == [[65535]]


def test_a_32_bit_sum_is_never_clamped():
    """`else maxValue = 0` at `:56-57`, and `_to_pixels`' float arm writes the value raw.

    `2**30` is chosen because it is exact in single precision and its four-fold sum is
    `2**32`, so the assertion is about the missing clamp and not about float32 rounding —
    `1e30` would have made it about both at once, and the 8-bit ceiling is 65535 away.
    """
    imp = ImagePlus.from_array("f", np.full((2, 2), 2.0 ** 30, np.float32))
    binned = binner.Binner().shrink(imp, 2, 2, 1, binner.SUM)
    assert binned.processor().pixels.tolist() == [[2.0 ** 32]]


def test_the_method_guard_is_off_by_one_and_the_result_is_blank():
    """`if (method<0 || method>methods.length) method = AVERAGE;` — Binner.java:147-148.

    `methods.length` is 5 and the legal values are 0..4, so **5 passes the guard**, matches
    none of the five branches and leaves `createProcessor`'s zeros. A `>=` would have made
    it average, which for this block would be 3. The assertion is on the blank, because that
    is the behaviour a tidying of the comparison would change.

    `-1` is caught, which is the half of the guard that works — asserted alongside so the
    finding is *off by one* and not *broken*.
    """
    ip = plane([[1, 2], [4, 5]], GRAY8)
    assert binner.Binner().shrink_processor(ip, 2, 2, 5).pixels.tolist() == [[0]]
    assert binner.Binner().shrink_processor(ip, 2, 2, -1).pixels.tolist() == [[3]]
    assert len(binner.METHODS) == 5


def test_an_rgb_bin_averages_the_three_channels_and_leaves_the_alpha_at_zero():
    """shrinkRGB, Binner.java:171-177 — three `setChannel` calls and no fourth.

    `createProcessor` for a colour processor is `new ColorProcessor(w,h)` over a zeroed
    `int[]`, and `set_channel` masks one byte rather than writing a literal alpha — so the
    result is fully transparent. `color_processor.set_channel`'s own docstring is where that
    difference is measured; here it is the consequence for this row.
    """
    from pyfiji.ij1.image_plus import COLOR_RGB

    packed = np.array([[0xFF102030, 0xFF302010],
                       [0xFF102030, 0xFF302010]], np.uint32)
    out = binner.Binner().shrink_processor(
        Plane(packed, COLOR_RGB), 2, 2, binner.AVERAGE)
    assert out.pixels.tolist() == [[0x00202020]]


# ===========================================================================
# 4. The z-bin
# ===========================================================================

def test_a_z_bin_averages_along_z_and_halves_the_stack():
    """shrinkZ, Binner.java:109-138 — the column-at-a-time transpose.

    Four slices of 0, 2, 10 and 12 bin by 2 to 1 and 11. The x/y factors are 1, so the only
    thing moving is the depth — which is what separates this from the 2-D path that produced
    the cell.
    """
    volume = np.stack([np.full((2, 2), v, np.uint8) for v in (0, 2, 10, 12)])
    imp = ImagePlus.from_array("z", volume)
    binned = binner.Binner().shrink(imp, 1, 1, 2, binner.AVERAGE)
    stack = image_stack.stack_of(binned)
    assert stack.size() == 2
    assert [int(stack.get_processor(n).pixels[0, 0]) for n in (1, 2)] == [1, 11]


def test_a_median_z_bin_leaves_the_instance_set_to_average():
    """`if (method==MEDIAN) method = AVERAGE;` writes the **field**, Binner.java:117-118.

    ij1's own comment is *"median z-binning does not work"*. The consequence it does not
    mention is that the instance is changed: a second call on the same `Binner` asking for a
    median gets an average, silently. Transcribed, and pinned here because it is exactly the
    kind of line a port tidies into a local.
    """
    b = binner.Binner()
    b.method = binner.MEDIAN
    imp = ImagePlus.from_array("z", np.zeros((4, 2, 2), np.uint8))
    b.shrink(imp, 1, 1, 2, binner.MEDIAN)
    assert b.method == binner.AVERAGE


# ===========================================================================
# 5. The two arms that raise, and the names they carry
# ===========================================================================

def test_an_inverting_lut_stack_refuses_and_names_the_missing_method():
    """`:62-65` inverts the source slice through `ImageProcessor.invert()`, which PyFiji
    does not have in any spelling.

    The refusal is inside `_shrink`, so it fires for the row and for both public entry
    points alike. `rank_filters.is_inverted_lut` is the predicate — `ImageProcessor`'s own,
    and *no ascending step* rather than a reversal.
    """
    ramp = np.repeat(np.arange(255, -1, -1, dtype=np.uint8)[:, None], 3, axis=1)
    ip = Plane(np.zeros((4, 4), np.uint8), GRAY8, palette=ramp)
    with pytest.raises(NotTranscribed, match="ImageProcessor.invert"):
        binner.Binner().shrink_processor(ip, 2, 2, binner.AVERAGE)


def test_an_ordinary_palette_does_not_reach_that_refusal():
    """The other side of the same predicate: an ascending ramp bins.

    Without this the refusal above would pass for a palette-carrying plane of any kind, and
    the indexed images `Image ▸ Color` produces are exactly that.
    """
    ramp = np.repeat(np.arange(256, dtype=np.uint8)[:, None], 3, axis=1)
    ip = Plane(np.full((2, 2), 8, np.uint8), GRAY8, palette=ramp)
    assert binner.Binner().shrink_processor(
        ip, 2, 2, binner.AVERAGE).pixels.tolist() == [[8]]


def test_a_multichannel_hyperstack_z_bin_refuses_and_names_the_splitter():
    """`:72-84` splits the channels with `ChannelSplitter.split`, a named gap of its own.

    Only a z factor above 1 on a hyperstack with more than one channel and a degenerate
    third axis reaches it, which is why no measured row does.
    """
    imp = ImagePlus.from_array("hs", np.zeros((1, 4, 2, 8, 8), np.uint8))
    assert imp.is_hyperstack() and imp.n_channels == 2
    with pytest.raises(NotTranscribed, match="ChannelSplitter.split"):
        binner.Binner().shrink(imp, 2, 2, 2, binner.AVERAGE)


# ===========================================================================
# 6. The calibration
# ===========================================================================

def test_a_calibrated_image_has_its_pixel_sizes_scaled_by_the_factors():
    """Binner.java:96-101, and the guard is `scaled()` rather than a bare multiply.

    An uncalibrated image's `pixelWidth` is 1, so multiplying unconditionally would make the
    copy answer `scaled()` true where the original answered false — a calibration invented
    by a bin.
    """
    imp = ImagePlus.from_array("cal", np.zeros((4, 8, 8), np.uint8))
    cal = Calibration()
    cal.pixel_width, cal.pixel_height, cal.pixel_depth = 0.5, 0.25, 3.0
    imp.set_calibration(cal)
    binned = binner.Binner().shrink(imp, 2, 2, 1, binner.AVERAGE)
    assert (binned.calibration.pixel_width, binned.calibration.pixel_height,
            binned.calibration.pixel_depth) == (1.0, 0.5, 3.0)


def test_an_uncalibrated_image_is_left_uncalibrated():
    """The `if (cal2.scaled())` half that the test above cannot see."""
    imp = ImagePlus.from_array("plain", np.zeros((4, 8, 8), np.uint8))
    binned = binner.Binner().shrink(imp, 2, 2, 1, binner.AVERAGE)
    assert not binned.calibration.scaled()


# ===========================================================================
# 7. The dialog, on the arm a click takes
# ===========================================================================

def dialog_for(depth, measurer):
    """Run `showDialog` against an image of `depth` slices under one text measurer."""
    imp = ImagePlus.from_array("s", np.zeros((depth, 64, 64), np.uint8)
                               if depth > 1 else np.zeros((64, 64), np.uint8))
    generic_dialog.measurer = lambda: measurer
    generic_dialog.show_listener = lambda _gd: None
    return binner.Binner(), imp


def test_the_dialog_lays_out_for_a_stack_under_the_font_pyfiji_can_draw():
    """The row's own arm, and it packs.

    Both specimens are stacks, so this is the state a click on the reference's image would
    be in — and the four defaults it reads back are the ones that produced the cell.
    """
    b, imp = dialog_for(17, real)
    assert b._show_dialog(imp) is True
    assert (b.xshrink, b.yshrink, b.zshrink, b.method) == (2, 2, 1, binner.AVERAGE)


def test_the_single_image_arm_refuses_on_the_column_growth_pass():
    """The one conditional widget this dialog adds is the one that overflows it.

    `showDialog:267-270` adds *This command supports Undo* only when the image is not a
    stack, and that `Label` spans both columns at 182 px where they give 166. So the row's
    dialog is buildable for the stack it was measured on and not for a single image — a
    limit of `GenericDialog.layout`'s already-declared absence (#324's
    `GridBagLayout's column-growth pass`) and not a gap in this class.

    Asserted rather than repaired, `tests/test_fft.py`'s way with `Add Selection...`: the
    day somebody transcribes the growth pass, this test is what says the row came with it.
    """
    b, imp = dialog_for(1, real)
    with pytest.raises(NotTranscribed, match="column-growth"):
        b._show_dialog(imp)


def test_here_it_is_the_zero_width_measurer_that_refuses():
    """The direction is the opposite of `Page Setup...`', and that is worth one assertion.

    `tests/test_printer.py` records four dialogs that refuse under **both** measurers and
    one that refuses under a real measurer and packs under a zero one. This dialog packs
    under the real measurer and refuses under the zero one, on a `Panel` wanting 43 px where
    zero-width labels leave the columns 42 — so the refusal is the measurer's artefact
    rather than the dialog's, and a test that only ever used `zero` would have reported this
    row as unbuildable.
    """
    b, imp = dialog_for(17, zero)
    with pytest.raises(NotTranscribed, match="column-growth"):
        b._show_dialog(imp)


def test_a_composite_whose_slices_are_all_channels_gets_no_z_field():
    """`:257-258`, the one line of `showDialog` a reader would not predict from the row.

    With no Z field the third `getNextNumber` is not called either (`:276-277`), so the
    field count and the read count move together — which is `GenericDialog`'s positional
    contract, and the reason this is asserted through the value rather than through the
    widget list.
    """
    imp = ImagePlus.from_array("c", np.zeros((3, 8, 8), np.uint8))
    imp.set_dimensions(3, 1, 1)
    imp.composite = True
    b, _ = dialog_for(17, real)
    b.zshrink = 7
    assert b._show_dialog(imp) is True
    assert b.zshrink == 7, "no Z field, so nothing read it back"
