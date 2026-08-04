"""TRANSCRIPTION — ij/plugin/filter/MaximumFinder.java, the maxima of one plane.

`Process ▸ Find Maxima...` (`Menus.java:196`, no argument), and the first class from
**`ij/plugin/filter`** transcribed here. Reference:
`docs/wayfinder/find-maxima-reference.tsv`, 1320 rows measured from ij1 1.54p itself;
findings in `docs/wayfinder/find-maxima.md` (#85).

TWO DOORS, AND THE TICKET IS ABOUT THE SECOND
=============================================

The menu row enters through `PlugInFilter.run(ImageProcessor)` after a dialog. A
*plugin* enters through `getMaxima(ip, tolerance, excludeOnEdges)` (`:263`), which is
the one call
[smFRETanalyzer](https://github.com/aseeber/PyFiji/issues/78)'s spot detection rests
on and the reason this class was transcribed before the other 32 filters. Both doors
reach the same seven-argument `findMaxima` (`:487`), so what is built here is that
method and everything under it.

**Both doors are wired as of [#106](https://github.com/aseeber/PyFiji/issues/106)**, and
this paragraph used to say neither was. `PlugInFilterRunner` — the mechanism
[ADR 0014](../../../docs/adr/0014-evidence-tiers.md) measured at 105 rows across 33
classes — is built, so `Process ▸ Find Maxima...` is the **first `PlugInFilter` row a
click can run**: `setup`, `showDialog`, `dialogItemChanged`, `setNPasses` and
`run(ImageProcessor)` are all below, and the whole click is asserted against
`docs/wayfinder/pfr-reference.tsv`.

**Two of the six output types still refuse, and one of them is the dialog's default.**
`dialogOutputType` starts at `POINT_SELECTION` (`:65`), whose display is an
`ij.gui.PointRoi`; `LIST` and `COUNT` want an `ij.measure.ResultsTable`; and
`SEGMENTED` wants the watershed half. Each says which class it needs. `Single Points`
and `Maxima Within Tolerance` open a maxima mask, which is what #106's tracer bullet
is.

NO `ImageProcessor`, SO THE ARGUMENT LIST CARRIES WHAT `ip` WAS ASKED FOR
========================================================================

PyFiji has no `ImageProcessor` — [ADR 0007](../../../docs/adr/0007-image-data-model.md)
put an axis-labelled numpy core under `ImagePlus` instead, and what a class *below* the
command level gets is still open ([#96](https://github.com/aseeber/PyFiji/issues/96)).
Rather than invent half an `ImageProcessor` for one filter, these functions take the
five things `findMaxima` actually asks `ip` for, and nothing else:

    plane       the pixels, a 2-D array — `ip.getPixels()` and, through the rule
                below, `ip.getPixelValue(x,y)`
    roi         `ip.getRoi()`, a rectangle. **Never None in ij1**: an unset roi is
                the full-image rectangle, so the clipping block at `:550-557` always
                runs and is a no-op only by arithmetic. Passing None here means that.
    mask        `ip.getMaskArray()`, or None for a rectangular roi
    threshold   what the caller resolved `ip.getMinThreshold()` to
    is_edm      the caller's claim, which ij1 only ever infers from the title
                (`:226`)

**`getPixelValue`'s calibrated arm is not built and is not measured.** All three
processors return the raw sample when `cTable==null` and `cTable[sample]` otherwise
(`ByteProcessor.java:313-321`, `ShortProcessor.java:396-404`,
`FloatProcessor.java:395-400`), and PyFiji's `Calibration` carries the *coefficients*
without ever building a table — `calibration.py` says so of itself, "calibration's
fourteen function forms are not [transcribed]". So `find_maxima` takes float32 values
directly, the threshold conversion at `:492-494` is a named absence below, and a
specimen arriving pre-calibrated would measure a branch nothing here can answer. The
reference's specimens are plain TIFFs and carry no calibration function, which is why
that gap costs no measured cell rather than leaving one unasserted.

Out of bounds, all three return **`Float.NaN`** rather than 0. Unreached: every
`getPixelValue` call in `findMaxima` is guarded by `isInner || isWithin`, and
`trueEdmHeight` returns early for every edge pixel. Recorded because the guard is what
makes it unreached, so a future edit that drops one has a note to fail against.

FLOAT32 IS NOT AN OPTIMISATION HERE, IT IS THE SORT KEY
=======================================================

`getSortedMaxPoints` does not sort floats. It encodes each maximum as

    vFactor = (float)(2e9/(globalMax-globalMin))            :614
    iValue  = (int)((fValue-globalMin)*vFactor)             :621
    maxPoints[i] = (long)iValue<<32 | pixelOffset           :622

— a **32-bit int in the high half and the pixel offset in the low half**, so
`Arrays.sort` orders by quantised height and breaks every tie by pixel offset. Two
consequences, and both are measured:

  * The insertion order does not matter. `p` is unique per pixel, so the total order
    is the same whichever way the encoding loop walks the roi. That is why this
    transcription may vectorise the scan `:617-623` does one pixel at a time.
  * **The quantisation loses real differences**, on purpose, and then the algorithm
    repairs itself. With `globalMax-globalMin` of 1e6 the quantum is 5e-4, so two
    floats 1e-4 apart sort *equal* and the lower one may be processed first — which
    `analyzeAndMarkMaxima` detects at `:702` and retries from the higher point
    (`sortingError`). `wide32` in the reference exists to reach that retry; no 8-bit
    image can.

So `java_float`/`java_int` from `float_processor` are load-bearing at every step, not
decoration: a `vFactor` computed in float64 shifts bucket boundaries and reorders
maxima whose coordinates are then reported in a different order.

THE STATIC THAT LEAKS INTO A PLUGIN'S ANSWER
============================================

`excludeOnEdges` is `private static` (`:70`) — the dialog's checkbox. `findMaxima`
takes a parameter of the same name that shadows it, but `analyzeAndMarkMaxima` does
**not**: it filters the coordinate list on `this.excludeOnEdges`, the static, at
`:761`, while every other edge test in that method uses the `excludeEdgesNow`
argument.

Measured (`leak` group): `getMaxima(ip, tol, False)` on `peaks8` returns **11** points
with the static false and **9** with it true — and those 9 are the same 9, digest for
digest, that `excludeOnEdges=True` returns. So whether a user opened Find Maxima's
dialog earlier in the session and ticked a box changes what a plugin's `getMaxima`
returns. `EXCLUDE_ON_EDGES` below is a module-level variable for exactly that reason,
per [ADR 0008](../../../docs/adr/0008-command-layer.md)'s rule that a command reaches
its world through statics and the faithful spelling is module state. It stays at
`False` until a dialog exists to write it, so the leak is currently unreachable
through PyFiji — reachable in the test, which is where it is asserted.

smFRETanalyzer's own call passes `excludeOnEdges=True`, so it is immune: with the
argument true the edge maxima are already gone before `:761` looks. A plugin passing
false is not.

NOT TRANSCRIBED, each named rather than dropped
===============================================

  * **The whole watershed half** — `make8bit` (`:837`), `cleanupMaxima` (`:917`),
    `cleanupExtraLines` (`:976`), `removeLineFrom` (`:993`), `nRadii` (`:1027`),
    `watershedSegment` (`:1122`), `processLevel` (`:1242`), `makeFateTable` (`:1300`),
    `watershedPostProcess` (`:1056`) and `deleteEdgeParticles` (`:1073`). So
    `output_type=SEGMENTED` raises rather than returning a wrong mask.
    `deleteEdgeParticles` additionally needs `ij/gui/Wand.java`, which PyFiji has none
    of. The reference measures all 288 SEGMENTED rows anyway, so the next ticket has
    its evidence already and pays only for the code.
  * **`imp.saveRoi()` and the `PointRoi`** (`:200-202`, `:780-785`) — everything
    `POINT_SELECTION` needs, including the two size rules for fewer than 15 points and
    for exactly one, and an `Undo.ROI` slot for the selection it replaces. #106 named
    this and did not build it; `run` refuses by name.
  * **`useMinThreshold`'s `ip.getMinThreshold()`** (`:209`) — a per-processor threshold
    *pair*, where PyFiji's `ImagePlus` carries only `is_threshold()`. The checkbox is
    built (it appears only on a thresholded image, `:136-137`), and asking for it
    refuses.
  * **The threshold warning** (`:171-183`) — `IJ.showMessageWithCancel`, a modal dialog
    with two buttons. Its *condition* is transcribed and its effect on
    `useMinThreshold` reproduced, so an image that would provoke it gets the checkbox
    cleared without the warning, which is ij1's own outcome once the warning has been
    shown once.
  * **`ip.invert()` for 16-bit, 32-bit and RGB** — the `lightBackground` arm's minima
    search. Only `ByteProcessor`'s `255 - v` is measured; `_inverted_copy` names what
    the other three want and why guessing would be worse.
  * **`POINT_SELECTION`'s `PointRoi`** (`:780-785`), with its two size rules for fewer
    than 15 points and for exactly one; and **`LIST`/`COUNT`**' `ResultsTable` output
    (`:787-821`). All three compute the *same* coordinates — `displayOrCount` at
    `:653` — so `find_maxima` returns them for all three and only the presentation is
    missing. That is what makes PyFiji's absent `ResultsTable` cost no arithmetic.
  * **The static array overloads** `findMaxima(double[], ...)` and
    `findMinima(double[], ...)` (`:304`, `:401`, `:409`, `:414`). A 1-D peak finder
    that shares no code with the image path — different callers, different ticket.
  * **`Roi.cornerDiameter`'s rounded corners** in the `:764` containment test. `Roi`
    has no such field here; a rounded rectangle cannot be made in PyFiji at all.
  * **Escape polling.** `Thread.currentThread().isInterrupted()` appears at `:515`,
    `:519`, `:583`, `:611`, `:625`, `:660` and `:774`, and each returns null or
    returns early. ADR 0009's thread exists, but nothing here can interrupt it yet;
    the checks are named rather than written, because a check that can never fire is
    the shape `CONTEXT.md` warns about twice.
"""
from __future__ import annotations

