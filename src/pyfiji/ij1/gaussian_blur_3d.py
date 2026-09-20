"""TRANSCRIPTION — ij/plugin/GaussianBlur3D.java, the whole class.

Six methods of a hundred and nineteen lines, backing one row:
`Process ▸ Filters ▸ Gaussian Blur 3D...`. Findings in
`docs/wayfinder/gaussian-blur-3d-rows.md`
([#366](https://github.com/aseeber/PyFiji/issues/366)).

THE TWO HALVES GO THROUGH DIFFERENT DOORS, AND ONLY ONE OF THEM IS `GaussianBlur`
=================================================================================

`blur` is a disjunction and a test, and they reach different classes:

    if (sigmaX>0.0 || sigmaY>0.0)   ->  stack.getProcessor(i), GaussianBlur.blurGaussian
    if (sigmaZ>0.0)                 ->  blurZ, which never asks for a processor at all

The first half is `ij.plugin.filter.GaussianBlur`, which this port has had since
[#87](https://github.com/aseeber/PyFiji/issues/87) and which `gaussian_blur.py` grades
against its own reference. This ticket added none of it.

The second half pulls a `w × 1 × d` slab of **floats** out of the stack with
`ImageStack.getVoxels`, wraps it in one `FloatProcessor`, blurs along that processor's
`y` axis with `blur1Direction` and pushes it back with `setVoxels` — so a z blur's
arithmetic is `ImageStack`'s and not `ImageProcessor`'s, and **the port had neither
method**. `image_stack.get_voxels` and `image_stack.set_voxels` are what this row cost,
and they are two of ij1's methods rather than two of this module's helpers: `setVoxels`
clamps and rounds in `float` where `setVoxel` does it in `double`, its 24-bit channel arm
has no clamp at all, and its out-of-bounds answer is the opposite of `getVoxels`' — a
dropped write against a raise. The reference's `voxels` group is 509 cells of those four
arms.

ONE `FloatProcessor`, BUILT ONCE, AND THAT IS NOT AN OPTIMISATION
=================================================================

`blurZ`'s loop is

    zpixels = stack.getVoxels(0, y, 0, w, 1, d, zpixels, channel);   # :72
    if (fp==null) fp = new FloatProcessor(w, d, zpixels);            # :73-74
    gb.blur1Direction(fp, sigmaZ, accuracy, false, 0);               # :76
    stack.setVoxels(0, y, 0, w, 1, d, zpixels, channel);             # :77

`fp` is built on the first row and never rebuilt, so it stays aliased to the array the
first `getVoxels` returned. Every row after the first is blurred **only because
`getVoxels` refills its argument in place** (`ImageStack.java:461-462` reallocates on a
null or a wrong length, and `w*1*d` never changes inside the loop). A `get_voxels` that
returned a fresh array each call would leave `fp` on row 0's buffer: `blur1Direction`
would re-blur row 0 for ever and `set_voxels` would write back the unblurred slab it had
just fetched, so every row but the first would come out untouched. That is a reference
argument holding up the pixels, not the speed, and
`docs/wayfinder/gaussian-blur-3d-rows.md` §4 counts what deleting it moves.

A SUB-VOLUME SHARES ITS PIXELS WITH THE IMAGE, WHICH IS HOW THE HYPERSTACK ARM WORKS
====================================================================================

`getVolume` builds a **new** `ImageStack` out of `stack1.getProcessor(n)`, and
`addSlice(String, ImageProcessor)` stores that processor's own array (`:120`). So the
volume is a second index over the same pixels, `blurZ` writes through it, and
`blurHyperStackZ` never puts anything back — there is no write-back statement in it
because there is nothing to write back. Measured: the reference's `hyper` group records
`volume.same` against the parent stack's slice and it is `true` on every case.

`nVolumes` at `:87` is assigned and never read; it is absent here rather than kept as a
comment-shaped stub. `getVolume`'s `nSlices==1` arm **rebinds its own `t` parameter**
(`:106`) and so ignores the one it was passed, which is ij1's and is transcribed.

WHAT THIS MODULE DOES NOT CARRY
===============================

Two statements, and neither is this class's to answer.

* **`IJ.showTime`** (`:21`) reaches `ij.show_time`, which is the status bar's edge and is
  where `filters3d.Filters3D.run` already stops (`filters3d.py:343`). `imp.startTiming()`
  has no counterpart on this port's `ImagePlus` at all — ADR 0007 keeps no clock on the
  image — so the elapsed time comes from `time.monotonic()` here, exactly as the five
  `Process ▸ Filters` rows above it take it.
* **`imp.updateAndDraw()`** (`:56`) is `image_plus.update_and_draw`, which is a repaint on
  an image that may have no window. It is called, and it is a no-op without one, which is
  ij1's own behaviour on a JVM with no `ImageJ` instance.

Everything else is below. `IJ.error`'s composite refusal (`:14`) is a real refusal of
ij1's own and not a `NotTranscribed`: this class declines the image, so the port declines
it by the same message through the same door.
"""
from __future__ import annotations

