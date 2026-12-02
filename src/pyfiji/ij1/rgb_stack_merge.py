"""TRANSCRIPTION — ij/plugin/RGBStackMerge.java, `Image ▸ Color ▸ Merge Channels...`.

`Menus.java` registers it as `ij.plugin.RGBStackMerge` with no argument, so this is a
`PlugIn` and ADR 0008's command protocol fits: **no `PlugInFilterRunner` is needed**,
unlike `Find Maxima...`, `Save As ▸ Tiff...` and `Gaussian Blur...`, whose arithmetic is
also built. (~~*"and whose rows all still refuse"*~~ until #153: the second copy of
`filters3d.py`'s sentence, false since #106 built the runner and #145 lifted the two
dialogs. Only `Save As ▸ Tiff...` still refuses, and `executer.MECHANISM_GAPS` is where to
read that rather than here.)

Read `docs/wayfinder/rgb-stack-merge.md` before changing anything here. 102 rows of
ij1 1.54p were measured before a line of this was written, and five behaviours a reading
of the source alone would have got wrong are the reason.

smFRETanalyzer does not click. `smFRETChannelMapper.run` builds an `ImagePlus[3]` — target
in red, **null in green**, transformed source in blue — and calls
`RGBStackMerge.mergeChannels(channels, false)`, which is two lines: `new RGBStackMerge()`
and `mergeHyperstacks`. So the whole dialog below is unreachable from the port and the
merge itself is all of it.

THE HOLE IN THE ARRAY MOVES THE POSITION AND NOT THE COLOUR
==========================================================

`mergeHyperstacks` compacts the array first (`:270-282`): `images2[j] = images[i]` walks
`j` over the non-null entries while `colors[j] = defaultColors[i]` reads at the **original**
index. So `[target, null, source]` gives a two-channel image whose channels are red and
**blue** — channel 2 of the result is `defaultColors[2]`, not `defaultColors[1]`. Measured:
`[tgt8, null, src8]` and `[tgt8, src8]` differ in exactly that cell and in nothing else.

`[null, null, tgt8, src8]` is the same rule further along — blue and **white**.

FEWER THAN TWO CHANNELS IS `null`
================================

`if (channels<2) return null` (`:269`). Not an error, not a one-channel composite, and not
an empty image — a null, which a Java caller then dereferences. Four reference rows:
one image, one image beside a hole, two holes, and an empty array.

**IT EMPTIES THE STACKS IT WAS GIVEN**, AND THE SIZE GETTERS THEN LIE
====================================================================

With `keep=false` the triple loop calls `stacks[c].deleteSlice(1)` once per plane
(`:308-309`) instead of duplicating the processor, so **the merged stack shares the
sources' pixel arrays and the sources are left with empty stacks**. This is the second
instance of #88's caution — a public static that consumes the object you handed it — and
it is sharper here, because two ij1 getters go on answering as if nothing happened:
`getStackSize()` returns 1 when `stack.size()<=0` (`ImagePlus.java:1238-1246`) and
`getImageStackSize()` the same at 0 (`:1249-1257`). Measured: a three-slice source comes
back from a merge reporting a stack size of **1**, and `getStack().size()` is the only
reading that says 0.

smFRETanalyzer passes `keep=false`, so its target and its transformed source are both
damaged by the call. `image_stack.stack_of` caches for exactly this reason.

ONE COLOURED CHANNEL DECIDES EVERY CHANNEL'S PALETTE
====================================================

`allGrayLuts` is a scan over **all** the channels (`:321-327`) and it gates the colouring
of **each** (`:332`). So:

    every channel grey       -> every channel gets `defaultColors[i]`
    any channel coloured     -> **every** channel keeps its own palette

and `isColorLut` is the test — which is false for an *inverting* grey ramp. Measured, and
the pair is the finding: a merge of an inverting-LUT image is recoloured red and loses the
inversion, while a merge involving one cyan-LUT image leaves the other channels on the grey
ramp instead of colouring them. Two LUT questions that look like one.

Channels past `defaultColors.length` take the same `else`, because `colors` is
`new Color[channels]` filled only `if (i<defaultColors.length)` (`:277-278`) — reachable
only through the static door, since the dialog caps at seven.

THE FIRST CHANNEL DECIDES THE OUTPUT TYPE AND THE REST ARE RESCALED
==================================================================

The static does **no** bit-depth check; that guard is the row's (`:153-156`). What happens
instead is `ImageStack.addSlice(String, ImageProcessor)`'s `convertType`, which rescales
every later slice into the first one's depth *through its own display range* — see
`image_stack.Stack.add_slice_processor`. Measured: an 8-bit-then-16-bit merge is 8-bit and
the 16-bit 1000 arrives as **4**, while the channel's LUT still carries `0:65535`. So the
merged image's per-channel display ranges can describe pixels that no longer exist.

WHAT IS REFUSED, AND WHY EACH REFUSAL IS NARROW
===============================================

* **`imp.duplicate()`** (`:287`) — **built by
  [#94](https://github.com/aseeber/PyFiji/issues/94)**, and it was the shortest-lived of the
  three refusals. `isDuplicate` is asserted on sixteen reference rows and the arm it guards is
  one line.

  **No reference row reaches it, and that is a property of the instrument rather than of the
  class.** Both survey and generator build a fresh `ImagePlus` per slot, so two `tgt8` entries
  are two objects and `isDuplicate` — which is *identity*, not pixels (`:344-351`) — is false
  for every one of the eight repeating recipes. A **click** reaches it, because picking the
  same window in two `Choice` fields hands `mergeHyperstacks` the same object twice. So this
  arm's only assertion is `tests/test_rgb_stack_merge.py`'s own, driven by aliasing on purpose,
  and it is worth saying out loud that a reference of 109 rows measured *around* it.
* ~~**`mergeUsingRGBProjection`** (`:405-422`), reached from the dialog when a source is RGB
  *and* a channel past C3 is filled.~~ — **built**, using `ZProjector.do_rgb_projection`
  (`MAX_METHOD`) and `CompositeConverter.make_composite`. Two things about it are at its
  own docstring.
* **`imp2.flatten()`** (`:204`), reached only by `fourOrMoreChannelRGB` on a single plane.
  Flattening a composite needs the channel blend `composite_image`'s docstring says PyFiji
  has no renderer for, so this is that gap and not a new one.
* **`IJ.run("Channels Tool...")`** (`:131`), a window nothing backs — and the arm it sits
  in *returns* rather than merging, so the refusal is the whole behaviour of that arm.
* **A heterogeneous merge whose channels differ in shape.** `add_slice_processor`
  transcribes `:106-113`, so this is not refused; it is named here because ij1 pads or
  crops silently and the row's `:149-152` guard is what a click sees instead.

**The macro arm is *not* on that list, and a first draft had it there.** `:52-61` renames
`red=`/`green=`/`blue=`/`gray=` to `c1=`..`c4=` and calls `Macro.setOptions`, which the draft
refused on the grounds that PyFiji has no options rewriter. It has one — `macro.set_options`
— so the arm is four lines, and refusing it made the whole **row** unreachable from a
headless suite, because macro options are the only door into a `GenericDialog` without a
screen. A refusal that costs the coverage of everything behind it is worth checking twice.
"""
from __future__ import annotations

