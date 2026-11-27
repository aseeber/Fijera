"""TRANSCRIPTION — ij/plugin/filter/Rotator.java, and `Image ▸ Transform ▸ Rotate... `.

Two hundred and three lines of ij1, eight methods, five statics — and the whole of the row
is one call to `ImageProcessor.rotate`, a door this port did not have
([#431](https://github.com/aseeber/PyFiji/issues/431)).

    setup(arg, imp)                      the overlay warning, and `canEnlarge`     :28-53
    showDialog(imp, command, pfr)         the slider, and where the row stops       :138-178
    dialogItemChanged(gd, e)              five reads and one veto                   :180-193
    run(ip)                               setInterpolationMethod, rotate, overlay   :55-94
    enlargeCanvas()                       four `IJ.run` calls to three other rows   :96-111
    drawGridLines(lines)                  a `ShapeRoi` over a `GeneralPath`         :113-136
    getAngle()                            the static, for `Selection` to read       :195-198
    setNPasses(n)                         empty                                     :200-201

THE ROW STOPPED AT A SCROLLBAR, AND THE SCROLLBAR WAS MEASURED
==============================================================

~~*"`showDialog:149` is `gd.addSlider("Angle:", -90, 90, angle, 0.1)`, and `generic_dialog`'s
`add_slider` is a named absence: `java.awt.Scrollbar` is in no row of
`docs/wayfinder/awt-peer-metrics.tsv` … So `Rotate... ` is a `NeedsMechanism` row on
`GenericDialog.addSlider`."*~~ — true from
[#431](https://github.com/aseeber/PyFiji/issues/431) until
[#545](https://github.com/aseeber/PyFiji/issues/545), which ran
`tools/awt_dialog_peers.js` and found a horizontal `java.awt.Scrollbar` is `50 x 17`
whatever you do to it. **This row runs.** `showDialog` is transcribed end to end, the
dialog lays out, and `MENU_ROWS` below is where that is declared.

**The paragraph that follows was written as a prediction and it paid out exactly**, which
is why it is kept rather than struck: *"The mechanism gates the dialog; the pixels are
measured either way, and the day a `Scrollbar` is measured this row turns green without a
second reading of `Rotator.java`."* #545 read no line of `Rotator.java` and this row turned
green. `run(ip)` is `ip.setInterpolationMethod(...)`, a background, and `ip.rotate(angle)`;
`image_processor.rotate` is the transcription and `docs/wayfinder/rotator-reference.tsv` is
ij1 answering for it under `jjs` with no Fiji running.

`generic_dialog.slider_parameters` is the same bargain one level down: everything
`addSlider` computes, measured, with only the widget missing. Its finding is that **the
dialog asks what the row called its field** — `:890-891` is `if (digits==1 &&
"Angle:".equals(label)) digits = 2`, and `Rotator` is the one caller in ij1's tree that
passes `"Angle:"`. The angle field therefore reads `15.00` where any other tenth-stepped
slider reads `15.0`, and that string is what a macro naming no `angle` key inherits.

THREE OTHER CALLS COULD HAVE BEEN THE REFUSAL AND ARE NOT
=========================================================

Named by driving rather than by reading, which is `convolver.py`'s rule for the same
situation. `new GenericDialog("Rotate")` (`:148`) is the plain constructor and is built;
`addNumericField` (`:150`) and `addChoice` (`:151`) are both built; `addCheckbox` (`:152`)
is built. The slider is `:149` — the **first** widget the method adds — so the row stops at
the second statement of the dialog and every later one is reached only by the reference.

`Macro.getOptions()` rewriting at `:140-147` runs *before* the dialog and is transcribed
whole, because it is the one place this class edits the options string a macro handed it:
` interpolate` becomes ` interpolation=Bilinear`, and a string with neither gets
` interpolation=None` **appended**. So a macro that says nothing about interpolation rotates
with *nearest neighbour*, where a click rotates with bilinear — the static default at `:24`.
The two arms of the row disagree about the pixels before either of them reaches one.

WHAT IS NOT HERE, AND IT IS NOW ONE THING RATHER THAN TWO
==========================================================

**`drawGridLines` (`:113-136`) was the first of two and is built as of
[#548](https://github.com/aseeber/PyFiji/issues/548).** Its refusal named `ij.gui.ShapeRoi`,
*"which ADR 0007 declines"*, and that was the whole obstacle — the class landed for
`Analyze ▸ Tools ▸ Grid...` and the other twenty-three lines of this method were never
absent. Nothing it does is reachable from a completed click (`run:76` calls it only on the
**preview** pass, which is the `PlugInFilterRunner` arm this port does not drive) and nothing
measures its output, so what grades it is `Rotator.java:113-136` and `tests/test_rotator.py`
reading that file. Transcribed anyway, because a refusal whose stated obstacle has gone is a
false red and this project's whole method is that a signal means something.

**`enlargeCanvas` (`:96-111`) is four `IJ.run` calls into three other rows**, two of which
are themselves unbuilt: `Select All` (`ij.plugin.Selection`), `Rotate...` — the *selection*
rotator, `ij.plugin.Selection("rotate")`, and not this class — and `Canvas Size...`
(`ij.plugin.CanvasResizer`, which `ij1/canvas_resizer.py` has). It is reachable only with
*Enlarge image* ticked, whose static default is `false` (`:15`), and that checkbox is only
offered when `canEnlarge` (`:43`) — no selection, or one covering the whole image.

~~**`Overlay.rotate` (`Overlay.java:356-368`) is named too.** `run:78` calls it on every pass,
but `setup:49-50` gives `overlay` a fresh empty `Overlay` when the image has none, and
`:79`'s `overlay2.size()>0` makes an empty one a no-op — so the call is reached and does
nothing on any specimen without an overlay. What it would need is `ij.plugin.RoiRotator`,
and the one row that has ever wanted it is this one.~~ **Wired via `ij1/overlay.py`
(`Overlay.rotate:356-368`)** into `rotate_overlay` below, so only `enlargeCanvas`
(`:96-111`) remains unbuilt in this class: `setup:49-50` supplies an empty `Overlay()` when
the image has none, `run:78` turns any non-empty overlay about `(ip.getWidth()/2,
ip.getHeight()/2)`, and `:79`'s `overlay2.size()>0` leaves specimens without an overlay
untouched.

WHAT THE REFERENCE MEASURED
===========================

`docs/wayfinder/rotator-reference.tsv` is ij1 1.54p answering for itself under `jjs` with no
Fiji running, built by `tools/rotator_reference.js` and diffed cell for cell by
`tools/rotator_survey.py --compare`. Findings in `docs/wayfinder/rotator-rows.md`.
"""
from __future__ import annotations

