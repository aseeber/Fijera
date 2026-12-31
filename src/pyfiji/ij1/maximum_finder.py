"""TRANSCRIPTION — ij/plugin/filter/MaximumFinder.java, whole.

`Process ▸ Find Maxima...` (`Menus.java:196`, no argument), and the first class from
**`ij/plugin/filter`** transcribed here. Reference:
`docs/wayfinder/find-maxima-reference.tsv`, 1472 rows measured from ij1 1.54p itself;
findings in `docs/wayfinder/find-maxima.md` (#85, #107).

**The watershed half arrived with [#107](https://github.com/aseeber/PyFiji/issues/107)**,
and this file used to say "the maxima of one plane" because it was only that. `make8bit`,
`cleanupMaxima`, `watershedSegment`, `processLevel`, `makeFateTable`, `cleanupExtraLines`,
`nRadii`, `removeLineFrom`, `watershedPostProcess` and `deleteEdgeParticles` are all
below, so `output_type=SEGMENTED` answers. It cost two further transcriptions —
`wand.py` and `polygon_filler.py`, because `deleteEdgeParticles` traces each edge
particle's boundary and fills the polygon — and it turned the reference's 320
measured-but-unasserted rows into asserted ones: **1464 agree, 0 disagree.**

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

**All six output types now run.**
`dialogOutputType` starts at `POINT_SELECTION` (`:65`), which installs a `POINT`
selection via `imp.save_roi()` / `imp.set_roi(...)` (`:200-203`, `:778-786`);
`Single Points`, `Maxima Within Tolerance`, and `Segmented Particles` open an image, and
`LIST` and `COUNT` fill and show the system `ResultsTable` (`:787-821`, `#122`). All six
compute the *same* coordinates (`displayOrCount`, `:653`).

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

  * **The watershed's escape key and its debug movie.** `IJ.escapePressed()` at `:1177`
    is the only way `watershedSegment` returns false, which is the only way a
    `SEGMENTED` `findMaxima` returns null with maxima present; and `IJ.debugMode` shows
    a "Segmentation Movie" of selected levels (`:1123-1128`, `:1216-1219`). Both named on
    `_watershed_segment`, along with `addProgress` and the `IJ.log("ERROR")` at `:1190`.
  * **The threshold warning** (`:171-183`) is **no longer here** — #167 transcribed it
    whole, `thresholdWarningShown` and the `return false` included, because
    `IJ.showMessageWithCancel` turned out to be four lines over a `GenericDialog` and not
    a mechanism at all. `ij.show_message_with_cancel` holds that reading; what is left of
    this row's absences is a *window*, which every dialog row shares.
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

import os

import numpy as np

from . import plugin_filter
from .float_processor import java_float, java_int
from .ij import IJ
from .polygon_filler import traced_polygon_mask
from .shortfall import NotTranscribed as CommandNotTranscribed
from .wand import Wand

try:
    import fijera_accel as _fijera_accel
except ImportError:
    _fijera_accel = None

#: `IJ.URL2+"/docs/menus/process.html#find-maxima"`, `:146`. Spelled out for the reason
#: `folder_opener.HELP_URL` is: `IJ.URL2` is a constant and joining it here would put a
#: second spelling of the stem in a second module.
HELP_URL = "http://imagej.net/ij/docs/menus/process.html#find-maxima"

#: `ImageProcessor.java` — the sentinel that means "no minimum height".
NO_THRESHOLD = -808080.0

#: `:174-177`, the three lines `IJ.showMessageWithCancel` is given. Its own quoting of
#: *"Above Lower Threshold"* is title case and the checkbox it names is labelled
#: *"Above lower threshold"* (`:137`), which is ij1's and is left alone.
THRESHOLD_WARNING = ('"Above Lower Threshold" option cannot be used\n'
                     "when finding minima (image with light background\n"
                     "or image with dark background and inverting LUT).")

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
#: Its initial value is `POINT_SELECTION`, so a fresh Find Maxima click installs a point
#: selection on `imp`.
DIALOG_OUTPUT_TYPE = POINT_SELECTION
#: `:72` — the *"Above lower threshold"* checkbox, which only appears on a thresholded
#: image (`:136-137`).
USE_MIN_THRESHOLD = False
#: `:74` — *"Light background"*, which turns the whole search into a minima search.
LIGHT_BACKGROUND = False


class NotTranscribed(CommandNotTranscribed):
    """Subclasses `shortfall.NotTranscribed` for `MaximumFinder` (retained for
    `test_refusal_hierarchy`; all `MaximumFinder` arms in this module are transcribed).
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
    values = java_float(values)
    out = values.copy()
    if width < 3 or height < 3:
        return out                      # every pixel is an edge pixel, so `:885`
                                        # returns `v` for all of them
    two_f32 = np.float32(2)
    one_f32 = np.float32(1)
    half_sqrt2 = java_float(np.float32(0.5) * SQRT2)
    for y0 in range(1, height - 1, 128):
        y1 = min(height - 1, y0 + 128)
        core = values[y0:y1, 1:-1]
        true_h = java_float(core + half_sqrt2)
        ridge_or_max = np.zeros(core.shape, dtype=bool)
        tmp = np.empty_like(core)
        h = np.empty_like(core)
        for d in range(4):                                          # `:890`
            d2 = (d + 4) % 8                                        # `:891`
            dy1, dx1 = DIR_Y_OFFSET[d], DIR_X_OFFSET[d]
            dy2, dx2 = DIR_Y_OFFSET[d2], DIR_X_OFFSET[d2]
            v1 = values[y0 + dy1:y1 + dy1, 1 + dx1:width - 1 + dx1]
            v2 = values[y0 + dy2:y1 + dy2, 1 + dx2:width - 1 + dx2]
            both = (core >= v1) & (core >= v2)                      # `:895`
            ridge_or_max |= both
            with np.errstate(over="ignore"):
                np.add(v1, v2, out=tmp)
                tmp /= two_f32                                      # `:897`
                np.minimum(v1, v2, out=h)                           # `:899`
                np.copyto(h, tmp, where=both)
                h += one_f32 if d % 2 == 0 else SQRT2               # `:901`
            np.copyto(true_h, h, where=true_h > h)                  # `:902`
        np.copyto(true_h, core, where=~ridge_or_max)                # `:904`
        np.copyto(out[y0:y1, 1:-1], true_h, where=core != 0)        # `:885`, v==0
    return out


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
#:
#: **And that row is built now** ([#224](https://github.com/aseeber/PyFiji/issues/224)), so
#: this literal is a second copy of a value the user can change and a shortfall rather than
#: a default — the same one `type_converter.RGB_WEIGHTS`' note spells out in full. Both are
#: named by `options.NOT_TRANSCRIBED['weights']`; reading
#: `color_processor.weighting_factors()` closes both at once, and neither moves until
#: something measures the weighted arm.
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

    ij1 duplicates the processor and inverts the full plane, so the image on screen is
    untouched and `:222`'s `setRoi(roi)` puts the selection back afterwards. Delegates to
    `image_processor.invert(plane)`, which covers all four pixel types (`ByteProcessor`
    `255 - v`, `ShortProcessor.invert`, `FloatProcessor` `max2 - (v - min2)`, and
    `ColorProcessor` three-channel `255 - v`).
    """
    from pyfiji.ij1 import image_processor

    return image_processor.invert(plane)                    # :213-215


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
        #: `:82`, and **it is not one of the statics** — the six remembered dialog
        #: parameters are `private static` (`:47-74`) and are module globals here, while
        #: this one is a plain instance field and so is an attribute. The difference is the
        #: whole of its meaning: it does not remember that the user has been warned once
        #: this *session*, it remembers it once per **dialog**, and `dialog_item_changed`
        #: runs at least twice per dialog. #167; the field list used to jump `:81` to `:83`.
        self.threshold_warning_shown = False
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

        ~~*"`ip.resetBinaryThreshold()` (`:122`) is a named absence"*~~ — **it is not, and had
        stopped being one before this sentence was last read.**
        [#167](https://github.com/aseeber/PyFiji/issues/167) built `reset_binary_threshold`,
        and the call at the head of this body is its third caller; the comment there says so.
        The reason the struck sentence gave — that `thresholded` is read off the `ImagePlus`
        instead, which is where PyFiji keeps it — is true of `:123` and was never what `:122`
        does. [#195](https://github.com/aseeber/PyFiji/issues/195) found it, by sweeping for an
        absence whose call the same module makes live; `tools/silent_arms.py` is that sweep and
        this line is the defect it was built on.

        **The `noise=`/`prominence=` rewrite is a macro-compatibility hack that changes
        arithmetic** (`:124-128`). A macro written before 1.52m says `noise=10`, and ij1
        rewrites the *options string* to `prominence=10` and sets `oldMacro`, which then
        makes `run` read `excludeOnEdges` where it would read `strict` (`:225`). So the two
        renames are not independent: an old macro gets the old *meaning* as well as the old
        spelling.

        The dialog is a plain `GenericDialog`, **not** `GUI.newNonBlockingDialog` — which
        is why this row could be wired first, when `Gaussian Blur...` and `Multiply...` had
        not been. **The rest of that sentence was wrong and #145 corrected it**: the factory's
        else-arm (`GUI.java:291-292`) returns exactly the dialog this method builds, so what
        the other three `showDialog`s wanted was already here and all three now run. What is
        left is `IJ.setupDialog`, which this row does **not** call — `MaximumFinder.java:154`
        returns `flags` directly — so this is still the only one of the four that a click can
        run with a stack in front.

        `messageArea` is a four-space `addMessage` used purely as somewhere to write
        *"nnn Maxima"* during a preview (`:141-142`), and `getMessage` returns the last one
        added — so the order of those two lines is load-bearing.
        """
        from pyfiji.ij1 import generic_dialog, macro

        # `:122`, and it is the line that decides whether this row has a threshold checkbox
        # at all. A **third** caller of `reset_binary_threshold`, missing until #167: an
        # image left binary by `Make Binary` or `Convert to Mask` carries a degenerate
        # `min==max` pair under `NO_LUT_UPDATE`, and without this it reads as thresholded
        # here and gets an `Above lower threshold` box ij1 does not show.
        imp.reset_binary_threshold()                                 # :122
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

        **The threshold warning at `:171-183` is transcribed whole as of #167**, including
        the `return false` at `:179`, and the thing that had been named as a missing
        mechanism was a `GenericDialog` all along — see `IJ.show_message_with_cancel`. What
        was here before transcribed the *condition* and both writes, skipped
        `thresholdWarningShown` (`:82`) and defended the gap as *"ij1's own outcome once the
        warning has been shown once"*. That sentence is true and its reason is wrong, and
        the reason is the interesting half:

        * **`thresholdWarningShown` is not static.** It is a plain instance field sitting
          among six `private static` parameters, so it is false again on the next click. It
          does not mean *"the user has been told this session"*; it means *"not twice in
          this dialog"* — and `dialog_item_changed` runs **at least twice per dialog**, once
          from `dispose`'s `finalize_recording` and once from `show_dialog:151`.
        * **So the `:179` veto is unreachable, in both arms of the macro fork, for two
          different reasons.** Under macro options the box is a `GenericDialog` that shows
          nothing and answers OK, so `not ...` is false whatever `previewing` says. Outside
          one, the first call is always `finalize_recording`'s, which runs with `previewing`
          still true (`:145` precedes `:147`), and `&& !previewing` **discards** that
          answer — so by `:151` the flag is set and the box is skipped. A cancel cannot
          reach the one call that would act on it.
        * **Which makes the flag load-bearing rather than decorative, and `:182` is why.**
          `checkboxes.elementAt(1)` is the *second* checkbox added — `Exclude edge maxima`
          (`:135`) — not `Above lower threshold` (`:137`), which is the third whenever this
          branch can run at all. ij1's comment at `:182` names the box it does not untick.
          So the ticked box survives the warning, the condition is still true at `:151`, and
          only the flag stops a second warning. Under macro options `get_next_boolean` reads
          the options string rather than the widget (`GenericDialog.java:1347-1351`), so the
          untick could not have helped there in any case.

        The off-by-one is ij1's and is transcribed as ij1 wrote it. It is visible: after the
        warning, `Exclude edge maxima` silently clears and `Above lower threshold` stays
        ticked while `useMinThreshold` is false underneath it.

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
            if not self.threshold_warning_shown:                      # :172
                if (not IJ.show_message_with_cancel("Find Maxima", THRESHOLD_WARNING)
                        and not self.previewing):                    # :173-178
                    # `:179`. ij1's own comment: *"if faulty input is not detected during
                    # preview, cancel quits"*. Unreachable — see the docstring — and
                    # transcribed because a branch left out for looking unreachable is the
                    # filter that becomes a silence.
                    return False
            self.threshold_warning_shown = True                      # :180
            USE_MIN_THRESHOLD = False                                # :181
            if self.checkboxes is not None and len(self.checkboxes) > 1:
                # `:182` unticks `Exclude edge maxima`, not the box it says. ij1's.
                self.checkboxes[1].state = False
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
            imp.save_roi()                                           # :201
            self.roi_saved = True                                    # :202
        if image_roi is not None and (not image_roi.is_area()          # :204-207
                                      or OUTPUT_TYPE == SEGMENTED):
            imp.delete_roi()
            image_roi = None
        inverted_lut = imp.is_inverted_lut()                          # :208
        threshold = (float(imp.min_threshold)
                     if USE_MIN_THRESHOLD and imp.is_threshold()
                     else NO_THRESHOLD)                              # :209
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
        # `prefs.black_background()` and not `prefs.bit(BLACK_BACKGROUND_BIT)`, which is what
        # this read used to be: #154 gave the field an override slot, because `Thresholder`
        # assigns it for the length of one conversion. Two spellings of one static is how they
        # come apart, and here they would come apart inside a single click — see
        # `prefs._black_background`.
        if not prefs.black_background():                               # :229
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
        # ImageJ's comparisons ignore NaN and leave both sentinels untouched
        # for an all-NaN ROI (:497-505). Infinities still participate.
        limit = np.finfo(np.float32).max
        global_min = np.fmin.reduce(sub, axis=None, initial=limit)
        global_max = np.fmax.reduce(sub, axis=None, initial=-limit)
        maximum_possible = bool(global_max > global_min)                 # `:506`
        with np.errstate(over="ignore"):
            global_range = java_float(float(global_max) - float(global_min))
        if strict and maximum_possible and global_range <= tolerance:    # `:507-508`
            maximum_possible = False

        if threshold != NO_THRESHOLD:                                    # `:510-511`
            threshold = float(threshold) - float(global_range) * 1e-6
        exclude_edges_now = exclude_on_edges and output_type != SEGMENTED  # `:513`

        true_heights = (_true_edm_heights(values, self.dir_offset, width, height)
                        if is_edm else values)
        max_points = (self._sorted_max_points(values, true_heights, types, roi,
                                              exclude_edges_now, is_edm, global_min,
                                              global_max, threshold)
                      if maximum_possible else np.empty(0, dtype=np.int64))  # `:517-518`
        max_sorting_error = np.float32(0)                               # `:521-523`
        if plane.dtype == np.float32 and maximum_possible:
            with np.errstate(over="ignore"):
                max_sorting_error = java_float(np.float32(1.1) * (
                    SQRT2 / np.float32(2) if is_edm
                    else global_range / np.float32(2e9)))
        self._analyze_and_mark_maxima(values, true_heights, types, max_points,
                                      exclude_edges_now, is_edm, global_min,
                                      tolerance, strict, output_type,
                                      max_sorting_error)
        del true_heights
        if output_type in (POINT_SELECTION, LIST, COUNT):               # `:526-527`
            return None

        if output_type == SEGMENTED:                                    # `:531-541`
            # `:533`'s comment says why 8-bit images are converted too: "the calibration
            # may have a negative slope", so the byte values a watershed climbs are not
            # necessarily the input's.
            out_pixels = self._make8bit(values, types, is_edm, global_min,
                                        global_max, threshold)          # `:534`
            self._cleanup_maxima(out_pixels, types, max_points)          # `:536`
            if not self._watershed_segment(out_pixels):                  # `:538-539`
                return None                                             # user cancelled
            if not is_edm:                                              # `:540`
                self._cleanup_extra_lines(out_pixels)
            self._watershed_post_process(out_pixels)                     # `:541`
            if exclude_on_edges:                                        # `:542`
                # The **argument**, not `excludeEdgesNow` — which `:513` deliberately
                # cleared for a segmentation, because the exclusion cannot happen until
                # the particles exist. This is the line #85's mutation pass found inert
                # for the trivial reason that every SEGMENTED row refused.
                self._delete_edge_particles(out_pixels, types)
            out = np.frombuffer(out_pixels, dtype=np.uint8).reshape(height, width).copy()
        else:
            mask_bit = OUTPUT_TYPE_MASKS[output_type]                   # `:544-547`
            out = np.where((np.frombuffer(types, dtype=np.uint8) & mask_bit) != 0,
                           np.uint8(255), np.uint8(0)).reshape(height, width)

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
        if exclude_edges_now and roi_h > 0 and roi_w > 0:               # `:588`
            if roi_y <= 0 < roi_y + roi_h:
                is_max[-roi_y, :] = False
            if roi_y <= height - 1 < roi_y + roi_h:
                is_max[height - 1 - roi_y, :] = False
            if roi_x <= 0 < roi_x + roi_w:
                is_max[:, -roi_x] = False
            if roi_x <= width - 1 < roi_x + roi_w:
                is_max[:, width - 1 - roi_x] = False
        if threshold != NO_THRESHOLD:                                   # `:589`
            # Java promotes the float pixel to the double threshold's precision.
            is_max &= ~np.less(v, threshold, signature=(np.float64, np.float64, np.bool_))

        y0, y1 = roi_y, roi_y + roi_h
        x0, x1 = roi_x, roi_x + roi_w
        for d in range(8):                                              # `:595-604`
            dx, dy = DIR_X_OFFSET[d], DIR_Y_OFFSET[d]
            vy0 = y0 if y0 >= -dy else -dy
            vy1 = y1 if y1 <= height - dy else height - dy
            vx0 = x0 if x0 >= -dx else -dx
            vx1 = x1 if x1 <= width - dx else width - dx
            if vy0 >= vy1 or vx0 >= vx1:
                continue
            v_sub = values[vy0:vy1, vx0:vx1]
            nb = values[vy0 + dy:vy1 + dy, vx0 + dx:vx1 + dx]
            if is_edm:
                vt_sub = true_heights[vy0:vy1, vx0:vx1]
                nbt = true_heights[vy0 + dy:vy1 + dy, vx0 + dx:vx1 + dx]
                is_max[vy0 - y0:vy1 - y0, vx0 - x0:vx1 - x0] &= ~((nb > v_sub) & (nbt > vt_sub))
            else:
                is_max[vy0 - y0:vy1 - y0, vx0 - x0:vx1 - x0] &= ~(nb > v_sub)

        # `:605-608`. The marks go in at the pixel's own offset; ij1's comment at
        # `:565` and `:572` warns twice that for a roi those positions are shifted
        # w.r.t. the input — that warning is about *reading* `typeP` as an image, not
        # about the offsets, which are absolute here as they are there.
        ys, xs = np.nonzero(is_max)
        offsets = (ys.astype(np.int64) + roi_y) * width + (xs.astype(np.int64) + roi_x)
        if offsets.size:
            np.frombuffer(types, dtype=np.uint8)[offsets] = MAXIMUM

        # `:614`. `globalMax - globalMin` is `float` subtraction (can overflow
        # to +inf); the division is `double`, the cast to float32 comes after.
        with np.errstate(over="ignore"):
            v_range = float(java_float(float(global_max) - float(global_min)))
        v_factor = java_float(2e9 / v_range)
        if v_factor == 0:
            # An infinite range maps every sort key to zero (Java casts NaN
            # to 0 too). The offsets are already in ascending raster order.
            return offsets
        f_values = (v_true if is_edm else v)[ys, xs]                    # `:620`
        i_values = java_int(java_float(java_float(f_values - global_min)   # `:621`
                                       * v_factor))
        max_points = (i_values.astype(np.int64) << np.int64(32)) | offsets  # `:622`
        max_points.sort()                                               # `:626`
        return max_points

    def _within_plane(self, d, roi):
        """`isWithin` for every pixel of the roi at once, `:596`.

        `isInner || isWithin(x, y, d)` — the first term is ij1's own fast path and
        `:594` says it is "not necessary", so only the second is transcribed.
        """
        roi_x, roi_y, roi_w, roi_h = roi
        xmax, ymax = self.width - 1, self.height - 1
        dx, dy = DIR_X_OFFSET[d], DIR_Y_OFFSET[d]
        ok = np.ones((roi_h, roi_w), dtype=bool)
        if roi_h == 0 or roi_w == 0:
            return ok
        if dx > 0:
            x_cut = xmax - roi_x
            if x_cut < roi_w:
                ok[:, max(0, x_cut):] = False
        elif dx < 0:
            x_cut = 1 - roi_x
            if x_cut > 0:
                ok[:, :min(roi_w, x_cut)] = False
        if dy > 0:
            y_cut = ymax - roi_y
            if y_cut < roi_h:
                ok[max(0, y_cut):, :] = False
        elif dy < 0:
            y_cut = 1 - roi_y
            if y_cut > 0:
                ok[:min(roi_h, y_cut), :] = False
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
        w1, h1 = width - 1, height - 1
        heights_arr = np.ascontiguousarray(true_heights if is_edm else values,
                                           dtype=np.float32).ravel()
        heights = memoryview(heights_arr)
        edm_arr = (np.ascontiguousarray(values, dtype=np.float32).ravel()
                   if is_edm else None)                                 # `:648`
        edm_pixels = memoryview(edm_arr) if edm_arr is not None else None
        n_max = len(max_points)
        mp_arr = np.ascontiguousarray(max_points, dtype=np.int64)
        mp_mv = memoryview(mp_arr)
        total_px = width * height
        p_dt = np.uint32 if total_px <= 0xFFFFFFFF else np.int64
        p_cap = min(total_px, 4096) if total_px > 0 else 1
        p_buf = np.empty(p_cap, dtype=p_dt)                             # `:650`
        p_list = memoryview(p_buf)
        self.xy_coordinates = None                                      # `:651`
        display_or_count = output_type in (POINT_SELECTION, LIST, COUNT)  # `:653`
        if display_or_count:
            self.xy_coordinates = []                                    # `:654-655`
        roi = self.imp.roi if self.imp is not None else None            # `:656-657`

        tolerance_f = java_float(tolerance)          # `:701`'s `(float)tolerance`
        if _fijera_accel is not None and os.environ.get("FIJERA_NO_ACCEL") != "1":
            cands = _fijera_accel.maxfinder_analyze_and_mark(
                heights_arr, edm_arr, types, mp_arr, width, height,
                bool(is_edm), bool(exclude_edges_now), bool(EXCLUDE_ON_EDGES),
                float(tolerance_f), bool(strict), float(max_sorting_error),
                bool(display_or_count),
            )
            if display_or_count:
                self.xy_coordinates = (
                    [(x, y) for x, y in cands if roi.contains(x, y)]
                    if roi is not None else cands
                )
        else:
            dir_triples = tuple(zip(self.dir_offset, DIR_X_OFFSET, DIR_Y_OFFSET, strict=True))

            for i_max in range(n_max - 1, -1, -1):                          # `:659`
                offset0 = mp_mv[i_max] & 0xFFFFFFFF                         # `:661`
                if types[offset0] & PROCESSED:                              # `:663-664`
                    continue
                x0 = offset0 % width                                        # `:666`
                y0 = offset0 // width                                       # `:667`
                v0 = heights[offset0]                                       # `:668`
                while True:                                                 # `:670`
                    p_list[0] = offset0                                     # `:671`
                    types[offset0] |= (EQUAL | LISTED)                      # `:672`
                    list_len = 1                                            # `:673`
                    list_i = 0                                              # `:674`
                    is_edge_maximum = (x0 == 0 or x0 == w1                  # `:675`
                                       or y0 == 0 or y0 == h1)
                    sorting_error = False                                   # `:676`
                    max_possible = True                                     # `:677`
                    x_equal = float(x0)                                     # `:678`
                    y_equal = float(y0)                                     # `:679`
                    n_equal = 1                                             # `:680`
                    v0_f = np.float32(v0)
                    v0_hi = float(v0_f + max_sorting_error)
                    v0_lo = float(v0_f - tolerance_f)
                    while True:                                             # `:681`
                        offset = p_list[list_i]                             # `:682`
                        x = offset % width                                  # `:683`
                        y = offset // width                                 # `:684`
                        interior = 0 < x < w1 and 0 < y < h1
                        for d_off, dx, dy in dir_triples:                   # `:686`
                            x2 = x + dx                                     # `:695`
                            y2 = y + dy                                     # `:696`
                            if not interior and (x2 < 0 or x2 >= width or y2 < 0 or y2 >= height):
                                continue                                    # `:688`
                            offset2 = offset + d_off                        # `:687`
                            t2 = types[offset2]
                            if t2 & LISTED:
                                continue
                            if is_edm and edm_pixels[offset2] <= 0.0:       # `:689-690`
                                continue
                            if t2 & PROCESSED:                              # `:691-694`
                                max_possible = False
                                break
                            v2 = heights[offset2]                           # `:697`
                            if v2 > v0_hi:                                  # `:698-700`
                                max_possible = False
                                break
                            if v2 >= v0_lo:                                 # `:701`
                                if v2 > v0:                                 # `:702-708`
                                    sorting_error = True
                                    offset0 = offset2
                                    v0 = v2
                                    v0_f = np.float32(v0)
                                    v0_hi = float(v0_f + max_sorting_error)
                                    v0_lo = float(v0_f - tolerance_f)
                                    x0 = x2
                                    y0 = y2
                                if list_len == p_cap:
                                    new_cap = min(total_px, p_cap * 2)
                                    new_buf = np.empty(new_cap, dtype=p_dt)
                                    new_buf[:p_cap] = p_buf
                                    p_buf = new_buf
                                    p_list = memoryview(p_buf)
                                    p_cap = new_cap
                                p_list[list_len] = offset2                  # `:710`
                                list_len += 1                               # `:711`
                                types[offset2] = t2 | LISTED                # `:712`
                                if ((x2 == 0 or x2 == w1                    # `:713`
                                     or y2 == 0 or y2 == h1)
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
                types[:] = bytes([fill]) * len(types)

        if display_or_count and self.xy_coordinates is None:            # `:775-776`
            self.xy_coordinates = []
        if output_type == POINT_SELECTION:                              # `:778-786`
            if self.imp is not None and len(self.xy_coordinates) > 0:
                from . import roi as roi_module

                xs = tuple(int(px) for px, _ in self.xy_coordinates)
                ys = tuple(int(py) for _, py in self.xy_coordinates)
                x0, y0 = min(xs), min(ys)
                w, h = max(xs) - x0 + 1, max(ys) - y0 + 1
                self.imp.set_roi(roi_module.Roi(
                    x0, y0, w, h, type=roi_module.POINT, xs=xs, ys=ys))
        elif output_type == LIST:                                       # `:787-795`
            from . import analyzer

            analyzer.reset_counter()
            rt = analyzer.get_results_table()
            for x, y in self.xy_coordinates:
                rt.increment_counter()
                rt.add_value("X", float(x))
                rt.add_value("Y", float(y))
            rt.show("Results")
        elif output_type == COUNT:                                      # `:796-821`
            from . import analyzer, image_stack, measurements as meas_mod, results_table

            rt = analyzer.get_results_table()
            if not IJ.is_results_window():                              # `:798-799`
                rt = results_table.ResultsTable()
            rt.increment_counter()                                      # `:800`
            rt.set_value("Count", rt.size() - 1, len(self.xy_coordinates))  # `:801`
            measurements = analyzer.get_measurements()                  # `:802`
            if (measurements & meas_mod.LABELS) and self.imp is not None:   # `:803`
                s = self.imp.title                                      # `:804`
                roi_name = roi.name if roi is not None else None        # `:805`
                if roi_name is not None:                                # `:806-807`
                    s += ":" + roi_name
                if self.imp.stack_size() > 1:                           # `:808`
                    stack = image_stack.stack_of(self.imp)              # `:809`
                    current_slice = self.imp.current_slice              # `:810`
                    label = stack.get_short_slice_label(current_slice)  # `:811`
                    colon = "" if s == "" else ":"                      # `:812`
                    if label is not None and label != "":               # `:813-814`
                        s += colon + label
                    else:                                               # `:815-816`
                        s += colon + str(current_slice)
                rt.set_label(s, rt.size() - 1)                          # `:818`
            rt.show("Results")                                          # `:820`

    # -------------------------------------------------------------- the watershed
    # `make8bit` through `makeFateTable`, the half #85 named and did not build. Every
    # one of these operates on a `bytearray` of `width*height` — the byte image
    # `make8bit` produces, which the watershed then climbs down level by level. Two of
    # them also read and write `types`, the same notepad the maxima half filled.
    #
    # WHY SO LITTLE OF THIS IS VECTORISED
    # ===================================
    # `make8bit` and `watershedPostProcess` are pure per-pixel maps and are vectorised.
    # Nothing else can be: `cleanupMaxima` floods from each maximum and what the *next*
    # one finds depends on the `ELIMINATED` marks the previous one left; `processLevel`
    # reads a 3x3 neighbourhood of pixels that earlier passes of the same level have
    # already set to 255, which is the whole mechanism of a constrained dilation; and
    # `cleanupExtraLines` walks a pixel at a time *because* `removeLineFrom` is
    # rewriting the pixels it is about to read. Rewriting any of the three as an array
    # operation would change the answer, not merely the speed.

    def _make8bit(self, values, types, is_edm, global_min, global_max, threshold):
        """`make8bit`, `:837-870` — rescale to 1..254, with the true maxima at 255.

        Three bands come out, and the watershed reads all three as levels: **0** is
        below threshold and stays background, **255** is `MAX_AREA` and is where the
        flooding starts, and **1..254** is everything else, linearly rescaled.

        The offset at `:844` is what keeps them apart:

            offset = minValue - (globalMax-minValue)*(1./253/2-1e-6)

        Half a level below `minValue`, less a whisker — so a pixel exactly *at*
        `minValue` rounds to 1 rather than to 0, and no non-background pixel can collide
        with the background band. ij1's comment says only "everything above minValue
        should become >(byte)0"; the `1e-6` is what makes that true at the boundary
        rather than one-rounding-mode away from it.

        **`Math.round` is `floor(x + 0.5)`, not numpy's `rint`** — the JDK defines it that
        way, so ties go *up* where `np.rint` sends them to the nearest even. Written as
        `floor(x + 0.5)` for that reason, and **the two are indistinguishable here**, which
        this docstring claimed the opposite of until the mutation pass left the `rint` mutant
        alive. The offset above puts every rescaled value at `k + 0.5 - 253e-6`, a whisker
        *below* the tie, so neither rounding mode ever meets one. Dropping the `1e-6` **is**
        killed — so the constant is there for the tie, and the surviving mutant is what says
        so. The arithmetic is `double` throughout (`offset` and `factor` are doubles at
        `:845-846`), which is why `float_processor.java_float` is deliberately *not* used
        here; `values` arrived float32 from `find_maxima` and the widening is ij1's.

        **`isEDM` overrides both ends** (`:840-842`): the threshold becomes 0.5, the
        minimum becomes 1.0, and `factor` is clamped to 1 because a distance map already
        carries integer-ish steps and stretching them would invent resolution. That
        clamp is why `edm32`'s `is_edm=true` rows differ from its `is_edm=false` ones by
        more than a threshold.
        """
        if is_edm:                                                      # `:840-842`
            threshold = 0.5
            min_value = 1.0
        else:                                                           # `:844`
            min_value = (float(global_min) if threshold == NO_THRESHOLD
                         else float(threshold))
        span = np.float64(global_max) - np.float64(min_value)
        offset = min_value - span * (1.0 / 253 / 2 - 1e-6)              # `:845`
        with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
            # **`253/0.0` is `Infinity` in Java, not an error**, and `flat8` reaches it:
            # a uniform image has `globalMax == globalMin`, so `span` is 0. Python's `/`
            # raises there, which is the one place this arithmetic is not a transcription
            # unless it is written through numpy.
            factor = np.float64(253) / span                             # `:846`
            if is_edm and factor > 1:                                   # `:847-848`
                factor = np.float64(1)
        height, width = values.shape
        out_pixels = bytearray(height * width)
        out_u8 = np.frombuffer(out_pixels, dtype=np.uint8).reshape(height, width)
        types_u8 = np.frombuffer(types, dtype=np.uint8).reshape(height, width)
        for y0 in range(0, height, 256):
            y1 = min(height, y0 + 256)
            with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
                raw = values[y0:y1].astype(np.float64)                  # `:857`
                rounded = np.floor((raw - offset) * factor + 0.5)       # `:864`
            # **`Math.round(NaN)` is 0**, because it is specified as a `(long)` cast of
            # `floor(d+0.5)` and Java's narrowing cast sends NaN to zero rather than
            # propagating it. `flat8` reaches this: `span` is 0, so `factor` is Infinity and
            # every pixel's `0.0 * Infinity` is NaN — and ij1's rescale therefore answers
            # `1 + 0`, not a garbage byte.
            rounded = np.where(np.isnan(rounded), 0.0, rounded)
            v = 1.0 + rounded                                           # `:864`
            np.clip(v, 1.0, 254.0, out=v)                               # `:865-867`
            chunk = v.astype(np.uint8)
            chunk[(types_u8[y0:y1] & MAX_AREA) != 0] = 255              # `:861-862`
            if threshold != NO_THRESHOLD:                               # `:858-859`
                chunk[raw < threshold] = 0
            out_u8[y0:y1] = chunk
        return out_pixels

    def _cleanup_maxima(self, pixels, types, max_points):
        """`cleanupMaxima`, `:917-974` — flatten every maximum that is not a real one.

        Each unmarked maximum floods downward one level at a time until it touches
        something already `MAX_AREA` or an `ELIMINATED` plateau that leads to one; then
        every pixel *above* that saddle level is set to the saddle level and marked
        `ELIMINATED`. So the watershed that follows starts from a surface with exactly
        the marked maxima on it and no others — which is what its docstring at `:1116`
        requires ("should not have any local maxima other than the marked ones").

        **`lastLen`, not `listLen`, bounds the flattening** (`:970`). `lastLen` is the
        list length as it stood *before* the level that found the saddle, so the pixels
        added at the saddle level itself are reset to `LISTED`-clear and left alone. Using
        `listLen` there would flatten the saddle too and merge the two particles it
        separates.

        Note `loLevel` is read *after* the loop that decrements it, so a maximum whose
        flood reached level 0 without finding a saddle flattens to 0 — and `types` still
        gets `ELIMINATED`, so it is never revisited.
        """
        width, height = self.width, self.height
        if _fijera_accel is not None and os.environ.get("FIJERA_NO_ACCEL") != "1":
            _fijera_accel.maxfinder_cleanup_maxima(
                pixels, types, np.ascontiguousarray(max_points, dtype=np.int64),
                width, height,
            )
            return
        w1, h1 = width - 1, height - 1
        dir_offset = self.dir_offset
        dir_triples = tuple(zip(dir_offset, DIR_X_OFFSET, DIR_Y_OFFSET, strict=True))
        mp_arr = np.asarray(max_points, dtype=np.int64)
        mp_mv = memoryview(mp_arr)
        total_px = width * height
        p_dt = np.uint32 if total_px <= 0xFFFFFFFF else np.int64
        p_cap = min(total_px, 4096) if total_px > 0 else 1
        p_buf = np.empty(p_cap, dtype=p_dt)                             # `:922`
        p_list = memoryview(p_buf)
        for i_max in range(len(mp_mv) - 1, -1, -1):                     # `:923`
            offset0 = mp_mv[i_max] & 0xFFFFFFFF                         # `:924`
            if types[offset0] & (MAX_AREA | ELIMINATED):                # `:925`
                continue
            level = pixels[offset0]                                     # `:926`
            lo_level = level + 1                                        # `:927`
            p_list[0] = offset0                                         # `:928`
            types[offset0] |= LISTED                                    # `:929`
            list_len = 1                                                # `:930`
            last_len = 1                                                # `:931`
            saddle_found = False                                        # `:933`
            while not saddle_found and lo_level > 0:                    # `:934`
                lo_level -= 1                                           # `:935`
                last_len = list_len                                     # `:936`
                list_i = 0                                              # `:937`
                while True:                                             # `:938`, do-while
                    offset = p_list[list_i]                             # `:939`
                    x = offset % width                                  # `:940`
                    y = offset // width                                 # `:941`
                    if 0 < x < w1 and 0 < y < h1:
                        for d_off in dir_offset:                        # `:943`
                            offset2 = offset + d_off                    # `:944`
                            t2 = types[offset2]
                            if t2 & LISTED:
                                continue
                            if (t2 & MAX_AREA) or (                     # `:946`
                                    (t2 & ELIMINATED)
                                    and pixels[offset2] >= lo_level):
                                saddle_found = True                     # `:947`
                                break
                            if (pixels[offset2] >= lo_level             # `:949`
                                    and not (t2 & ELIMINATED)):
                                if list_len == p_cap:
                                    new_cap = min(total_px, p_cap * 2)
                                    new_buf = np.empty(new_cap, dtype=p_dt)
                                    new_buf[:p_cap] = p_buf
                                    p_buf = new_buf
                                    p_list = memoryview(p_buf)
                                    p_cap = new_cap
                                p_list[list_len] = offset2              # `:950`
                                list_len += 1                           # `:953`
                                types[offset2] = t2 | LISTED            # `:954`
                    else:
                        for d_off, dx, dy in dir_triples:               # `:943`
                            x2 = x + dx
                            y2 = y + dy
                            if x2 < 0 or x2 >= width or y2 < 0 or y2 >= height:  # `:945`
                                continue
                            offset2 = offset + d_off                    # `:944`
                            t2 = types[offset2]
                            if t2 & LISTED:
                                continue
                            if (t2 & MAX_AREA) or (                     # `:946`
                                    (t2 & ELIMINATED)
                                    and pixels[offset2] >= lo_level):
                                saddle_found = True                     # `:947`
                                break
                            if (pixels[offset2] >= lo_level             # `:949`
                                    and not (t2 & ELIMINATED)):
                                if list_len == p_cap:
                                    new_cap = min(total_px, p_cap * 2)
                                    new_buf = np.empty(new_cap, dtype=p_dt)
                                    new_buf[:p_cap] = p_buf
                                    p_buf = new_buf
                                    p_list = memoryview(p_buf)
                                    p_cap = new_cap
                                p_list[list_len] = offset2              # `:950`
                                list_len += 1                           # `:953`
                                types[offset2] = t2 | LISTED            # `:954`
                    if saddle_found:                                    # `:957`
                        break
                    list_i += 1                                         # `:958`
                    if not list_i < list_len:                           # `:959`
                        break
            for list_i in range(list_len):                              # `:962-963`
                types[p_list[list_i]] &= ~LISTED & 0xFF
            for list_i in range(last_len):                              # `:964-968`
                offset = p_list[list_i]
                pixels[offset] = lo_level & 0xFF                        # `:966`
                types[offset] |= ELIMINATED                             # `:967`

    def _watershed_segment(self, pixels):
        """`watershedSegment`, `:1122-1240` — the constrained dilation, level by level.

        Returns True; the False arm is the escape key, a named absence below.

        **The coordinate list is the speed trick and it is also a correctness
        constraint.** `:1136-1141` buckets every pixel between 1 and 254 by level, in
        raster order within each bucket, and `processLevel` then *compacts* the bucket in
        place — writing the pixels it could not set back to the front of the same region
        it is reading. That is why `remaining` is a count rather than a set, and why the
        pass order (`{7,3,1,5,0,4,2,6}`, "diagonal directions first", `:1157`) changes the
        answer rather than only the schedule.

        **`idle` has post-increment semantics that read wrong** (`:1170`):
        `while (remaining>0 && idle++<8)` tests `idle < 8` and *then* increments, so the
        inner do-while runs up to nine times per `sumN` batch and the outer
        `while (remaining>0 && idle<8)` sees the incremented value. `if (n>0) idle = 0`
        resets it, so the loops exit only after eight consecutive fruitless directions.
        Transcribed with the increment where ij1 has it.

        **Unreached pixels are promoted one level down, but only at a border**
        (`:1181-1215`). ij1's comment says the principled thing — add *all* unprocessed
        pixels to the next level — would be "very slow for some images", so it adds only
        those on the image border or touching a below-threshold area and leaves the rest
        to `cleanupExtraLines`. So the two methods are coupled: the line pruning is not
        cosmetic, it is the correction for this shortcut, and that is why `:540` skips it
        only for an EDM (which has no local minima to leave pixels stranded).

        Named absences: `IJ.debugMode`'s "Segmentation Movie" (`:1123-1128`, `:1216-1219`),
        `addProgress` (`:1176`), `IJ.escapePressed` and its beep (`:1177-1181`) — ADR 0009's
        thread exists but nothing can interrupt it — and the `IJ.log("ERROR")` at `:1190`,
        a diagnostic for a state ij1 believes impossible.
        """
        width, height = self.width, self.height
        if _fijera_accel is not None and os.environ.get("FIJERA_NO_ACCEL") != "1":
            table = np.asarray(self._make_fate_table(), dtype=np.uint8)
            return bool(_fijera_accel.maxfinder_watershed_segment(
                pixels, table, width, height,
                int(self.int_encode_x_mask), int(self.int_encode_y_mask),
                int(self.int_encode_shift),
            ))
        dir_offset = self.dir_offset
        # A writable numpy view of the same bytes, so `_process_level` can gather
        # neighbourhoods without copying and its writes land in the caller's bytearray.
        pix = np.frombuffer(pixels, dtype=np.uint8)
        histogram = [int(n) for n in np.bincount(pix, minlength=256)]    # `:1133`
        array_size = width * height - histogram[0] - histogram[255]     # `:1134`
        # `:1135`'s array is exactly `arraySize` long, and the promotion at `:1218` can
        # never overrun it: `nextLevel < level`, so `levelStart[nextLevel]+histogram
        # [nextLevel] <= levelStart[level]`, and at most `remaining <= histogram[level]`
        # entries are added. Sized the same rather than generously, so a future edit that
        # broke that argument raises here as it would throw there.
        coord_dt = (np.int32 if (height == 0 or ((height - 1) << self.int_encode_shift) < (1 << 31))
                    and width * height < (1 << 31) else np.int64)
        highest_value = 0                                               # `:1136`
        max_bin_size = 0                                                # `:1137`
        offset = 0                                                      # `:1138`
        level_start = [0] * 256                                         # `:1139`
        for v in range(1, 255):                                         # `:1140-1146`
            level_start[v] = offset
            offset += histogram[v]
            if histogram[v] > 0:
                highest_value = v
            if histogram[v] > max_bin_size:
                max_bin_size = histogram[v]
        coordinates = np.empty(array_size, dtype=coord_dt)              # `:1135`
        if array_size > 0:                                              # `:1147-1157`
            pix_2d = pix.reshape(height, width)
            level_pos = list(level_start)
            shift_c = coord_dt(self.int_encode_shift)
            for y0 in range(0, height, 128):
                y1 = min(height, y0 + 128)
                strip = pix_2d[y0:y1]
                sy, sx = np.nonzero((strip > 0) & (strip < 255))
                if sy.size == 0:
                    continue
                vals = strip[sy, sx]
                enc = sx.astype(coord_dt) | ((sy.astype(coord_dt) + coord_dt(y0)) << shift_c)
                del sy, sx
                order = np.argsort(vals, kind="stable")
                senc = enc[order]
                del enc, order
                counts = np.bincount(vals, minlength=256)
                del vals
                s_off = 0
                for v in range(1, highest_value + 1):
                    cnt = int(counts[v])
                    if cnt > 0:
                        pos = level_pos[v]
                        coordinates[pos:pos + cnt] = senc[s_off:s_off + cnt]
                        level_pos[v] = pos + cnt
                        s_off += cnt
                del senc
        # `:1161`'s `setPointList` is sized `min(maxBinSize, (width*height+2)/3)` — a cap
        # ij1 justifies by the fate table, since no pass can set more than a third of the
        # pixels. Kept, because exceeding it raises here as it would throw there.
        set_point_list = np.zeros(max(1, min(max_bin_size,
                                             (width * height + 2) // 3)), dtype=coord_dt)
        table = np.asarray(self._make_fate_table(), dtype=np.uint8)     # `:1166`
        direction_sequence = (7, 3, 1, 5, 0, 4, 2, 6)                   # `:1168`
        for level in range(highest_value, 0, -1):                       # `:1169`
            remaining = histogram[level]                                # `:1170`
            idle = 0                                                    # `:1171`
            while remaining > 0 and idle < 8:                           # `:1172`
                # `:1173`'s `sumN` accumulates only for `addProgress(sumN/arraySize)` at
                # `:1184`, which is the named absence below — so it is not accumulated here.
                # Dropping the variable rather than summing into nothing, on #40's rule for
                # a redundant line: name what it fed, do not keep a dead adder.
                d_index = 0                                             # `:1174`
                while True:                                             # `:1175`, do-while
                    n = self._process_level(direction_sequence[d_index % 8], pix,
                                            table, level_start[level], remaining,
                                            coordinates, set_point_list)
                    remaining -= n                                      # `:1179`
                    if n > 0:                                           # `:1181`
                        idle = 0
                    d_index += 1                                        # `:1182`
                    # `:1183`, `while (remaining>0 && idle++<8)` — the test reads the
                    # pre-increment value and the increment happens either way.
                    keep_going = remaining > 0 and idle < 8
                    idle += 1
                    if not keep_going:
                        break
                # `:1184-1189`, addProgress and the escape key, both named absences.
            if remaining > 0 and level > 1:                             # `:1191`
                next_level = level                                      # `:1192`
                while True:                                             # `:1193-1195`
                    next_level -= 1
                    if not (next_level > 1 and histogram[next_level] == 0):
                        break
                if next_level > 0:                                     # `:1201`
                    new_next_level_end = (level_start[next_level]        # `:1202`
                                          + histogram[next_level])
                    p = level_start[level]
                    if remaining > 32:
                        rem_xy = coordinates[p:p + remaining]
                        rx = rem_xy & self.int_encode_x_mask
                        ry = (rem_xy & self.int_encode_y_mask) >> self.int_encode_shift
                        add_mask = (rx == 0) | (ry == 0) | (rx == width - 1) | (ry == height - 1)
                        interior_idx = np.flatnonzero(~add_mask)
                        if interior_idx.size:
                            ioff = rx[interior_idx] + ry[interior_idx] * width
                            touches_zero = np.zeros(interior_idx.size, dtype=bool)
                            for d_off in dir_offset:
                                touches_zero |= pix[ioff + d_off] == 0
                            add_mask[interior_idx] = touches_zero
                        to_add = rem_xy[add_mask]
                        n_add = int(to_add.size)
                        if n_add:
                            coordinates[new_next_level_end:new_next_level_end + n_add] = to_add
                            new_next_level_end += n_add
                    else:
                        coords_mv = memoryview(coordinates)
                        for _ in range(remaining):                      # `:1203`
                            xy = coords_mv[p]                           # `:1204`
                            x = xy & self.int_encode_x_mask             # `:1205`
                            y = (xy & self.int_encode_y_mask) >> self.int_encode_shift
                            p_offset = x + y * width                    # `:1207`
                            # `:1208`'s IJ.log("ERROR") is the named diagnostic above.
                            add_to_next = False                         # `:1209`
                            if x == 0 or y == 0 or x == width - 1 or y == height - 1:
                                add_to_next = True                      # `:1211`
                            else:
                                for d_off in dir_offset:                # `:1212-1216`
                                    if pixels[p_offset + d_off] == 0:
                                        add_to_next = True
                                        break
                            if add_to_next:                             # `:1217-1218`
                                coords_mv[new_next_level_end] = xy
                                new_next_level_end += 1
                            p += 1
                    histogram[next_level] = (new_next_level_end          # `:1223`
                                             - level_start[next_level])
        return True                                                     # `:1229`

    def _process_level(self, a_pass, pixels, fate_table, level_start, level_n_points,
                       coordinates, set_point_list):
        """`processLevel`, `:1242-1283` — one direction of dilation over one level.

        The index into the fate table is the 3x3 neighbourhood, and its bit order is the
        one `makeFateTable`'s diagram draws (`:1286-1290`): 1, 2, 4, 8, 16, 32, 64, 128
        clockwise from north, which is also `DIR_X_OFFSET`/`DIR_Y_OFFSET`'s order. ij1
        writes the eight tests out longhand at `:1256-1271` with their own bounds checks
        rather than looping over `dirOffset`, and **`^=` rather than `|=`** — which agree,
        because each bit is set by exactly one test.

        VECTORISED, AND THE DEFERRED WRITE IS WHY THAT IS FAITHFUL
        =========================================================

        The rest of the watershed cannot be vectorised because each step reads what the
        previous one wrote. This method is the exception, and **`:1279-1280` is the
        reason**: the pixels are not set to 255 until every point of the level has been
        judged. So the neighbourhood index of *every* point in one call is computed
        against the same frozen image, and computing them together is not an
        approximation — a pixel set in this pass cannot enable its neighbour in the same
        pass, which is exactly what makes one pass a simultaneous dilation rather than a
        flood. That is also the property the pass sequence at `:1168` exists to work
        around.

        It was a per-pixel loop first, and it was **74% of the whole ticket's runtime**
        (10996 calls, 5.2 s of 7.0 s for 56 segmentations). The two orderings ij1 relies
        on are both preserved:

          * **The compaction at `:1276` keeps raster order.** ij1 writes the kept points
            back to the front of the same region it is reading, and `nUnchanged <= i`
            always holds, so the write never overtakes the read. Here every point is read
            before any is written and the boolean mask preserves order, which gives the
            same array.
          * **`setPointList` keeps its cap** (`:1161`), so a pass that somehow wanted to
            set more than a third of the image raises here as it would throw there,
            rather than growing a buffer ij1 sized deliberately.
        """
        width = self.width
        xmax = width - 1                                                # `:1243`
        ymax = self.height - 1                                          # `:1244`
        if level_n_points == 0:
            return 0
        if _fijera_accel is not None and os.environ.get("FIJERA_NO_ACCEL") != "1":
            return int(_fijera_accel.maxfinder_process_level(
                int(a_pass), pixels, fate_table, int(level_start), int(level_n_points),
                coordinates, set_point_list, width, self.height,
                int(self.int_encode_x_mask), int(self.int_encode_y_mask),
                int(self.int_encode_shift),
            ))
        mask = 1 << a_pass                                              # `:1272`
        if level_n_points <= 32:
            pix_mv = memoryview(pixels)
            ft_mv = memoryview(fate_table)
            coords_mv = memoryview(coordinates)
            set_mv = memoryview(set_point_list)
            x_mask = self.int_encode_x_mask
            y_mask = self.int_encode_y_mask
            y_shift = self.int_encode_shift
            n_changed = 0
            n_unchanged = 0
            end = level_start + level_n_points
            for p in range(level_start, end):
                xy_i = coords_mv[p]                                     # `:1251`
                x_i = xy_i & x_mask                                     # `:1252`
                y_i = (xy_i & y_mask) >> y_shift                        # `:1253`
                off = x_i + y_i * width                                 # `:1254`
                idx = 0                                                 # `:1255`
                if y_i > 0 and pix_mv[off - width] == 255:              # `:1256`
                    idx |= 1
                if x_i < xmax and y_i > 0 and pix_mv[off - width + 1] == 255:  # `:1258`
                    idx |= 2
                if x_i < xmax and pix_mv[off + 1] == 255:               # `:1260`
                    idx |= 4
                if x_i < xmax and y_i < ymax and pix_mv[off + width + 1] == 255:  # `:1262`
                    idx |= 8
                if y_i < ymax and pix_mv[off + width] == 255:           # `:1264`
                    idx |= 16
                if x_i > 0 and y_i < ymax and pix_mv[off + width - 1] == 255:  # `:1266`
                    idx |= 32
                if x_i > 0 and pix_mv[off - 1] == 255:                  # `:1268`
                    idx |= 64
                if x_i > 0 and y_i > 0 and pix_mv[off - width - 1] == 255:  # `:1270`
                    idx |= 128
                if (ft_mv[idx] & mask) == mask:                         # `:1273`
                    set_mv[n_changed] = off                             # `:1274`
                    n_changed += 1
                else:
                    coords_mv[level_start + n_unchanged] = xy_i         # `:1276`
                    n_unchanged += 1
            for i in range(n_changed):
                pix_mv[set_mv[i]] = 255                                 # `:1279-1280`
            return n_changed                                            # `:1281`
        xy = coordinates[level_start:level_start + level_n_points]      # `:1251`
        x = xy & self.int_encode_x_mask                                 # `:1252`
        y = (xy & self.int_encode_y_mask) >> self.int_encode_shift      # `:1253`
        offset = x + y * width                                          # `:1254`
        index = np.zeros(len(xy), dtype=np.uint8)                       # `:1255`
        y_gt0 = y > 0
        y_ltm = y < ymax
        x_gt0 = x > 0
        x_ltm = x < xmax
        if y_gt0.all() and y_ltm.all() and x_gt0.all() and x_ltm.all():
            for bit, d_off in (
                    (np.uint8(1), -width),                              # `:1256`
                    (np.uint8(2), -width + 1),                          # `:1258`
                    (np.uint8(4), 1),                                   # `:1260`
                    (np.uint8(8), width + 1),                           # `:1262`
                    (np.uint8(16), width),                              # `:1264`
                    (np.uint8(32), width - 1),                          # `:1266`
                    (np.uint8(64), -1),                                 # `:1268`
                    (np.uint8(128), -width - 1)):                       # `:1270`
                index[pixels[offset + d_off] == 255] |= bit
        else:
            # One row per `if` at `:1256-1271`: the bit, the bounds test, and the neighbour.
            for bit, inside, neighbour in (
                    (np.uint8(1), y_gt0, offset - width),               # `:1256`
                    (np.uint8(2), x_ltm & y_gt0, offset - width + 1),   # `:1258`
                    (np.uint8(4), x_ltm, offset + 1),                   # `:1260`
                    (np.uint8(8), x_ltm & y_ltm, offset + width + 1),   # `:1262`
                    (np.uint8(16), y_ltm, offset + width),              # `:1264`
                    (np.uint8(32), x_gt0 & y_ltm, offset + width - 1),  # `:1266`
                    (np.uint8(64), x_gt0, offset - 1),                  # `:1268`
                    (np.uint8(128), x_gt0 & y_gt0, offset - width - 1)):  # `:1270`
                # `np.where` on the offset keeps the gather in bounds where `inside` is
                # false; ij1's `&&` short-circuits instead, and never reads those slots.
                safe = np.where(inside, neighbour, 0)
                index[inside & (pixels[safe] == 255)] |= bit
        mask_u8 = np.uint8(mask)
        changed = (fate_table[index] & mask_u8) == mask_u8              # `:1273`
        n_changed = int(changed.sum())
        set_point_list[:n_changed] = offset[changed]                    # `:1274`
        kept = xy[~changed]                                             # `:1276`
        coordinates[level_start:level_start + len(kept)] = kept
        pixels[set_point_list[:n_changed]] = 255                        # `:1279-1280`
        return n_changed                                                # `:1281`

    def _make_fate_table(self):
        """`makeFateTable`, `:1300-1330` — 256 entries, one per 3x3 neighbourhood.

        Two rules, and the second is what makes this a watershed rather than a dilation:

          * **Dilate away from your neighbours** (`:1310-1313`): bit `i` of the entry is
            set when the neighbour *opposite* direction `i` is already 255. So a pixel
            with a set neighbour to the north is added on the pass that moves south.
          * **Refuse if the neighbourhood holds more than one region** (`:1320-1326`).
            The transition count around the ring is 2 for one connected run and 4 or more
            for two — and if two, dilation into this pixel would merge two particles, so
            the entry is zeroed and nothing ever sets it. Those are the segmentation
            lines, and the reason they survive `watershedPostProcess` as non-255 values.

        The loop at `:1315-1319` is the subtlety: before counting transitions, every set
        *side* pixel marks its two diagonal neighbours set as well, "as good as if the
        adjacent edges were also set". It mutates `isSet` while iterating, and cannot
        interfere with itself because it only reads even indices and only writes odd
        ones.

        Independent of the image, so ij1 could have made it static and did not; built per
        `watershedSegment` call here for the same reason.
        """
        table = [0] * 256
        for item in range(256):
            is_set = [(item & (1 << i)) != 0 for i in range(8)]          # `:1303-1306`
            for i in range(8):                                          # `:1308-1311`
                if is_set[(i + 4) % 8]:
                    table[item] |= 1 << i
            for i in range(0, 8, 2):                                    # `:1313-1317`
                if is_set[i]:
                    is_set[(i + 1) % 8] = True
                    is_set[(i + 7) % 8] = True
            transitions = 0                                             # `:1318`
            for i in range(8):                                          # `:1319-1322`
                if is_set[i] != is_set[(i + 1) % 8]:
                    transitions += 1
            if transitions >= 4:                                        # `:1323-1324`
                table[item] = 0
        return table

    def _cleanup_extra_lines(self, pixels):
        """`cleanupExtraLines`, `:976-991` — the correction for the shortcut above.

        A non-EDM image has local minima, and `watershedSegment` leaves pixels stranded
        at them rather than promoting every unprocessed pixel down a level. What survives
        is either a patch with no line through it (`nRadii == 0`, so it is interior and
        becomes particle) or a line with one loose end (`nRadii == 1`, so it goes
        nowhere and is walked away). Two or more radii is a real segmentation line and is
        left alone.

        **It reads the pixels `removeLineFrom` is rewriting**, in raster order, so the
        walk order is part of the answer: a line erased at `(x, y)` changes what
        `nRadii` says at `(x+1, y)` two iterations later. Not vectorisable even in
        principle, which is the module's note above.
        """
        width, height = self.width, self.height
        if _fijera_accel is not None and os.environ.get("FIJERA_NO_ACCEL") != "1":
            _fijera_accel.maxfinder_cleanup_extra_lines(pixels, width, height)
            return
        i = 0
        for y in range(height):                                        # `:978-979`
            for x in range(width):
                v = pixels[i]                                          # `:980`
                if v != 255 and v != 0:                                 # `:981`
                    n = self._n_radii(pixels, x, y)                     # `:982`
                    if n == 0:                                         # `:983-984`
                        pixels[i] = 255
                    elif n == 1:                                       # `:985-986`
                        self._remove_line_from(pixels, x, y)
                i += 1

    def _remove_line_from(self, pixels, x, y):
        """`removeLineFrom`, `:993-1025` — erase a dead-end line up to its next vertex.

        Only the four **4-connected** directions are followed (`d += 2`), and the walk
        continues only while the next point is itself a line end (`nRadii == 1`); a
        `nRadii == 0` point is erased and the walk stops, because there is nothing
        further along. `isInner` is recomputed inside the loop against the *moved* x and
        y, which is why it is not hoisted.
        """
        width = self.width
        dir_offset = self.dir_offset
        pixels[x + width * y] = 255                                    # `:995`
        while True:                                                    # `:997`, do-while
            continues = False                                          # `:998`
            for d in range(0, 8, 2):                                   # `:1000`
                if not self.is_within(x, y, d):                        # `:1001`
                    continue
                v = pixels[x + width * y + dir_offset[d]]              # `:1002`
                if v != 255 and v != 0:                                 # `:1003`
                    n = self._n_radii(pixels, x + DIR_X_OFFSET[d],     # `:1004`
                                      y + DIR_Y_OFFSET[d])
                    if n <= 1:                                         # `:1005`
                        x += DIR_X_OFFSET[d]                           # `:1006`
                        y += DIR_Y_OFFSET[d]                           # `:1007`
                        pixels[x + width * y] = 255                    # `:1008`
                        continues = n == 1                             # `:1009`
                        break
            if not continues:                                          # `:1014`
                break

    def _n_radii(self, pixels, x, y):
        """`nRadii`, `:1027-1054` — how many 4-connected lines leave this point.

        The convention is inverted from what a reader expects: a pixel is **foreground
        when it is not 255**, because by this stage 255 means "inside a particle" and the
        lines are the leftover levels. And **out-of-bounds counts as foreground**
        (`:1039`), so a line running into the image border is not a loose end.

        Diagonals cannot open a line on their own (`:1035-1037`): a set diagonal leaves
        `pixelSet` at whatever the previous direction said, while a *clear* diagonal
        forces it false — so a diagonal can only ever *separate* two lines, never make
        one. That asymmetry is why the walk is `d < 8` rather than `d += 2` here while
        `removeLineFrom`'s is `d += 2`.

        The wrap-around at `:1051-1052` closes the ring using the direction-0 value
        saved on the first iteration.
        """
        offset = x + y * self.width                                    # `:1028`
        dir_offset = self.dir_offset
        count_transitions = 0                                          # `:1029`
        prev_pixel_set = True                                          # `:1030`
        first_pixel_set = True                                         # `:1031`
        for d in range(8):                                             # `:1033`
            pixel_set = prev_pixel_set                                 # `:1034`
            if self.is_within(x, y, d):                                # `:1035`
                is_set = pixels[offset + dir_offset[d]] != 255          # `:1036`
                if (d & 1) == 0:                                       # `:1037`
                    pixel_set = is_set
                elif not is_set:                                       # `:1038-1039`
                    pixel_set = False
            else:                                                      # `:1040-1042`
                pixel_set = True
            if pixel_set and not prev_pixel_set:                       # `:1043-1044`
                count_transitions += 1
            prev_pixel_set = pixel_set                                 # `:1045`
            if d == 0:                                                 # `:1046-1047`
                first_pixel_set = pixel_set
        if first_pixel_set and not prev_pixel_set:                     # `:1049-1050`
            count_transitions += 1
        return count_transitions                                       # `:1051`

    def _watershed_post_process(self, pixels):
        """`watershedPostProcess`, `:1056-1066` — everything below 255 becomes 0.

        One line, and it is what turns a levels image into a mask: the particles reached
        255 during the dilation, and the segmentation lines are whatever level they were
        stranded at. `<255`, so a line at 254 goes to 0 exactly as one at 1 does.
        """
        pix = np.frombuffer(pixels, dtype=np.uint8)                    # `:1060-1063`
        pix[pix < 255] = 0

    def _delete_edge_particles(self, pixels, types):
        """`deleteEdgeParticles`, `:1073-1099` — the `Wand`, and what it is asked.

        `excludeOnEdges` cannot be applied before the watershed (`:513` says so), so it
        is applied here: every **border pixel** that both carries `MAX_AREA` in `types`
        and is still 255 in the segmentation is inside a particle grown from an edge
        maximum, and that whole particle goes.

        **The order of the two loops is part of the answer.** `:1080-1087` walks the top
        and bottom rows for every x — including the corners — and `:1088-1095` then walks
        the left and right columns for `y` in `1..height-2`, skipping the corners it has
        already done. A particle touching two borders is found by whichever loop reaches
        it first and is gone by the time the second looks, because its pixels are no
        longer 255.

        `ip.setValue(0)` at `:1077` is the fill value, and `deleteParticle` then does
        snapshot / setRoi / fill / reset — whose net effect is stated in
        `_delete_particle`.

        `:1075-1076` re-reads `width` and `height` off the processor, which is the same
        image, so it is a no-op here.
        """
        # `:1078` — **one** `Wand` for the whole walk, over a live view of the same bytes.
        # ij1's `Wand` holds the processor's own `byte[]`, so each trace sees the
        # deletions the previous ones made; `np.frombuffer` on a `bytearray` aliases
        # rather than copies, which is that sharing and not an imitation of it.
        wand = Wand(np.frombuffer(pixels, dtype=np.uint8)
                    .reshape(self.height, self.width))
        width, height = self.width, self.height
        for x in range(width):                                         # `:1080`
            y = 0                                                      # `:1081`
            if (types[x + y * width] & MAX_AREA) and pixels[x + y * width] != 0:
                self._delete_particle(x, y, pixels, wand)
            y = height - 1                                             # `:1084`
            if (types[x + y * width] & MAX_AREA) and pixels[x + y * width] != 0:
                self._delete_particle(x, y, pixels, wand)
        for y in range(1, height - 1):                                 # `:1088`
            x = 0                                                      # `:1089`
            if (types[x + y * width] & MAX_AREA) and pixels[x + y * width] != 0:
                self._delete_particle(x, y, pixels, wand)
            x = width - 1                                              # `:1092`
            if (types[x + y * width] & MAX_AREA) and pixels[x + y * width] != 0:
                self._delete_particle(x, y, pixels, wand)

    def _delete_particle(self, x, y, pixels, wand):
        """`deleteParticle`, `:1101-1114` — trace the particle and zero it.

        Four `ImageProcessor` calls whose **net effect is one thing**, and the
        transcription is that thing rather than four PyFiji processors:

            ip.snapshot();  ip.setRoi(roi);  ip.fill();  ip.reset(ip.getMask());

        `fill()` is `process(FILL, 0.0)` (`ImageProcessor.java:1718`), a 256-entry lookup
        of the foreground value applied over the **roi rectangle**; `reset(mask)` then
        restores from the snapshot every pixel the mask leaves clear
        (`ByteProcessor.java:192-207`). So the pair sets the mask's pixels to `fgColor`,
        which `deleteEdgeParticles` made 0, and leaves everything else alone. The
        snapshot exists only to undo the rectangle's overshoot, which is why it is taken
        per particle and why accumulating deletions is safe.

        `wand.npoints == 0` (`:1103-1106`) is ij1's own "wand error" path: it logs and
        returns, leaving the particle in place. Reproduced as a return, with the log a named
        absence, and it is **unreachable**: the caller has already read this pixel as 255, so
        the wand always finds a border. (The mutant that deletes the guard survives, which is
        the evidence.)

        `pixels` is not read through here — `wand.pixels` is already a live 2-D view of the
        same `bytearray`, which is what makes the sharing in `_delete_edge_particles` real
        rather than imitated. Rebuilding a second view per particle was the first version and
        said the same thing twice.
        """
        wand.auto_outline(x, y, 255, 255)                               # `:1102`
        if wand.npoints == 0:                                          # `:1103-1106`
            return
        x0, y0, mask = traced_polygon_mask(wand.xpoints, wand.ypoints,  # `:1107`
                                           wand.npoints)
        h, w = mask.shape
        window = wand.pixels[y0:y0 + h, x0:x0 + w]                     # `:1110-1112`
        window[mask != 0] = 0

#: `Menus.java:196`, no argument — and **the first `PlugInFilter` row a click can run** (#106).
#: Every `PlugIn` row goes through `Executer.run`'s `plugin.run(arg)` and there is nothing else to
#: call; this one takes `IJ.runPlugIn`'s other arm and goes through `PlugInFilterRunner`, which
#: `executer.is_filter` picks by asking for `setup`.
#:
#: **Which of the six output types draw, and what the rest want, is this module's own docstring.**
#: The registration comment in `executer._register_builtins` counted them and named `SEGMENTED`
#: among the refusals; #107 built `SEGMENTED` and the comment did not move, which is why this one
#: points rather than counts.
#:
#: The whole click — the type gate, the lock, the dialog, the mask, the output's title, its LUT
#: under `Prefs.blackBackground`, and its calibration — is asserted against
#: `docs/wayfinder/pfr-reference.tsv`; the maxima themselves against
#: `find-maxima-reference.tsv`'s 1472 rows (#85).
MENU_ROWS = {"Find Maxima...": ""}                        # Menus.java:196
MENU_COMMAND = MaximumFinder
