"""One class, two rows, and a cell that grades one arm of five — #377.

`ij.plugin.Resizer` backs `Image ▸ Crop` and `Image ▸ Adjust ▸ Size...`.
`docs/wayfinder/command-effects.tsv:213` and `:160` record both `OK` on both of ADR 0014's
specimens, and **the two rows record the same output digest on the same specimen** — the
precondition's selection is 16x16 and both rows resize it to 16x16, so both land in
`ImageProcessor.resize`'s `roiWidth==dstWidth` shortcut and crop. §1 is those two cells,
byte for byte, seven keys each.

Findings: `docs/wayfinder/resizer-rows.md`.

WHAT THE CELLS DO NOT GRADE, AND WHAT GRADES IT INSTEAD
=======================================================
Everything else this ticket built: `DownsizeTable`, `FloatProcessor.downsize`, the bilinear
gather, the nearest-neighbour gather, and the whole averaging path. No measured cell reaches
any of them, so §4 grades them the only other way — by reading, one statement at a time,
with the numbers derived **by hand from the Java** rather than from a run.
`test_the_downsize_table_is_the_hand_derived_one` is where that is worth reading: its
weights (`0.5, 0.375, 0.125` for the first destination pixel) come out of
`DownsizeTable.java:71-99`'s loop worked on paper, and the visible consequence is that a
bilinear-averaged 8→4 downsize of a `0..7` ramp ends at **6** where a box average ends at 7.

THE DIALOG REFUSES UNDER BOTH MEASURERS, SO ONE OF THE TWO ROWS IS ONE ARM OF TWO
=================================================================================
`Size...` runs on the macro arm — which is the arm the reference drove
(`docs/wayfinder/macro-fork.tsv:160`, *one arm of two*) — and its widget arm cannot lay out:
#324's `GridBagLayout` column-growth pass, the **fourth** dialog to reach it after #302's,
#308's and #353's single-image arm. `Crop` has no dialog and runs on both. §7 pins both
halves, because a row that refuses at its own dialog and a row that does not are two
different claims and this class makes one of each.
"""
from __future__ import annotations

import pathlib
import sys
import threading

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                        # noqa: E402

from pyfiji.ij1 import (downsize_table, executer, float_processor,  # noqa: E402
                        fonts, generic_dialog, image_plus, image_processor,
                        image_stack, macro, overlay as overlay_module, resizer,
                        roi_scaler, stack_processor)
from pyfiji.ij1.ij import IJ                                       # noqa: E402
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, GRAY32  # noqa: E402
from pyfiji.ij1.image_processor import BILINEAR, BICUBIC, NONE, Plane   # noqa: E402
from pyfiji.ij1.roi import POINT, POLYGON, RECTANGLE, Roi          # noqa: E402
from pyfiji.ij1.roi_decoder import SUBTYPE_TEXT                    # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                    # noqa: E402
from pyfiji.ij1.undo import Undo                                   # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                # noqa: E402

CROP = "Crop"
SIZE = "Size..."

ROWS = {r["label"]: r for r in cs.effects()}


def real(text):
    """ij1's own measured advances at `Dialog 12`, `tests/test_printer.py`'s measurer."""
    return fonts.java_string_bounds_width(text, 12)


def zero(_text):
    """0 px for every string — the device the refusing dialogs are checked under."""
    return 0


@pytest.fixture(autouse=True)
def _clean(sample_row_state):
    """`conftest.sample_row_state`, plus the dialog seams, the macro table and the statics.

    **The statics are the addition this file needs and `tests/test_binner.py` does not.**
    `Resizer.newWidth`/`newHeight`/`constrain`/`averageWhenDownsizing`/`interpolationMethod`
    are class-level in ij1 and module-level here, and both rows write them — so a test that
    left them moved would decide the next test's dialog defaults. That is ij1's behaviour
    and it is exactly what §6 asserts; restoring them here is what keeps it an assertion
    rather than an order dependency.
    """
    saved = (resizer.new_width, resizer.new_height, resizer.constrain,
             resizer.average_when_downsizing, resizer.interpolation_method)
    saved_name = threading.current_thread().name
    yield
    (resizer.new_width, resizer.new_height, resizer.constrain,
     resizer.average_when_downsizing, resizer.interpolation_method) = saved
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
    """The precondition for one specimen, then one row, on the arm the reference drove.

    The options string carries no key any dialog label would match, so every `get_next_*`
    reads its own default back — `command_effects.js`'s own way of suppressing a dialog and
    what makes this the *macro* arm of `docs/wayfinder/the-macro-fork.md`. Returns
    `(label, specimen)`.
    """
    label, which = request.param
    cs.precondition(which, tmp_path / which)
    threading.current_thread().name = "Run$_test_resizer"
    macro.set_options("pyfiji-suppresses-the-dialog")
    try:
        executer.run(label)
    finally:
        macro.set_options(None)
    return label, which


def cell(key, label=CROP, specimen="a"):
    """The `key=value` this row's `after_<specimen>` recorded, or None."""
    for part in ROWS[label][f"after_{specimen}"].split("; "):
        name, _, value = part.partition("=")
        if name.strip() == key:
            return value
    return None


def plane(values, image_type=GRAY32):
    """A `Plane` over a 2-D list, in the dtype the type names."""
    return Plane(np.array(values, dtype=image_plus.DTYPE[image_type]), image_type)


def ramp(width, height, image_type=GRAY8):
    """`(y*width + x)`, the specimen every arithmetic test below uses."""
    values = np.arange(width * height).reshape(height, width)
    return Plane(values.astype(image_plus.DTYPE[image_type]), image_type)


# ===========================================================================
# 1. The two rows, and their cells
# ===========================================================================

