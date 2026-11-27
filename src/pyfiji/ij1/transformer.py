"""TRANSCRIPTION — ij/plugin/filter/Transformer.java, and four rows of `Image ▸ Transform`.

Ninety-two lines of ij1, three methods, four fields — and ij1's own one-line summary is
*"Implements the Flip and Rotate commands in the Image/Transform submenu"*
([#446](https://github.com/aseeber/PyFiji/issues/446)).

    setup(arg, imp)          the overlay, and which of two flag words                 :16-25
    run(ip)                  four arguments, two shapes, and the calibration          :27-77
    rotateOverlay(angle)     turn, then translate by the difference of the centres    :79-90

FOUR ROWS, ONE CLASS, AND THE ARGUMENT DECIDES WHICH *SHAPE* OF PLUGIN IT IS
============================================================================

`setup:21-24` is the whole of it:

    if (arg.equals("fliph") || arg.equals("flipv"))
        return IJ.setupDialog(imp, DOES_ALL+NO_UNDO);
    else
        return DOES_ALL+NO_UNDO+NO_CHANGES;

So the two flips are an **ordinary filter**: no `NO_CHANGES`, the runner keeps the pixels
and writes them back, and `IJ.setupDialog` may add `DOES_STACKS` so `run` is called once
per slice. The two rotations set `NO_CHANGES` and are called **once**, because they do not
edit the processor they were handed at all — they build a new `ImageStack` and hand it to
`imp.setStack`. One class, one `run`, and the flag word is where the two shapes part.

That is also why `plugin_filter_runner`'s `run(plane, …) -> Plane | None` contract fits
without an exemption: the flips return a plane and the rotations return `None`, which is
exactly what `NO_CHANGES` means on each. `lut_applier`'s `changes_the_image_itself` flag —
the loophole for a filter that edits the `ImagePlus` under a *cleared* `NO_CHANGES` — is
not needed here and is deliberately absent.

THE ORIGIN TRANSFORM RUNS ONCE PER SLICE, AND ON A STACK THAT IS THE FINDING
============================================================================

`run:30-36` and `:37-43` each end with

    if (transformOrigin && r.x==0 && r.y==0 && r.width==ip.getWidth() && r.height==ip.getHeight())
        cal.xOrigin = imp.getWidth()-1 - cal.xOrigin;

and `cal` is **the image's one `Calibration`**, fetched fresh at `:28` on every call. A
flip of a stack calls `run` once per slice (that is what `DOES_STACKS` is), so the
reflection `x -> w-1-x` is applied *n* times. It is its own inverse, so:

    3 slices, width 24, xOrigin 5     5 -> 18 -> 5 -> 18     ends flipped
    4 slices, width 24, xOrigin 5     5 -> 18 -> 5 -> 18 -> 5  ends **unmoved**

The pixels of every slice flip either way. The origin ends up where the *parity of the
slice count* puts it, and nothing in the class notices — there is a `firstSlice` field
(`:14`) guarding exactly this kind of once-per-image work, and `run` does not consult it.
Reproduced rather than repaired: the `origin` group of `docs/wayfinder/transformer-rows.md`
is ij1 answering for both parities.

**The guard is four terms and the fourth is the one that bites.** `r.width==ip.getWidth()`
asks whether the selection is the whole image, so a flip inside a selection moves the
pixels and leaves the origin alone — correct, because the origin is the image's. The one
crack is that `r` is read **after** `ip.flipHorizontal()` has run (`:31-32`), which is
harmless only because flipping does not resize.

**`ip.getWidth()` in the test and `imp.getWidth()` in the assignment** (`:33-34`) are two
different objects asked the same question, and they agree for every input this class can
see — a filter's processor is a slice of its image. Named because they are not the same
expression and a transcription that collapsed them would be making a claim ij1 does not.

THE ROTATIONS SWAP THE CALIBRATION, AND ONE OF THE FOUR SWAPS REACHES THE *Z* UNIT
==================================================================================

`:66-74` is four statements after the stack has been replaced:

    cal.pixelWidth = cal.pixelHeight; cal.pixelHeight = pixelWidth;
    if (!cal.getXUnit().equals(cal.getYUnit())) {
        String xUnit = cal.getXUnit();
        cal.setXUnit(cal.getYUnit());
        cal.setYUnit(xUnit);
    }

`Calibration.setXUnit:107-110` is `setUnit(unit)` — it writes the **default** unit field,
not an x-specific one, because ij1 stores `unit`, `yunit` and `zunit` and treats the first
as both the default and x's (`getXUnit:151-153` is `return unit`). And `getZUnit:159-161`
is `zunit!=null?zunit:unit`. So an image with `unit="mm"`, `yunit="cm"` and **no** z unit
reports a z unit of `mm` before `Rotate 90 Degrees Right` and `cm` after it: a rotation
*about* the z axis renames the axis it turns about. Two lines of another class decide it
and this one cannot see it happen. Measured in the `units` group rather than argued.

The swap is also **conditional on the two units differing**, which makes it a no-op for
every image whose calibration has one unit — the overwhelming majority — while
`pixelWidth`/`pixelHeight` swap unconditionally two lines above. A reader who expected the
four statements to travel together would be wrong about three quarters of them.

WHAT IS NOT HERE, AND WHAT `rotateOverlay` NOW REACHES
======================================================

**`Overlay.rotate` (`Overlay.java:355-368`) is now transcribed in `ij1/overlay.py` and
wired into `rotate_overlay:85`**, followed by `Overlay.translate` (`Overlay.java:196-199`,
called via `translate_double`) at `:86`. **It is unreachable on any image without an overlay**: `setup:19-20` leaves the
field `null` when `imp.getOverlay()` is null, and `:80` tests it. Where `Rotator` had to
reason about an *empty* overlay because its own `setup` manufactures one, this class has
the plain null and the arm is simply not taken.

For an image *with* an overlay, `RoiRotator.rotate` (`RoiRotator.java`) produces
`sub_pixel=True` polygon ROIs for area selections (`RECTANGLE`, `POLYGON`, `OVAL`, `POINT`),
so `:86`'s `Overlay.translate_double` reaches `Roi.translate` (`ij1/roi.py`), which still
refuses (`NotTranscribed`) on `sub_pixel=True` or fractional half-size shifts (`(w-h)/2.0`).
Non-subpixel `LINE` overlays on images where `(w-h)/2.0` is an integer rotate and translate
end to end.

`firstSlice` (`:14`, `:80`, `:89`) is a **dead guard**, and this is the second thing the
flag word decides. It exists so that a stack rotation turns the overlay once rather than
once per slice — but the rotating arms return `DOES_ALL+NO_UNDO+NO_CHANGES` with no
`DOES_STACKS` in it, so `run` is called exactly once and the field can never be read as
`false`. Transcribed as the dead field it is, the way `ij1/filler.py` keeps `sliceCount`,
because a reader checking this file against the Java needs the count to match.

WHAT THE REFERENCE MEASURED
===========================

`docs/wayfinder/transformer-reference.tsv` is ij1 1.54p answering for itself under `jjs`
with no Fiji running, built by `tools/transformer_reference.js` and diffed cell for cell by
`tools/transformer_survey.py --compare`. Findings in
`docs/wayfinder/transformer-rows.md`.
"""
from __future__ import annotations

