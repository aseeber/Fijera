"""TRANSCRIPTION — ij/plugin/Filters3D.java, and `Process ▸ Filters`' five 3D rows.

    Mean 3D...       arg `mean`,   MEAN=10
    Median 3D...     arg `median`, MEDIAN=11
    Minimum 3D...    arg `min`,    MIN=12
    Maximum 3D...    arg `max`,    MAX=13
    Variance 3D...   arg `var`,    VAR=14

One class, one dialog, one static. The arithmetic is `stack_processor`'s and
`array_util`'s; this file is the dispatch, the threading, the dialog and the three
output-type decisions. Findings in `docs/wayfinder/filters3d.md` (#88).

THE ROW RUNS, AND THAT IS THE FIRST TIME FOR A `Process ▸ Filters` ROW
=====================================================================

`Filters3D implements PlugIn` and its `run(String arg)` is `IJ.getImage`, a
`GenericDialog` with three numeric fields, and a call. No `PlugInFilter`, so no
`PlugInFilterRunner` — which is what `Find Maxima...`, `Tiff...` and `Gaussian Blur...`
all still wait on (`executer.MECHANISM_GAPS`). ADR 0008's protocol fits as it fits
`Image Calculator...`, and these five rows are the first filters in PyFiji a click
reaches end to end.

smFRETanalyzer does not click. It calls the public static once:
`Filters3D.filter(image.getStack(), Filters3D.MEAN, 1, 1, backgroundAverageNFrames)`,
which skips the dialog and every `ImagePlus` question below.

THE THREAD COUNT IS THE CHUNK DIVISOR, AND IT REACHES NO PIXEL
==============================================================

`filter` reads `Prefs.getThreads()` into `n_cpus` (`:99`) and computes
`dec = ceil(depth / n_cpus)` (`:102`); thread `k` then filters slices
`[dec*k, dec*(k+1))` (`:109`) and the loop runs `k < n_cpus` (`:108`). So the boundaries
move with a preference — and because `dec * n_cpus >= depth` by construction, the chunks
always cover the stack, and because every thread reads only the **input** and writes only
its own slices of the **output**, the pixels cannot depend on where the boundaries fell.

The reference's `threads` group is what turns that argument into evidence: the same filter
at 1, 2, 3, 5, 9 and 24 threads comes back byte-identical, on three specimens and three
statistics. So this transcription runs the chunks **in one thread**, in order, and the
thread count survives only as an argument that decides the chunking — recorded, asserted,
and unable to move a number. ADR 0009 gives PyFiji one worker thread per command; spawning
`Prefs.getThreads()` more inside it would buy a divergence risk and nothing else.

`showProgress` is where the thread count *is* visible. `filter3D` reports progress only in
the chunk whose `zmin` is 0, and against that chunk's own `zmax`
(`StackProcessor.java:289`), so a 24-thread filter of a 240-slice stack fills the progress
bar after ten slices and then sits there. Reproduced.

THREE OUTPUT-TYPE DECISIONS, ONE OF WHICH IS NOT THE INPUT'S
============================================================

    MEAN/MEDIAN/MIN/MAX   `ImageStack.create(w, h, d, stackorig.getBitDepth())` (`:94`)
    VAR                   `ImageStack.create(w, h, d, 32)` (`:92`) — **always 32-bit**,
                          because the variance of 8-bit data does not fit in 8 bits and
                          because `getVariance`'s own arithmetic can return a negative
                          number (see `array_util`).
    MAXLOCAL              nothing. The `if` at `:90` lists five constants and `MAXLOCAL`
                          is not one of them, so `res` is never assigned and `filter`
                          returns **null** — measured, three reference rows. The switch in
                          `filter3D` *does* have a `MAXLOCAL` arm, so the sixth filter is
                          reachable one layer down and not from here.

WHAT IS NOT HERE
================

`filterHyperstack` (`:119-138`) refuses by name. It needs `ChannelSplitter.split` and
`RGBStackMerge.mergeHyperstacks`, which builds a `CompositeImage` — that is
[#90](https://github.com/aseeber/PyFiji/issues/90)'s class, not this ticket's, and a
multi-channel stack is a different question from a movie. Its `getNDimensions()>4`
refusal and its single-channel shortcut are transcribed, because both are decisions this
file can make.
"""
from __future__ import annotations

import math
import time

import numpy as np

from pyfiji.ij1 import generic_dialog, image_processor, image_stack
from pyfiji.ij1 import prefs, stack_processor
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, ImagePlus
from pyfiji.ij1.window_manager import WindowManager