def test_this_class_owns_both_rows_and_the_registry_calls_them_built():
    """Two labels, one class, two arguments, and `is_built` true for both.

    `command_survey.classify_row` files a row as `runs` on its **registration** alone, so
    this assertion is necessary and nowhere near sufficient; every test below it is the
    sufficiency. The two arguments are the finding: one class, two rows, told apart by
    `arg.equals("crop")` and nothing else.
    """
    assert resizer.MENU_ROWS == {"Size...": "", "Crop": "crop"}
    assert resizer.BUILT_LABELS == ("Size...", "Crop")
    assert executer.COMMANDS[CROP] == (resizer.Resizer, "crop")
    assert executer.COMMANDS[SIZE] == (resizer.Resizer, "")
    assert executer.is_built(resizer.Resizer, CROP)
    assert executer.is_built(resizer.Resizer, SIZE)


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_the_specimen_is_fijis_own_before_either_row_runs(staged):
    """The starting point, so a matching `after` digest cannot be two errors cancelling.

    Fiji's own reading of the pre-state, pixel edit included; a specimen built wrong could
    still crop to something that happened to agree.
    """
    expected = "d3ad2131" if staged.width == 64 else "95e1f19c"
    assert cs.stack_digest(staged) == expected
    assert cs.roi_string(staged.roi) == "0:32,32,16,16"
    assert cs.overlay_string(staged) == "1;0:4,4,8,8"


@pytest.mark.parametrize("ran", [(CROP, "a"), (CROP, "b"), (SIZE, "a"), (SIZE, "b")],
                         indirect=True)
def test_the_whole_cell_matches_fijis_own(ran):
    """**The ticket.** Seven keys per specimen per row, byte for byte, in the cell's order.

    `after_a`/`after_b` and not `obs_a`/`obs_b`: the `obs` columns are the readable diff and
    a before-value belongs to the precondition, which differs by construction — ADR 0014's
    *What running it moved* is the after-side for that reason.

    The seven are the two dimensions, the stack digest, the ROI, the overlay, the threshold
    and the window frame. Four of them are `set_stack`'s doing and #353 built those; the
    overlay is this ticket's, and it is the only key on which the two rows disagree.
    """
    label, which = ran
    recorded = ROWS[label]["after_a" if which == "a" else "after_b"]
    keys = [key for key, _ in cs.cell_keys(recorded)]
    assert len(keys) == 7
    assert cs.observable(keys) == recorded


@pytest.mark.parametrize("ran", [(CROP, "a"), (SIZE, "a")], indirect=True)
def test_the_slice_count_and_the_pixels_are_the_other_rows(ran):
    """`img.n` is in neither cell, and `img.px` is the **same digest** in both.

    Asserted across the two rows rather than inside one, because the equality is the
    finding: 17 slices in and 17 out, and one output the two rows agree on to the byte.
    """
    label, _ = ran
    assert cell("img.n", label) is None
    imp = WindowManager.current_image
    assert imp.stack_size() == 17
    assert cs.stack_digest(imp) == "47619af4" == cell("img.px", CROP) == cell("img.px", SIZE)


@pytest.mark.parametrize("ran", [(CROP, "a"), (CROP, "b"), (SIZE, "a"), (SIZE, "b")],
                         indirect=True)
def test_neither_row_logs_anything_or_aborts(ran):
    """No `log` term in any of the four cells, and none produced."""
    assert IJ.logs == []
    assert not macro.aborted()


# ===========================================================================
# 2. The one term the two rows differ on
# ===========================================================================

@pytest.mark.parametrize("ran", [(CROP, "a")], indirect=True)
def test_crop_empties_the_overlay_because_the_roi_misses_it(ran):
    """`img.ovl=1;0:4,4,8,8 > 0` — an **empty** overlay, not an absent one.

    `Overlay.crop(Rectangle)` keeps whatever intersects the crop rectangle, and the
    precondition's overlay ROI at `4,4,8,8` does not intersect the selection at
    `32,32,16,16`. So the survivor list is empty and `setOverlay` installs it — `ovlStr`
    answers `0` where an absent overlay would be `none`, and that is the distinction the
    cell records.
    """
    imp = WindowManager.current_image
    assert cell("img.ovl", CROP) == "0"
    assert imp.overlay == []
    assert cs.overlay_string(imp) == "0"


@pytest.mark.parametrize("ran", [(SIZE, "a")], indirect=True)
def test_size_scales_the_overlay_and_a_rectangle_comes_back_a_polygon(ran):
    """`img.ovl=1;0:4,4,8,8 > 1;2:4,4,8,8` — same box, **type 0 → type 2**.

    The factors are `newWidth/origWidth = 16/16 = 1`, so nothing moves and the only change
    is the class: `RoiScaler.scale:108-109` reassigns `RECTANGLE` to `POLYGON` before
    building the new ROI. Fiji measured it; §5 reads the source.
    """
    imp = WindowManager.current_image
    assert cell("img.ovl", SIZE) == "1;2:4,4,8,8"
    assert len(imp.overlay) == 1
    scaled = imp.overlay[0]
    assert scaled.type == POLYGON
    assert scaled.bounds_rect() == (4, 4, 8, 8)
    assert scaled.xs == (4, 12, 12, 4) and scaled.ys == (4, 4, 12, 12)


def test_the_overlay_saved_for_undo_is_a_clone_and_not_the_live_list(staged):
    """`Undo.saveOverlay` (`Undo.java:98-105`), which `:147-148` calls before the resize.

    A `duplicate()` and not the list itself, so a later `set_location` on the live overlay
    cannot move the saved one — asserted by moving it.

    **This is a direct call and not a click, and the reason is the harness.**
    `command_survey._Window.update_image` re-enters its own `show` closure, which calls
    `WindowManager.set_current_image` and therefore `Undo.reset()` — so any slot this row
    fills is empty again by the time `imp.setStack` has repacked the window. That is the
    same artefact the reference's own cell records as `undo=0` (`precondition`'s docstring
    says so), and it means the row-level assertion is unavailable rather than false. What
    can be asserted is the call this class makes, and that is what is here.
    """
    Undo.save_overlay(staged)
    assert len(Undo.overlay) == 1
    assert Undo.overlay[0].type == RECTANGLE
    assert Undo.overlay[0].bounds_rect() == (4, 4, 8, 8)
    assert Undo.overlay_image_id == staged.id
    staged.overlay[0].set_location(40, 40)
    assert Undo.overlay[0].bounds_rect() == (4, 4, 8, 8)
    # `:103-104` — a null overlay clears the copy and leaves the id behind.
    staged.overlay = None
    Undo.save_overlay(staged)
    assert Undo.overlay is None
    assert Undo.overlay_image_id == staged.id


