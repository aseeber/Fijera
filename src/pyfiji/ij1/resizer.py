"""TRANSCRIPTION — ij/plugin/Resizer.java, whole.

411 lines, **two** menu rows, and ij1's own class comment names both: *"This plugin
implements the Edit/Crop and Image/Adjust/Size commands"* (`:12`) — a comment that is one
menu out of date, because `Crop` has been in `Image` since long before 1.54p.

    Image ▸ Crop              ij.plugin.Resizer("crop")   menus.py:3279, Ctrl+Shift+X
    Image ▸ Adjust ▸ Size...  ij.plugin.Resizer           IJ_Props.txt:126

for [#377](https://github.com/aseeber/PyFiji/issues/377). Both rows run, the class declares
no mechanism, and no Fiji was launched to answer them. Findings:
`docs/wayfinder/resizer-rows.md`.

THE TWO ROWS' RECORDED CELLS ARE THE SAME PIXELS AND DIFFER IN ONE TERM
======================================================================
`docs/wayfinder/command-effects.tsv:160` (`Size...`) and `:213` (`Crop`) were both taken on
ADR 0014's two specimens, whose precondition carries a **16x16 rectangular selection at
(32,32)** and a one-rectangle overlay at `4,4,8,8`:

    a  64x64x17 8-bit    img.px=d3ad2131>47619af4   img.w=64>16  img.h=64>16
    b  96x64x16 16-bit   img.px=95e1f19c>7015b643   img.w=96>16  img.h=64>16

**Both rows record the same output digest on the same specimen.** That is not a coincidence
and it is the shortest description of this class: `Crop` resizes the selection to its own
size with `NONE` (`:70-74`), and `Size...`'s *default* click on a stack resizes it to its own
size too — `:81-84` forces the width and height fields back to `origWidth`/`origHeight` for
any stack, and `origWidth` is the **selection's** width (`:44-45` reads `ip.getRoi()`). So
the recorded arm of `Size...` is a crop as well, arriving through
`ImageProcessor.resize(w,h)`'s `roiWidth==dstWidth` shortcut into the same `crop()`.

The term that separates them is the overlay:

    Size...   img.ovl=1;0:4,4,8,8 > 1;2:4,4,8,8      type 0 -> type 2, same box
    Crop      img.ovl=1;0:4,4,8,8 > 0                the overlay emptied

`:174-177` scales the overlay by `newWidth/origWidth` — 1.0 here — through
`RoiScaler.scale`, which **returns a POLYGON for a RECTANGLE** (`roi_scaler`'s docstring is
that finding). `:168-173` crops it to the selection's bounds instead, and `4,4,8,8` does not
intersect `32,32,16,16`, so `Overlay.crop` keeps nothing. One measurement, two rows, one
differing term — and it is the term that made `roi_scaler` and `overlay.scale` part of this
ticket.

WHAT THE ROW NEEDED THAT PYFIJI DID NOT HAVE
============================================
`ImageProcessor.resize` in all its arms (`image_processor.resize` /
`resize_averaging`), `DownsizeTable` (`downsize_table`), `FloatProcessor.downsize`,
`StackProcessor.resize`, `RoiScaler.scale`, `Overlay.scale`, `Undo.saveOverlay` and
`ImagePlus.okToDeleteRoi`. Seven of the eight are graded by reading; the eighth,
`okToDeleteRoi`, is a `return true` for everything but a point selection.

**Nothing measured reaches the interpolation arithmetic**, which is worth stating plainly
rather than leaving to be discovered: both recorded cells resize a selection to its own size,
so `DownsizeTable`, the bilinear gather and the whole averaging path are transcribed against
the *source* and not against a cell. `tests/test_resizer.py` §4 grades them the only other
way available to this session — a reading, statement by statement, with the four places a
careful reader would write something else pinned by tests. No `jjs` was run: the
interpreter in the bundled JRE is outside this session's reach, so the purpose-built
reference the specimen-dependent tier owes was bought by reading, exactly as
[#353](https://github.com/aseeber/PyFiji/issues/353) bought `Binner`'s.

`zScale` IS TRANSCRIBED, AND A REFUSAL THERE WAS A FALSE CLAIM
=============================================================
The first draft of this module refused `zScale` (`:214-248`) and both of its private halves,
naming the ij1 image constructor and four methods around it as absences.
**`tools/claim_audit.py` rejected the sentence**, on its narrowest term: the composite arm's
LUT copy is `composite_image.copy_luts`, and has been since #52. Checking the other four the
same way found the constructor itself at `ij.py:1076`, `ImagePlus.set_dimensions` at
`image_plus.py:951`, `stack_index` at `:1395`, and the CompositeImage constructor as
`composite_image.wrap`. **Every one of the five was already here**, and the refusal was a
sentence about the wrong tree.

It matters because the arm is **reachable**: `run("Size...", "depth=8")` reads the Depth
field off the macro options, `:198`'s `z2 != z1` is then true, and a refusal would have
failed a macro Fiji answers. The dialog cannot reach it — its Depth field defaults to the
stack's own count — which is exactly the shape a *"no cell reaches it"* argument gets wrong.

NOT TRANSCRIBED
===============
Four arms, and none of them is on the route either row's recorded click takes.

* **The out-of-bounds selection arm** (`:48-64`) is transcribed via `shape_roi.and_`
  between the image rectangle and the selection.
* **`textValueChanged`, `updateFields` and `itemStateChanged`** (`:367-405`), the three
  listener bodies that keep the width and height fields in the constrained ratio *while the
  user types*. What they need is an AWT `TextListener`/`ItemListener` and a dialog that
  delivers events, and `generic_dialog.notify_listeners` has no caller in `ui/` at all.
  **The two accessors this bullet used to name first are here** —
  `GenericDialog.getNumericFields` and `getCheckboxes` arrived with
  [#314](https://github.com/aseeber/PyFiji/issues/314), whose `ij.plugin.SpecifyROI` reads
  both unconditionally — so what is absent is the event and not the way to reach the
  widget. `tests/test_claim_audit.py` is what found the sentence the day the first half of
  it stopped being true. **The arm the code takes instead is `:138-143`**, which recomputes
  `newHeight` from `newWidth` after the dialog closes whatever the field said — so the
  ratio is enforced either way and what the absence costs is the live echo in the dialog,
  not the answer.
* **`Scaler.record`** (`:211`). Its first line is `if (!Recorder.scriptMode()) return;`
  (`Scaler.java:217-218`) and PyFiji has no macro recorder at all, so the row's last
  statement reaches nothing here — the same silence ij1 has with the Recorder closed. Unlike
  the two repaints below it, this one is **unconditional**: it is reached on every click of
  either row and does nothing on all of them.
* **`imp.draw()` (`:184`) and `imp.updateAndDraw()` (`:209`)**, both repaints.
  `ImagePlus.draw()` is `win.getCanvas().repaint()` (`ImagePlus.java:286-289`);
  `updateAndDraw` (`:310-334`) re-points the cached processor at the current slice's pixel
  array first, which ADR 0007 makes a no-op because the image's planes **are** the stack,
  and then repaints. So the state either statement is about has already happened when the
  arm is taken, and the repaint belongs to `ui/` — `image_plus.repaint_window` is the seam,
  and it is `repaintWindow`, a third method.

THREE PLACES A CAREFUL READER WOULD WRITE SOMETHING ELSE
========================================================
1. **`origWidth` is the selection's width, not the image's** (`:43-45`), and the dialog's
   defaults, the constrain arithmetic and the overlay's scale factors are all computed from
   it. So `Size...` on a 64-wide image with a 16-wide selection offers **16** and scales the
   overlay by `newWidth/16`. Nothing in the dialog says so.
2. **`newWidth` and `newHeight` are statics** (`:15-16`), so the dialog opens on the last
   values *any* image was resized to — and `Crop` writes them too (`:72-73`), which is why
   cropping to 16x16 and then opening `Size...` on a fresh image offers 16x16 rather than
   half the image. `interpolationMethod` is a static as well and `Crop` restores it
   (`:69`, `:194`) where it does not restore the other two.
3. **The guard at `:150` is `roi!=null || ...`**, so a *selection of exactly the image's
   size* still goes through the whole resize — new stack, new overlay, `changes=true` — where
   the same click with no selection at all does nothing at all. `Crop` cannot reach the
   false arm (it needs an area selection to get past `:35`).
"""
from __future__ import annotations

