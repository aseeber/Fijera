"""TRANSCRIPTION — ij/plugin/Binner.java, whole.

282 lines, one menu row: `Image ▸ Transform ▸ Bin...`, for
[#353](https://github.com/aseeber/PyFiji/issues/353). The row runs, it declares no
mechanism, and no Fiji was launched to answer it.

Findings: `docs/wayfinder/binner-rows.md`.

THE REFERENCE ALREADY HELD A PIXEL-LEVEL ORACLE, ON BOTH SPECIMENS
==================================================================
`docs/wayfinder/command-effects.tsv:224` records the row `OK` on both of ADR 0014's
specimens with a digest of every resulting slice:

    a  64x64x17 8-bit    img.w=64>32  img.h=64>32  img.px=d3ad2131>de6cb1e3
    b  96x64x16 16-bit   img.w=96>48  img.h=64>32  img.px=95e1f19c>43be578a

That is eight hex characters per specimen over 17 and 16 binned slices, taken off a
running Fiji before PyFiji had a line of this class — so the transcription below is
graded against a measurement rather than against a reading of it. `tests/test_binner.py`
is where the two meet.

WHAT THE DEFAULT ARM IS, AND WHAT IT IS NOT
===========================================
The cell is the harness's one click: every dialog default accepted. `showDialog:255-279`
makes that `xshrink=2, yshrink=2, zshrink=1, method=AVERAGE`, and the Z field is present
because both specimens are stacks — so the recorded cell is a 2x2 average bin of every
slice, with the slice count untouched. `img.n` is absent from both `after` columns and
that is the evidence: 17 slices in, 17 out.

Nothing measured reaches `MEDIAN`, `MIN`, `MAX` or `SUM`, and nothing measured reaches
the z-binning at `shrinkZ:109-138`. They are transcribed, and what grades them is the
source rather than a cell — `docs/wayfinder/binner-rows.md` §3 is the reading of the
three places where a careful reader would write something other than what ij1 does.

NOT TRANSCRIBED
===============
Two arms, and neither is on the route a click takes.

* **The inverting-LUT arm of `shrink`** (`:62-65`). ij1 inverts the *source* slice in
  place, bins it, and inverts the result back — and never puts the source back, which
  `docs/wayfinder/binner-rows.md` §3 is about. It needs `ImageProcessor.invert()`, which
  has no spelling anywhere in PyFiji: `image_processor.invert_lut` inverts a palette and
  not a pixel, and `Process ▸ Invert` is itself unbuilt. `_shrink` raises rather than
  binning an inverting stack as though the arm were not there.
* **The hyperstack arm of `shrink`** (`:72-84`), which splits a multi-channel image,
  z-bins each channel and merges them back. `ChannelSplitter.split` is built as of #335
  (`ij1/channel_splitter.py`) and `rgb_stack_merge.merge_channels` was built by #90, so
  what this arm now waits on is what the splitter's own non-RGB branch waits on: the
  three-argument `IJ.run(imp, command, options)` at `ChannelSplitter.java:89`, which
  `filters3d` names the same way. Reached only by a z-factor above 1 on an image that is a
  hyperstack, and neither specimen is one.

  **That read `ij.plugin.HyperStackReducer` until
  [#317](https://github.com/aseeber/PyFiji/issues/317)**, which built the class and moved
  nothing here: the reducer was one call past the wall, not at it.
  `channel_splitter.SPLIT_GREYS_ABSENT` carries the correction.

Both raise `NotTranscribed` with the name in the message, so a caller that reaches one
gets the mechanism rather than a wrong picture.

SIX LINES OF ij1 THAT COMPUTE NOTHING, AND ONE THAT COMPUTES THE WRONG THING
============================================================================
`shrink(ImagePlus, ...)`'s `channels`/`slices`/`frames` (`:68-70`) are read only inside
the `zshrink>1` hyperstack arm, and `slices /= zshrink` / `frames /= zshrink` (`:82-83`)
are assignments to locals that the `imp.isHyperStack()` branch below (`:89-91`) then
ignores — it passes `channels, slices, frames`, which are the **divided** values, into
`setStack`. So they are not dead; they are the hyperstack arm's whole answer for the new
dimensions, and they are computed two branches above where they are used.

`shrinkZ` sets `method = AVERAGE` when it is `MEDIAN` (`:117-118`) with ij1's own comment
*"median z-binning does not work"* — and it writes the **field**, so an image z-binned by
a median leaves the instance set to average for every later call. Transcribed as written.
"""
from __future__ import annotations