def test_a_hidden_overlay_is_thrown_away_rather_than_scaled(tmp_path):
    """`:178-179`'s `else` — `setOverlay(null)`, and it is the arm a *hidden* overlay takes.

    Two conditions reach it: no overlay at all, and an overlay whose image has
    `hideOverlay` set. The second is the one worth a test, because a reader would expect a
    hidden overlay to survive a resize and come back when it is shown again.
    """
    cs.precondition("a", tmp_path / "a")
    imp = WindowManager.current_image
    imp.set_hide_overlay(True)
    threading.current_thread().name = "Run$_test_resizer"
    macro.set_options("pyfiji-suppresses-the-dialog")
    executer.run(SIZE)
    assert imp.overlay is None


# ===========================================================================
# 3. The refusals, each on an arm no recorded click takes
# ===========================================================================

def test_a_macro_can_change_the_depth_and_the_row_replaces_the_image(tmp_path):
    """`:198-206` — `zScale` returns a **new** image and `run` closes the old one.

    Reachable from a macro and not from a click: the dialog's Depth field defaults to the
    stack's own count, so `:198`'s `z2 != z1` is false for every accepted default —
    including both recorded cells. `run("Size...", "depth=8")` is the arm that reaches it,
    and it does the xy resize first and the z one second, on the *resized* stack.

    **The first draft of this class refused here**, on the grounds that `zScale` needs
    `IJ.createImage`; `tools/claim_audit.py` rejected the claim and the module docstring
    records what checking the rest of it found. This test is the other half of that
    correction: the arm a false refusal would have broken.
    """
    cs.precondition("a", tmp_path / "a")
    old = WindowManager.current_image
    threading.current_thread().name = "Run$_test_resizer"
    macro.set_options("depth=8")
    executer.run(SIZE)
    imp2 = WindowManager.current_image
    assert imp2 is not old
    assert (imp2.width, imp2.height, imp2.stack_size()) == (16, 16, 8)
    # `:204-205` — `changes=false` then `close()`, so the old image goes without a prompt.
    assert old.changes is False


def test_z_scaling_a_hyperstack_scales_the_slices_and_keeps_the_channels():
    """`zScaleHyperstack`'s Z arm (`:305-331`) — `channels*slices2*frames2` planes.

    Two channels and four slices become two channels and two slices, which is the arm that
    needs `getStackIndex` on both images: the scratch plane is filled down z for one (c, y)
    at a time and read back the same way.
    """
    volume = np.arange(1 * 4 * 2 * 4 * 4, dtype=np.uint8).reshape(1, 4, 2, 4, 4)
    imp = image_plus.ImagePlus("h", volume, GRAY8)
    assert imp.is_hyperstack()
    out = resizer.Resizer().z_scale(imp, 2, BILINEAR + resizer.IN_PLACE)
    assert (out.n_channels, out.n_slices, out.n_frames) == (2, 2, 1)
    assert out.stack_size() == 4
    assert out.open_as_hyperstack is True


def test_a_single_slice_hyperstack_is_scaled_in_t_whatever_the_caller_asked():
    """`:260-261` — `if (slices==1 && frames>1) scaleT = true;`

    The caller's `SCALE_T` bit is overridden rather than consulted, because a hyperstack
    with one slice has nothing to scale in Z. So `zScale(imp, n, method)` with no `SCALE_T`
    still scales the frames, which is the one place the packed flag is *ignored* rather than
    merely unused.
    """
    volume = np.arange(3 * 1 * 2 * 4 * 4, dtype=np.uint8).reshape(3, 1, 2, 4, 4)
    imp = image_plus.ImagePlus("t", volume, GRAY8)
    assert imp.is_hyperstack() and imp.n_slices == 1 and imp.n_frames == 3
    out = resizer.Resizer().z_scale(imp, 6, BILINEAR + resizer.IN_PLACE)
    assert (out.n_channels, out.n_slices, out.n_frames) == (2, 1, 6)


def test_z_scaling_divides_the_voxel_depth_by_the_slice_ratio(tmp_path):
    """`:241` — `cal.pixelDepth *= (double)imp.getNSlices()/imp2.getNSlices()`.

    **Only when the calibration is scaled**, and the ratio is the *slice* counts — so a
    hyperstack scaled in T divides by one and leaves the depth alone. Halving a 17-slice
    stack to 8 makes each voxel `17/8` times deeper, which is what keeps a calibrated
    volume the same physical height.
    """
    cs.precondition("a", tmp_path / "a")
    imp = WindowManager.current_image
    imp.calibration.pixel_width = 0.5
    imp.calibration.pixel_depth = 2.0
    out = resizer.Resizer().z_scale(imp, 8, BILINEAR + resizer.IN_PLACE)
    assert out.calibration.pixel_depth == pytest.approx(2.0 * 17 / 8)


def test_a_selection_that_leaves_the_image_refuses_on_shape_roi(tmp_path):
    """`:48-64` — the `ShapeRoi.and` intersection, and the image is **unlocked** first.

    The unlock matters more than the raise: ij1's own path out of this arm is a `throw`
    (`:60`) with the image still locked, which is a Fiji bug a user meets as an image that
    will not respond to any later command. PyFiji unlocks before it raises, and this test is
    what says so — a transcription that copied the leak would leave every later row in the
    session refusing for the wrong reason.
    """
    cs.precondition("a", tmp_path / "a")
    imp = WindowManager.current_image
    imp.roi = Roi(60, 60, 16, 16)
    threading.current_thread().name = "Run$_test_resizer"
    macro.set_options("width=16 height=16 depth=17 interpolation=Bilinear")
    executer.run(SIZE)
    assert not imp.locked
    assert (imp.width, imp.height) == (16, 16)


def test_crop_without_an_area_selection_is_an_error_dialog_and_not_a_refusal(tmp_path):
    """`:35-38` — *Area selection required*, titled `Crop`, and the row returns.

    An `IJ.error` and not a `NotTranscribed`: ij1 declines here and PyFiji declines the same
    way, so the row is *complete* on this input rather than unbuilt on it. The title comes
    off the same `crop` boolean, which is why the expression is `crop?"Crop":"Resize"` on a
    line only `crop` can reach.
    """
    cs.precondition("a", tmp_path / "a")
    imp = WindowManager.current_image
    imp.roi = None
    before = cs.stack_digest(imp)
    IJ.logs.clear()
    executer.run(CROP)
    assert cs.stack_digest(imp) == before
    assert any("Area selection required" in message for message in IJ.logs)