import math

from pyfiji.ij1 import (
    generic_dialog, image_processor, macro, overlay as overlay_module, plugin_filter,
    shape_roi, shortfall,
)

#: `:11` — `public static final String GRID = "|GRID|"`, the name `drawGridLines` puts on the
#: grid ROI so `Overlay.remove(String)` can take it back out again. **Public and read from
#: another package**: `Overlay.rotate:362` tests `Rotator.GRID.equals(roi.getName())` to
#: decide which ROIs of an overlay a rotation should leave alone, which is why the constant
#: is a field of this class rather than a literal inside `drawGridLines`.
GRID = "|GRID|"

#: `:13` — `private static double angle = 15.0`. The value a click starts from, and the one
#: `getAngle()` hands `ij.plugin.Selection` when *Edit ▸ Selection ▸ Rotate...* wants to
#: match the last image rotation. Fifteen, not ninety: `Rotate 90 Degrees Right` is a
#: different row and a different class (`ij.plugin.filter.Transformer`).
ANGLE = 15.0

#: `:14` — `private static boolean fillWithBackground`. Unticked, so the recorded arm sets a
#: background of **0** (`run:73`) rather than the toolbar's colour.
FILL_WITH_BACKGROUND = False

#: `:15` — `private static boolean enlarge`. Unticked, and `showDialog:156` writes it back to
#: `false` whenever the checkbox is not offered, so a selection that cannot be enlarged also
#: *clears* the remembered preference for the next image. One of the two statics this class
#: writes outside `dialogItemChanged`.
ENLARGE = False

#: `:16` — `private static int gridLines = 1`. One vertical and one horizontal line through
#: the middle, drawn only on a preview pass (`run:75-76`).
GRID_LINES = 1

#: `:24` — `private static int interpolationMethod = ImageProcessor.BILINEAR`. **The click's
#: default and the macro's are different numbers**, and `show_dialog`'s options rewriting is
#: where the other one is made: a macro string that names no interpolation gets
#: ` interpolation=None` appended at `:145`.
INTERPOLATION_METHOD = image_processor.BILINEAR