import numpy as np

from . import plugin_filter
from .float_processor import java_float, java_int
from .image_converter import NotTranscribed as CommandNotTranscribed

#: `IJ.URL2+"/docs/menus/process.html#find-maxima"`, `:146`. Spelled out for the reason
#: `folder_opener.HELP_URL` is: `IJ.URL2` is a constant and joining it here would put a
#: second spelling of the stem in a second module.
HELP_URL = "http://imagej.net/ij/docs/menus/process.html#find-maxima"

#: `ImageProcessor.java` — the sentinel that means "no minimum height".
NO_THRESHOLD = -808080.0

# Output types, MaximumFinder.java:51-61.
SINGLE_POINTS = 0
IN_TOLERANCE = 1
SEGMENTED = 2
POINT_SELECTION = 3
LIST = 4
COUNT = 5

#: `:67-68`. The dialog's `Choice`, in its order.
OUTPUT_TYPE_NAMES = ("Single Points", "Maxima Within Tolerance", "Segmented Particles",
                     "Point Selection", "List", "Count")

# Pixel-type bits, `:97-103`. Every one fits in a signed Java byte, and the
# transcription keeps them in a `bytearray`, so `~mask & 0xFF` stands in for Java's
# `&=` on a byte.
MAXIMUM = 1
LISTED = 2
PROCESSED = 4
MAX_AREA = 8
EQUAL = 16
MAX_POINT = 32
ELIMINATED = 64

#: `:105` — which bit each *image* output type keeps. Three entries for six types,
#: because `SEGMENTED` never reaches this lookup and the other three return no image.
OUTPUT_TYPE_MASKS = (MAX_POINT, MAX_AREA, MAX_AREA)

#: `:106`. A float32 constant, and it is compared against float32 sums.
SQRT2 = np.float32(1.4142135624)

# `:94-95` — the eight neighbours clockwise from north.
DIR_X_OFFSET = (0, 1, 1, 1, 0, -1, -1, -1)
DIR_Y_OFFSET = (-1, -1, 0, 1, 1, 1, 0, -1)

#: `:70`, `private static boolean excludeOnEdges` — the dialog's checkbox, and the
#: value `analyzeAndMarkMaxima:761` filters the coordinate list on. See the module
#: docstring: this is a *leak* into any plugin that calls `getMaxima` with the
#: argument false.
#:
#: **#106 made it reachable, and that is the sentence this comment used to end with the
#: other way round.** It said the leak was "currently unreachable through PyFiji" because
#: no dialog existed to write it; `dialog_item_changed` below is that dialog, so a user who
#: ticks *Exclude edge maxima* now changes what a later `get_maxima(ip, tol, False)`
#: returns — 9 points where 11 were expected, which is what the reference's `leak` group
#: measures. The leak is ij1's and is reproduced; what changed is that PyFiji can now get
#: there.
EXCLUDE_ON_EDGES = False