from pyfiji.ij1 import (image_processor, image_stack, overlay as overlay_module,
                        plugin_filter, stack_processor)

#: `:22` — the flip arms' flag word, before `IJ.setupDialog` has had its say. `NO_UNDO`
#: rather than nothing, so the *"There is no Undo"* note `setupDialog:1270` appends to its
#: question is **not** shown for these two: that note is gated on `NO_CHANGES` being clear,
#: which it is here, so the flips are exactly the case that gets it.
FLIP_FLAGS = plugin_filter.DOES_ALL + plugin_filter.NO_UNDO

#: `:24` — the rotate arms', complete. `NO_CHANGES` is what makes them one call rather than
#: one per slice, and what lets `run` replace the image's stack out from under the runner.
ROTATE_FLAGS = plugin_filter.DOES_ALL + plugin_filter.NO_UNDO + plugin_filter.NO_CHANGES


class Transformer:
    """`Transformer implements PlugInFilter`, with four fields (`:11-14`).

    `imp` and `arg` are `setup`'s; `overlay` is the image's own, taken once at `:20` and
    never re-read; `firstSlice` is written at `:89` and read at `:80` and is dead for the
    reason the module docstring gives.

    **No `Measurements`, no statics, no dialog of its own.** The only thing this class asks
    a user is `IJ.setupDialog`'s *"Process all N images?"*, and that is `ij.IJ`'s question
    and not this class's — which is why there is no `showDialog` here and why three of the
    four rows have no state that outlives a click.
    """

    def __init__(self):
        self.imp = None                                      # :11
        self.arg = ""                                        # :12
        self.overlay = None                                  # :13
        self.first_slice = True                              # :14, read at :80, dead

    def setup(self, arg: str, imp) -> int:
        """`setup(String, ImagePlus)`, Transformer.java:16-25 — two flag words and a fetch.

            this.arg = arg;
            this.imp = imp;
            if (imp!=null) overlay = imp.getOverlay();
            if (arg.equals("fliph") || arg.equals("flipv"))
                return IJ.setupDialog(imp, DOES_ALL+NO_UNDO);
            else
                return DOES_ALL+NO_UNDO+NO_CHANGES;

        **The `else` catches everything, not just `right` and `left`.** A fifth argument —
        or the empty string a props row with a bare class name would pass — takes the
        rotating flag word and then falls off the end of `run`, which has no `else` either
        and returns having done nothing. So an unknown argument is a silent no-op with
        `NO_CHANGES` set, and `tools/macro_fork.py` already reads `:22` as a fork site for
        that reason. The `setup` group of the reference is where the sixth argument's answer
        is a cell rather than a reading.

        **`imp.getOverlay()` is asked once**, here, and `rotateOverlay` reads the field. An
        overlay added between the setup and the run is therefore not turned — which is not
        reachable from a click, and is the field's whole purpose: the overlay that gets
        rotated is the one the image had when the command started.

        `IJ.setupDialog` is four ways out and a `YesNoCancelDialog`; `ij1/ij.py` has the
        three that decide without a widget — a null image, a single slice, and a macro whose
        options do or do not contain `"stack "` — and ~~refuses on~~ **since
        [#620](https://github.com/aseeber/PyFiji/issues/620) shows a box on** the fourth,
        which is a click on a stack. So the flips run end to end on a single image and under
        a macro, and the stack-click arm asks its question in `ij.py` rather than here.
        """
        from pyfiji.ij1.ij import setup_dialog

        self.arg = arg                                       # :17
        self.imp = imp                                       # :18
        if imp is not None:                                  # :19
            self.overlay = imp.overlay                       # :20
        if arg in ("fliph", "flipv"):                        # :21
            return setup_dialog(imp, FLIP_FLAGS)             # :22
        return ROTATE_FLAGS                                  # :24

    def run(self, plane, *, roi=None, mask=None, snapshot=None):
        """`run(ImageProcessor)`, Transformer.java:27-77 — four arguments and no `else`.

            Calibration cal = imp.getCalibration();
            boolean transformOrigin = cal.xOrigin!=0 || cal.yOrigin!=0;
            if (arg.equals("fliph")) { ip.flipHorizontal(); …; return; }
            if (arg.equals("flipv")) { ip.flipVertical(); …; return; }
            if (arg.equals("right") || arg.equals("left")) { …; return; }

        Three `if`s with a `return` each and nothing after the last one, so a fifth
        argument leaves having changed nothing — see `setup` above for why that arm is
        reachable at all.

        **`transformOrigin` is computed before any arm runs** (`:29`) and read inside all
        four, which matters for the rotations: `:50-64` *assign* both origins, so a
        calibration whose origins were `(0, 0)` stays untransformed and one with either
        non-zero has both rewritten. The flag is the disjunction, so an image offset in `x`
        alone still has its `yOrigin` written by a rotation.

        Returns the flipped plane on the two flip arms and `None` on the rest, which is
        `plugin_filter_runner`'s contract reading `NO_CHANGES` off the flag words above.
        """
        cal = self.imp.calibration                           # :28
        # `:29`. Both arms below read it; it is deliberately not re-read after an arm has
        # written an origin, which is what makes a stack flip's per-slice reflection
        # reach the second slice at all.
        transform_origin = cal.x_origin != 0 or cal.y_origin != 0                  # :29
        if self.arg == "fliph":                              # :30
            out = image_processor.flip_horizontal(plane, roi)                      # :31
            x, y, w, h = image_processor.set_roi(plane, roi)                       # :32
            if (transform_origin and x == 0 and y == 0                             # :33
                    and w == plane.width and h == plane.height):
                cal.x_origin = self.imp.width - 1 - cal.x_origin                   # :34
            return out                                       # :35
        if self.arg == "flipv":                              # :37
            out = image_processor.flip_vertical(plane, roi)                        # :38
            x, y, w, h = image_processor.set_roi(plane, roi)                       # :39
            if (transform_origin and x == 0 and y == 0                             # :40
                    and w == plane.width and h == plane.height):
                cal.y_origin = self.imp.height - 1 - cal.y_origin                  # :41
            return out                                       # :42
        if self.arg in ("right", "left"):                    # :44
            self._rotate(plane, cal, transform_origin)
        return None                                          # :76-77

    def _rotate(self, plane, cal, transform_origin: bool) -> None:
        """`run:44-75`'s third arm — the stack, the overlay and the calibration, in that order.

            StackProcessor sp = new StackProcessor(imp.getStack(), ip);
            if (arg.equals("right")) {
                s2 = sp.rotateRight();
                rotateOverlay(90);
                if (transformOrigin) {
                    double xOrigin = imp.getHeight()-1 - cal.yOrigin;
                    double yOrigin = cal.xOrigin;
                    cal.xOrigin = xOrigin; cal.yOrigin = yOrigin;
                }
            } else { … rotateLeft(); rotateOverlay(-90); xOrigin = cal.yOrigin;
                     yOrigin = imp.getWidth()-1 - cal.xOrigin; … }
            imp.setStack(null, s2);
            double pixelWidth = cal.pixelWidth;
            cal.pixelWidth = cal.pixelHeight; cal.pixelHeight = pixelWidth;
            if (!cal.getXUnit().equals(cal.getYUnit())) { … }

        A method here and one arm of `run` in ij1, because the `right`/`left` branch is
        thirty of the class's ninety-two lines and the two flips are six each.

        **The two locals are not decoration.** `:51-54` and `:60-63` each compute both new
        origins *before* assigning either, because the second reads the field the first
        would have overwritten — write them straight through and `right` sets `yOrigin` to
        the `xOrigin` it just clobbered. Kept as two temporaries here for that reason and
        not tidied into a tuple swap, which would be a third spelling of a rule ij1 states
        twice.

        **`imp.getHeight()` and `imp.getWidth()` are read *before* `setStack`** (`:51`,
        `:61` against `:66`), so both are the pre-rotation dimensions — which is what makes
        `right`'s `imp.getHeight()-1 - cal.yOrigin` the reflection of the *old* height. A
        transcription that swapped the stack first would read the new ones and put the
        origin off the image. The order is the finding, and it is one statement apart.

        **The overlay is turned before the stack is replaced too** (`:49`/`:58` against
        `:66`), so `rotateOverlay` sees the old width and height at `:81-82` and delegates
        to `Overlay.rotate` (`Overlay.java:355-368`) and `Overlay.translate` (`:196-199`).

        `imp.setStack(null, s2)` is `image_stack.set_stack`, which reshapes the flat slice
        list back onto the image's channel/slice/frame split and carries the labels — the
        labels `rotate_90_degrees` took off the source one slice at a time as it emptied it.
        """
        # `:45`. `stack_of` returns the image's own cached `Stack`, which is what ij1's
        # `imp.getStack()` does — and it matters, because `rotate_90_degrees` **empties**
        # it slice by slice as it builds the output. The damage is ij1's and it sticks to
        # the image, until `set_stack` below replaces the whole thing two statements later.
        sp = stack_processor.StackProcessor(image_stack.stack_of(self.imp), plane)  # :45
        if self.arg == "right":                              # :47
            s2 = sp.rotate_right()                           # :48
            self.rotate_overlay(90)                          # :49
            if transform_origin:                             # :50
                x_origin = self.imp.height - 1 - cal.y_origin                      # :51
                y_origin = cal.x_origin                                            # :52
                cal.x_origin = x_origin                                            # :53
                cal.y_origin = y_origin                                            # :54
        else:                                                # :56
            s2 = sp.rotate_left()                            # :57
            self.rotate_overlay(-90)                         # :58
            if transform_origin:                             # :59
                x_origin = cal.y_origin                                            # :60
                y_origin = self.imp.width - 1 - cal.x_origin                       # :61
                cal.x_origin = x_origin                                            # :62
                cal.y_origin = y_origin                                            # :63
        image_stack.set_stack(self.imp, s2)                  # :66
        pixel_width = cal.pixel_width                        # :67
        cal.pixel_width = cal.pixel_height                   # :68
        cal.pixel_height = pixel_width                       # :69
        if cal.get_x_unit() != cal.get_y_unit():             # :70
            x_unit = cal.get_x_unit()                        # :71
            cal.set_x_unit(cal.get_y_unit())                 # :72
            cal.set_y_unit(x_unit)                           # :73

    def rotate_overlay(self, angle: int) -> None:
        """`rotateOverlay(int)`, Transformer.java:79-90 — turn about the centre, then shift.

            if (overlay!=null && firstSlice) {
                double xcenter = imp.getWidth()/2.0, ycenter = imp.getHeight()/2.0;
                double diff1 = xcenter-ycenter, diff2 = ycenter-xcenter;
                Overlay overlay2 = overlay.rotate(angle,xcenter,ycenter);
                overlay2.translate(diff2,diff1);
                imp.setOverlay(overlay2);
            }
            firstSlice = false;

        **The translation is what makes a square rotation not a square rotation.** Turning
        about the image's centre leaves the overlay centred on `(w/2, h/2)`, but the
        *rotated image* is `h` wide and `w` tall and its centre is `(h/2, w/2)` — so the
        shift `(ycenter-xcenter, xcenter-ycenter)` is exactly the move from one centre to
        the other. On a square image both differences are zero and the call is a no-op;
        `docs/wayfinder/transformer-rows.md` has the non-square case.

        **`/2.0` and not `/2`**, unlike `Rotator.run:78`'s integer halving of the same two
        numbers (`ij1/rotator.py:441-444` is where that is argued). Both classes turn an
        overlay about the centre of an image and they disagree about where the centre of an
        odd-sized image is, by half a pixel, in two files.

        `firstSlice` is cleared on every call including the ones that do nothing, and read
        by nothing that can see `false` — see the module docstring.
        """
        was_first = self.first_slice
        self.first_slice = False                             # :89
        if self.overlay is None or len(self.overlay) == 0 or not was_first:  # :80
            return
        xcenter = self.imp.width / 2.0                       # :81
        ycenter = self.imp.height / 2.0                      # :82
        diff1 = xcenter - ycenter                            # :83
        diff2 = ycenter - xcenter                            # :84
        if isinstance(self.overlay, overlay_module.Overlay):
            overlay2 = self.overlay.rotate(                  # :85
                angle, xcenter, ycenter)
        else:
            overlay2 = overlay_module.rotate(                # :85
                self.overlay, angle, xcenter, ycenter)
        overlay2.translate_double(diff2, diff1)              # :86
        self.imp.set_overlay(overlay2)                       # :87


