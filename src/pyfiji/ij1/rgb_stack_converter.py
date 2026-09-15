"""TRANSCRIPTION — ij/plugin/RGBStackConverter.java, `Image > Color > Stack to RGB`.

291 lines, one row, **two guards and three arms — and the arm the reference measured is a
guard.** `command-effects.tsv:171` records the same thing on both specimens —
`log=(Fiji Is Just) ImageJ: A 2 or 3 image stack, or a HyperStack, required` and
`threw=java.lang.RuntimeException: Macro canceled`, 56 ms and 46 ms — because specimen `a`
is a 17-slice stack and `b` a 16-slice one, and neither is composite. `size<2||size>3` is
true of both. So the cell grades `:24-27` and nothing else, which is
[#335](https://github.com/aseeber/PyFiji/issues/335)'s recurring finding: three of this
submenu's four non-window rows are measured reaching a type guard.

THE THREE LIVE ARMS CONVERGE ON ONE ABSENT PAIR
===============================================
That is this module's finding, and it is what makes the row cheaper to *price* than its
291 lines suggest:

| arm                       | `:37-47` | ends at                                       |
| ------------------------- | -------- | --------------------------------------------- |
| composite                 | `:38`    | a `CompositeImage`'s blended `getImage()`     |
| `GRAY16`                  | `:40`    | `ImageConverter.convertRGBStackToRGB` (`:248`)|
| `GRAY8`, 2 or 3 slices    | `:42-46` | `ImageConverter.convertRGBStackToRGB` (`:45`) |

The bottom two are the **same call**, and `ij1/image_converter.py` already refuses it by
name: its body is `ColorProcessor.setRGB` of three byte planes and then
`ImagePlus.setImage(Image)` and `ImagePlus.killStack`, neither of which ADR 0007's plane
source has a door for. So two of this row's three arms are not waiting on anything in
*this* file, and the 16-bit arm's own work — a crop to the ROI and a scaled
`convertToByte` per slice (`:238-243`) — is transcribed below and reaches that same wall.

The composite arm is the one with its own absence, and it has it **twice**: both
`compositeImageToRGB` (`:180`, the COMPOSITE-mode blend) and `convertHyperstack` (`:148`,
once per z and t) build a `ColorProcessor` out of `imp.getImage()` — the pixels a
`CompositeImage` *displays* after mixing its channels through their LUTs.
`ij1/image_plus.display_image` is the single-plane form of that call and
`ij1/composite_image.py` holds the modes and the per-channel LUTs, and what neither holds
is the mix. The hyperstack path wants one more thing on top — a `GenericDialog` whose
message `Label` is rewritten from a `DialogListener` as its two checkboxes move
(`:252-280`) — and it is named in the refusal's second clause rather than in its first,
because the blend is what both paths end at.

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

WHAT IS NOT TRANSCRIBED
=======================
* `CompositeImage.updateImage` and the blended `ImagePlus.getImage` behind it (`:148`,
  `:179-180`, `:201`) — the composite arm refuses by name.
* `GenericDialog.getMessage` and the `DialogListener` that rewrites it (`:252-280`) — the
  hyperstack path's dialog, named in the same refusal's second clause.
* `Duplicator` and `ImageConverter.convertHSBToRGB` (`:143-145`) — the `HSB_Stack`
  property arm inside `convertHyperstack`, below the refusal.
* `Overlay.crop` (`:167-171`) and `ImagePlus.setProperties` (`:108`, `:208`) — below the
  refusal; `ij1/overlay.py` has the first of them and nothing here reaches it.
* `WindowManager.getUniqueName` (`:97`) — below the refusal.
"""
from __future__ import annotations

from pyfiji.ij1 import (duplicator, image_converter, image_processor, image_stack,
                        undo)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import GRAY8, GRAY16
from pyfiji.ij1.shortfall import NotTranscribed

#: `:13`, `private static boolean staticKeep = true` — a class field, so it survives
#: between invocations and a macro run does not see the last click's answer (`:21` re-reads
#: it only when `!IJ.isMacro()`). Held at module level rather than on the class because
#: that is what `static` is, and because `ij1/rgb_stack_merge.py` keeps its own the same
#: way.
static_keep = True

#: The composite arm, named where the arm is. Not a `MENU_GAPS` entry and therefore not a
#: `command_survey.MECHANISM_NAMES` name: the row this module registers is built — its
#: measured click is the guard at `:24-27` — so declaring a mechanism here would put a name
#: in the queue with no refused row behind it. `channel_splitter.SPLIT_GREYS_ABSENT`'s rule.
BLEND_ABSENT = (
    "a CompositeImage's blended getImage(), which is the pixels a composite displays once "
    "its channels have been mixed through their LUTs: RGBStackConverter builds a "
    "ColorProcessor out of one at RGBStackConverter.java:148, :180 and :201, so every path "
    "of the composite arm ends there. ij1/image_plus.display_image is the single-plane "
    "form and ij1/composite_image.py holds the modes and the per-channel LUTs; the mix is "
    "what neither has. The hyperstack path wants one thing more before it — a "
    "GenericDialog whose message Label is rewritten from a DialogListener as its Slices "
    "and Frames checkboxes move (:252-280)")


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
        """compositeToRGB, RGBStackConverter.java:70-116 — the arm with its own absence.

        The fork at `:75-78` is `channels==images`, i.e. a composite with one z and one t,
        which goes to `compositeImageToRGB` and never sees a dialog. Everything else is a
        real hyperstack and asks first (`:93`). Both ends at the blend — see
        `BLEND_ABSENT`, and the module docstring for why the dialog is the second clause of
        that sentence rather than a refusal of its own.
        """
        raise NotTranscribed(f"PyFiji has no {BLEND_ABSENT} yet")  # :76, :93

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
