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
`PlugInFilterRunner`. (#153 struck ~~*"which is what `Find Maxima...`, `Tiff...` and
`Gaussian Blur...` all still wait on"*~~: `PlugInFilterRunner` was built at #106 and of those
three rows only `Save As ▸ Tiff...` still waits, at `ij.io.SaveDialog`. Read the live answer off
`executer.MECHANISM_GAPS` — this sentence named the table and then restated it, which is
the one thing the table's own comment asks nobody to do.) ADR 0008's protocol fits as it fits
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

`filterHyperstack` (`:119-138`) refuses by name, and after
[#90](https://github.com/aseeber/PyFiji/issues/90) it refuses for **one** reason rather
than two: `RGBStackMerge.mergeChannels` is built (`rgb_stack_merge`), and what is left is
`ChannelSplitter.split`, whose non-RGB branch runs a `HyperStackReducer` per channel. Its
`getNDimensions()>4` refusal and its single-channel shortcut are transcribed, because both
are decisions this file can make.

`filterRGB`'s two collaborators moved out from under it in the same ticket:
`ColorProcessor.getRGB`/`setRGB` are now in `color_processor` and
`RGBStackMerge.mergeStacks`/`getPixels` in `rgb_stack_merge`, which is where ij1 has them.
`ChannelSplitter.splitRGB` stays here, because it is the only piece of that class anything
uses and #90 does not need it.
"""
from __future__ import annotations

import math
import time

import numpy as np

from pyfiji.ij1 import color_processor, generic_dialog, image_stack, shortfall
from pyfiji.ij1 import prefs, rgb_stack_merge, stack_processor
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import GRAY8, ImagePlus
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
#:
#: Named `ROWS` until #143, which made `MENU_ROWS` the one name `executer`'s walk reads —
#: see `executer.ROW_DECLARATIONS`. This table was the pattern that ticket generalised: it
#: was already here rather than in `executer._register_builtins` because, written twice, a
#: typo in the second copy would run the *wrong statistic* under the right label, which no
#: test of the registration itself could see.
#: All five labels run — the whole of `ARGUMENTS`, which is why #88 could close on one ticket.
#: Declared because [#141](https://github.com/aseeber/PyFiji/issues/141) requires it of every
#: module registered under more than one label, and the reason it is required even where nothing
#: is missing is the failure direction: a sixth label added to `MENU_ROWS` and not to this tuple
#: lands in the set `tests/test_command_registry.py` clicks and demands a refusal from, so an
#: unbuilt arm cannot arrive silently. A default of *"all of `MENU_ROWS`"* is what did.
BUILT_LABELS = ("Median 3D...", "Mean 3D...", "Minimum 3D...", "Maximum 3D...",
                "Variance 3D...")

MENU_ROWS: dict[str, str] = {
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


class NotTranscribed(shortfall.NotTranscribed):
    """A branch of `Filters3D` PyFiji has not built, named rather than approximated.

    ADR 0008's rule: a transcription that guesses is worse than one that stops. The only
    raiser is `filter_hyperstack`.

    **The base is `shortfall`'s and not `RuntimeError`** — #102's. This is the one of
    the three that a click could actually reach: the five 3D filter rows are registered, so
    on a hyperstack `filter_hyperstack` refused and `Executer.run` — which catches
    `NotTranscribed` by identity, and caught nothing here — logged a traceback instead.
    See `concatenator.NotTranscribed` for the whole argument and
    `tests/test_refusal_hierarchy.py` for the invariant.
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
    return rgb_stack_merge.merge_stacks(red, green, blue, False)   # :145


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
        r, g, b = color_processor.get_rgb(                    # :138-140
            rgb.get_processor(slice_index))
        slice_index += inc                                   # :139
        if not keep_source:                                  # :141-142
            rgb.delete_slice(1)
        out[0].add_slice(r)                                  # :143
        out[1].add_slice(g)                                  # :144
        out[2].add_slice(b)                                  # :145
        IJ.show_progress(i / n)                              # :146
    return out


# ---------------------------------------------------------------------------
# `ColorProcessor.getRGB`/`setRGB` and `RGBStackMerge.mergeStacks`/`getPixels` used to
# live here, because #88 needed all four and neither of their own classes was built. They
# are now in `color_processor` and `rgb_stack_merge`, which is where ij1 has them — #90
# built the second of those and two modules needing one rule is when the borrowed home
# stops being the cheaper option. Nothing about the arithmetic changed; `--compare` over
# both references is what says so.
# ---------------------------------------------------------------------------


def filter_hyperstack(imp: ImagePlus, which: int, vx, vy, vz) -> None:
    """filterHyperstack, Filters3D.java:119-138 — refused at the merge.

    The two decisions this file can make are transcribed: more than four dimensions is an
    error (`:120-123`), and a single-channel hyperstack is just `filter` on the whole stack
    (`:124-128`).

    **The multi-channel arm needed two classes and now needs one.** #88 refused it naming
    both `ChannelSplitter.split` and `RGBStackMerge.mergeHyperstacks`; #90 built the second
    — `rgb_stack_merge.merge_channels` is exactly the `mergeChannels(channels, false)` this
    arm calls at `:135`, and it is asserted against 102 measured rows. What is left is
    `ChannelSplitter.split` (`ChannelSplitter.java:61-96`), whose non-RGB branch runs one
    `HyperStackReducer` per channel — a class nothing has read. `imp.setImage(imp2)` at
    `:136` is a second absence and a smaller one: it copies a whole `ImagePlus` into
    another in place (`ImagePlus.java:137-158`), which is the identity divergence
    `composite_image`'s docstring already owns.
    """
    if imp.n_dimensions() > 4:                                        # :120-123
        IJ.error("5D hyperstacks are currently not supported")
        return
    if imp.n_channels == 1:                                           # :124-128
        stack = filter(image_stack.stack_of(imp), which, vx, vy, vz)
        image_stack.set_stack(imp, stack)
        return
    raise NotTranscribed(
        "Filters3D.filterHyperstack's multi-channel arm (Filters3D.java:129-137) needs "
        "ChannelSplitter.split (ChannelSplitter.java:61-96), which runs a "
        "HyperStackReducer per channel; RGBStackMerge.mergeChannels, the other half #88 "
        "named, is built (#90)")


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
        result = filter(image_stack.stack_of(imp), which, radx, rady, radz)        # :71
        if result is None:
            # Unreachable through `run`, whose five arguments all name a filter in
            # `FILTERS`. ij1 would throw a `NullPointerException` inside `setStack`.
            return
        image_stack.set_stack(imp, result)                            # :72

#: The class `MENU_ROWS`' five labels run. At the end of the module because it names the class,
#: while the labels stay up beside the props citation they were read from.
#:
#: `Filters3D implements PlugIn`, so ADR 0008's protocol fits and no `PlugInFilterRunner` is owed.
#: The props values carry an argument in parentheses, so `run("")` is not the live path here —
#: `run("mean")` is.
#:
#: **Not every click filters.** A hyperstack with more than one channel raises by name:
#: `filterHyperstack` needs `ChannelSplitter.split`, whose non-RGB branch runs a
#: `HyperStackReducer`. #88 named `RGBStackMerge.mergeHyperstacks` as the other half of that
#: refusal and #90 built it. Every other click, and every `Filters3D.filter(stack, ...)` call, is
#: asserted against 732 measured rows.
MENU_COMMAND = Filters3D