#: `Filters3D.java:16` — `public final static int MEAN=10, MEDIAN=11, MIN=12, MAX=13,
#: VAR=14, MAXLOCAL=15`. The same six `stack_processor` re-exports, and the numbering
#: starts at 10 rather than 0 so that `RankFilters`' constants (0-4) cannot be passed here
#: by accident.
MEAN, MEDIAN, MIN, MAX, VAR, MAXLOCAL = 10, 11, 12, 13, 14, 15

#: The five `filter`'s own `if` admits (`:90`), which is **not** the six `filter3D`
#: switches on. `MAXLOCAL` is the difference and `filter` returns null for it.
FILTERS = frozenset({MEAN, MEDIAN, MIN, MAX, VAR})

#: `run(String arg)`'s six-way dispatch (`:22-38`), as a table. The name is the dialog's
#: title, and it is **not** the menu label: the row reads `Mean 3D...` and the dialog says
#: `3D Mean`.
ARGUMENTS: dict[str, tuple[str, int]] = {
    "mean": ("3D Mean", MEAN),
    "median": ("3D Median", MEDIAN),
    "min": ("3D Minimum", MIN),
    "max": ("3D Maximum", MAX),
    "var": ("3D Variance", VAR),
}

#: `IJ_Props.txt`'s `filters12` to `filters16`, label to argument. A separate table from
#: `ARGUMENTS` above rather than a third field of it, because the two say different things
#: and only look alike: `ARGUMENTS` is `run`'s own `if/else` chain and its strings are
#: **dialog titles**, this is the props file's five lines and its strings are **menu
#: labels**. `Mean 3D...` opens a dialog headed `3D Mean`, and deriving either from the
#: other would be a pun on the word order.
ROWS: dict[str, str] = {
    "Median 3D...": "median",       # filters12 — and it is declared before the mean
    "Mean 3D...": "mean",           # filters13
    "Minimum 3D...": "min",         # filters14
    "Maximum 3D...": "max",         # filters15
    "Variance 3D...": "var",        # filters16
}

#: `private static float xradius = 2, yradius = 2, zradius = 2` (`:17`) — **static**, so
#: the three radii persist across runs and across the five rows. A user who filters with
#: z=30 and then opens `Median 3D...` is offered 30. Not a preference: nothing writes them
#: to `IJ_Prefs.txt`, so they reset when Fiji restarts. Held on the module for the same
#: reason ij1 holds them on the class.
_radius = [2.0, 2.0, 2.0]


class NotTranscribed(RuntimeError):
    """A branch of `Filters3D` PyFiji has not built, named rather than approximated.

    ADR 0008's rule: a transcription that guesses is worse than one that stops. The only
    raiser is `filter_hyperstack`.
    """


def filter(stack: image_stack.Stack, which: int, vx, vy, vz,   # noqa: A001
           threads: int | None = None) -> image_stack.Stack | None:
    """filter, Filters3D.java:75-117 — the public static, and smFRETanalyzer's one call.

    Returns a **new** stack, or `None` for a filter outside `FILTERS`.

    **It is not pure for RGB.** `stackorig.getBitDepth()==24` sends the work to
    `filter_rgb`, which splits with `keepSource=false` and so deletes every slice of the
    stack it was given. Every row of the reference's `rgb` group records `insize` after
    the call, and it is 0.

    `threads` stands in for `Prefs.getThreads()` and defaults to it. It decides the chunk
    boundaries and nothing else — see the module docstring — so it is an argument here
    rather than a read, which is what lets the `threads` group drive six values in one
    process.
    """
    if stack.bit_depth == 24:                                # :77-78
        return filter_rgb(stack, which, vx, vy, vz, threads)

    width, height = stack.width, stack.height                # :85-86
    depth = stack.size()                                     # :87
    if which not in FILTERS:                                 # :90
        # `res` stays null and `:116` returns it. Not an error and not an empty stack —
        # a null, which a Java caller then dereferences.
        return None

    out = image_stack.create(width, height, depth,           # :91-94
                             32 if which == VAR else stack.bit_depth)
    IJ.show_status("3D filtering...")                        # :95
    n_cpus = prefs.get_threads() if threads is None else int(threads)   # :99
    # `if n_cpus else 0` guards a value `Prefs.getThreads()` cannot return — its own
    # `threads<1` arm makes 1 the floor. ij1 at 0 would take `ceil(depth/0)` to Infinity
    # and allocate `new Thread[0]`, so it would filter nothing; Python would raise. Both
    # answers are unreachable and this one does not need a traceback to say so.
    dec = int(math.ceil(depth / n_cpus)) if n_cpus else 0     # :102

    # `:103-114` — `n_cpus` threads, each taking chunks off an `AtomicInteger` while
    # `k < n_cpus`. With one chunk per thread the queue hands out `k = 0..n_cpus-1` once
    # each whatever the interleaving, so the loop below is the whole of it. See the module
    # docstring on why this is a loop rather than a thread pool.
    processor = stack_processor.StackProcessor(stack)         # :107
    for k in range(n_cpus):                                  # :108
        processor.filter3D(out, vx, vy, vz, dec * k, dec * (k + 1), which)   # :109
    return out                                               # :116