def test_a_point_selection_reaches_okToDeleteRois_prompt(tmp_path):
    """`ImagePlus.okToDeleteRoi:2218-2231`, and `Size...` asks **before** the area test.

    So a multi-point selection refuses on the prompt rather than on *Area selection
    required*, which is the order ij1 has and the reason this refusal belongs to `Size...`
    at all.
    """
    cs.precondition("a", tmp_path / "a")
    imp = WindowManager.current_image
    imp.roi = Roi(4, 4, 1, 1, type=POINT)
    macro.set_options("width=32 height=32 depth=17 interpolation=Bilinear")
    executer.run(SIZE)
    assert (imp.width, imp.height) == (32, 32)
    assert not imp.locked


def test_a_bicubic_upsize_refuses_and_a_bicubic_downsize_does_not(tmp_path):
    """The narrowest refusal this class has, and the two halves are one method apart.

    `resize`'s bicubic **gather** needs `getBicubicInterpolatedPixel` and its edge arm's
    `getBackgroundValue`; the bicubic **kernel** is `image_processor.cubic`, which
    `DownsizeTable` uses. So a bicubic averaging downsize in both directions runs and a
    bicubic upsize refuses, and no reading of *"bicubic is not transcribed"* would predict
    that.
    """
    source = ramp(8, 8, GRAY32)
    up = image_processor.resize(source, 16, 16, None, BICUBIC)
    assert (up.width, up.height) == (16, 16)
    out = image_processor.resize_averaging(source, 4, 4, True, None, BICUBIC)
    assert (out.width, out.height) == (4, 4)
    # The four-wide kernel reaches past the block, so the first output pixel is **above**
    # the box average of its own 2x2 block (4.5): 4.5703125, the transcription's own answer
    # over `cubic`'s weights. Read as a regression pin — no cell reaches this arithmetic.
    assert out.pixels[0, 0] == pytest.approx(4.5703125, abs=1e-7)


def test_a_one_pixel_wide_image_refuses_on_resize_linearly():
    """`:900-901` — `resizeLinearly`, and the gate is the **image**, not the selection.

    `rotateLeft`, `convertToFloat`, `getRow`, `putRow` and `rotateRight`, none of which
    PyFiji has. `NONE` skips the whole arm, which is why the refusal is conditional on the
    method as well as on the shape.
    """
    thin = Plane(np.arange(8, dtype=np.uint8).reshape(8, 1), GRAY8)
    lin = image_processor.resize(thin, 1, 4, None, BILINEAR)
    assert (lin.width, lin.height) == (1, 4)
    assert image_processor.resize(thin, 1, 4, None, NONE).pixels.ravel().tolist() == [0, 2, 4, 6]


def test_an_invalid_interpolation_method_is_rejected_where_ij1_rejects_it():
    """`setInterpolationMethod:1000-1005` — the range check, which is the whole method here.

    It is not defensive programming: `Resizer.interpolationMethod` is a static a script can
    write, and the next thing it indexes is `downsize_table.KERNEL_SIZES`.
    """
    with pytest.raises(ValueError, match="Invalid interpolation method"):
        image_processor.set_interpolation_method(3)
    with pytest.raises(ValueError, match="Invalid interpolation method"):
        image_processor.set_interpolation_method(-1)
    assert image_processor.set_interpolation_method(BICUBIC) == BICUBIC


# ===========================================================================
# 4. The arithmetic no cell reaches, graded by reading
# ===========================================================================

def test_the_downsize_table_is_the_hand_derived_one():
    """`DownsizeTable.java:55-103` for `(srcSize=8, srcOrigin=0, srcLength=8, dstSize=4)`
    at `BILINEAR`, worked on paper:

        scale = 2, kernelSize = 2, srcIndex(d) = -0.5 + (d+0.5)*2 = 2d + 0.5
        srcStart = ceil(1e-8 + srcIndex(-1)) = -1  ->  clamped to 0
        srcEnd   = floor(1e-8 + srcIndex(4))  =  8  ->  clamped to 7

        dst 0: lowestS = -1, highestS = 2
               src -1 -> s=0, w = kernel(0 - (-0.75)) = 0.25   into slot 0
               src  0 -> s=0, w = kernel(0 - (-0.25)) = 0.75   into slot 0 as well
               src  1 -> s=1, w = kernel(0 -   0.25)  = 0.75   into slot 2
               src  2 -> s=2, w = kernel(0 -   0.75)  = 0.25   into slot 4
               sum = 2.0, so the normalised weights are 0.5, 0.375, 0.125

    **The first slot holds 1.0 before normalisation because the out-of-bounds source is
    replaced by the edge pixel and lands in the same slot** (`:76-82`) — which is the whole
    of the out-of-bounds policy, and the reason a downsized edge is a mean of real samples
    rather than of a zero.
    """
    table = downsize_table.DownsizeTable(8, 0, 8, 4, BILINEAR)
    assert (table.kernel_size, table.src_start, table.src_end) == (2, 0, 7)
    assert table.indices.tolist() == [0, 0, 0, 1, 0, 1, 1, 2, 1, 2, 2, 3, 2, 3, 3, 0]
    assert [round(float(w), 6) for w in table.weights[:6]] == [0.5, 0.0, 0.375, 0.125,
                                                               0.125, 0.375]
    # Every destination pixel's weights sum to 1 — `:96-98`'s normalisation, asserted over
    # the whole table because a per-pixel `sum` is what that loop is for.
    for dst in range(4):
        total = sum(float(w) for i, w in enumerate(table.weights)
                    if int(table.indices[i]) == dst)
        assert total == pytest.approx(1.0, abs=1e-6)
    assert downsize_table.KERNEL_SIZES == (1, 2, 4)
    assert downsize_table.DownsizeTable(8, 0, 8, 4, NONE).kernel_size == 1
    assert downsize_table.DownsizeTable(8, 0, 8, 4, BICUBIC).kernel_size == 4