import numpy as np

from pyfiji.ij1 import color_processor, composite_converter, composite_image
from pyfiji.ij1 import generic_dialog, image_processor, shortfall
from pyfiji.ij1 import image_stack, lut, macro
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import COLOR_RGB, ImagePlus
from pyfiji.ij1.window_manager import WindowManager

#: `:10` — `private static String none = "*None*"`. The sentinel the dialog appends to
#: every Choice and the string `getName` returns when it finds nothing. Exact, asterisks
#: included: `getInitialNames`' answers are compared against it by the caller.
NONE = "*None*"

#: `:11` — `private static int maxChannels = 7`. The dialog's Choice count, the `index[]`
#: length and the `images[]` length. **Not `CompositeImage.MAX_CHANNELS`**, which is 8:
#: the dialog can offer seven and `mergeChannels` will take any number, so a nine-channel
#: merge is reachable through the static and comes back in COLOR mode rather than
#: COMPOSITE (`CompositeImage.java:66-67`). Measured, both.
MAX_CHANNELS = 7

#: `:12` — the substrings `getName`'s **second** scan looks for, one per channel, and they
#: are not the same words as the dialog's labels: the dialog says `C4 (gray)` and
#: `defaultColors[3]` is `Color.white`. So one channel has two names, and this is the one
#: that appears in a title.
COLORS = ("red", "green", "blue", "gray", "cyan", "magenta", "yellow")

#: `:271` — `defaultColors = {red, green, blue, white, cyan, magenta, yellow}`, as RGB
#: triples. **The same seven `composite_image.COLORS` starts with**, which is not a
#: coincidence and is also not the same list: that one has eight entries because
#: `CompositeImage` has eight channels, and its eighth is a second white. Read by index
#: `i` — the channel's position in the *caller's* array, not in the compacted result.
DEFAULT_COLORS = ((255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 255),
                  (0, 255, 255), (255, 0, 255), (255, 255, 0))

#: `:13-15` — `staticCreateComposite = true`, `staticKeep`, `staticIgnoreLuts`. Statics, so
#: the dialog opens on the last run's answers, and `staticCreateComposite`'s **true** is
#: the one that is not a zero value. `:85-89` writes all three back, but only when the run
#: was not a macro.
_static_create_composite = True
_static_keep = False
_static_ignore_luts = False


class NotTranscribed(shortfall.NotTranscribed):
    """A branch of `RGBStackMerge` PyFiji has not built, named rather than approximated.

    **The base is `shortfall`'s and not `RuntimeError`** — #102's, so that
    `Executer.run`'s catch-by-identity reaches these four arms and a refusal is not logged
    as a traceback. See `concatenator.NotTranscribed` for the argument and
    `tests/test_refusal_hierarchy.py` for the invariant.

    ADR 0008's rule: a transcription that guesses is worse than one that stops. The
    raisers are the duplicate arm, the `flatten` arm and the Channels-tool arm — each
    listed in the module docstring with why it is narrow.
    """


def merge_channels(images, keep_source_images: bool) -> ImagePlus | None:
    """mergeChannels, RGBStackMerge.java:28-31 — **the call smFRETanalyzer makes**.

        RGBStackMerge rgbsm = new RGBStackMerge();
        return rgbsm.mergeHyperstacks(images, keepSourceImages);

    Two lines, and the fresh instance is load-bearing: `ignoreLuts` is an instance field
    that only the dialog sets, so a static-door merge always runs with it **false** and
    the `allGrayLuts` scan alone decides the palettes. Measured per row.
    """
    return RGBStackMerge().merge_hyperstacks(images, keep_source_images)


def merge_stacks(red, green, blue, keep_source: bool) -> image_stack.Stack:
    """mergeStacks(ImageStack, ImageStack, ImageStack, boolean), `:361-364` — the static.

        RGBStackMerge merge = new RGBStackMerge();
        return merge.mergeStacks(red.getWidth(), red.getHeight(), red.getSize(),
                                 red, green, blue, keepSource);

    **`w`, `h` and `d` come from `red` alone**, which is why this overload cannot take a
    null red and why a green stack of another size is padded or cropped rather than
    rejected — see `RGBStackMerge.merge_stacks`. `Filters3D.filterRGB` is the one caller
    in the tree, and it always passes three stacks of one shape.
    """
    return RGBStackMerge().merge_stacks(red.width, red.height, red.size(),
                                       red, green, blue, keep_source)