#: `:23` — `private String[] methods = ImageProcessor.getInterpolationMethods()`, an
#: *instance* field initialised from a static method, which is the only difference between
#: this and `Resizer`'s spelling of the same choice.
METHODS = image_processor.INTERPOLATION_METHODS

#: `:38` — the title `IJ.showMessageWithCancel` is given, and it is the **class name** where
#: the dialog three lines later is titled `"Rotate"`. Two dialogs, two titles, one row.
WARNING_TITLE = "Rotator"

#: `:37` — `"This image has an overlay so the\nselection will be removed."`, with a real
#: newline inside it. `GenericDialog.addMessage` splits on it; the sentence is one string in
#: ij1 and is kept as one here so the split stays the dialog's.
OVERLAY_WARNING = "This image has an overlay so the\nselection will be removed."

#: `:148` — `new GenericDialog("Rotate")`. Not `"Rotate..."` and not `"Rotator"`: the title
#: drops the ellipsis the menu row carries, which is what `Macro.getOptions` keys off when a
#: recorder writes the command back out.
DIALOG_TITLE = "Rotate"

#: `:149-154`, the five labels in the order `dialogItemChanged` reads them back. Named here
#: because `slider_parameters` needs the first one *by value* — `:890-891` compares it
#: against the literal `"Angle:"` — and a label spelled twice is a label that drifts.
ANGLE_LABEL = "Angle:"
GRID_LINES_LABEL = "Grid lines:"
INTERPOLATION_LABEL = "Interpolation:"
FILL_LABEL = "Fill with background color"
ENLARGE_LABEL = "Enlarge image"

#: `:149` — `gd.addSlider("Angle:", -90, 90, angle, 0.1)`. The three numbers beside the
#: static, kept as constants because the reference grades `slider_parameters` on them.
ANGLE_MIN, ANGLE_MAX, ANGLE_STEP = -90, 90, 0.1


