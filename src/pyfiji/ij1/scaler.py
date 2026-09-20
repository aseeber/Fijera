"""TRANSCRIPTION — ij/plugin/Scaler.java, and `Image ▸ Scale...`.

One row, 472 lines, and **two different commands wearing one label**
([#379](https://github.com/aseeber/PyFiji/issues/379)). `Create new window` is the whole
fork:

    run(arg)                 :38-72     getImage, showDialog, then one of two doors
      createNewStack(...)    :103-168   a NEW image, built by ImageProcessor.resize
      scale(imp)             :170-214   the CURRENT image, written by ImageProcessor.scale
    showDialog(ip)           :229-393   up to twelve widgets, and an options-string rewrite
    record(...)              :216-227   the script recorder, `Recorder.scriptMode()` only
    textValueChanged(e)      :395-460   the five text fields keeping each other in step
    resize(imp,w,h,d,opts)   :78-101    the static door, for `ImagePlus.resize`

`resize` and `scale` are different methods of `ImageProcessor` with different arithmetic and
a different answer: `resize` gathers the selection into a processor of the new size, and
`scale` writes a scaled copy back into the selection it came from and fills the pixels the
source cannot reach. Measured on one specimen at one pair of factors: the static door answers
a **12×8** image and the in-place door answers a **24×16** image with a 12×8 picture centred
in it (`newstack/half` against `row/single` in the reference). Both are this row.

THE OPTIONS STRING IS REWRITTEN BEFORE THE DIALOG IS BUILT
==========================================================
`showDialog`'s first eighteen lines (`:230-247`) are the only place in this port where a
plugin **edits `Macro.getOptions()` on the way in**:

    if (options.contains(" interpolate"))
        options = options.replaceAll(" interpolate", " interpolation=Bilinear");
    else if (!options.contains(" interpolation="))
        options = options+" interpolation=None";

So a macro that says nothing about interpolation is given **None**, while the same dialog
shown to a human opens on **Bilinear** — `staticInterpolationMethod` is
`ImageProcessor.BILINEAR` at `:23` and `:246` puts it back on the field two lines later,
only for `getNextChoiceIndex` to read the injected token instead. The widget's default and
the value read out of it disagree, on purpose, and the disagreement is not visible anywhere
in the dialog's construction.

`docs/wayfinder/command-effects.tsv:216` is the macro side of that: the recorded cell is
`img.px=d3ad2131>61397cc0; img.roi=0:32,32,16,16>none`, a **nearest-neighbour** half-scale
written in place, and `docs/wayfinder/recorded-defaults.md:108` is the click side — the
Recorder emits `x=0.5 y=0.5 z=1.0 width=8 height=8 depth=17 interpolation=None average
process create`, and the `create` is what sends the click down the other door.

THE STATICS ARE THE DIALOG'S MEMORY, AND TWO OF THEM ARE THE SIZE
=================================================================
Nine of this class's fields are `static` (`:15-27`), so a second click opens on what the
first one left. Two of them are `newWidth` and `newHeight` — a *pixel count* kept between
runs — and `:258-259` reads `newWidth` back as the dialog's opening width, falling through
to the selection's own width only when it is still zero. Nothing resets them, and no
preference holds them, so the opening size of this dialog is a property of the session.
They are module state here for `contrast_enhancer`'s reason: a Python module is the nearest
thing to a Java class body, and `_statics()` below is the reader a reference can assert.

**`zstr` is not among them** (`:17`), which is why a stack's Z field opens at `1.0` on every
click while X and Y open at whatever was typed last.

WHAT THE ROW CANNOT REACH FROM HERE, EACH NAMED RATHER THAN APPROXIMATED
========================================================================
* **`fillWithBackground`** (`:382-388`) needs `Toolbar.getBackgroundColor():957-959` and, for
  an 8-bit image, `ImageProcessor.getBestIndex(Color):248-293` — a nearest-entry search
  over the index colour model. Under macro options the checkbox reads **false**
  (`docs/wayfinder/the-macro-fork.md`), so `bgValue` is `0.0` and the recorded cell is the
  arm that does not ask.
* **`textValueChanged`** (`:395-460`) is five `TextField`s keeping each other in step as a
  human types. `GenericDialog.get_string_fields` exists and the listener does not: nothing
  in this port delivers an AWT `TextEvent`, and the method's whole output is other fields'
  text. `showDialog` below registers nothing and says so at the line that would have.
* **`gd.setSmartRecording(true)`** (`:380`) and `record` (`:216-227`) are the macro
  recorder. `record`'s own first statement is `if (!Recorder.scriptMode()) return;`, so the
  method is inert for every caller this port has.

WHAT THE REFERENCE MEASURED
===========================
`docs/wayfinder/scaler-reference.tsv` is ij1 1.54p answering for itself under `jjs` with no
Fiji running, built by `tools/scaler_reference.js` and diffed cell for cell by
`tools/scaler_survey.py --compare`. Findings in `docs/wayfinder/scaler-rows.md`.
"""
from __future__ import annotations