def is_duplicate(index: int, images) -> bool:
    """isDuplicate, RGBStackMerge.java:344-351 — **identity, and only backwards**.

        for (int i=0; i<index; i++)
            if (images[index]==images[i]) return true;
        return false;

    Two things a digest could not tell you, both measured over sixteen rows:

    * the scan is `i < index`, so the **first** occurrence of a repeated image is never a
      duplicate and every later one is — `[a, a, a]` answers false, true, true;
    * `==` is reference identity, so two images with **identical pixels** are not
      duplicates of each other. `[a, c]` where `c` is a fresh build of `a`'s recipe
      answers false at both indices.

    A module function rather than a method because it reads no instance state; ij1 makes
    it private on the instance for want of anywhere else to put it.
    """
    return any(images[index] is images[i] for i in range(index))


def get_pixels(stack: image_stack.Stack | None, slice_index: int,
               color: int, blank: np.ndarray,
               scale_when_converting: bool = True) -> np.ndarray:
    """getPixels, RGBStackMerge.java:424-440 — the type dispatch, and four arms.

        if (stack==null) return blank;                              // :425-426
        Object pixels = stack.getPixels(slice);
        if (!(pixels instanceof int[])) {
            if (pixels instanceof byte[]) return (byte[])pixels;    // :429-430
            else {
                ImageProcessor ip = stack.getProcessor(slice);
                ip = ip.convertToByte(scaleWhenConverting);         // :432-434
                return (byte[])ip.getPixels();
            }
        } else                                                      // :436-439
            return ((ColorProcessor)cp).getChannel(color+1);

    * **The null arm returns the *shared* `blank`**, which `mergeStacks` allocates once
      per call (`:372`) — so every null channel of one merge aliases one array. Nothing
      writes through it, which is what makes the sharing invisible; it is transcribed as
      a parameter so it cannot accidentally become a fresh allocation per slice.
      `Filters3D.filterRGB` can never reach this arm, and the reference's `-+-+-` row is
      its purest reading: three shared zero arrays and an RGB stack of `ff000000`.
    * **The byte arm hands back the source's own array**, not a copy. `setRGB` reads it
      and writes elsewhere, so nothing observable follows — but it is why an inverted
      channel has to be inverted into a *new* array (see `invert`).
    * **`convertToByte(scaleWhenConverting)` scales to the processor's own display
      range**, and `scaleWhenConverting`'s field initialiser is **true** (`:21`). So a
      16-bit 1000 against a 0..65535 range arrives as 4 and a float NaN arrives as 0 —
      both measured. `ZProjector.doRGBProjection` is the one caller that ever turns it
      off (`setScaleWhenConverting(false)`, when summing with clipping).
    * **The RGB arm asks `getChannel(color+1)`**, so 4 — the alpha byte — is never
      requested, which is where a merge of an RGB source loses it.
    """
    if stack is None:                                               # :425-426
        return blank
    plane = stack.get_processor(slice_index)
    if stack.bit_depth == 8:                                        # :429-430
        return np.asarray(plane.pixels, dtype=np.uint8)
    if stack.bit_depth == 24:                                       # :436-439
        return color_processor.get_channel(plane, color + 1)
    # :432-434 — per processor, so per slice.
    return np.asarray(
        image_processor.convert_to_byte(plane, scale_when_converting).pixels,
        dtype=np.uint8)


def invert(pixels: np.ndarray) -> np.ndarray:
    """invert, RGBStackMerge.java:442-448 — and it looks wrong.

        byte[] pixels2 = new byte[pixels.length];
        System.arraycopy(pixels, 0, pixels2, 0, pixels.length);
        for (int i=0; i<pixels2.length; i++)
            pixels2[i] = (byte)(255-pixels2[i]&255);

    `-` binds tighter than `&`, so it is `(255 - signed) & 255` rather than
    `255 - (signed & 255)`. For a byte that read back as -56 (unsigned 200) that is
    `311 & 255` = 55, and `255 - 200` is also 55 — because `511 - v` is congruent to
    `255 - v` modulo 256, so the sign extension cancels out and the answer is the plain
    complement at every input. The copy is what matters instead: the byte arm of
    `get_pixels` hands back the **source's own array**, so inverting in place would
    invert the caller's image.

    Reached only through an **inverting LUT** on one of the three source stacks
    (`:374-376`, evaluated on slice 1 before the loop and applied to every slice). ij1's
    own test for that is `ImageProcessor.isInvertedLut`, which is a *different* rule from
    the `isColorLut` that decides `mergeHyperstacks`' palettes — see the module docstring.
    """
    return (255 - pixels.astype(np.int16) & 255).astype(np.uint8)


