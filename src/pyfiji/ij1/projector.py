"""TRANSCRIPTION — ij/plugin/Projector.java, the whole class and the row it finishes.

870 lines, one row, and **the three axis arms do not agree about where the volume ends**.
For [#376](https://github.com/aseeber/PyFiji/issues/376); findings in
`docs/wayfinder/projector-rows.md`.

    Image ▸ Stacks ▸ 3D Project...    ij.plugin.Projector    IJ_Props.txt stacks13

`doOneProjectionX:508-509` and `doOneProjectionY:608-609` take the z range off the
**projection's own size** —

    zmax = zcenter + projheight/2;      // X
    zmax = zcenter + projwidth/2;       // Y

— and `doOneProjectionZ:704-705` takes it off the **slice count**:

    zmax = (int)((nSlices-1)*sliceInterval+0.5) - zcenter;
    zmin = -zcenter;

Every depth-cueing expression in all three divides by `100*(zmax-zmin)`, so **all three can
make that denominator zero and they need different inputs to do it.** The Z arm needs only a
one-slice volume: `zmax == zmin == -zcenter` and the first in-range pixel throws. The X arm
needs a one-slice volume **and** a one-pixel-tall selection, because its `projheight/2` is an
integer halving of `(int)(sqrt(d*d + h*h) + 0.5)` and that is 1 when `d` and `h` are. The Y
arm needs a one-pixel-*wide* selection and **cannot be given one**, because `:333-334` bumps
an odd `projwidth` to the next even number and leaves `projheight` alone — so the evening
nobody wrote a comment for is what saves it.

All three measured on one 4x4 single image: about Z it throws, about X it throws under a
one-pixel-tall selection and not otherwise, and about Y under a one-pixel-wide selection it
produces a **2**-wide projection of a 1-wide selection, which is the bump showing in the
output's own dimensions.

THE DEPTH CUE LOOKS LIKE IT WRAPS AND THE GEOMETRY SAYS IT CANNOT
=================================================================
`doOneProjectionY:648-649` is

    opaArray[offset] = (byte)((depthCueSurf*thispixel/100 +
        c100minusDepthCueSurf*thispixel*(zmax-znew)/zmaxminuszmintimes100));

`znew` is a **rotated** coordinate, `zmax` and `zmin` are not, and nothing clamps one into
the other — so the obvious reading is that a voxel rotating past the near face makes
`zmax-znew > zmax-zmin`, drives the sum past 255, and has the `(byte)` cast keep the low
eight bits. **It does not happen, and the reason is which number `projwidth` is.** The
extent of a rotated `d x w` rectangle in z is `(d|cos| + w|sin|)/2`, whose maximum over all
angles is `sqrt(d*d + w*w)/2` — and `projwidth` is `(int)(sqrt(d*d + w*w) + 0.5)` rounded up
to even, so `projwidth/2` bounds it at every angle. X is the same statement in `projheight`,
and the Z arm compares the **unrotated** `z` against a range built from the same slice count.

So `_byte` is an identity on every cell this reference holds: a clamping mutant of it moves
**0** of 2,052, over all three arms, and a search over 660 volume shapes (`w` 3..12 by `h`
3..8 by `n` 2..12) at every 5° found no `znew` outside `[zmin, zmax]` in the Y arm's own
arithmetic. Kept as the cast ij1 wrote, and the claim above is what the search says rather
than what the statement looks like.

`/BIGPOWEROF2` IS A SIGNED JAVA DIVIDE AND EVERY COORDINATE GOES THROUGH IT
==========================================================================
`ynew = (ycostheta - zsintheta)/BIGPOWEROF2 + ycenter - top` (`:533`) divides an `int` that
is negative for every point above the axis. Java truncates toward zero and Python's `//`
floors, so a port that wrote `//` here is wrong by one on **half the volume** — the half
above the centre — and right on the other half, which is exactly the shape of bug a small
specimen hides. `_idiv` is the divide and `tests/test_projector.py` scores a mutant of it.

WHAT THIS MODULE DOES NOT HAVE, AND WHERE EACH ONE IS
=====================================================
    PROGRESS_DIVERGENCE  showProgress:836-839, a status bar and not a pixel

Both `zScale:787` (`IJ.run(imp, "8-bit", "")`) and `doHyperstackProjections:220`
(`HyperStackConverter.toHyperStack`) are now wired, so `MENU_GAPS` is empty and no
`NotTranscribed` raises remain in this module.

`allocateArrays` READS THE FIELD WHERE `doProjections` READS ITS ARGUMENT
========================================================================
`doProjections(ImagePlus imp)` (`:263`) shadows the instance field with its parameter, and
`allocateArrays` (`:461`) has no parameter — so `:463`'s `imp.getProcessor().getColorModel()`
is the **original** image's while every other line of the projection is the argument's. It
matters on exactly one path: `doHyperstackProjections:189` hands `doProjections` a
`Duplicator` copy of one channel, and the LUT the result carries is the one the whole
hyperstack's current processor had. Transcribed as ij1 spells it, with the field read where
ij1 reads the field.
"""
from __future__ import annotations

import math

import numpy as np