from pyfiji.ij1 import (duplicator, generic_dialog, image_processor, image_stack, overlay
                        as overlay_module, roi as roi_module, shape_roi)
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import java_round
from pyfiji.ij1.image_processor import BILINEAR, INTERPOLATION_METHODS, NONE
from pyfiji.ij1.macro import get_options
from pyfiji.ij1.stack_processor import StackProcessor
from pyfiji.ij1.undo import TRANSFORM, TYPE_CONVERSION, Undo

#: `IN_PLACE=16, SCALE_T=32` (`:14`) — **flags packed into the interpolation method**, which
#: is how `run` passes two booleans to `zScale` through an `int` argument (`:199`, `:201`) and
#: why `zScale` starts by masking with 15 (`:220`). Public in ij1, so a script can pass them.
IN_PLACE = 16
SCALE_T = 32

#: `newWidth`/`newHeight` (`:15-16`) — **statics**, and both rows write them. Zero is the
#: uninitialised Java `int`, which is what `:76-79`'s half-the-image default tests for.
new_width = 0
new_height = 0

#: `constrain` (`:17`) and `averageWhenDownsizing` (`:18`), both static and both **true** at
#: class load. `tools/static_writers.py:295-306` records the pair as ij1 statics a menu row
#: writes, and the note there is this class's: the `crop` argument skips every read of them.
constrain = True
average_when_downsizing = True

