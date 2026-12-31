"""TRANSCRIPTION — ij/plugin/Slicer.java, the whole class and the row it finishes.

764 lines, one row, and **the statement that decides what a click produces is an
unparenthesised mix of `&&` and `||`.** For
[#386](https://github.com/aseeber/PyFiji/issues/386); findings in
`docs/wayfinder/reslice-rows.md`.

    Image ▸ Stacks ▸ Reslice [/]...    ij.plugin.Slicer    IJ_Props.txt stacks10

`getSlice:481` is

    boolean ortho = (int)x1==x1&&(int)y1==y1&&x1==x2||y1==y2;

and Java binds `&&` tighter than `||`, so it reads `((int)x1==x1 && (int)y1==y1 && x1==x2)
|| (y1==y2)`. Every *Top* and *Bottom* reslice has `y1==y2` on every output slice —
`resliceRectOrLine:446` steps `y1` and `y2` by the same `yInc` — so the whole family takes
`getOrthoLine`, which casts both coordinates to `int` and gathers stored pixels. Every
*Left* and *Right* one has `x1==x2` instead and therefore needs the first two conjuncts, so
the moment `outputZSpacing` is not an integer the coordinate goes fractional and the arm
flips to `getLine`, which interpolates. **The same output spacing is therefore nearest
neighbour from the top and bilinear from the left**, and the reference measures both.

WHAT THIS MODULE DOES NOT HAVE, AND NONE OF IT IS ON THE CLICK
=============================================================
Two items, and the class reaches both only through a *human* dialog:

    LISTENER_ABSENT     showDialog:305-311, the AWT TextListener and ItemListener that
                        recompute the *Output size* label as somebody types
    MEMORY_DIVERGENCE   getAvailableMemory:757-763, which is a JVM heap in ij1 and a
                        machine's physical memory here

`showDialog` attaches the listeners under `if (!macroRunning)`, so a click through
`IJ.run` — which is every cell of `docs/wayfinder/reslice-reference.tsv` and every cell
of `command-effects.tsv:185` — reaches neither. The second is not an absence at all but
a **declared divergence**: the number it produces goes into a `GenericDialog` message
string and nothing reads it back.

`drawLine:664-672` is transcribed onto the canvas/overlay seam (`draw_line`).

AND A FOURTH, WHICH IS NOT THIS MODULE'S AND STOPS THE HUMAN CLICK FIRST
=======================================================================
`:297-303` adds a **two-column message at a left inset of 32** above two one-column widgets,
and that is the shape `generic_dialog.GenericDialog.layout` refuses by name: *"GridBagLayout's
column-growth pass is not transcribed because no measured ij1 dialog reaches it"*. This dialog
reaches it. So the interactive arm of this row stops in the layout, one statement **above**
`:314`'s `showDialog()` and well above `drawLine` — a person clicking *Reslice* in PyFiji
today is answered by that sentence, and `PREVIEW_ABSENT` is behind it.

`tests/test_slicer.py::test_the_click_arm_of_the_dialog_stops_in_generic_dialogs_layout`
measures it over three font measurers including one that returns zero for every string, so
the claim is about the dialog's shape rather than about this machine's metrics.

`getOutputStackSize:738-739` IS A DEAD STORE AND ij1 SHIPS IT
============================================================
    if (roi!=null) {
        Rectangle r = roi.getBounds();
        width = r.width;
        width = r.height;                                              // :739
    }

`height` is never assigned, so the estimate multiplies the selection's **height by the
image's height** and calls it an area. Transcribed, because it is reached on every click —
`showDialog:303` bakes its answer into the *Output size:* message — and because the only
thing downstream of it is a string. A port that quietly wrote `height = r.height` would be
the first place in this tree where PyFiji is right and ij1 is wrong without saying so.

WHAT IS TRANSCRIBED AND NOT REACHABLE FROM THIS ROW
===================================================
`resliceHyperstack`/`resliceTimeLapseHyperstack` (`:174-259`) and `getIrregularProfile`
(`:535-574`) are here in full and no cell of `command-effects.tsv` drives either — the
sweep's two specimens are plain z-stacks with a rectangular selection. The reference does
drive them, which is what turns them from transcription into measurement.

`makePolygon:710-730` is transcribed and **cannot** be reached: its one caller is
`updateSize:685-696`, which is the text listener above.
"""
from __future__ import annotations

import math

import numpy as np

from pyfiji.ij1 import (
    generic_dialog,
    ij as ij_module,
    image_plus,
    image_processor,
    image_stack,
    macro,
    new_image,
    prefs,
    results_table,
    roi as roi_module,
)
from pyfiji.ij1.float_processor import java_float, java_int, java_int_div
from pyfiji.ij1.ij import IJ

#: `showDialog:305-311` — `addTextListener` on each numeric field and `addItemListener` on
#: the third checkbox, both under `if (!macroRunning)`.
#:
#: The listeners are what make the dialog's *Output size:* label follow the typing, and for
#: a **line** selection `updateSize` also calls `makePolygon`, which replaces the source's
#: selection with a four-cornered `FREEROI` preview of the slab about to be cut. So the
#: absence is not only a label: an interactive Reslice of a line changes the selection under
#: the pointer before the user presses OK, and a scripted one never does.
LISTENER_ABSENT = ("java.awt.TextField.addTextListener and Checkbox.addItemListener, which "
                   "Slicer.showDialog:306-311 attaches to GenericDialog's own widgets so "
                   "that textValueChanged:674 and itemStateChanged:678 can rewrite the "
                   "Output size label -- PyFiji's generic_dialog builds Cells and has no "
                   "java.awt event source to register on, and both sites are inside "
                   "if (!macroRunning)")

#: `getAvailableMemory:757-763` — **a divergence and not an absence**, which is why it is a
#: sentence here rather than a raise.
#:
#: `IJ.maxMemory()` is the JVM's `-Xmx` in ij1 and `ij.max_memory()` is this machine's
#: physical memory in PyFiji, so the *"(nnnMB free)"* half of the *Output size:* message is
#: a different number on the two sides. Nothing reads it back: the string is handed to
#: `gd.addMessage` at `:288` and the macro arm of `GenericDialog.showDialog` never draws it.
#: `reslice-env.tsv` records ij1's answer so that the claim has a measured side.
MEMORY_DIVERGENCE = ("IJ.maxMemory, which is Runtime.getRuntime().maxMemory() in ij1 and "
                     "this machine's installed memory in ij1/ij.py -- so getSize:700's "
                     "'(nnnMB free)' suffix differs, inside a GenericDialog message no "
                     "macro-driven click ever shows")

#: `:19` — `private static final String[] starts`, and the *Start at:* choice's items.
STARTS = ("Top", "Left", "Bottom", "Right")

#: `:20-23` — the four `private static`s the dialog remembers between clicks. ij1's statics
#: are this port's module globals, and `reset()` below is what a second case needs.
#:
#: **All four are written only under `!macroRunning`** (`:329-333`), so a session of scripted
#: reslices leaves them exactly where class loading did. That is the opposite of
#: `montage_maker`'s ten, which a macro rewrites twice per click.
START_AT_S = STARTS[0]
ROTATE_S = False
FLIP_S = False
SLICE_COUNT_S = 1


def reset() -> None:
    """Every static back to its declaration, which Java gets from class loading.

    Not ij1's. It exists for `montage_maker.reset`'s reason: one process runs every case of
    `tools/slicer_survey.py` and of `tests/test_slicer.py`, and `showDialog:281-285` reads
    all four back on any click that is not a macro.
    """
    global START_AT_S, ROTATE_S, FLIP_S, SLICE_COUNT_S
    START_AT_S = STARTS[0]
    ROTATE_S = False
    FLIP_S = False
    SLICE_COUNT_S = 1


def _setf(plane, values):
    """`setf(int,int,float)` over a row or a column — **four casts, three of them narrowing**.

        ByteProcessor.java:270-272     `pixels[i] = (byte)(value+0.5f)`
        ShortProcessor.java:315-317    `pixels[i] = (short)(value+0.5f)`
        FloatProcessor.java:329-331    `pixels[i] = value`
        ColorProcessor.java:328-330    `pixels[i] = (int)value`

    **The `+0.5f` is a float addition and the cast that follows is not a clamp.** Java's
    `(byte)` of an `int` keeps the low eight bits, so a value of 300 through the byte arm
    stores 44 and not 255 — the same wrap `image_processor.resize`'s `&255` records, one
    method away and reached by a different caller. `float_processor.java_int` is the
    `float -> int` half (NaN to 0, saturating, truncating toward zero) and the mask is the
    `int -> byte` half.

    `Slicer.putRow` and `putColumn` are the only callers here, and neither reaches the
    `ColorProcessor` arm: `:516-519` and `:526-529` fork on `rgb` and use `putPixel` for it.
    Transcribed anyway, because the fork is on the plugin's own field and not on the plane.
    """
    widened = java_float(values) + np.float32(0.5)               # `value+0.5f`
    if plane.image_type == image_plus.GRAY32:
        return java_float(values)
    if plane.image_type == image_plus.GRAY16:
        return (java_int(widened) & 0xFFFF).astype(np.uint16)
    if plane.image_type == image_plus.COLOR_RGB:                 # ColorProcessor.java:329
        return java_int(values).astype(np.uint32)
    return (java_int(widened) & 0xFF).astype(np.uint8)


def _getf(plane, xs, ys):
    """`getf(int,int)`, the four overrides — the **stored** number as a `float`.

        ByteProcessor.java:280-282     `pixels[y*width+x]&0xff`
        ShortProcessor.java:325-327    `pixels[y*width+x]&0xffff`
        FloatProcessor.java:339-341    the float itself
        ColorProcessor.java:336-338    the packed int, `(float)`-narrowed

    **Not `getPixelValue`.** No calibration table is consulted and no brightness is
    computed, which is the whole difference between `getOrthoLine`'s samples and
    `getIrregularProfile`'s: the same 8-bit density-calibrated stack reslices in stored
    units from the top and in calibrated units along a polyline.
    """
    return java_float(plane.pixels[ys, xs])