import time

from pyfiji.ij1 import generic_dialog, image_processor, image_stack
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import GRAY32
from pyfiji.ij1.image_processor import Plane
from pyfiji.ij1.window_manager import WindowManager

#: `private static double xsigma=2, ysigma=2, zsigma=2;` (`:9`) — one list rather than
#: three module globals so that `show_dialog`'s three-field read is ij1's indexed loop and
#: not three rebinds, which is `filters3d._radius`' shape for `Filters3D`'s three radii.
#:
#: They are statics, so a cancelled dialog leaves the previous run's numbers and an OK
#: changes what the row offers next time. The reference's `statics` group records the
#: three initialisers and its `dialog` group resets to them between every case.
_sigma = [2.0, 2.0, 2.0]


def _accuracy(bit_depth: int) -> float:
    """`(imp.getBitDepth()==8||imp.getBitDepth()==24)?0.002:0.0002` — `:47` and `:62`.

    The same expression twice over two different subjects: `:47` asks the **ImagePlus**
    and `:62` asks the **ImageStack**, which is a distinction with no difference here
    because `getVolume`'s sub-volume takes its depth from the slices it was given.

    Not `gaussian_blur.accuracy_for`, which reads a `Plane`'s image type and is
    `blurGaussian`'s own two-argument overload (`GaussianBlur.java:163`). The two agree on
    every specimen; they are separate because ij1 writes them separately and because
    `COLOR_256` is an 8-bit image type whose `getBitDepth()` is 8, so a lookup through the
    image type would have had to say so twice.
    """
    return 0.002 if bit_depth in (8, 24) else 0.0002


def blur(imp, sigma_x: float, sigma_y: float, sigma_z: float) -> None:
    """`public static blur(ImagePlus, double, double, double)`, GaussianBlur3D.java:38-58.

    The one entry point that is not the row: `ij.plugin.Duplicator`'s callers aside, this
    is what a macro reaches through `run("Gaussian Blur 3D...", …)` and what `run` calls.

    **The x/y half hands each slice's own processor to `blurGaussian`**, and the write-back
    is the aliasing `ImageStack.getProcessor` already has — ij1 builds a fresh processor
    over the slice's array (`ImageStack.java:316-325`) and throws it away again, keeping
    only what it wrote into that array. `Stack.get_processor` shares the array for the same
    reason, so `blur_gaussian`'s in-place `set_pixels` lands in the stack. The returned
    `Plane` carries the display range and is discarded here, which is ij1 discarding its
    processor.

    **The disjunction at `:41` is not the conjunction inside `blurFloat`.** One positive
    sigma is enough to enter this half, and `blurFloat` then skips whichever direction is
    zero (`GaussianBlur.java:206-209`). So `(0, 2, 0)` runs one pass and `(0, 0, 2)` runs
    none, and both are in the reference's `blur` group.

    **`NaN` enters neither half**, because `NaN>0.0` is false. That is reachable from the
    dialog — see `GaussianBlur3D.show_dialog` — and the reference's `row` group drives it.
    """
    from pyfiji.ij1 import gaussian_blur

    imp.delete_roi()                                              # :39
    stack = image_stack.stack_of(imp)                             # :40
    if sigma_x > 0.0 or sigma_y > 0.0:                            # :41
        gb = gaussian_blur.GaussianBlur()                         # :42
        # `stack.getProcessor(1).getNChannels()` — 3 for an RGB stack and 1 otherwise, and
        # it is read off the **stack** rather than the image, so a one-slice stack answers
        # the same way.
        channels = image_processor.get_n_channels(stack.get_processor(1))    # :43
        gb.set_n_passes(channels * imp.stack_size())              # :44
        for i in range(1, imp.stack_size() + 1):                  # :45
            plane = stack.get_processor(i)                        # :46
            accuracy = _accuracy(imp.bit_depth())                 # :47
            gb.blur_gaussian(plane, sigma_x, sigma_y, accuracy)   # :48
    if sigma_z > 0.0:                                             # :51
        if imp.is_hyperstack():                                   # :52
            blur_hyper_stack_z(imp, sigma_z)                      # :53
        else:
            blur_z(stack, sigma_z)                                # :55
        imp.update_and_draw()                                     # :56