from pyfiji.ij1 import (composite_image, duplicator, image_processor, image_stack,
                        image_properties, macro, overlay as overlay_module, shortfall)
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import java_round
from pyfiji.ij1.image_processor import BICUBIC, BILINEAR, NONE
from pyfiji.ij1.resizer import Resizer
from pyfiji.ij1.stack_processor import StackProcessor
from pyfiji.ij1.undo import FILTER, Undo
from pyfiji.ij1.window_manager import WindowManager

#: The base, not a narrowing. `tests/test_refusal_hierarchy.py` holds a closed list of the
#: eleven modules that define their own, and this class's three absences are three different
#: mechanisms rather than one problem needing its own sentence.
NotTranscribed = shortfall.NotTranscribed

#: `ImageProcessor.getInterpolationMethods()` (`:1012-1016`), which `:25` reads into an
#: instance field and the dialog offers at `:313`. Re-exported from `image_processor` rather
#: than spelled again, so the choice's items and `INTERPOLATION_METHODS[index]` cannot drift.
METHODS = image_processor.INTERPOLATION_METHODS

# --------------------------------------------------------------------------- the statics
# `:15-27`, in the order the class declares them. Every one is `private static`; the four
# instance fields that look like these (`zstr`, `interpolationMethod`, `newDepth`,
# `doZScaling`) live on `Scaler` below, and the split is load-bearing — see the module
# docstring's second section.

#: `:15-16` — `"0.5"` and `"0.5"`, the strings and not the numbers. `showDialog` parses them
#: at `:261-262` and writes them back at `:327-328`, so a click that typed `-` leaves `-`
#: here and the next click opens with the width fields driving instead.
_xstr = "0.5"
_ystr = "0.5"

#: `:18` — `static int newWidth, newHeight`, so both start at Java's `0`. Read at `:258` as
#: the dialog's opening width, which is the module docstring's second finding.
_new_width = 0
_new_height = 0

#: `:21-22` — both `true`, and both read **false** under macro options, because
#: `GenericDialog.getNextBoolean` discards the checkbox's state when a key is absent
#: (`docs/wayfinder/the-macro-fork.md`). So ij1's two most consequential defaults are exactly
#: the two the reference arm cannot see.
_average_when_downsizing = True
_new_window = True

#: `:23` — `ImageProcessor.BILINEAR`. Written back at `:391` **only when a human drove**, so
#: a macro can never move it and the next click opens where the last human left it.
_static_interpolation_method = BILINEAR

#: `:26-27` — `false` and `true`.
_fill_with_background = False
_process_stack = True


def _statics() -> dict:
    """The nine class statics, for a reference to assert rather than a transcription to
    claim. `contrast_enhancer.g_saturated` is the precedent and the reason is the same: a
    field initialiser is a measurable fact about ij1 and a Python assignment is not."""
    return {"xstr": _xstr, "ystr": _ystr,
            "newWidth": _new_width, "newHeight": _new_height,
            "averageWhenDownsizing": _average_when_downsizing,
            "newWindow": _new_window,
            "staticInterpolationMethod": _static_interpolation_method,
            "fillWithBackground": _fill_with_background,
            "processStack": _process_stack}


def _reset_statics() -> None:
    """Put the nine back at their field initialisers.

    **ij1 has no such method, and that is the finding it exists for.** A JVM that has run
    this command once cannot be returned to a JVM that has not, so a sweep of `showDialog`
    measures the *session* unless it resets between cases — `tools/scaler_reference.js` does
    it by reflection over the same seven names, and `tools/scaler_survey.py --compare` joins
    the two. Nothing in `src/` calls this; it is the test seam and it is named as one.
    """
    global _xstr, _ystr, _new_width, _new_height, _average_when_downsizing
    global _new_window, _static_interpolation_method, _fill_with_background, _process_stack

    _xstr, _ystr = "0.5", "0.5"
    _new_width = _new_height = 0
    _average_when_downsizing = True
    _new_window = True
    _static_interpolation_method = BILINEAR
    _fill_with_background = False
    _process_stack = True