def _float_bits(values):
    """`Float.floatToIntBits(float)` — and the NaN canonicalisation is **unreachable here**.

    `putRow`'s RGB arm (`:517-518`) hands back what `getOrthoLine`/`getLine` smuggled in
    through `Float.intBitsToFloat(rgbPixel&0xffffff)`, so the pattern is at most `0x00ffffff`
    — an exponent field of zero, which is a subnormal and never a NaN. `floatToIntBits`
    would answer `0x7fc00000` for one; `floatToRawIntBits` would not, and the two are
    interchangeable on this path for that reason. Stated as the threshold rather than as
    *"cannot happen"*: the input that tells them apart is a `float[]` this class does not
    build.
    """
    return java_float(values).view(np.int32).astype(np.int64) & 0xFFFFFFFF


def _int(value) -> int:
    """`(int)aDouble` — truncation toward zero, which Python's `int()` is."""
    return int(value)


class Slicer:
    """Slicer, Slicer.java:17-764. `run(arg)` is the menu entry point.

    ij1's class implements `TextListener` and `ItemListener` as well as `PlugIn`; both
    interfaces exist for the dialog listeners `LISTENER_ABSENT` names, and the two methods
    that satisfy them are transcribed below with no way to be called.
    """

    def __init__(self):
        #: `:25-28` — the four instance fields that shadow the statics.
        self.start_at = STARTS[0]
        self.rotate = False
        self.flip = False
        self.slice_count = 1
        #: `:29`, `private boolean nointerpolate = Prefs.avoidResliceInterpolation`.
        #:
        #: **Read per instance, exactly as Java reads a field initialiser**, and the one
        #: reader of `prefs.AVOID_RESLICE_INTERPOLATION_BIT` in this tree. That `Bit`'s note
        #: carries the divergence: ij1's static is `false` in a JVM that never loaded a
        #: preferences file and the shipped word says `true`, and `showDialog:278` overwrites
        #: whichever it was on every macro-driven click.
        self.nointerpolate = prefs.bit(prefs.AVOID_RESLICE_INTERPOLATION_BIT)
        #: `:30-34`.
        self.input_z_spacing = 1.0
        self.output_z_spacing = 1.0
        self.output_slices = 1
        self.no_roi = False
        self.rgb = False
        self.not_float = False
        #: `:35-37` — `fields`/`checkboxes`/`message` are the dialog's own widgets, kept so
        #: that `updateSize` reads what ij1 reads. `imp` is written by `run:53`.
        self.fields = None
        self.checkboxes = None
        self.message = None
        self.imp = None
        #: `:38` — the line selection's endpoints and its raw length, saved by
        #: `saveLineInfo` before the dialog can move the selection.
        self.gx1 = self.gy1 = self.gx2 = self.gy2 = self.g_length = 0.0
        #: `:39` — `new Color(1f, 1f, 0f, 0.4f)`, the preview stripe's colour. Kept as the
        #: RGBA tuple ij1's constructor makes; its one reader is `draw_line`.
        self.line_color = (255, 255, 0, 102)
        #: `:42-50` — `getIrregularProfile`'s scratch, shared with `doIrregularSetup`
        #: through the instance exactly as ij1 shares it. `x is None` at `:537` is what makes
        #: the setup run once per drive.
        self.n = 0
        self.x = None
        self.y = None
        self.xbase = 0
        self.ybase = 0
        self.length = 0.0
        self.segment_lengths = None
        self.dx = None
        self.dy = None

    # ------------------------------------------------------------------ the door
    def run(self, arg=""):
        """Slicer.run, Slicer.java:52-93 — two guards, the dialog, and the show.

        **The first guard is about a size and the second about a shape, and the first one
        lets a single image through.** `stackSize<2 && roi!=null && roiType!=RECTANGLE`
        (`:62`) refuses a one-plane image only when it carries a *line* selection; with no
        selection at all, or with a rectangle, a single image reslices — into a stack one
        pixel high, which is `resliceRectOrLine`'s `createProcessor(line.length, stackSize)`
        with `stackSize` of 1.

        **`:75-76` set the two type flags after the dialog and not before**, so a `showDialog`
        that returned false leaves them at Java's `false` — which matters to nothing here and
        is why `rgb`/`notFloat` are instance fields rather than locals in `getSlice`.

        `:88-91` is the source's own repair: the rectangle `resliceRectOrLine:364-368` planted
        when there was no selection is deleted, and a real one is redrawn.
        """
        from pyfiji.ij1.window_manager import WindowManager

        self.imp = WindowManager.current_image                   # :53
        if self.imp is None:                                     # :54-57
            IJ.no_image()
            return None
        imp = self.imp
        stack_size = imp.stack_size()                            # :58
        roi = imp.roi                                            # :59
        roi_type = roi.type if roi is not None else 0            # :60
        # `:61` — *"stack required except for ROI = none or RECT"*.
        if stack_size < 2 and roi is not None and roi_type != roi_module.RECTANGLE:  # :62-65
            IJ.error("Reslice...", "Stack required")
            return None
        # `:66` — *"permissible ROI types: none,RECT,*LINE"*.
        if roi is not None and roi_type not in (roi_module.RECTANGLE, roi_module.LINE,
                                                roi_module.POLYLINE,
                                                roi_module.FREELINE):        # :67-70
            IJ.error("Reslice...", "Line or rectangular selection required")
            return None
        if not self.show_dialog(imp):                            # :71-72
            return None
        # `:73` — `long startTime = System.currentTimeMillis()`, read once at `:92` for a
        # status line. `IJ.show_status` below takes the string; the clock is not measured.
        self.rgb = imp.image_type == image_plus.COLOR_RGB        # :75
        self.not_float = not self.rgb and imp.image_type != image_plus.GRAY32   # :76
        if imp.is_hyperstack():                                  # :77-78
            imp2 = self.reslice_hyperstack(imp)
        else:                                                    # :79-80
            imp2 = self.reslice(imp)
        if imp2 is None:                                         # :81-82
            return None
        ip = imp.processor()                                     # :83
        minimum, maximum = ip.range()                            # :84-85
        if not self.rgb:                                         # :86
            imp2.set_display_range(minimum, maximum)
        imp2.show()                                              # :87
        if self.no_roi:                                          # :88-89
            imp.delete_roi()
        else:                                                    # :90-91
            imp.draw()
        IJ.show_status("0.00 seconds")                           # :92
        return imp2

    # ------------------------------------------------------------------ the arithmetic
    def reslice(self, imp):
        """Slicer.reslice(ImagePlus), Slicer.java:95-172 — **public**, and the calibration swap.

        **`:98-113`'s *"temporarily clear spatial calibration"* is the *Avoid interpolation*
        checkbox**, and what it clears is the image's, not a copy's: `imp.setCalibration(tmpCal)`
        at `:107` writes a `pixelWidth`/`pixelHeight`/`pixelDepth` of 1.0 onto the argument and
        `:125` puts the original back. So the source image is mutated and restored around the
        work, which is the reason `origCal` is read *before* the swap and read again at `:145`.

        **`imp.getGlobalCalibration()` is transcribed as the constant `None`.** ADR 0007 §7
        moved ij1's static to application state and nothing built the accessor;
        `ij1/scale_dialog.py:341-351` names `Slicer.java:103` as one of the *clearers* for
        exactly this reason. Both statements are then no-ops — `globalCalibration` is false, so
        `:123-124` does not run — and the arm is here as ij1 writes it rather than dropped.

        **`:112`'s `if (roiType!=Roi.LINE)` is the one place the swap is not total.** A line
        selection keeps its `outputZSpacing`, because the dialog asked for a *slice count*
        rather than for a spacing and that count is what `resliceRectOrLine:410-415` divides by.

        `:129-168` build the output calibration, and the fork is on the *direction* of the cut
        rather than on the selection's kind: a rectangle started at Top or Bottom is
        `horizontal`, at Left or Right `vertical`, and a **line** is horizontal only when its
        two endpoints share a `y` and vertical only when they share an `x`. Everything else —
        an oblique line, a polyline, a freeline — is the third arm, which keeps the units only
        when the source's pixels were square and falls back to `1,1,1 pixel` when they were not.
        """
        roi = imp.roi                                            # :97
        roi_type = roi.type if roi is not None else 0            # :98
        orig_cal = imp.calibration                               # :99
        global_calibration = False                               # :100
        if self.nointerpolate:                                   # :101-112
            # `:102-103` — `getGlobalCalibration()!=null` then `setGlobalCalibration(null)`.
            # See the docstring: the accessor is ADR 0007's and the answer is always None.
            global_calibration = False
            tmp_cal = orig_cal.copy()                            # :104
            tmp_cal.pixel_width = 1.0                            # :105
            tmp_cal.pixel_height = 1.0                           # :106
            tmp_cal.pixel_depth = 1.0                            # :107
            imp.set_calibration(tmp_cal)                         # :108
            self.input_z_spacing = 1.0                           # :109
            if roi_type != roi_module.LINE:                      # :110-111
                self.output_z_spacing = 1.0
        z_spacing = self.input_z_spacing / imp.calibration.pixel_width     # :113
        if roi is None or roi_type in (roi_module.RECTANGLE, roi_module.LINE):    # :114-115
            imp2 = self.reslice_rect_or_line(imp)
        else:                                                    # :116-121
            # *"we assert roiType==Roi.POLYLINE || roiType==Roi.FREELINE"*
            status = "" if image_stack.stack_of(imp).is_virtual() else None    # :117
            IJ.show_status("Reslice...")                         # :118
            ip2 = self.get_slice(imp, 0.0, 0.0, 0.0, 0.0, status)        # :119
            imp2 = _new_image("Reslice of " + imp.short_title(), ip2)       # :120
        if self.nointerpolate:                                   # :122-126
            if global_calibration:                               # :123-124
                imp.set_calibration(orig_cal)
            imp.set_calibration(orig_cal)                        # :125
        # `:128-130` — *"create Calibration for new stack; start from previous cal and swap
        # appropriate fields"*.
        horizontal = False                                       # :129
        vertical = False                                         # :130
        if roi is None or roi_type == roi_module.RECTANGLE:      # :131-136
            if self.start_at in (STARTS[0], STARTS[2]):
                horizontal = True
            else:
                vertical = True
        if roi is not None and roi_type == roi_module.LINE:      # :137-141
            x1d, y1d, x2d, y2d = roi_module.line_ends(roi)
            horizontal = (_line_int(y2d) - _line_int(y1d)) == 0
            vertical = (_line_int(x2d) - _line_int(x1d)) == 0
        if imp2 is None:                                         # :142
            return None
        imp2.set_calibration(imp.calibration)                    # :143
        cal = imp2.calibration                                   # :144
        if horizontal:                                           # :145-148
            cal.pixel_width = orig_cal.pixel_width
            cal.pixel_height = orig_cal.pixel_depth / z_spacing
            cal.pixel_depth = orig_cal.pixel_height * self.output_z_spacing
        elif vertical:                                           # :149-154
            cal.pixel_width = orig_cal.pixel_height
            cal.pixel_height = orig_cal.pixel_depth / z_spacing
            cal.pixel_depth = orig_cal.pixel_width * self.output_z_spacing
        else:                                                    # :155-164
            if orig_cal.pixel_height == orig_cal.pixel_width:    # :156-159
                cal.pixel_width = orig_cal.pixel_width
                cal.pixel_height = orig_cal.pixel_depth / z_spacing
                cal.pixel_depth = orig_cal.pixel_width * self.output_z_spacing
            else:                                                # :160-163
                cal.pixel_width = cal.pixel_height = cal.pixel_depth = 1.0
                cal.set_unit("pixel")
        if self.rotate:                                          # :166-170
            # *"if rotated flip X and Y"*
            cal.pixel_width, cal.pixel_height = cal.pixel_height, cal.pixel_width
        imp2.set_calibration(cal)
        return imp2                                              # :171

    def reslice_hyperstack(self, imp):
        """resliceHyperstack, Slicer.java:174-218 — one `reslice` per (channel, frame).

        **`slices==1` is the fork and it is about the axis, not the size** (`:178-179`): a
        1 x 1 x n image is a time lapse and goes to the method below, where its *frames* take
        the place of the z axis. Everything else walks `t` outermost, `c` inside it, and
        `z` innermost, building a plain z-stack per pair and handing it to `reslice`.

        **The output is created from the first pair's result and reused for every other**
        (`:200-204`), so a hyperstack whose channels reslice to different depths would lose
        the difference. They cannot: `outputSlices` is a field, set once by
        `resliceRectOrLine` and read by every later call in the loop.

        `:205-208`'s inner loop sets a position on the **source** and then writes into the
        destination, which is a statement with no effect on the pixels it moves —
        `imp.setPositionWithoutUpdate(c, z, t)` with `z` running over the *output's* depth.
        Transcribed; ADR 0007's `set_position` is already the non-updating arm.
        """
        from pyfiji.ij1 import composite_image

        channels = imp.n_channels                                # :175
        slices = imp.n_slices                                    # :176
        frames = imp.n_frames                                    # :177
        if slices == 1:                                          # :178-179
            return self.reslice_time_lapse_hyperstack(imp)
        c1, z1, t1 = imp.position                                # :180-182
        width = imp.width                                        # :183
        height = imp.height                                      # :184
        imp2 = None                                              # :185
        stack2 = None                                            # :186
        roi = imp.roi                                            # :187
        for t in range(1, frames + 1):                           # :188
            for c in range(1, channels + 1):                     # :189
                tmp1_stack = image_stack.Stack(width, height, imp.image_type)     # :190
                for z in range(1, slices + 1):                   # :191-194
                    imp.set_position(c, z, t)
                    tmp1_stack.add_slice_processor(imp.processor())
                tmp1 = image_stack.image_of("tmp", tmp1_stack)   # :195
                tmp1.set_calibration(imp.calibration)            # :196
                tmp1.roi = roi                                   # :197
                tmp2 = self.reslice(tmp1)                        # :198
                slices2 = tmp2.stack_size()                      # :199
                if imp2 is None:                                 # :200-203
                    imp2 = tmp2.create_hyper_stack("Reslice of " + imp.title, channels,
                                                   slices2, frames, tmp2.bit_depth())
                    stack2 = image_stack.stack_of(imp2)
                tmp2_stack = image_stack.stack_of(tmp2)          # :204
                for z in range(1, slices2 + 1):                  # :205-209
                    imp.set_position(c, z, t)
                    n2 = imp2.stack_index(c, z, t)
                    stack2.set_pixels(tmp2_stack.get_pixels(z), n2)
        imp.set_position(c1, z1, t1)                             # :212
        # Not ij1's: `stack2` **is** `imp2.getStack()` there, so `setPixels` reaches the image
        # with nothing to push back. `image_stack.stack_of` is an adapter over ADR 0007's
        # volume and `set_pixels` replaces a slot in the adapter, so the volume has to be
        # rebuilt from it — the same seam `stack_reverser` crosses after its own `setPixels`.
        image_stack.set_stack(imp2, stack2)
        if channels > 1 and imp.composite:                       # :213-216
            imp2 = composite_image.wrap(imp2, imp.display_mode)
            composite_image.copy_luts(imp2, imp)
        return imp2                                              # :217

    def reslice_time_lapse_hyperstack(self, imp):
        """resliceTimeLapseHyperstack, Slicer.java:220-259 — **and `:250` copies the wrong slice**.

            for (int t=1; t<=frames2; t++) {
                imp.setPositionWithoutUpdate(c, z, t);
                int n2 = imp2.getStackIndex(c, z, t);
                stack2.setPixels(tmp2Stack.getPixels(z), n2);          // :250
            }

        `z` is the local pinned at **1** by `:230` and never written again, so every frame of
        the output is handed `tmp2`'s **first** slice. The sibling method three lines up has
        the same statement with `z` as its own loop variable (`:208`) and is correct; here the
        loop variable is `t` and the subscript was not changed with it.

        **So a Reslice of a time-lapse hyperstack in ij1 1.54p produces a stack whose frames
        are all identical**, and `reslice-reference.tsv`'s `tlap` case is what says so: ij1's
        eight output planes are two distinct pictures repeated four times each, where the four
        distinct ones exist in `tmp2` and are thrown away. Transcribed rather than repaired —
        the whole of this port's contract is that a click answers what ij1's click answers,
        and a `get_pixels(t)` here would be the first place PyFiji is right and ij1 is wrong
        without saying so. `docs/wayfinder/reslice-rows.md` §5 is the whole account.

        The other `z` on that line, `imp.setPositionWithoutUpdate(c, z, t)` (`:248`), is a
        statement with no effect on what is copied at all: it moves the **source**, which
        nothing below it reads.
        """
        from pyfiji.ij1 import composite_image

        channels = imp.n_channels                                # :221
        frames = imp.n_frames                                    # :222
        c1, _z1, t1 = imp.position                               # :223-224
        width = imp.width                                        # :225
        height = imp.height                                      # :226
        imp2 = None                                              # :227
        stack2 = None                                            # :228
        roi = imp.roi                                            # :229
        z = 1                                                    # :230
        for c in range(1, channels + 1):                         # :231
            tmp1_stack = image_stack.Stack(width, height, imp.image_type)         # :232
            for t in range(1, frames + 1):                       # :233-236
                imp.set_position(c, z, t)
                tmp1_stack.add_slice_processor(imp.processor())
            tmp1 = image_stack.image_of("tmp", tmp1_stack)       # :237
            tmp1.set_calibration(imp.calibration)                # :238
            tmp1.roi = roi                                       # :239
            tmp2 = self.reslice(tmp1)                            # :240
            frames2 = tmp2.stack_size()                          # :241
            if imp2 is None:                                     # :242-245
                imp2 = tmp2.create_hyper_stack("Reslice of " + imp.title, channels, 1,
                                               frames2, tmp2.bit_depth())
                stack2 = image_stack.stack_of(imp2)
            tmp2_stack = image_stack.stack_of(tmp2)              # :246
            for t in range(1, frames2 + 1):                      # :247-251
                imp.set_position(c, z, t)
                n2 = imp2.stack_index(c, z, t)
                # **`z` and not `t`** — `:250` as ij1 ships it. See the docstring.
                stack2.set_pixels(tmp2_stack.get_pixels(z), n2)
        imp.set_position(c1, 1, t1)                              # :253
        image_stack.set_stack(imp2, stack2)                      # see `reslice_hyperstack`
        if channels > 1 and imp.composite:                       # :254-257
            imp2 = composite_image.wrap(imp2, imp.display_mode)
            composite_image.copy_luts(imp2, imp)
        return imp2                                              # :258

    # ------------------------------------------------------------------ the dialog
    def show_dialog(self, imp):
        """showDialog, Slicer.java:261-335 — and **it edits the macro options before reading**.

            if (macroOptions.indexOf("input=")!=-1)
                macroOptions = macroOptions.replaceAll("slice=", "slice_count=");
            macroOptions = macroOptions.replaceAll("slice=", "output=");
            Macro.setOptions(macroOptions);

        Two rewrites of one key, in an order that matters: a recording made before the
        *Input spacing* field was removed says `slice=` and means a slice **count** if
        `input=` is there beside it and an output **spacing** if it is not. The first
        `replaceAll` consumes the key in the first case, so the second sees nothing left to
        rename. `run("Reslice [/]...", "slice=3 input=1")` and `run("Reslice [/]...",
        "slice=3")` therefore mean different things, and the reference drives both.

        **`nointerpolate = false` at `:278` is the third thing the macro arm does**, and it
        overwrites the field initialiser this module reads out of `prefs`. So the shipped
        preference decides a human click and never a scripted one.

        **`:281-285` is the *other* arm's whole memory.** A click reads the four statics back
        into the instance; a macro does not, which is why a scripted Reslice always starts at
        *Top* however the last interactive one ended.

        `:294-296` build three checkboxes in the order *Flip*, *Rotate*, *Avoid*, and
        `:300-301` hangs the item listener on the **third** of them by index — the absence
        `LISTENER_ABSENT` names.
        """
        global START_AT_S, ROTATE_S, FLIP_S, SLICE_COUNT_S

        cal = imp.calibration                                    # :262
        if cal.pixel_depth < 0.0:                                # :263-264
            cal.pixel_depth = -cal.pixel_depth
        units = cal.get_units()                                  # :265
        if cal.pixel_width == 0.0:                               # :266-267
            cal.pixel_width = 1.0
        self.input_z_spacing = cal.pixel_depth                   # :268
        output_spacing = cal.pixel_depth                         # :269
        roi = imp.roi                                            # :270
        line = roi is not None and roi.type == roi_module.LINE   # :271
        if line:                                                 # :272
            self.save_line_info(roi)
        macro_options = macro.get_options()                      # :273
        macro_running = macro_options is not None                # :274
        if macro_running:                                        # :275-280
            if "input=" in macro_options:                        # :276
                macro_options = macro_options.replace("slice=", "slice_count=")   # :277
            macro_options = macro_options.replace("slice=", "output=")     # :278
            macro.set_options(macro_options)                     # :279
            self.nointerpolate = False                           # :280
        else:                                                    # :281-286
            self.start_at = START_AT_S
            self.rotate = ROTATE_S
            self.flip = FLIP_S
            self.slice_count = SLICE_COUNT_S
        gd = generic_dialog.GenericDialog("Reslice")             # :287
        gd.add_numeric_field(f"Output spacing ({units}):", output_spacing, 3)      # :288
        if line:                                                 # :289-291
            if not IJ.is_macro():                                # :290
                self.output_slices = self.slice_count
            gd.add_numeric_field("Slice_count:", self.output_slices, 0)               # :291
        else:                                                    # :292-293
            gd.add_choice("Start at:", list(STARTS), self.start_at)
        gd.add_checkbox("Flip vertically", self.flip)            # :294
        gd.add_checkbox("Rotate 90 degrees", self.rotate)        # :295
        gd.add_checkbox("Avoid interpolation", self.nointerpolate)                # :296
        gd.set_insets(0, 32, 0)                                  # :297
        gd.add_message("(use 1 pixel spacing)")                  # :298
        gd.set_insets(15, 0, 0)                                  # :299
        gd.add_message("Voxel size: " + self.d2s(cal.pixel_width) + "x"
                       + self.d2s(cal.pixel_height) + "x" + self.d2s(cal.pixel_depth)
                       + " " + cal.get_unit())                   # :300-301
        gd.set_insets(5, 0, 0)                                   # :302
        gd.add_message("Output size: "
                       + self.get_size(cal.pixel_depth, output_spacing, self.output_slices)
                       + "\t\t\t\t")                             # :303
        self.fields = gd.get_numeric_fields()                    # :304
        # `:305-308` and `:310-311` — `addTextListener` on each numeric field and
        # `addItemListener` on the third checkbox, both inside `if (!macroRunning)`. This is
        # `LISTENER_ABSENT` and it is a **comment rather than a raise**, which is
        # `montage_maker`'s treatment of `gd.setSmartRecording`: the whole effect of both
        # listeners is the *Output size:* label, and `:322` puts the saved line selection back
        # over `makePolygon`'s preview before `reslice` runs — so not registering them cannot
        # move a pixel of the result. What it does move is what a person sees while typing,
        # and that is `ui/`'s to answer, not this module's to refuse.
        self.checkboxes = gd.get_checkboxes()                    # :309
        self.message = gd.get_message()                          # :312
        gd.add_help(ij_module.URL2 + "/docs/menus/image.html#reslice")             # :313
        gd.show_dialog()                                         # :314
        if gd.was_canceled:                                      # :315-316
            return False
        self.output_z_spacing = gd.get_next_number() / cal.pixel_width            # :317
        if line:                                                 # :318-322
            self.output_slices = _int(gd.get_next_number())
            if not IJ.is_macro():
                self.slice_count = self.output_slices
            imp.roi = roi
        else:                                                    # :323-324
            self.start_at = gd.get_next_choice()
        self.flip = gd.get_next_boolean()                        # :325
        self.rotate = gd.get_next_boolean()                      # :326
        self.nointerpolate = gd.get_next_boolean()               # :327
        if not macro_running:                                    # :328-334
            _write_avoid_reslice_interpolation(self.nointerpolate)
            START_AT_S = self.start_at
            ROTATE_S = self.rotate
            FLIP_S = self.flip
            SLICE_COUNT_S = self.slice_count
        return True                                              # :335

    def d2s(self, n):
        """d2s(double), Slicer.java:337-346 — **`ResultsTable.d2s` and not `IJ.d2s`**.

            if (n==(int)n) s = ResultsTable.d2s(n, 0); else s = ResultsTable.d2s(n, 2);
            if (s.indexOf(".")!=-1 && s.endsWith("0")) s = s.substring(0, s.length()-1);

        The trailing-zero trim takes **one** character and only when there is a decimal point,
        so `0.50` becomes `0.5` and `0.05` stays. Its output is the *Voxel size:* message and
        nothing reads it back; transcribed because `results_table.d2s` is a different
        rounding from `ij.d2s` and a reader would otherwise have to guess which.
        """
        if n == _int(n):                                         # :339-340
            s = results_table.d2s(n, 0)
        else:                                                    # :341-342
            s = results_table.d2s(n, 2)
        if "." in s and s.endswith("0"):                         # :343-344
            s = s[:-1]
        return s                                                 # :345

    def save_line_info(self, roi):
        """saveLineInfo, Slicer.java:348-355 — the endpoints, before the dialog can move them.

        **ADR 0007 §6 is why this reads `roi.line_ends` where ij1 reads four fields.** There
        is no `Line` subclass; a `LINE` selection keeps its endpoints in `Roi.bounds`, and
        `roi.line_ends` is the door (`roi.py:1329-1341`). ij1's `line.x1` is the **`int`**
        pair and `x1d` the `double` one, so this transcription rounds where ij1 has already
        rounded — `Line`'s constructor sets `x1 = (int)Math.round(x1d)`.

        `getRawLength()` is `sqrt(dx*dx+dy*dy)` over the **double** endpoints
        (`Line.java:439-441`), so it is computed here from the unrounded pair. That is the
        method `ij1/scale_dialog.py:106-111` names as absent, and the sentence there is
        about `ij.gui.Line` the class rather than about the hypotenuse: the four numbers it
        says are unmodelled are exactly what `line_ends` hands back, so the arithmetic is
        available here and the name is not. Its only reader is `getOutputStackSize:753`.
        """
        x1d, y1d, x2d, y2d = roi_module.line_ends(roi)
        self.gx1 = float(_line_int(x1d))                         # :350
        self.gy1 = float(_line_int(y1d))                         # :351
        self.gx2 = float(_line_int(x2d))                         # :352
        self.gy2 = float(_line_int(y2d))                         # :353
        self.g_length = math.sqrt((x2d - x1d) ** 2 + (y2d - y1d) ** 2)            # :354

    # ------------------------------------------------------------------ the loop
    def reslice_rect_or_line(self, imp):
        """resliceRectOrLine, Slicer.java:357-455 — the four starts, and the one that is not
        symmetric with its opposite.

        *Top* runs `y1 = r.y` to `y1 = r.y + height`, and *Bottom* runs `r.y + height - 1`
        back to `r.y - 1`: the **-1** is on the bottom pair and not on the top one (`:378`,
        `:379` against `:366`, `:368`), so the two directions do not sample the same rows.
        *Left* and *Right* have the same asymmetry in `x`. A reslice from the bottom is
        therefore not a reslice from the top reversed, and `reslice-reference.tsv`'s
        `top`/`bottom` pair over one specimen is what says so.

        **`outputSlices` is `(int)(r.height/outputZSpacing)` and the truncation is the last
        slice.** A 17-row selection at a spacing of 2 gives 8 and not 9.

        **`:453` returns a plain `ImagePlus` and the loop above it may have returned `null`
        first** — `:441` on a `createOutputStack` that could not allocate, and `:447-452` on
        an escape. Both are transcribed; neither fires here, because `new_image.create_image`
        has no JVM heap to exhaust and `IJ.escape_pressed` is false on every scripted click.
        """
        x1 = y1 = x2 = y2 = 0.0                                  # :358-361
        x_inc = 0.0                                              # :362
        y_inc = 0.0                                              # :363
        self.no_roi = False                                      # :364

        roi = imp.roi                                            # :366
        if roi is None:                                          # :367-371
            self.no_roi = True
            imp.roi = roi_module.Roi(0, 0, imp.width, imp.height)
            roi = imp.roi
        if roi.type == roi_module.RECTANGLE:                     # :372
            r = roi.bounds_rect()                                # :373
            if self.start_at == STARTS[0]:                       # :374-381, top
                x1, y1 = r[0], r[1]
                x2, y2 = r[0] + r[2], r[1]
                x_inc, y_inc = 0.0, self.output_z_spacing
                self.output_slices = _int(r[3] / self.output_z_spacing)
            elif self.start_at == STARTS[1]:                     # :382-389, left
                x1, y1 = r[0], r[1]
                x2, y2 = r[0], r[1] + r[3]
                x_inc, y_inc = self.output_z_spacing, 0.0
                self.output_slices = _int(r[2] / self.output_z_spacing)
            elif self.start_at == STARTS[2]:                     # :390-397, bottom
                x1, y1 = r[0], r[1] + r[3] - 1
                x2, y2 = r[0] + r[2], r[1] + r[3] - 1
                x_inc, y_inc = 0.0, -self.output_z_spacing
                self.output_slices = _int(r[3] / self.output_z_spacing)
            elif self.start_at == STARTS[3]:                     # :398-405, right
                x1, y1 = r[0] + r[2] - 1, r[1]
                x2, y2 = r[0] + r[2] - 1, r[1] + r[3]
                x_inc, y_inc = -self.output_z_spacing, 0.0
                self.output_slices = _int(r[2] / self.output_z_spacing)
        elif roi.type == roi_module.LINE:                        # :407-417
            x1d, y1d, x2d, y2d = roi_module.line_ends(roi)
            x1, y1 = float(_line_int(x1d)), float(_line_int(y1d))         # :408-409
            x2, y2 = float(_line_int(x2d)), float(_line_int(y2d))         # :410-411
            dx = x2 - x1                                         # :412
            dy = y2 - y1                                         # :413
            nrm = math.sqrt(dx * dx + dy * dy) / self.output_z_spacing    # :414
            x_inc = -(dy / nrm)                                  # :415
            y_inc = dx / nrm                                     # :416
        else:                                                    # :418-419
            return None
        if self.output_slices == 0:                              # :421-425
            IJ.error("Reslicer",
                     f"Output Z spacing ({ij_module.d2s(self.output_z_spacing, 0)} pixels) "
                     "is too large.\nIs the voxel size in Image>Properties correct?.")
            return None
        virtual_stack = image_stack.stack_of(imp).is_virtual()   # :426
        status = None                                            # :427
        stack2 = None                                            # :429
        # `:430` — `boolean isStack = imp.getStackSize()>1` is assigned and never read.
        IJ.reset_escape()                                        # :431
        is_macro = IJ.is_macro()                                 # :432

        # Bit-exact pure-NumPy orthogonal reslice fast path (z_spacing == 1.0, output_z_spacing == 1.0,
        # in-bounds RECTANGLE ROI on in-memory ArrayPlanes, no canvas/progress observers).
        from pyfiji.ij1.image_plus import (
            COLOR_RGB as _COLOR_RGB,
            GRAY8 as _GRAY8,
            GRAY16 as _GRAY16,
            GRAY32 as _GRAY32,
            ArrayPlanes as _ArrayPlanes,
            ImagePlus as _ImagePlus,
        )
        from pyfiji.ij1.lut import Lut as _Lut

        if (
            roi.type == roi_module.RECTANGLE
            and not virtual_stack
            and isinstance(imp.planes, _ArrayPlanes)
            and self.output_z_spacing == 1.0
            and imp.calibration.pixel_width != 0.0
            and (self.input_z_spacing / imp.calibration.pixel_width) == 1.0
            and (is_macro or imp.get_canvas() is None)
            and IJ.progress_listener is None
            and not IJ.escape_pressed()
        ):
            r_rect = roi.bounds_rect()
            rx, ry, rw, rh = int(r_rect[0]), int(r_rect[1]), int(r_rect[2]), int(r_rect[3])
            if rx >= 0 and ry >= 0 and rw > 0 and rh > 0 and rx + rw <= imp.width and ry + rh <= imp.height:
                stack_size = imp.stack_size()
                src3 = imp.planes.array.reshape(stack_size, imp.height, imp.width)
                sub = src3[:, ry : ry + rh, rx : rx + rw]
                if self.flip:
                    sub = sub[::-1]
                if self.start_at == STARTS[0]:  # Top
                    out3 = sub.transpose(1, 2, 0) if self.rotate else sub.transpose(1, 0, 2)
                elif self.start_at == STARTS[2]:  # Bottom
                    sub_b = sub[:, ::-1, :]
                    out3 = sub_b.transpose(1, 2, 0) if self.rotate else sub_b.transpose(1, 0, 2)
                elif self.start_at == STARTS[1]:  # Left
                    out3 = sub.transpose(2, 1, 0) if self.rotate else sub.transpose(2, 0, 1)
                else:  # Right
                    sub_r = sub[:, :, ::-1]
                    out3 = sub_r.transpose(2, 1, 0) if self.rotate else sub_r.transpose(2, 0, 1)
                # A transpose across a singleton axis can still be a contiguous view.
                out3 = np.array(out3, dtype=np.uint32 if self.rgb else None, copy=True, order="C")
                if self.rgb:
                    # Match Slicer.putRow/putColumn alpha stripping (`rgbPixel & 0xffffff`).
                    out3 &= np.uint32(0x00FFFFFF)
                bit_depth = imp.bit_depth()
                out_type = (
                    _COLOR_RGB if bit_depth == 24 else (
                        _GRAY8 if bit_depth == 8 else (_GRAY16 if bit_depth == 16 else _GRAY32)
                    )
                )
                d2, h2, w2 = out3.shape
                IJ.show_status("Reslice... (press 'Esc' to abort)")
                res_imp = _ImagePlus(
                    "Reslice of " + imp.short_title(),
                    out3.reshape(1, d2, 1, h2, w2),
                    out_type,
                )
                first_pal = imp.processor().palette if not self.rgb else None
                if first_pal is not None:
                    res_imp.color_model = _Lut(first_pal)
                if is_macro:
                    IJ.show_progress(1.0)
                return res_imp

        for i in range(self.output_slices):                      # :433
            if virtual_stack:                                    # :434-435
                status = f"{i + 1}/{self.output_slices}, " if self.output_slices > 1 else ""
            ip = self.get_slice(imp, x1, y1, x2, y2, status)     # :436
            if is_macro:                                         # :437-438
                IJ.show_progress_index(i, self.output_slices - 1)
            else:                                                # :439-440
                self.draw_line(x1, y1, x2, y2, imp)
            if stack2 is None:                                   # :441-443
                stack2 = self.create_output_stack(imp, ip)
                if stack2 is None or stack2.size() < self.output_slices:
                    return None                                  # *"out of memory"*
            stack2.set_pixels(ip.pixels, i + 1)                  # :445
            x1 += x_inc                                          # :446
            x2 += x_inc
            y1 += y_inc
            y2 += y_inc
            if IJ.escape_pressed():                              # :447-452
                IJ.beep()
                imp.draw()
                IJ.show_progress(1.0)
                return None
        if is_macro:                                             # :454
            IJ.show_progress(1.0)
        return image_stack.image_of("Reslice of " + imp.short_title(), stack2)      # :455

    def create_output_stack(self, imp, ip):
        """createOutputStack, Slicer.java:458-472 — a `NewImage` whose image is thrown away.

        `NewImage.createImage` builds an `ImagePlus` and the method keeps only its stack, so
        the `FILL_BLACK` every plane is filled with is overwritten by `:444`'s `setPixels`
        one slot at a time. The flag that matters is `CHECK_AVAILABLE_MEMORY`, which is the
        `null` `:441` tests for.

        `setColorModel(ip.getColorModel())` (`:469`) is what carries an inverting LUT from
        the source into the result: `ip` here is the **first output slice**, built by
        `getSlice` through `createProcessor`, which copied the palette off the input.
        """
        bit_depth = imp.bit_depth()                              # :459
        w2, h2, d2 = ip.width, ip.height, self.output_slices     # :460
        flags = new_image.FILL_BLACK + new_image.CHECK_AVAILABLE_MEMORY           # :461
        imp2 = new_image.create_image("temp", w2, h2, d2, bit_depth, flags)       # :462
        if imp2 is not None and imp2.stack_size() == d2:         # :463-464
            IJ.show_status("Reslice... (press 'Esc' to abort)")
        if imp2 is None:                                         # :465-466
            return None
        stack2 = image_stack.stack_of(imp2)                      # :468
        stack2.palette = ip.palette                              # :469
        return stack2                                            # :470

    def get_slice(self, imp, x1, y1, x2, y2, status):
        """getSlice, Slicer.java:474-513 — one output plane, and `ortho` is the whole finding.

            boolean ortho = (int)x1==x1&&(int)y1==y1&&x1==x2||y1==y2;               // :481

        See the module docstring. The consequence in one sentence: **`y1==y2` alone makes the
        expression true**, so every Top and Bottom reslice is gathered by `getOrthoLine` at
        truncated integer coordinates however fractional the spacing, while Left and Right
        fall through to the interpolating `getLine` as soon as `x1` leaves the integers.

        **`flip` is read here and not in the caller** (`:483`), so it reverses the *stack*
        rather than the output — the row index `i` still runs forward and it is the plane it
        names that runs backwards.

        **`ip2` is created from the first slice's processor and written into in place.** ij1
        writes through the processor's own array and so does this: `Plane.create_processor`
        hands back a plane over a fresh `np.zeros` nothing else holds, which is the one case
        where writing into `plane.pixels` is the transcription rather than a shortcut —
        `montage_maker.make_montage2`'s docstring is where the opposite case is written down.

        **`:505-511`'s resize is the only interpolation a Top reslice can get**, and it is on
        the *output* rather than on the sampling: `zSpacing` is `inputZSpacing/pixelWidth`,
        so an anisotropic stack is stretched after the fact by `ip2.resize` at `BILINEAR`.
        `setInterpolate(true)` (`:506`) is ij1's spelling of that method
        (`ImageProcessor.java:1008-1012` sets `interpolationMethod = BILINEAR`).
        """
        roi = imp.roi                                            # :475
        roi_type = roi.type if roi is not None else 0            # :476
        stack = image_stack.stack_of(imp)                        # :477
        stack_size = stack.size()                                # :478
        ip2 = None                                               # :479
        line = None                                              # :480
        ortho = _is_ortho(x1, y1, x2, y2)                        # :481
        for i in range(stack_size):                              # :482
            ip = stack.get_processor(stack_size - i if self.flip else i + 1)      # :483
            # `:484-487` — *"work around for Fiji Import>Movie (FFMPEG) bug"*, an `ip==null`
            # test on a processor `getProcessor` cannot return null for. `Stack.get_processor`
            # raises rather than answering None, so the arm has no reachable spelling here.
            if roi_type in (roi_module.POLYLINE, roi_module.FREELINE):            # :488-489
                line = self.get_irregular_profile(roi, ip)
            elif ortho:                                          # :490-491
                line = self.get_ortho_line(ip, _int(x1), _int(y1), _int(x2), _int(y2), line)
            else:                                                # :492-493
                line = self.get_line(ip, x1, y1, x2, y2, line)
            if self.rotate:                                      # :494-496
                if i == 0:
                    ip2 = ip.create_processor(stack_size, len(line))
                self.put_column(ip2, i, 0, line, len(line))
            else:                                                # :497-500
                if i == 0:
                    ip2 = ip.create_processor(len(line), stack_size)
                self.put_row(ip2, 0, i, line, len(line))
            if status is not None:                               # :501
                IJ.show_status(f"Slicing: {status}{i}/{stack_size}")
        cal = imp.calibration                                    # :503
        z_spacing = self.input_z_spacing / cal.pixel_width       # :504
        if z_spacing != 1.0:                                     # :505-511
            # `:506` — `ip2.setInterpolate(true)`, which is `BILINEAR` on a `Plane` that
            # carries no method of its own (`image_processor.set_interpolation_method`).
            if self.rotate:                                      # :507-508
                ip2 = image_processor.resize(ip2, _int(stack_size * z_spacing), len(line),
                                             method=image_processor.BILINEAR)
            else:                                                # :509-510
                ip2 = image_processor.resize(ip2, len(line), _int(stack_size * z_spacing),
                                             method=image_processor.BILINEAR)
        return ip2                                               # :512

    def put_row(self, ip, x, y, data, length):
        """putRow, Slicer.java:515-523 — **two arms, and the RGB one launders an int**.

            if (rgb) { for (i) ip.putPixel(x++, y, Float.floatToIntBits(data[i])); }
            else     { for (i) ip.setf(x++, y, data[i]); }

        The profile is a `float[]` whatever the pixel type, so an RGB sample has to travel
        through one: `getOrthoLine:653` and `getLine:628` pack it with
        `Float.intBitsToFloat(rgbPixel&0xffffff)` and this unpacks it. **The mask is applied
        going in and never undone**, so the alpha byte of every pixel a reslice produces is
        `0x00` where the source's was `0xff` — `ColorProcessor.putPixel` stores the int it is
        given (`ColorProcessor.java:378-381`) and does not re-force it.
        """
        if self.rgb:                                             # :516-519
            ip.pixels[y, x:x + length] = _float_bits(data[:length]).astype(np.uint32)
        else:                                                    # :520-522
            ip.pixels[y, x:x + length] = _setf(ip, data[:length])

    def put_column(self, ip, x, y, data, length):
        """putColumn, Slicer.java:525-533 — `putRow` down the other axis, reached by `rotate`."""
        if self.rgb:                                             # :526-529
            ip.pixels[y:y + length, x] = _float_bits(data[:length]).astype(np.uint32)
        else:                                                    # :530-532
            ip.pixels[y:y + length, x] = _setf(ip, data[:length])

    # ------------------------------------------------------------------ the profiles
    def get_irregular_profile(self, roi, ip):
        """getIrregularProfile, Slicer.java:535-574 — the polyline and freeline sampler.

        **The walk carries a remainder between segments and the first sample of each is
        offset by it** (`:539`, `:549-551`, `:569`): `leftOver` is what is left of a unit step
        at the end of the previous segment, `start = 1.0-leftOver` pushes the new segment's
        first sample forward by it, and `distance` — the integer index into the output — is
        advanced by the segment's **full** length. So the samples are one apart along the
        path and the index is not, and a polyline whose segments have fractional lengths
        writes some slots twice and leaves the tail short.

        `values` is `new float[(int)length]` (`:538`), the truncated total; `:556`'s
        `index<values.length` is the guard that makes the overrun silent.

        **The three sampling calls are the same fork `getLine` has** (`:557-563`) and the
        middle one is the reason `image_processor.get_interpolated_rgb_pixel` exists:
        `ColorProcessor` overrides `getInterpolatedPixel` with *nearest neighbour*, so an RGB
        profile asks for the bilinear one by its other name.
        """
        if self.x is None:                                       # :536-537
            self.do_irregular_setup(roi)
        values = np.zeros(_int(self.length), dtype=np.float32)   # :538
        left_over = 1.0                                          # :539
        distance = 0.0                                           # :540
        # `:541-542` -- `int index;` and `double oldx=xbase, oldy=ybase;`, the second of
        # which is declared, initialised and never read again.
        for i in range(self.n):                                  # :543
            seg = self.segment_lengths[i]                        # :544
            if seg == 0.0:                                       # :545-546
                continue
            xinc = self.dx[i] / seg                              # :547
            yinc = self.dy[i] / seg                              # :548
            start = 1.0 - left_over                              # :549
            rx = self.xbase + self.x[i] + start * xinc           # :550
            ry = self.ybase + self.y[i] + start * yinc           # :551
            len2 = seg - start                                   # :552
            n2 = _int(len2)                                      # :553
            xs, ys = [], []
            indices = []
            for j in range(n2 + 1):                              # :554
                index = _int(distance) + j                       # :555
                if index < len(values):                          # :556
                    indices.append(index)
                    xs.append(rx)
                    ys.append(ry)
                rx += xinc                                       # :565
                ry += yinc                                       # :566
            if indices:
                values[indices] = self._sample(ip, np.array(xs), np.array(ys))    # :557-563
            distance += seg                                      # :568
            left_over = len2 - n2                                # :569
        return values                                            # :572

    def do_irregular_setup(self, roi):
        """doIrregularSetup, Slicer.java:576-611 — the vertices, the smoothing, the lengths.

        **ij1 reads `getXCoordinates()`, which is relative to the selection's bounds**, and
        `getIrregularProfile:552` adds `xbase` back. PyFiji's `Roi.xs`/`ys` are *absolute*
        image pixels (`roi.py:571-576`), so the origin is subtracted here to put the two
        stores in ij1's frame — and the pair `xbase + x[i]` is then identical.

        **The FREELINE smoothing at `:588-591` moves the interior vertices and adds half a
        pixel** — `(x[i-1]+x[i]+x[i+1])/3.0+0.5` — leaving the two endpoints where they were.
        So a freeline's first and last samples are on the vertex and everything between is
        offset by 0.5, which is not a coordinate-convention correction applied uniformly but
        a shift applied to the middle of the path only.
        """
        self.n = len(roi.xs)                                     # :577
        r = roi.bounds_rect()                                    # :593
        # `:578-579` — `getXCoordinates()`/`getYCoordinates()`, bounds-relative in ij1.
        self.x = [float(px - r[0]) for px in roi.xs]             # :580-585
        self.y = [float(py - r[1]) for py in roi.ys]
        if roi.type == roi_module.FREELINE:                      # :586-592
            # **In place, which is what makes it a running smooth**: `x[i-1]` has already
            # been rewritten by the previous iteration when `x[i]` is computed, so the
            # window is one new value and two old ones rather than three old ones.
            for i in range(1, self.n - 1):                       # :588-591
                self.x[i] = (self.x[i - 1] + self.x[i] + self.x[i + 1]) / 3.0 + 0.5
                self.y[i] = (self.y[i - 1] + self.y[i] + self.y[i + 1]) / 3.0 + 0.5
        self.xbase = r[0]                                        # :594
        self.ybase = r[1]                                        # :595
        self.length = 0.0                                        # :596
        self.segment_lengths = [0.0] * self.n                    # :599
        self.dx = [0.0] * self.n                                 # :600
        self.dy = [0.0] * self.n                                 # :601
        for i in range(self.n - 1):                              # :602-610
            xdelta = self.x[i + 1] - self.x[i]
            ydelta = self.y[i + 1] - self.y[i]
            segment_length = math.sqrt(xdelta * xdelta + ydelta * ydelta)
            self.length += segment_length
            self.segment_lengths[i] = segment_length
            self.dx[i] = xdelta
            self.dy[i] = ydelta

    def _sample(self, ip, xs, ys):
        """The three-way fork `getLine:624-631` and `getIrregularProfile:557-563` share.

        Not ij1's — the two methods spell the same nine lines twice and this is one copy, on
        `image_processor.resize`'s reason: what genuinely differs between the two callers is
        the coordinate walk, not the sampler. The fork itself is transcribed exactly:

            notFloat   ip.getInterpolatedPixel(rx, ry)          the stored number, clamped
            rgb        getInterpolatedRGBPixel, masked to 24 bits and smuggled as float bits
            else       ip.getInterpolatedValue(rx, ry)          the calibrated number, zero
                                                                outside, edge-clamped near it

        `notFloat` and `rgb` are both false only for `GRAY32`, so the third arm is the float
        one — which is the arm that reads a **calibration table** and answers 0.0 off the
        image where the first clamps into it.
        """
        if self.not_float:                                       # :624-625
            return java_float(image_processor.get_interpolated_pixel(ip, xs, ys))
        if self.rgb:                                             # :626-628
            packed = image_processor.get_interpolated_rgb_pixel(ip, xs, ys) & 0xFFFFFF
            return packed.astype(np.uint32).view(np.float32)
        return java_float(image_processor.get_interpolated_value(ip, xs, ys))     # :629-630

    def get_line(self, ip, x1, y1, x2, y2, data):
        """getLine, Slicer.java:613-635 — **`Math.round` of the hypotenuse, and no `+1`**.

            int n = (int)Math.round(Math.sqrt(dx*dx + dy*dy));
            if (data==null) data = new float[n];
            double xinc = dx/n, yinc = dy/n;

        So the sampling is `n` steps over a distance of `n`, starting at the first endpoint
        and stopping one step short of the second — the far end is never sampled.

        **`data` is reused across the stack** and its length is the first slice's, which is
        this class's one piece of state that crosses a loop iteration without being reset.
        Harmless here because `dx`/`dy` do not change inside `getSlice`; kept because the
        allocation is what `line.length` means at `:495` and `:498`.

        **The coordinates are accumulated and not multiplied**, and that is a transcription
        of ij1's spelling rather than a measured requirement. `rx += xinc` and `x1 + i*xinc`
        differ in the last bits, and **no case in `reslice-reference.tsv` separates them** — a
        mutant that multiplies moves zero cells, because every sample this table takes is far
        from a `setf` rounding boundary. Written the way ij1 writes it anyway; the input that
        would tell them apart is one where a sample lands on a half, and none of the
        forty-seven clicks builds one. `tests/test_slicer.py`'s `MUTANTS_WORTH` pins the
        decision this method *can* be graded on instead: `:616`'s `Math.round`.
        """
        dx = x2 - x1                                             # :614
        dy = y2 - y1                                             # :615
        n = _int(_java_round(math.sqrt(dx * dx + dy * dy)))      # :616
        if data is None:                                         # :617-618
            data = np.zeros(n, dtype=np.float32)
        xinc = dx / n                                            # :619
        yinc = dy / n                                            # :620
        rx = x1                                                  # :621
        ry = y1                                                  # :622
        xs = np.empty(n, dtype=np.float64)
        ys = np.empty(n, dtype=np.float64)
        for i in range(n):                                       # :623
            xs[i] = rx
            ys[i] = ry
            rx += xinc                                           # :631
            ry += yinc                                           # :632
        data[:n] = self._sample(ip, xs, ys)                      # :624-630
        return data                                              # :634

    def get_ortho_line(self, ip, x1, y1, x2, y2, data):
        """getOrthoLine, Slicer.java:637-662 — integer steps, and **two edges off by one**.

            int n = Math.max(Math.abs(dx), Math.abs(dy));
            int xinc = dx/n;  int yinc = dy/n;
            ...
            else if (checkBounds) data[i] = x1>0&&x1<width&&y1>0&&y1<height?ip.getf(x1,y1):0;

        * `xinc`/`yinc` are **integer** divisions, so a diagonal that reached this method
          would step by a truncated slope. Nothing reaches it diagonally: `ortho` is true only
          for `x1==x2` or `y1==y2`, and one of `dx`/`dy` is then zero.
        * The bounds test is `x1>0`, not `x1>=0`, so **column 0 and row 0 read as 0** whenever
          `checkBounds` is on — and `checkBounds` is on whenever any of the four coordinates
          is outside `[0, w]` / `[0, h]`, which a *Bottom* or *Right* reslice reaches on its
          last output slice (`y1` goes to `r.y - 1`). So the first column of such a slice is
          zeroed, and it is a different zero from the one an out-of-bounds sample gets.
        * The samples are `getf`, the **stored** number — no calibration table and no
          brightness — where `getLine`'s float arm reads `getPixelValue`.

        `width`/`height` are read twice into two pairs of locals (`:639-640`, `:648-649`) and
        the second pair is the one the test uses; they cannot differ.
        """
        w = ip.width                                             # :638
        h = ip.height                                            # :639
        check_bounds = (x1 < 0 or x1 > w or y1 < 0 or y1 > h
                        or x2 < 0 or x2 > w or y2 < 0 or y2 > h)          # :640
        dx = x2 - x1                                             # :641
        dy = y2 - y1                                             # :642
        n = max(abs(dx), abs(dy))                                # :643
        if data is None:                                         # :644-645
            data = np.zeros(n, dtype=np.float32)
        xinc = int(java_int_div(dx, n))                          # :646
        yinc = int(java_int_div(dy, n))                          # :647
        width = ip.width                                         # :648
        height = ip.height                                       # :649
        xs = x1 + xinc * np.arange(n)                            # :650, :658
        ys = y1 + yinc * np.arange(n)                            # :659
        if self.rgb:                                             # :651-653
            packed = _get_pixel(ip, xs, ys) & 0xFFFFFF
            data[:n] = packed.astype(np.uint32).view(np.float32)
        elif check_bounds:                                       # :654-655
            inside = (xs > 0) & (xs < width) & (ys > 0) & (ys < height)
            safe_x = np.clip(xs, 0, width - 1)
            safe_y = np.clip(ys, 0, height - 1)
            data[:n] = np.where(inside, _getf(ip, safe_x, safe_y), 0.0).astype(np.float32)
        else:                                                    # :656-657
            data[:n] = _getf(ip, xs, ys)
        return data                                              # :661

    # ------------------------------------------------------------------ the dialog's arms
    def draw_line(self, x1, y1, x2, y2, imp):
        """drawLine, Slicer.java:664-672 — the yellow preview stripe on the source canvas.

        Renders onto `ic.get_graphics()` when the canvas provides an immediate graphics
        painter, and onto the `imp.overlay` / `ImageCanvas` seam otherwise, using
        `self.line_color` and antialiased screen coordinates `(int)(coord + 0.5)`.
        """
        from pyfiji.ij1 import overlay as overlay_module

        ic = imp.get_canvas()                                    # :665
        if ic is None:                                           # :666-667
            return
        ix1 = _int(x1 + 0.5)                                     # :671
        iy1 = _int(y1 + 0.5)
        ix2 = _int(x2 + 0.5)
        iy2 = _int(y2 + 0.5)
        sx1 = ic.screen_x(ix1) if hasattr(ic, "screen_x") else ix1
        sy1 = ic.screen_y(iy1) if hasattr(ic, "screen_y") else iy1
        sx2 = ic.screen_x(ix2) if hasattr(ic, "screen_x") else ix2
        sy2 = ic.screen_y(iy2) if hasattr(ic, "screen_y") else iy2
        g = ic.get_graphics() if hasattr(ic, "get_graphics") else None  # :668
        if g is not None:
            if hasattr(g, "set_antialias"):
                g.set_antialias(True)                            # :669
            elif hasattr(g, "set_anti_aliased"):
                g.set_anti_aliased(True)
            elif hasattr(g, "set_rendering_hint"):
                g.set_rendering_hint("ANTIALIASING", "ON")
            if hasattr(g, "set_color"):
                g.set_color(self.line_color)                     # :670
            if hasattr(g, "draw_line"):
                g.draw_line(sx1, sy1, sx2, sy2)                  # :671
            return
        preview_roi = roi_module.Roi(
            min(ix1, ix2), min(iy1, iy2), abs(ix2 - ix1), abs(iy2 - iy1),
            type=roi_module.LINE,
            bounds=(float(ix1), float(iy1), float(ix2), float(iy2)),
            stroke_color=self.line_color,
        )
        ovl = imp.overlay
        if ovl is None:
            ovl = overlay_module.Overlay()
            imp.set_overlay(ovl)
        ovl.add(preview_roi)
        if hasattr(ic, "preview_lines"):
            ic.preview_lines.append((sx1, sy1, sx2, sy2, self.line_color))
        imp.repaint_window()

    def text_value_changed(self, event):
        """textValueChanged, Slicer.java:674-676 — `TextListener`, and unreachable.

        `showDialog:305-308` is inside `if (!macroRunning)` and this port attaches nothing
        there, so nothing can deliver the event. Transcribed because the interface is on the class declaration at `:17` and a
        reader who found `updateSize` with no caller would have to guess why.
        """
        self.update_size()                                       # :675

    def item_state_changed(self, event):
        """itemStateChanged, Slicer.java:678-683 — `ItemListener`, and unreachable for the
        same reason. `:679`'s `if (IJ.isMacOSX()) IJ.wait(100)` is false on this platform."""
        self.nointerpolate = self.checkboxes[2].value            # :680-681
        self.update_size()                                       # :682

    def update_size(self):
        """updateSize, Slicer.java:685-696 — reads the live fields and rewrites the label.

        `:686`'s commented-out `inSpacing` read is ij1's own; the live `getSize` call at
        `:693` passes `inputZSpacing` instead, so the *Output size:* estimate uses the
        image's spacing where the message beside it shows the one being typed.
        """
        # `ij.util.Tools.parseDouble(String,double)`, which this tree keeps as the
        # non-throwing copy in `results_table` — `image_properties.py:249-256` is where the
        # three copies are reconciled and which of them throws.
        out_spacing = results_table.parse_double(self.fields[0].text, 0.0)        # :687
        count = 0                                                # :688
        line_selection = len(self.fields) == 2                   # :689
        if line_selection:                                       # :690-693
            count = _int(results_table.parse_double(self.fields[1].text, 0.0))
            if count > 0:
                self.make_polygon(count, out_spacing)
        size = self.get_size(self.input_z_spacing, out_spacing, count)            # :694
        self.message.text = "Output Size: " + size               # :695

    def get_size(self, in_spacing, out_spacing, count):
        """getSize, Slicer.java:698-708 — megabytes, and a colour for the label.

        `message.setForeground(...)` at `:703-704` is a no-op on the path that reaches this
        from `showDialog:304`, because `message` is still null there — it is assigned at
        `:312`, eight statements later. So the red-over-budget colouring is only ever applied
        by `updateSize`, which is the listener arm.

        The free-memory suffix is `MEMORY_DIVERGENCE`'s; see that sentence.
        """
        size = self.get_output_stack_size(in_spacing, out_spacing, count)         # :699
        mem = self.get_available_memory()                        # :700
        available = f" ({mem}MB free)" if mem != -1 else ""      # :701
        # `:702-704` — `if (message!=null) message.setForeground(...)`. See the docstring.
        if size > 0:                                             # :705-706
            return f"{size}MB{available}"
        return f"<1MB{available}"                                # :707-708

    def make_polygon(self, count, out_spacing):
        """makePolygon, Slicer.java:710-730 — the slab preview, and it **replaces the
        selection**.

        Its one caller is `updateSize`, which nothing can deliver an event to — see
        `LISTENER_ABSENT`. Transcribed because it is the half of that absence that
        is not a label: an interactive Reslice of a line selection swaps that line for a
        four-cornered `FREEROI` while the user is still typing, and a scripted one leaves the
        line alone.
        """
        cal = self.imp.calibration                               # :713
        cx = cal.pixel_width                                     # :714
        cy = cal.pixel_height                                    # :715
        xs = [0, 0, 0, 0]
        ys = [0, 0, 0, 0]
        xs[0], ys[0] = _int(self.gx1), _int(self.gy1)            # :716-717
        xs[1], ys[1] = _int(self.gx2), _int(self.gy2)            # :718-719
        dx = self.gx2 - self.gx1                                 # :720
        dy = self.gy2 - self.gy1                                 # :721
        nrm = math.sqrt(dx * dx + dy * dy) / out_spacing         # :722
        x_inc = -(dy / (cx * nrm))                               # :723
        y_inc = dx / (cy * nrm)                                  # :724
        xs[2] = xs[1] + _int(x_inc * count)                      # :725-726
        ys[2] = ys[1] + _int(y_inc * count)
        xs[3] = xs[0] + _int(x_inc * count)                      # :727-728
        ys[3] = ys[0] + _int(y_inc * count)
        # `new PolygonRoi(x, y, 4, PolygonRoi.FREEROI)`, whose box ij1 derives from the
        # vertices (`PolygonRoi.java:570-575`); `Roi.bounds_rect` reads stored fields, so the
        # derivation is written out here.
        preview = roi_module.Roi(min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys),
                                 type=roi_module.FREEROI, xs=tuple(xs), ys=tuple(ys))
        self.imp.roi = preview                                   # :729

    def get_output_stack_size(self, in_spacing, out_spacing, count):
        """getOutputStackSize, Slicer.java:732-755 — **and `:739` is a dead store ij1 ships**.

            if (roi!=null) { Rectangle r = roi.getBounds(); width = r.width; width = r.height; }

        `width` is assigned twice and `height` never, so the product at `:745` is the
        selection's *height* times the **image's** height. See the module docstring; it is
        transcribed rather than repaired.

        `:744`'s test is `type==Roi.RECTANGLE`, so an image with **no** selection — whose type
        is the `0` `:741` computes and which is also `Roi.RECTANGLE` — takes the first arm too.
        The second arm is the line family's, and `:748`'s `gLength*count*stackSize` is why
        `saveLineInfo` runs before the dialog.
        """
        roi = self.imp.roi                                       # :733
        width = self.imp.width                                   # :734
        height = self.imp.height                                 # :735
        if roi is not None:                                      # :736-740
            r = roi.bounds_rect()                                # :737
            width = r[2]                                         # :738
            width = r[3]                                         # :739 — the dead store
        roi_type = roi.type if roi is not None else 0            # :741
        stack_size = self.imp.stack_size()                       # :742
        size = 0.0                                               # :743
        if roi_type == roi_module.RECTANGLE:                     # :744-746
            size = width * height * stack_size                   # :745
            if out_spacing > 0 and not self.nointerpolate:       # :746
                size *= in_spacing / out_spacing
        else:                                                    # :747-748
            size = self.g_length * count * stack_size
        bits = self.imp.bit_depth()                              # :749
        if bits == 16:                                           # :750-753
            size *= 2
        elif bits in (24, 32):
            size *= 4
        return _int(_java_round(size / 1048576.0))               # :754

    def get_available_memory(self):
        """getAvailableMemory, Slicer.java:757-763 — see `MEMORY_DIVERGENCE`.

            long max = IJ.maxMemory();
            if (max==0) return -1;
            long inUse = IJ.currentMemory();
            return (int)((max - inUse + 524288L)/1048576L);

        The `+524288` is a round-to-nearest-megabyte, which no other memory report in ij1
        does. Kept, and so is the `-1` for a zero maximum — `ij.max_memory` answers 0 where
        the platform has no reading, which is the one input on which the two sides agree.
        """
        from pyfiji.ij1 import ij as ij_module

        maximum = ij_module.max_memory()                         # :758
        if maximum == 0:                                         # :759
            return -1
        in_use = ij_module.current_memory()                      # :760
        return _int((maximum - in_use + 524288) // 1048576)      # :761


def _is_ortho(x1: float, y1: float, x2: float, y2: float) -> bool:
    """`Slicer.java:481`, the one statement that decides how a reslice samples.

        boolean ortho = (int)x1==x1&&(int)y1==y1&&x1==x2||y1==y2;

    **Java binds `&&` tighter than `||`**, so this is `((int)x1==x1 && (int)y1==y1 && x1==x2)
    || (y1==y2)` — three conjuncts guarding the *vertical* cut and a bare disjunct admitting
    every *horizontal* one. A reader who supplied the parentheses the layout suggests,
    `((int)x1==x1 && (int)y1==y1) && (x1==x2 || y1==y2)`, would get a different picture out of
    the same click: `tests/test_slicer.py::test_the_mutants_each_move_the_cells_they_own`
    counts how many.

    **Its own method, and that is the seam this module adds.** ij1's expression is one local
    inside a method that also walks a stack and writes a plane, and a decision spelled inside
    a loop cannot be mutated on its own — `z_axis_profiler`'s docstring is where that rule is
    written down. Nothing else is moved: `get_slice` reads this exactly where `:481` reads it.
    """
    return (_int(x1) == x1 and _int(y1) == y1 and x1 == x2) or y1 == y2


def _java_round(value: float) -> int:
    """`Math.round(double)` — **floor of `x + 0.5`**, not Python's banker's rounding.

    `round(0.5)` is 0 in Python and 1 in Java, and `getLine:616` rounds a hypotenuse that
    lands on a half whenever the two endpoints are a diagonal of an odd-sided square.
    `Math.round` of a NaN is 0 and of an infinity saturates; neither reaches here, because
    the argument is a length.
    """
    if value != value:                                           # NaN
        return 0
    return math.floor(value + 0.5)


def _line_int(value: float) -> int:
    """`Line`'s `int` endpoint from its `double` one — `Line.java:362`, `x1=(int)x1d`.

    **Truncation toward zero and not `Math.round`**, which is the opposite of what the
    neighbouring `setIntBounds` does to the same four numbers (`Roi.java:533`, a
    `floor(v+0.5)`). So a line dragged to `x1d = 4.7` reports `x1 == 4` and a bounding box
    starting at 5, and `Slicer` reads the truncated pair at `:350-353` and `:408-411`.

    ADR 0007 keeps one `Roi` class and no `Line` subclass, so the pair ij1 stores as two
    fields is one here and the truncation is applied at every site that reads `line.x1`
    rather than once in a constructor. `roi.line_ends` is the door and
    `scale_dialog.py:106-111` is the refusal that names the class this stands in for.
    """
    return _int(value)


def _get_pixel(plane, xs, ys):
    """`ColorProcessor.getPixel(int,int)`, ColorProcessor.java:186-190 — **0 outside**.

        if (x>=0 && x<width && y>=0 && y<height) return pixels[y*width+x]; else return 0;

    `getOrthoLine:652` calls it without the bounds test the grey arm beside it has, so an
    RGB reslice that walks off the image writes a transparent black where a grey one writes
    the `0.0` its own test produced. The same number, reached two different ways.
    """
    inside = ((xs >= 0) & (xs < plane.width) & (ys >= 0) & (ys < plane.height))
    packed = plane.pixels.astype(np.int64)[np.clip(ys, 0, plane.height - 1),
                                           np.clip(xs, 0, plane.width - 1)]
    return np.where(inside, packed, 0)


def _write_avoid_reslice_interpolation(value: bool) -> None:
    """`Prefs.avoidResliceInterpolation = nointerpolate`, Slicer.java:328.

    ij1 writes a `public static boolean` that `Prefs.saveOptions` packs back into bit 29 at
    quit (`Prefs.java:618`). PyFiji has no such static: the packed word **is** the store, so
    the bit is set in the session-scoped `prefs.OPTIONS` value and a later `Slicer()` reads
    it back through the same `prefs.bit` its field initialiser uses. ADR 0011 rules out the
    disk half in both directions, which is where ij1's `saveOptions` would have gone.

    Reached only from `showDialog`'s `!macroRunning` arm, so it is a statement a click takes
    and no macro-driven one does. It is here rather than inlined because a reader finding `prefs.set(OPTIONS, …)`
    in the middle of a dialog would reasonably ask which preference it was.
    """
    mask = prefs.AVOID_RESLICE_INTERPOLATION_BIT.mask
    word = prefs.get(prefs.OPTIONS)
    prefs.set(prefs.OPTIONS, (word | mask) if value else (word & ~mask))


def _new_image(title, plane):
    """`new ImagePlus(String, ImageProcessor)` over ADR 0007's `Plane`.

    `montage_maker._new_image`'s three lines, and the same reason: the constructor takes the
    processor's colour model and its display range through `setProcessor`
    (`ImagePlus.java:2909-2925`), and both are fields on the `Plane`. `reslice:120` is the
    one caller — the polyline arm, whose output is a single plane rather than a stack.
    """
    from pyfiji.ij1.lut import Lut

    luts = None if plane.palette is None else [Lut(plane.palette, plane.dmin, plane.dmax)]
    imp = image_plus.ImagePlus.from_array(title, plane.pixels, image_type=plane.image_type,
                                          luts=luts)
    if luts is None and plane.dmin is not None:
        imp.set_display_range(plane.dmin, plane.dmax)
    return imp


#: `IJ_Props.txt`'s `stacks10`, whose value is a bare class name with nothing in parentheses —
#: so the argument is `""` and `run("")` is the live path. Nothing in this class reads `arg`:
#: `:52`'s parameter is never mentioned again.
MENU_ROWS = {"Reslice [/]...": ""}                               # stacks10
MENU_COMMAND = Slicer