def blur_z(stack, sigma_z: float) -> None:
    """`private static blurZ(ImageStack, double)`, GaussianBlur3D.java:60-81.

    The z pass, entire. `new FloatProcessor(w, d, zpixels)` is `w` wide and `d` tall, so
    the slab's row index is `z` and `blur1Direction(..., false, 0)` — `xDirection` false —
    blurs down the columns, which is along the stack. A `Plane` over a `(d, w)` **view** of
    the one-dimensional slab is that processor: reshaping a contiguous array is a view, so
    the write lands in the array `set_voxels` is about to read.

    `showProgress(false)` at `:67` is why no pass of this loop reports anything, and it is
    also why `setNPasses` is never called on this instance: `_show_progress` returns before
    it divides, so the count it would have divided by is unread.

    **`getNChannels` is asked of slice 1 and the answer drives the inner loop**, so an RGB
    stack makes three passes per row through `getVoxels(..., channel)` and `setVoxels(...,
    channel)` — the two overloads that exist for nothing else. The alpha byte survives,
    because the channel arm rebuilds the packed pixel from the one it just read
    (`ImageStack.java:596-602`).
    """
    from pyfiji.ij1 import gaussian_blur

    gb = gaussian_blur.GaussianBlur()                             # :61
    accuracy = _accuracy(stack.bit_depth)                         # :62
    w, h, d = stack.width, stack.height, stack.size()             # :63
    zpixels = None                                                # :64
    fp = None                                                     # :65
    # `:66` and `:80` are `IJ.showStatus("Z blurring")` and `IJ.showStatus("")`, and `:70`
    # an `IJ.showProgress(y, h-1)` per row. The status bar's edge, as above.
    gb.show_progress(False)                                       # :67
    channels = image_processor.get_n_channels(stack.get_processor(1))        # :68
    for y in range(h):                                            # :69
        for channel in range(channels):                           # :71
            zpixels = stack.get_voxels(0, y, 0, w, 1, d, zpixels, channel)   # :72
            if fp is None:                                        # :73
                fp = Plane(zpixels.reshape(d, w), GRAY32)         # :74
            gb.blur_1_direction(fp.pixels, sigma_z, accuracy, False, 0,
                                (0, 0, w, d))                     # :76
            stack.set_voxels(0, y, 0, w, 1, d, zpixels, channel)  # :77


def blur_hyper_stack_z(imp, zsigma: float) -> None:
    """`private static blurHyperStackZ(ImagePlus, double)`, GaussianBlur3D.java:83-100.

    One `blurZ` per volume, and a volume is one channel of one time point. `:87`'s
    `nVolumes` is dead and absent.

    **The `slices==1` arm passes `1` for the time point and means it** (`:90`): the volume
    `getVolume` returns in that case is the *frames* of channel `c`, because that arm
    ignores the argument and walks `t` itself. So a 1-slice hyperstack blurs along time,
    which is the only thing a z blur can mean when there is no z.
    """
    channels = imp.n_channels                                     # :84
    slices = imp.n_slices                                         # :85
    time_points = imp.n_frames                                    # :86
    for c in range(1, channels + 1):                              # :88
        if slices == 1:                                           # :89
            blur_z(get_volume(imp, c, 1), zsigma)                 # :90-91
        else:
            for t in range(1, time_points + 1):                   # :93
                blur_z(get_volume(imp, c, t), zsigma)             # :94-95


def get_volume(imp, c: int, t: int):
    """`private static getVolume(ImagePlus, int, int)`, GaussianBlur3D.java:102-117.

    A second index over the same pixels. `new ImageStack(w, h)` has no bit depth until its
    first slice arrives (`image_stack._bit_depth`'s `None`), and
    `add_slice_processor` is what decides it — which is `addSlice(String, ImageProcessor)`
    at `:108` and `:113` doing the same thing.

    **`t` is rebound by the `nSlices==1` arm's own loop** (`:106`), so the argument is read
    on one arm and written on the other. Transcribed rather than tidied: a reader who
    renamed the loop variable would have made `blurHyperStackZ`'s `getVolume(imp, c, 1)`
    mean something it does not.

    The slices are `stack1.get_processor(n)`, which share the image's arrays, so the stack
    this returns is not a copy and nothing needs putting back.
    """
    stack1 = image_stack.stack_of(imp)                            # :103
    stack2 = image_stack.Stack(imp.width, imp.height, None)       # :104
    if imp.n_slices == 1:                                         # :105
        for t in range(1, imp.n_frames + 1):                      # :106
            n = imp.stack_index(c, 1, t)                          # :107
            stack2.add_slice_processor(stack1.get_processor(n))   # :108
    else:
        for z in range(1, imp.n_slices + 1):                      # :111
            n = imp.stack_index(c, z, t)                          # :112
            stack2.add_slice_processor(stack1.get_processor(n))   # :113
    return stack2                                                 # :116