import time

import numpy as np

from pyfiji.ij1 import (channel_splitter, color_processor, duplicator, generic_dialog,
                        image_plus, image_stack, rank_filters)
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import COLOR_256, COLOR_RGB, GRAY8, GRAY32
from pyfiji.ij1.image_processor import Plane
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.undo import TYPE_CONVERSION, Undo

#: `Binner.java:18` — public and **not final**, which is why `_shrink`'s range guard below
#: has anything to guard. The class summary at `:9-16` names four of the five --
#: *"average, median, maximum or minimum"* -- and `SUM` is the one it does not mention.
AVERAGE, MEDIAN, MIN, MAX, SUM = 0, 1, 2, 3, 4

#: `methods`, `Binner.java:19` — the choice's items, in the order the dialog offers them.
#: The order **is** the constants, so `METHODS[method]` is the label of any legal method.
METHODS = ("Average", "Median", "Min", "Max", "Sum")


def _blocks(pixels: np.ndarray, xshrink: int, yshrink: int) -> np.ndarray:
    """One `(xshrink*yshrink, h, w)` view stack, in ij1's own visiting order.

    ij1 visits a block as `for y2 ... for x2 ... ip.getf(x*xshrink+x2, y*yshrink+y2)`
    (`:181-184` and the three loops that copy it), one output pixel at a time. This is the
    same traversal turned inside out: one plane per `(y2, x2)` offset, every output pixel
    at once, **in the same order**. That matters for `_average` and `_sum`, whose
    accumulator is a `float` in ij1 — each output pixel here sees the identical sequence
    of float32 additions it would see there, so the answer is bit-for-bit and not merely
    close.

    `pixels[y2 : y2 + h*yshrink : yshrink]` is exactly the `h` rows ij1 reads, which is
    what drops the remainder when the factor does not divide the dimension — the same
    truncation `:149-150`'s integer division already applied to `w` and `h`.
    """
    h = pixels.shape[0] // yshrink
    w = pixels.shape[1] // xshrink
    return np.stack([pixels[y2:y2 + h * yshrink:yshrink,
                            x2:x2 + w * xshrink:xshrink]
                     for y2 in range(yshrink) for x2 in range(xshrink)])


def _accumulate(members: np.ndarray) -> np.ndarray:
    """`float sum = 0; for ... sum += ip.getf(...)` — a float32 running total.

    `.sum(axis=0)` would be pairwise summation, which is more accurate than ij1 and
    therefore wrong here: a 32-bit image with a large bin factor is exactly where the two
    orders part company. The loop is the transcription.
    """
    total = np.zeros(members.shape[1:], np.float32)
    for member in members:
        total = (total + member).astype(np.float32)
    return total


def _average(members: np.ndarray, xshrink: int, yshrink: int) -> np.ndarray:
    """getAverage, Binner.java:179-186 — `(float)(sum/(xshrink*yshrink))`.

    Both operands of the division are `float` in ij1 (the `int` product is promoted), so
    the divide is single precision and the outer cast is a no-op. `np.float32` on the
    divisor is what keeps it that way here; a bare Python `int` would promote the whole
    expression to float64 and round differently on a 32-bit image.
    """
    return (_accumulate(members) / np.float32(xshrink * yshrink)).astype(np.float32)