# ---------------------------------------------------------------------------
# `:47-74` — the other six statics the dialog writes. All `private static`, so they are
# module state for ADR 0008's reason, and all of them survive between clicks: `IJ.register`
# at `:153` exists purely to stop the class being garbage-collected so that they do.
# ---------------------------------------------------------------------------
#: `:47` — "prominence", called "noise tolerance" before 1.52m.
TOLERANCE = 10.0
#: `:49` — off means one maximum is accepted even if nothing else is `tolerance` below it.
STRICT = False
#: `:63` — what `run(ip)` reads. Written by `dialogItemChanged` and **not** the same as
#: the one below: during a preview it is forced to `POINT_SELECTION` (`:161`).
OUTPUT_TYPE = 0
#: `:65` — what the dialog's `Choice` shows, and the only one of the pair that persists.
#: Its initial value is `POINT_SELECTION`, so **a fresh Find Maxima click asks for a point
#: selection**, which is the one output type this ticket does not build.
DIALOG_OUTPUT_TYPE = POINT_SELECTION
#: `:72` — the *"Above lower threshold"* checkbox, which only appears on a thresholded
#: image (`:136-137`).
USE_MIN_THRESHOLD = False
#: `:74` — *"Light background"*, which turns the whole search into a minima search.
LIGHT_BACKGROUND = False


class NotTranscribed(CommandNotTranscribed):
    """A branch of `MaximumFinder` PyFiji has not built, named where it is refused.

    Deliberately *not* an `ArithmeticError` or a `ValueError`, for the reason
    [ADR 0008](../../../docs/adr/0008-command-layer.md) gives for
    `Converter.NotTranscribed`: a caller catching ij1's own error path must not
    swallow PyFiji's admission that it has no answer.

    **It subclasses `image_converter.NotTranscribed` as of #106, and until then that was a
    latent bug this class could not reach.** `Executer.run` re-raises PyFiji's shortfall
    **by identity** — `except NotTranscribed: raise` above `except Exception` — so a
    sibling class with the same name would have been caught by the second arm and filed as
    an *ij1 exception report*, traceback and all, instead of reaching
    `report_shortfall`'s two sentences. `generic_dialog.py` already carries that warning
    about a second class with this name; nothing had tested it, because nothing could get
    from a click to this module until `PlugInFilterRunner` existed. Two of the refusals in
    `run` below are now one click away — `output=[Segmented Particles]` and
    `output=[Point Selection]`, the latter being the dialog's own **default**.
    """


def _true_edm_heights(values, dir_offset, width, height):
    """`trueEdmHeight`, `:879-907`, for every pixel at once.

    The interpolated ridge height: for an EDM the value a maximum is *judged* by is
    not the value stored at it, because a ridge running between two pixels peaks
    between them. Four opposite pairs are examined, the pair distance is 1 or SQRT2
    by parity, and `trueH` keeps the running minimum — then **is thrown away and
    replaced by `v` unless some pair had `v` at least as high as both sides**
    (`ridgeOrMax`, `:904`). That last line is why this cannot be written as a plain
    minimum.

    Vectorised because the per-pixel version costs 8 array reads per pixel per
    `findMaxima` call and `getSortedMaxPoints` calls it twice over the roi. The
    arithmetic is float32 at every step, which is what makes it equivalent rather
    than merely close: `v + 0.5f*SQRT2` and `(v1+v2)/2` are float32 in ij1.
    """
    out = values.copy()
    if width < 3 or height < 3:
        return out                      # every pixel is an edge pixel, so `:885`
                                        # returns `v` for all of them
    core = values[1:-1, 1:-1]
    true_h = java_float(core + java_float(np.float32(0.5) * SQRT2))
    ridge_or_max = np.zeros(core.shape, dtype=bool)
    for d in range(4):                                              # `:890`
        d2 = (d + 4) % 8                                            # `:891`
        v1 = _shift(values, d)[1:-1, 1:-1]
        v2 = _shift(values, d2)[1:-1, 1:-1]
        both = (core >= v1) & (core >= v2)                           # `:895`
        ridge_or_max |= both
        h = np.where(both, java_float((v1 + v2) / np.float32(2)),    # `:897`
                     np.minimum(v1, v2))                            # `:899`
        h = java_float(h + (np.float32(1) if d % 2 == 0 else SQRT2))  # `:901`
        true_h = np.where(true_h > h, h, true_h)                     # `:902`
    true_h = np.where(ridge_or_max, true_h, core)                    # `:904`
    out[1:-1, 1:-1] = np.where(core == 0, core, true_h)              # `:885`, v==0
    return java_float(out)


def _shift(values, d):
    """The neighbour plane in direction `d`, ij1's `offset+dirOffset[d]`.

    Only ever read on the interior, so what lands in the border ring does not
    matter; `np.roll` is used because it needs no fill value to be justified.
    """
    return np.roll(values, (-DIR_Y_OFFSET[d], -DIR_X_OFFSET[d]), axis=(0, 1))


#: `ColorProcessor.java:26` — `rWeight = gWeight = bWeight = 1/3`, the **static**
#: defaults `Edit > Options > Conversions`' *"Weighted RGB conversions"* changes. Held as
#: float64 because ij1's are `double` and the sum is cast to float32 only at the end
#: (`:411`).
RGB_WEIGHTS = (1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0)


def _pixel_values(plane):
    """What `ip.getPixelValue(x, y)` answers, which for RGB is **not the packed int**.

    `findMaxima` reads pixel *values*, and this module's docstring says so — `plane` is
    "`ip.getPixelValue(x,y)`". For the three grey processors that is the raw sample and the
    array is already it. For a `ColorProcessor` it is the **weighted grey**
    (`ColorProcessor.java:402-415`), `r/3 + g/3 + b/3` by default, and passing the packed
    `0xRRGGBB` instead gives maxima at whichever pixels happen to have the largest red
    channel.

    Found by the reference: `maxima rgb`'s output mask disagreed while every other maxima
    row agreed, which is the one shape a single specimen could not have shown.

    `weights` (`:27`), set by `setWeights()` from the Conversions options, overrides the
    three statics and is a named absence — PyFiji reads no such preference.
    """
    from pyfiji.ij1.image_plus import COLOR_RGB

    if plane.image_type != COLOR_RGB:
        return plane.pixels
    packed = plane.pixels.astype(np.uint32)
    r = ((packed & 0xFF0000) >> 16).astype(np.float64)        # :405
    g = ((packed & 0xFF00) >> 8).astype(np.float64)           # :406
    b = (packed & 0xFF).astype(np.float64)                    # :407
    return java_float(r * RGB_WEIGHTS[0] + g * RGB_WEIGHTS[1]  # :411
                      + b * RGB_WEIGHTS[2])