class GaussianBlur3D:
    """`public class GaussianBlur3D implements PlugIn` (`:8`).

    A `PlugIn` and not a `PlugInFilter`, so `executer` calls `run(arg)` directly: this row
    meets no *Process Stack?* dialog and no `setup` flag word, and it reads the stack
    itself. `IJ_Props.txt:333`'s
    `filters11="Gaussian Blur 3D...",ij.plugin.GaussianBlur3D` is the string a reader will
    search for.

    Instance state is none — the three sigmas are the module's statics — so the object
    exists only because ADR 0008's protocol wants a `run(arg)` to call.
    """

    def run(self, arg: str) -> None:
        """run, GaussianBlur3D.java:11-22.

        **The refusal comes before the dialog** (`:13-16`), so a composite whose channel
        count equals its stack size is never asked for sigmas. And it is that exact
        conjunction rather than `isComposite()` alone: a composite with slices *as well as*
        channels goes through, which the reference's `composite` group drives both sides
        of — `6c1z` refuses and `3c2z` blurs.

        **`startTiming` is after the dialog** (`:19`), so the reported time excludes how
        long the user spent deciding.
        """
        imp = WindowManager.current_image                         # :12, `IJ.getImage()`
        if imp is None:
            # `IJ.getImage()`'s null arm ends ij1's process; `ij.IJ.get_image`'s docstring
            # has the account of why PyFiji returns instead.
            IJ.no_image()
            return
        if imp.composite and imp.n_channels == imp.stack_size():  # :13-16
            IJ.error("3D Gaussian Blur", "Composite color images not supported")
            return
        if not self.show_dialog():                                # :17-18
            return
        started = time.monotonic()                                # :19
        blur(imp, _sigma[0], _sigma[1], _sigma[2])                # :20
        # `:21` — `IJ.showTime(imp, imp.getStartTime(), "", imp.getStackSize())`, whose
        # empty prefix leaves the status bar reading just the time and the rate.
        IJ.show_time(imp, time.monotonic() - started, "", imp.stack_size())

    def show_dialog(self) -> bool:
        """showDialog, GaussianBlur3D.java:24-36 — three numeric fields, one decimal place.

        The fields are read back in the order they were added, which is `GenericDialog`'s
        positional queue: swapping two `addNumericField` calls would silently swap two
        sigmas.

        **It never tests `gd.invalidNumber`, and that is safe for a measurable reason.**
        Under macro options `getNextNumber` answers
        `Macro.getValue(macroOptions, label, defaultText)` and the default text is the
        number `addNumericField` was given — which is the static. So an options string
        naming **no** key is exactly a click on the three defaults, and one naming two of
        three leaves the third where it was. The only way to reach a `NaN` sigma is to name
        a key and give it something that is not a number, and `NaN>0.0` is false in both
        halves of `blur`, so that one macro blurs nothing at all. The reference's `dialog`
        group has all seven strings and its `row` group drives the `NaN` one end to end.
        """
        gd = generic_dialog.GenericDialog("3D Gaussian Blur")      # :25
        gd.add_numeric_field("X sigma:", _sigma[0], 1)             # :26
        gd.add_numeric_field("Y sigma:", _sigma[1], 1)             # :27
        gd.add_numeric_field("Z sigma:", _sigma[2], 1)             # :28
        gd.show_dialog()                                           # :29
        if gd.was_canceled:                                        # :30-31
            return False
        for i in range(3):                                         # :32-34
            _sigma[i] = gd.get_next_number()
        return True                                                # :35


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------
#
# One label and no argument: `IJ_Props.txt:333`'s value has no parenthesised argument, so
# `run("")` is the live path and `MENU_ANY_ARGUMENT` is not owed.
#
# **No `BUILT_LABELS`**, because one label is nothing to disambiguate —
# `tests/test_command_registry.py`'s `_multi_label_modules` is where that rule lives, and
# `stack_statistics.py` is the precedent.
#
# **No `MENU_GAPS`**, because the row runs. `MENU_GAPS` is the unbuilt declaration
# (`executer.py:1422`, `:1542`), so a landing that builds the row omits it.
MENU_ROWS = {"Gaussian Blur 3D...": ""}                            # IJ_Props.txt:333
MENU_COMMAND = GaussianBlur3D