class Scaler:
    """`Scaler implements PlugIn, TextListener, FocusListener` (`:13`).

    **A `PlugIn` and not a `PlugInFilter`**, so `executer` calls `run(arg)` directly and no
    `PlugInFilterRunner` is involved — which is why this row meets no *Process Stack?* box
    and asks its own `Process entire stack` question at `:319` instead.

    The two listener interfaces are the module docstring's second absence. They are
    implemented on the plugin itself, so ij1's dialog holds a reference to the running
    command; nothing here registers them and `_show_dialog` says so at the line that would.
    """

    def __init__(self):
        #: `:17` — an **instance** field where `xstr` and `ystr` are static, so the Z field
        #: opens at `1.0` on every click.
        self.zstr = "1.0"
        #: `:20`, `:18`
        self.do_z_scaling = False
        self.new_depth = 0
        #: `:24` — `staticInterpolationMethod` copied onto the instance at construction.
        self.interpolation_method = _static_interpolation_method
        #: `:28`
        self.xscale = self.yscale = self.zscale = 0.0
        #: `:29` — *"Untitled"*, replaced at `:321` by the unique name of the source.
        self.title = "Untitled"
        #: `:31`
        self.bg_value = 0.0
        #: `:34` — the processor's ROI rectangle, read once at `:257` and used by six later
        #: statements. A `Plane` carries no ROI, so this is the `(x, y, w, h)` tuple
        #: `image_processor.set_roi` answers with.
        self.r = None
        #: `:36`
        self.old_depth = 0
        #: `:14`
        self.imp = None

    def run(self, arg):
        """Scaler.run, Scaler.java:38-72 — the row.

            imp = IJ.getImage();
            Roi roi = imp.getRoi();
            ImageProcessor ip = imp.getProcessor();
            if (roi!=null && !roi.isArea()) ip.resetRoi();
            if (!showDialog(ip)) return;
            doZScaling = newDepth>0 && newDepth!=oldDepth;
            if (doZScaling) { newWindow = true; processStack = true; }
            if ((ip.getWidth()>1 && ip.getHeight()>1) || newWindow)
                ip.setInterpolationMethod(interpolationMethod);
            else
                ip.setInterpolationMethod(ImageProcessor.NONE);
            ip.setBackgroundValue(bgValue);

        **The one-pixel guard at `:51` is a disjunction and the `newWindow` half wins.**
        A 1×N image scaled into a new window keeps the chosen method, which is exactly the
        input `ImageProcessor.resize` sends to `resizeLinearly` — the method this port
        refuses by name. Scaled in place it is forced to `NONE`, because
        `ImageProcessor.scale` has no such path and would read off the end of a one-row
        array. So the guard is not about interpolation quality; it is ij1 steering the
        degenerate image away from the arm that cannot take it, and only on one of the two
        doors.

        **`setBackgroundValue` runs on every click** (`:55`), including the clicks where
        `fillWithBackground` left `bgValue` at `0.0` — which is what makes
        `ByteProcessor.scale:903`'s inverted-LUT rule unreachable from this row. That
        sentence is `image_processor.scale`'s and this is its call site.

        `imp.startTiming()` (`:56`) and `IJ.showProgress(1.0)` (`:70`) are the clock and the
        progress bar. `record` (`:71`) is inert without a script recorder — the module
        docstring's third absence — and is called here rather than skipped, so the shape of
        `run` is ij1's.
        """
        global _new_window, _process_stack

        self.imp = IJ.get_image()                               # :39
        if self.imp is None:                                    # `get_image`'s divergence
            return
        imp = self.imp
        roi = imp.roi                                           # :40
        ip = imp.processor()                                    # :41
        # `:42-43` — `if (roi!=null && !roi.isArea()) ip.resetRoi()`. `getProcessor` has
        # already installed the image's ROI under exactly the same test
        # (`ImagePlus.java:1120-1125`), so ij1's two statements are one rule and
        # `duplicator._processor_roi` is where this port spells it.
        rect = duplicator._processor_roi(imp)
        if not self._show_dialog(ip, rect):                     # :44-45
            return
        self.do_z_scaling = self.new_depth > 0 and self.new_depth != self.old_depth   # :46
        if self.do_z_scaling:                                   # :47
            _new_window = True                                  # :48
            _process_stack = True                               # :49
        if (ip.width > 1 and ip.height > 1) or _new_window:     # :51
            method = image_processor.set_interpolation_method(self.interpolation_method)
        else:                                                   # :53-54
            method = image_processor.set_interpolation_method(NONE)
        # `:55` — `ip.setBackgroundValue(bgValue)`, which `_show_dialog` has just computed
        # into `self.bg_value`. A `Plane` carries no background (`image_processor.scale`'s
        # third section), so the field stays here and travels as that function's last
        # argument; the setter's effect is that it is set **at all**, which is what makes
        # `ByteProcessor.scale:903`'s inverted-LUT rule unreachable from this row.
        if _new_window and imp.stack_size() > 1 and _process_stack:                   # :58
            imp2 = self._create_new_stack(imp, ip, rect, method,                      # :59
                                          _new_width, _new_height, self.new_depth)
            if imp2 is not None:                                # :60
                imp2.show()                                     # :61
                imp2.changes = True                             # :62
        else:
            self._scale(imp, rect, method)                      # :65
        IJ.show_progress(1.0)                                   # :70
        self.record(imp, _new_width, _new_height, self.new_depth,                     # :71
                    self.interpolation_method)

    # ------------------------------------------------------------------ the two doors

    def _create_new_stack(self, imp, ip, rect, method, new_width, new_height, new_depth):
        """Scaler.createNewStack, Scaler.java:103-168 — the arm a click takes.

        Eleven statements of bookkeeping around one call. The call is
        `ip1.resize(newWidth, newHeight, averageWhenDownsizing)`
        (`ImageProcessor.java:2318-2343`, this port's `image_processor.resize_averaging`),
        and everything else is what the new image inherits.

        **The crop is decided against the *image's* width and the resize against the ROI's**
        (`:108`). `crop` is true whenever the selection is not the whole image, and then each
        slice is cropped to it *before* being resized — so a selection makes this door
        produce an image of the selection, where the other door writes into the selection and
        leaves the rest of the image alone. Same dialog, same numbers, two different outputs.

        **`method` is forced to `NONE` for a one-pixel-wide or one-pixel-high image**
        (`:116-117`), a second time and on a different field from `run`'s `:51-54`. `run`
        set the *processor's* method and this sets the *local*, so the two guards do not
        share a statement and a reader checking only one of them gets the wrong answer for a
        1×N image in a new window.

        **The calibration is divided and the origin is multiplied** (`:136-141`).
        `pixelWidth *= 1.0/xscale` makes each pixel bigger when the image shrinks, and
        `xOrigin *= xscale` moves the origin with the pixels — opposite directions, one line
        apart, and both correct.

        `virtualStack` (`:111`, `:133-134`) restores the display range because
        `ImageStack.getProcessor` on a virtual stack re-derives it per slice. PyFiji's stacks
        are arrays and `image_stack.Stack.is_virtual` answers false for every one this port
        builds, so the branch is transcribed and never taken.
        """
        n_slices = imp.stack_size()                             # :104
        x, y, roi_width, roi_height = image_processor.set_roi(ip, rect)                # :107
        crop = roi_width != imp.width or roi_height != imp.height                      # :108
        stack1 = image_stack.stack_of(imp)                      # :109
        stack2 = image_stack.Stack(new_width, new_height, ip.image_type)               # :110
        virtual_stack = stack1.is_virtual()                     # :111
        minimum, maximum = imp.display_range()                  # :112-113
        if imp.width == 1 or imp.height == 1:                   # :116
            method = NONE                                       # :117
        for i in range(1, n_slices + 1):                        # :118
            IJ.show_status(f"Scale: {i}/{n_slices}")            # :119
            ip1 = stack1.get_processor(i)                       # :120
            label = stack1.get_slice_label(i)                   # :121
            slice_rect = rect
            if crop:                                            # :122
                ip1 = image_processor.crop(ip1, (x, y, roi_width, roi_height))   # :123-124
                slice_rect = None
            ip2 = image_processor.resize_averaging(ip1, new_width, new_height,   # :127
                                                   _average_when_downsizing,
                                                   slice_rect, method)
            if ip2 is not None:                                 # :128
                stack2.add_slice_processor(ip2, label)          # :129
            IJ.show_progress(i / n_slices)                      # :130
        imp2 = duplicator.create_image_plus(imp, self.title, stack2)   # :106 and :132
        if virtual_stack:                                       # :133
            imp2.set_display_range(minimum, maximum)            # :134
        cal = imp2.calibration                                  # :135
        if cal.scaled():                                        # :136
            cal.pixel_width *= 1.0 / self.xscale                # :137
            cal.pixel_height *= 1.0 / self.yscale               # :138
        cal.x_origin *= self.xscale                             # :140
        cal.y_origin *= self.yscale                             # :141
        ovl = imp.overlay                                       # :142
        if ovl is not None and not imp.get_hide_overlay() and not self.do_z_scaling:   # :143
            ovl = overlay_module.duplicate(ovl)                 # :144
            # `:145-147` — `imp.getProcessor().getRoi()` is a rectangle and never null, so
            # the test is always true and the crop always runs. Transcribed as the crop it
            # is, with the null test named rather than reproduced as a branch that cannot
            # take its other arm.
            ovl = overlay_module.crop_rect(ovl, (x, y, roi_width, roi_height))
            imp2.set_overlay(overlay_module.scale(ovl, self.xscale, self.yscale))      # :148
        IJ.show_progress(1.0)                                   # :150
        dim = imp.dimensions()                                  # :151
        imp2.set_dimensions(dim[2], dim[3], dim[4])             # :152
        if imp.composite:                                       # :153
            # `new CompositeImage(imp2, ((CompositeImage)imp).getMode())` — ij1 replaces
            # `imp2` with a subclass instance; PyFiji has no subclass and
            # `composite_image.wrap` returns the image it was handed, which is that module's
            # own recorded divergence.
            composite_image.wrap(imp2, imp.display_mode)        # :154
            composite_image.copy_luts(imp2, imp)                # :155
        if imp.is_hyperstack():                                 # :157
            imp2.open_as_hyperstack = True                      # :158
        if self.do_z_scaling:                                   # :159
            old_size = imp2.stack_size()                        # :160
            resizer = Resizer()                                 # :161
            resizer.set_average_when_downsizing(_average_when_downsizing)              # :162
            imp2 = resizer.z_scale(imp2, new_depth, self.interpolation_method)         # :163
            cal = imp2.calibration                              # :164
            cal.z_origin *= imp2.stack_size() / old_size        # :165
        return imp2                                             # :167

    def _scale(self, imp, rect, method):
        """Scaler.scale, Scaler.java:170-214 — the arm the reference recorded.

        Three arms under one name, and the commented-out `resize` above them at `:92` is the
        author saying so:

            newWindow                      -> a new image, through ImageProcessor.resize
            processStack && stackSize>1    -> every slice, through StackProcessor.scale
            otherwise                      -> this slice, through ImageProcessor.scale

        **The `newWindow` arm here is not `createNewStack`.** `run` sends a *stack* with
        *Process entire stack* ticked to `createNewStack` and everything else here, so this
        first branch is the single-slice new-window case — and it goes through `resize` with
        the same `averageWhenDownsizing` and no crop, because `resize`'s own ROI does the
        cropping.

        **The overlay is cropped to the current slice by a `void` method** (`:187`).
        `Overlay.crop(int,int)` renumbers what survives to position 1 and deletes the rest,
        in place, and the result of the *next* crop is what is assigned. So a ROI belonging
        to slice 7 is gone from the copy and a ROI with no position at all survives — the
        `position>0` gate in `overlay.crop_slices`.

        **`snapshot()` then `setSnapshotCopyMode(true)`** (`:204-208`) is the in-place arm's
        whole preparation: it arms Undo and, on the next statement, hands
        `ImageProcessor.scale` the snapshot array as its source instead of a second copy.
        `image_processor.scale`'s fourth note is what that costs, which is nothing.

        `imp.updateAndDraw()` (`:211`) and `imp.trimProcessor()` (`:195-196`) are the
        repaint and the memory release; `Plane` is immutable and PyFiji redraws from the
        model, so both are the window's business rather than this method's.
        """
        ip = imp.processor()                                    # :171
        if _new_window:                                         # :172
            x, y, roi_width, roi_height = image_processor.set_roi(ip, rect)            # :173
            ip2 = image_processor.resize_averaging(ip, _new_width, _new_height,        # :175
                                                   _average_when_downsizing, rect, method)
            imp2 = duplicator.create_image_plus(imp, self.title, ip2)                  # :174
            cal = imp2.calibration                              # :176
            if cal.scaled():                                    # :177
                cal.pixel_width *= 1.0 / self.xscale            # :178
                cal.pixel_height *= 1.0 / self.yscale           # :179
            cal.x_origin *= self.xscale                         # :181
            cal.y_origin *= self.yscale                         # :182
            ovl = imp.overlay                                   # :183
            if ovl is not None and not imp.get_hide_overlay():  # :184
                ovl = overlay_module.duplicate(ovl)             # :185
                slice_number = imp.current_slice                # :186
                overlay_module.crop_slices(ovl, slice_number, slice_number)            # :187
                ovl = overlay_module.crop_rect(ovl, (x, y, roi_width, roi_height))     # :190
                ovl = overlay_module.scale(ovl, self.xscale, self.yscale)              # :191
                imp2.set_overlay(ovl)                           # :192
            imp2.show()                                         # :194
            imp2.changes = True                                 # :197
            return
        stack = image_stack.stack_of(imp)
        if _process_stack and imp.stack_size() > 1:             # :199
            Undo.reset()                                        # :200
            sp = StackProcessor(stack, ip)                      # :201
            sp.scale(self.xscale, self.yscale, self.bg_value, rect, method)            # :202
        else:
            # `ip.snapshot()` (`:204`), `setSnapshotCopyMode(true)` (`:206`) and its `false`
            # (`:208`) are the aliasing described above; `Plane` is frozen, so the snapshot
            # is the plane that goes in and the scaled copy is the plane that comes out.
            Undo.setup(FILTER, imp)                             # :205
            scaled = image_processor.scale(ip, self.xscale, self.yscale, rect,         # :207
                                           method, self.bg_value)
            # ij1 writes through `pixels`, which is the current slice's own array; so does
            # this, for `StackProcessor.scale`'s reason. `set_processor` would replace a
            # 17-slice stack with a single image.
            stack.get_pixels(imp.current_slice)[...] = scaled.pixels
        imp.delete_roi()                                        # :210
        imp.changes = True                                      # :212

    # ------------------------------------------------------------------ the static door

    @staticmethod
    def resize(imp, dst_width, dst_height, dst_depth, options):
        """Scaler.resize(ImagePlus,int,int,int,String), Scaler.java:78-101 — **static**.

            Scaler scaler = new Scaler();
            if (options.contains("none"))    scaler.interpolationMethod = NONE;
            if (options.contains("bicubic")) scaler.interpolationMethod = BICUBIC;
            if (scaler.xscale==0) { scaler.xscale = (double)dstWidth/imp.getWidth(); ... }
            ...
            return scaler.createNewStack(imp, ip, dstWidth, dstHeight, dstDepth);

        `ImagePlus.resize` is the caller and `record` (`:226`) is what writes that call into
        a script, so this is the door a recorded macro takes on replay — a **different**
        entry point from the one the click took, with the dialog and its widgets gone.

        **Three things a reader would expect and does not get.** `bilinear` is not tested
        for, because the fresh `Scaler`'s field is already `staticInterpolationMethod`
        (`:24`) and whatever a human last chose therefore leaks into a scripted call. The
        `if (scaler.xscale==0)` guard at `:86` is always true on a fresh instance, so the
        three scale factors are always derived from the destination size. And
        `processStack` is computed at `:91` and **never read** — `createNewStack` loops the
        whole stack regardless, so `"slice"` in the options string changes nothing.

        `zscale = (double)dstDepth/imp.getStackSize()` (`:89`) is a division that
        `createNewStack` does not use either; `doZScaling` is `dstDepth!=1` (`:97`), a test
        against the literal 1 rather than against the source's depth, so `resize(imp,w,h,1)`
        never z-scales and `resize(imp,w,h,n)` on an n-slice stack always does.
        """
        global _process_stack

        if options is None:                                     # :79-80
            options = ""
        scaler = Scaler()                                       # :81
        if "none" in options:                                   # :82
            scaler.interpolation_method = NONE                  # :83
        if "bicubic" in options:                                # :84
            scaler.interpolation_method = BICUBIC               # :85
        if scaler.xscale == 0:                                  # :86
            scaler.xscale = dst_width / imp.width               # :87
            scaler.yscale = dst_height / imp.height             # :88
            scaler.zscale = dst_depth / imp.stack_size()        # :89
        ip = imp.processor()                                    # :94
        rect = duplicator._processor_roi(imp)                   # :93, :95-96
        scaler.do_z_scaling = dst_depth != 1                    # :97
        if scaler.do_z_scaling:                                 # :98
            # `scaler.processStack = true` writes the **static** (`:27`), so a scripted
            # `imp.resize(w, h, d)` leaves the next click's *Process entire stack* box
            # ticked. Transcribed as the global it is.
            _process_stack = True                               # :99
        return scaler._create_new_stack(imp, ip, rect, scaler.interpolation_method,
                                        dst_width, dst_height, dst_depth)              # :100

    @staticmethod
    def record(imp, w2, h2, d2, method):
        """Scaler.record, Scaler.java:216-227 — *"the script recorder, and nothing else"*.

            if (!Recorder.scriptMode()) return;

        The first statement is the whole method for every caller this port has: PyFiji has
        no `ij.plugin.frame.Recorder` window, so `scriptMode()` is false and this returns
        having done nothing. It is called from `run` rather than elided, because the call is
        one of `run`'s thirteen statements and a transcription that dropped it would be
        describing a shorter method.

        The line it would have written is
        `imp = imp.resize(w, h[, d], "none"|"bilinear"|"bicubic");`, and the depth is
        included only when it differs from the source's stack size (`:226`) — so a replay of
        a recorded scale takes `resize` above with `dstDepth` absent, which is `1`, which is
        the literal `doZScaling` tests against.
        """
        return None

    # ------------------------------------------------------------------ the dialog

    def _show_dialog(self, ip, rect):
        """Scaler.showDialog, Scaler.java:229-393 — up to twelve widgets and an options rewrite.

        The rewrite (`:230-247`) is the module docstring's first section. What follows it is
        ordinary, with four things worth naming:

        **The width and height defaults are computed twice and the second one wins.**
        `:258-260` sets `width` from the static and `height` from the aspect ratio; `:264-266`
        then overwrites both from `xscale`/`yscale` when the two strings parse. They are only
        the *widgets'* values, and under macro options the widgets' values are what
        `getNextString` returns — so a macro with no `width=` key gets a width derived from
        `xstr`, which is `"0.5"` until a human types something else.

        **`height` at `:260` is `(int)Math.round(width*r.height/r.width)`**, an integer
        `width` promoted by the division. For a zero-width ROI that is a division by zero;
        `set_roi` answers `0,0,0,0` for a selection wholly outside the image, and the dialog
        is reached with it, so the arm exists — ij1 gets `NaN` and `Math.round(NaN)` is `0`.
        Python raises instead, which is why the guard below is spelled out.

        **The five text listeners (`:294-311`) are not registered.** `get_string_fields` is
        here and the `TextField` is not; the module docstring's second absence is what would
        have gone in this method and the loop is left as the comment at that line.

        **`newWidth`/`newHeight` are settled by four branches** (`:336-347`), of which the
        third and fourth are the same test written twice — `newHeight!=0 && newWidth==0`
        appears at `:342` and is already covered by `:338`'s `wstr.equals("0")` for every
        string that parsed to zero. Transcribed as the four branches, because the pair that
        overlaps is not the pair a reader would guess.
        """
        global _xstr, _ystr, _new_width, _new_height, _fill_with_background
        global _average_when_downsizing, _process_stack, _new_window
        global _static_interpolation_method

        imp = self.imp
        options = macro.get_options()                           # :230
        is_macro = options is not None                          # :231
        if is_macro:                                            # :232
            if " interpolate" in options:                       # :233
                options = options.replace(" interpolate", " interpolation=Bilinear")   # :234
            elif " interpolation=" not in options:              # :235
                options = options + " interpolation=None"       # :236
            if "width=" in options and " height=" in options:   # :237
                _xstr = "-"                                     # :238
                _ystr = "-"                                     # :239
                self.zstr = "-" if " depth=" in options else "1.0"                     # :240-243
            macro.set_options(options)                          # :245
            self.interpolation_method = BILINEAR                # :246
        bit_depth = imp.bit_depth()                             # :248
        stack_size = imp.stack_size()                           # :249
        is_stack = stack_size > 1                               # :250
        self.old_depth = stack_size                             # :251
        if is_stack and not is_macro:                           # :252
            _xstr = _ystr = "1.0"                               # :253-254
            self.zstr = "1.0"                                   # :255
        self.r = image_processor.set_roi(ip, rect)              # :257
        r_width, r_height = self.r[2], self.r[3]
        width = _new_width                                      # :258
        if width == 0:                                          # :259
            width = r_width
        # `:260` — `(int)Math.round(((double)width*r.height/r.width))`. A zero-width
        # rectangle is `0.0/0.0` in Java, which is `NaN`, and `Math.round(NaN)` is `0`;
        # Python's `/` raises, so the division that cannot happen is written as the answer
        # ij1 reaches rather than as a branch ij1 does not have.
        height = java_round(width * r_height / r_width) if r_width != 0 else 0
        self.xscale = image_properties.parse_double(_xstr, 0.0)                        # :261
        self.yscale = image_properties.parse_double(_ystr, 0.0)                        # :262
        self.zscale = 1.0                                       # :263
        if self.xscale != 0.0 and self.yscale != 0.0:           # :264
            width = java_round(r_width * self.xscale)           # :265
            height = java_round(r_height * self.yscale)         # :266
        else:                                                   # :267-270
            _xstr = "-"
            _ystr = "-"
        gd = GenericDialog("Scale")                             # :271
        gd.add_string_field("X Scale:", _xstr)                  # :272
        gd.add_string_field("Y Scale:", _ystr)                  # :273
        if is_stack:                                            # :274
            gd.add_string_field("Z Scale:", self.zstr)          # :275
        gd.set_insets(5, 0, 5)                                  # :276
        gd.add_string_field("Width (pixels):", str(width))      # :277
        gd.add_string_field("Height (pixels):", str(height))    # :278
        if is_stack:                                            # :279
            label = "Depth (images):"                           # :280
            if imp.is_hyperstack():                             # :281
                slices = imp.n_slices                           # :282
                frames = imp.n_frames                           # :283
                if slices == 1 and frames > 1:                  # :284
                    label = "Depth (frames):"                   # :285
                    self.old_depth = frames                     # :286
                else:                                           # :287-290
                    label = "Depth (slices):"
                    self.old_depth = slices
            gd.add_string_field(label, str(self.old_depth))     # :292
        # `:294-311` registers a `TextListener` and a `FocusListener` on each of the five or
        # six fields `gd.get_string_fields()` returns, and keeps `xField`, `yField`, `zField`,
        # `widthField`, `heightField` and `depthField` so `textValueChanged` can write into
        # them. The module docstring's second absence: this port has the getter and no event
        # to deliver, so the fields are not held and `fieldWithFocus` (`:312`) has no subject.
        gd.add_choice("Interpolation:", METHODS,                # :313
                      METHODS[self.interpolation_method])
        if bit_depth in (8, 24):                                # :314
            gd.add_checkbox("Fill with background color", _fill_with_background)       # :315
        gd.add_checkbox("Average when downsizing", _average_when_downsizing)           # :316
        hyperstack = imp.is_hyperstack() or imp.composite       # :317
        if is_stack and not hyperstack:                         # :318
            gd.add_checkbox("Process entire stack", _process_stack)                    # :319
        gd.add_checkbox("Create new window", _new_window)       # :320
        self.title = WindowManager.get_unique_name(imp.title)   # :321
        gd.set_insets(10, 0, 0)                                 # :322
        gd.add_string_field("Title:", self.title, 12)           # :323
        gd.show_dialog()                                        # :324
        if gd.was_canceled:                                     # :325
            return False                                        # :326
        _xstr = gd.get_next_string()                            # :327
        _ystr = gd.get_next_string()                            # :328
        self.xscale = image_properties.parse_double(_xstr, 0.0)                        # :329
        self.yscale = image_properties.parse_double(_ystr, 0.0)                        # :330
        if is_stack:                                            # :331
            self.zstr = gd.get_next_string()                    # :332
            self.zscale = image_properties.parse_double(self.zstr, 0.0)                # :333
        wstr = gd.get_next_string()                             # :335
        _new_width = java_round(image_properties.parse_double(wstr, 0))                # :336
        _new_height = java_round(                               # :337
            image_properties.parse_double(gd.get_next_string(), 0))
        if _new_height != 0 and wstr in ("-", "0"):             # :338
            _new_width = java_round(_new_height * r_width / r_height)                  # :339
        elif _new_width != 0 and _new_height == 0:              # :340
            _new_height = java_round(_new_width * r_height / r_width)                  # :341
        elif _new_height != 0 and _new_width == 0:              # :342
            _new_width = java_round(_new_height * r_width / r_height)                  # :343
        if _new_width == 0 or _new_height == 0:                 # :344
            IJ.error("Scaler", "Width or height is 0")          # :345
            return False                                        # :346
        if self.xscale > 0.0 and self.yscale > 0.0:             # :348
            _new_width = java_round(r_width * self.xscale)      # :349
            _new_height = java_round(r_height * self.yscale)    # :350
        if is_stack:                                            # :352
            self.new_depth = java_round(                        # :353
                image_properties.parse_double(gd.get_next_string(), 0))
            if self.zscale > 0.0:                               # :354
                n_slices = stack_size                           # :355
                if imp.is_hyperstack():                         # :356
                    slices = imp.n_slices                       # :357
                    frames = imp.n_frames                       # :358
                    n_slices = frames if slices == 1 and frames > 1 else slices        # :359-362
                self.new_depth = java_round(n_slices * self.zscale)                    # :364
        self.interpolation_method = gd.get_next_choice_index()  # :367
        if bit_depth in (8, 24):                                # :368
            _fill_with_background = gd.get_next_boolean()       # :369
        _average_when_downsizing = gd.get_next_boolean()        # :370
        if is_stack and not hyperstack:                         # :371
            _process_stack = gd.get_next_boolean()              # :372
        if hyperstack:                                          # :373
            _process_stack = True                               # :374
        _new_window = gd.get_next_boolean()                     # :375
        if self.xscale == 0.0:                                  # :376
            self.xscale = _new_width / r_width                  # :377
            self.yscale = _new_height / r_height                # :378
        # `gd.setSmartRecording(true)` (`:380`) is the macro recorder, which this port has
        # no window for -- the module docstring's third absence, and `record` above is the
        # other half of it.
        self.title = gd.get_next_string()                       # :381
        if _fill_with_background:                               # :382
            raise NotTranscribed(
                "Scaler.showDialog:382-388 reads the background colour out of "
                "ij.gui.Toolbar.getBackgroundColor:957-959 and, for an 8-bit image, turns "
                "it into an index with ImageProcessor.getBestIndex:248-293 -- a nearest-entry "
                "search over the IndexColorModel. Only the Fill with background color box "
                "reaches it, and GenericDialog.getNextBoolean reads every checkbox false "
                "under macro options, so no reference cell can")
        self.bg_value = 0.0                                     # :389
        if not is_macro:                                        # :390
            _static_interpolation_method = self.interpolation_method                   # :391
        return True                                             # :392


#: The one row. **`Menus.java:184`, not `IJ_Props.txt`** -- `addPlugInItem(image,
#: "Scale...", "ij.plugin.Scaler", KeyEvent.VK_E, false)`, so the label is built into the
#: Image menu with a shortcut and carries no argument, which is `run("")`.
#:
#: **The trailing space matters and this label has none.** `Edit ▸ Selection ▸ Scale... `
#: is `ij.plugin.RoiScaler` and ij1 disambiguates the pair with a trailing space on the
#: selection one (`docs/wayfinder/imagej1-ui-inventory.md:301`); `roi_scaler.py` claims
#: that label and this module claims this one.
MENU_ROWS = {
    "Scale...": "",                                          # Menus.java:184
}
MENU_COMMAND = Scaler