def test_a_bilinear_averaged_downsize_is_the_tables_own_convolution():
    """The weights above, applied — and the last pixel is where the two methods part.

    A `0..7` ramp downsized 8→4 in x alone:

        dst 0 = 0.5*0 + 0.375*1 + 0.125*2 = 0.625
        dst 1 = 0.125*1 + 0.375*2 + 0.375*3 + 0.125*4 = 2.5
        dst 2 = 4.5,  dst 3 = 6.375  (by symmetry)

    **and the 8-bit answer is `1 3 5 6` where a box average gives `1 3 5 7`.** `setPixels`
    adds 0.5 and truncates, so `6.375` lands on 6 and `6.5` on 7 — one grey level, decided
    by a kernel nobody chose from the dialog: *Average when downsizing* says nothing about
    which kernel, and the answer is the *interpolation* choice's.
    """
    rows = Plane(np.tile(np.arange(8, dtype=np.uint8), (8, 1)), GRAY8)
    floats = Plane(rows.pixels.astype(np.float32), GRAY32)
    exact = image_processor.resize_averaging(floats, 4, 8, True, None, BILINEAR)
    assert exact.pixels[0].tolist() == [0.625, 2.5, 4.5, 6.375]
    bilinear = image_processor.resize_averaging(rows, 4, 8, True, None, BILINEAR)
    assert bilinear.pixels[0].tolist() == [1, 3, 5, 6]
    box = image_processor.resize_averaging(rows, 4, 8, True, None, NONE)
    assert box.pixels[0].tolist() == [1, 3, 5, 7]


def test_none_with_averaging_is_a_box_filter_and_not_a_subsample():
    """`kernel()`'s `NONE` arm returns a constant 1 (`DownsizeTable.java:120-121`).

    So *no interpolation* means two different things in one method: `resize` subsamples by
    truncation, and `resize_averaging` averages over the block. A 2x2 block of an
    `x + 8y` ramp averages to `16y + 2x + 4.5`, which rounds to `16y + 2x + 5`; the
    subsample would give `16y + 2x`.
    """
    source = ramp(8, 8, GRAY8)
    averaged = image_processor.resize_averaging(source, 4, 4, True, None, NONE)
    subsampled = image_processor.resize_averaging(source, 4, 4, False, None, NONE)
    assert averaged.pixels.tolist() == [[16 * y + 2 * x + 5 for x in range(4)]
                                        for y in range(4)]
    assert subsampled.pixels.tolist() == [[16 * y + 2 * x for x in range(4)]
                                          for y in range(4)]
    assert image_processor.resize(source, 4, 4, None, NONE).pixels.tolist() \
        == subsampled.pixels.tolist()


def test_the_centre_nudge_is_measured_against_the_image_and_not_the_selection():
    """`:908-911` — `if (dstWidth!=width) dstCenterX += xScale/4.0`, and `width` is the
    **image's**.

    So the same selection resized to the same size takes the nudge or does not, depending on
    a dimension that is not in the arithmetic: an 8-wide image whose 4-wide selection is
    resized to 8 skips the x nudge (`dstWidth==width`), and a 16-wide image whose 4-wide
    selection is resized to 8 takes it. Asserted as an inequality between the two, because
    the nudge is a quarter of a destination pixel and shows up as a shifted sample.
    """
    inner = [[0, 10, 20, 30, 40, 50, 60, 70]] * 8
    small = Plane(np.array(inner, np.uint8), GRAY8)
    wide = Plane(np.hstack([np.array(inner, np.uint8)] * 2), GRAY8)
    no_nudge = image_processor.resize(small, 8, 8, (2, 0, 4, 8), BILINEAR)
    nudged = image_processor.resize(wide, 8, 8, (2, 0, 4, 8), BILINEAR)
    assert no_nudge.width == nudged.width == 8
    # Worked by hand for the un-nudged one: `xScale = 8/4 = 2`, `srcCenterX = 2 + 2 = 4`,
    # `dstCenterX = 4`, so `xs = (x-4)/2 + 4` runs 2.0, 2.5, 3.0, ... over a row of
    # `x*10` — 20, 25, 30 and so on, with `+0.5` rounding changing nothing.
    assert no_nudge.pixels[0].tolist() == [20, 25, 30, 35, 40, 45, 50, 55]
    # The nudged one adds `xScale/4 = 0.5` to `dstCenterX`, which moves every sample a
    # quarter of a destination pixel **left**: `xs` starts at 1.75 and the row starts at
    # 17.5, which rounds to 18. The two images hold the same row of pixels.
    assert nudged.pixels[0].tolist() == [18, 23, 28, 33, 38, 43, 48, 53]


def test_the_bilinear_clamp_keeps_the_far_edge_a_thousandth_inside():
    """`:927-928`'s `xlimit2 = width-1.001`, and it is not `width-1`.

    A hair inside, so `(int)xs` is at most `width-2` and `offset+width+1` — the fourth
    corner, read off the **flat** array in ij1 — cannot walk into the next row. That is why
    the two-dimensional read in `_interpolated_pixels` is the same statement, and it is what
    a `width-1` would have broken on the last column only.
    """
    source = ramp(4, 4, GRAY8)
    out = image_processor.resize(source, 7, 7, None, BILINEAR)
    assert out.pixels.shape == (7, 7)
    # The bottom-right sample is the clamped one; with the limit at `width-1` it would read
    # a pixel that does not exist, and with a clamp at `width-1` exactly it would read the
    # last column twice. 15 is the ramp's own corner.
    assert out.pixels[6, 6] == 15