def _median(members: np.ndarray) -> np.ndarray:
    """getMedian, Binner.java:188-216 — **and it is not a median**.

        int halfsize=shrinksize/2;
        for (int i=0; i<=halfsize; i++) {
            float max=0f; int mj=0;
            for (int j=0; j<shrinksize; j++) if (pixels[j]>max) { max=pixels[j]; mj=j; }
            pixels[mj] = 0;
        }
        float max = -Float.MAX_VALUE;
        for (int j=0; j<shrinksize; j++) if (pixels[j]>max) max = pixels[j];
        return max;

    It zeroes the largest value `halfsize+1` times and returns the largest of what is
    left, which for the default 2x2 block is *the smallest of the four* — three of four
    removed, one remaining. For an odd `shrinksize` of 9 it removes 5 and returns the 4th
    largest, which is one below the median. The name is off by the same one either way.

    **`float max=0f` is the search's floor, not `-Float.MAX_VALUE`**, so a block with no
    positive value never selects anything: `mj` stays 0 and `pixels[0]` is zeroed on every
    pass regardless of what it holds. The final scan then starts at `-Float.MAX_VALUE` and
    finds that zero, so **a 32-bit block of entirely negative pixels bins to 0** — a value
    none of its members held. On an 8-bit image a zero is indistinguishable from a member
    already removed, so a block containing zeros loses fewer members than it should and the
    survivor sits higher than the rule would put it.

    Reproduced exactly. `np.argmax` returns the **first** index of the maximum, which is
    what `pixels[j]>max` with a strict `>` picks, and the `any(>0)` guard is `max=0f`.
    """
    remaining = np.array(members, dtype=np.float32, copy=True)
    shrinksize, height, width = remaining.shape               # :189-190
    rows, cols = np.indices((height, width))
    for _ in range(shrinksize // 2 + 1):                      # :198-199
        positive = remaining > np.float32(0.0)                # :203, `max=0f`
        chosen = np.where(positive.any(axis=0),               # :202-207
                          remaining.argmax(axis=0), 0)
        remaining[chosen, rows, cols] = np.float32(0.0)       # :208
    return remaining.max(axis=0).astype(np.float32)           # :210-215


def _sum(members: np.ndarray, max_value: float) -> np.ndarray:
    """getSum, Binner.java:244-253 — the accumulation, then one clamp.

        if (maxValue>0f && sum>maxValue) sum = maxValue;

    **`maxValue` is only ever set by the `ImagePlus` overload** (`:50-58`), and only for
    an 8-bit or 16-bit image; a 32-bit one is given `0` there, which is the same value the
    field holds for a caller that came in through `shrink_processor` instead. So the clamp
    is off for float images *and* for every direct processor call, and a byte processor
    summed through that door wraps at 256 instead of saturating at 255 — see
    `_to_pixels`, which is where the wrap is.
    """
    total = _accumulate(members)
    if max_value > 0.0:                                       # :250-251
        total = np.minimum(total, np.float32(max_value))
    return total.astype(np.float32)


def _to_pixels(values: np.ndarray, image_type: int) -> np.ndarray:
    """`ip2.setf(x, y, value)`, which is a **different statement per processor**.

        ByteProcessor.java:270-272    pixels[y*width+x] = (byte)(value+0.5f);
        ShortProcessor.java:315-317   pixels[y*width+x] = (short)(value+0.5f);
        FloatProcessor.java:329-331   pixels[y*width+x] = value;

    So the rounding is half-up for the integer types and absent for the float one, and
    **there is no clamp on either integer arm**. Java's `(int)` truncates toward zero and
    `(byte)` then keeps the low eight bits, so a value of 1020.5 — which `_sum` produces
    from four white pixels with the clamp off — lands as 252 and not as 255. That wrap is
    ij1's and it is transcribed rather than tidied: the alternative is a saturation nobody
    measured and the source does not have.

    `COLOR_256` shares the byte arm because an indexed image is a `ByteProcessor`, and
    `COLOR_RGB` never arrives here — `_shrink_rgb` splits it into byte channels first.
    """
    if image_type == GRAY32:
        return values.astype(np.float32)                      # FloatProcessor.java:330
    shifted = (values + np.float32(0.5)).astype(np.float32)
    # `(int)` on a float: toward zero, NaN to 0, saturating at the int range.
    truncated = np.nan_to_num(np.trunc(shifted.astype(np.float64)), nan=0.0)
    as_int = np.clip(truncated, -(2 ** 31), 2 ** 31 - 1).astype(np.int64)
    if image_type in (GRAY8, COLOR_256):
        return (as_int & 0xFF).astype(np.uint8)               # `(byte)`
    return (as_int & 0xFFFF).astype(np.uint16)                # `(short)`


class Binner:
    """TRANSCRIPTION — ij.plugin.Binner, the whole class.

    Four fields and a `maxValue` that outlives the call it was set in. Every one of them
    is ij1's instance state, and `Image ▸ Transform ▸ Bin...` builds a fresh instance per
    click — so what the state buys is a second call *through the public API* seeing the
    first call's factors, which is `shrink_processor`'s whole argument list arriving on
    `self`.
    """

    def __init__(self):
        self.xshrink = 2                                      # :20
        self.yshrink = 2
        self.zshrink = 1
        self.method = AVERAGE                                 # :21
        #: `maxValue`, `:22` — a `float` field, so it starts at 0 and stays there for
        #: every arm but `shrink`'s `method==SUM` on an 8- or 16-bit image.
        self.max_value = 0.0

    def run(self, arg):
        """Binner.run, Binner.java:24-38 — the row.

            ImagePlus imp = IJ.getImage();
            if (!showDialog(imp)) return;
            if (imp.getStackSize()==1) Undo.setup(Undo.TYPE_CONVERSION, imp);
            imp.startTiming();
            ImagePlus imp2 = shrink(imp, xshrink, yshrink, zshrink, method);
            IJ.showTime(imp, imp.getStartTime(), "", imp.getStackSize());
            if (!imp2.isHyperStack()) imp.setStack(imp2.getStack());
            imp.setCalibration(imp2.getCalibration());
            if (zshrink>1) imp.setSlice(1);

        **The undo slot is armed only for a single image** (`:28-29`), which is why the
        recorded cell's `undo` term does not move: both specimens are stacks, so the
        `FILTER` the precondition armed is still there afterwards. It is also why the
        dialog carries a *"This command supports Undo"* message on exactly the arm where
        the slot is armed — `_show_dialog` tests the same expression.

        **`imp2` is a different image on the plain-stack arm and the same one on the
        hyperstack arm** (`:88-95`), and the two lines below the timing are written for
        both: `setStack` is skipped when `shrink` already wrote into `imp`, and
        `setCalibration` runs either way and is then a copy of the image's own onto
        itself. `IJ.showTime` is given `imp.getStackSize()` *after* the shrink, which on
        the plain-stack arm is still the old count because `setStack` has not run yet.

        `IJ.show_time` takes elapsed seconds where ij1 takes a start timestamp, so
        `startTiming`/`getStartTime` are one local here — the same substitution
        `plugin_filter_runner` makes, and for its reason: a wall-clock read inside a
        transcription makes the output untestable.
        """
        imp = IJ.get_image()                                  # :25
        if imp is None:                                       # `get_image`'s divergence
            return
        if not self._show_dialog(imp):                        # :26-27
            return
        if imp.stack_size() == 1:                             # :28
            Undo.setup(TYPE_CONVERSION, imp)                  # :29
        started = time.monotonic()                            # :30, startTiming
        imp2 = self.shrink(imp, self.xshrink, self.yshrink,   # :31
                           self.zshrink, self.method)
        IJ.show_time(imp, time.monotonic() - started, "", imp.stack_size())   # :32
        if not imp2.is_hyperstack():                          # :33
            image_stack.set_stack(imp, image_stack.stack_of(imp2))            # :34
        imp.set_calibration(imp2.calibration)                 # :35
        if self.zshrink > 1:                                  # :36
            imp.set_slice(1)                                  # :37

    def shrink(self, imp, xshrink, yshrink, zshrink, method):
        """Binner.shrink(ImagePlus,int,int,int,int), Binner.java:40-107 — the public API.

        It writes its three factors onto the instance before it does anything else
        (`:41-43`), so the fields the dialog filled and the arguments a caller passed are
        one store. `run` passes its own fields straight back in, which is a no-op there
        and is the reason a script may call this without a dialog.

        **`maxValue` is set here and nowhere else** (`:50-58`), which is what makes a
        `SUM` bin saturate for an image and wrap for a bare processor. See `_sum`.

        The new stack is built with the image's own colour model (`:46-48`), so an indexed
        image bins to an indexed one — `imp.color_model` is `createLut().getColorModel()`,
        the equivalence `image_plus` records at its `luts` property.

        The calibration is scaled by the same factors (`:96-101`), and only when the image
        had one: an uncalibrated image's `pixelWidth` is 1 and multiplying it would make
        the copy *look* calibrated to `scaled()` on the next pass.

        The last three lines (`:102-105`) widen a `SUM` result's display range by the bin
        volume for anything deeper than 8 bits, which is the one place this method touches
        how the image is *shown* rather than what it holds.
        """
        self.xshrink = xshrink                                # :41-43
        self.yshrink = yshrink
        self.zshrink = zshrink
        w = imp.width // xshrink                              # :44
        h = imp.height // yshrink                             # :45
        cm = imp.color_model                                  # :46, createLut()
        stack = image_stack.stack_of(imp)                     # :47
        stack2 = image_stack.Stack(w, h, None,                # :48
                                   palette=None if cm is None else cm.palette)
        d = stack.size()                                      # :49
        if method == SUM:                                     # :50
            bit_depth = imp.bit_depth()                       # :51
            if bit_depth == 8:                                # :52-53
                self.max_value = 255.0
            elif bit_depth == 16:                             # :54-55
                self.max_value = 65535.0
            else:                                             # :56-57
                self.max_value = 0.0
        for z in range(1, d + 1):                             # :59
            IJ.show_progress_index(z, d)                      # :60
            ip = stack.get_processor(z)                       # :61
            ip2 = self._shrink(ip, method)                    # :62-65, and the raise
            stack2.add_slice_processor(ip2, stack.get_slice_label(z))         # :66
        channels = imp.n_channels                             # :68
        slices = imp.n_slices                                 # :69
        frames = imp.n_frames                                 # :70
        if zshrink > 1:                                       # :71
            if imp.is_hyperstack():                           # :72
                if channels > 1 and (slices == 1 or frames == 1):             # :73
                    raise NotTranscribed(
                        "Binner.shrink:74-84 z-bins a multi-channel hyperstack by "
                        "splitting it with ChannelSplitter.split, which is built (#335) "
                        "and whose own non-RGB branch needs "
                        + channel_splitter.SPLIT_GREYS_ABSENT
                        + " -- filters3d names the same absence. Only a z factor above 1 "
                          "on a hyperstack reaches it")
            else:
                stack2 = self._shrink_z(stack2, zshrink)      # :86
        if imp.is_hyperstack():                               # :89
            imp2 = imp                                        # :90
            # `setStack(stack2, channels, slices, frames)` (`:91`) assigns the three counts
            # and *then* calls the one-argument form (`ImagePlus.java:894-903`), and
            # `image_stack.set_stack` reshapes against whatever the image reports — so the
            # assignment has to come first or a re-cut hyperstack reshapes to its old split.
            imp2.set_dimensions(channels, slices, frames)     # :894-901
            image_stack.set_stack(imp2, stack2)               # :902
        else:
            imp2 = duplicator.create_image_plus(              # :93-94
                imp, "Reduced " + imp.short_title(), stack2)
        cal2 = imp2.calibration                               # :96
        if cal2.scaled():                                     # :97
            cal2.pixel_width *= xshrink                       # :98
            cal2.pixel_height *= yshrink                      # :99
            cal2.pixel_depth *= zshrink                       # :100
        if method == SUM and imp2.bit_depth() > 8:            # :102
            ip = imp2.processor()                             # :103
            lo, hi = ip.range()                               # :104
            imp2.set_display_range(lo, hi * xshrink * yshrink * zshrink)
        return imp2                                           # :106

    def _shrink_z(self, stack, zshrink):
        """Binner.shrinkZ, Binner.java:109-138 — a z-bin written as an x-bin, one column
        at a time.

        The trick is `:120`: a `(d, h)` scratch processor whose **x axis is z**. Each pass
        of the `x` loop fills it with one column of the volume, bins it by `zshrink` in x
        alone, and writes the result back as `stack2.setVoxel(x, y2, x2, ...)`. So the
        z-binning reuses `_shrink` rather than having a rule of its own, and the method
        argument reaches it unchanged.

        **`:115-116` pre-fills `stack2` with the first `d2` slices of the input**, which
        are then overwritten voxel by voxel — every one of them, since the write loop
        covers `x2 < d2` and `y2 < h` for every `x`. They are there for the *shape*: a
        stack cannot be written into before it has slices.

        **`:117-118` writes the field**, so a median z-bin leaves this instance set to
        average. That is ij1's and it is transcribed at the same statement.

        The scratch processor is a `ColorProcessor` for a 24-bit stack and a
        `FloatProcessor` otherwise (`:119-120`), so an RGB z-bin goes through
        `_shrink_rgb` on data whose x axis is z — the three channels are binned
        independently, which is what an RGB average has to be.
        """
        w = stack.width                                       # :110
        h = stack.height                                      # :111
        d = stack.size()                                      # :112
        d2 = d // zshrink                                     # :113
        stack2 = image_stack.Stack(w, h, stack.image_type, palette=stack.palette)  # :114
        for z in range(1, d2 + 1):                            # :115
            source = stack.get_processor(z)                   # :116
            stack2.add_slice_processor(
                source.like(np.array(source.pixels, copy=True)))
        if self.method == MEDIAN:                             # :117
            self.method = AVERAGE                             # :118
        rgb = stack.bit_depth == 24                           # :119
        scratch_type = COLOR_RGB if rgb else GRAY32           # :120
        scratch = Plane(np.zeros((h, d), image_plus.DTYPE[scratch_type]), scratch_type)
        for x in range(w):                                    # :121
            IJ.show_progress_index(x + 1, w)                  # :122
            for y in range(h):                                # :123
                for z in range(d):                            # :125
                    scratch.pixels[y, z] = stack.get_voxel(x, y, z)           # :126-127
            ip2 = self.shrink_processor(scratch, zshrink, 1, self.method)     # :130
            for x2 in range(d2):                              # :131
                for y2 in range(h):                           # :132
                    stack2.set_voxel(x, y2, x2, float(ip2.pixels[y2, x2]))    # :133
        return stack2                                         # :137

    def shrink_processor(self, ip, xshrink, yshrink, method):
        """Binner.shrink(ImageProcessor,int,int,int), Binner.java:140-144 — public, three
        statements, and the two factors it writes are the instance's.

        Named apart from `shrink` because Python has no overloading and the two differ in
        what they take rather than in what they do: this one has no stack, no calibration
        and no `maxValue` — which is the door `_sum`'s docstring says the clamp is off
        behind.
        """
        self.xshrink = xshrink                                # :141-142
        self.yshrink = yshrink
        return self._shrink(ip, method)                       # :143

    def _shrink(self, ip, method):
        """Binner.shrink(ImageProcessor,int) private, Binner.java:146-169.

            if (method<0 || method>methods.length) method = AVERAGE;

        **The guard is off by one and the fall-through is silent.** `methods.length` is 5
        and the legal values are 0..4, so `method==5` passes the test, matches none of the
        five branches at `:156-165`, and every output pixel keeps the zero
        `createProcessor` left there. A `>=` would have made it average. Transcribed as
        written, and `tests/test_binner.py` pins the blank image it produces — the one
        assertion in this file that would break if somebody tidied the comparison.

        `showDialog:264-265` has the same `>` against the same length on the same field,
        so an out-of-range method reaches the dialog too and is *not* reset there either.

        The inverting-LUT arm of the caller (`:62-65`) is where this file stops; see the
        module docstring.
        """
        if method < 0 or method > len(METHODS):               # :147-148
            method = AVERAGE
        w = ip.width // self.xshrink                          # :149
        h = ip.height // self.yshrink                         # :150
        ip2 = ip.create_processor(w, h)                       # :151
        if ip.image_type == COLOR_RGB:                        # :152-153
            return self._shrink_rgb(ip, ip2, method)
        if rank_filters.is_inverted_lut(ip):                  # the caller's :62-65
            raise NotTranscribed(
                "Binner.shrink:62-65 inverts an inverting-LUT slice, bins it and inverts "
                "the result back, through ij.process.ImageProcessor.invert -- which "
                "PyFiji has no spelling for at all. Only a stack whose palette is "
                "inverting reaches it")
        members = _blocks(ip.pixels.astype(np.float32), self.xshrink, self.yshrink)
        if method == AVERAGE:                                 # :156-157
            values = _average(members, self.xshrink, self.yshrink)
        elif method == MEDIAN:                                # :158-159
            values = _median(members)
        elif method == MIN:                                   # :160-161
            values = members.min(axis=0)                      # getMin, :218-229
        elif method == MAX:                                   # :162-163
            values = members.max(axis=0)                      # getMax, :231-242
        elif method == SUM:                                   # :164-165
            values = _sum(members, self.max_value)
        else:
            return ip2                                        # the off-by-one's landing
        ip2.pixels[:, :] = _to_pixels(values, ip2.image_type)
        return ip2                                            # :168

    def _shrink_rgb(self, cp, cp2, method):
        """Binner.shrinkRGB, Binner.java:171-177 — three channels, the alpha byte left.

            ByteProcessor bp = cp.getChannel(1, null);
            cp2.setChannel(1, (ByteProcessor)shrink(bp, method));
            cp2.setChannel(2, (ByteProcessor)shrink(cp.getChannel(2,bp), method));
            cp2.setChannel(3, (ByteProcessor)shrink(cp.getChannel(3,bp), method));

        `getChannel(n, bp)` reuses the caller's `ByteProcessor` as scratch, which is an
        allocation and not a rule — `color_processor.get_channel` returns a fresh array
        and the answer is the same.

        **The alpha byte is never written**, and `createProcessor` for a `ColorProcessor`
        is `new ColorProcessor(w,h)` over `new int[size]` — so a binned RGB image comes out
        with an alpha of zero. `color_processor.set_channel` is the call that preserves
        that where `set_rgb` would destroy it, and its own docstring is where the
        distinction is measured.
        """
        packed = cp2.pixels
        for channel in (1, 2, 3):                             # :172-175
            bytes_in = Plane(color_processor.get_channel(cp, channel), GRAY8)
            shrunk = self._shrink(bytes_in, method)
            packed[:, :] = color_processor.set_channel(packed, channel, shrunk.pixels)
        return cp2                                            # :176

    def _show_dialog(self, imp):
        """Binner.showDialog, Binner.java:255-280 — *Image Shrink*.

            boolean stack = imp.getStackSize()>1;
            if (imp.isComposite() && imp.getNChannels()==imp.getStackSize()) stack = false;

        **A composite whose every slice is a channel is not a stack here** (`:257-258`),
        so it gets no Z field and z-binning it is unreachable from a click. That is the
        one line of this method a reader would not predict from the row.

        The Z field is conditional on the same `stack`, and so is the *read* at `:276-277`
        — `getNextNumber` is called three times or twice, matching the fields — which is
        `GenericDialog`'s positional contract and the reason the two tests cannot drift
        apart.

        The message at `:267-270` is on the arm where `run` arms the undo slot, and it
        carries `Color.darkGray`, which is `generic_dialog.DARK_GRAY`.
        """
        stack = imp.stack_size() > 1                          # :256
        if imp.composite and imp.n_channels == imp.stack_size():          # :257
            stack = False                                     # :258
        gd = GenericDialog("Image Shrink")                    # :259
        gd.add_numeric_field("X shrink factor:", self.xshrink, 0)         # :260
        gd.add_numeric_field("Y shrink factor:", self.yshrink, 0)         # :261
        if stack:                                             # :262
            gd.add_numeric_field("Z shrink factor:", self.zshrink, 0)     # :263
        if self.method > len(METHODS):                        # :264
            self.method = 0                                   # :265
        gd.add_choice("Bin Method: ", METHODS, METHODS[self.method])      # :266
        if imp.stack_size() == 1:                             # :267
            gd.set_insets(5, 0, 0)                            # :268
            gd.add_message("This command supports Undo", None,             # :269
                           generic_dialog.DARK_GRAY)
        gd.show_dialog()                                      # :271
        if gd.was_canceled:                                   # :272
            return False                                      # :273
        self.xshrink = int(gd.get_next_number())              # :274
        self.yshrink = int(gd.get_next_number())              # :275
        if stack:                                             # :276
            self.zshrink = int(gd.get_next_number())          # :277
        self.method = gd.get_next_choice_index()              # :278
        return True                                           # :279


#: The one row, from `IJ_Props.txt:199`'s `transform08`. The props entry is a bare class
#: name, so the argument is empty and `run("")` is the live path.
MENU_ROWS = {
    "Bin...": "",                                             # IJ_Props.txt:199
}
MENU_COMMAND = Binner

#: The row, because it is built. A label in `MENU_ROWS` and not here classifies as
#: `an unbuilt arm` and stays in the backlog (`command_survey.classify_row`), which is
#: what this tuple is for.
BUILT_LABELS = tuple(MENU_ROWS)