from pyfiji.ij1 import (
    channel_splitter,
    composite_image,
    concatenator,
    duplicator,
    generic_dialog,
    hyper_stack_converter,
    ij as ij_module,
    image_plus,
    image_processor,
    image_stack,
    new_image,
    prefs,
    rank_filters,
    rgb_stack_merge,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8

#: `showProgress:836-839` and the four `IJ.showProgress`/`IJ.showStatus` calls that reach it
#: — **a divergence and not an absence**, which is why it is a sentence here rather than a
#: raise.
#:
#: `IJ.showProgress` is a status-bar call in both ports and nothing reads its argument back.
#: `progressBase`/`progressScale` (`:65`) are the only state it touches and they are written
#: by `doRGBProjections` and `doHyperstackProjections` before each sub-projection, so the
#: field arithmetic is transcribed and only the painting is not.
PROGRESS_DIVERGENCE = ("IJ.showProgress, which paints the status bar's stripe -- "
                       "Projector.showProgress:836-839 scales it into the sub-range the "
                       "current channel or colour owns, and nothing in this class or any "
                       "caller reads the value back")

# ---------------------------------------------------------------------------- the statics
#: `:21`, the axis constants, and `:24`'s labels in ij1's order.
X_AXIS, Y_AXIS, Z_AXIS = 0, 1, 2
AXIS_LIST = ("X-Axis", "Y-Axis", "Z-Axis")

#: `:22`, the projection methods, and `:25`'s labels.
NEAREST_POINT, BRIGHTEST_POINT, MEAN_VALUE = 0, 1, 2
METHOD_LIST = ("Nearest Point", "Brightest Point", "Mean Value")

#: `:23`. The fixed-point scale every rotation goes through: `costheta` and `sintheta` are
#: `(int)(8192*cos(theta)+0.5)`, so a rotation is integer arithmetic with 13 fractional bits
#: and `/BIGPOWEROF2` is where it comes back.
BIGPOWEROF2 = 8192

#: `:27-36`, the ten `private static`s the dialog remembers between clicks. Declared at module
#: scope for the reason `slicer`'s four are: a Java static outlives the instance, and an
#: instance attribute would make every click start from ij1's field initialisers.
AXIS_OF_ROTATION_S = Y_AXIS
PROJECTION_METHOD_S = BRIGHTEST_POINT
INIT_ANGLE_S = 0
TOTAL_ANGLE_S = 360
ANGLE_INC_S = 10
OPACITY_S = 0
DEPTH_CUE_SURF_S = 0
DEPTH_CUE_INT_S = 50
INTERPOLATE_S = False
ALL_TIME_POINTS_S = False


def reset() -> None:
    """The ten statics back to `:27-36`'s initialisers.

    Not an ij1 method. Java reloads the class per JVM and this process does not, so the
    survey and the suite need a door onto what a fresh `ij.plugin.Projector` would have
    remembered — `slicer.reset`'s contract, for twice as many fields.
    """
    global AXIS_OF_ROTATION_S, PROJECTION_METHOD_S, INIT_ANGLE_S, TOTAL_ANGLE_S
    global ANGLE_INC_S, OPACITY_S, DEPTH_CUE_SURF_S, DEPTH_CUE_INT_S
    global INTERPOLATE_S, ALL_TIME_POINTS_S
    AXIS_OF_ROTATION_S = Y_AXIS
    PROJECTION_METHOD_S = BRIGHTEST_POINT
    INIT_ANGLE_S = 0
    TOTAL_ANGLE_S = 360
    ANGLE_INC_S = 10
    OPACITY_S = 0
    DEPTH_CUE_SURF_S = 0
    DEPTH_CUE_INT_S = 50
    INTERPOLATE_S = False
    ALL_TIME_POINTS_S = False


# ---------------------------------------------------------------------- Java's arithmetic
def _int(value) -> int:
    """`(int)aDouble` — truncation toward zero, which Python's `int()` is."""
    return int(value)


def _idiv(a: int, b: int) -> int:
    """Java's `/` on two `int`s — **truncation toward zero**, and `/ by zero` throws.

    JLS §15.17.2. This class divides signed integers in twelve places and every one of them
    can see a negative numerator:

        ynew = (ycostheta - zsintheta)/BIGPOWEROF2 + ycenter - top;     // :533
        projArray[offset] = (byte)((depthCueInt*thispixel/100 + ...    // :575

    `ycostheta` is `(top-ycenter-1+j)*costheta` and `costheta` is negative for every angle
    past 90°, so the numerator is negative over half of every rotation. Python's `//` floors,
    which is one *less* than Java for a negative quotient with a remainder — so a port that
    spelled this `//` would put a whole half of the volume one row out of place and leave the
    other half right.

    **The zero divisor is a case here and not a caller's error**, which is where this differs
    from `float_processor.java_int_div`: `doOneProjectionZ:707`'s
    `zmaxminuszmintimes100` is `100*(zmax-zmin)` with both taken off the slice count, and a
    one-slice volume makes it 0. Java answers that with `ArithmeticException: / by zero` and
    Python answers a bare `//` with `ZeroDivisionError`, so the two sides agree that the
    click has no pixels to show and disagree only about the word. `projector_survey` writes
    both as `ArithmeticException`, which is the fact the cell is for.
    """
    if b == 0:
        raise ZeroDivisionError("/ by zero")
    quotient = abs(a) // abs(b)
    return -quotient if (a < 0) != (b < 0) else quotient


def _byte(value: int) -> int:
    """Java's `(byte)` narrowing followed by the `&0xff` every reader here applies.

    `(byte)300` is 44 and `((byte)300)&0xff` is 44, so the pair is one mask. Every store into
    `projArray`, `opaArray` and `brightCueArray` goes through it — and **on every cell of the
    reference it is an identity**, because no depth-cued sum reaches 256. The module docstring
    says why that is the geometry rather than the specimens, and
    `tests/test_projector.py` scores a clamping mutant of this function at 0 cells.
    """
    return value & 0xff


def _short(value: int) -> int:
    """Java's `(short)` narrowing — `zBuffer`, `cueZBuffer` and `countBuffer` are `short[]`.

    Signed, so a z coordinate past 32767 wraps negative. **No cell of the reference reaches
    it** — an identity mutant of this function moves 0 of 2,052 — and the cast is here because
    `:373`'s sentinel is `(short)32767` and a reader who saw a plain `int` would not know the
    buffer was 16 bits wide. The one thing it could bite is `countBuffer`, which a mean-value
    projection increments once per contributing voxel: a volume with more than 32767 voxels
    landing on one output pixel would count negative and `:407`'s `count!=0` would divide by
    it.
    """
    masked = value & 0xffff
    return masked - 0x10000 if masked >= 0x8000 else masked


#: Captured originals so mutation tests monkeypatching `_idiv`/`_byte`/`_short` fall back to
#: the scalar transcription while production runs take the bit-exact NumPy fast path.
_ORIG_IDIV = _idiv
_ORIG_BYTE = _byte
_ORIG_SHORT = _short


def _first_frame(imp) -> int:
    """`doHyperstackProjections:177`'s `f1 = f2 = imp.getFrame()`, as its own function.

    **A seam this module adds to ij1's shape**, which is `slicer._is_ortho`'s licence and its
    reason: a decision spelled inside a method that also builds an image cannot be mutated on
    its own, and this one is the difference between projecting the current frame and the next.
    `f1` and `f2` are zero-based — `:172-173` initialise them 0 and `getNFrames()-1` — and
    `getFrame()` is one-based, so this returns a number one too large and `:189`'s `f+1` adds
    another. The repair a reader supplies is `- 1`; `tests/test_projector.py` scores it.
    """
    return imp.position[2]


def _even_width(projwidth: int) -> int:
    """`doProjections:333-334`'s one-sided evening, as its own function.

        if ((projwidth%2)==1)
            projwidth++;

    `projheight` is left alone, and ij1 gives no reason for either half. **It turns out to be
    what stops the Y arm dividing by zero.** `doOneProjectionY:608-609` builds its z range as
    `zcenter ± projwidth/2`, so a `projwidth` of 1 would make both halves 0 and the denominator
    with them — and a one-slice volume under a one-pixel-wide selection is exactly that shape.
    The bump to 2 saves it; `doOneProjectionX`'s `projheight` has no such bump, and the same
    volume under a one-pixel-*tall* selection throws. Measured, three cases of one specimen —
    `one`+`thin` about X raises and `one`+`narrow` about Y does not.

    A seam for `_z_extent`'s reason, and `tests/test_projector.py` scores deleting it.
    """
    return projwidth + 1 if projwidth % 2 == 1 else projwidth


def _z_extent(n_slices: int, slice_interval: float, zcenter: int) -> tuple[int, int]:
    """`doOneProjectionZ:704-705`'s `zmax`/`zmin`, as their own function.

        //zmax = zcenter + projwidth/2;
        //zmin = zcenter - projwidth/2;
        zmax = (int)((nSlices-1)*sliceInterval+0.5) - zcenter;
        zmin = -zcenter;

    The two commented-out lines above are what `doOneProjectionX:508-509` and
    `doOneProjectionY:608-609` still use. What replaced them is the volume's depth, which
    **is** zero for a one-slice volume — so `zmaxminuszmintimes100` is 0 and every depth cue
    in this arm divides by it, on the plainest input this row takes.

    **The other two arms collapse as well and need more to do it**, which is where the first
    draft of this docstring was wrong: it argued that `projwidth`/`projheight` are at least
    the selection's own width and height, which is true and does not help, because the halves
    are *integer* halves and 1 halves to 0. See `_even_width`, and the three measured cases.

    A seam for the same reason `_first_frame` is one: the repair a reader supplies is the pair
    of commented-out lines, and `tests/test_projector.py` scores it.
    """
    return (_round_half_up((n_slices - 1) * slice_interval) - zcenter, -zcenter)


def _round_half_up(value: float) -> int:
    """`(int)(x + 0.5)`, which this class writes eleven times and `Math.round` never.

    Not `Math.round`: `(int)(-0.7+0.5)` is 0 and `Math.round(-0.7)` is -1. `:525`'s
    `z = (int)((k-1)*sliceInterval+0.5) - zcenter` is the one that can see a negative
    argument, through a negative `pixelDepth` — which `showDialog` does **not** repair, where
    `Slicer.showDialog:263-264` does.
    """
    return int(value + 0.5)


class Projector:
    """Projector, Projector.java:19-869. `run(arg)` is the menu entry point.

    The ten `private` fields at `:38-47` are initialised from the ten statics at construction
    — Java field initialisers, so a new instance per click reads whatever the last
    interactive click left — and `:49-66` are the working state.
    """

    def __init__(self):
        #: `:38-47` — the ten fields that shadow the statics, read at construction.
        self.axis_of_rotation = AXIS_OF_ROTATION_S
        self.projection_method = PROJECTION_METHOD_S
        self.init_angle = INIT_ANGLE_S
        self.total_angle = TOTAL_ANGLE_S
        self.angle_inc = ANGLE_INC_S
        self.opacity = OPACITY_S
        self.depth_cue_surf = DEPTH_CUE_SURF_S
        self.depth_cue_int = DEPTH_CUE_INT_S
        self.interpolate = INTERPOLATE_S
        self.all_time_points = ALL_TIME_POINTS_S
        #: `:49-52`. `debugMode` has no widget — `:129` and `:151` are commented out in ij1 —
        #: so its only value is `false` and `:441-454`'s seven `show()` calls are unreachable
        #: from any click.
        self.debug_mode = False
        self.slice_interval = 1.0
        self.transparency_lower = 1
        self.transparency_upper = 255
        #: `:53-55`. `stack` is the **byte** stack `doProjections:276-281` may have built;
        #: `stack2` is the output.
        self.imp = None
        self.stack = None
        self.stack2 = None
        #: `:56-57` — the selection's bounds and the source's width, read once per projection.
        self.width = self.height = self.image_width = 0
        self.left = self.right = self.top = self.bottom = 0
        #: `:58-60`, the six buffers. `projArray` is a **view into `stack2`'s current slice**
        #: exactly as ij1's is (`:368`'s `(byte[])stack2.getPixels(n+1)`), so a write here
        #: lands in the output image; the other five are this class's own.
        self.proj_array = None
        self.opa_array = None
        self.bright_cue_array = None
        self.z_buffer = None
        self.cue_z_buffer = None
        self.count_buffer = None
        self.sum_buffer = None
        #: `:61-66`.
        self.is_rgb = False
        self.label = ""
        self.done = False
        #: `:64` — `Interpreter.isBatchMode()`, read once at construction. Its two readers in
        #: ij1 are both inside the commented-out `:428-429`, so the field is written and never
        #: used; transcribed because a reader counting this class's state would otherwise find
        #: one fewer field than ij1 has.
        self.batch_mode = False
        self.progress_base = 0.0
        self.progress_scale = 1.0
        self.show_micro_progress = True

    # ------------------------------------------------------------------ the door
    def run(self, arg=""):
        """Projector.run, Projector.java:68-102 — five forks and only one of them is a guard.

        **The one guard is a spacing and not a shape.** `:77`'s `sliceInterval>100` is the
        whole of this row's input validation: there is no stack-size test, no selection-type
        test and no bit-depth test, so a single 8-bit image with an oval selection reaches
        `doProjections` — and about the Z axis it divides by zero (see the module docstring).

        `:71-74`'s inverted-LUT question is `!IJ.isMacro()`, so every scripted click walks
        past it; `ZProjector.lutMessage` is the string it would have shown.

        `:83-89` is the **hyperstack fork and it returns whatever happens** — including the
        `IJ.error` arm, so a hyperstack with one z plane produces an error and no image.

        `:90-94`'s z rescale comes **before** the RGB fork, so an interpolated RGB projection
        is built from a rescaled RGB stack; `:91` rebinds `imp`, so everything below works on
        the rescaled copy and `this.imp` — which `allocateArrays` reads — still points at the
        original.
        """
        self.imp = IJ.get_image()                                    # :69
        if self.imp is None:
            return None
        imp = self.imp
        ip = imp.processor()                                         # :70
        if rank_filters.is_inverted_lut(ip) and not IJ.is_macro():   # :71
            if not IJ.show_message_with_cancel("3D Project", _LUT_MESSAGE):   # :72-73
                return None
        if not self.show_dialog():                                   # :75-76
            return None
        if self.slice_interval > 100:                                # :77-80
            IJ.error("Z spacing (" + str(_int(self.slice_interval)) + ") is too large.")
            return None
        # `:81` — `imp.startTiming()`, a `System.currentTimeMillis()` into a field nothing in
        # this class reads back. `slicer.run`'s `:73` is the same statement for the same
        # reason.
        self.is_rgb = imp.image_type == COLOR_RGB                    # :82
        if imp.is_hyperstack():                                      # :83
            if imp.n_slices > 1:                                     # :84-85
                self.do_hyperstack_projections(imp)
            else:                                                    # :86-87
                IJ.error("Hyperstack Z dimension must be greater than 1")
            return None                                              # :88
        if self.interpolate and self.slice_interval > 1.0:           # :90
            imp = self.z_scale(imp, True)                            # :91
            if imp is None:                                          # :92
                return None
            self.slice_interval = 1.0                                # :93
        if self.is_rgb:                                              # :95-96
            self.do_rgb_projections(imp)
            return None
        imp2 = self.do_projections(imp)                              # :98
        if imp2 is not None:                                         # :99-100
            imp2.show()
        return imp2

    # ------------------------------------------------------------------ the dialog
    def show_dialog(self):
        """showDialog, Projector.java:104-163 — **and two of its eleven fields are inverted**.

            gd.addNumericField("Surface depth-cueing (0-100%):", 100-depthCueSurf, 0);  // :124
            ...
            depthCueSurf =  100-(int)gd.getNextNumber();                                // :146

        So the widget shows *cueing* where the field holds its complement, and a macro key of
        `surface=100` means `depthCueSurf=0` — no cueing at all. Both the reference and the
        suite drive the **macro** spelling, which is the widget's.

        **`:137` writes the image's own `Calibration`.** `cal` is the live object
        (`ImagePlus.getCalibration` hands it back rather than a copy), so `cal.pixelDepth =
        gd.getNextNumber()` changes the source's depth to whatever the dialog answered — and
        on a macro-driven click that is the recorded `slice=` value. `:138`'s `pixelWidth==0.0`
        repair is written to the same live object. The reference's `source` group measures
        both.

        `:111`'s `hyperstack` is `isHyperStack() && getNFrames()>1`, so the *All time points*
        checkbox exists for a time series and not for a z-only hyperstack — and `:149-150`
        reads it only when it was added, which is `GenericDialog`'s contract and not a guard.

        There is **no `!IJ.isMacro()` arm here.** Every field of `:152-161` is written on
        every click, macro or not, which is where this dialog differs from `Slicer`'s: a
        scripted 3D Project leaves all ten statics holding what it used.
        """
        global AXIS_OF_ROTATION_S, PROJECTION_METHOD_S, INIT_ANGLE_S, TOTAL_ANGLE_S
        global ANGLE_INC_S, OPACITY_S, DEPTH_CUE_SURF_S, DEPTH_CUE_INT_S
        global INTERPOLATE_S, ALL_TIME_POINTS_S

        imp = self.imp
        # `:105`'s `ip` is read for `:106-108` alone, and PyFiji keeps the threshold on the
        # `ImagePlus` rather than on the processor — `image_plus.is_threshold`'s note, and the
        # same three fields `ImageProcessor.setThreshold` writes in ij1.
        if imp.is_threshold():                                       # :106
            self.transparency_lower = _int(imp.min_threshold)        # :107
            self.transparency_upper = _int(imp.max_threshold)        # :108
        cal = imp.calibration                                        # :110
        hyperstack = imp.is_hyperstack() and imp.n_frames > 1        # :111
        gd = generic_dialog.GenericDialog("3D Projection")           # :112
        gd.add_choice("Projection method:", list(METHOD_LIST),
                      METHOD_LIST[self.projection_method])           # :113
        gd.add_choice("Axis of rotation:", list(AXIS_LIST),
                      AXIS_LIST[self.axis_of_rotation])              # :114
        gd.add_numeric_field("Slice spacing (" + cal.get_units() + "):",
                             cal.pixel_depth, 2)                     # :116
        gd.add_numeric_field("Initial angle (0-359 degrees):", self.init_angle, 0)     # :118
        gd.add_numeric_field("Total rotation (0-359 degrees):", self.total_angle, 0)   # :119
        gd.add_numeric_field("Rotation angle increment:", self.angle_inc, 0)           # :120
        gd.add_numeric_field("Lower transparency bound:", self.transparency_lower, 0)  # :121
        gd.add_numeric_field("Upper transparency bound:", self.transparency_upper, 0)  # :122
        gd.add_numeric_field("Opacity (0-100%):", self.opacity, 0)                     # :123
        gd.add_numeric_field("Surface depth-cueing (0-100%):",
                             100 - self.depth_cue_surf, 0)           # :124
        gd.add_numeric_field("Interior depth-cueing (0-100%):",
                             100 - self.depth_cue_int, 0)            # :125
        gd.add_checkbox("Interpolate", self.interpolate)             # :126
        if hyperstack:                                               # :127-128
            gd.add_checkbox("All time points", self.all_time_points)
        gd.add_help(ij_module.URL2 + "/docs/menus/image.html#project")            # :131
        gd.show_dialog()                                             # :132
        if gd.was_canceled:                                          # :133-134
            return False
        self.projection_method = gd.get_next_choice_index()          # :135
        self.axis_of_rotation = gd.get_next_choice_index()           # :136
        cal.pixel_depth = gd.get_next_number()                       # :137
        if cal.pixel_width == 0.0:                                   # :138
            cal.pixel_width = 1.0
        self.slice_interval = cal.pixel_depth / cal.pixel_width      # :139
        self.init_angle = _int(gd.get_next_number())                 # :140
        self.total_angle = _int(gd.get_next_number())                # :141
        self.angle_inc = _int(gd.get_next_number())                  # :142
        self.transparency_lower = _int(gd.get_next_number())         # :143
        self.transparency_upper = _int(gd.get_next_number())         # :144
        self.opacity = _int(gd.get_next_number())                    # :145
        self.depth_cue_surf = 100 - _int(gd.get_next_number())       # :146
        self.depth_cue_int = 100 - _int(gd.get_next_number())        # :147
        self.interpolate = gd.get_next_boolean()                     # :148
        if hyperstack:                                               # :149-150
            self.all_time_points = gd.get_next_boolean()
        AXIS_OF_ROTATION_S = self.axis_of_rotation                   # :152
        PROJECTION_METHOD_S = self.projection_method                 # :153
        INIT_ANGLE_S = self.init_angle                               # :154
        TOTAL_ANGLE_S = self.total_angle                             # :155
        ANGLE_INC_S = self.angle_inc                                 # :156
        OPACITY_S = self.opacity                                     # :157
        DEPTH_CUE_SURF_S = self.depth_cue_surf                       # :158
        DEPTH_CUE_INT_S = self.depth_cue_int                         # :159
        INTERPOLATE_S = self.interpolate                             # :160
        ALL_TIME_POINTS_S = self.all_time_points                     # :161
        return True                                                  # :162

    # ------------------------------------------------------------------ the two wrappers
    def do_hyperstack_projections(self, imp):
        """doHyperstackProjections, Projector.java:165-229 — **and `finalSlices` is a swap**.

        `:215-218` is the statement that decides the result's shape:

            if (imp.getNFrames()==1 || !allTimePoints) {
                finalFrames = finalSlices;
                finalSlices = 1;
            }

        so the projections of a z stack come out as **frames** — a movie — and only an
        all-time-points drive over a real time series keeps them as slices. `finalChannels` is
        the source's channel count either way (`:169`).

        **`:172-177` mixes a one-based frame into a zero-based loop variable.**

            int f1 = 0;
            int f2 = imp.getNFrames()-1;
            ...
            if (!allTimePoints)
                f1 = f2 = imp.getFrame();                                  // :177
            ...
                ImagePlus impD = (new Duplicator()).run(imp, c+1, c+1, 1,
                                     imp.getNSlices(), f+1, f+1);          // :189

        `f` is a zero-based frame everywhere else — `f1` starts at 0, `f2` at
        `getNFrames()-1`, and `:189` adds one to get ij1's one-based frame — and `getFrame()`
        is already one-based. So with *All time points* off the row projects the frame
        **after** the current one: measured, `hyz1`'s two-frame specimen sits at frame 1 and
        the click produces frame 2's projection, where the *All time points* drive over the
        same specimen produces frame 1's as its first plane. On the last frame the two agree
        again, because `ImagePlus.getStackIndex` clamps `frame>nFrames` to `nFrames`
        (`ImagePlus.java:1917-1928`) — so the defect is invisible exactly where a user is
        most likely to look. Transcribed, and the reference's `hyper` group pins the clamp.

        `:174-175` turns *All time points* off for a 24-bit hyperstack **before** reading
        `f1`/`f2`, so an RGB hyperstack always takes that arm.

        **`:203`'s `impD.close()` is inside the non-RGB arm**, so the RGB one leaks its
        duplicate — which changes nothing here, because a closed `ImagePlus` is a manager
        entry and this one was never shown.

        `:220` and `:221-226` call `hyper_stack_converter.to_hyper_stack` and wrap the
        `CompositeImage` with `copy_luts` + `reset_display_ranges`.
        """
        original_slice_interval = self.slice_interval                # :166
        build_imp = None                                             # :167
        proj_imp_d = None                                            # :168
        final_channels = imp.n_channels                              # :169
        final_slices = imp.n_slices                                  # :170
        final_frames = imp.n_frames                                  # :171
        f1 = 0                                                       # :172
        f2 = imp.n_frames - 1                                        # :173
        if imp.bit_depth() == 24:                                    # :174-175
            self.all_time_points = False
        if not self.all_time_points:                                 # :176-177
            f1 = f2 = _first_frame(imp)                          # :177
        channels = imp.n_channels                                    # :179
        self.progress_scale = 1.0 / channels                         # :180
        if self.all_time_points:                                     # :181-182
            self.show_micro_progress = False
        count = 1                                                    # :183
        for c in range(channels):                                    # :184
            for f in range(f1, f2 + 1):                              # :185
                if self.all_time_points:                             # :186-187
                    IJ.show_progress_index(count, channels * imp.n_frames)
                    count += 1
                self.slice_interval = original_slice_interval        # :188
                imp_d = duplicator.Duplicator().run_hyperstack(      # :189
                    imp, c + 1, c + 1, 1, imp.n_slices, f + 1, f + 1)
                imp_d.set_calibration(imp.calibration)               # :190
                if self.interpolate and self.slice_interval > 1.0:   # :191
                    imp_d = self.z_scale(imp_d, False)               # :192
                    if imp_d is None:                                # :193
                        return
                    self.slice_interval = 1.0                        # :194
                if self.is_rgb:                                      # :196-197
                    self.do_rgb_projections(imp_d)
                else:                                                # :198-211
                    self.progress_base = float(c) / channels         # :199
                    proj_imp_d = self.do_projections(imp_d)          # :200
                    if proj_imp_d is None:                           # :201
                        return
                    final_slices = proj_imp_d.n_slices               # :202
                    imp_d.close()                                    # :203
                    if (f == 0 or not self.all_time_points) and c == 0:      # :204-206
                        build_imp = proj_imp_d
                        build_imp.title = "BuildStack"
                    else:                                            # :207-210
                        concat = concatenator.Concatenator()
                        build_imp = concat.concatenate([build_imp, proj_imp_d], False)
                if self.done:                                        # :212
                    return
        if imp.n_frames == 1 or not self.all_time_points:            # :215-218
            final_frames = final_slices
            final_slices = 1
        if imp.n_channels > 1:                                       # :219
            build_imp = hyper_stack_converter.to_hyper_stack(        # :220
                build_imp, final_channels, final_slices, final_frames,
                "xyztc", "composite")
        if hyper_stack_converter.is_composite(imp):                  # :221
            build_imp2 = composite_image.wrap(build_imp, composite_image.COMPOSITE)   # :222
            composite_image.copy_luts(build_imp2, imp)                # :223
            composite_image.reset_display_ranges(build_imp2)          # :224
            build_imp = build_imp2                                   # :225
        build_imp.title = "Projections of " + imp.short_title()       # :227
        build_imp.show()                                              # :228
        _ = proj_imp_d

    def do_rgb_projections(self, imp):
        """doRGBProjections, Projector.java:231-261 — three volumes, and a preference it moves.

        `:232-233` and `:260` bracket the whole method in `Prefs.useInvertingLut = false`,
        because `ChannelSplitter.splitRGB` builds three `ByteProcessor`s and the preference
        would have given each an inverting LUT. The restore at `:260` is **after** the merged
        image is shown, and there is no `finally`: an exception anywhere between leaves the
        preference cleared.

        `:239-241` puts the **same `Roi` object** on all three channels, so a projection of a
        selected RGB image shares one selection between three images — which matters here only
        because `doProjections:303` reads `ip.getRoi()` off each one in turn.

        `:258`'s `mergeStacks(w, h, d, red, green, blue, true)` is the six-argument static's
        *keep* arm, and `:259` shows the merge without a `setTitle` — the title is the
        constructor's, *"Projection of  "* with the two spaces ij1 has.
        """
        saved = prefs.bit(prefs.USE_INVERTING_LUT_BIT)               # :232
        _write_use_inverting_lut(False)                              # :233
        channels = channel_splitter.split_rgb_stack(                 # :234
            image_stack.stack_of(imp), True)
        red = image_stack.image_of("Red", channels[0])               # :235
        green = image_stack.image_of("Green", channels[1])           # :236
        blue = image_stack.image_of("Blue", channels[2])             # :237
        cal = imp.calibration                                        # :238
        roi = imp.roi                                                # :239
        if roi is not None:                                          # :240-241
            red.roi = roi
            green.roi = roi
            blue.roi = roi
        red.set_calibration(cal)                                     # :242
        green.set_calibration(cal)
        blue.set_calibration(cal)
        self.label = "Red: "                                         # :243
        self.progress_base = 0.0                                     # :244
        self.progress_scale = 1.0 / 3.0                              # :245
        red = self.do_projections(red)                               # :246
        if red is None or self.done:                                 # :247
            return
        self.label = "Green: "                                       # :248
        self.progress_base = 1.0 / 3.0                               # :249
        green = self.do_projections(green)                           # :250
        if green is None or self.done:                               # :251
            return
        self.label = "Blue: "                                        # :252
        self.progress_base = 2.0 / 3.0                               # :253
        blue = self.do_projections(blue)                             # :254
        if blue is None or self.done:                                # :255
            return
        # `:256`'s `w`, `h` and `d` are read by the six-argument `mergeStacks`; PyFiji's takes
        # the three stacks and reads their own shape, which is what ij1's does with them
        # (`RGBStackMerge.java:355-359` re-reads `getWidth()` off each).
        stack = rgb_stack_merge.merge_stacks(image_stack.stack_of(red),         # :258
                                             image_stack.stack_of(green),
                                             image_stack.stack_of(blue), True)
        image_stack.image_of("Projection of  " + imp.short_title(), stack).show()   # :259
        _write_use_inverting_lut(saved)                              # :260

    # ------------------------------------------------------------------ the arithmetic
    def do_projections(self, imp):
        """doProjections, Projector.java:263-458 — the loop over angles, and four fixups.

        **`:276-281` rescales every 16- and 32-bit slice on its own.**
        `stack.getProcessor(i).convertToByte(true)` asks each processor for its own display
        range, and a stack built by `ImageStack.addSlice` carries none (`min` is
        `Double.MAX_VALUE`, `ImageStack.java:329`), so each processor scans **itself** — a
        16-bit slice whose brightest voxel is dim comes out as bright as one whose brightest
        is saturated. Relative depth is destroyed before a single ray is cast, and the
        reference measures it with a specimen whose slices have deliberately different ranges.

        **`:282-300` counts the projections by walking the angles.** `angleInc==0` with a
        non-zero `totalAngle` is repaired to 5 at `:282-283`; a negative increment is made
        positive for the count and put back at `:300`, so `rotation=-10` produces the same
        **number** of projections as `+10` and steps the other way. `:296-297` reads `angle`
        **after** the loop has overshot, so the default `total=360 increment=10` counts 37
        and then drops one: 36 projections, because 360° and 0° are the same picture.

        **`:318-332` picks the projection's size and only two axes get the cheap one.**
        `minProjSize` is a local initialised `true` and never assigned, so the `else` arm is
        dead for X and Y and live for Z — which is why a Z-axis projection is square-ish and
        an X-axis one keeps the selection's width.

        **`:333-334` makes `projwidth` even and leaves `projheight` alone**, with no comment
        for either half — and `_even_width` is where the consequence is written down: it is
        what stops the Y arm dividing by zero on a degenerate selection, where the X arm has
        no such bump and does. Deleting it moves **123 cells**, because the default `projwidth`
        of every specimen here is odd.

        `:415-425` is the Z arm's hole filler: any zero pixel with four non-zero neighbours
        becomes their mean. It runs over the **row-major** array with no row guard, so the
        pixel at the start of a row takes the last pixel of the one above it as its `prevval`.
        """
        min_proj_size = True                                         # :273
        self.stack = image_stack.stack_of(imp)                       # :275
        if imp.bit_depth() in (16, 32):                              # :276
            stack2 = image_stack.Stack(imp.width, imp.height, GRAY8)  # :277
            for i in range(1, self.stack.size() + 1):                # :278
                stack2.add_slice_processor(
                    image_processor.convert_to_byte(self.stack.get_processor(i), True))   # :279
            self.stack = stack2                                      # :280
        if self.angle_inc == 0 and self.total_angle != 0:            # :282-283
            self.angle_inc = 5
        neg_inc = self.angle_inc < 0                                 # :284
        if neg_inc:                                                  # :285
            self.angle_inc = -self.angle_inc
        angle = 0                                                    # :286
        n_projections = 0                                            # :287
        if self.angle_inc == 0:                                      # :288-289
            n_projections = 1
        else:                                                        # :290-295
            while angle <= self.total_angle:
                n_projections += 1
                angle += self.angle_inc
        if angle > 360:                                              # :296-297
            n_projections -= 1
        if n_projections <= 0:                                       # :298-299
            n_projections = 1
        if neg_inc:                                                  # :300
            self.angle_inc = -self.angle_inc

        _ip = imp.processor()                                        # :302
        r = _processor_roi(imp)                                      # :303
        self.left = r[0]                                             # :304
        self.top = r[1]                                              # :305
        self.right = r[0] + r[2]                                     # :306
        self.bottom = r[1] + r[3]                                    # :307
        n_slices = imp.stack_size()                                  # :308
        self.image_width = imp.width                                 # :309
        self.width = self.right - self.left                          # :310
        self.height = self.bottom - self.top                         # :311
        xcenter = _idiv(self.left + self.right, 2)                   # :312
        ycenter = _idiv(self.top + self.bottom, 2)                   # :313
        zcenter = _int(n_slices * self.slice_interval / 2.0 + 0.5)   # :314

        projwidth = 0                                                # :316
        projheight = 0                                               # :317
        depth = n_slices * self.slice_interval
        if min_proj_size and self.axis_of_rotation != Z_AXIS:        # :318
            if self.axis_of_rotation == X_AXIS:                      # :320-323
                projheight = _int(math.sqrt(depth * depth + self.height * self.height) + 0.5)
                projwidth = self.width
            elif self.axis_of_rotation == Y_AXIS:                    # :324-327
                projwidth = _int(math.sqrt(depth * depth + self.width * self.width) + 0.5)
                projheight = self.height
        else:                                                        # :329-332
            projwidth = _int(math.sqrt(depth * depth + self.width * self.width) + 0.5)
            projheight = _int(math.sqrt(depth * depth + self.height * self.height) + 0.5)
        projwidth = _even_width(projwidth)                           # :333-334
        projsize = projwidth * projheight                            # :335
        if projwidth <= 0 or projheight <= 0:                        # :336-339
            IJ.error("'projwidth' or 'projheight' <= 0")
            return None
        # `:340-353`'s `catch (OutOfMemoryError)` is Java's heap and not a decision this port
        # can take: `allocate_arrays` raises `MemoryError` where ij1 catches one, and the arm
        # below it is an `IJ.error` and a null. Left out rather than faked, which is
        # `new_image._enough_memory`'s ruling for the same class of statement.
        self.allocate_arrays(n_projections, projwidth, projheight)   # :341
        projections = image_stack.image_of(                          # :354
            "Projections of " + imp.short_title(), self.stack2)
        # **ij1's `ImagePlus` holds the very `ImageStack` it was handed**, so `:368`'s
        # `stack2.getPixels(n+1)` and the image's own pixels are one array and the loop below
        # writes into the result it has already built. `image_stack.image_of` copies —
        # `Stack.volume` is an `np.stack` — so the store is swapped for the image's here, and
        # `stack_of` hands back slices that *are* views into it (its own docstring: *"the
        # pixels are shared, not copied"*). One statement, and without it every projection
        # after the first would be written into an array nothing reads.
        self.stack2 = image_stack.stack_of(projections)
        projections.set_calibration(imp.calibration)                 # :355

        IJ.reset_escape()                                            # :358
        theta = self.init_angle                                      # :359
        IJ.reset_escape()                                            # :360
        for n in range(n_projections):                               # :361
            IJ.show_status(str(n) + "/" + str(n_projections))        # :362
            self.show_progress(float(n) / n_projections)             # :363
            thetarad = theta * math.pi / 180.0                       # :364
            costheta = _int(BIGPOWEROF2 * math.cos(thetarad) + 0.5)  # :365
            sintheta = _int(BIGPOWEROF2 * math.sin(thetarad) + 0.5)  # :366
            self.proj_array = self.stack2.get_pixels(n + 1).reshape(-1)          # :368
            fast_path = (_idiv is _ORIG_IDIV and _byte is _ORIG_BYTE and _short is _ORIG_SHORT)
            if self.projection_method == NEAREST_POINT or self.opacity > 0:      # :371
                if isinstance(self.z_buffer, np.ndarray):
                    self.z_buffer.fill(32767)
                else:
                    for i in range(projsize):                            # :372-373
                        self.z_buffer[i] = _short(32767)
            if self.opacity > 0 and self.projection_method != NEAREST_POINT:     # :375
                if isinstance(self.opa_array, np.ndarray):
                    self.opa_array.fill(0)
                else:
                    for i in range(projsize):                            # :376-377
                        self.opa_array[i] = 0
            if self.projection_method == BRIGHTEST_POINT and self.depth_cue_int < 100:  # :379
                if isinstance(self.bright_cue_array, np.ndarray):
                    self.bright_cue_array.fill(0)
                    self.cue_z_buffer.fill(0)
                else:
                    for i in range(projsize):                            # :380-381
                        self.bright_cue_array[i] = 0
                    for i in range(projsize):                            # :382-383
                        self.cue_z_buffer[i] = 0
            if self.projection_method == MEAN_VALUE:                 # :385
                if isinstance(self.sum_buffer, np.ndarray):
                    self.sum_buffer.fill(0)
                    self.count_buffer.fill(0)
                else:
                    for i in range(projsize):                            # :386-387
                        self.sum_buffer[i] = 0
                    for i in range(projsize):                            # :388-389
                        self.count_buffer[i] = 0
            if self.axis_of_rotation == X_AXIS:                      # :391-394
                self.do_one_projection_x(n_slices, ycenter, zcenter, projwidth,
                                         projheight, costheta, sintheta)
            elif self.axis_of_rotation == Y_AXIS:                    # :395-397
                self.do_one_projection_y(n_slices, xcenter, zcenter, projwidth,
                                         projheight, costheta, sintheta)
            else:                                                    # :398-400
                self.do_one_projection_z(n_slices, xcenter, ycenter, zcenter, projwidth,
                                         projheight, costheta, sintheta)

            if self.projection_method == MEAN_VALUE:                 # :403-410
                if fast_path and isinstance(self.sum_buffer, np.ndarray):
                    cnt = self.count_buffer.astype(np.int16).astype(np.int64)
                    nz = cnt != 0
                    if nz.any():
                        s_nz = self.sum_buffer[nz]
                        c_nz = cnt[nz]
                        q = np.abs(s_nz) // np.abs(c_nz)
                        q = np.where((s_nz < 0) != (c_nz < 0), -q, q)
                        self.proj_array[nz] = (q & 0xFF).astype(np.uint8)
                else:
                    for i in range(projsize):
                        count = int(self.count_buffer[i])
                        if count != 0:
                            self.proj_array[i] = _byte(_idiv(int(self.sum_buffer[i]), count))
            if self.opacity > 0 and self.projection_method != NEAREST_POINT:     # :411-414
                if fast_path and isinstance(self.opa_array, np.ndarray):
                    num = (self.opacity * self.opa_array.astype(np.int64)
                           + (100 - self.opacity) * self.proj_array.astype(np.int64))
                    q = np.where(num >= 0, num // 100, -((-num) // 100))
                    self.proj_array[:] = (q & 0xFF).astype(np.uint8)
                else:
                    for i in range(projsize):
                        self.proj_array[i] = _byte(
                            _idiv(self.opacity * int(self.opa_array[i])
                                  + (100 - self.opacity) * int(self.proj_array[i]), 100))
            if self.axis_of_rotation == Z_AXIS:                      # :415-425
                if fast_path:
                    zeros = np.flatnonzero(self.proj_array[projwidth:projsize - projwidth] == 0)
                    for z_i in zeros:
                        i = int(z_i) + projwidth
                        prevval = int(self.proj_array[i - 1])
                        nextval = int(self.proj_array[i + 1])
                        aboveval = int(self.proj_array[i - projwidth])
                        belowval = int(self.proj_array[i + projwidth])
                        if prevval != 0 and nextval != 0 and aboveval != 0 and belowval != 0:
                            self.proj_array[i] = (prevval + nextval + aboveval + belowval) >> 2
                else:
                    for i in range(projwidth, projsize - projwidth):
                        curval = int(self.proj_array[i])
                        prevval = int(self.proj_array[i - 1])
                        nextval = int(self.proj_array[i + 1])
                        aboveval = int(self.proj_array[i - projwidth])
                        belowval = int(self.proj_array[i + projwidth])
                        if (curval == 0 and prevval != 0 and nextval != 0
                                and aboveval != 0 and belowval != 0):
                            self.proj_array[i] = _byte(
                                _idiv(prevval + nextval + aboveval + belowval, 4))

            theta = (theta + self.angle_inc) % 360                   # :427
            if IJ.escape_pressed():                                  # :430-436
                self.done = True
                IJ.beep()
                IJ.show_progress(1.0)
                IJ.show_status("aborted")
                break
            projections.set_slice(n + 1)                             # :437
        self.show_progress(1.0)                                      # :439
        # `:441-454` is the `debugMode` dump — seven `show()` calls behind a field with no
        # widget (`:129` and `:151` are commented out in ij1), so no click can reach it.
        return projections                                           # :456

    def allocate_arrays(self, n_projections, projwidth, projheight):
        """allocateArrays, Projector.java:461-481 — and it reads the **field** `imp`.

        `:463`'s `imp.getProcessor().getColorModel()` is the original image's, not the
        argument `doProjections` is working on; see the module docstring. `:464` then throws
        it away for RGB, which is the only reason the mismatch is invisible on the colour
        path.

        **`projArray` is allocated twice.** `:466`'s `new byte[projsize]` is overwritten by
        `:368`'s `getPixels` on the first pass of every projection loop, so the array made
        here is never read — ij1 allocates it so that `debugMode`'s `:442` has something
        non-null to show when `nProjections` is zero, which cannot happen.

        Which of the five other buffers exist is a function of the method and the opacity, and
        `doOneProjection*` reads that same pair of conditions back rather than testing the
        buffers for null.
        """
        projsize = projwidth * projheight                            # :462
        cm = None if self.is_rgb else self.imp.processor().palette   # :463-464
        self.stack2 = image_stack.Stack(projwidth, projheight, GRAY8, palette=cm)  # :465
        self.proj_array = np.zeros(projsize, dtype=np.uint8)         # :466
        for _i in range(n_projections):                              # :467-468
            self.stack2.add_slice(np.zeros((projheight, projwidth), dtype=np.uint8))
        use_np = (_idiv is _ORIG_IDIV and _byte is _ORIG_BYTE and _short is _ORIG_SHORT)
        if self.projection_method == NEAREST_POINT or self.opacity > 0:          # :469-470
            self.z_buffer = np.zeros(projsize, dtype=np.int32) if use_np else [0] * projsize
        if self.opacity > 0 and self.projection_method != NEAREST_POINT:         # :471-472
            self.opa_array = np.zeros(projsize, dtype=np.uint8) if use_np else [0] * projsize
        if self.projection_method == BRIGHTEST_POINT and self.depth_cue_int < 100:   # :473
            self.bright_cue_array = np.zeros(projsize, dtype=np.uint8) if use_np else [0] * projsize  # :474
            self.cue_z_buffer = np.zeros(projsize, dtype=np.int32) if use_np else [0] * projsize      # :475
        if self.projection_method == MEAN_VALUE:                     # :477
            self.sum_buffer = np.zeros(projsize, dtype=np.int64) if use_np else [0] * projsize        # :478
            self.count_buffer = np.zeros(projsize, dtype=np.int32) if use_np else [0] * projsize      # :479

    # ------------------------------------------------------------------ the three arms
    def do_one_projection_x(self, n_slices, ycenter, zcenter, projwidth, projheight,
                            costheta, sintheta):
        """doOneProjectionX, Projector.java:491-587 — **and `offset` walks rather than lands**.

        This is the one arm of the three that keeps `offset` across pixels:

            offset = offsetinit + ynew * projwidth;      // :535, once per row
            ...
            offset++;                                    // :541, once per pixel

        so a row of the source writes a contiguous run of the projection whatever the
        rotation did to it, and the run wraps to 0 whenever `:542-543` finds it out of range.
        Y and Z compute `offset` per pixel (`:640`, `:741`) and cannot run off the end of a
        row into the next. The visible difference is at the edges: an X projection smears a
        row's tail along the following row and the others drop it on pixel 0.

        `:521`'s `offsetinit` is `((projheight-bottom+top)/2)*projwidth + (projwidth-right+
        left)/2 - 1` — two signed `int` divides of numbers that are negative whenever the
        selection is larger than the projection, which a rotation about x can make it.

        **`:544`'s transparency test brackets everything below including the `offset++`'s
        effect but not the `offset++` itself**, so a transparent voxel still advances the
        cursor: the projection of a thresholded volume is not the projection of the same
        volume with the transparent voxels removed.
        """
        projsize = projwidth * projheight                            # :505
        zmax = zcenter + _idiv(projheight, 2)                        # :508
        zmin = zcenter - _idiv(projheight, 2)                        # :509
        zmaxminuszmintimes100 = 100 * (zmax - zmin)                  # :510
        c100_minus_depth_cue_int = 100 - self.depth_cue_int          # :511
        c100_minus_depth_cue_surf = 100 - self.depth_cue_surf        # :512
        depth_cue_int_lt_100 = self.depth_cue_int < 100              # :513
        depth_cue_surf_lt_100 = self.depth_cue_surf < 100            # :514
        opacity_or_nearest = (self.projection_method == NEAREST_POINT
                              or self.opacity > 0)                   # :515
        opacity_and_not_nearest = (self.opacity > 0
                                   and self.projection_method != NEAREST_POINT)   # :516
        mean_val = self.projection_method == MEAN_VALUE              # :517
        brightest_pt = self.projection_method == BRIGHTEST_POINT     # :518
        ycosthetainit = (self.top - ycenter - 1) * costheta          # :519
        ysinthetainit = (self.top - ycenter - 1) * sintheta          # :520
        offsetinit = (_idiv(projheight - self.bottom + self.top, 2) * projwidth
                      + _idiv(projwidth - self.right + self.left, 2) - 1)         # :521

        if (_idiv is _ORIG_IDIV and _byte is _ORIG_BYTE and _short is _ORIG_SHORT
                and self.bottom > self.top and self.right > self.left and projsize > 0):
            js = np.arange(self.top, self.bottom, dtype=np.int64)
            col = np.arange(self.right - self.left, dtype=np.int64)
            ycostheta_arr = (js - ycenter) * costheta
            ysintheta_arr = (js - ycenter) * sintheta
            for k in range(1, n_slices + 1):
                z = _round_half_up((k - 1) * self.slice_interval) - zcenter
                num_y = ycostheta_arr - z * sintheta
                ynew = np.where(num_y >= 0, num_y // BIGPOWEROF2, -((-num_y) // BIGPOWEROF2)) + ycenter - self.top
                num_z = ysintheta_arr + z * costheta
                znew_row = np.where(num_z >= 0, num_z // BIGPOWEROF2, -((-num_z) // BIGPOWEROF2)) + zcenter
                start = offsetinit + ynew * projwidth + 1
                rw = col.size
                if bool(((start >= 0) & (start + rw <= projsize)).all()):
                    offs = start[:, None] + col[None, :]
                else:
                    base = np.where((start < 0) | (start >= projsize), 0, start)
                    offs = (base[:, None] + col[None, :]) % projsize
                roi_px = self.stack.get_pixels(k)[self.top:self.bottom, self.left:self.right].astype(np.int64, copy=False)
                mask = (roi_px >= self.transparency_lower) & (roi_px <= self.transparency_upper)
                if not mask.any():
                    continue
                v_off = offs[mask]
                v_px = roi_px[mask]
                v_z = np.broadcast_to(znew_row[:, None], roi_px.shape)[mask]
                if opacity_or_nearest:
                    imp_m = v_z < self.z_buffer[v_off]
                    if imp_m.any():
                        if depth_cue_surf_lt_100 and zmaxminuszmintimes100 == 0:
                            raise ZeroDivisionError("/ by zero")
                        idx_i = np.flatnonzero(imp_m)
                        order = np.lexsort((idx_i, v_z[idx_i], v_off[idx_i]))
                        s_off = v_off[idx_i[order]]
                        first = np.empty(s_off.size, dtype=bool)
                        first[0] = True
                        first[1:] = s_off[1:] != s_off[:-1]
                        win = idx_i[order[first]]
                        w_off = v_off[win]
                        w_z = v_z[win]
                        w_px = v_px[win]
                        self.z_buffer[w_off] = w_z.astype(np.int16)
                        if depth_cue_surf_lt_100:
                            t1 = self.depth_cue_surf * w_px
                            q1 = np.where(t1 >= 0, t1 // 100, -((-t1) // 100))
                            t2 = c100_minus_depth_cue_surf * w_px * (zmax - w_z)
                            az = abs(zmaxminuszmintimes100)
                            q2 = np.abs(t2) // az
                            q2 = np.where((t2 < 0) != (zmaxminuszmintimes100 < 0), -q2, q2)
                            val_u8 = ((q1 + q2) & 0xFF).astype(np.uint8)
                        else:
                            val_u8 = (w_px & 0xFF).astype(np.uint8)
                        if opacity_and_not_nearest:
                            self.opa_array[w_off] = val_u8
                        else:
                            self.proj_array[w_off] = val_u8
                if mean_val:
                    np.add.at(self.sum_buffer, v_off, v_px)
                    np.add.at(self.count_buffer, v_off, 1)
                elif brightest_pt:
                    if depth_cue_int_lt_100:
                        cur_c = self.bright_cue_array[v_off].astype(np.int64)
                        cur_z = self.cue_z_buffer[v_off].astype(np.int64)
                        imp_m = (v_px > cur_c) | ((v_px == cur_c) & (v_z > cur_z))
                        if imp_m.any():
                            if zmaxminuszmintimes100 == 0:
                                raise ZeroDivisionError("/ by zero")
                            idx_i = np.flatnonzero(imp_m)
                            order = np.lexsort((idx_i, -v_z[idx_i], -v_px[idx_i], v_off[idx_i]))
                            s_off = v_off[idx_i[order]]
                            first = np.empty(s_off.size, dtype=bool)
                            first[0] = True
                            first[1:] = s_off[1:] != s_off[:-1]
                            win = idx_i[order[first]]
                            w_off = v_off[win]
                            w_z = v_z[win]
                            w_px = v_px[win]
                            self.bright_cue_array[w_off] = (w_px & 0xFF).astype(np.uint8)
                            self.cue_z_buffer[w_off] = w_z.astype(np.int16)
                            t1 = self.depth_cue_int * w_px
                            q1 = np.where(t1 >= 0, t1 // 100, -((-t1) // 100))
                            t2 = c100_minus_depth_cue_int * w_px * (zmax - w_z)
                            az = abs(zmaxminuszmintimes100)
                            q2 = np.abs(t2) // az
                            q2 = np.where((t2 < 0) != (zmaxminuszmintimes100 < 0), -q2, q2)
                            self.proj_array[w_off] = ((q1 + q2) & 0xFF).astype(np.uint8)
                    else:
                        np.maximum.at(self.proj_array, v_off, (v_px & 0xFF).astype(np.uint8))
            return

        for k in range(1, n_slices + 1):                             # :523
            pixels = self.stack.get_pixels(k).reshape(-1)            # :524
            z = _round_half_up((k - 1) * self.slice_interval) - zcenter           # :525
            zcostheta = z * costheta                                 # :526
            zsintheta = z * sintheta                                 # :527
            ycostheta = ycosthetainit                                # :528
            ysintheta = ysinthetainit                                # :529
            for j in range(self.top, self.bottom):                   # :530
                ycostheta += costheta                                # :531
                ysintheta += sintheta                                # :532
                ynew = _idiv(ycostheta - zsintheta, BIGPOWEROF2) + ycenter - self.top  # :533
                znew = _idiv(ysintheta + zcostheta, BIGPOWEROF2) + zcenter        # :534
                offset = offsetinit + ynew * projwidth               # :535
                line_index = j * self.image_width                    # :538
                for i in range(self.left, self.right):               # :539
                    thispixel = int(pixels[line_index + i])          # :540
                    offset += 1                                      # :541
                    if offset >= projsize or offset < 0:             # :542-543
                        offset = 0
                    if self.transparency_lower <= thispixel <= self.transparency_upper:  # :544
                        if opacity_or_nearest:                       # :545
                            if znew < self.z_buffer[offset]:         # :546
                                self.z_buffer[offset] = _short(znew)             # :547
                                if opacity_and_not_nearest:          # :548
                                    if depth_cue_surf_lt_100:        # :549-551
                                        self.opa_array[offset] = _byte(
                                            _idiv(self.depth_cue_surf * thispixel, 100)
                                            + _idiv(c100_minus_depth_cue_surf * thispixel
                                                    * (zmax - znew),
                                                    zmaxminuszmintimes100))
                                    else:                            # :552-553
                                        self.opa_array[offset] = _byte(thispixel)
                                else:                                # :554-561
                                    if depth_cue_surf_lt_100:        # :556-558
                                        self.proj_array[offset] = _byte(
                                            _idiv(self.depth_cue_surf * thispixel, 100)
                                            + _idiv(c100_minus_depth_cue_surf * thispixel
                                                    * (zmax - znew),
                                                    zmaxminuszmintimes100))
                                    else:                            # :559-560
                                        self.proj_array[offset] = _byte(thispixel)
                        if mean_val:                                 # :564-568
                            self.sum_buffer[offset] += thispixel
                            self.count_buffer[offset] = _short(self.count_buffer[offset] + 1)
                        elif brightest_pt:                           # :570
                            if depth_cue_int_lt_100:                 # :571
                                cued = int(self.bright_cue_array[offset])
                                if thispixel > cued or (thispixel == cued
                                                        and znew > self.cue_z_buffer[offset]):
                                    # `:572` — `(a>b) || (a==b) && (c)`, and `&&` binds
                                    # tighter, so the equal-brightness arm is the one the
                                    # z test guards. The same statement is `:666` and `:767`.
                                    self.bright_cue_array[offset] = _byte(thispixel)  # :573
                                    self.cue_z_buffer[offset] = _short(znew)          # :574
                                    self.proj_array[offset] = _byte(                  # :575-576
                                        _idiv(self.depth_cue_int * thispixel, 100)
                                        + _idiv(c100_minus_depth_cue_int * thispixel
                                                * (zmax - znew), zmaxminuszmintimes100))
                            else:                                    # :578-581
                                if thispixel > int(self.proj_array[offset]):
                                    self.proj_array[offset] = _byte(thispixel)

    def do_one_projection_y(self, n_slices, xcenter, zcenter, projwidth, projheight,
                            costheta, sintheta):
        """doOneProjectionY, Projector.java:591-681 — the default axis, and the tidy one.

        Three differences from X and each is a decision rather than a transcription of the
        same idea in another variable:

        * **`offsetinit` is recomputed per slice and stepped per row** (`:626`, `:630`), so
          the row cursor restarts at every k; X computes it once outside the slice loop.
        * **`xnew`/`znew` are computed inside the transparency test** (`:637-639`), so a
          transparent voxel costs two multiplications less and, more to the point, cannot
          move `offset` — where X's `offset++` is outside the test.
        * **the z range is `projwidth/2`** (`:608-609`) and X's is `projheight/2`, which is
          the axis the rotation actually sweeps in each case.

        `:635-636`'s comment says *"rotate about x-axis"* in the y-axis method; it is a
        copy-paste in ij1 and changes nothing.
        """
        projsize = projwidth * projheight                            # :605
        zmax = zcenter + _idiv(projwidth, 2)                         # :608
        zmin = zcenter - _idiv(projwidth, 2)                         # :609
        zmaxminuszmintimes100 = 100 * (zmax - zmin)                  # :610
        c100_minus_depth_cue_int = 100 - self.depth_cue_int          # :611
        c100_minus_depth_cue_surf = 100 - self.depth_cue_surf        # :612
        depth_cue_int_lt_100 = self.depth_cue_int < 100              # :613
        depth_cue_surf_lt_100 = self.depth_cue_surf < 100            # :614
        opacity_or_nearest = (self.projection_method == NEAREST_POINT
                              or self.opacity > 0)                   # :615
        opacity_and_not_nearest = (self.opacity > 0
                                   and self.projection_method != NEAREST_POINT)   # :616
        mean_val = self.projection_method == MEAN_VALUE              # :617
        brightest_pt = self.projection_method == BRIGHTEST_POINT     # :618
        xcosthetainit = (self.left - xcenter - 1) * costheta         # :619
        xsinthetainit = (self.left - xcenter - 1) * sintheta         # :620
        if (_idiv is _ORIG_IDIV and _byte is _ORIG_BYTE and _short is _ORIG_SHORT
                and self.bottom > self.top and self.right > self.left and projsize > 0):
            is_ = np.arange(self.left, self.right, dtype=np.int64)
            xcostheta_arr = (is_ - xcenter) * costheta
            xsintheta_arr = (is_ - xcenter) * sintheta
            off_base = (_idiv(projheight - self.bottom + self.top, 2) * projwidth
                        + _idiv(projwidth - self.right + self.left, 2))
            row_offs = off_base + np.arange(self.bottom - self.top, dtype=np.int64) * projwidth
            for k in range(1, n_slices + 1):
                z = _round_half_up((k - 1) * self.slice_interval) - zcenter
                num_x = xcostheta_arr + z * sintheta
                xnew = np.where(num_x >= 0, num_x // BIGPOWEROF2, -((-num_x) // BIGPOWEROF2)) + xcenter - self.left
                num_z = z * costheta - xsintheta_arr
                znew_col = np.where(num_z >= 0, num_z // BIGPOWEROF2, -((-num_z) // BIGPOWEROF2)) + zcenter
                raw_off = row_offs[:, None] + xnew[None, :]
                offs = np.where((raw_off < 0) | (raw_off >= projsize), 0, raw_off)
                roi_px = self.stack.get_pixels(k)[self.top:self.bottom, self.left:self.right].astype(np.int64, copy=False)
                mask = (roi_px >= self.transparency_lower) & (roi_px <= self.transparency_upper)
                if not mask.any():
                    continue
                v_off = offs[mask]
                v_px = roi_px[mask]
                v_z = np.broadcast_to(znew_col[None, :], roi_px.shape)[mask]
                if opacity_or_nearest:
                    imp_m = v_z < self.z_buffer[v_off]
                    if imp_m.any():
                        if depth_cue_surf_lt_100 and zmaxminuszmintimes100 == 0:
                            raise ZeroDivisionError("/ by zero")
                        idx_i = np.flatnonzero(imp_m)
                        order = np.lexsort((idx_i, v_z[idx_i], v_off[idx_i]))
                        s_off = v_off[idx_i[order]]
                        first = np.empty(s_off.size, dtype=bool)
                        first[0] = True
                        first[1:] = s_off[1:] != s_off[:-1]
                        win = idx_i[order[first]]
                        w_off = v_off[win]
                        w_z = v_z[win]
                        w_px = v_px[win]
                        self.z_buffer[w_off] = w_z.astype(np.int16)
                        if depth_cue_surf_lt_100:
                            t1 = self.depth_cue_surf * w_px
                            q1 = np.where(t1 >= 0, t1 // 100, -((-t1) // 100))
                            t2 = c100_minus_depth_cue_surf * w_px * (zmax - w_z)
                            az = abs(zmaxminuszmintimes100)
                            q2 = np.abs(t2) // az
                            q2 = np.where((t2 < 0) != (zmaxminuszmintimes100 < 0), -q2, q2)
                            val_u8 = ((q1 + q2) & 0xFF).astype(np.uint8)
                        else:
                            val_u8 = (w_px & 0xFF).astype(np.uint8)
                        if opacity_and_not_nearest:
                            self.opa_array[w_off] = val_u8
                        else:
                            self.proj_array[w_off] = val_u8
                if mean_val:
                    np.add.at(self.sum_buffer, v_off, v_px)
                    np.add.at(self.count_buffer, v_off, 1)
                elif brightest_pt:
                    if depth_cue_int_lt_100:
                        cur_c = self.bright_cue_array[v_off].astype(np.int64)
                        cur_z = self.cue_z_buffer[v_off].astype(np.int64)
                        imp_m = (v_px > cur_c) | ((v_px == cur_c) & (v_z > cur_z))
                        if imp_m.any():
                            if zmaxminuszmintimes100 == 0:
                                raise ZeroDivisionError("/ by zero")
                            idx_i = np.flatnonzero(imp_m)
                            order = np.lexsort((idx_i, -v_z[idx_i], -v_px[idx_i], v_off[idx_i]))
                            s_off = v_off[idx_i[order]]
                            first = np.empty(s_off.size, dtype=bool)
                            first[0] = True
                            first[1:] = s_off[1:] != s_off[:-1]
                            win = idx_i[order[first]]
                            w_off = v_off[win]
                            w_z = v_z[win]
                            w_px = v_px[win]
                            self.bright_cue_array[w_off] = (w_px & 0xFF).astype(np.uint8)
                            self.cue_z_buffer[w_off] = w_z.astype(np.int16)
                            t1 = self.depth_cue_int * w_px
                            q1 = np.where(t1 >= 0, t1 // 100, -((-t1) // 100))
                            t2 = c100_minus_depth_cue_int * w_px * (zmax - w_z)
                            az = abs(zmaxminuszmintimes100)
                            q2 = np.abs(t2) // az
                            q2 = np.where((t2 < 0) != (zmaxminuszmintimes100 < 0), -q2, q2)
                            self.proj_array[w_off] = ((q1 + q2) & 0xFF).astype(np.uint8)
                    else:
                        np.maximum.at(self.proj_array, v_off, (v_px & 0xFF).astype(np.uint8))
            return
        for k in range(1, n_slices + 1):                             # :621
            pixels = self.stack.get_pixels(k).reshape(-1)            # :622
            z = _round_half_up((k - 1) * self.slice_interval) - zcenter           # :623
            zcostheta = z * costheta                                 # :624
            zsintheta = z * sintheta                                 # :625
            offsetinit = (_idiv(projheight - self.bottom + self.top, 2) * projwidth
                          + _idiv(projwidth - self.right + self.left, 2) - projwidth)  # :626
            for j in range(self.top, self.bottom):                   # :627
                xcostheta = xcosthetainit                            # :628
                xsintheta = xsinthetainit                            # :629
                offsetinit += projwidth                              # :630
                line_offset = j * self.image_width                   # :631
                for i in range(self.left, self.right):               # :633
                    thispixel = int(pixels[line_offset + i])         # :634
                    xcostheta += costheta                            # :635
                    xsintheta += sintheta                            # :636
                    if self.transparency_lower <= thispixel <= self.transparency_upper:  # :637
                        xnew = (_idiv(xcostheta + zsintheta, BIGPOWEROF2)
                                + xcenter - self.left)               # :638
                        znew = _idiv(zcostheta - xsintheta, BIGPOWEROF2) + zcenter     # :639
                        offset = offsetinit + xnew                   # :640
                        if offset >= projsize or offset < 0:         # :641-642
                            offset = 0
                        if opacity_or_nearest:                       # :643
                            if znew < self.z_buffer[offset]:         # :644
                                self.z_buffer[offset] = _short(znew)             # :645
                                if opacity_and_not_nearest:          # :646
                                    if depth_cue_surf_lt_100:        # :647-649
                                        self.opa_array[offset] = _byte(
                                            _idiv(self.depth_cue_surf * thispixel, 100)
                                            + _idiv(c100_minus_depth_cue_surf * thispixel
                                                    * (zmax - znew),
                                                    zmaxminuszmintimes100))
                                    else:                            # :650-651
                                        self.opa_array[offset] = _byte(thispixel)
                                else:                                # :652-658
                                    if depth_cue_surf_lt_100:        # :653-655
                                        self.proj_array[offset] = _byte(
                                            _idiv(self.depth_cue_surf * thispixel, 100)
                                            + _idiv(c100_minus_depth_cue_surf * thispixel
                                                    * (zmax - znew),
                                                    zmaxminuszmintimes100))
                                    else:                            # :656-657
                                        self.proj_array[offset] = _byte(thispixel)
                        if mean_val:                                 # :661-663
                            self.sum_buffer[offset] += thispixel
                            self.count_buffer[offset] = _short(self.count_buffer[offset] + 1)
                        elif brightest_pt:                           # :664
                            if depth_cue_int_lt_100:                 # :665
                                cued = int(self.bright_cue_array[offset])
                                if thispixel > cued or (thispixel == cued
                                                        and znew > self.cue_z_buffer[offset]):
                                    self.bright_cue_array[offset] = _byte(thispixel)  # :667
                                    self.cue_z_buffer[offset] = _short(znew)          # :668
                                    self.proj_array[offset] = _byte(                  # :669-670
                                        _idiv(self.depth_cue_int * thispixel, 100)
                                        + _idiv(c100_minus_depth_cue_int * thispixel
                                                * (zmax - znew), zmaxminuszmintimes100))
                            else:                                    # :672-674
                                if thispixel > int(self.proj_array[offset]):
                                    self.proj_array[offset] = _byte(thispixel)

    def do_one_projection_z(self, n_slices, xcenter, ycenter, zcenter, projwidth, projheight,
                            costheta, sintheta):
        """doOneProjectionZ, Projector.java:685-783 — and **its z range can be a point**.

            zmax = (int)((nSlices-1)*sliceInterval+0.5) - zcenter;   // :704
            zmin = -zcenter;                                         // :705

        The two lines above them are commented out in ij1 — they were `zcenter ±
        projwidth/2`, which is what X and Y still use — and what replaced them is the
        **volume's own depth**, which is correct for a rotation in the image plane and is
        zero for a one-slice volume. `zmaxminuszmintimes100` is then 0 and `:770`'s divide
        throws `ArithmeticException` on the first pixel inside the transparency bounds. The
        same image projects fine about X and about Y — **unless the selection is one pixel
        tall**, which collapses the X arm's range for a different reason; `_even_width` has
        that half.

        The other thing this arm has alone is that the depth it tests against the z buffer is
        `z` and not `znew` (`:745`, `:767`) — a rotation about z does not change a voxel's
        depth, so the near-point test is the slice index and the rotation only moves x and y.
        """
        projsize = projwidth * projheight                            # :699
        zmax, zmin = _z_extent(n_slices, self.slice_interval, zcenter)            # :704-705
        zmaxminuszmintimes100 = 100 * (zmax - zmin)                  # :707
        c100_minus_depth_cue_int = 100 - self.depth_cue_int          # :708
        c100_minus_depth_cue_surf = 100 - self.depth_cue_surf        # :709
        depth_cue_int_lt_100 = self.depth_cue_int < 100              # :710
        depth_cue_surf_lt_100 = self.depth_cue_surf < 100            # :711
        opacity_or_nearest = (self.projection_method == NEAREST_POINT
                              or self.opacity > 0)                   # :712
        opacity_and_not_nearest = (self.opacity > 0
                                   and self.projection_method != NEAREST_POINT)   # :713
        mean_val = self.projection_method == MEAN_VALUE              # :714
        brightest_pt = self.projection_method == BRIGHTEST_POINT     # :715
        xcosthetainit = (self.left - xcenter - 1) * costheta         # :716
        xsinthetainit = (self.left - xcenter - 1) * sintheta         # :717
        ycosthetainit = (self.top - ycenter - 1) * costheta          # :718
        ysinthetainit = (self.top - ycenter - 1) * sintheta          # :719
        offsetinit = (_idiv(projheight - self.bottom + self.top, 2) * projwidth
                      + _idiv(projwidth - self.right + self.left, 2) - 1)         # :720
        if (_idiv is _ORIG_IDIV and _byte is _ORIG_BYTE and _short is _ORIG_SHORT
                and self.bottom > self.top and self.right > self.left and projsize > 0):
            is_ = np.arange(self.left, self.right, dtype=np.int64)
            js = np.arange(self.top, self.bottom, dtype=np.int64)
            num_x = (is_ - xcenter)[None, :] * costheta - (js - ycenter)[:, None] * sintheta
            xnew = np.where(num_x >= 0, num_x // BIGPOWEROF2, -((-num_x) // BIGPOWEROF2)) + xcenter - self.left
            num_y = (is_ - xcenter)[None, :] * sintheta + (js - ycenter)[:, None] * costheta
            ynew = np.where(num_y >= 0, num_y // BIGPOWEROF2, -((-num_y) // BIGPOWEROF2)) + ycenter - self.top
            raw_off = offsetinit + ynew * projwidth + xnew
            offs = np.where((raw_off < 0) | (raw_off >= projsize), 0, raw_off)
            for k in range(1, n_slices + 1):
                z = _round_half_up((k - 1) * self.slice_interval) - zcenter
                roi_px = self.stack.get_pixels(k)[self.top:self.bottom, self.left:self.right].astype(np.int64, copy=False)
                mask = (roi_px >= self.transparency_lower) & (roi_px <= self.transparency_upper)
                if not mask.any():
                    continue
                v_off = offs[mask]
                v_px = roi_px[mask]
                if opacity_or_nearest:
                    imp_m = z < self.z_buffer[v_off]
                    if imp_m.any():
                        if depth_cue_surf_lt_100 and zmaxminuszmintimes100 == 0:
                            raise ZeroDivisionError("/ by zero")
                        idx_i = np.flatnonzero(imp_m)
                        order = np.lexsort((idx_i, v_off[idx_i]))
                        s_off = v_off[idx_i[order]]
                        first = np.empty(s_off.size, dtype=bool)
                        first[0] = True
                        first[1:] = s_off[1:] != s_off[:-1]
                        win = idx_i[order[first]]
                        w_off = v_off[win]
                        w_px = v_px[win]
                        self.z_buffer[w_off] = _short(z)
                        if depth_cue_surf_lt_100:
                            t1 = self.depth_cue_surf * w_px
                            q1 = np.where(t1 >= 0, t1 // 100, -((-t1) // 100))
                            t2 = c100_minus_depth_cue_surf * w_px * (zmax - z)
                            az = abs(zmaxminuszmintimes100)
                            q2 = np.abs(t2) // az
                            q2 = np.where((t2 < 0) != (zmaxminuszmintimes100 < 0), -q2, q2)
                            val_u8 = ((q1 + q2) & 0xFF).astype(np.uint8)
                        else:
                            val_u8 = (w_px & 0xFF).astype(np.uint8)
                        if opacity_and_not_nearest:
                            self.opa_array[w_off] = val_u8
                        else:
                            self.proj_array[w_off] = val_u8
                if mean_val:
                    np.add.at(self.sum_buffer, v_off, v_px)
                    np.add.at(self.count_buffer, v_off, 1)
                elif brightest_pt:
                    if depth_cue_int_lt_100:
                        cur_c = self.bright_cue_array[v_off].astype(np.int64)
                        cur_z = self.cue_z_buffer[v_off].astype(np.int64)
                        imp_m = (v_px > cur_c) | ((v_px == cur_c) & (z > cur_z))
                        if imp_m.any():
                            if zmaxminuszmintimes100 == 0:
                                raise ZeroDivisionError("/ by zero")
                            idx_i = np.flatnonzero(imp_m)
                            order = np.lexsort((idx_i, -v_px[idx_i], v_off[idx_i]))
                            s_off = v_off[idx_i[order]]
                            first = np.empty(s_off.size, dtype=bool)
                            first[0] = True
                            first[1:] = s_off[1:] != s_off[:-1]
                            win = idx_i[order[first]]
                            w_off = v_off[win]
                            w_px = v_px[win]
                            self.bright_cue_array[w_off] = (w_px & 0xFF).astype(np.uint8)
                            self.cue_z_buffer[w_off] = _short(z)
                            t1 = self.depth_cue_int * w_px
                            q1 = np.where(t1 >= 0, t1 // 100, -((-t1) // 100))
                            t2 = c100_minus_depth_cue_int * w_px * (zmax - z)
                            az = abs(zmaxminuszmintimes100)
                            q2 = np.abs(t2) // az
                            q2 = np.where((t2 < 0) != (zmaxminuszmintimes100 < 0), -q2, q2)
                            self.proj_array[w_off] = ((q1 + q2) & 0xFF).astype(np.uint8)
                    else:
                        np.maximum.at(self.proj_array, v_off, (v_px & 0xFF).astype(np.uint8))
            return
        for k in range(1, n_slices + 1):                             # :721
            pixels = self.stack.get_pixels(k).reshape(-1)            # :722
            z = _round_half_up((k - 1) * self.slice_interval) - zcenter           # :723
            ycostheta = ycosthetainit                                # :724
            ysintheta = ysinthetainit                                # :725
            for j in range(self.top, self.bottom):                   # :726
                ycostheta += costheta                                # :727
                ysintheta += sintheta                                # :728
                xcostheta = xcosthetainit                            # :729
                xsintheta = xsinthetainit                            # :730
                line_index = j * self.image_width                    # :732
                for i in range(self.left, self.right):               # :734
                    thispixel = int(pixels[line_index + i])          # :735
                    xcostheta += costheta                            # :736
                    xsintheta += sintheta                            # :737
                    if self.transparency_lower <= thispixel <= self.transparency_upper:  # :738
                        xnew = (_idiv(xcostheta - ysintheta, BIGPOWEROF2)
                                + xcenter - self.left)               # :739
                        ynew = (_idiv(xsintheta + ycostheta, BIGPOWEROF2)
                                + ycenter - self.top)                # :740
                        offset = offsetinit + ynew * projwidth + xnew            # :741
                        if offset >= projsize or offset < 0:         # :742-743
                            offset = 0
                        if opacity_or_nearest:                       # :744
                            if z < self.z_buffer[offset]:            # :745
                                self.z_buffer[offset] = _short(z)    # :746
                                if opacity_and_not_nearest:          # :747
                                    if depth_cue_surf_lt_100:        # :748-749
                                        self.opa_array[offset] = _byte(
                                            _idiv(self.depth_cue_surf * thispixel, 100)
                                            + _idiv(c100_minus_depth_cue_surf * thispixel
                                                    * (zmax - z), zmaxminuszmintimes100))
                                    else:                            # :750-751
                                        self.opa_array[offset] = _byte(thispixel)
                                else:                                # :752-759
                                    if depth_cue_surf_lt_100:        # :753-756
                                        self.proj_array[offset] = _byte(
                                            _idiv(self.depth_cue_surf * thispixel, 100)
                                            + _idiv(c100_minus_depth_cue_surf * thispixel
                                                    * (zmax - z), zmaxminuszmintimes100))
                                    else:                            # :757-758
                                        self.proj_array[offset] = _byte(thispixel)
                        if mean_val:                                 # :762-764
                            self.sum_buffer[offset] += thispixel
                            self.count_buffer[offset] = _short(self.count_buffer[offset] + 1)
                        elif brightest_pt:                           # :765
                            if depth_cue_int_lt_100:                 # :766
                                cued = int(self.bright_cue_array[offset])
                                if thispixel > cued or (thispixel == cued
                                                        and z > self.cue_z_buffer[offset]):
                                    self.bright_cue_array[offset] = _byte(thispixel)  # :768
                                    self.cue_z_buffer[offset] = _short(z)             # :769
                                    self.proj_array[offset] = _byte(                  # :770
                                        _idiv(self.depth_cue_int * thispixel, 100)
                                        + _idiv(c100_minus_depth_cue_int * thispixel
                                                * (zmax - z), zmaxminuszmintimes100))
                            else:                                    # :772-775
                                if thispixel > int(self.proj_array[offset]):
                                    self.proj_array[offset] = _byte(thispixel)

    # ------------------------------------------------------------------ the z rescale
    def z_scale(self, imp, show_progress):
        """zScale, Projector.java:785-834 — **it resamples through an xz plane, one row at a
        time**.

        The loop is per source **row**: it gathers that row from every slice into a
        `width2 x depth1` processor, resizes that to `width2 x depth2` with interpolation on,
        and writes the resized columns back into the output stack. So the interpolation is
        one-dimensional along z and the x axis is only cropped, never resampled — `getByteRow`
        reads `width2` pixels starting at `r.x` out of a `width1`-wide line and does no
        arithmetic.

        **`:786-787` converts the caller's image in place** via `IJ.run(imp, "8-bit", "")`
        before rescaling.

        `:801`'s `NewImage.createImage` is `FILL_BLACK`, so a `depth2` that overshoots leaves
        black planes rather than repeating the last one, and `:802`'s `depth2!=imp2
        .getStackSize()` is the only failure this method reports.

        `:832`'s `ip2.setColorModel(cm)` puts the **source's** palette on the first plane of
        the result and not on the stack, so slice 1 of a rescaled inverted-LUT stack carries
        the LUT and slices 2..n do not.
        """
        if imp.bit_depth() in (16, 32):                              # :786
            IJ.run(imp, "8-bit", "")                                 # :787
        IJ.show_status("Z Scaling...")                               # :788
        stack1 = image_stack.stack_of(imp)                           # :789
        depth1 = stack1.size()                                       # :790
        title = imp.title                                            # :792
        ip = imp.processor()                                         # :793
        cm = ip.palette                                              # :794
        width1 = imp.width                                           # :795
        r = _processor_roi(imp)                                      # :797
        width2 = r[2]                                                # :798
        height2 = r[3]                                               # :799
        depth2 = _round_half_up(stack1.size() * self.slice_interval)  # :800
        imp2 = new_image.create_image(title, width2, height2, depth2,             # :801
                                      24 if self.is_rgb else 8, new_image.FILL_BLACK)
        if imp2 is None or depth2 != imp2.stack_size():              # :802
            return None
        stack2 = image_stack.stack_of(imp2)                          # :803
        xz_plane1 = image_processor.Plane(                           # :804
            np.zeros((depth1, width2), dtype=ip.pixels.dtype), ip.image_type)
        # `:805`'s `setInterpolate(true)` is the processor's own flag, which `resize` reads;
        # `image_processor.resize` takes the method as an argument instead, so the flag is the
        # `BILINEAR` below (`ImageProcessor.java:1466-1470` is what `setInterpolate(true)`
        # selects for a non-RGB processor).
        line = [0] * width2                                          # :807
        for y in range(height2):                                     # :808
            for z in range(depth1):                                  # :809
                if self.is_rgb:                                      # :810-811
                    _get_rgb_row(stack1, r[0], r[1] + y, z, width1, width2, line)
                else:                                                # :812-813
                    _get_byte_row(stack1, r[0], r[1] + y, z, width1, width2, line)
                _put_row(xz_plane1, 0, z, line, width2)              # :814
            xz_plane2 = image_processor.resize(xz_plane1, width2, depth2,         # :818
                                               method=image_processor.BILINEAR)
            for z in range(depth2):                                  # :819
                _get_row(xz_plane2, 0, z, line, width2)              # :820
                if self.is_rgb:                                      # :821-822
                    _put_rgb_row(stack2, y, z, width2, line)
                else:                                                # :823-824
                    _put_byte_row(stack2, y, z, width2, line)
            if show_progress:                                        # :826-827
                IJ.show_progress_index(y, height2 - 1)
        # `:831-832` — `ip2.setColorModel(cm)` on `imp2`'s **current** processor, which in
        # ij1 is the live `ip` field and here is ADR 0007's per-image LUT. It is a store
        # nothing downstream reads: `run:91` rebinds `imp` to this result and the only palette
        # the output image gets is `allocateArrays:463`'s, taken off `this.imp` — the image
        # before the rescale. So the LUT a rescaled stack carries is written and then ignored,
        # on every path that reaches here.
        if cm is not None:
            imp2.color_model = image_plus.Lut(cm)                    # :832
        return imp2                                                  # :833

    def show_progress(self, percent):
        """showProgress, Projector.java:836-839 — `PROGRESS_DIVERGENCE`'s one statement."""
        if self.show_micro_progress and not self.done:               # :837
            IJ.show_progress(self.progress_base + percent * self.progress_scale)   # :838


#: `ZProjector.lutMessage`, the string `run:72` would have shown — quoted here rather than
#: imported because `z_projector` holds the text and this is the only reader outside it that
#: cannot reach it (the arm is `!IJ.isMacro()`).
_LUT_MESSAGE = ("The values of this image are inverted\nbecause of an inverting LUT. "
                "Use\nImage>Lookup Tables>Invert LUT to\nrestore the original values.")


def _processor_roi(imp) -> tuple[int, int, int, int]:
    """The rectangle `ip.getRoi()` answers, as `(x, y, w, h)` — a **getter's side effect**.

    ij1 does not compute one either: `ImagePlus.getProcessor()` installs the image's
    selection on the processor two lines before the caller asks for it
    (`ImagePlus.java:975-979`), and PyFiji's `Plane` has no ROI field
    (`image_plus.processor`'s *NOT TRANSCRIBED*). So the rule is reproduced where it is
    read, which is `duplicator._processor_roi`'s arrangement.

    **A non-area selection is the whole image**, because the `else` arm is `ip.resetRoi()`:
    a `Line` across a stack projects every pixel of it and not the line's bounding box.
    `doProjections:304-311` then takes `left`/`top`/`right`/`bottom` off whatever this
    answered, so the difference is the whole volume against a strip of it.
    """
    if imp.roi is None or not imp.roi.is_area():
        return (0, 0, imp.width, imp.height)
    return imp.roi.bounds_rect()


def _write_use_inverting_lut(value: bool) -> None:
    """`Prefs.useInvertingLut = value`, Projector.java:233 and :260.

    ij1 writes a `public static boolean` and PyFiji's packed `prefs.OPTIONS` word **is** the
    store, so bit 11 is set and cleared here — `slicer._write_avoid_reslice_interpolation`'s
    arrangement, for the preference this class brackets its RGB arm in.
    """
    mask = prefs.USE_INVERTING_LUT_BIT.mask
    word = prefs.get(prefs.OPTIONS)
    prefs.set(prefs.OPTIONS, (word | mask) if value else (word & ~mask))


def _get_byte_row(stack, x, y, z, width1, width2, line) -> None:
    """getByteRow, Projector.java:841-846 — `width2` pixels from a `width1`-wide line.

    **`j` is not bounds-checked**: `x + y*width1` plus `width2` can run past the end of a row
    and into the next, which is what a selection whose right edge is the image's does not do
    and one narrower than the image does at every row but the last. Java would throw only at
    the end of the whole array, so the overrun is silent.
    """
    pixels = stack.get_pixels(z + 1).reshape(-1)                     # :842
    j = x + y * width1                                               # :843
    line[:width2] = (pixels[j:j + width2].astype(np.int64) & 255).tolist()


def _put_byte_row(stack, y, z, width, line) -> None:
    """putByteRow, Projector.java:848-853 — into slice `z+1` at row `y`."""
    pixels = stack.get_pixels(z + 1).reshape(-1)                     # :849
    j = y * width                                                    # :850
    if _byte is _ORIG_BYTE:
        pixels[j:j + width] = (np.asarray(line[:width], dtype=np.int64) & 0xFF).astype(np.uint8)
    else:
        for i in range(width):                                       # :851-852
            pixels[j] = _byte(line[i])
            j += 1


def _get_rgb_row(stack, x, y, z, width1, width2, line) -> None:
    """getRGBRow, Projector.java:855-860 — the packed `int`, alpha and all."""
    pixels = stack.get_pixels(z + 1).reshape(-1)                     # :856
    j = x + y * width1                                               # :857
    line[:width2] = pixels[j:j + width2].astype(np.int64).tolist()


def _put_rgb_row(stack, y, z, width, line) -> None:
    """putRGBRow, Projector.java:862-867."""
    pixels = stack.get_pixels(z + 1).reshape(-1)                     # :863
    j = y * width                                                    # :864
    pixels[j:j + width] = (np.asarray(line[:width], dtype=np.int64) & 0xFFFFFFFF).astype(np.uint32)


def _put_row(plane, x, y, line, width) -> None:
    """`ImageProcessor.putRow(int,int,int[],int)`, ImageProcessor.java:1173-1176.

        for (int i=0; i<length; i++)
            putPixel(x++, y, data[i]);

    **A `putPixel` loop**, so it is bounds-guarded and type-narrowing per pixel:
    `ByteProcessor.putPixel` is `(byte)value` inside the image and nothing outside it
    (`ByteProcessor.java:288-291`), and `ColorProcessor`'s is a plain store with the same guard
    and no alpha mask (`ColorProcessor.java:378-381`). Every call `zScale` makes is in bounds
    and every value it passes is already 8-bit or an already-packed `int`, so the loop below is
    the guarded one with its guard never taken.

    Here rather than in `image_processor` because `zScale` is the only caller in this tree and
    the method is two statements; a public door with one reader is a door this port has been
    asked not to add (ADR 0012).
    """
    plane.pixels[y, x:x + width] = np.asarray(line[:width], dtype=plane.pixels.dtype)


def _get_row(plane, x, y, line, width) -> None:
    """`ImageProcessor.getRow(int,int,int[],int)`, ImageProcessor.java:1142-1145.

        for (int i=0; i<length; i++)
            data[i] = getPixel(x++, y);

    The `putRow` above, read — `getPixel` returns 0 outside the image and the unsigned byte or
    the packed `int` inside it, and `zScale` never asks outside.
    """
    line[:width] = plane.pixels[y, x:x + width].astype(np.int64).tolist()


#: `IJ_Props.txt`'s `stacks13`, whose value is a bare class name with nothing in parentheses —
#: so the argument is `""` and `run("")` is the live path. Nothing in this class reads `arg`:
#: `:68`'s parameter is never mentioned again.
MENU_ROWS = {"3D Project...": ""}                                    # stacks13
MENU_COMMAND = Projector