#: `interpolationMethod` (`:19`) — static, and `BILINEAR` rather than `NONE`, so the dialog
#: opens on Bilinear and a bare `new Resizer().zScale(...)` from a script interpolates.
interpolation_method = BILINEAR


class Resizer:
    """TRANSCRIPTION — ij.plugin.Resizer, the whole class.

    Five statics above, four instance fields here, and `methods` — `:20`'s
    `ImageProcessor.getInterpolationMethods()`, an instance field holding a static's array,
    which is `INTERPOLATION_METHODS`.

    `ij.plugin.Scaler` (`Image ▸ Scale...`,
    [#379](https://github.com/aseeber/PyFiji/issues/379)) constructs one of these to reach
    `zScale` (`Scaler.java:161-163` sets `averageWhenDownsizing` through the public setter
    below), so the public surface is not only the row's.
    """

    def __init__(self):
        #: `:22`, both `double` — the **selection's** size, not the image's. See the module
        #: docstring's first finding.
        self.orig_width = 0.0
        self.orig_height = 0.0
        #: `:23` — set by the constrain arithmetic and by the macro-options test at `:130`.
        self.size_to_height = False
        #: `:21`'s `Vector fields, checkboxes` — the dialog's widgets, for the two listeners
        #: this port does not install. `None` here rather than absent, because the module
        #: docstring names them and a reader looking for the fields should find the reason
        #: beside them.
        self.fields = None
        self.checkboxes = None
        #: `:20` — `ImageProcessor.getInterpolationMethods()`, per instance in ij1.
        self.methods = INTERPOLATION_METHODS

    def run(self, arg):
        """Resizer.run, Resizer.java:25-212 — **both rows**, told apart by one argument.

            boolean crop = arg.equals("crop");

        and that boolean then decides six things: whether an area selection is required
        (`:35`), whether the dialog opens at all (`:70-136`), which interpolation method is
        used (`:74`), which undo type is armed (`:146`), whether the overlay is cropped or
        scaled (`:168-180`), and whether the display range is put back afterwards (`:207`).
        `docs/wayfinder/the-macro-fork.md` files `Resizer:26` as its canonical *assignment's
        right-hand side* fork, and this is why: one `equals` at the top and no second test
        of `arg` anywhere.

        The order of the first five statements matters and is transcribed as it stands:
        `ip`, `roi`, `bitDepth`, `min` and `max` are all read **before** `okToDeleteRoi`
        could prompt and before the lock is taken, so the display range this restores at
        `:208` is the one the image had when the click arrived.
        """
        global new_width, new_height, constrain, average_when_downsizing
        global interpolation_method

        crop = arg == "crop"                                    # :26
        imp = IJ.get_image()                                    # :27
        if imp is None:                                         # `get_image`'s divergence
            return
        ip = imp.processor()                                    # :28
        roi = imp.roi                                           # :29
        bit_depth = imp.bit_depth()                             # :30
        minimum, maximum = ip.range()                           # :31-32
        if not imp.ok_to_delete_roi():                          # :33-34
            return
        if (roi is None or not roi.is_area()) and crop:          # :35
            IJ.error("Crop" if crop else "Resize", "Area selection required")   # :36
            return                                              # :37
        if not imp.lock():                                      # :39
            # ij1 interpolates `imp` into the message, whose `toString` is
            # `"imp["+title+" ("+width+"x"+height+...`; PyFiji's `__repr__` is its own
            # shape, so the text differs from ij1's inside the brackets. Only a click on an
            # image another thread has locked reaches it, and no reference cell does.
            IJ.log(f"<<Resizer: image is locked ({imp!r})>>")   # :40
            return                                              # :41
        # `Rectangle r = ip.getRoi()` — and the rectangle is on the processor because
        # `ImagePlus.getProcessor` put it there (`:975-979`). `duplicator._processor_roi` is
        # that side effect, spelled once for #94 and read here as its second caller; a
        # non-area selection is `resetRoi()` there, which is the whole plane.
        rect = image_processor.set_roi(ip, duplicator._processor_roi(imp))       # :43
        self.orig_width = float(rect[2])                        # :44
        self.orig_height = float(rect[3])                       # :45
        self.size_to_height = False                             # :46
        restore_roi = crop and roi is not None and roi.type != roi_module.RECTANGLE   # :47
        if roi is not None:                                     # :48
            bx, by, bw, bh = roi.bounds_rect()                  # :49
            if bx < 0 or by < 0 or bx + bw > ip.width or by + bh > ip.height:   # :52
                clipped = shape_roi.and_(
                    roi_module.Roi(0, 0, ip.width, ip.height), roi
                )                                               # :53-55
                if clipped is None:
                    clipped = roi_module.Roi(0, 0, 0, 0, type=roi_module.COMPOSITE)
                roi = clipped
                if roi.width == 0 or roi.height == 0:           # :56
                    if IJ.is_macro():                           # :57-58
                        IJ.log("Selection is outside image")
                    else:                                       # :59-60
                        imp.unlock()
                        raise ValueError("Selection is outside image")
                if restore_roi:                                 # :62
                    imp.set_roi(roi)
        stack_size = imp.stack_size()                           # :65
        z1 = imp.stack_size()                                   # :66
        t1 = 0                                                  # :67
        z2 = t2 = 0                                             # :68
        save_method = interpolation_method                      # :69
        if crop:                                                # :70
            bx, by, bw, bh = roi.bounds_rect()                  # :71
            new_width = bw                                      # :72
            new_height = bh                                     # :73
            interpolation_method = NONE                         # :74
        else:
            if new_width == 0 or new_height == 0:               # :76
                new_width = int(self.orig_width) // 2           # :77, `(int)origWidth/2`
                new_height = int(self.orig_height) // 2         # :78
            if constrain:                                       # :80
                new_height = int(new_width * (self.orig_height / self.orig_width))
            if stack_size > 1:                                  # :81
                # **The one line that makes the recorded cell a crop.** Any stack -- which
                # is both reference specimens -- gets the selection's own size back as the
                # dialog's defaults, whatever the two statics held.
                new_width = int(self.orig_width)                # :82
                new_height = int(self.orig_height)              # :83
            gd = GenericDialog("Resize")                        # :85
            gd.add_numeric_field("Width (pixels):", new_width, 0)                # :86
            gd.add_numeric_field("Height (pixels):", new_height, 0)              # :87
            if imp.is_hyperstack():                             # :88
                z1 = imp.n_slices                               # :89
                t1 = imp.n_frames                               # :90
            depth_field = z1 == stack_size or 1 < z1 < stack_size
            if z1 == stack_size:                                # :92
                gd.add_numeric_field("Depth (images):", z1, 0)   # :93
            elif 1 < z1 < stack_size:                           # :94
                gd.add_numeric_field("Depth (slices):", z1, 0)   # :95
            if t1 > 1:                                          # :96
                gd.add_numeric_field("Time (frames):", t1, 0)    # :97
            gd.add_checkbox("Constrain aspect ratio", constrain)                 # :98
            gd.add_checkbox("Average when downsizing", average_when_downsizing)  # :99
            gd.add_choice("Interpolation:", self.methods,                        # :100
                          self.methods[interpolation_method])
            # `:101-108` registers the two listeners on the fields this port cannot reach;
            # the module docstring names them and `:138-143` is the arm taken instead.
            gd.show_dialog()                                    # :109
            if gd.was_canceled:                                 # :110
                imp.unlock()                                    # :111
                return                                          # :112
            new_width = int(gd.get_next_number())               # :114
            new_height = int(gd.get_next_number())              # :115
            if depth_field:                                     # :116
                z2 = int(gd.get_next_number())                  # :117
            if t1 > 1:                                          # :118
                t2 = int(gd.get_next_number())                  # :119
            if gd.invalid_number:                               # :120
                IJ.error("Width or height are invalid.")        # :121
                imp.unlock()                                    # :122
                return                                          # :123
            constrain = gd.get_next_boolean()                   # :125
            average_when_downsizing = gd.get_next_boolean()      # :126
            interpolation_method = gd.get_next_choice_index()    # :127
            if constrain and new_width == 0:                    # :128
                self.size_to_height = True                      # :129
            options = get_options()                             # :130
            if (options is not None and "constrain" in options  # :131-132
                    and "height=" in options and "width=" not in options):
                self.size_to_height = True                      # :133
            # **`newWidth<=0.0 && !constrain` and `newHeight<=0.0`** -- the two floors are
            # not symmetric: a width of zero survives when *Constrain* is ticked, because
            # `:128-129` has just turned that into "size to height", and a height of zero
            # never survives.
            if new_width <= 0.0 and not constrain:              # :134
                new_width = 50
            if new_height <= 0.0:                               # :135
                new_height = 50
        if not crop and constrain:                              # :138
            if self.size_to_height:                             # :139
                new_width = java_round(new_height * (self.orig_width / self.orig_height))
            else:                                               # :141-142
                new_height = java_round(new_width * (self.orig_height / self.orig_width))
        image_processor.set_interpolation_method(interpolation_method)            # :144
        if stack_size == 1:                                     # :145
            Undo.setup(TRANSFORM if crop else TYPE_CONVERSION, imp)              # :146
        if imp.overlay is not None:                             # :147
            Undo.save_overlay(imp)                              # :148
        if roi is not None or new_width != self.orig_width or new_height != self.orig_height:
            # :150, and see the module docstring's third finding.
            stack = image_stack.stack_of(imp)                   # :152
            sp = StackProcessor(stack, ip)                      # :152
            s2 = sp.resize(new_width, new_height,               # :153
                           average_when_downsizing, rect, interpolation_method)
            new_size = s2.size()                                # :154
            if s2.width > 0 and new_size > 0:                   # :155
                if restore_roi:                                 # :156
                    imp.delete_roi()                            # :157
                cal = imp.calibration                           # :158
                if cal.scaled():                                # :159
                    # **The factors are `orig/new`, so a shrink makes the pixels bigger** --
                    # the calibration is length per pixel and the image has fewer of them.
                    cal.pixel_width *= self.orig_width / new_width                # :160
                    cal.pixel_height *= self.orig_height / new_height             # :161
                if crop and roi is not None and (cal.x_origin != 0.0               # :163
                                                 or cal.y_origin != 0.0):
                    bx, by, _, _ = roi.bounds_rect()
                    cal.x_origin -= bx                          # :164
                    cal.y_origin -= by                          # :165
                image_stack.set_stack(imp, s2)                  # :167
                if crop and roi is not None:                    # :168
                    ovl = imp.overlay                           # :169
                    if ovl is not None and not imp.get_hide_overlay():            # :170
                        imp.set_overlay(overlay_module.crop_rect(ovl,              # :171
                                                                 roi.bounds_rect()))
                else:
                    ovl = imp.overlay                           # :175
                    if ovl is not None and not imp.get_hide_overlay():            # :176
                        imp.set_overlay(overlay_module.scale(                     # :177
                            ovl, new_width / self.orig_width,
                            new_height / self.orig_height))
                    else:
                        # **A hidden overlay is thrown away rather than resized** (`:179`),
                        # and so is nothing at all -- `setOverlay(null)` on an image with no
                        # overlay is where the arm lands for the commonest input there is.
                        imp.set_overlay(None)                   # :179
                if restore_roi and roi is not None:             # :181
                    roi.set_location(0, 0)                      # :182
                    imp.roi = roi                               # :183, setRoi
                    # `imp.draw()` (`:184`) is the repaint named in the module docstring.
            if stack_size > 1 and new_size < stack_size:        # :187
                # ij1's `catch (OutOfMemoryError)` at `:189-191` is what leaves a short
                # stack behind; `StackProcessor.resize` here either fills the stack or
                # raises, so this error is unreachable and transcribed as the test it is.
                IJ.error("ImageJ ran out of memory causing \nthe last "
                         f"{stack_size - new_size} slices to be lost.")           # :188
            imp.changes = True                                  # :192
            if crop:                                            # :193
                interpolation_method = save_method              # :194
        imp2 = None                                             # :197
        if z2 > 0 and z2 != z1:                                 # :198
            imp2 = self.z_scale(imp, z2, interpolation_method + IN_PLACE)         # :199
        if t2 > 0 and t2 != t1:                                 # :200
            imp2 = self.z_scale(imp2 if imp2 is not None else imp, t2,            # :201
                                interpolation_method + IN_PLACE + SCALE_T)
        imp.unlock()                                            # :202
        if imp2 is not None and imp2 is not imp:                # :203
            imp.changes = False                                 # :204
            imp.close()                                         # :205
            imp2.show()                                         # :206
        elif crop and bit_depth in (16, 32):                    # :207
            # **Only 16- and 32-bit**, because those are the two types whose display range
            # is a scan of the pixels when nothing has set it: a crop of a stack replaces
            # the processor and the new one would rescale to the cropped slice's own
            # extremes. Specimen b is the 16-bit one and its cell is silent on `img.rng`,
            # which is this line keeping it silent.
            imp.set_display_range(minimum, maximum)             # :208
            # `imp.updateAndDraw()` (`:209`) is the repaint named in the module docstring.
        # `Scaler.record(imp, newWidth, newHeight, 1, interpolationMethod)` (`:211`) needs a
        # macro recorder; its own first line returns without one. Named in the docstring.

    def z_scale(self, imp, new_depth, method):
        """Resizer.zScale, Resizer.java:214-248 — public, and **a new image every time**.

            boolean inPlace = (interpolationMethod&IN_PLACE)!=0;
            interpolationMethod = interpolationMethod&15;
            int stackSize = imp.getStackSize();
            int bitDepth = imp.getBitDepth();
            imp2 = resizeZ(imp, newDepth, interpolationMethod);
            ...

        **`inPlace` is computed and never used** (`:219`, and again at `:251` in the
        hyperstack twin), and so are `stackSize` and `bitDepth` (`:221-222`) — so the
        `IN_PLACE` flag `run` packs into the argument at `:199` decides nothing anywhere.
        Four locals, three of them dead, and the mask at `:220` is `&15`, which is why
        `IN_PLACE` is 16 rather than 4 or 8. Transcribed as written, because the name of the
        flag is the only thing that suggests this method resizes in place and it does not:
        every arm returns a **different** `ImagePlus`, which is why `run` closes the old one
        (`:203-206`).

        `imp2!=imp` gates the LUT copy (`:232-238`) and nothing here can make it false, so
        the branch is a guard against a future in-place arm rather than a live fork.

        Reachable from a **macro** — `run("Size...", "depth=8")` — and not from a click,
        because the dialog's Depth field defaults to the stack's own count and `:198`'s test
        is `z2 != z1`. `Image ▸ Scale...` reaches it too (`Scaler.java:161-163`), which is
        [#379](https://github.com/aseeber/PyFiji/issues/379)'s row and not this one's.
        """
        from pyfiji.ij1 import composite_image

        imp2 = None                                             # :215
        if imp.is_hyperstack():                                 # :216
            imp2 = self._z_scale_hyperstack(imp, new_depth, method)                  # :217
        else:
            method = method & 15                                # :220
            imp2 = self._resize_z(imp, new_depth, method)       # :223
            if imp2 is None:                                    # :224-225
                return None
            lo, hi = imp.display_range()                        # :226-227
            imp2.set_display_range(lo, hi)                      # :228
        if imp2 is None:                                        # :230-231
            return None
        if imp2 is not imp:                                     # :232
            if imp.composite:                                   # :233
                # `new CompositeImage(imp2, mode)` then `copyLuts(imp)` (`:234-235`), which
                # is `composite_image.wrap` — the constructor, returning the image it was
                # handed rather than a new object (ADR 0007 §6).
                imp2 = composite_image.wrap(imp2, imp.display_mode)                  # :234
                composite_image.copy_luts(imp2, imp)            # :235
            else:
                # `imp2.setLut(imp.getProcessor().getLut())` (`:237`). ij1's `LUT` carries
                # the palette **and** the display range; the range has already been set two
                # lines above, so what is left to carry is the palette.
                imp2.color_model = imp.color_model              # :237
        imp2.set_calibration(imp.calibration)                   # :239
        cal = imp2.calibration                                  # :240
        if cal.scaled():                                        # :241
            # The **slice** counts and not the stack sizes, so a hyperstack scaled in T
            # divides by one and leaves `pixelDepth` alone.
            cal.pixel_depth *= imp.n_slices / imp2.n_slices     # :241
        info = imp.get_property("Info")                         # :242
        if info is not None:                                    # :243
            imp2.set_property("Info", info)
        imp2.set_properties(imp.properties_as_array())          # :244
        if imp.is_hyperstack():                                 # :245
            imp2.open_as_hyperstack = imp.is_hyperstack()       # :246
        return imp2                                             # :247

    def _z_scale_hyperstack(self, imp, depth2, method):
        """zScaleHyperstack, Resizer.java:250-334 — private, and **two loops, not one**.

        Both loops fill a scratch processor whose x axis is x and whose *y* axis is the
        dimension being scaled — `createProcessor(width, frames)` for T and
        `createProcessor(width, slices)` for Z — resize it in that axis, and copy the result
        back row by row. So the whole of the z-scaling is `ImageProcessor.resize`, exactly as
        `binner._shrink_z` reuses `_shrink`.

        **`scaleT` is forced for a stack of one slice** (`:260-261`), whatever the caller
        packed into the argument: a hyperstack with `nSlices==1 && nFrames>1` has nothing to
        scale in Z, so the T arm is the only meaning available.

        **`scale` is computed and never used** (`:266-267`), twice — the second assignment
        overwrites the first and neither is read again. Transcribed as two dead statements,
        because a reader looking for where `depth2-1` matters would otherwise go looking for
        it in `resize`, and it is nowhere.

        **The two `setDimensions` calls are not redundant** (`:273` and `:332`): the first is
        what makes `getStackIndex` on `imp2` mean what the copy loop needs, and the second
        re-asserts it after the writes. `image_stack.set_stack` is not involved, because
        `IJ.createImage` has already built the stack this writes into.
        """
        scale_t = (method & SCALE_T) != 0                       # :252
        method = method & 15                                    # :253
        channels = imp.n_channels                               # :254
        slices = imp.n_slices                                   # :255
        frames = imp.n_frames                                   # :256
        slices2 = slices                                        # :257
        frames2 = frames                                        # :258
        bit_depth = imp.bit_depth()                             # :259
        if slices == 1 and frames > 1:                          # :260
            scale_t = True                                      # :261
        if scale_t:                                             # :262
            frames2 = depth2                                    # :263
        else:
            slices2 = depth2                                    # :265
        stack1 = image_stack.stack_of(imp)                      # :268
        width = stack1.width                                    # :269
        height = stack1.height                                  # :270
        imp2 = IJ.create_image(imp.title, f"{bit_depth}-bit", width, height,         # :271
                               channels * slices2 * frames2)
        if imp2 is None:                                        # :272
            return None
        imp2.set_dimensions(channels, slices2, frames2)         # :273
        stack2 = image_stack.stack_of(imp2)                     # :274
        ip = imp.processor()                                    # :275
        count = 0                                               # :276
        if scale_t:                                             # :277
            IJ.show_status("T Scaling...")                      # :278
            scratch = ip.create_processor(width, frames)         # :279-280
            last = slices * channels * height - 1               # :283
            for z in range(1, slices + 1):                      # :284
                for c in range(1, channels + 1):                # :285
                    for y in range(height):                     # :286
                        IJ.show_progress_index(count, last)      # :287
                        count += 1
                        for t in range(1, frames + 1):          # :288
                            index = imp.stack_index(c, z, t)     # :289
                            scratch.pixels[t - 1, :] = stack1.get_pixels(index)[y, :]
                        resized = image_processor.resize_averaging(                  # :294
                            scratch, width, depth2, average_when_downsizing, None, method)
                        for t in range(1, frames2 + 1):         # :296
                            index = imp2.stack_index(c, z, t)    # :297
                            stack2.get_pixels(index)[y, :] = resized.pixels[t - 1, :]
        else:
            IJ.show_status("Z Scaling...")                      # :306
            scratch = ip.create_processor(width, slices)         # :307-308
            last = frames * channels * height - 1               # :311
            for t in range(1, frames + 1):                      # :312
                for c in range(1, channels + 1):                # :313
                    for y in range(height):                     # :314
                        IJ.show_progress_index(count, last)      # :315
                        count += 1
                        for z in range(1, slices + 1):          # :316
                            index = imp.stack_index(c, z, t)     # :317
                            scratch.pixels[z - 1, :] = stack1.get_pixels(index)[y, :]
                        resized = image_processor.resize_averaging(                  # :321
                            scratch, width, depth2, average_when_downsizing, None, method)
                        for z in range(1, slices2 + 1):         # :323
                            index = imp2.stack_index(c, z, t)    # :324
                            stack2.get_pixels(index)[y, :] = resized.pixels[z - 1, :]
        imp2.set_dimensions(channels, slices2, frames2)         # :332
        return imp2                                             # :333

    def _resize_z(self, imp, new_depth, method):
        """resizeZ, Resizer.java:336-365 — the plain-stack half, and it is one xz plane per row.

            ImageProcessor xzPlane1 = ip.createProcessor(width, depth);
            for (int y=0; y<height; y++) {
                for (int z=0; z<depth; z++)                       // get xz plane at y
                    System.arraycopy(stack1.getPixels(z+1), y*width, xzpixels1, z*width, width);
                xzPlane2 = xzPlane1.resize(width, newDepth, averageWhenDownsizing);
                for (int z=0; z<newDepth; z++)
                    System.arraycopy(xzpixels2, z*width, stack2.getPixels(z+1), y*width, width);
            }

        **The scratch processor is built once and reused for every row**, so its palette and
        its display range are the source's — and `resize`'s `roiWidth==dstWidth` shortcut is
        live here whenever `newDepth` happens to equal `depth`, which is the one input for
        which this method is a copy.

        `averageWhenDownsizing` is read off the **static** rather than passed in, which is
        why `Scaler`'s setter reaches this method (`Scaler.java:161-163`); `interpolationMethod`
        arrives as an argument, already masked by `zScale`.

        The output image is `IJ.createImage(title, bitDepth+"-bit", ...)`, whose fill is
        **white** for 8-bit and RGB and black for 16- and 32-bit (`IJ._create_image_from_type`
        is where that asymmetry is measured). Every pixel is overwritten by the loop below, so
        the fill decides nothing — unless `height` is zero, which no `ImagePlus` has.
        """
        stack1 = image_stack.stack_of(imp)                      # :337
        width = stack1.width                                    # :338
        height = stack1.height                                  # :339
        depth = stack1.size()                                   # :340
        bit_depth = imp.bit_depth()                             # :341
        imp2 = IJ.create_image(imp.title, f"{bit_depth}-bit", width, height, new_depth)
        if imp2 is None:                                        # :343
            return None
        stack2 = image_stack.stack_of(imp2)                     # :344
        ip = imp.processor()                                    # :345
        scratch = ip.create_processor(width, depth)              # :346-347
        IJ.show_status("Z Scaling...")                          # :350
        for y in range(height):                                 # :351
            IJ.show_progress_index(y, height - 1)               # :352
            for z in range(depth):                              # :353
                scratch.pixels[z, :] = stack1.get_pixels(z + 1)[y, :]                # :355
            resized = image_processor.resize_averaging(          # :357
                scratch, width, new_depth, average_when_downsizing, None, method)
            for z in range(new_depth):                          # :359
                stack2.get_pixels(z + 1)[y, :] = resized.pixels[z, :]                # :361
        return imp2                                             # :364

    def set_average_when_downsizing(self, value):
        """setAverageWhenDownsizing, Resizer.java:407-409 — **and it writes the static.**

            public void setAverageWhenDownsizing(boolean averageWhenDownsizing) {
                this. averageWhenDownsizing = averageWhenDownsizing;
            }

        `this.averageWhenDownsizing` on a **static** field, which Java allows and warns
        about: the assignment reaches the class, so `Scaler`'s
        `new Resizer().setAverageWhenDownsizing(false)` (`Scaler.java:161-163`) leaves the
        `Size...` dialog's checkbox cleared for the rest of the session. That is the whole
        reason this one-line setter is worth transcribing rather than inlining, and
        `tools/static_writers.py` files the field as one a menu row writes.

        The space in `this. averageWhenDownsizing` is ij1's own typo, harmless to Java.
        """
        global average_when_downsizing
        average_when_downsizing = bool(value)                   # :408


#: The two rows, and they arrive from **two different tables**: `Crop` is imperative in
#: `Menus.java` (transcribed at `menus.py:3279`, with `Ctrl+Shift+X`) and `Size...` is a
#: props entry. The argument is what the entry carries in parentheses -- `crop` for one and
#: nothing for the other, which is `run("")` and is live.
MENU_ROWS = {
    "Size...": "",                                              # IJ_Props.txt:126
    "Crop": "crop",                                             # Menus.java:181
}
MENU_COMMAND = Resizer

#: Both rows, because both are built. A label in `MENU_ROWS` and not here classifies as
#: `an unbuilt arm` and stays in the backlog (`command_survey.classify_row`).
BUILT_LABELS = tuple(MENU_ROWS)
