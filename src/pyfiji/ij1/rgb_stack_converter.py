"""TRANSCRIPTION — ij/plugin/RGBStackConverter.java, `Image > Color > Stack to RGB`.

291 lines, one row, **two guards and three arms — and the arm the reference measured is a
guard.** `command-effects.tsv:171` records the same thing on both specimens —
`log=(Fiji Is Just) ImageJ: A 2 or 3 image stack, or a HyperStack, required` and
`threw=java.lang.RuntimeException: Macro canceled`, 56 ms and 46 ms — because specimen `a`
is a 17-slice stack and `b` a 16-slice one, and neither is composite. `size<2||size>3` is
true of both. So the cell grades `:24-27` and nothing else, which is
[#335](https://github.com/aseeber/PyFiji/issues/335)'s recurring finding: three of this
submenu's four non-window rows are measured reaching a type guard.

THE THREE LIVE ARMS AND THEIR STATUS
===================================
* **composite** (`:37-38`): transcribed across `composite_to_rgb`,
  `composite_image_to_rgb`, `convert_hyperstack`, `show_dialog` and
  `dialog_item_changed`, using `composite_image.update_image` / `get_image_rgb`.
* **`GRAY16`** (`:39-40`): `sixteen_bits_to_rgb` crops to the ROI, scales each slice with
  `convert_to_byte(True)` and calls `ImageConverter.convert_rgb_stack_to_rgb`.
* **`GRAY8`, 2 or 3 slices** (`:41-47`): delegates to
  `ImageConverter.convert_rgb_stack_to_rgb`.

Both non-composite arms still reach `ij1/image_converter.py`'s `convert_rgb_stack_to_rgb`
refusal (`ColorProcessor.setRGB`). Within `convert_hyperstack`, the `HSB_Stack` property
arm (`:143-146`) reaches `ImageConverter.convert_hsb_to_rgb`, which still refuses in
`ij1/image_converter.py`.

FOUR THINGS ONLY READING THE SOURCE SAYS
========================================
1. **`keep` defaults to true and a click therefore does not close its source** (`:13`,
   `:21`). `staticKeep` is a class field that survives between invocations and is written
   only from the dialog (`:277`), so `imp.close()` at `:112` is reached only after somebody
   has unticked *Keep source* — which is why this row, unlike `Split Channels`, is not a
   row that consumes what you gave it by default.
2. **The static door and the click disagree about the dialog.** `convertToRGB(ImagePlus)`
   (`:52-68`) sets the instance's `image` field, and `:88-95` reads exactly that field to
   decide whether to ask: with it set, `keep` is forced false and no dialog appears. One
   class, two doors, and the programmatic one is the destructive one.
3. **`imp.lock()` is the last thing before any work and `unlock` the last statement of
   `run`** (`:33-34`, `:48`) — but three of the four arms `return` out of the method
   *inside* their own bodies only on failure, so the unlock is reached on every success.
   The two guards are above the lock, which is why a refused row leaves nothing locked.
4. **`Undo.reset()` at `:35` is unconditional** and comes before the fork, so the row
   discards the undo buffer even on the composite arm that does not touch the source's
   pixels.
"""
from __future__ import annotations

from pyfiji.ij1 import (composite_image, duplicator, image_converter,
                        image_processor, image_stack, overlay, undo)
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, java_round_to_int
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager

#: `:13`, `private static boolean staticKeep = true` — a class field, so it survives
#: between invocations and a macro run does not see the last click's answer (`:21` re-reads
#: it only when `!IJ.isMacro()`). Held at module level rather than on the class because
#: that is what `static` is, and because `ij1/rgb_stack_merge.py` keeps its own the same
#: way.
static_keep = True