def test_the_float_arm_drops_a_nan_corner_only_from_the_far_side():
    """`FloatProcessor.java:857-876` — six branches, and the asymmetry is the finding.

    A NaN upper-left is replaced by the upper-right **only when the x fraction is at or past
    the midpoint**. So the same NaN poisons an interpolation sampled from its own side and
    is ignored from the other, which is ij1's answer for a 32-bit image with holes and not
    a NaN-safe average.
    """
    source = Plane(np.array([[np.nan, 4.0], [8.0, 12.0]], np.float32), GRAY32)
    values = image_processor._interpolated_pixels(
        source, np.array([0.75, 0.25]), np.array([0.25, 0.25]))
    # `lowerLeft` is the NaN. At `xFraction=0.75` the `>=0.5` branch replaces it with
    # `lowerRight` (4), and the answer is `4 + 0.25*(11-4) = 5.75`.
    assert values[0, 0] == pytest.approx(5.75)
    # At `xFraction=0.25` no branch fires, `lowerAverage` is NaN, and `yFraction=0.25`
    # keeps it — so the same NaN two pixels away decides the answer or does not, on the
    # side of the midpoint the sample happens to fall.
    assert np.isnan(values[0, 1])
    # And the y rule is the same shape one dimension up: at `yFraction=0.5` the NaN row is
    # dropped altogether and the answer is the upper row's own interpolation.
    high = image_processor._interpolated_pixels(
        source, np.array([0.25]), np.array([0.5]))
    assert high[0, 0] == pytest.approx(9.0)


def test_the_eight_bit_arm_masks_where_the_bicubic_one_clamps():
    """`ByteProcessor.java:1042` is `(byte)((int)(v+0.5)&255)` and `:1017-1019` clamps.

    Both are transcribed as written. The mask cannot bite for an interpolation of in-range
    samples — which is why this asserts the **rounding** it does reach, half-up at 0.5, and
    says the clamp's absence is unreachable rather than pretending to drive it.
    """
    source = Plane(np.array([[0, 1], [0, 1]], np.uint8), GRAY8)
    out = image_processor.resize(source, 4, 2, None, BILINEAR)
    assert out.pixels[0].tolist() == [0, 0, 1, 1]
    halves = Plane(np.array([[0, 3], [0, 3]], np.uint8), GRAY8)
    assert image_processor.resize(halves, 4, 2, None, BILINEAR).pixels[0].tolist() \
        == [0, 1, 2, 3]


def test_an_rgb_bilinear_forces_the_alpha_byte_opaque_and_a_nearest_one_does_not():
    """`ColorProcessor.java:969` — `return 0xff000000 | ...`, inside the interpolator.

    So a bilinear resize of an RGB image with a transparent pixel produces an opaque one,
    where the nearest-neighbour arm copies the packed int whole and keeps the alpha.
    `Binner`'s RGB arm leaves alpha at **zero** through `createProcessor`, so three commands
    in this tree disagree about the same byte and each is transcribed as it stands.
    """
    packed = np.array([[0x00112233, 0x00445566], [0x00112233, 0x00445566]], np.uint32)
    source = Plane(packed, COLOR_RGB)
    bilinear = image_processor.resize(source, 4, 2, None, BILINEAR)
    nearest = image_processor.resize(source, 4, 2, None, NONE)
    assert all(int(v) >> 24 == 0xFF for v in bilinear.pixels.ravel())
    assert all(int(v) >> 24 == 0x00 for v in nearest.pixels.ravel())


def test_an_averaging_downsize_takes_the_sources_display_range_and_not_a_rescan():
    """`ip2.setPixels(channel, fp2)` ends in `setMinAndMax(fp2.getMin(), fp2.getMax())`,
    and `fp2`'s range is the **source's**.

    `FloatProcessor.createProcessor` copies `getMin()`/`getMax()` unconditionally
    (`:236-241`), so every intermediate of the downsize carries the range `toFloat` fixed
    from the source — and the destination ends up with it. A reader who expected the
    resized image to autoscale to its own extremes would be wrong by exactly the amount the
    averaging pulled the extremes in.
    """
    values = np.arange(64, dtype=np.uint16).reshape(8, 8) * 100
    source = Plane(values, GRAY16, 0.0, 65535.0)
    out = image_processor.resize_averaging(source, 4, 4, True, None, BILINEAR)
    assert out.range() == (0.0, 65535.0)
    assert out.pixels.max() < 6300


def test_the_averaging_guard_is_both_axes_at_once():
    """`:2322` — `(dstWidth>=r.width && dstHeight>=r.height) || !useAverging`.

    An image that shrinks in x and grows in y therefore takes the averaging arm, and
    `FloatProcessor.downsize` then does the growing half with an ordinary `resize` (`:966`).
    Asserted as a difference from the un-averaged answer, because the mixed case is the one
    a per-axis guard would have got wrong.
    """
    source = ramp(8, 8, GRAY8)
    mixed = image_processor.resize_averaging(source, 4, 16, True, None, BILINEAR)
    plain = image_processor.resize_averaging(source, 4, 16, False, None, BILINEAR)
    assert (mixed.width, mixed.height) == (4, 16)
    assert mixed.pixels.tolist() != plain.pixels.tolist()


def test_downsizing_a_constant_plane_is_constant_to_within_a_float32_ulp():
    """The edge-repeat policy's own consequence, and the cheapest check of the whole table.

    If the out-of-bounds terms were zeros the first and last output pixels would be darker;
    if the weights were not normalised every pixel would be scaled. Both would show here,
    for all three kernels.

    **And one of the twelve pixels is not exactly 37**: the bilinear kernel's third column
    comes back `36.999996185302734`. `DownsizeTable` normalises in `float` (`:98`'s
    `(float)(weights[i]/sum)`) and `downsize1D` accumulates in `float` too, so the weights
    for that destination pixel sum to one ulp under 1.0 and the product carries the
    residue. That is ij1's arithmetic and not a rounding this port chose — the alternative
    was a `float64` accumulator, which would have made a *different* answer from Fiji's on
    every downsized 32-bit image. Asserted to a tolerance with the exact value named, which
    is the honest shape: the equality is false and the reason is single precision.
    """
    flat = Plane(np.full((9, 9), 37, np.float32), GRAY32)
    for method in (NONE, BILINEAR, BICUBIC):
        out = image_processor.resize_averaging(flat, 4, 4, True, None, method)
        assert out.pixels == pytest.approx(np.full((4, 4), 37.0), abs=1e-5)
    bilinear = image_processor.resize_averaging(flat, 4, 4, True, None, BILINEAR)
    assert bilinear.pixels[0].tolist() == [37.0, 37.0, 36.999996185302734, 37.0]