def prominence_field(imp):
    """`:130-133`'s three lines, as the `(digits, unit)` pair `addNumericField` is given.

    **Extracted because it was written twice and only one copy was asserted.** `show_dialog`
    had it inline, and `tools/pfr_survey.py`'s `dialog` rows had a second copy — so the
    reference compared the *survey's* arithmetic against ij1 while the code a click runs went
    unchecked, and two mutants of it survived the pass. Fowler's Duplicated Code with a
    consequence: the duplicate was the thing under test.

    The order is the finding (`plugin-filter-runner.md` §10):

        :130  String unit = (imp.getCalibration()!=null) ? ...getValueUnit() : null;
        :131  int digits = (ip instanceof FloatProcessor || unit != null) ? 2 : 0;
        :132  if (unit.equals("Gray Value")) unit = null;

    `:131` reads `unit` and `:132` then **discards** it. `Calibration.getValueUnit()` defaults
    to `"Gray Value"` and `imp.getCalibration()` is never null, so `unit != null` is **always
    true**: the Prominence field carries two decimals on every image, 8-bit included, and the
    `digits = 0` arm is unreachable. It is transcribed as the branch it is rather than
    collapsed to `2`, because the branch is ij1's and a future `Calibration` that could be
    absent would take it.

    `:132` also dereferences `unit` with no null check, one line after a ternary that can make
    it null — ij1's own latent NPE, unreachable here because PyFiji's `Calibration` is never
    None.
    """
    cal = imp.calibration
    unit = cal.value_unit if cal is not None else None            # :130
    digits = 2 if (imp.bit_depth() == 32 or unit is not None) else 0   # :131
    if unit == "Gray Value":                                     # :132
        unit = None
    return digits, unit


def _inverted_copy(plane):
    """`ip.duplicate(); ip.invert()`, MaximumFinder.java:213-221 — the minima search.

    ij1 duplicates the processor and inverts it, so the image on screen is untouched and
    the search runs on `255 - v`. **The duplicate\'s roi is the full image** — a fresh
    `ByteProcessor` has one — so the invert covers every pixel and `:222`\'s `setRoi(roi)`
    puts the selection back afterwards.

    `ImageProcessor.invert()` is `process(INVERT, 0.0)` (`:2164`), which for a
    `ByteProcessor` is a 256-entry lookup of `255 - i` (`ImageProcessor.java:1035-1036`).

    **8-bit only, and the other three are named rather than guessed.** They are not
    `255 - v`:

      * `ShortProcessor.invert` (`:582-595`) brackets `process(INVERT)` with
        `setMinAndMax(0, range-1)` and `resetMinAndMax()` under
        `Prefs.fullRange16bitInversions`, and `range` comes from
        `ImagePlus.getDefault16bitRange()` — a preference PyFiji does not read and a
        display-range side effect that outlives the call.
      * `FloatProcessor.invert` (`:524-526`) is `max2 - (v - min2)` with `min2`/`max2` read
        from `getMin()`/`getMax()`, so **inverting a float image depends on its display
        range**, and `getMin()` *sets* `minMaxSet` as a side effect.
      * `ColorProcessor` inverts each of three channels.

    Only the 8-bit arm is measured — the reference\'s `maxima light` row — because
    `lightBackground` is a checkbox and the other three types\' rows leave it clear. A
    guess at the 16-bit rule would be an unmeasured value beside a measured one, which is
    `CONTEXT.md`\'s sixty-eighth caution.
    """
    from pyfiji.ij1.image_plus import GRAY8

    if plane.image_type != GRAY8:
        raise NotTranscribed(
            "Find Maxima\'s Light background arm calls ip.invert() on a processor of "
            f"image type {plane.image_type}. Only ByteProcessor\'s 255-v lookup is "
            "transcribed; ShortProcessor.invert needs Prefs.fullRange16bitInversions and "
            "ImagePlus.getDefault16bitRange, FloatProcessor.invert is max-(v-min) off the "
            "display range, and ColorProcessor inverts three channels")
    return plane.like(np.uint8(255) - plane.pixels)          # :214, ImageProcessor:1036