class RGBStackMerge:
    """`ij.plugin.RGBStackMerge`, the `PlugIn` behind `Image ▸ Color ▸ Merge Channels...`.

    Six instance fields (`:16-21`), and three of them decide something here:

        imp                     `WindowManager.getCurrentImage()`, set by `run(arg)` and
                                read **only** by `merge_using_rgb_projection` — which is
                                why that arm sizes its stack from the *front window*
                                rather than from the channels it was given.
        blank                   `new byte[w*h]`, allocated once per `merge_stacks` call
                                and shared by every null channel of it.
        ignore_luts             false unless the dialog's third checkbox set it, so a
                                static-door merge never has it true.
        auto_fill_disabled      set by `get_name` when channel 1 finds nothing, and it
        first_channel_name      turns the other six into `*None*` without a scan.
        scale_when_converting   `true` (`:21`), and only `ZProjector` ever clears it.
    """

    def __init__(self):
        self.imp: ImagePlus | None = None               # :16
        self.blank: np.ndarray | None = None            # :17
        self.ignore_luts = False                        # :18
        self.auto_fill_disabled = False                 # :19
        self.first_channel_name: str | None = None      # :20
        self.scale_when_converting = True               # :21

    # -- the menu entry point ----------------------------------------------
    def run(self, arg: str) -> None:
        """run, RGBStackMerge.java:23-26 — two lines.

            imp = WindowManager.getCurrentImage();
            mergeStacks();

        **No null check**, unlike every other `PlugIn` here: `imp` is only read by
        `merge_using_rgb_projection`, and `merge_stacks_dialog` starts from the window
        list rather than from the front image. So a click with nothing open reaches
        *"No images are open."* from `:36-38` and not from `IJ.getImage`.
        """
        self.imp = WindowManager.current_image               # :24
        self.merge_stacks_dialog()                           # :25

    def merge_stacks_dialog(self) -> ImagePlus | None:
        """mergeStacks(), RGBStackMerge.java:34-219 — the row's whole body.

        ij1 overloads the name three ways (no arguments, four, seven); Python cannot, so
        the no-argument one — *"Combines up to seven grayscale stacks into one RGB or
        composite stack"* — carries the suffix and the other two keep the plain name.
        The suffix is this file's, not ij1's.

        **The four-way dispatch at `:183-195` is the whole command**, and reading it in
        order matters because each test consumes what the one before it settled:

            isRGB && extraIChannels>0        -> mergeUsingRGBProjection   (refused)
            (createComposite && !isRGB)
                || mergeHyperstacks          -> mergeHyperstacks
            otherwise                        -> mergeStacks + optional makeComposite

        `extraIChannels` counts filled channels **past C3** (`:175-182`) and
        `createComposite` has already been forced true by any of them (`:164-172`), so the
        third arm is reachable with Create-composite ticked only when a source is RGB —
        which is `CompositeConverter.makeComposite`'s one call site in this file.

        Two orderings worth keeping straight, both ij1's. **The macro rewrite happens
        before the dialog is built** (`:52-61`), so `red=`/`green=`/`blue=`/`gray=` are
        renamed to `c1=`..`c4=` and the three checkboxes are forced false — a macro cannot
        ask for a composite through this row's old option names. And **`staticKeep` and
        friends are written back after the read** (`:85-89`) and only when the run was not
        a macro, so a macro merge does not move the dialog's defaults.
        """
        global _static_create_composite, _static_keep, _static_ignore_luts

        id_list = WindowManager.get_id_list()                # :35
        if id_list is None:                                  # :36-39
            self.error("No images are open.")
            return None
        # `:41-46` — one title per open image (windowed or batch mode) plus the sentinel.
        w_list = [WindowManager.get_image(image_id)          # :41-45
                  for image_id in id_list]
        titles = [imp.title if imp is not None else "" for imp in w_list] + [NONE]
        names = self.get_initial_names(titles)               # :47
        create_composite = _static_create_composite          # :48
        keep = _static_keep                                  # :49
        self.ignore_luts = _static_ignore_luts               # :50

        # `:52-61`, and it is the reason `trimKey` matters. `Macro.trimKey` cuts a label
        # at its first space and its first colon (`Macro.java:159-168`), so `C1 (red):` is
        # keyed `c1` — which is precisely what these four renames target. A macro written
        # against the row's *visible* words (`red=`, `green=`, `blue=`, `gray=`) is rewritten
        # to the keys the Choices actually answer to, in the options table itself, so every
        # `getNextChoiceIndex` below reads the caller's intent under a different name.
        #
        # `replaceAll` takes a regex and all four patterns are literal, so `str.replace` is
        # the same operation. `gray=` is the fourth and last, which is why C5, C6 and C7 have
        # no visible-word spelling at all.
        options = macro.get_options()                        # :52
        # `:53` is `IJ.macroRunning() && options!=null`. PyFiji has no `macroRunning` flag,
        # and it does not need one here: ij1's options are only ever set by `IJ.run`, which
        # sets that flag too, so the second term implies the first. `IJ.doCommand` sets
        # neither — which is `measuring.md` §4's last rule — so a *click* takes the `else`
        # in both implementations.
        is_macro = options is not None
        if is_macro:                                         # :54-61
            create_composite = keep = self.ignore_luts = False       # :55
            for word, key in zip(COLORS[:4], ("c1=", "c2=", "c3=", "c4=")):
                options = options.replace(f"{word}=", key)   # :56-59
            macro.set_options(options)                       # :60

        gd = generic_dialog.GenericDialog("Merge Channels")   # :63
        # `:64-70` — **the default is the sentinel under a macro**, not the autofilled name,
        # so a macro that names only `c1=` leaves the other six at `*None*` rather than at
        # whatever `getInitialNames` guessed from the open windows' titles.
        for i in range(MAX_CHANNELS):                         # :64-70
            gd.add_choice(f"C{i + 1} ({COLORS[i]}):", titles,
                          NONE if is_macro else names[i])
        gd.add_checkbox("Create composite", create_composite)   # :72
        gd.add_checkbox("Keep source images", keep)             # :73
        gd.add_checkbox("Ignore source LUTs", self.ignore_luts) # :74
        gd.show_dialog()                                        # :75
        if gd.was_canceled:                                     # :76-77
            return None
        index = [gd.get_next_choice_index() for _ in range(MAX_CHANNELS)]   # :78-81
        create_composite = gd.get_next_boolean()                # :82
        keep = gd.get_next_boolean()                            # :83
        self.ignore_luts = gd.get_next_boolean()                # :84
        if not is_macro:                                        # :85-89
            # **A macro run does not move the dialog's defaults.** `staticCreateComposite`
            # and friends are what the *next* dialog opens on, and `:55` has just forced all
            # three false for this run alone — writing them back would let one macro call
            # change what a later click is offered.
            _static_create_composite = create_composite
            _static_keep = keep
            _static_ignore_luts = self.ignore_luts

        # `:91-111` — the seven slots, and the **first filled one** sets the shape every
        # later check is against. `index[i] < len(w_list)` is what excludes the sentinel,
        # which is why the sentinel has to be last in `titles`.
        images: list[ImagePlus | None] = [None] * MAX_CHANNELS
        width = height = stack_size = bit_depth = slices = frames = 0
        for i in range(MAX_CHANNELS):                           # :98-111
            if index[i] < len(w_list):
                images[i] = w_list[index[i]]
                if width == 0:                                  # :102-109
                    first = images[i]
                    width, height = first.width, first.height
                    stack_size = first.stack_size()
                    bit_depth = first.bit_depth()
                    slices, frames = first.n_slices, first.n_frames
        if width == 0:                                          # :112-115
            self.error("Requires at least one source image or stack.")
            return None

        merge_hyperstacks = False                               # :117
        for img in images:                                      # :118-157
            if img is None:                                     # :120
                continue
            if img.stack_size() != stack_size:                  # :121-124
                self.error("The source stacks must have the same number of images.")
                return None
            if img.is_hyperstack():                             # :125-148
                if img.composite and img.display_mode != composite_image.COMPOSITE:
                    # `:126-133` — the arm that **does not merge**. It switches the
                    # source to composite mode, redraws, opens the Channels tool and
                    # returns, so a click on a colour-mode composite is a no-op plus a
                    # window. The mode change is transcribed; the window is not.
                    img.display_mode = composite_image.COMPOSITE   # :129
                    img.repaint_window()                            # :130
                    raise NotTranscribed(
                        "RGBStackMerge.mergeStacks' colour-mode-composite arm "
                        "(RGBStackMerge.java:126-133) sets the source to COMPOSITE and "
                        "then opens Channels Tool..., which nothing backs; the mode "
                        "change has been applied and no merge was done")
                if bit_depth == 24:                             # :135-138
                    self.error("Source hyperstacks cannot be RGB.")
                    return None
                if img.n_channels > 1:                          # :139-142
                    self.error("Source hyperstacks cannot have more than 1 channel.")
                    return None
                if img.n_slices != slices or img.n_frames != frames:     # :143-146
                    self.error("Source hyperstacks must have the same dimensions.")
                    return None
                merge_hyperstacks = True                        # :147
            if img.width != width or img.height != height:      # :149-152
                self.error("The source images or stacks must have the same width and "
                           "height.")
                return None
            if create_composite and img.bit_depth() != bit_depth:   # :153-156
                # The guard the **static door does not have**, which is why a
                # `mergeChannels` of an 8-bit and a 16-bit image succeeds and rescales
                # while a click refuses. See the module docstring.
                self.error("The source images must have the same bit depth.")
                return None

        stacks = [None if img is None else image_stack.stack_of(img)     # :159-161
                  for img in images]
        # `:163-172` — a filled channel past C3 forces a composite, and
        # `fourOrMoreChannelRGB` remembers that it was *not* asked for. `:171-172` sets
        # `createComposite = true` a second time, which the loop above has already done;
        # transcribed as ij1 wrote it, and a mutation removing it cannot be observed.
        four_or_more_channel_rgb = False
        for i in range(3, MAX_CHANNELS):
            if stacks[i] is not None:
                if not create_composite:
                    four_or_more_channel_rgb = True
                create_composite = True
        if four_or_more_channel_rgb:
            create_composite = True
        is_rgb = False                                          # :173
        extra_i_channels = 0                                    # :174
        for i in range(MAX_CHANNELS):                           # :175-182
            if images[i] is not None:
                if i > 2:
                    extra_i_channels += 1
                if images[i].bit_depth() == 24:
                    is_rgb = True

        if is_rgb and extra_i_channels > 0:                     # :183-184
            imp2 = self.merge_using_rgb_projection(images, create_composite)
        elif (create_composite and not is_rgb) or merge_hyperstacks:     # :185-187
            imp2 = self.merge_hyperstacks(images, keep)
            if imp2 is None:
                return None
        else:                                                   # :188-194
            rgb = self.merge_stacks(width, height, stack_size,
                                    stacks[0], stacks[1], stacks[2], keep)
            imp2 = image_stack.image_of("RGB", rgb)
            if create_composite:                                # :191-193
                imp2 = composite_converter.make_composite(imp2)
                imp2.set_title("Composite")
        # `:196-201` — the calibration of the **first non-null** source, and it stops at
        # the first one rather than checking they agree.
        for img in images:
            if img is not None:
                imp2.calibration = img.calibration
                break
        if four_or_more_channel_rgb:                            # :202-207
            if imp2.n_slices == 1 and imp2.n_frames == 1:
                raise NotTranscribed(
                    "RGBStackMerge.mergeStacks' flatten arm (RGBStackMerge.java:202-207) "
                    "flattens a COMPOSITE, so what it needs is not ImagePlus.flatten "
                    "— built by #526 — but the image that method paints over: "
                    "CompositeImage.updateImage's per-channel blend "
                    "(CompositeImage.java:226-262), the gap composite_image's docstring "
                    "names. ImagePlus.display_argb resolves ONE plane through ONE palette")
        imp2.show()                                             # :208
        if not keep:                                            # :209-218
            for img in images:
                if img is not None:
                    img.changes = False
                    img.close()   # :213
            if imp2.win is not None:                            # :216-217
                WindowManager.set_current_image(imp2)
        return imp2

    # -- the Choice defaults ------------------------------------------------
    def get_initial_names(self, titles) -> list[str]:
        """getInitialNames, RGBStackMerge.java:221-226 — seven calls, one state.

            for (int i=0; i<maxChannels; i++) names[i] = getName(i+1, titles);

        A loop, and the whole of its interest is that `get_name` mutates two fields as it
        goes, so the seven answers are one measurement rather than seven. Seventeen
        reference rows drive it.
        """
        return [self.get_name(i + 1, titles) for i in range(MAX_CHANNELS)]

    def get_name(self, channel: int, titles) -> str:
        """getName, RGBStackMerge.java:228-261 — two backwards scans and two sticky fields.

            if (autoFillDisabled) return none;                          // :229-230
            String str = "C"+channel;
            String name = null;
            for (int i=titles.length-1; i>=0; i--) {                    // :233
                if (titles[i].startsWith(str)
                        && (firstChannelName==null||titles[i].contains(firstChannelName))) {
                    name = titles[i];
                    if (channel==1) {
                        if (name==null || name.length()<3) return none;  // :236-238
                        firstChannelName = name.substring(3);            // :239
                    }
                    break;
                }
            }
            if (name==null) {                                            // :244
                for (int i=titles.length-1; i>=0; i--) {
                    int index = titles[i].indexOf(colors[channel-1]);
                    if (index!=-1 && (firstChannelName==null
                            || titles[i].contains(firstChannelName))) {
                        name = titles[i];
                        if (channel==1 && index>0)                       // :249-250
                            firstChannelName = name.substring(0, index-1);
                        break;
                    }
                }
            }
            if (channel==1 && name==null) autoFillDisabled = true;       // :255-256
            return name!=null ? name : none;

        Six behaviours, every one of them measured rather than reasoned about:

        * **The scans run backwards**, so the *last* matching title wins — and which C1
          title wins decides `firstChannelName`, which decides what all six other channels
          may match. `[C1-a.tif, C1-b.tif, C2-b.tif]` gives `C1-b.tif` and then `C2-b.tif`;
          taking the first C1 would have given `C1-a.tif` and then nothing.
        * **A C1 title shorter than three characters returns `*None*` at `:237-238` and
          does *not* set `autoFillDisabled`** — because `name` was found, so `:255`'s test
          is false. Measured: `[C1, C2-x]` gives `*None*` then `C2-x`.
        * **Exactly three characters is allowed**, and `substring(3)` of `"C1-"` is `""` —
          which `contains` accepts from every title, so an empty `firstChannelName` is a
          filter that matches everything rather than nothing.
        * **The colour scan is case-sensitive.** `[cells RED, cells GREEN]` finds nothing,
          and channel 1 finding nothing is what sets `autoFillDisabled` for the other six.
        * **`index>0` guards `substring(0, index-1)`**, and it is not only a bounds check:
          a title that *is* the colour word leaves `firstChannelName` **null**, so
          `[red, green, blue]` finds all three where `[cells red, ...]` filters the rest
          by `"cells"`.
        * **`titles!=null` inside both loops** (`:234`, `:247`) is dead — `titles.length`
          was already dereferenced at the top of each. Transcribed as absent rather than as
          a Python `is not None` that can never be false.
        """
        if self.auto_fill_disabled:                                  # :229-230
            return NONE
        prefix = f"C{channel}"                                       # :231
        name = None                                                  # :232
        for title in reversed(titles):                               # :233
            if title.startswith(prefix) and (                        # :234
                    self.first_channel_name is None
                    or self.first_channel_name in title):
                name = title                                         # :235
                if channel == 1:                                     # :236
                    if len(name) < 3:                                # :237-238
                        return NONE
                    self.first_channel_name = name[3:]               # :239
                break                                                # :241
        if name is None:                                             # :244
            for title in reversed(titles):                           # :245
                index = title.find(COLORS[channel - 1])              # :246
                if index != -1 and (                                 # :247
                        self.first_channel_name is None
                        or self.first_channel_name in title):
                    name = title                                     # :248
                    if channel == 1 and index > 0:                   # :249-250
                        self.first_channel_name = name[:index - 1]
                    break                                            # :251
        if channel == 1 and name is None:                            # :255-256
            self.auto_fill_disabled = True
        return name if name is not None else NONE                    # :257-260

    # -- the merge ----------------------------------------------------------
    def merge_hyperstacks(self, images, keep: bool) -> ImagePlus | None:
        """mergeHyperstacks, RGBStackMerge.java:263-342 — **what `mergeChannels` calls**.

        The five findings the module docstring opens with all live in this method. Reading
        it as five passes over the same list is the way to keep them apart:

            :264-269   count the non-null channels; **fewer than two is `null`**
            :270-282   compact `images` while reading `defaultColors` at the *original* index
            :283-289   one stack per channel, duplicating only a **repeated ImagePlus**
            :290-312   the triple loop, `t` outermost — and `deleteSlice(1)` when not keeping
            :313-342   the title, the `CompositeImage` wrap and the seven palettes

        **`imp` is `images[0]` of the *compacted* array** (`:290`), so the width, height,
        slice and frame counts come from the first non-null channel and not from the
        caller's slot 0. Every other channel's shape is unchecked here — that guard is the
        row's — so a shorter stack is silently truncated to what the loop asks for and a
        differently-sized plane is padded by `add_slice_processor`. Measured:
        `[tgt8, stk8]` (1 slice against 3) does not throw; it produces a two-channel
        single-plane image out of stk8's first slice.
        """
        n = len(images)                                              # :264
        channels = sum(1 for img in images if img is not None)        # :265-268
        if channels < 2:                                             # :269
            # Not an error and not a one-channel composite. Four reference rows.
            return None
        images2: list[ImagePlus] = []                                 # :270
        colors: list[tuple[int, int, int] | None] = []                # :272
        for i in range(n):                                            # :274-281
            if images[i] is not None:
                images2.append(images[i])                             # :276
                # `:277-278` — **the original index**, which is the whole of the
                # null-channel finding. `colors` is `new Color[channels]`, so a channel
                # past `defaultColors.length` is left null and takes the `else` below.
                colors.append(DEFAULT_COLORS[i] if i < len(DEFAULT_COLORS) else None)
        images = images2                                              # :282

        stacks: list[image_stack.Stack] = []                          # :283
        for i in range(channels):                                     # :284-289
            imp2 = images[i]
            if is_duplicate(i, images):                               # :286-287
                # **Live as of #94.** `imp.duplicate()` is `Duplicator.run(imp)` bracketed by
                # a `deleteRoi`/`setRoi` pair, so it never crops — see `image_plus.duplicate`.
                #
                # The consequence is the whole point of the arm and it is not the copy: `:288`
                # takes the **duplicate's** stack, so `keep=False`'s destruction eats the
                # copy's slices and leaves the source whole. A window picked twice therefore
                # survives where a window picked once is emptied, which is the one asymmetry
                # `srcsizes` would show if any reference row reached here.
                imp2 = imp2.duplicate()                               # :287
            stacks.append(image_stack.stack_of(imp2))                 # :288

        imp = images[0]                                               # :290
        w, h = imp.width, imp.height                                  # :291-292
        slices, frames = imp.n_slices, imp.n_frames                   # :293-294
        # `new ImageStack(w, h)` — **no bit depth**, which the first `addSlice` decides.
        # See `image_stack.Stack.add_slice_processor` for what that costs a mixed merge.
        stack2 = image_stack.Stack(w, h, None)                        # :295
        index = [0] * channels                                       # :297
        for _t in range(frames):                                     # :298
            for _z in range(slices):                                 # :299
                for c in range(channels):                            # :300
                    plane = stacks[c].get_processor(index[c] + 1)    # :301
                    # `:302` reads the source's slice label and `:305` writes it onto the
                    # merged slice. #90 dropped it — ADR 0007 had no per-slice store — and
                    # **#91 built one**, because `Concatenator` both reads and writes labels
                    # and its reference has a column for them. Inert for every row of
                    # #90's own reference, whose specimens carry no labels at all.
                    label = stacks[c].get_slice_label(index[c] + 1)   # :302
                    if keep:                                         # :303-304
                        plane = plane.like(plane.pixels.copy())
                    stack2.add_slice_processor(plane, label)          # :305
                    if keep:                                         # :306-307
                        index[c] += 1
                    else:                                            # :308-309
                        # **The destruction.** One slice off the front of the source's
                        # own stack per plane written, so `index[c]` never has to move.
                        stacks[c].delete_slice(1)

        title = imp.title                                            # :313
        if title.startswith("C1-"):                                  # :314-315
            title = title[3:]
        else:                                                        # :316-317
            title = "Merged" if frames > 1 else "Composite"
        imp2 = image_stack.image_of(title, stack2)                    # :318
        imp2.set_dimensions(channels, slices, frames)                 # :319
        imp2 = composite_image.wrap(imp2, composite_image.COMPOSITE,  # :320
                                    channels=channels)
        # `:321-327` — **one scan over every channel, gating every channel.** See the
        # module docstring: `isColorLut` is false for an inverting grey ramp, so an
        # inverted source is recoloured and a genuinely coloured one preserves the others.
        all_gray_luts = True
        for c in range(channels):
            if _is_color_lut(images[c]):                              # :323
                all_gray_luts = False
                break
        for c in range(channels):                                     # :328-339
            lo, hi = images[c].display_range()                        # :334-335, :337
            if c < len(colors) and colors[c] is not None \
                    and (self.ignore_luts or all_gray_luts):          # :332
                lut = composite_image.lut_from_color(colors[c])       # :333
            else:                                                     # :336-337
                lut = images[c].color_model.copy()
            lut.min, lut.max = lo, hi
            composite_image.set_channel_lut(imp2, lut, c + 1)         # :338
        # `:340` — **unconditional**, where `CompositeImage`'s constructor sets it only
        # when `channels != stackSize`. So a two-channel single-plane merge comes back
        # `openAsHyperStack` **true**, which a saved TIFF then says out loud. Measured on
        # every merge row.
        imp2.open_as_hyperstack = True
        return imp2                                                   # :341

    def merge_stacks(self, w: int, h: int, d: int, red, green, blue,
                     keep: bool) -> image_stack.Stack:
        """mergeStacks(int,int,int,ImageStack,ImageStack,ImageStack,boolean), `:366-403`.

        The RGB half: three 8-bit channels packed into one `ColorProcessor` per slice.
        `Filters3D.filterRGB` reaches it through the four-argument static, the row's third
        dispatch arm calls it directly, and `ZProjector.doRGBProjection` is the third
        caller.

        **`blank` is allocated once** (`:372`) and every null channel of this call gets
        that same array — see `get_pixels`. **The three `isInvertedLut()` tests are
        evaluated on slice 1 before the loop** (`:374-376`) and then applied to every
        slice, so a stack whose first slice has an inverting LUT has all of its slices
        inverted whatever the others carry.

        `slice` stays at 1 when not keeping, because the sources are being consumed from
        the front (`:387-393`) — and the three guards there are what stop one stack passed
        twice from being deleted twice. Measured: `keep=True` and `keep=False` give
        byte-identical output on every case, which is the control that says the deletion
        is bookkeeping and not arithmetic.

        `OutOfMemoryError` (`:398-401`) has no counterpart: ij1 catches it, reports it and
        returns the **partial** stack, which in Python is a `MemoryError` nobody can
        usefully resume from.
        """
        out = image_stack.Stack(w, h, COLOR_RGB)                      # :367
        inc = max(d // 10, 1)                                         # :368-369
        slice_index = 1                                               # :371
        self.blank = np.zeros((h, w), dtype=np.uint8)                 # :372
        inverted_red = (red.get_processor(1) if red is not None else None)   # :374
        inverted_green = (green.get_processor(1) if green is not None else None)  # :375
        inverted_blue = (blue.get_processor(1) if blue is not None else None)    # :376
        inverted = [_is_inverted_lut(p) for p in
                    (inverted_red, inverted_green, inverted_blue)]
        for i in range(1, d + 1):                                     # :378
            channels = [get_pixels(stack, slice_index, c, self.blank,  # :380-382
                                   self.scale_when_converting)
                        for c, stack in enumerate((red, green, blue))]
            for c in range(3):                                        # :383-385
                if inverted[c]:
                    channels[c] = invert(channels[c])
            packed = color_processor.set_rgb(*channels)                # :386
            if keep:                                                  # :387-388
                slice_index += 1
            else:                                                     # :389-392
                if red is not None:
                    red.delete_slice(1)
                if green is not None and green is not red:
                    green.delete_slice(1)
                if blue is not None and blue is not red and blue is not green:
                    blue.delete_slice(1)
            out.add_slice(packed)                                     # :394
            if i % inc == 0:                                          # :395
                IJ.show_progress(i / d)
        IJ.show_progress(1.0)                                         # :397
        return out                                                    # :402

    def merge_using_rgb_projection(self, images, create_composite: bool):
        """mergeUsingRGBProjection, RGBStackMerge.java:405-422.

        Two things about these eighteen lines are worth recording, because neither is
        obvious from the signature:

        * **`imp` is the plugin's own field**, i.e. `WindowManager.getCurrentImage()` from
          `run(arg)` — *not* one of the images being merged. So the temporary stack is
          sized from whatever window happened to be in front, and a front image of another
          size makes `addSlice` pad or crop every channel. Reached only from the click
          path, where `imp` is always set; `mergeChannels` leaves it null and cannot get
          here.
        * **It projects one slice per channel**, not one per stack slice, so this arm
          collapses a stack to a single RGB plane whatever its depth.
        """
        from pyfiji.ij1 import z_projector

        stack = image_stack.Stack(self.imp.width, self.imp.height, None)  # :406
        for img in images:                                                # :407-410
            if img is not None:                                           # :408
                stack.add_slice_processor(img.processor())                # :409
        imp2 = image_stack.image_of("temp", stack)                        # :411
        zp = z_projector.ZProjector(imp2)                                 # :412
        zp.set_method(z_projector.MAX_METHOD)                             # :413
        zp.do_rgb_projection()                                            # :414
        imp2 = zp.get_projection()                                        # :415
        if create_composite:                                              # :416
            imp2 = composite_converter.make_composite(imp2)               # :417
            imp2.set_title("Composite")                                   # :418
        else:                                                             # :419
            imp2.set_title("RGB")                                         # :420
        return imp2                                                       # :421

    def error(self, msg: str) -> None:
        """error, RGBStackMerge.java:450-452 — `IJ.error("Merge Channels", msg)`."""
        IJ.error("Merge Channels", msg)                               # :451

    def set_scale_when_converting(self, scale: bool) -> None:
        """setScaleWhenConverting, `:454-456` — `ZProjector.doRGBProjection`'s one caller.

        It clears the flag when summing with `ClipWhenSumming` set, so the sum's own
        clipping is not undone by a per-slice rescale. Nothing else in the tree calls it,
        and `get_pixels` is the only reader.
        """
        self.scale_when_converting = scale


# ---------------------------------------------------------------------------
# The helpers the methods above need across ADR 0007's boundary. (`_image_of` was one
# of them until #91, when `Concatenator` needed the same `new ImagePlus(String,
# ImageStack)` — two modules needing one rule is when the borrowed home stops being
# cheaper, so it is `image_stack.image_of` now, beside `stack_of` and `set_stack`.)
# ---------------------------------------------------------------------------

def _is_color_lut(imp: ImagePlus) -> bool:
    """`imp.getProcessor().isColorLut()`, ImageProcessor.java:328-347.

        IndexColorModel icm = getIndexColorModel();
        if (icm==null) return false;
        int mapSize = icm.getMapSize();
        ...
        for (int i=0; i<mapSize; i++)
            if ((reds[i] != greens[i]) || (greens[i] != blues[i])) { isColor = true; break; }

    **It has no map-size guard**, unlike `LookUpTable.isGrayscale`, which returns false
    below 256 entries (`lut.Lut.is_grayscale`). So the two are not each other's negation
    on a small palette, and this is the one `mergeHyperstacks` asks.

    `icm==null` is the RGB case: a `ColorProcessor` has a `DirectColorModel`, so an RGB
    source is never "colour LUT" and cannot turn `allGrayLuts` false. Measured.
    """
    if imp.image_type == COLOR_RGB:                                  # :330-331
        return False
    p = imp.color_model.palette.astype(np.int32)
    return bool(np.any((p[:, 0] != p[:, 1]) | (p[:, 1] != p[:, 2])))


def _is_inverted_lut(plane) -> bool:
    """`stack.getProcessor(1).isInvertedLut()` for a `Plane`, `:374-376`'s three tests.

    `Plane` carries no palette for a stack built by `ChannelSplitter.splitRGB` or by
    `Filters3D`, both of which produce the default grey ramp — so the honest answer for a
    plane with no palette is **false**, which is `ImageProcessor.isInvertedLut`'s own
    answer for the default colour model (`lut.Lut.is_inverted` on the identity ramp).

    Where a palette *is* present it is `lut.Lut.is_inverted`'s rule, which is not
    "reds[0] > reds[255]" — see there.
    """
    if plane is None:                                                # the `!=null?` guard
        return False
    palette = getattr(plane, "palette", None)
    if palette is None:
        return False
    return lut.Lut(palette).is_inverted()

#: `IJ_Props.txt`'s `color02`, and **the first row of `Image ▸ Color`** (#90). A `PlugIn` at a bare
#: class name, so `run("")` is the live path — and unlike `filters3d.MENU_ROWS`' five it takes ADR
#: 0008's protocol with nothing in parentheses at all.
#:
#: **Which clicks refuse, and at what, is this module's own prose and not this comment's.** The
#: registration comment in `executer._register_builtins` named three arms and one of them —
#: `ij.plugin.Duplicator` for the same `ImagePlus` chosen twice — went live in #94 without the
#: comment moving. A census beside the registration is a census in the wrong file.
#:
#: Every click that does merge, and every `RGBStackMerge.mergeChannels(images, keep)` call — which
#: is the one smFRETanalyzer makes — is asserted against 102 measured rows.
MENU_ROWS = {"Merge Channels...": ""}                     # color02
MENU_COMMAND = RGBStackMerge