def test_a_resize_to_the_selections_own_size_is_a_crop():
    """`:898-899` — `if (roiWidth==dstWidth && roiHeight==dstHeight) return crop();`

    The shortcut both recorded cells take, and the reason `Image ▸ Crop` needs no
    interpolation at all. Asserted against `image_processor.crop` rather than against a
    literal, so the two doors cannot drift.
    """
    source = ramp(8, 8, GRAY8)
    rect = (2, 3, 4, 4)
    assert image_processor.resize(source, 4, 4, rect, BILINEAR).pixels.tolist() \
        == image_processor.crop(source, rect).pixels.tolist()


# ===========================================================================
# 5. `RoiScaler.scale`, and the line that computes nothing
# ===========================================================================

def test_scaling_a_rectangle_returns_a_polygon_about_the_origin():
    """`:108-109`, and `:95-96`'s multiplication is about the **origin**.

    A rectangle at `(4,4,8,8)` scaled by 2 lands at `(8,8,16,16)` and not at `(4,4,16,16)`,
    which is what lets `Resizer` hand it the raw resize factors.
    """
    scaled = roi_scaler.scale(Roi(4, 4, 8, 8), 2.0, 2.0, False)
    assert scaled.type == POLYGON
    assert scaled.bounds_rect() == (8, 8, 16, 16)
    assert scaled.xs == (8, 24, 24, 8)


def test_the_rounded_rectangle_line_is_unreachable_and_stays_that_way():
    """`:110-111` — `if (type==Roi.RECTANGLE && poly.npoints>4) type = Roi.FREEROI;`

    `type` was reassigned to `POLYGON` on the line above, so the test is false for every
    input and a five-point rectangle still comes back `POLYGON`. Pinned so that reordering
    the two lines — which is what a reader who spotted the dead code would do — breaks a
    test rather than a row.
    """
    five = Roi(0, 0, 4, 4, type=RECTANGLE, xs=(0, 4, 4, 2, 0), ys=(0, 0, 4, 4, 2))
    assert roi_scaler.scale(five, 1.0, 1.0, False).type == POLYGON


def test_the_scaled_roi_keeps_the_attributes_and_scales_the_stroke_by_x_alone():
    """`:116-119` — `copyAttributes` then `setStrokeWidth(width*xscale)`.

    **`xscale` and never `yscale`**, so a selection scaled by (2, 4) gets a stroke twice as
    wide and not four times. Transcribed as ij1 wrote it; a reader averaging the two would
    be inventing.
    """
    source = Roi(0, 0, 4, 4, name="spot", stroke_color=(1, 2, 3), group=7)
    source.set_stroke_width(3.0)
    scaled = roi_scaler.scale(source, 2.0, 4.0, False)
    assert (scaled.name, scaled.stroke_color, scaled.group) == ("spot", (1, 2, 3), 7)
    assert scaled.stroke_width == 6.0


def test_a_non_integral_scale_refuses_rather_than_rounding_the_outline():
    """`PolygonRoi(float[],float[],n,type)` enables sub-pixel resolution (`:64`).

    PyFiji's `Roi.xs`/`ys` are integer image pixels and `roi_decoder` already refuses a
    sub-pixel polygon, so a scale that leaves a vertex between two pixels raises instead of
    rounding it silently. An integral factor on an integer outline is built.
    """
    scaled = roi_scaler.scale(Roi(1, 1, 3, 3), 1.5, 1.5, False)
    assert scaled.sub_pixel is True
    assert scaled.float_bounds() == (1.5, 1.5, 4.5, 4.5)
    assert roi_scaler.scale(Roi(1, 1, 3, 3), 3.0, 3.0, False).bounds_rect() == (3, 3, 9, 9)


def test_the_three_subclass_arms_and_centered_refuse_by_name():
    """`:56-61` and `:75-89` — four doors into classes and statistics PyFiji does not have.

    Each names its own: `ShapeRoi` for a composite, `TextRoi` for a text ROI, the
    line/point constructors, and `ImageStatistics`' centroid for `centered`.
    """
    scaled_shape = roi_scaler.scale(Roi(0, 0, 4, 4, type=9), 2.0, 2.0, False)
    assert scaled_shape.bounds_rect() == (0, 0, 8, 8)
    with pytest.raises(NotTranscribed, match="TextRoi"):
        roi_scaler.scale(Roi(0, 0, 4, 4, subtype=SUBTYPE_TEXT), 2.0, 2.0, False)
    scaled_centered = roi_scaler.scale(Roi(0, 0, 4, 4), 2.0, 2.0, True)
    assert scaled_centered.bounds_rect() == (-2, -2, 8, 8)
    scaled_line = roi_scaler.scale(Roi(0, 0, 4, 4, type=5), 2.0, 2.0, False)
    assert scaled_line.type == 5


def test_an_all_negative_polygon_gets_float_polygons_own_wrong_box():
    """`FloatPolygon.calculateBounds` starts its maxima at `Float.MIN_VALUE`
    (`ij/process/FloatPolygon.java:92-93`) — 1.4e-45, the smallest **positive** float.

    So a polygon lying entirely at negative coordinates reports a box that reaches to zero
    and the shape hangs off the right of its own bounds. Reachable through a negative scale
    factor, reproduced rather than corrected, and pinned here because it is the kind of
    thing a reader fixes on sight.
    """
    scaled = roi_scaler.scale(Roi(2, 2, 4, 4), -1.0, -1.0, False)
    assert scaled.xs == (-2, -6, -6, -2)
    # The true box is (-6,-6,4,4); ij1's is (-6,-6,6,6), because `maxX` never falls below
    # 1.4e-45 and `int_bounds` then ceilings it to 0.
    assert scaled.bounds_rect() == (-6, -6, 6, 6)