def convert_to_rgb(imp):
    """convertToRGB, RGBStackConverter.java:52-68 — the static door, and the destructive
    one.

        if (!imp.isComposite()) throw new IllegalArgumentException(...);
        RGBStackConverter converter = new RGBStackConverter();
        ImageWindow win = imp.getWindow();
        Point location = null;
        if (win!=null) { location = win.getLocation(); imp.hide(); }
        converter.image = imp;
        converter.run("");
        if (win!=null) { ImageWindow.setNextLocation(location); imp.show(); }

    Setting `converter.image` is what makes `run` skip its dialog and force `keep` false
    (`:88-95`), so **this door always replaces the image and the click never does** —
    the module docstring's second finding.

    `Converter.java:21` reaches it only when `imp.getWindow()==null`, which is the one
    condition under which both `if (win!=null)` blocks are skipped; the `win!=null` path
    refuses by name, because `ImageWindow.setNextLocation` is a static that forces the next
    window's position and `ij1/image_window.py` has a cascade rather than an override.
    """
    if not imp.composite:                                          # :53-54
        raise ValueError("Multi-channel image required")
    converter = RGBStackConverter()                                # :55
    win = imp.get_window()                                         # :56
    if win is not None:                                            # :58-61
        raise NotTranscribed(
            "PyFiji has no ij.gui.ImageWindow.setNextLocation, the static that forces the "
            "position of the next window opened (RGBStackConverter.java:65, reached only "
            "when the image already has one). ij1/image_window.py has next_location, which "
            "is the cascade this would override")
    converter.image = imp                                          # :62
    converter.run("")                                              # :63