def filter_rgb(stack: image_stack.Stack, which: int, vx, vy, vz,
               threads: int | None = None) -> image_stack.Stack:
    """filterRGB, Filters3D.java:140-146 — three channels through the same `filter`.

    Two things it does that a reading of the four lines would not predict, both measured:

    * **It empties its argument.** `splitRGB(rgb_in, false)` deletes slice 1 once per
      slice, so `rgb_in.size()` is 0 when this returns. The three channel stacks are then
      emptied in turn by `mergeStacks(..., false)`.
    * **The alpha byte does not survive.** `ColorProcessor.setRGB` writes
      `0xff000000 | r<<16 | g<<8 | b` (`ColorProcessor.java:578`), so a voxel that came in
      with alpha 0 goes out opaque. `Gaussian Blur...` keeps it, because
      `ColorProcessor.setPixels` writes one channel at a time through `resetMask` — two
      RGB filters in the same menu, two answers about the same byte.

    A `VAR` of an RGB stack therefore filters each channel to **32-bit** and then merges
    three float stacks back through `getPixels`' `convertToByte` arm. That is ij1's, and
    `filters3d.md` §5 has what it costs.
    """
    channels = split_rgb(stack, False)                       # :141
    red = filter(channels[0], which, vx, vy, vz, threads)    # :142
    green = filter(channels[1], which, vx, vy, vz, threads)  # :143
    blue = filter(channels[2], which, vx, vy, vz, threads)   # :144
    return merge_stacks(red, green, blue, False)             # :145


def split_rgb(rgb: image_stack.Stack, keep_source: bool) -> list[image_stack.Stack]:
    """ChannelSplitter.splitRGB, ChannelSplitter.java:122-149.

    `keep_source=False` walks `slice` at 1 forever and calls `deleteSlice(1)` each time
    (`:131, 139, 141-142`), so it consumes the stack: `inc = keepSource?1:0` is the whole
    mechanism, and it is one character away from being harmless.

    The three results are `new ImageStack(w,h)` with byte arrays added, so their bit depth
    is **derived** — 8 — and their colour model is the default grey ramp, which is what
    makes `mergeStacks`' three `isInvertedLut()` tests false on this path.
    """
    width, height = rgb.width, rgb.height                    # :123-124
    out = [image_stack.Stack(width, height, GRAY8) for _ in range(3)]   # :125-127
    slice_index = 1                                          # :130
    inc = 1 if keep_source else 0                            # :131
    n = rgb.size()                                           # :132
    for i in range(1, n + 1):                                # :133
        IJ.show_status(f"{i}/{n}")                           # :134
        r, g, b = get_rgb(rgb.get_processor(slice_index))     # :138-140
        slice_index += inc                                   # :139
        if not keep_source:                                  # :141-142
            rgb.delete_slice(1)
        out[0].add_slice(r)                                  # :143
        out[1].add_slice(g)                                  # :144
        out[2].add_slice(b)                                  # :145
        IJ.show_progress(i / n)                              # :146
    return out


def get_rgb(plane) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """ColorProcessor.getRGB, ColorProcessor.java:527-538 — the three colour bytes.

    The alpha byte is not among them, which is where it is lost: `getChannel(4)` exists
    (`:547-557`) and nothing on this path calls it.
    """
    packed = np.asarray(plane.pixels, dtype=np.uint32)
    return ((packed >> 16 & 0xFF).astype(np.uint8),          # :531
            (packed >> 8 & 0xFF).astype(np.uint8),           # :532
            (packed & 0xFF).astype(np.uint8))                # :533


def set_rgb(red, green, blue) -> np.ndarray:
    """ColorProcessor.setRGB, ColorProcessor.java:575-579 — and the alpha is a literal.

    `0xff000000 | ((R[i]&0xff)<<16) | ((G[i]&0xff)<<8) | B[i]&0xff`. Every merged voxel is
    opaque, whatever the source was.
    """
    return (np.uint32(0xFF000000)
            | (red.astype(np.uint32) << 16)
            | (green.astype(np.uint32) << 8)
            | blue.astype(np.uint32))