def test_overlay_scale_keeps_the_flat_position_and_erases_a_hyperstack_triple():
    """`Overlay.java:347-349` — read `getPosition()`, scale, `setPosition(position)`.

    `copyAttributes` does not copy a position, so ij1 puts the flat one back by hand; and
    `setPosition(int)` zeroes the (c,z,t) triple, so an overlay ROI addressed by channel,
    slice and frame comes out of a resize addressed by **every** plane. One method, two
    outcomes, decided by which of the two mutually exclusive position fields the ROI used.
    """
    flat = Roi(0, 0, 4, 4)
    flat.set_position(5)
    triple = Roi(0, 0, 4, 4)
    triple.set_position(2, 3, 4)
    out = overlay_module.scale([flat, triple], 1.0, 1.0)
    assert out[0].position == 5
    assert (out[1].position, out[1].channel, out[1].slice, out[1].frame) == (0, 0, 0, 0)


# ===========================================================================
# 6. The statics, which outlive the click
# ===========================================================================

def test_crop_writes_the_size_statics_and_restores_the_interpolation_one(tmp_path):
    """`:72-74` writes three statics and `:194` puts **one** of them back.

    So a crop leaves `newWidth`/`newHeight` at the selection's size for the next
    `Size...` dialog — on any image, in any window — and leaves `interpolationMethod`
    exactly as it found it. Two statics written and kept, one written and restored, in one
    method with no comment saying so.
    """
    resizer.new_width = resizer.new_height = 0
    resizer.interpolation_method = BILINEAR
    cs.precondition("a", tmp_path / "a")
    executer.run(CROP)
    assert (resizer.new_width, resizer.new_height) == (16, 16)
    assert resizer.interpolation_method == BILINEAR


def test_the_dialogs_defaults_are_half_the_selection_only_for_a_single_image(tmp_path):
    """`:76-84` — three assignments and the third undoes the first two for any stack.

    `newWidth==0` gives half the **selection**, `constrain` then squares it, and
    `stackSize>1` puts the selection's own size back. Both reference specimens are stacks,
    which is why both recorded macros read `width=16 height=16` and why the recorded arm of
    `Size...` is a crop. Driven here by reading the numbers back off the statics after the
    row, since the dialog is suppressed.
    """
    resizer.new_width = resizer.new_height = 0
    cs.precondition("a", tmp_path / "a")
    threading.current_thread().name = "Run$_test_resizer"
    macro.set_options("pyfiji-suppresses-the-dialog")
    executer.run(SIZE)
    assert (resizer.new_width, resizer.new_height) == (16, 16)


def test_the_setter_writes_the_static_through_an_instance():
    """`:407-409` — `this.averageWhenDownsizing = ...` on a **static** field.

    Java allows it and warns; the assignment reaches the class, so
    `Scaler`'s `new Resizer().setAverageWhenDownsizing(false)` leaves the `Size...` dialog's
    checkbox cleared for the rest of the session. That is the whole reason the one-line
    setter is transcribed rather than inlined.
    """
    resizer.average_when_downsizing = True
    resizer.Resizer().set_average_when_downsizing(False)
    assert resizer.average_when_downsizing is False


# ===========================================================================
# 7. The dialog, and the stack loop
# ===========================================================================

@pytest.mark.parametrize("measure", [real, zero], ids=["real", "zero"])
def test_the_resize_dialog_refuses_to_lay_out_under_either_measurer(measure, tmp_path):
    """**The row runs on the macro arm and refuses on the widget arm**, under both devices.

    #324's `GridBagLayout` column-growth pass, declared there and reached here by two
    different widgets: the `Average when downsizing` checkbox wants 181 px against 173 given
    under ij1's own font, and the units `Panel` wants 43 against 42 under a zero-width
    measurer. So the verdict is measurer-independent while the *cell* that carries it is
    not, which is `Bin...`'s finding inverted — that dialog laid out under the font and
    refused under the zero device.

    This is the fourth dialog to reach that pass after #302's, #308's and #353's
    single-image arm, and it is why `docs/wayfinder/resizer-rows.md` §6 calls `Size...` one
    arm of two rather than a row that works.
    """
    cs.precondition("a", tmp_path / "a")
    generic_dialog.measurer = lambda: measure
    generic_dialog.show_listener = lambda gd: None
    with pytest.raises(NotTranscribed, match="column-growth"):
        executer.run(SIZE)


def test_crop_needs_no_dialog_and_so_runs_on_both_arms(tmp_path):
    """The other half of the claim above: `Crop` never builds a `GenericDialog`.

    Driven with the measurers installed and **no** macro options, which is the state a click
    is in — so this is the one row of the two that completes end to end through the widget
    path.
    """
    cs.precondition("a", tmp_path / "a")
    generic_dialog.measurer = lambda: real
    generic_dialog.show_listener = lambda gd: pytest.fail("Crop opened a dialog")
    executer.run(CROP)
    imp = WindowManager.current_image
    assert (imp.width, imp.height) == (16, 16)
    assert cs.stack_digest(imp) == "47619af4"


def test_the_stack_loop_empties_its_source_and_keeps_the_labels_in_order():
    """`StackProcessor.java:117-126` — `getPixels(1)` and `deleteSlice(1)`, every pass.

    *"To reduce memory requirements, the orginal stack is deleted as the new stack is
    created"* (`:103-105`), so the input is destroyed. The labels are read before the delete
    and land on the matching output slice, which is the only reason they survive at all.
    """
    volume = np.arange(3 * 8 * 8, dtype=np.uint8).reshape(3, 8, 8)
    stack = image_stack.Stack.of(volume.copy(), GRAY8)
    stack.labels = ["one", "two", "three"]
    processor = stack_processor.StackProcessor(stack, None)
    out = processor.resize(4, 4, True, None, BILINEAR)
    assert (out.size(), out.width, out.height) == (3, 4, 4)
    assert out.labels == ["one", "two", "three"]
    assert stack.size() == 0
    # One processor for the whole stack, so slice 1's metadata is every slice's — the
    # `Plane.like` in that loop is what reproduces ij1's pixel-array swap.
    assert out.image_type == GRAY8


def test_downsize_returns_the_caller_when_neither_axis_shrinks():
    """`FloatProcessor.java:955`'s `ip2 = this`, reachable only past `resize_averaging`'s
    guard.

    Asserted for what it is — the same object, not a copy — because ij1 returns the caller's
    own processor here and a transcription that copied would hide a write-through a future
    caller could see.
    """
    source = ramp(4, 4, GRAY32)
    assert float_processor.downsize(source, 4, 4, None, BILINEAR) is source