class Rotator:
    """`Rotator implements ExtendedPlugInFilter, DialogListener` — **eleven fields.**

    `flags` (`:12`) is an *instance* field initialised to `DOES_ALL|SUPPORTS_MASKING` and
    then `|=`-ed in two places, which is why it is not a module constant: `setup` adds
    `NO_UNDO_RESET` for a composite stack and `showDialog` adds either `NO_CHANGES` or
    `KEEP_PREVIEW`, and the three paths produce three different numbers out of one
    declaration.
    """

    def __init__(self):
        self.flags = plugin_filter.DOES_ALL | plugin_filter.SUPPORTS_MASKING   # :12
        self.imp = None                                      # :17
        self.bit_depth = 0                                   # :18
        self.can_enlarge = False                             # :19
        self.is_enlarged = False                             # :20
        self.gd = None                                       # :21
        self.pfr = None                                      # :22
        self.methods = METHODS                               # :23
        self.overlay = None                                  # :25
        self.done = False                                    # :26

    def setup(self, arg: str, imp) -> int:
        """`setup(String, ImagePlus)`, Rotator.java:28-53 — **and it can ask a question.**

            this.imp = imp;
            if (imp!=null) {
                bitDepth = imp.getBitDepth();
                Roi roi = imp.getRoi();
                if (roi!=null && roi.isLine()) roi = null;
                overlay = imp.getOverlay();
                if (roi!=null && overlay!=null && Macro.getOptions()==null) {
                    String msg = "This image has an overlay so the\\nselection will be removed.";
                    if (!IJ.showMessageWithCancel("Rotator", msg)) return DONE;
                    imp.deleteRoi();
                }
                Rectangle r = roi!=null?roi.getBounds():null;
                canEnlarge = r==null || (r.x==0&&r.y==0&&r.width==imp.getWidth()&&r.height==imp.getHeight());
                if (imp.getDisplayMode()==IJ.COMPOSITE) { Undo.setup(Undo.TRANSFORM, imp); flags = flags | NO_UNDO_RESET; }
                Undo.saveOverlay(imp);
                if (overlay==null) overlay = new Overlay();
            }
            return flags;

        **A line selection is not a selection here** (`:33-34`). `roi` is set to null for a
        line, which reaches two conclusions at once: no overlay warning, and `canEnlarge`
        true — so a line across an image does not stop *Enlarge image* from being offered,
        where a two-pixel rectangle in a corner does.

        **The warning is a `GenericDialog` and this port has it.** `IJ.showMessageWithCancel`
        is four lines — a dialog, a message, `showDialog()`, `!wasCanceled()` — and
        `ij.show_message_with_cancel` is all four; #167 is the ticket that found the three
        absence lists calling it a missing mechanism were naming `GenericDialog`, which was
        never missing. Under macro options it returns **True** without showing anything
        (`GenericDialog.java:1509-1512`), so a scripted click deletes the selection; outside
        one it needs the same window every other dialog row needs.

        It fires only with a selection *and* an overlay *and* no macro options, and the
        third conjunct is why the reference never reaches it: every group of
        `rotator-reference.tsv` that touches `setup` drives it under options or with no
        overlay at all.

        `canEnlarge` (`:43`) is *no selection, or a selection that is exactly the image* —
        written as a disjunction over the bounds rather than as `roi==null || roi covers
        all`, because ij1 compares four integers and a rectangle equal to the image by
        area but not by origin is not one of them.

        **`bitDepth` (`:31`) is stored and never read anywhere in the class.** Transcribed
        as a field for that reason, the way `convolver.py` keeps
        `dialogItemChangedCalled`, and asserted dead by `tests/test_rotator.py`.
        """
        from pyfiji.ij1 import undo
        from pyfiji.ij1.composite_image import COMPOSITE

        self.imp = imp                                       # :29
        if imp is not None:                                  # :30
            self.bit_depth = imp.bit_depth()                 # :31
            roi = imp.roi                                    # :32
            if roi is not None and roi.is_line():            # :33-34
                roi = None
            self.overlay = imp.overlay                       # :35
            if roi is not None and self.overlay is not None and macro.get_options() is None:
                from pyfiji.ij1.ij import IJ

                if not IJ.show_message_with_cancel(WARNING_TITLE, OVERLAY_WARNING):   # :38
                    return plugin_filter.DONE                # :39
                imp.delete_roi()                             # :40
            r = roi.bounds_rect() if roi is not None else None            # :42
            self.can_enlarge = r is None or (                # :43
                r[0] == 0 and r[1] == 0
                and r[2] == imp.width and r[3] == imp.height)
            if imp.display_mode == COMPOSITE:                # :44
                undo.Undo.setup(undo.TRANSFORM, imp)         # :45
                self.flags = self.flags | plugin_filter.NO_UNDO_RESET     # :46
            undo.Undo.save_overlay(imp)                      # :48
            if self.overlay is None:                         # :49
                self.overlay = overlay_module.Overlay()      # :50
        return self.flags                                    # :52

    def show_dialog(self, imp, command: str, pfr):
        """`showDialog(ImagePlus, String, PlugInFilterRunner)`, Rotator.java:138-178.

        **The row stops at `:149` and the four statements before it all run.** The options
        rewriting at `:140-147` is transcribed whole below; `new GenericDialog("Rotate")` is
        built; and then `gd.addSlider` raises. `generic_dialog.GenericDialog.SLIDER_ABSENT`
        is the sentence and the module docstring is the argument.

        THE OPTIONS REWRITING IS THE ONE PLACE THIS CLASS EDITS A MACRO
        ==============================================================
            if (macroOptions!=null) {
                if (macroOptions.indexOf(" interpolate")!=-1)
                    macroOptions = macroOptions.replaceAll(" interpolate", " interpolation=Bilinear");
                else if (macroOptions.indexOf(" interpolation=")==-1)
                    macroOptions = macroOptions+" interpolation=None";
                Macro.setOptions(macroOptions);
            }

        Three facts a reader would otherwise have to run to find:

        * **The searches are for a leading space**, so an options string that *begins*
          `interpolate ` matches neither branch and gets ` interpolation=None` appended —
          which then sits beside the word `interpolate` that `getNextChoiceIndex` will never
          look at. The recorder never writes that string; a hand-typed macro can.
        * **`replaceAll` takes a regex**, and ` interpolate` has no metacharacter in it, so
          this one is a literal replacement. It replaces *every* occurrence, where the
          `indexOf` above found only the first.
        * **` interpolate` is ij1's pre-1.46 spelling** and rewriting it to `Bilinear` is
          this class's backwards compatibility. The consequence is the asymmetry in the
          module docstring: the *absence* of any interpolation word means `None`, and the
          presence of the old boolean one means `Bilinear`.

        AND THE STATICS ARE READ BEFORE THE DIALOG AND WRITTEN BY THE LISTENER
        =====================================================================
        Unlike `Convolver`, there is no `interactive` flag: `angle`, `gridLines`,
        `interpolationMethod`, `fillWithBackground` and `enlarge` are read as the widgets'
        defaults at `:149-154` and written back by `dialogItemChanged` on **every** call,
        macro-driven or not. So a macro `Rotate...` run leaves its angle behind for the next
        hand-driven one, which `Convolver.showDialog:91-93` deliberately does not.
        """
        self.pfr = pfr                                       # :139
        macro_options = macro.get_options()                  # :140
        if macro_options is not None:                        # :141
            if " interpolate" in macro_options:              # :142
                macro_options = macro_options.replace(" interpolate",         # :143
                                                      " interpolation=Bilinear")
            elif " interpolation=" not in macro_options:     # :144
                macro_options = macro_options + " interpolation=None"         # :145
            macro.set_options(macro_options)                 # :146
        self.gd = gd = generic_dialog.GenericDialog(DIALOG_TITLE)             # :148
        gd.add_slider(ANGLE_LABEL, ANGLE_MIN, ANGLE_MAX, ANGLE, ANGLE_STEP)   # :149 — the refusal
        gd.add_numeric_field(GRID_LINES_LABEL, GRID_LINES, 0)                 # :150
        gd.add_choice(INTERPOLATION_LABEL, self.methods,                      # :151
                      self.methods[INTERPOLATION_METHOD])
        gd.add_checkbox(FILL_LABEL, FILL_WITH_BACKGROUND)                     # :152
        if self.can_enlarge:                                 # :153
            gd.add_checkbox(ENLARGE_LABEL, ENLARGE)          # :154
        else:                                                # :155
            _set_enlarge(False)                              # :156
        gd.add_preview_checkbox(pfr)                         # :157
        gd.add_dialog_listener(self)                         # :158
        gd.show_dialog()                                     # :159
        if gd.was_canceled:                                  # :160
            return plugin_filter.DONE                        # :165
        self.done = True                                     # :176
        from pyfiji.ij1.ij import setup_dialog

        return setup_dialog(imp, self.flags)                 # :177

    def dialog_item_changed(self, gd, event) -> bool:
        """`dialogItemChanged(GenericDialog, AWTEvent)`, Rotator.java:180-193.

            angle = gd.getNextNumber();
            if (gd.invalidNumber()) {
                if (gd.wasOKed()) IJ.error("Angle is invalid.");
                return false;
            }
            gridLines = (int)gd.getNextNumber();
            interpolationMethod = gd.getNextChoiceIndex();
            fillWithBackground = gd.getNextBoolean();
            if (canEnlarge) enlarge = gd.getNextBoolean();
            return true;

        **`invalidNumber` is checked for the angle and the comment says the grid count is
        not.** `:182` is ij1's own *"only check for invalid input to 'angle', don't care
        about gridLines"* — so a grid count of `x` is `(int)NaN`, which is `0` in Java, and
        the preview simply draws no grid. The same `x` in the angle field vetoes the
        dialog.

        **The veto is asymmetric between a preview and an OK**: a bad angle returns false
        either way, and only the OK path also raises the error box. `GenericDialog`'s
        listener contract (`:1169-1173`) is that the first listener is called again on the
        way out, which is what puts `wasOKed()` in a method that otherwise runs per
        keystroke.

        `(int)gd.getNextNumber()` at `:187` is a Java narrowing cast over a double, so it
        truncates toward zero and saturates; `image_processor.float_int` is that cast.
        """
        angle = gd.get_next_number()                         # :181
        # `gd.invalidNumber()` is a **read-and-clear** in ij1 (`:1293-1297`) and a plain
        # field here, which is `generic_dialog`'s standing collapse: every one of its
        # sixteen readers in this port asks once per listener call, and `getNextNumber`
        # clears the flag itself at the head of the next pass (`:1605`). The two spellings
        # differ only for a caller that asks twice, and none does.
        if gd.invalid_number:                                # :183
            if gd.was_oked:                                  # :184
                from pyfiji.ij1.ij import IJ

                IJ.error("Angle is invalid.")
            return False                                     # :185
        _set_angle(angle)
        _set_grid_lines(image_processor.float_int(gd.get_next_number()))      # :187
        _set_interpolation_method(gd.get_next_choice_index())                 # :188
        _set_fill_with_background(gd.get_next_boolean())                      # :189
        if self.can_enlarge:                                 # :190
            _set_enlarge(gd.get_next_boolean())              # :191
        return True                                          # :192

    def run(self, plane, *, roi=None, mask=None, snapshot=None):
        """`run(ImageProcessor)`, Rotator.java:55-94 — **three statements and five guards.**

            if (enlarge && gd.wasOKed()) synchronized(this) { if (!isEnlarged) { enlargeCanvas(); isEnlarged=true; } }
            if (isEnlarged) { ... ip = imp.getStack().getProcessor(slice); }
            ip.setInterpolationMethod(interpolationMethod);
            if (fillWithBackground) ip.setBackgroundColor(Toolbar.getBackgroundColor());
            else ip.setBackgroundValue(0);
            ip.rotate(angle);
            if (!gd.wasOKed()) drawGridLines(gridLines);
            ...

        **`ip` can be replaced under the filter's feet** (`:62-68`), and the comment at
        `:62` says why: enlarging the canvas builds new processors, so the one
        `PlugInFilterRunner` handed this method is stale and the slice has to be fetched
        again. That is the only place in this port where a filter re-reads its own input.

        **The background is set on every pass, including the pass that sets it to zero.**
        `:73` is `ip.setBackgroundValue(0)` for the unticked checkbox, and setting it to
        zero still *sets* it — which is what makes `ByteProcessor.rotate:1066`'s
        inverted-LUT branch unreachable from this row. `image_processor.rotate`'s fifth
        section is the same observation from the other end.

        `plugin_filter_runner`'s contract: a `Plane` in, a `Plane` out, with the roi, the
        mask and the snapshot as parameters where ij1 keeps them on the processor.
        **`mask` and `snapshot` are accepted and not read** — `SUPPORTS_MASKING` makes the
        mask the runner's to restore (`PlugInFilterRunner.java:271`) and nothing here calls
        `reset()`.
        """
        if ENLARGE and self.gd is not None and self.gd.was_oked:              # :56
            if not self.is_enlarged:                         # :57
                self.enlarge_canvas()                        # :58
                self.is_enlarged = True                      # :59
        method = image_processor.set_interpolation_method(INTERPOLATION_METHOD)   # :69
        if FILL_WITH_BACKGROUND:                             # :70
            from pyfiji.ij1 import toolbar

            background = image_processor.set_background_color(                # :71
                plane, toolbar.BACKGROUND_COLOR)
        else:                                                # :72
            background = image_processor.set_background_value(plane, 0)       # :73
        out = image_processor.rotate(plane, ANGLE, roi, method, background)   # :74
        if self.gd is not None and not self.gd.was_oked:     # :75
            self.draw_grid_lines(GRID_LINES)                 # :76
        if (self.overlay is not None and self.imp is not None
                and not self.imp.get_hide_overlay()):
            self.rotate_overlay(out)                         # :77-80
        return out

    def rotate_overlay(self, plane):
        """`run:78-80` — `overlay.rotate(angle, ip.getWidth()/2, ip.getHeight()/2)`.

            Overlay overlay2 = overlay.rotate(angle, ip.getWidth()/2, ip.getHeight()/2);
            if (overlay2!=null && overlay2.size()>0) imp.setOverlay(overlay2);

        **Reached on every pass and a no-op on every specimen without an overlay**, because
        `setup:49-50` supplies an empty `Overlay` and `:79` tests its size.

        `ip.getWidth()/2` is **integer** division on an `int`, so a 65-wide image turns about
        column 32 and not 32.5 — half a pixel away from `rotate`'s own centre, which is
        `roiX + (roiWidth-1)/2.0`. The pixels and their overlay therefore rotate about two
        different points on every odd-sized image, by one statement's worth of `/2`.

        `Overlay.rotate` (`Overlay.java:356-368`, transcribed in `ij1/overlay.py`) iterates
        over each ROI via `roi_rotator.rotate` (`RoiRotator.java`), skipping `Rotator.GRID`
        (`:362`) so a preview's grid does not spin with the picture.
        """
        if self.overlay is None:
            return
        if isinstance(self.overlay, overlay_module.Overlay):
            overlay2 = self.overlay.rotate(                  # :78
                ANGLE, plane.width // 2, plane.height // 2)
        else:
            overlay2 = overlay_module.rotate(                # :78
                self.overlay, ANGLE, plane.width // 2, plane.height // 2)
        if overlay2 is not None and overlay2.size() > 0:     # :79
            self.imp.set_overlay(overlay2)                   # :80

    def enlarge_canvas(self):
        """`enlargeCanvas()`, Rotator.java:96-111 — **four `IJ.run` calls, two unbuilt rows.**

            imp.unlock();
            IJ.run(imp, "Select All", "");
            IJ.run(imp, "Rotate...", "angle="+angle);
            Roi roi = imp.getRoi(); imp.deleteRoi();
            Rectangle2D.Double fb = roi.getFloatBounds();
            Rectangle r = new Rectangle((int)Math.round(fb.x), ...);
            if (r.width<imp.getWidth()) r.width = imp.getWidth();
            if (r.height<imp.getHeight()) r.height = imp.getHeight();
            if (imp.getStackSize()==1) Undo.setup(Undo.COMPOUND_FILTER, imp);
            IJ.run(imp, "Canvas Size...", "width="+r.width+" height="+r.height+" position=Center "+(fillWithBackground?"":"zero"));

        **`IJ.run(imp, "Rotate...", ...)` from inside `Rotate...` is not recursion**: the
        label is the same string and the row is not — `Edit ▸ Selection ▸ Rotate...` is
        `ij.plugin.Selection("rotate")` and this row's label carries a **trailing space**
        that the props file uses to keep them apart (`IJ_Props.txt:197` against `:84`). So
        this method's second call rotates the *selection* it just made with the first, and
        the bounding box of that turned rectangle is the enlarged canvas.

        Reachable only with *Enlarge image* ticked, and `ENLARGE`'s static default is
        `false`.
        """
        raise shortfall.NotTranscribed(
            "Rotator.enlargeCanvas:96-111 runs three other menu rows to size the canvas -- "
            "Select All and Rotate... are ij.plugin.Selection, which PyFiji has not built, "
            "and Canvas Size... is ij.plugin.CanvasResizer, which it has. It also needs "
            "Roi.getFloatBounds. Only a click with Enlarge image ticked reaches it, and "
            "that checkbox's static default is false (Rotator.java:15)")

    def draw_grid_lines(self, lines: int):
        """`drawGridLines(int)`, Rotator.java:113-136 — a `ShapeRoi` over a `GeneralPath`.

            overlay.remove(GRID);
            if (lines==0) return;
            GeneralPath path = new GeneralPath();
            float xinc = width/lines, yinc = height/lines;
            float xstart = xinc/2f, ystart = yinc/2f;
            for (int i=0; i<lines; i++) { path.moveTo(...); path.lineTo(...); ... }
            Roi roi = new ShapeRoi(path); roi.setName(GRID); roi.setStrokeWidth(0);
            overlay.add(roi);

        **The lines are at the centres of `lines` bands, not at their edges**: `xstart` is
        half a band in, so one line is down the middle and two are at the thirds' centres.
        A reader who expected `lines` evenly-spaced dividers would draw a different grid.

        `width/lines` is **float** division on floats (`:120-123`), where the same
        expression on the `int` fields would truncate — the declarations at `:120-121` are
        what make it not.

        Called from `run:76` only when the dialog has not been OKed, so no completed click
        reaches it.

        **THIS METHOD REFUSED FROM #388 TO
        [#548](https://github.com/aseeber/PyFiji/issues/548), AND ITS SENTENCE NAMED THE ONLY
        THING THAT WAS MISSING.** It read *"wraps it in `ij.gui.ShapeRoi`, which ADR 0007
        declines — PyFiji has no shape ROI"*; `ij1/shape_roi.py` is the shape ROI, built for
        `Analyze ▸ Tools ▸ Grid...`, and nothing else in these twenty-four lines was ever
        absent. So the method is transcribed rather than re-worded: a refusal whose stated
        obstacle has been removed is a false red, which is the same defect as a false green
        read from the other end.

        **It is the one statement outside `ij.plugin.Grid` that #548 frees**, and it frees an
        *arm* rather than a row — `Image ▸ Transform ▸ Rotate... ` stops at
        `GenericDialog.addSlider` ([#545](https://github.com/aseeber/PyFiji/issues/545)) long
        before a preview pass exists to call this, and the `gridLines` default is `1`
        (`Rotator.java:14`). `docs/wayfinder/rotator-reference.tsv` carries `gridLines` as a
        *field* on 68 drives and has no cell for the path this builds, so what grades the
        arithmetic is the Java above and `tests/test_rotator.py` reading it — not a measured
        answer, and said so rather than implied.

        **`setStrokeWidth(0)` is not a no-op**: `Roi.setStrokeWidth` floors at zero and the
        zero case is *"no stroke at all"* rather than a zero-width one, so it clears
        `scale_stroke_width` by not setting it. `Grid.drawGrid:135` passes `2.0` at the same
        statement and is the contrast.
        """
        if self.overlay is None:                                 # :114
            return                                               # :115
        overlay_module.remove_named(self.overlay, GRID)          # :116
        if lines == 0:                                           # :117
            return                                               # :118
        path = shape_roi.Path()                                  # :119
        width = float(self.imp.width)                            # :120
        height = float(self.imp.height)                          # :121
        # `:122-125` — **`float` division on `float` locals**, which is what `:120-121`'s
        # declarations are for: the same expression over `imp.getWidth()` directly would be
        # `int/int` and truncate. `shape_roi.f32` is the narrowing each of the four takes.
        xinc = shape_roi.f32(width / lines)                      # :122
        yinc = shape_roi.f32(height / lines)                     # :123
        xstart = shape_roi.f32(xinc / 2.0)                       # :124
        ystart = shape_roi.f32(yinc / 2.0)                       # :125
        for i in range(lines):                                   # :126
            path.move_to(xstart + xinc * i, 0.0)                 # :127
            path.line_to(xstart + xinc * i, height)              # :128
            path.move_to(0.0, ystart + yinc * i)                 # :129
            path.line_to(width, ystart + yinc * i)               # :130
        roi = shape_roi.new(path)                                # :132
        roi.name = GRID                                          # :133, setName
        roi.set_stroke_width(0)                                  # :134
        self.overlay.append(roi)                                 # :135, overlay.add(roi)

    @staticmethod
    def get_angle() -> float:
        """`getAngle()`, Rotator.java:195-198 — the static, and it has a reader elsewhere.

        `ij.plugin.Selection.rotate` calls it so that *Edit ▸ Selection ▸ Rotate...* offers
        the angle the last image rotation used. Static, so the two rows share one number
        across images and across sessions of the same JVM.
        """
        return ANGLE

    def set_n_passes(self, n_passes: int) -> None:
        """`setNPasses(int)`, Rotator.java:200-201 — **empty in ij1.**

        `ExtendedPlugInFilter` requires it; this class ignores the count because `rotate`
        reports no progress of its own on three of the four processor types (only
        `ColorProcessor.rotate:1084-1087` calls `showProgress`). Transcribed as an empty
        method rather than omitted, because the interface is what a runner calls.
        """


def _set_angle(value: float) -> None:
    """`angle = ...` — the static assignment, as a function, so `dialog_item_changed`'s
    five writes are five statements here as they are five statements at `:181-191`."""
    global ANGLE
    ANGLE = value


def _set_grid_lines(value: int) -> None:
    global GRID_LINES
    GRID_LINES = value


def _set_interpolation_method(value: int) -> None:
    global INTERPOLATION_METHOD
    INTERPOLATION_METHOD = value


def _set_fill_with_background(value: bool) -> None:
    global FILL_WITH_BACKGROUND
    FILL_WITH_BACKGROUND = value


def _set_enlarge(value: bool) -> None:
    global ENLARGE
    ENLARGE = value


#: ~~`MENU_GAPS`, on `generic_dialog.GenericDialog.SLIDER_ABSENT`~~ — **`MENU_ROWS` since
#: [#545](https://github.com/aseeber/PyFiji/issues/545) built `add_slider`.** The row had
#: waited on that sentence since [#431](https://github.com/aseeber/PyFiji/issues/431), and
#: what it was waiting for was one `jjs` run: a horizontal `java.awt.Scrollbar` is `50 x 17`
#: and `show_dialog`'s `:149` had its arithmetic waiting in `slider_parameters` the whole
#: time.
#:
#: **The label carries a trailing space and it is load-bearing.** `IJ_Props.txt:197` is
#: `transform06="Rotate... ",ij.plugin.filter.Rotator` and `:85` is
#: `selection16="Rotate...",ij.plugin.Selection("rotate")` — two rows, two classes, one
#: visible label, and ij1 tells them apart by a character nobody can see.
#: `docs/wayfinder/imagej1-ui-inventory.md:301` names it in the must-preserve list, and
#: `enlarge_canvas` above is the method that runs the *other* one. **The trailing space
#: survives the move**, which is the one thing a gap-to-row conversion of this row could
#: have quietly got wrong: `MENU_GAPS` and `MENU_ROWS` are both keyed on the raw label and
#: `tests/test_rotator.py` asserts the character rather than the row.
MENU_ROWS = {
    "Rotate... ": "",                                            # IJ_Props.txt:197
}

MENU_COMMAND = Rotator

#: Every row in `MENU_ROWS`, because the one row is built.
BUILT_LABELS = tuple(MENU_ROWS)