class MaximumFinder:
    """`MaximumFinder`, the maxima half. One instance per call, as ij1 assumes.

    `dirOffset` and `xyCoordinates` are instance state (`:92-93`) and ij1's own
    comment at `:1353-1354` explains why `dirOffset` is built last — a second thread
    sharing the instance must not see a half-built one. Here it means a reused
    instance carries the previous call's coordinate list, so callers make a fresh one.
    """

    #: `:77` — `DOES_ALL|NO_CHANGES|NO_UNDO`, 415. **The whole of what the runner is told**,
    #: and three consequences worth reading together: every pixel type is accepted, the
    #: image is never written (so no snapshot is taken and `imp.changes` stays false), and
    #: undo is not offered. `DOES_STACKS` is absent, so a click on a stack filters the
    #: displayed slice only — which is why the output's title carries `(n)`.
    SETUP_FLAGS = (plugin_filter.DOES_ALL | plugin_filter.NO_CHANGES
                   | plugin_filter.NO_UNDO)

    def __init__(self):
        self.width = 0
        self.height = 0
        self.dir_offset = None
        self.xy_coordinates = None      # `:93` — POINT_SELECTION, LIST and COUNT
        self.imp = None                 # `:76`, what `setup` stores
        #: `:75` — set only when a macro says `noise=` instead of `prominence=`, and it
        #: then makes `excludeOnEdges` stand in for `strict` the way it did before 1.52m.
        #: One field, one line of `run`, and it is the whole of that compatibility.
        self.old_macro = False
        self.thresholded = False        # `:78`
        self.roi_saved = False          # `:79`
        self.previewing = False         # `:80`
        self.checkboxes = None          # `:81`
        self.message_area = None        # `:83`
        self.n_passes = 0               # `:85`
        # `:88-90`, used by the watershed half alone. Transcribed with it.
        self.int_encode_x_mask = 0
        self.int_encode_y_mask = 0
        self.int_encode_shift = 0

    def make_direction_offsets(self, width, height):
        """`makeDirectionOffsets`, `:1340-1355`."""
        self.width = width
        self.height = height
        shift, mult = 0, 1
        while True:                                     # a do-while: `mult<width` is
            shift += 1                                  # tested after the first
            mult *= 2                                   # doubling, so width 1 gives
            if not mult < width:                        # shift 1 rather than 0
                break
        self.int_encode_x_mask = mult - 1
        self.int_encode_y_mask = ~self.int_encode_x_mask
        self.int_encode_shift = shift
        self.dir_offset = (-width, -width + 1, 1, width + 1,
                           width, width - 1, -1, -width - 1)

    def is_within(self, x, y, direction):
        """`isWithin`, `:1365-1387` — assumes (x,y) itself is inside."""
        xmax = self.width - 1
        ymax = self.height - 1
        if direction == 0:
            return y > 0
        if direction == 1:
            return x < xmax and y > 0
        if direction == 2:
            return x < xmax
        if direction == 3:
            return x < xmax and y < ymax
        if direction == 4:
            return y < ymax
        if direction == 5:
            return x > 0 and y < ymax
        if direction == 6:
            return x > 0
        if direction == 7:
            return x > 0 and y > 0
        return False

    # ------------------------------------------------------ the row's door (#106)
    def setup(self, arg, imp):
        """`setup`, `:115-118` — two lines, and the flags are a field not a computation.

        Unlike `GaussianBlur.setup`, nothing here is conditional: the word is fixed at
        `:77` and `setup` hands it over unchanged. `arg` is ignored, which is right —
        `Menus.java:196` registers this row with no argument at all.
        """
        self.imp = imp                                              # :116
        return self.SETUP_FLAGS                                     # :117

    def show_dialog(self, imp, command, pfr):
        """`showDialog`, `:120-155` — the dialog, and the two things it does before one.

        `ip.resetBinaryThreshold()` (`:122`) is a named absence; `thresholded` is read off
        the `ImagePlus` instead, which is where PyFiji keeps it.

        **The `noise=`/`prominence=` rewrite is a macro-compatibility hack that changes
        arithmetic** (`:124-128`). A macro written before 1.52m says `noise=10`, and ij1
        rewrites the *options string* to `prominence=10` and sets `oldMacro`, which then
        makes `run` read `excludeOnEdges` where it would read `strict` (`:225`). So the two
        renames are not independent: an old macro gets the old *meaning* as well as the old
        spelling.

        The dialog is a plain `GenericDialog`, **not** `GUI.newNonBlockingDialog` — which
        is why this row could be wired when `Gaussian Blur...` and `Multiply...` could not.
        Their `showDialog`s want the non-blocking form; this one blocks like every dialog
        PyFiji already shows.

        `messageArea` is a four-space `addMessage` used purely as somewhere to write
        *"nnn Maxima"* during a preview (`:141-142`), and `getMessage` returns the last one
        added — so the order of those two lines is load-bearing.
        """
        from pyfiji.ij1 import generic_dialog, macro

        self.thresholded = imp.is_threshold()                        # :123
        options = macro.get_options()                                # :124
        if options is not None and "noise=" in options:              # :125
            self.old_macro = True                                    # :126
            macro.set_options(options.replace("noise=", "prominence="))  # :127
        gd = generic_dialog.GenericDialog(command)                    # :129
        digits, unit = prominence_field(imp)                          # :130-132
        gd.add_numeric_field("Prominence >", TOLERANCE, digits, 6, unit)   # :133
        gd.add_checkbox("Strict", STRICT)                            # :134
        gd.add_checkbox("Exclude edge maxima", EXCLUDE_ON_EDGES)      # :135
        if self.thresholded:                                         # :136-137
            gd.add_checkbox("Above lower threshold", USE_MIN_THRESHOLD)
        gd.add_checkbox("Light background", LIGHT_BACKGROUND)         # :138
        gd.add_choice("Output type:", OUTPUT_TYPE_NAMES,              # :139
                      OUTPUT_TYPE_NAMES[DIALOG_OUTPUT_TYPE])
        gd.add_preview_checkbox(pfr, "Preview point selection")       # :140
        gd.add_message("    ")                                       # :141
        self.message_area = gd.get_message()                         # :142
        gd.add_dialog_listener(self)                                 # :143
        self.checkboxes = gd.checkbox                                # :144
        self.previewing = True                                       # :145
        gd.add_help(HELP_URL)                                        # :146
        gd.show_dialog()                                             # :147
        if gd.was_canceled:                                          # :148-149
            return plugin_filter.DONE
        self.previewing = False                                      # :150
        if not self.dialog_item_changed(gd, None):                    # :151-152
            return plugin_filter.DONE
        # `IJ.register` at `:153` keeps the statics alive against the garbage collector;
        # module state outlives the process here, so there is nothing to do.
        return self.SETUP_FLAGS                                      # :154

    def dialog_item_changed(self, gd, event):
        """`dialogItemChanged`, `:158-187` — reads the fields, in the order they were added.

        **`outputType` is not what the Choice says while previewing** (`:161`): it is forced
        to `POINT_SELECTION`, because a preview marks points on the image rather than
        opening a second window. So the same dialog produces two different output types
        depending on whether the user is looking at a preview or has pressed OK, and
        `dialogOutputType` is the one that persists to the next click.

        The threshold warning at `:171-183` is a named absence: it needs
        `IJ.showMessageWithCancel`, a modal dialog with two buttons that PyFiji has no
        equivalent of, and its effect is to clear the checkbox it is complaining about. The
        *condition* is transcribed, so an image that would provoke it gets
        `use_min_threshold` cleared without the warning — which is ij1's own outcome once
        the warning has been shown once (`thresholdWarningShown`).

        Returns `not gd.invalid_number`, so a field holding `"abc"` disables OK — this is
        the veto `notify_listeners` walks, and the runner listens after it for that reason.
        """
        global TOLERANCE, OUTPUT_TYPE, STRICT, EXCLUDE_ON_EDGES
        global USE_MIN_THRESHOLD, LIGHT_BACKGROUND, DIALOG_OUTPUT_TYPE

        TOLERANCE = gd.get_next_number()                             # :159
        if TOLERANCE < 0:                                            # :160
            TOLERANCE = 0
        OUTPUT_TYPE = POINT_SELECTION if self.previewing else DIALOG_OUTPUT_TYPE  # :161
        STRICT = gd.get_next_boolean()                               # :162
        EXCLUDE_ON_EDGES = gd.get_next_boolean()                     # :163
        if self.thresholded:                                         # :164-165
            USE_MIN_THRESHOLD = gd.get_next_boolean()
        else:
            USE_MIN_THRESHOLD = False                                # :167
        LIGHT_BACKGROUND = gd.get_next_boolean()                     # :168
        DIALOG_OUTPUT_TYPE = gd.get_next_choice_index()              # :169
        inverted_lut = self.imp.is_inverted_lut()                    # :170
        if USE_MIN_THRESHOLD and (                                    # :171
                (inverted_lut and not LIGHT_BACKGROUND)
                or (not inverted_lut and LIGHT_BACKGROUND)):
            # `:172-179`'s `IJ.showMessageWithCancel` is the named absence above.
            USE_MIN_THRESHOLD = False                                # :181
            if self.checkboxes is not None and len(self.checkboxes) > 1:
                self.checkboxes[1].state = False                     # :182
        if not gd.is_preview_active() and self.message_area is not None:  # :184
            self.message_area.text = ""                              # :185
        return not gd.invalid_number                                 # :186

    def set_n_passes(self, n_passes):
        """`setNPasses`, `:191-193` — one assignment, and it is the watershed's progress bar.

        ij1's own comment says *"for the watershed progress bar only"*, and the watershed
        half is not transcribed, so nothing reads this. Stored anyway: the runner calls it
        for every `ExtendedPlugInFilter` and a filter that refused the call would make the
        reference's `ext` group disagree about the call sequence rather than about a value.
        """
        self.n_passes = n_passes                                     # :192

    def run(self, plane, *, roi=None, mask=None, snapshot=None):
        """`run(ImageProcessor)`, `:198-247` — the row's arm, and it opens a window.

        Takes `plugin_filter_runner`'s keyword contract; `snapshot` is unread, because
        `setup` returns `NO_CHANGES` and the runner therefore never takes one. Returns
        `None` for the same reason: nothing is written back into the input image, and the
        answer is a **new** `ImagePlus` that shows itself at `:246`.

        Four things happen that the arithmetic below `find_maxima` knows nothing about:

        * **A light background inverts a copy of the pixels** (`:210-223`) and drops the
          threshold. `ip.duplicate()` first, so the input image is untouched, and the
          duplicate's roi is the full image — so the invert runs on every pixel and
          `setRoi` is re-applied afterwards. The test is
          `invertedLut != lightBackground`, i.e. an inverting LUT already means *"find
          minima"* and ticking the box on top of one turns it back into a maxima search.
        * **`Prefs.blackBackground` decides the output's LUT** (`:229-230`). False inverts
          it, so the mask's 255s draw black on white; true leaves it normal. The bit is in
          ij1's own default options, so a real Fiji reads **true** — and a JVM that never
          loaded the preferences reads false, which is why the reference sweeps both.
        * **The title carries the slice** for a stack (`:237-239`), because this filter does
          not set `DOES_STACKS` and so only ever sees one plane: `st8(1) Maxima`.
        * **The calibration is copied and then de-calibrated** (`:243-245`) — the spatial
          part is kept and the *density* function dropped, which is right, since a mask's
          0 and 255 mean nothing on the input's intensity scale.

        `isEDM` is inferred from the **title** (`:226`), not from the data: a 32-bit image
        called `EDM of …`. That is ij1's own heuristic and it is transcribed as one.
        """
        from pyfiji.ij1 import image_plus, image_processor, prefs
        from pyfiji.ij1.window_manager import WindowManager

        imp = self.imp
        image_roi = imp.roi                                          # :199
        if OUTPUT_TYPE == POINT_SELECTION and not self.roi_saved:     # :200-203
            raise NotTranscribed(
                "Find Maxima's Point Selection output calls imp.saveRoi() and then "
                "imp.setRoi(new PointRoi(...)) (MaximumFinder.java:200-202, :780-785). "
                "PyFiji has no PointRoi — issue #106 names it and does not build it — and "
                "no Undo.ROI slot for the saved selection")
        if image_roi is not None and (not image_roi.is_area()          # :204-207
                                      or OUTPUT_TYPE == SEGMENTED):
            imp.delete_roi()
            image_roi = None
        inverted_lut = imp.is_inverted_lut()                          # :208
        threshold = NO_THRESHOLD                                      # :209
        if USE_MIN_THRESHOLD:
            raise NotTranscribed(
                "Find Maxima's 'Above lower threshold' reads ip.getMinThreshold(), a "
                "per-processor threshold pair PyFiji does not model — ImagePlus carries "
                "only is_threshold()")
        roi_rect = roi
        if (inverted_lut and not LIGHT_BACKGROUND) or (               # :210
                not inverted_lut and LIGHT_BACKGROUND):
            threshold = NO_THRESHOLD                                  # :211
            plane = _inverted_copy(plane)                             # :213-221
            # `:222`'s `ip.setRoi(roi)` restores the selection the duplicate lost. Here the
            # roi travels as an argument and was never on the plane, so it is unchanged and
            # the line has nothing to do.
        strict_mode = EXCLUDE_ON_EDGES if self.old_macro else STRICT   # :225
        is_edm = (imp is not None and imp.bit_depth() == 32           # :226
                  and imp.title.startswith("EDM of "))
        out = self.find_maxima(_pixel_values(plane), TOLERANCE, strict_mode,   # :227
                               threshold, OUTPUT_TYPE, EXCLUDE_ON_EDGES,
                               is_edm, roi=roi_rect, mask=mask)
        if out is None:                                              # :228
            return None
        result_name = " Segmented" if OUTPUT_TYPE == SEGMENTED else " Maxima"  # :232-235
        outname = imp.title                                          # :236
        if imp.n_slices > 1:                                         # :237-238
            outname += f"({imp.current_slice})"
        outname += result_name                                       # :239
        if WindowManager.is_duplicate_name(outname):                  # :240
            outname = WindowManager.get_unique_name(outname)          # :241
        max_imp = image_plus.ImagePlus.from_array(outname, out)       # :242
        # `:229-230`, applied here rather than at ij1's line number: `outIp.invertLut()`
        # is a call on the **processor**, and `new ImagePlus(outname, outIp)` then takes
        # the model off it — so in PyFiji the image has to exist first. Both stores are
        # written, because `is_inverted_lut` reads `color_model` and a saved TIFF reads
        # `luts`, and ij1's one processor is behind both (ADR 0007 §2).
        if not prefs.bit(prefs.BLACK_BACKGROUND_BIT):                 # :229
            inverted = image_processor.invert_lut(max_imp.luts[0])     # :230
            max_imp.luts[0] = inverted
            max_imp.color_model = inverted
        cal = imp.calibration.copy()                                 # :243
        cal.disable_density_calibration()                            # :244
        max_imp.set_calibration(cal)                                 # :245
        max_imp.show()                                               # :246
        return None

    # ------------------------------------------------------------------ the doors

    def get_maxima(self, plane, tolerance, exclude_on_edges, strict=None, *,
                   roi=None, mask=None):
        """`getMaxima`, both overloads — `:263-265` and `:283-290`.

        With `strict` omitted this is the three-argument overload, whose entire body
        is `getMaxima(ip, tolerance, excludeOnEdges, excludeOnEdges)` (`:264`) — the
        same flag doing both jobs, which is the pair check
        [#78](https://github.com/aseeber/PyFiji/issues/78) recorded and the `door`
        group of the reference confirms row for row.

        Returns the coordinates as a list of `(x, y)`, in ij1's order — the
        `java.awt.Polygon` it hands back carries nothing else this can lose, and
        `:286-289` substitutes an **empty** polygon when no maxima were found rather
        than returning None.
        """
        if strict is None:
            strict = exclude_on_edges                                   # `:264`
        self.find_maxima(plane, tolerance, strict, NO_THRESHOLD,         # `:284-285`
                         POINT_SELECTION, exclude_on_edges, False,
                         roi=roi, mask=mask)
        if self.xy_coordinates is None:                                 # `:286-289`
            return []
        return self.xy_coordinates

    def find_maxima(self, plane, tolerance, strict, threshold, output_type,
                    exclude_on_edges, is_edm, *, roi=None, mask=None):
        """`findMaxima`, the seven-argument one both doors reach — `:487-560`.

        Returns a `(height, width)` uint8 array of 0 and 255 for the image output
        types, or None for `POINT_SELECTION`/`LIST`/`COUNT` — where the answer is in
        `self.xy_coordinates` instead, exactly as ij1 leaves it.
        """
        values = java_float(plane)
        height, width = values.shape
        if self.dir_offset is None:                                     # `:489`
            self.make_direction_offsets(width, height)
        if roi is None:
            roi = (0, 0, width, height)     # `ip.getRoi()` is never null; an unset
        roi_x, roi_y, roi_w, roi_h = roi    # roi is the whole image
        if threshold != NO_THRESHOLD:
            # `:492-494` converts an uncalibrated threshold through the calibration
            # table. Unreachable here: PyFiji builds no table, so `getCalibrationTable`
            # is always null and the guard's second term is always false.
            pass
        types = bytearray(width * height)                               # `:495-496`
        sub = values[roi_y:roi_y + roi_h, roi_x:roi_x + roi_w]
        global_min = java_float(sub.min())                              # `:499-505`
        global_max = java_float(sub.max())
        maximum_possible = bool(global_max > global_min)                 # `:506`
        if strict and global_max - global_min <= tolerance:              # `:507-508`
            maximum_possible = False

        if threshold != NO_THRESHOLD:                                    # `:510-511`
            threshold -= (float(global_max) - float(global_min)) * 1e-6
        exclude_edges_now = exclude_on_edges and output_type != SEGMENTED  # `:513`

        true_heights = (_true_edm_heights(values, self.dir_offset, width, height)
                        if is_edm else values)
        max_points = (self._sorted_max_points(values, true_heights, types, roi,
                                              exclude_edges_now, is_edm, global_min,
                                              global_max, threshold)
                      if maximum_possible else [])                      # `:517-518`
        max_sorting_error = np.float32(0)                               # `:521-523`
        if plane.dtype == np.float32:
            max_sorting_error = java_float(np.float32(1.1) * (
                SQRT2 / np.float32(2) if is_edm
                else (global_max - global_min) / np.float32(2e9)))
        self._analyze_and_mark_maxima(values, true_heights, types, max_points,
                                      exclude_edges_now, is_edm, global_min,
                                      tolerance, strict, output_type,
                                      max_sorting_error)
        if output_type in (POINT_SELECTION, LIST, COUNT):               # `:526-527`
            return None

        if output_type == SEGMENTED:                                    # `:531-543`
            raise NotTranscribed(
                "MaximumFinder's watershed half is not built: make8bit, "
                "cleanupMaxima, watershedSegment, cleanupExtraLines, "
                "watershedPostProcess and deleteEdgeParticles (which needs "
                "ij.gui.Wand). See the module docstring.")
        mask_bit = OUTPUT_TYPE_MASKS[output_type]                       # `:544-547`
        out = np.frombuffer(bytes(types), dtype=np.uint8).copy()
        out = np.where((out & mask_bit) != 0, 255, 0).astype(np.uint8)
        out = out.reshape(height, width)

        # `:550-557`. The roi block always runs, because `roi` is never null; with a
        # full-image rectangle and no mask every test below is false.
        out[:roi_y, :] = 0
        out[roi_y + roi_h:, :] = 0
        out[:, :roi_x] = 0
        out[:, roi_x + roi_w:] = 0
        if mask is not None:
            inside = np.asarray(mask, dtype=np.uint8).reshape(roi_h, roi_w) != 0
            window = out[roi_y:roi_y + roi_h, roi_x:roi_x + roi_w]
            out[roi_y:roi_y + roi_h, roi_x:roi_x + roi_w] = np.where(inside,
                                                                     window, 0)
        return out

    # ------------------------------------------------------------------ the passes

    def _sorted_max_points(self, values, true_heights, types, roi, exclude_edges_now,
                           is_edm, global_min, global_max, threshold):
        """`getSortedMaxPoints`, `:574-629` — every local maximum, sorted by height.

        The local-maximum test is vectorised; the encoding is not sensitive to walk
        order, for the reason the module docstring gives (the pixel offset is in the
        sort key, so `Arrays.sort` imposes a total order regardless).

        ij1's neighbour test is `vNeighbor > v && vNeighborTrue > vTrue` (`:599`) —
        **both**, which for a non-EDM is one comparison written twice and for an EDM
        is two different ones. A pixel is not a maximum only if some in-bounds
        neighbour beats it on both.
        """
        width, height = self.width, self.height
        roi_x, roi_y, roi_w, roi_h = roi
        v = values[roi_y:roi_y + roi_h, roi_x:roi_x + roi_w]
        v_true = true_heights[roi_y:roi_y + roi_h, roi_x:roi_x + roi_w]

        is_max = v != global_min                                        # `:587`
        if exclude_edges_now:                                           # `:588`
            ys, xs = np.mgrid[roi_y:roi_y + roi_h, roi_x:roi_x + roi_w]
            is_max &= ~((xs == 0) | (xs == width - 1)
                        | (ys == 0) | (ys == height - 1))
        if threshold != NO_THRESHOLD:                                   # `:589`
            is_max &= ~(v < threshold)

        for d in range(8):                                              # `:595-604`
            nb = _shift(values, d)[roi_y:roi_y + roi_h, roi_x:roi_x + roi_w]
            nb_true = _shift(true_heights, d)[roi_y:roi_y + roi_h,
                                              roi_x:roi_x + roi_w]
            within = self._within_plane(d, roi)
            is_max &= ~(within & (nb > v) & (nb_true > v_true))

        # `:605-608`. The marks go in at the pixel's own offset; ij1's comment at
        # `:565` and `:572` warns twice that for a roi those positions are shifted
        # w.r.t. the input — that warning is about *reading* `typeP` as an image, not
        # about the offsets, which are absolute here as they are there.
        ys, xs = np.nonzero(is_max)
        offsets = (ys + roi_y) * width + (xs + roi_x)
        for off in offsets:
            types[off] = MAXIMUM

        # `:614`. The division is `double`, the cast to float32 comes after.
        v_factor = java_float(2e9 / (float(global_max) - float(global_min)))
        f_values = (v_true if is_edm else v)[is_max]                    # `:620`
        i_values = java_int(java_float(java_float(f_values - global_min)   # `:621`
                                       * v_factor))
        max_points = [(int(iv) << 32) | int(off)                         # `:622`
                      for iv, off in zip(i_values, offsets)]
        max_points.sort()                                               # `:626`
        return max_points

    def _within_plane(self, d, roi):
        """`isWithin` for every pixel of the roi at once, `:596`.

        `isInner || isWithin(x, y, d)` — the first term is ij1's own fast path and
        `:594` says it is "not necessary", so only the second is transcribed.
        """
        roi_x, roi_y, roi_w, roi_h = roi
        ys, xs = np.mgrid[roi_y:roi_y + roi_h, roi_x:roi_x + roi_w]
        xmax, ymax = self.width - 1, self.height - 1
        dx, dy = DIR_X_OFFSET[d], DIR_Y_OFFSET[d]
        ok = np.ones(xs.shape, dtype=bool)
        if dx > 0:
            ok &= xs < xmax
        elif dx < 0:
            ok &= xs > 0
        if dy > 0:
            ok &= ys < ymax
        elif dy < 0:
            ok &= ys > 0
        return ok

    def _analyze_and_mark_maxima(self, values, true_heights, types, max_points,
                                 exclude_edges_now, is_edm, global_min, tolerance,
                                 strict, output_type, max_sorting_error):
        """`analyzeAndMarkMaxima`, `:645-825` — which local maxima survive.

        A literal transcription, loops and all. It is not vectorisable even in
        principle: each maximum floods outward marking `PROCESSED`, and whether the
        *next* one is a maximum depends on what the previous flood touched (`:691`).
        The `sortingError` retry (`:702-709`, `:732-734`) restarts a flood from a
        point the sort had placed later, after resetting every mark it made.
        """
        width, height = self.width, self.height
        flat = values.ravel()
        true_flat = true_heights.ravel()
        edm_pixels = flat if is_edm else None                           # `:648`
        n_max = len(max_points)
        p_list = [0] * (width * height)                                 # `:650`
        self.xy_coordinates = None                                      # `:651`
        display_or_count = output_type in (POINT_SELECTION, LIST, COUNT)  # `:653`
        if display_or_count:
            self.xy_coordinates = []                                    # `:654-655`
        roi = self.imp.roi if self.imp is not None else None            # `:656-657`

        tolerance_f = java_float(tolerance)          # `:701`'s `(float)tolerance`
        dir_offset = self.dir_offset

        for i_max in range(n_max - 1, -1, -1):                          # `:659`
            offset0 = max_points[i_max] & 0xFFFFFFFF                    # `:661`
            if types[offset0] & PROCESSED:                              # `:663-664`
                continue
            x0 = offset0 % width                                        # `:666`
            y0 = offset0 // width                                       # `:667`
            v0 = true_flat[offset0] if is_edm else flat[offset0]        # `:668`
            while True:                                                 # `:670`
                p_list[0] = offset0                                     # `:671`
                types[offset0] |= (EQUAL | LISTED)                      # `:672`
                list_len = 1                                            # `:673`
                list_i = 0                                              # `:674`
                is_edge_maximum = (x0 == 0 or x0 == width - 1           # `:675`
                                   or y0 == 0 or y0 == height - 1)
                sorting_error = False                                   # `:676`
                max_possible = True                                     # `:677`
                x_equal = float(x0)                                     # `:678`
                y_equal = float(y0)                                     # `:679`
                n_equal = 1                                             # `:680`
                while True:                                             # `:681`
                    offset = p_list[list_i]                             # `:682`
                    x = offset % width                                  # `:683`
                    y = offset // width                                 # `:684`
                    for d in range(8):                                  # `:686`
                        offset2 = offset + dir_offset[d]                # `:687`
                        if not self.is_within(x, y, d):                 # `:688`
                            continue
                        if types[offset2] & LISTED:
                            continue
                        if is_edm and edm_pixels[offset2] <= 0:         # `:689-690`
                            continue
                        if types[offset2] & PROCESSED:                  # `:691-694`
                            max_possible = False
                            break
                        x2 = x + DIR_X_OFFSET[d]                        # `:695`
                        y2 = y + DIR_Y_OFFSET[d]                        # `:696`
                        v2 = true_flat[offset2] if is_edm else flat[offset2]  # `:697`
                        if v2 > v0 + max_sorting_error:                 # `:698-700`
                            max_possible = False
                            break
                        if v2 >= v0 - tolerance_f:                      # `:701`
                            if v2 > v0:                                 # `:702-708`
                                sorting_error = True
                                offset0 = offset2
                                v0 = v2
                                x0 = x2
                                y0 = y2
                            p_list[list_len] = offset2                  # `:710`
                            list_len += 1                               # `:711`
                            types[offset2] |= LISTED                    # `:712`
                            if ((x2 == 0 or x2 == width - 1             # `:713`
                                 or y2 == 0 or y2 == height - 1)
                                    and (strict or v2 >= v0)):
                                is_edge_maximum = True                  # `:714`
                                if exclude_edges_now:                   # `:715-718`
                                    max_possible = False
                                    break
                            if v2 == v0:                                # `:720-725`
                                types[offset2] |= EQUAL
                                x_equal += x2
                                y_equal += y2
                                n_equal += 1
                    list_i += 1                                         # `:729`
                    if not list_i < list_len:                           # `:730`
                        break

                if sorting_error:                                       # `:732-734`
                    for list_i in range(list_len):
                        types[p_list[list_i]] = 0
                else:
                    reset_mask = ~(LISTED if max_possible               # `:736`
                                   else (LISTED | EQUAL)) & 0xFF
                    x_equal /= n_equal                                  # `:737`
                    y_equal /= n_equal                                  # `:738`
                    min_dist2 = 1e20                                    # `:739`
                    nearest_i = 0                                       # `:740`
                    for list_i in range(list_len):                      # `:741`
                        offset = p_list[list_i]                         # `:742`
                        x = offset % width                              # `:743`
                        y = offset // width                             # `:744`
                        types[offset] &= reset_mask                     # `:745`
                        types[offset] |= PROCESSED                      # `:746`
                        if max_possible:                                # `:747`
                            types[offset] |= MAX_AREA                   # `:748`
                            if types[offset] & EQUAL:                   # `:749`
                                dist2 = ((x_equal - x) * (x_equal - x)  # `:750`
                                         + (y_equal - y) * (y_equal - y))
                                if dist2 < min_dist2:                   # `:751-754`
                                    min_dist2 = dist2
                                    nearest_i = list_i
                    if max_possible:                                    # `:758`
                        offset = p_list[nearest_i]                      # `:759`
                        types[offset] |= MAX_POINT                       # `:760`
                        # `:761` reads the **static**, not `exclude_edges_now`.
                        if display_or_count and not (EXCLUDE_ON_EDGES
                                                     and is_edge_maximum):
                            x = offset % width                          # `:762`
                            y = offset // width                         # `:763`
                            if roi is None or roi.contains(x, y):       # `:764`
                                self.xy_coordinates.append((x, y))      # `:765`
                if not sorting_error:                                   # `:769`
                    break

        if n_max == 0:                                                  # `:771-772`
            fill = PROCESSED | MAX_AREA
            for i in range(len(types)):
                types[i] = fill

        if display_or_count and self.xy_coordinates is None:            # `:775-776`
            self.xy_coordinates = []