#: The four rows, from `IJ_Props.txt:192-196`'s `transform01`, `02`, `04` and `05`.
#: `transform03` between them is `Flip Z` and is `ij.plugin.StackReverser`, a different
#: class — so this class's rows are **not contiguous** in the props file, and the submenu
#: draws a stack reversal in the middle of them.
#:
#: The values are the parenthesised arguments, which is what `split_entry` hands `register`
#: and what `setup` dispatches on. `Rotate 90 Degrees Right` is `"right"` and comes *before*
#: `Left` in the file; the dict is in the file's order rather than the menu reader's, so a
#: diff against `IJ_Props.txt` is a line-for-line read.
MENU_ROWS = {
    "Flip Horizontally": "fliph",                            # IJ_Props.txt:192
    "Flip Vertically": "flipv",                              # :193
    "Rotate 90 Degrees Right": "right",                      # :195
    "Rotate 90 Degrees Left": "left",                        # :196
}
MENU_COMMAND = Transformer

#: Every row in `MENU_ROWS`, because a click on each of the four reaches what ij1's click
#: reaches. A label in `MENU_ROWS` and not here classifies as `an unbuilt arm` and stays in
#: the backlog (`command_survey.classify_row`), which is what this tuple is for, and
#: `executer.ROW_DECLARATIONS` requires it of any module declaring more than one label.
#:
#: `rotate_overlay` now delegates to `Overlay.rotate` (`Overlay.java:355-368`) and
#: `Overlay.translate` (`Overlay.java:196-199`, via `translate_double`); images without
#: an overlay skip the arm at `:80`, and sub-pixel or fractional shifts still meet
#: `Roi.translate:295-298`.
BUILT_LABELS = tuple(MENU_ROWS)