def merge_stacks(red: image_stack.Stack, green: image_stack.Stack,
                 blue: image_stack.Stack, keep: bool) -> image_stack.Stack:
    """RGBStackMerge.mergeStacks, RGBStackMerge.java:361-403 — the four-argument static
    and the seven-argument instance method it delegates to in one line.

    `w`, `h` and `d` come from **red** alone (`:363`), so a green stack of another size
    would be read out of bounds rather than rejected. `Filters3D` never makes one.

    The three `isInvertedLut()` tests (`:374-376`) are evaluated on slice 1 **before** the
    loop and are false on this path: `splitRGB`'s stacks carry the default grey ramp. The
    `invert` they guard (`:442-448`) is worth reading anyway, because it looks wrong and
    is not — `(byte)(255-pixels2[i]&255)` is `(255 - signed) & 255`, and `511 - v` is
    congruent to `255 - v` modulo 256, so the signed byte cancels out.
    """
    width, height, depth = red.width, red.height, red.size()          # :363
    out = image_stack.Stack(width, height, COLOR_RGB)                 # :367
    inc = max(depth // 10, 1)                                         # :368-369
    slice_index = 1                                                   # :371
    for i in range(1, depth + 1):                                     # :378
        r = _merge_pixels(red, slice_index)                           # :380
        g = _merge_pixels(green, slice_index)                         # :381
        b = _merge_pixels(blue, slice_index)                          # :382
        out.add_slice(set_rgb(r, g, b))                               # :386, :394
        if keep:                                                      # :387-388
            slice_index += 1
        else:                                                         # :389-392
            red.delete_slice(1)
            if green is not red:
                green.delete_slice(1)
            if blue is not red and blue is not green:
                blue.delete_slice(1)
        if i % inc == 0:                                              # :395
            IJ.show_progress(i / depth)
    IJ.show_progress(1.0)                                             # :396
    return out                                                        # :402


def _merge_pixels(stack: image_stack.Stack, n: int) -> np.ndarray:
    """RGBStackMerge.getPixels, RGBStackMerge.java:424-440 — the type dispatch.

    Three arms, and **which one a `Filters3D` merge takes depends on the filter**: four of
    the five hand back 8-bit stacks and take the `byte[]` arm at `:429-430`, while `VAR`
    hands back 32-bit ones and takes `:432-434` — `convertToByte(scaleWhenConverting)`,
    where `scaleWhenConverting` is the field initialiser **true** (`RGBStackMerge.java:19`).
    So an RGB variance is rescaled per channel and per slice to that slice's own range.

    The `null` arm (`:425-426`) returns the shared `blank` array and cannot be reached from
    `filterRGB`, which always passes three stacks.
    """
    plane = stack.get_processor(n)
    if stack.bit_depth == 8:                                          # :429-430
        return np.asarray(plane.pixels, dtype=np.uint8)
    if stack.bit_depth == 24:                                         # :436-439
        return get_rgb(plane)[0]
    # :432-434 — and the scaling is per processor, so per slice.
    return np.asarray(image_processor.convert_to_byte(plane, True).pixels,
                      dtype=np.uint8)


def filter_hyperstack(imp: ImagePlus, which: int, vx, vy, vz) -> None:
    """filterHyperstack, Filters3D.java:119-138 — refused at the merge.

    The two decisions this file can make are transcribed: more than four dimensions is an
    error (`:120-123`), and a single-channel hyperstack is just `filter` on the whole stack
    (`:124-128`). The multi-channel arm needs `ChannelSplitter.split` and
    `RGBStackMerge.mergeHyperstacks`, which builds a `CompositeImage` — #90's class.
    """
    if imp.n_dimensions() > 4:                                        # :120-123
        IJ.error("5D hyperstacks are currently not supported")
        return
    if imp.n_channels == 1:                                           # :124-128
        stack = filter(stack_of(imp), which, vx, vy, vz)
        set_stack(imp, stack)
        return
    raise NotTranscribed(
        "Filters3D.filterHyperstack's multi-channel arm (Filters3D.java:129-137) needs "
        "ChannelSplitter.split and RGBStackMerge.mergeHyperstacks, which builds a "
        "CompositeImage — see issue #90")


def stack_of(imp: ImagePlus) -> image_stack.Stack:
    """`imp.getStack()` as a `Stack`, in the stack's own slice order.

    Not an ij1 method: ij1's `ImagePlus` *holds* an `ImageStack` and PyFiji's holds a
    `PlaneSource` (ADR 0007), so this is the adapter between them. The order is
    `getStackIndex`'s — channel fastest, then z, then t — which is what
    `ImagePlus.position_from_index` inverts.
    """
    planes = [imp.plane(*imp.position_from_index(n))
              for n in range(1, imp.stack_size() + 1)]
    return image_stack.Stack(imp.width, imp.height, imp.image_type, planes)


def set_stack(imp: ImagePlus, stack: image_stack.Stack) -> None:
    """`imp.setStack(res)` (`:72`) with a `Stack` on the other side of the adapter.

    The dimensions are the image's own, reshaped from the flat slice list — so a filtered
    hyperstack keeps its channel/slice/frame split, which is what `setStack` does by
    keeping `nChannels` and friends.
    """
    volume = stack.volume()
    nC, nZ, nT = imp.n_channels, imp.n_slices, imp.n_frames
    imp.set_stack(None, volume.reshape(nT, nZ, nC, stack.height, stack.width),
                  stack.image_type)


class Filters3D:
    """`ij.plugin.Filters3D`, the `PlugIn` behind all five rows.

    Instance state is `_radius`'s three statics and nothing else, so the object exists
    only because ADR 0008's protocol wants a `run(arg)` to call.
    """

    def __init__(self):
        self.name: str | None = None
        self.filter: int = 0

    def run(self, arg: str) -> None:
        """run, Filters3D.java:19-49.

        Two orderings worth keeping straight, both ij1's.

        **The composite refusal comes before the dialog** (`:40-43`), so a composite whose
        channel count equals its stack size never gets asked for radii. And it is that
        exact test rather than `isComposite()` alone: a composite with slices *as well as*
        channels is allowed through to `filterHyperstack`.

        **`startTiming` is after the dialog** (`:46`), so the reported time excludes how
        long the user spent deciding.
        """
        entry = ARGUMENTS.get(arg)
        if entry is None:                                             # :37-38
            return
        self.name, self.filter = entry                                # :22-36
        imp = WindowManager.current_image                             # :39
        if imp is None:
            IJ.no_image()
            return
        if imp.composite and imp.n_channels == imp.stack_size():      # :40-43
            IJ.error(self.name, "Composite color images not supported")
            return
        if not self.show_dialog(self.name):                           # :44-45
            return
        started = time.monotonic()                                    # :46
        self.run_on(imp, self.filter, *_radius)                        # :47
        # :48 — `IJ.showTime(imp, imp.getStartTime(), "", imp.getStackSize())`, whose
        # empty prefix is what leaves the status bar reading just the time and the rate.
        IJ.show_time(imp, time.monotonic() - started, "", imp.stack_size())

    def show_dialog(self, name: str) -> bool:
        """showDialog, Filters3D.java:51-64 — three numeric fields, one decimal place.

        The fields are read back in the order they were added, which is
        `GenericDialog`'s positional queue: swapping two `addNumericField` calls would
        silently swap two radii. And the three values land in the **static** `_radius`,
        so a cancel leaves the previous run's numbers and an OK changes what every one of
        the five rows offers next time.
        """
        gd = generic_dialog.GenericDialog(name)                       # :52
        gd.add_numeric_field("X radius:", _radius[0], 1)              # :53
        gd.add_numeric_field("Y radius:", _radius[1], 1)              # :54
        gd.add_numeric_field("Z radius:", _radius[2], 1)              # :55
        gd.show_dialog()                                              # :56
        if gd.was_canceled:                                           # :57-59
            return False
        # `(float) gd.getNextNumber()` — narrowed to float32 **here**, before the kernel
        # ever sees it, so a radius the user typed as 2.7 is float32 2.7 and
        # `createKernelEllipsoid`'s `radx*radx` squares that.
        for i in range(3):                                            # :60-62
            _radius[i] = float(np.float32(gd.get_next_number()))
        return True                                                   # :63

    def run_on(self, imp: ImagePlus, which: int, radx, rady, radz) -> None:
        """The private `run(ImagePlus, int, float, float, float)`, Filters3D.java:66-73.

        Renamed because `run(arg)` above already has the name ij1 overloads. The
        hyperstack test is `imp.isHyperStack()` (`:67`), which is `getNDimensions()>3`
        **and** not a composite-in-colour-mode — see `ImagePlus.is_hyperstack`.
        """
        if imp.is_hyperstack():                                       # :67-70
            filter_hyperstack(imp, which, radx, rady, radz)
            return
        result = filter(stack_of(imp), which, radx, rady, radz)        # :71
        if result is None:
            # Unreachable through `run`, whose five arguments all name a filter in
            # `FILTERS`. ij1 would throw a `NullPointerException` inside `setStack`.
            return
        set_stack(imp, result)                                        # :72