class RGBStackConverter:
    """RGBStackConverter, RGBStackConverter.java:8-291. A `PlugIn` and a `DialogListener`.

    `image` is `:15`'s field and it is the whole difference between the two doors — see
    the module docstring's second finding. `None` for a click.
    """

    def __init__(self):
        self.width = 0                                             # :9
        self.height = 0                                            # :9
        self.channels1 = 0                                         # :10
        self.slices1 = 0                                           # :11
        self.slices2 = 0                                           # :11
        self.frames1 = 0                                           # :12
        self.frames2 = 0                                           # :12
        self.image_size = 0.0                                      # :16
        self.image = None                                          # :15
        self.keep = False                                          # :14

    def run(self, arg):
        """RGBStackConverter.run, RGBStackConverter.java:17-49 — two guards, then a fork.

        The first `IJ.error` is given **no title** (`:25`), so it is the one-argument
        overload and aborts from the wrapper — which is why the committed cell's log line
        carries the application's own name in front of the message
        (`(Fiji Is Just) ImageJ: A 2 or 3 image stack...`) rather than a title this class
        chose. The second (`:30`) is the same shape. `ij.py`'s `error` has the account.

        Both guards are above `imp.lock()` (`:33`), so a refused row leaves nothing locked
        — and both are reached with `cimg` null, because a composite is exempted from the
        stack-size test by `&& cimg==null` and from the type test the same way.
        """
        global static_keep

        imp = self.image                                           # :18
        if imp is None:                                            # :19-20
            imp = IJ.get_image()
        if not IJ.is_macro():                                      # :21
            self.keep = static_keep
        cimg = imp if imp.composite else None                      # :22
        size = imp.stack_size()                                    # :23
        if (size < 2 or size > 3) and cimg is None:                # :24
            IJ.error("A 2 or 3 image stack, or a HyperStack, required")   # :25
            return                                                 # :26
        image_type = imp.image_type                                # :28
        if cimg is None and image_type not in (GRAY8, GRAY16):     # :29
            IJ.error("8-bit or 16-bit grayscale stack required")   # :30
            return                                                 # :31
        if not imp.lock():                                         # :33
            return                                                 # :34
        undo.Undo.reset()                                          # :35
        title = imp.title + " (RGB)"                               # :36
        if cimg is not None:                                       # :37
            self.composite_to_rgb(cimg, title)                     # :38
        elif image_type == GRAY16:                                 # :39
            self.sixteen_bits_to_rgb(imp)                          # :40
        else:                                                      # :41-47
            imp2 = duplicator.create_image_plus(                   # :42-43
                imp, title, image_stack.stack_of(imp))
            ic = image_converter.ImageConverter(imp2)              # :44
            ic.convert_rgb_stack_to_rgb()                          # :45
            imp2.show()                                            # :46
        imp.unlock()                                               # :48

    def composite_to_rgb(self, imp, title):
        """compositeToRGB, RGBStackConverter.java:70-116.

        The fork at `:75-78` is `channels == images`, i.e. a composite with one z and one
        t, which goes to `composite_image_to_rgb` and never sees a dialog. Everything else
        is a real hyperstack and asks first (`:93`) unless `self.image` is set (`:88-91`).
        """
        channels = imp.n_channels                                  # :71
        slices = imp.n_slices                                      # :72
        frames = imp.n_frames                                      # :73
        images = channels * slices * frames                        # :74
        if channels == images:                                     # :75-78
            self.composite_image_to_rgb(imp, title)
            return
        self.width = imp.width                                     # :79
        self.height = imp.height                                   # :80
        self.image_size = self.width * self.height * 4.0 / (1024.0 * 1024.0)  # :81
        self.channels1 = imp.n_channels                            # :82
        self.slices1 = self.slices2 = imp.n_slices                 # :83
        self.frames1 = self.frames2 = imp.n_frames                 # :84
        if self.image is not None:                                 # :88-91
            self.slices2 = self.slices1
            self.frames2 = self.frames1
            self.keep = False
        else:                                                      # :92-95
            if not self.show_dialog():
                return
        title2 = (WindowManager.get_unique_name(imp.title)
                  if self.keep else imp.title)                     # :97
        imp2 = imp.create_hyper_stack(
            title2, 1, self.slices2, self.frames2, 24)             # :98
        self.convert_hyperstack(imp, imp2)                         # :99
        if imp.get_window() is None and not self.keep:             # :100-104
            imp.set_image(imp2)
            imp.set_overlay(imp2.overlay)
            return
        imp2.open_as_hyperstack = self.slices2 > 1 or self.frames2 > 1  # :105
        info = imp.get_property("Info")                            # :106
        if info is not None:                                       # :107
            imp2.set_property("Info", info)
        imp2.set_properties(imp.properties_as_array())             # :108
        imp2.show()                                                # :109
        if not self.keep:                                          # :110-113
            imp.changes = False
            imp.close()
        if imp2.get_window() is not None:                          # :114-115
            IJ.select_window(imp2.id)

    def convert_hyperstack(self, imp, imp2):
        """convertHyperstack, RGBStackConverter.java:118-174."""
        slices = imp2.n_slices                                     # :119
        frames = imp2.n_frames                                     # :120
        c1, z1, t1 = imp.position                                  # :121-123
        stack2 = image_stack.stack_of(imp2)                        # :127
        imp.set_position(c1, 1, 1)                                 # :128
        hsb_stack = imp.get_prop("HSB_Stack") is not None          # :132
        for z in range(1, slices + 1):                             # :133
            z_src = z1 if slices == 1 else z                       # :134
            for t in range(1, frames + 1):                         # :135
                t_src = t1 if frames == 1 else t                   # :137
                imp.set_position(c1, z_src, t_src)                 # :139
                is_hsb = hsb_stack and imp.n_channels == 3         # :140
                n2 = imp2.stack_index(1, z, t)                     # :141
                if is_hsb:                                         # :142-146
                    hsb_imp = duplicator.Duplicator().run(
                        imp, 1, 3, z_src, z_src, t_src, t_src)
                    ic = image_converter.ImageConverter(hsb_imp)
                    ic.convert_hsb_to_rgb()
                    stack2.set_pixels(hsb_imp.plane(), n2)
                else:                                              # :147-150
                    rgb = composite_image.get_image_rgb(imp)
                    stack2.set_pixels(rgb, n2)
        imp.set_position(c1, z1, t1)                               # :153
        image_stack.set_stack(imp2, stack2)                        # :154, `resetStack()`
        imp2.set_position(1, 1, 1)                                 # :155
        ov = imp.overlay                                           # :158
        if ov is not None:                                         # :159-173
            first_c, last_c = c1, c1
            first_z, last_z = z1, z1
            first_t, last_t = t1, t1
            if imp.composite and imp.display_mode == composite_image.COMPOSITE:
                first_c = 1
                last_c = imp.n_channels
            if self.slices2 > 1:
                first_z, last_z = 1, self.slices2
            if self.frames2 > 1:
                first_t, last_t = 1, self.frames2
            overlay2 = overlay.duplicate(ov)
            if self.slices2 > 1 and self.frames2 > 1:
                overlay.crop_czt(overlay2, first_c, last_c,
                                 first_z, last_z, first_t, last_t)
            else:
                overlay.crop_czt(overlay2, c1, c1,
                                 first_z, last_z, first_t, last_t)
            imp2.set_overlay(overlay2)

    def composite_image_to_rgb(self, imp, title):
        """compositeImageToRGB, RGBStackConverter.java:176-223."""
        if imp.display_mode == composite_image.COMPOSITE:          # :177
            imp2 = imp.create_image_plus()                         # :178
            rgb = composite_image.update_image(imp)                # :179-180
            imp2.set_processor(title, rgb, COLOR_RGB)              # :180
            ov = imp.overlay                                       # :182
            overlay2 = None                                        # :183
            if ov is not None:                                     # :184-188
                overlay2 = overlay.duplicate(ov)
                overlay.crop_slices(overlay2, 1, imp.n_channels)
                imp2.set_overlay(overlay2)
            if self.image is not None and imp.get_window() is None:  # :189-191
                imp.set_image(imp2)
                imp.set_overlay(overlay2)
            else:                                                  # :192-193
                imp2.show()
            return                                                 # :194
        stack = image_stack.Stack(imp.width, imp.height, COLOR_RGB)  # :196
        c = imp.position[0]                                        # :197
        n = imp.n_channels                                         # :198
        for i in range(1, n + 1):                                  # :199-202
            imp.set_position(i, 1, 1)
            stack.add_slice(composite_image.get_image_rgb(imp))
        imp.set_position(c, 1, 1)                                  # :203
        imp2 = imp.create_image_plus()                             # :204
        image_stack.set_stack(imp2, stack)                         # :205
        imp2.set_title(title)
        info = imp.get_property("Info")                            # :206
        if info is not None:                                       # :207
            imp2.set_property("Info", info)
        imp2.set_properties(imp.properties_as_array())             # :208
        ov = imp.overlay                                           # :209
        overlay2 = None                                            # :210
        if ov is not None:                                         # :211-215
            overlay2 = overlay.duplicate(ov)
            overlay.crop_slices(overlay2, 1, imp.n_channels)
            imp2.set_overlay(overlay2)
        if self.image is not None and imp.get_window() is None:    # :216-218
            imp.set_image(imp2)
            imp.set_overlay(overlay2)
        else:                                                      # :219-222
            imp2.show()
            imp2.set_slice(c)

    def show_dialog(self):
        """showDialog, RGBStackConverter.java:252-270."""
        gd = GenericDialog("Convert to RGB")                       # :253
        gd.set_insets(10, 20, 5)                                   # :254
        gd.add_message("Create RGB image with:")                   # :255
        gd.set_insets(0, 35, 0)                                    # :256
        if self.slices1 != 1:                                      # :257
            gd.add_checkbox(f"Slices ({self.slices1})", True)
        gd.set_insets(0, 35, 0)                                    # :258
        if self.frames1 != 1:                                      # :259
            gd.add_checkbox(f"Frames ({self.frames1})", True)
        gd.set_insets(5, 20, 0)                                    # :260
        gd.add_message(self.get_new_dimensions() + "      ")       # :261
        gd.set_insets(15, 20, 0)                                   # :262
        gd.add_checkbox("Keep source", self.keep)                  # :263
        gd.add_dialog_listener(self)                               # :264
        gd.show_dialog()                                           # :265
        return not gd.was_canceled                                 # :266-269

    def dialog_item_changed(self, gd, e):
        """dialogItemChanged, RGBStackConverter.java:272-280."""
        global static_keep

        if self.slices1 != 1:                                      # :274
            self.slices2 = self.slices1 if gd.get_next_boolean() else 1
        if self.frames1 != 1:                                      # :275
            self.frames2 = self.frames1 if gd.get_next_boolean() else 1
        self.keep = gd.get_next_boolean()                          # :276
        if not IJ.is_macro():                                      # :277
            static_keep = self.keep
        message = gd.get_message()                                 # :278
        if message is not None:
            message.text = self.get_new_dimensions()
        return True                                                # :279

    def get_new_dimensions(self):
        """getNewDimensions, RGBStackConverter.java:282-288."""
        s1 = f"x{self.slices2}" if self.slices2 > 1 else ""        # :283
        s2 = f"x{self.frames2}" if self.frames2 > 1 else ""        # :284
        s = f"{self.width}x{self.height}{s1}{s2}"                  # :285
        mb = java_round_to_int(self.image_size * self.slices2 * self.frames2)  # :286
        return f"{s} ({mb}MB)"                                     # :287

    def sixteen_bits_to_rgb(self, imp):
        """sixteenBitsToRGB, RGBStackConverter.java:225-250 — a crop, a scale, then the
        wall.

            if (roi!=null) { r = roi.getBounds(); ... } else r = new Rectangle(0,0,w,h);
            for (int i=1; i<=stack1.getSize(); i++) {
                ip = stack1.getProcessor(i);
                ip.setRoi(r);
                ImageProcessor ip2 = ip.crop();
                ip2 = ip2.convertToByte(true);
                stack2.addSlice(null, ip2);
            }

        **The ROI is read once and applied to every slice** (`:226-234`), so a 16-bit stack
        with a selection converts the selection and the result is the selection's size —
        which is the only arm of this row that can change the image's dimensions.

        `convertToByte(true)` is *with* scaling, so each slice is mapped through its own
        processor's display range rather than through the image's — `image_processor.
        convert_to_byte`'s second argument, and the reason a 16-bit stack whose slices have
        different ranges comes out flatter than a 32-bit one would.

        The last three lines are `createImagePlus`, `convertRGBStackToRGB` and `show`,
        identical to `run`'s 8-bit arm, so this method's own work is the loop and the wall
        is `ij1/image_converter.py`'s.
        """
        roi = imp.roi                                              # :226
        if roi is not None:                                        # :229-233
            r = roi.bounds_rect()
        else:                                                      # :234
            r = (0, 0, imp.width, imp.height)
        stack1 = image_stack.stack_of(imp)                         # :236
        stack2 = image_stack.Stack(r[2], r[3], None)               # :237
        for i in range(1, stack1.size() + 1):                      # :238
            ip = stack1.get_processor(i)                           # :239
            ip2 = image_processor.crop(ip, r)                      # :240-241
            ip2 = image_processor.convert_to_byte(ip2, True)       # :242
            stack2.add_slice_processor(ip2)                        # :243
        imp2 = duplicator.create_image_plus(                       # :245-246
            imp, imp.title + " (RGB)", stack2)
        ic = image_converter.ImageConverter(imp2)                  # :247
        ic.convert_rgb_stack_to_rgb()                              # :248
        imp2.show()                                                # :249


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers. `IJ_Props.txt` `color07="Stack to RGB"`.
#: `ij1/converter.py:240` has been naming this row as unbuilt since #365 —
#: `Image > Type > RGB Color`'s stack arm hands a composite here — and the name it gives is
#: still right: this row's composite arm is the one that refuses.
#:
#: **No `BUILT_LABELS`**, which `executer.is_built`'s `label not in rows` fallthrough makes
#: the right declaration for a one-label module: the click `command-effects.tsv:171`
#: recorded is the guard at `:24-27` and it completes here.
MENU_ROWS = {"Stack to RGB": ""}                      # IJ_Props.txt color07
MENU_COMMAND = RGBStackConverter
