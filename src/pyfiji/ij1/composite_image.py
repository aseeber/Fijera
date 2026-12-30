"""TRANSCRIPTION — ij/CompositeImage.java, the three display modes and their LUTs.

ij1 wraps a multi-channel `ImagePlus` in a `CompositeImage` at three call sites — the
samples path (`URLOpener.java:42-51`), the RGB48 read (`FileOpener.java:135-142`) and the
ordinary open (`Opener.makeComposite`) — and what the wrap decides is **how the channels
reach the screen**, not what the pixels are.

ADR 0007 made that a *mode* rather than a subclass, so this is a function over an
`ImagePlus` and not a class: `wrap(imp, mode)` returns the image it was handed.
The divergence that follows from having no subclass is worth naming — ij1's `new
CompositeImage(imp, mode)` produces a **different object with a new `setID()`**, and
`ImagePlus.java:137-158` copies one back into a plain image field by field. Nothing
observable in #43's reference reads an image's identity (`Undo` does, and it is reset
across an open), so the same object is returned; a ticket that makes identity observable
owns the difference.

WHAT THE THREE MODES ACTUALLY DECIDE, WHICH IS ONE LINE
=======================================================
`updateImage` is the only place a mode reaches the front processor's colour model:

    if (mode!=COMPOSITE) {                                          // :226
        if (newChannel) {
            setupLuts(nChannels);
            LUT cm = lut[currentChannel];
            if (ip!=null && !(ip instanceof ColorProcessor)) {       // :230
                if (mode==COLOR)                                    // :231
                    ip.setLut(cm);                                  // :232
                if (!(cm.min==0.0&&cm.max==0.0))
                    ip.setMinAndMax(cm.min, cm.max);                // :233-234

**COMPOSITE never reaches the branch, and GRAYSCALE reaches it and skips the `setLut`.**
So two of the three modes leave the palette the reader installed exactly where it was, and
only COLOR replaces it with the current channel's. COMPOSITE instead sets the channel LUTs
on `cip[]` — the fresh processors `setup` pulls out of the stack (`:136-141`) — which is a
different set of objects from the one the canvas reads.

`:230`'s `!(ip instanceof ColorProcessor)` is the one term of that block PyFiji does not
carry, and it is guarded twice over rather than dropped: no path here makes a packed-RGB
image a composite (`Opener.makeComposite` excludes `COLOR_RGB` outright, and both
`URLOpener` arms exclude it by channel count), and `command_survey.lut_string` returns
`"direct"` for that type before it reads a palette at all.

That single line is the whole of [#52](https://github.com/aseeber/PyFiji/issues/52)'s
opening question. #51 predicted the four-versus-two `img.lut` divergence was *"not yet
explicable from source"* and offered a channels-only rule; both red rows turn out to be red
**in their own bytes** — `FluorescentCells.tif` through a ColorMap tag its reader installs
and `Rat_Hippocampal_Neuron.tif` through this line, being the only one of the six that says
`mode=color`. `tests/test_composite_image.py` is where that is measured.

TWO PALETTE STORES, AND THE REFERENCE THAT INSISTED ON THEM
==========================================================
`setup_luts` fills `ImagePlus.luts[]`, which is `CompositeImage.lut[]` (`:26`) — the
palettes the channels are *blended* through. `ImagePlus.color_model` is the other one,
`ImageProcessor.cm`, which a single plane is *drawn* through and which `img.lut` measures.
A first draft of this module made `luts[]` do both jobs, on the grounds that ADR 0007
collapses ij1's three copies of the display *range* into one; the palettes do not collapse,
and #28's `composite.tif` is the file that says so — `mode=composite`, `imp ch1 lut md5`
the file's own green channel LUT, `imp isInvertedLut` the grayscale ramp's `false`, one
image, both recorded. See `ImagePlus.color_model` for the one line that connects them.

**Blended RGB generation (`update_image` / `get_image_rgb`)** transcribes `updateImage`
(:210-338), `makeInvertedComposite` (:343-418) and `ImageProcessor.updateComposite`
(`ImageProcessor.java:2732-2828`) into a packed `0xFFrrggbb` `uint32` array per slice
position across `COMPOSITE` (Sum, Max, Min and Invert projections over `active[]`),
`COLOR` and `GRAYSCALE` modes. Canvas `QImage` formatting in `ui/canvas.py` is separate.
"""
from __future__ import annotations

import math
import os

import numpy as np

from pyfiji.ij1.lut import SIZE as LUT_SIZE, Lut, grayscale

try:
    import fijera_accel as _fijera_accel
except ImportError:
    _fijera_accel = None

# CompositeImage.java:13 — the four display modes, and `:12`'s own comment says
# TRANSPARENT *"has not yet been implemented"*. It is still a legal argument, because
# `:45-46` clamps rather than raises; see `wrap`.
COMPOSITE = 1
COLOR = 2
GRAYSCALE = 3
TRANSPARENT = 4

#: `:14` — `public static final int MAX_CHANNELS = 8`. Two separate things hang off it:
#: COMPOSITE falls back to COLOR above it (`:66-67`), and channel 9 onward gets white
#: rather than an index into `COLORS` (`:156`, `:163-164`).
MAX_CHANNELS = 8

#: `:15` — `colors = {red, green, blue, white, cyan, magenta, yellow, white}`, as RGB
#: triples. **Seven distinct colours in eight slots**: entries 3 and 7 are both white, so
#: an eight-channel composite has two identical channels by construction.
COLORS = ((255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 255),
          (0, 255, 255), (255, 0, 255), (255, 255, 0), (255, 255, 255))


def lut_from_color(rgb) -> Lut:
    """LUT.createLutFromColor, LUT.java:83-99 — a colour's own ramp.

        double rIncr = ((double)red)/255d;
        for (int i=0; i<256; ++i) rLut[i] = (byte)(i*rIncr);

    So pure red is `0..255, 0, 0` and white is the grayscale ramp. **`(byte)` truncates
    toward zero**, which is invisible on every entry of `COLORS` — each channel there is 0
    or 255, so the increment is exactly 0.0 or 1.0 — and visible the moment a colour comes
    from somewhere else, which `Image ▸ Color ▸ Channels Tool` is. Transcribed as the
    truncation rather than as a round, because a round would differ on 137 of the 256
    entries of a mid-grey.
    """
    ramp = np.arange(LUT_SIZE, dtype=np.float64)
    palette = np.stack([(ramp * (c / 255.0)).astype(np.uint8) for c in rgb], axis=1)
    # **`0.0`, not `None`** (#91). `new LUT(reds, greens, blues)` leaves ij1's two public
    # `double`s at their field initialisers (`LUT.java:11`, `:24-29`), and there is no flag
    # beside them — `ImageProcessor.setLut` reads `lut.min!=0.0||lut.max!=0.0` as "a range
    # was set" (`:1113-1119`) while `ImagePlus.getDisplayRangeMin` returns the raw field
    # (`:3133`). So an unranged colour LUT **answers 0/0** rather than falling back to the
    # pixel type's default, which is what `Concatenator.concatenateHyperstacks`' `copyLuts`
    # makes visible: a composite whose channel 1 came from here reports `0/0`. Measured on
    # the source specimen as well as on the concatenation.
    #
    # Every other caller assigns a range immediately afterwards (`setup_luts` from the
    # processor, `rgb_stack_merge` from the source image), so this is only ever the answer
    # for a LUT nobody gave one to — the same set of cases ij1 answers 0/0 for.
    return Lut(palette, 0.0, 0.0)


def lut_from_bytes(raw) -> Lut:
    """`:476-486` — a 768-byte channel LUT out of a TIFF, reds then greens then blues.

        if (bytes==null || bytes.length!=768)
            return createLutFromColor(Color.white);

    **A wrong length is white, not an error and not the channel's default colour.** So a
    truncated `LUTs` entry loses its colour and takes a grayscale ramp, where a *missing*
    entry (past `channelLuts.length`) takes `COLORS[i]` instead — the two failures land on
    different answers, which is ij1's.

    `raw` here is already the 256x3 palette `TiffHeader.channel_luts` holds, since
    `read_header` does the de-interleave tifffile hands it; the length test is on that
    shape.
    """
    if raw is None:
        return lut_from_color((255, 255, 255))
    palette = np.asarray(raw)
    if palette.shape != (LUT_SIZE, 3):
        return lut_from_color((255, 255, 255))
    return Lut(palette)


def setup_luts(imp, channels, channel_luts=(), display_ranges=()):
    """CompositeImage.setupLuts, `:147-175` — one `Lut` per channel, and where each comes from.

        if (displayRanges!=null && channels!=displayRanges.length/2)
            displayRanges = null;                                        // :151-152
        ...
        LUT lut2 = channels>MAX_CHANNELS?createLutFromColor(Color.white):null;
        for (int i=0; i<channels; ++i) {
            if (channelLuts!=null && i<channelLuts.length) {
                lut[i] = createLutFromBytes(channelLuts[i]);             // :158-160
                customLuts = true;
            } else if (i<MAX_CHANNELS)
                lut[i] = createLutFromColor(colors[i]);                  // :161-162
            else
                lut[i] = (LUT)lut2.clone();                              // :163-164
            if (displayRanges!=null) {
                lut[i].min = displayRanges[i*2];                         // :165-167
                lut[i].max = displayRanges[i*2+1];
            } else {
                lut[i].min = ip.getMin();                                // :168-171
                lut[i].max = ip.getMax();
            }
        }

    **The two guards land on opposite sides of all-or-nothing.** A `displayRanges` whose
    channel count disagrees with the file's is discarded *entirely* (`:151-152`), so a
    truncated stack loses its ranges rather than getting the wrong ones; the LUT loop has no
    such test and is bounded by `i<channelLuts.length`, so LUTs **are** applied partially.
    That asymmetry was already transcribed as `opener.apply_channel_luts` and moved here,
    which is where ij1 has it: `displayRanges` and `channelLuts` are read by nothing else in
    ij1 (`FileInfo.java:145-146` are consumed only by this class and by `FileOpener`'s RGB48
    guard), so applying them during the read was a misplacement — it reached a
    single-channel image, which in ij1 is never a `CompositeImage` at all.

    **No mode branch, because `setupLuts` has none.** Every mode gets the same per-channel
    palettes and ranges; what the mode decides is whether the *front processor* follows
    them, and that is `ImagePlus.color_model`'s one line. #28's `composite.tif` is the
    reference that says so — `mode=composite`, and its `imp ch1 lut md5` is the file's own
    green channel LUT while its `imp isInvertedLut` is the grayscale ramp's `false`.
    """
    ranges = tuple(display_ranges or ())
    if ranges and channels != len(ranges) // 2:                     # :151-152
        ranges = ()
    # `:153-154` — with no saved ranges and an unset processor range, ij1 rescans the
    # plane. PyFiji's `display_range()` already falls back to the plane when the Lut's
    # range is unset (ADR 0007), so the rescan is the fallback rather than a call.
    fallback = imp.display_range()
    above = lut_from_color((255, 255, 255)) if channels > MAX_CHANNELS else None
    for c in range(channels):
        if c < len(channel_luts):                                   # :158-160
            lut = lut_from_bytes(channel_luts[c])
            # `:160`. The flag says *somebody chose these*, and it is what decides
            # whether a re-saved TIFF carries its channel LUTs back out —
            # `FileSaver.saveDisplayRangesAndLuts` is gated on `hasCustomLuts()`. The
            # default red/green/blue two lines below do **not** set it, so the round
            # trip preserves a file's own LUTs and does not invent them for a composite
            # that never had any. See `ImagePlus.custom_luts`.
            imp.custom_luts = True
        elif c < MAX_CHANNELS:                                      # :161-162
            lut = lut_from_color(COLORS[c])
        else:                                                       # :163-164
            lut = Lut(above.palette.copy())
        imp.luts[c] = lut
        if ranges:                                                  # :165-167
            lut.min, lut.max = ranges[c * 2], ranges[c * 2 + 1]
        else:                                                       # :168-171
            lut.min, lut.max = fallback


def wrap(imp, mode=COLOR, channels=None,
         channel_luts=(), display_ranges=()):
    """CompositeImage's constructor, `:44-97`. Returns the image it was handed.

    `mode` defaults to COLOR because the one-argument constructor does (`:39-41`), and that
    default is load-bearing at the third call site: `Opener.makeComposite` uses it for a
    multi-channel file whose header names no mode, so such a file comes up **coloured**
    rather than blended.

    `channels`, `channel_luts` and `display_ranges` are ij1's `imp.getNChannels()` (`:48`)
    and `imp.getOriginalFileInfo()`'s two fields (`:76-80`); they are parameters here
    because PyFiji's `FileInfo` is six fields of forty and the two are read by this class
    alone. `channels=None` means read it off the image, which is what `:48` does.

    WHAT IS NOT TRANSCRIBED, AND WHY EACH ONE IS UNREACHABLE FROM THE THREE CALL SITES
    ---------------------------------------------------------------------------------
    * ~~**`:53-58`, the 24-bit arm.**~~ **BUILT BY #90**, which is what made it reachable:
      `RGBStackMerge.mergeStacks()`' third dispatch arm and `CompositeConverter`'s
      single-plane arm both hand a 24-bit image here. `boolean isRGB = imp.getBitDepth()==24`
      sends it through `getRGBStack` — `rgb_stack_of` below — and throws
      `"RGB stacks not supported"` for a stack of them, which a two-channel merge of an RGB
      source reaches: measured, one reference row. It stayed absent for three tickets
      because #43's three call sites all exclude 24-bit by channel count.
    * ~~**`:62-63`, `channels = stackSize` for a single-channel stack.**~~ **BUILT BY
      [#357](https://github.com/aseeber/PyFiji/issues/357)**, which is what made it
      reachable. This entry used to say the arm had no case, because all three of #43's
      call sites require more than one channel, and that inventing `dimensionsSet` would be
      inventing the field ADR 0007 removed. Both halves were wrong by one row:
      `CompositeConverter.run:47` hands the constructor a **single-channel** stack whenever
      `IJ.macroRunning()` is true, and `dimensionsSet` is not a dimension — it is a record
      of whether anyone declared the axes, which is a fact about history that the shape
      cannot supply. `image_plus.ImagePlus.dimensions_set` carries it; one writer
      (`ImagePlus.java:1290`), one reader (this line).
    * ~~**`:86-90`, the `active[]` flags.**~~ **BUILT**: initialized on `imp.active_channels`
      (length `MAX_CHANNELS`; all `True` in COMPOSITE, channel 1 alone otherwise) and read
      by `update_image`'s blend.
    * **`:83-85`, the `Info` property and `setProperties`.** Both already reach the image
      during the read (`opener._open_tiff`), which is where `FileOpener` puts them; the
      constructor is re-copying them off the old object, and there is no old object here.
    * **`:93-94`, `setRoi`/`setOverlay`.** Same: the wrap is carrying them across to a new
      object, and PyFiji mutates the one it has.

    **Those last two are `wrap`'s and not the constructor's**, and
    [#357](https://github.com/aseeber/PyFiji/issues/357) is where the difference started to
    matter: *there is no old object here* is true of this function and false of
    `new_composite` below, which builds a sibling and therefore carries all four of
    `:83-86` and `:93-94` across. Read the four bullets as *unreachable through this door*
    rather than as *untranscribed in this file*.
    """
    if mode < COMPOSITE or mode > GRAYSCALE:            # :45-46
        mode = COLOR
    if channels is None:
        channels = imp.n_channels                       # :48
    if imp.bit_depth() == 24:                           # :52-57
        if imp.stack_size() > 1:                        # :54-55
            raise ValueError("RGB stacks not supported")
        imp = rgb_stack_of(imp)                         # :56
        if channels == 1:                               # :60-61
            channels = 3
    stack_size = imp.stack_size()                       # :59
    if channels == 1 and stack_size <= MAX_CHANNELS and not imp.dimensions_set:
        channels = stack_size                           # :62-63
    if channels < 1 or stack_size % channels:           # :64-65
        raise ValueError(f"stacksize not multiple of channels: {stack_size} % "
                         f"{channels}")
    if mode == COMPOSITE and channels > MAX_CHANNELS:   # :66-67
        mode = COLOR
    imp.composite = True                                # :68, `compositeImage = true`
    imp.display_mode = mode                             # :47
    # `:71-74` — two conditions, one assignment. The first disjunct is the channels-only
    # case; the second is a repair, replacing a triple that does not multiply out rather
    # than trusting it. `set_dimensions` re-cuts the axes and copies `luts[0]` across the
    # new channel count, which is why the LUT setup below has to come after it.
    #
    # **The first disjunct cannot change the answer here**, and a mutation removing it
    # survived the suite before this comment existed. It needs `channels == stackSize`
    # while `channels*z*t != stackSize` — that is, `z*t != 1` on an image whose channels
    # already span the whole stack — and ADR 0007's shape makes that unconstructible:
    # `nC*nZ*nT` *is* the stack size, so `nC == stackSize` forces `nZ*nT == 1` and both
    # branches assign the same triple. In ij1 it is live, because `getNSlices()` reads a
    # field that can disagree with the data until `verifyDimensions` repairs it. Kept as
    # the transcription of `:71`; no test can distinguish it and none pretends to.
    z, t = imp.n_slices, imp.n_frames                   # :69-70
    if channels == stack_size or channels * z * t != stack_size:
        imp.set_dimensions(channels, stack_size // channels, 1)
    else:
        imp.set_dimensions(channels, z, t)
    setup_luts(imp, channels, channel_luts, display_ranges)
    if imp.display_mode == COMPOSITE:                   # :87-91
        imp.active_channels = [True] * MAX_CHANNELS
    else:
        imp.active_channels = [True] + [False] * (MAX_CHANNELS - 1)
    if channels != stack_size:                          # :95-96
        imp.open_as_hyperstack = True
    return imp


def new_composite(imp, mode=COLOR, channels=None,
                  channel_luts=(), display_ranges=()):
    """`new CompositeImage(imp, mode)` **as a second object**, `:44-97` — and #357 is the
    ticket `wrap`'s docstring said would own this.

    `wrap` above returns the image it was handed, on ADR 0007's grounds that nothing
    observable read an image's identity. `Image ▸ Color ▸ Make Composite` reads it: `run`
    hides the argument and shows the result (`CompositeConverter.java:71`, `:76`), so a table
    that records *which object is in front and what happened to the other one* can tell one
    object from two. `docs/wayfinder/composite-converter-reference.tsv`'s `cur.same` column
    is that reading, and it is `false` on all fourteen cases that reach the constructor —
    beside a `src.composite` of `false`, which says the source ij1 left behind is **still a
    plain image**.

    So this is `wrap` over a sibling rather than a third transcription of `:44-97`: the body
    is one call, and what is here is the seven statements of the constructor that only make
    sense once there are two objects to carry something between.

        stack2 = imp.getImageStack();                    // :58, the SAME stack
        setStack(imp.getTitle(), stack2);                // :75
        setCalibration(imp.getCalibration());            // :76
        setFileInfo(imp.getOriginalFileInfo());          // :77-82
        setProperty("Info", imp.getProperty("Info"));    // :83-85
        setProperties(imp.getPropertiesAsArray());       // :86
        setRoi(imp.getRoi());                            // :93
        setOverlay(imp.getOverlay());                    // :94

    **The stack is shared and not copied**, which is the half a reader is most likely to get
    wrong: `stack2` is the argument's own `ImageStack` for everything but the 24-bit arm, so
    the two images draw the same pixels and a write through either is seen by both. The
    sibling is therefore built over `imp.planes` — the same `PlaneSource` object — and
    `set_dimensions` rebinds the *field* rather than the source (`image_plus.py:1155`), which
    is what lets the composite be `2,1,1` while the image it came from is still `1,2,1`.
    `g8z2` is the case that says so.

    **Slice labels are copied and ij1 shares them.** `ImagePlus.set_slice_label` replaces the
    list rather than writing into it (`image_plus.py:1602-1603`), so sharing the object here
    would not reproduce ij1's sharing anyway; what is reproduced is the state at the moment
    of the call, which is all this row can observe — `:49-53`'s three labels are written
    before `:64` and nothing writes one afterwards.

    `luts` are **not** carried across: `setupLuts` inside `wrap` builds the channel palettes
    from scratch, which is `:87-91`'s own order, and `copy_luts` is the separate method for a
    caller that wants the source's.
    """
    from pyfiji.ij1.image_plus import ImagePlus

    out = ImagePlus(imp.title, imp.planes, imp.image_type,          # :75
                    calibration=imp.calibration)                     # :76
    out.slice_labels = (list(imp.slice_labels)
                        if imp.slice_labels is not None else None)
    # `:77-82` is `setFileInfo(imp.getOriginalFileInfo())`, and the two lines inside the
    # `fi!=null` guard read `fi.displayRanges` and `fi.channelLuts` into the fields
    # `setup_luts` takes as parameters here — which is `wrap`'s own docstring's reason for
    # having them as parameters, so they stay the caller's to pass.
    out.file_info = imp.file_info
    info = imp.get_property("Info")                                  # :83
    if info is not None:                                             # :84-85
        out.set_property("Info", info)
    out.props = dict(imp.props)                                      # :86
    out.roi = imp.roi                                                # :93
    out.overlay = imp.overlay                                        # :94
    # **`:62`'s `imp.dimensionsSet` is the ARGUMENT's flag**, read off the image handed to
    # the constructor rather than off the object being built — and `wrap` below reads it off
    # the object it is wrapping, which here is the sibling. Carrying it across is what makes
    # those two the same question. `g8t3` is the case that says so: three planes declared as
    # three frames come back `1,1,3` with `openAsHyperStack` true, and the same three planes
    # with the flag unset come back `2,1,1`-style channels-first.
    out.dimensions_set = imp.dimensions_set
    if channels is None:
        channels = imp.n_channels                                    # :48
    return wrap(out, mode, channels, channel_luts, display_ranges)


def reset(imp):
    """CompositeImage.reset, `:630-635` — a clamp and a rebuild.

        int nChannels = getNChannels();
        if (nChannels>MAX_CHANNELS && getMode()==COMPOSITE)
            setMode(COLOR);
        setup(nChannels, getImageStack());

    `setup` (`:130-145`) is `setupLuts(channels)` plus the `cip[]` cache ADR 0007's plane
    source replaces, so the rebuild is `setup_luts` — **the same eager form
    `complete_reset` above is**, and for its stated reason.

    **`setup`'s first arm is unreachable from this method's one caller.** `:131-135` returns
    early, dropping the LUTs, when slice 1 is a `ColorProcessor`; the caller is
    `CompositeConverter.run:66`, guarded by `imp.getBitDepth()!=8`, and the only bit depth
    that arm can see is 16 or 32 — a 24-bit image took the branch nine lines above it
    (`:28`). Named rather than written, because a transcription of it here would be a branch
    with no case, and `complete_reset`'s docstring already carries what `lut = null` means.

    The clamp is not the constructor's. `:66-67` turns a nine-channel COMPOSITE into COLOR
    **on the way in**; this one does it to an image whose channel count a later
    `setDimensions` widened, which is why both exist.
    """
    channels = imp.n_channels                                       # :631
    if channels > MAX_CHANNELS and imp.display_mode == COMPOSITE:   # :632-633
        set_mode(imp, COLOR)
    setup_luts(imp, channels)                                       # :634, `setup`


def rgb_stack_of(imp):
    """getRGBStack, CompositeImage.java:455-470 — one packed plane into three byte channels.

        ((ColorProcessor)ip).getRGB(r, g, b);
        ImageStack stack = new ImageStack(w, h);
        stack.addSlice("Red", r);
        stack.addSlice("Green", g);
        stack.addSlice("Blue", b);
        stack.setColorModel(ip.getDefaultColorModel());

    Called from the constructor's 24-bit arm alone, and `wrap` is that constructor. The
    **default** colour model is installed rather than the source's, which for a
    `ColorProcessor` is the only choice — an RGB processor has a `DirectColorModel` and no
    palette to carry, which is the same `icm==null` that makes
    `rgb_stack_merge._is_color_lut` false for RGB.

    Returns a fresh `ImagePlus` rather than a stack, because ADR 0007 has no
    `CompositeImage` object for `setStack` to be called on: the caller is `wrap`, which
    mutates the image it was handed, so the split has to arrive as an image. The three
    slices are **channels**, which is what `:60-61`'s `channels = 3` then says.

    `CompositeConverter`'s stack arm is the same de-interleave written out longhand
    (`CompositeConverter.java:102-112`), and the two differ only in whether the source is
    consumed — see there.
    """
    from pyfiji.ij1 import color_processor, image_stack
    from pyfiji.ij1.image_plus import GRAY8, ImagePlus
    plane = image_stack.stack_of(imp).get_processor(1)
    r, g, b = color_processor.get_rgb(plane)
    volume = np.stack([r, g, b])
    out = ImagePlus(imp.title, volume.reshape(1, 1, 3, imp.height, imp.width), GRAY8)
    out.calibration = imp.calibration
    # `stack.addSlice("Red", r)`, `"Green"`, `"Blue"` (`:465-467`) — **three labels, and
    # they were missing until [#357](https://github.com/aseeber/PyFiji/issues/357)**. The
    # quoted Java above has carried them since #90 and the transcription dropped them,
    # which nothing could see: #90's reference reads a merged stack's labels off
    # `RGBStackMerge`, and this arm's output only becomes a *named* stack once a row shows
    # it. `cur.labels` on `rgb1` is the cell that found it, on all four of its cases.
    out.slice_labels = ["Red", "Green", "Blue"]
    return out


def mode_for(description):
    """`URLOpener.java:45-49` — the mode a sample's ImageJ description asks for.

        int mode = IJ.COLOR;                                        // :45
        if (fi.description.indexOf("mode=composite")!=-1)            // :46-47
            mode = IJ.COMPOSITE;
        else if (fi.description.indexOf("mode=gray")!=-1)            // :48-49
            mode = IJ.GRAYSCALE;

    `"mode=gray"` and not `"mode=grayscale"` — the substring ij1 tests is the shorter one,
    so a header saying either matches. And `indexOf` means *anywhere* in the description,
    so the test is on the whole header rather than on a parsed line.

    **Not the same function as `rgb48_mode_for`**, which is the point of having two: see
    there. A first draft had them share one helper differing only by a default, which is
    what hid the difference.
    """
    if description is None:
        return COLOR                                                # :45
    if "mode=composite" in description:                             # :46-47
        return COMPOSITE
    if "mode=gray" in description:                                  # :48-49
        return GRAYSCALE
    return COLOR


def rgb48_mode_for(description):
    """`FileOpener.java:135-141` — the RGB48 arm's own pick, and it is the **mirror image**.

        int mode = IJ.COMPOSITE;                                    // :135
        if (fi.description!=null) {
            if (fi.description.indexOf("mode=color")!=-1)            // :137-138
                mode = IJ.COLOR;
            else if (fi.description.indexOf("mode=gray")!=-1)        // :139-140
                mode = IJ.GRAYSCALE;
        }

    **Different default *and* a different substring.** `URLOpener` starts at COLOR and tests
    for `mode=composite`; this starts at COMPOSITE and tests for `mode=color`. Sharing one
    helper with a `default` argument gets `mode=color` wrong — it would find neither
    `mode=composite` nor `mode=gray` and return the COMPOSITE default where ij1 returns
    COLOR. Unobservable on `hela-cells.tif`, which says `mode=composite` and comes out
    COMPOSITE either way, and wrong on any 48-bit RGB TIFF that does not.
    """
    if description is None:
        return COMPOSITE                                            # :135
    if "mode=color" in description:                                 # :137-138
        return COLOR
    if "mode=gray" in description:                                  # :139-140
        return GRAYSCALE
    return COMPOSITE


def mode_as_string(imp):
    """CompositeImage.getModeAsString, `:550-557` — `composite`, `color`, `grayscale`.

        switch (mode) {
            case COMPOSITE: return "composite";
            case COLOR: return "color";
            case GRAYSCALE: return "grayscale";
        }
        return "";

    The `""` fallback is reachable only through a `mode` outside 1..3, which `set_mode`
    rejects (`:45-46`) — so it is transcribed as the answer for an image `wrap` never
    touched, which is what `display_mode is None` means here.

    Read by `FileSaver.getDescriptionString` (`:731-734`) and by the Channels tool, and
    it is the whole of the `mode=` line an ImageJ TIFF carries. Its *readers* are
    `mode_for` and `rgb48_mode_for` above, which is why the three spellings have to
    agree exactly: `grayscale` is written in full and matched by the substring
    `mode=gray`.
    """
    return {COMPOSITE: "composite", COLOR: "color",
            GRAYSCALE: "grayscale"}.get(imp.display_mode, "")


def has_custom_luts(imp):
    """CompositeImage.hasCustomLuts, `:728-730` — `customLuts && mode!=GRAYSCALE`.

    Two conditions, and the second is easy to miss: a composite whose channel LUTs came
    out of a file still saves **no** `luts` metadata while it is displayed in grayscale
    mode, because `FileSaver.saveDisplayRangesAndLuts` asks this and not the flag. So
    switching `Image ▸ Color ▸ Channels Tool...` to Grayscale and re-saving loses the
    per-channel palettes — ij1's behaviour, and the reason this is a function here rather
    than a bare read of `imp.custom_luts`.
    """
    return imp.custom_luts and imp.display_mode != GRAYSCALE


def get_channel_lut(imp, channel=None):
    """CompositeImage.getChannelLut(), `:641-644`, and getChannelLut(int), `:648-654`.

        public LUT getChannelLut() {
            int c = getChannelIndex();
            return lut[c];
        }
        public LUT getChannelLut(int channel) {
            if (lut==null) setupLuts(getNChannels());
            if (channel<1 || channel>lut.length)
                throw new IllegalArgumentException("Channel out of range");
            return lut[channel-1];
        }

    **The no-argument form is not `getChannelLut(getChannel())`**, and the difference is
    `getChannelIndex()` (`:632-637`), which **clamps** where the one-argument form **raises**:

        int c = getChannel() - 1;
        if (c<0) c = 0;
        if (c>=lut.length) c = lut.length-1;

    So `crop`'s `:321` — the no-argument call — can never fail on a composite whose position
    has drifted past its channel count, and `run(imp,c..t)`'s `:432`/`:444` can. Both are
    reached by this command with the same image; only the door differs.

    Neither clones (`set_channel_lut` above does), so the caller holds the channel's own
    object. `run(imp,c..t)` relies on that — it reads a LUT here and hands it to
    `set_channel_lut`, which clones on the way in.
    """
    if channel is None:                                             # :641-644
        c = imp.position[0] - 1                                     # :633
        if c < 0:                                                   # :634
            c = 0
        if c >= len(imp.luts):                                      # :635-636
            c = len(imp.luts) - 1
        return imp.luts[c]
    if channel < 1 or channel > len(imp.luts):                      # :651-652
        raise ValueError("Channel out of range")
    return imp.luts[channel - 1]                                    # :653


def set_channel_lut(imp, lut, channel):
    """CompositeImage.setChannelLut(LUT, int), `:663-676`.

        lut[channel-1] = (LUT)table.clone();
        if (getWindow()!=null && channel==getChannel())
            getProcessor().setLut(lut[channel-1]);
        ...
        customLuts = true;

    **A clone, so the caller's LUT and the channel's are separate objects** — ij1 says so
    in its own comment and it matters: the Channels tool hands the same `LUT` to several
    channels in a loop.

    The `getWindow()!=null` guard on the front processor is transcribed as written. It is
    why a headless composite keeps whatever `color_model` it had while its channel LUT
    changes, which is the two-palette split `ImagePlus.color_model` documents — and it
    means this method's effect on a saved file is confined to `custom_luts` and
    `luts[c]`. `cip[]`, ij1's cache of per-channel processors, has no PyFiji counterpart:
    ADR 0007's plane source is the cache.

    Raises where ij1 raises (`:666-667`), with the same one-based bound.
    """
    if channel < 1 or channel > len(imp.luts):                      # :666-667
        raise ValueError("Channel out of range")
    imp.luts[channel - 1] = lut.copy()                              # :668
    if imp.win is not None and channel == imp.position[0]:          # :669-670
        imp.color_model = imp.luts[channel - 1]
    imp.custom_luts = True                                          # :675


def set_channel_color_model(imp, table):
    """CompositeImage.setChannelColorModel(IndexColorModel), `:679-681` — two lines.

        public void setChannelColorModel(IndexColorModel cm) {
            setChannelLut(new LUT(cm,0.0,0.0));
        }

    `new LUT(cm, 0.0, 0.0)` is ij1's *unset* range, which is `Lut()`'s `None` here (see
    `lut.Lut` on why the 0.0/0.0 sentinel is reproduced rather than replaced) — and it
    does not matter either way, because `set_current_channel_lut` below overwrites both
    fields from the channel's own. `LutLoader.showLut` is the caller, twice (`:124`,
    `:132`). #372.
    """
    set_current_channel_lut(imp, Lut(table.palette))                # :680


def set_current_channel_lut(imp, table):
    """CompositeImage.setChannelLut(LUT), `:643-657` — the **no-channel** overload.

        public void setChannelLut(LUT table) {
            int c = getChannelIndex();
            double min = lut[c].min;
            double max = lut[c].max;
            lut[c] = table;
            lut[c].min = min;
            lut[c].max = max;
            if (mode==COMPOSITE && cip!=null && c<cip.length) { ... }
            currentChannel = -1;
        }

    **Not `set_channel_lut` above.** That one is `setChannelLut(LUT, int)` (`:663-676`)
    and takes the channel; this one asks `getChannelIndex()` for the current one and —
    the difference that matters — **reads the channel's `min`/`max` out and puts them
    back over the new table** (`:645-649`). So a palette installed through this door
    never moves the display window, where one installed through the other carries
    whatever range its `LUT` had. Two methods, seven lines apart in the same file,
    opposite answers — which is why they are two names here rather than one with a
    default channel, the way `get_channel_lut` can afford to be.

    Its callers are `set_channel_color_model` above and `LutLoader.invertLut`'s composite
    arm (`LutLoader.java:174`), and the second is where the range restore is the whole
    point: `LUT.createInvertedLut` builds a table with no range at all.

    `currentChannel = -1` (`:656`) is a cache invalidation with no counterpart:
    `ImagePlus.color_model` derives the COLOR-mode answer from `luts[c]` on every read
    rather than installing it on a channel change, which is what that property's
    docstring is about. `cip[]` likewise — ADR 0007's plane source is the cache, the
    sentence `set_channel_lut` above already states.

    **It does not set `custom_luts`**, where `setChannelLut(LUT, int)` does (`:675`).
    That is ij1's and it is why a `Image ▸ Lookup Tables` click on a composite leaves the
    flag alone: the flag is the Channels tool's, and `LutLoader.showLut` is not it.
    #372.
    """
    c = imp.position[0] - 1                                         # :644, :626
    existing = imp.luts[c]                                          # :645-646
    imp.luts[c] = Lut(table.palette, existing.min, existing.max)    # :647-649


def set_luts(imp, luts):
    """CompositeImage.setLuts(LUT[]), `:590-597`.

        int channels = getNChannels();
        if (lut==null) setupLuts(channels);
        if (luts==null || luts.length<channels)
            throw new IllegalArgumentException("Lut array is null or too small");
        for (int i=0; i<channels; i++)
            setChannelLut(luts[i], i+1);

    **`luts.length<channels` and not `!=`**, so a longer array is accepted and its tail
    ignored. And because it goes through `setChannelLut`, every LUT is **cloned** and
    `custom_luts` ends up true — even when the array handed in is the one `getLuts()` just
    produced, which is exactly what `StackConverter.convertToGray32:219` does.

    That call is the whole reason this exists: it puts a composite's *pre-conversion* channel
    LUTs back over the ones `setStack`'s `resetDisplayRanges` has just derived from the new
    float pixels, so the display range a composite comes out of a 32-bit conversion with is
    the one it went in with. `docs/wayfinder/convert32-reference.tsv`'s `cmp8` row is the
    measurement: channel 1 comes back at 0..0 — an unranged colour LUT's answer — and not at
    the 150..150 its float pixels would give.
    """
    channels = imp.n_channels                                       # :591
    if luts is None or len(luts) < channels:                        # :593-594
        raise ValueError("Lut array is null or too small")
    for i in range(channels):                                       # :595-596
        set_channel_lut(imp, luts[i], i + 1)


def complete_reset(imp):
    """CompositeImage.completeReset, `:637-640` — `cip = null; lut = null;`.

    Two lines, and only the second is observable here. `cip` is ij1's cache of per-channel
    processors and ADR 0007's plane source is PyFiji's; `lut = null` is different, because
    every reader of the channel LUTs starts `if (lut==null) setupLuts(getNChannels())` —
    `getLuts` (`:577-578`), `getChannelLut` (`:625-626`), `setChannelLut` (`:665`),
    `resetDisplayRanges` (`:179-180`). **So nulling it does not clear the LUTs, it replaces
    them with the defaults** on the next read.

    That is visible and it took a reference row to notice: `cmp8cal`'s channel 1 comes back
    **red** rather than the cyan it was given, because `luts` was dropped at
    `StackConverter:197` (the image is calibrated) so `:219` never puts the clones back, and
    the rebuild is what is left. `cmp8` — the same specimen uncalibrated — comes back cyan.
    One line of ij1's, two rows apart, and neither the palette digest nor the range column
    could see it alone.

    The rebuild is **eager** here where ij1's is lazy. Equivalent as written, because the one
    caller (`ImagePlus.set_stack`) follows it immediately with `reset_display_ranges`, which
    is where ij1's own rebuild happens; a second caller would have to check that nothing
    reads the LUTs in between.
    """
    setup_luts(imp, imp.n_channels)


def reset_display_ranges(imp):
    """CompositeImage.resetDisplayRanges, `:177-190`.

        int channels = getNChannels();
        if (lut==null) setupLuts(channels);
        ImageStack stack2 = getImageStack();
        if (lut==null || channels!=lut.length || channels>stack2.getSize()
                || channels>MAX_CHANNELS)
            return;
        for (int i=0; i<channels; ++i) {
            ImageProcessor ip2 = stack2.getProcessor(i+1);
            ip2.resetMinAndMax();
            lut[i].min = ip2.getMin();
            lut[i].max = ip2.getMax();
        }

    **Channel `i`'s range comes from stack slice `i+1`**, which is only the same thing as
    "channel i's data" when the channels are the fastest axis and there is one z and one
    frame — and ij1 makes no such check. So for a 2-channel, 2-slice stack it reads slices 1
    and 2, which are (c1,z1) and (c2,z1): the first z only. Transcribed as the slice walk it
    is rather than as the per-channel statistic it looks like, because those differ for every
    hyperstack with more than one z.

    `resetMinAndMax` is the **processor's** and so per pixel type — 0..255 for 8-bit with no
    scan at all, `findMinAndMax` for 16- and 32-bit, nothing for RGB
    (`ImagePlus.reset_min_and_max` has the four arms).

    `ImagePlus.setStack` calls this when the bit depth changed (`ImagePlus.java:863-869`),
    which is every 32-bit conversion of a composite — and then
    `StackConverter.convertToGray32` may put the old LUTs straight back over it (`:219`). The
    two orders are measured as the `cmp8`/`cmp8cal` pair: with the LUTs restored the answer is
    the old range, without them it is what this method derived.
    """
    channels = imp.n_channels                                       # :178
    if channels != len(imp.luts) or channels > imp.stack_size() or channels > MAX_CHANNELS:
        return                                                      # :182-183
    for i in range(channels):                                       # :184-189
        # `stack2.getProcessor(i+1)` — the (i+1)th **slice**, which
        # `position_from_index` turns into a (c, z, t) triple.
        c, z, t = imp.position_from_index(i + 1)
        plane = imp.plane(c, z, t)
        imp.luts[i].min, imp.luts[i].max = _reset_range_for(imp, plane)


def _reset_range_for(imp, plane):
    """`ip2.resetMinAndMax()` then `getMin()/getMax()`, for one plane.

    **The four arms are `ImagePlus.reset_min_and_max`'s and this is a second spelling of
    them**, which the review flagged and which is kept deliberately — so the reason is here
    rather than left to be rediscovered as an accident.

    They cannot share one implementation as written, because they are two different
    operations over the same rule. `ImagePlus.reset_min_and_max` **clears** the stored range
    and lets `display_range()`'s per-type fallback answer later (ADR 0007, one store);
    `resetDisplayRanges` resets a processor it then throws away and keeps only the two
    numbers, for a slice that is *not* the image's current one. Collapsing them would mean
    either a clear that takes a plane argument or a getter with a side effect.

    What is shared is therefore the **rule**, and the rule is four lines. If a third caller
    appears, extract it then: the third instance is when a shape is known and two is when it
    is guessed. The risk this note exists to bound is drift — so
    `test_reset_min_and_max_is_the_processors_method_and_not_resetDisplayRange` and
    `test_resetDisplayRanges_reads_slice_i_plus_one_and_not_channel_i` pin the same four arms
    from both sides, and a change to one that is not made to the other fails.
    """
    from pyfiji.ij1 import float_processor
    from pyfiji.ij1.image_plus import COLOR_256, COLOR_RGB, GRAY8, GRAY32

    if imp.image_type in (GRAY8, COLOR_256):
        return 0.0, 255.0                    # ByteProcessor.java:476-478 — no scan
    if imp.image_type == COLOR_RGB:
        # `ColorProcessor` does not override `resetMinAndMax` and the base is empty
        # (`ImageProcessor.java:500`), so the range is **left alone** — which for a LUT
        # being overwritten means whatever it already held.
        return imp.luts[0].min, imp.luts[0].max
    if imp.image_type == GRAY32:
        return float_processor.find_min_and_max(plane)
    return float(plane.min()), float(plane.max())


def copy_luts(imp, source):
    """CompositeImage.copyLuts(ImagePlus), `:602-621` — **and it usually does nothing**.

        int channels = getNChannels();
        if (!imp.isComposite() || imp.getNChannels()!=channels) return;
        CompositeImage ci = (CompositeImage)imp;
        LUT[] luts = ci.getLuts();
        if (luts!=null && luts.length==channels) { lut = luts; cip = null; }
        int mode2 = ci.getMode();
        setMode(mode2);
        if (mode2==COMPOSITE) { ... active[i] = active2[i] ... }
        if (ci.hasCustomLuts()) customLuts = true;

    Nine call sites in the tree and every one of them hands it the image a command was
    *derived* from, so the guard is the interesting half: **a source that is not a composite
    makes the whole method a no-op**, and so does one whose channel count differs.
    `Concatenator.concatenateHyperstacks` (`:301`) is where that becomes visible, because
    the same method also decides `imp2`'s mode from the same source (`:297-300`): a plain
    multi-channel first image gives `mode = 0`, which `CompositeImage`'s constructor turns
    into **COLOR** (`:45-46`), and `copyLuts` then declines to change it. A composite first
    image gives its own mode and its own palettes. Measured, both ways round — and the
    reverse order of the same pair of specimens is what says the answer comes from
    `images[0]` and not from whichever is the composite.

    `lut = luts` is an assignment of the **array**, not a copy of it, so ij1 leaves the two
    images sharing one `LUT[]`; `getLuts()` however returns a fresh array of clones
    (`:583-590`), so the sharing stops at the array and the entries are already private.
    Transcribed as a list of clones for that reason.

    When `mode2 == COMPOSITE`, `active[]` (`:615-619`) is copied across as well.
    """
    channels = imp.n_channels                                       # :603
    if not source.composite or source.n_channels != channels:       # :604-605
        return
    luts = [table.copy() for table in source.luts]                  # :607-608, `getLuts()`
    if len(luts) == channels:                                       # :609-612
        # **`ip` is not touched**, and #91's first draft touched it. `cip = null` (`:611`)
        # drops the per-channel processor cache, which ADR 0007 has no counterpart for, and
        # `ip`'s own colour model is left alone until the next `updateImage` — measured: a
        # concatenated composite's front processor still carries the **grey ramp** its stack
        # gave it, whatever palettes came across. `set_channel_lut` writes `color_model` only
        # under `getWindow()!=null` (`:669-670`) for the same reason.
        imp.luts[:] = luts
    mode2 = source.display_mode                                     # :613
    set_mode(imp, mode2)                                            # :614
    if mode2 == COMPOSITE:                                          # :615-619
        src_active = get_active_channels(source)
        imp.active_channels = list(src_active[:MAX_CHANNELS])
    if has_custom_luts(source):                                     # :620-621
        imp.custom_luts = True


def set_mode(imp, mode):
    """CompositeImage.setMode(int), `:517-544` — a guard, a clamp and one palette reset.

        if (mode<COMPOSITE || mode>GRAYSCALE) return;
        if (mode==COMPOSITE && getNChannels()>MAX_CHANNELS) mode = COLOR;
        if (!(mode==COMPOSITE && mode==this.mode)) { ... active[i] = true ... }
        if (this.mode!=COMPOSITE && mode==COMPOSITE) img = null;
        this.mode = mode;
        ...
        if (mode==GRAYSCALE || mode==TRANSPARENT) ip.setColorModel(ip.getDefaultColorModel());
        Channels.updateChannels();

    **It refuses silently rather than clamping**, unlike the constructor at `:45-46`, which
    turns an out-of-range mode into COLOR. So `new CompositeImage(imp, 0)` is a COLOR
    composite and `setMode(0)` on an existing one changes nothing — two spellings of one
    validation with opposite answers, and `Concatenator.concatenateHyperstacks` reaches the
    first through `mode = 0` (`:297`).

    The nine-channels clamp is the constructor's too (`:66-67`), and it is here as well
    because the mode can be set after a `setDimensions` widened the channel count.

    `img`, `cip`, `rgbPixels`, `awtImage` and `currentChannel` are Java AWT render caches
    with no separate store under ADR 0007; `active[]` is updated on `imp.active_channels`
    and the GRAYSCALE arm's palette reset (`:541-542`) is reproduced on `imp.color_model`.
    """
    if mode < COMPOSITE or mode > GRAYSCALE:                        # :518-519
        return
    if mode == COMPOSITE and imp.n_channels > MAX_CHANNELS:         # :520-521
        mode = COLOR
    old_mode = imp.display_mode
    if not (mode == COMPOSITE and old_mode == COMPOSITE):           # :522-525
        imp.active_channels = [True] * MAX_CHANNELS
    if mode != old_mode and imp.base_color_model is not None:
        imp._color_model = imp.base_color_model
        imp.base_color_model = None
        imp._lut1 = None
    imp.display_mode = mode                                        # :528
    if mode == GRAYSCALE:                                          # :541-542
        imp.color_model = grayscale()
    elif mode == COLOR and imp.win is not None:
        imp._color_model = imp.luts[imp.position[0] - 1]
    # `:543`'s `Channels.updateChannels()` — **transcribed since #71 and unreachable until
    # [#535](https://github.com/aseeber/PyFiji/issues/535)**, because the window it refreshes
    # did not exist. A no-op whenever no `Channels Tool...` window is open, which is every
    # session that has not clicked that row and every test that has not built one.
    # `ij1/channels.update_channels` carries the rest; the import is local because `channels`
    # imports this module.
    from pyfiji.ij1 import channels

    channels.update_channels()                                     # :543


# ---------------------------------------------------------------------------
# Blended RGB rendering — updateImage (:210-418) + ImageProcessor.updateComposite
# ---------------------------------------------------------------------------

def get_active_channels(imp) -> list[bool]:
    """CompositeImage.getActiveChannels, `:513-515` — length `MAX_CHANNELS`."""
    active = getattr(imp, "active_channels", None)
    if active is None:
        if imp.display_mode == COMPOSITE:
            active = [True] * MAX_CHANNELS
        else:
            active = [True] + [False] * (MAX_CHANNELS - 1)
        imp.active_channels = active
    elif len(active) < MAX_CHANNELS:
        active.extend([False] * (MAX_CHANNELS - len(active)))
    return active


def set_active_channels(imp, flags) -> list[bool]:
    """Set the `active[]` mask (up to `MAX_CHANNELS` booleans) on a composite."""
    active = [bool(flags[i]) if i < len(flags) else False
              for i in range(MAX_CHANNELS)]
    imp.active_channels = active
    return active


def _channel_range(imp, c_idx: int, plane: np.ndarray) -> tuple[float, float]:
    """Channel display range matching `cip[i].setLut(lut[i])` / `setMinAndMax`."""
    from pyfiji.ij1 import float_processor
    from pyfiji.ij1.image_plus import COLOR_256, GRAY8, GRAY32

    lut = imp.luts[c_idx]
    # `ImageProcessor.setLut` (:212) skips `setMinAndMax` when `(lut.min == 0.0 &&
    # lut.max == 0.0)`: ByteProcessor keeps `0..255`, while Short/Float scan the plane.
    if lut.is_set and not (lut.min == 0.0 and lut.max == 0.0):
        lo, hi = float(lut.min), float(lut.max)
        if imp.image_type in (GRAY8, COLOR_256) and hi < lo:
            return 0.0, 255.0
        return lo, hi
    if imp.image_type in (GRAY8, COLOR_256):
        return 0.0, 255.0
    if imp.image_type == GRAY32:
        return float_processor.find_min_and_max(plane)
    return float(plane.min()), float(plane.max())


def _to_display_8bit(imp, plane: np.ndarray, lo: float, hi: float) -> np.ndarray:
    """Scale a channel plane to 8-bit indices matching `ip.create8BitImage()` + LUT range."""
    from pyfiji.ij1 import byte_processor, float_processor, short_processor
    from pyfiji.ij1.image_plus import COLOR_256, GRAY8, GRAY16, GRAY32

    if imp.image_type == GRAY32:
        return float_processor.to_display(plane, lo, hi)
    if imp.image_type == GRAY16:
        return short_processor.to_display(plane, lo, hi)
    if imp.image_type in (GRAY8, COLOR_256):
        return byte_processor.to_display(plane, lo, hi)
    raise ValueError(f"Unsupported composite image type: {imp.image_type}")


def _lut_rgb(palette: np.ndarray, indices: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Map 8-bit display indices through `palette` `(mapSize, 3)` -> `(R, G, B)` uint8."""
    rgb = palette[indices]
    return rgb[..., 0], rgb[..., 1], rgb[..., 2]


def _make_inverted_composite(imp, z: int, t: int, active: list[bool]) -> np.ndarray:
    """CompositeImage.makeInvertedComposite, CompositeImage.java:343-418."""
    from pyfiji.ij1 import color_processor, float_processor
    from pyfiji.ij1.image_plus import COLOR_256, GRAY8, GRAY16

    n_channels = imp.n_channels
    h, w = imp.height, imp.width
    if (
        _fijera_accel is not None
        and os.environ.get("FIJERA_NO_ACCEL") != "1"
        and imp.image_type in (GRAY8, COLOR_256, GRAY16)
    ):
        is_u16 = imp.image_type == GRAY16
        planes_a = []
        dluts_a = []
        pals_a = []
        ok_a = True
        ramp = np.arange(65536 if is_u16 else 256, dtype=np.float64)
        for c in range(n_channels):
            if not active[c]:
                continue
            pal = imp.luts[c].palette
            if pal.shape != (256, 3) or pal.dtype != np.uint8:
                ok_a = False
                break
            plane = imp.plane(c + 1, z, t)
            want_dt = np.uint16 if is_u16 else np.uint8
            if plane.dtype != want_dt:
                ok_a = False
                break
            lo, hi = _channel_range(imp, c, plane)
            with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
                scale = np.float64(255.0) / np.float64(hi - lo)
                v = float_processor.java_int(np.floor((ramp - np.float64(lo)) * scale))
            dluts_a.append(np.ascontiguousarray(np.clip(v, 0, 255).astype(np.uint8)))
            planes_a.append(np.ascontiguousarray(plane))
            pals_a.append(np.ascontiguousarray(pal))
        if ok_a:
            out_u32 = np.empty((h, w), dtype=np.uint32)
            if is_u16:
                _fijera_accel.composite_render_u16(planes_a, dluts_a, pals_a, 3, out_u32)
            else:
                _fijera_accel.composite_render_u8(planes_a, dluts_a, pals_a, 3, out_u32)
            return out_u32
    n_chn_active = sum(1 for c in range(n_channels) if active[c])
    sum_r = np.zeros((h, w), dtype=np.int32)
    sum_g = np.zeros((h, w), dtype=np.int32)
    sum_b = np.zeros((h, w), dtype=np.int32)
    for c in range(n_channels):                                     # :350-407
        if not active[c]:
            continue
        plane = imp.plane(c + 1, z, t)
        lo, hi = _channel_range(imp, c, plane)
        with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
            scale = np.float64(255.0) / np.float64(hi - lo)         # :371
            scaled = (plane.astype(np.float64) - np.float64(lo)) * scale
            v = float_processor.java_int(np.floor(scaled))          # :388-390
        v = np.clip(v, 0, 255).astype(np.intp)                      # :392-393
        pal = imp.luts[c].palette
        sum_r += pal[v, 0]
        sum_g += pal[v, 1]
        sum_b += pal[v, 2]
    offset = (n_chn_active - 1) * 255                               # :408-410
    new_r = np.clip(sum_r - offset, 0, 255).astype(np.uint8)        # :412-414
    new_g = np.clip(sum_g - offset, 0, 255).astype(np.uint8)
    new_b = np.clip(sum_b - offset, 0, 255).astype(np.uint8)
    return color_processor.pack_rgb(np.stack((new_r, new_g, new_b), axis=-1))


def _pack_single_channel_lut_bgra(palette: np.ndarray, idx: np.ndarray) -> np.ndarray:
    """Pack an 8-bit display plane + `(mapSize, 3)` palette into `(H, W)` `uint32` `0xFFrrggbb`."""
    import sys

    if sys.byteorder == "little" and palette.ndim == 2 and palette.shape[1] == 3:
        h, w = idx.shape
        bgra = np.empty((h, w, 4), dtype=np.uint8)
        p0 = palette[:, 0]
        p1 = palette[:, 1]
        p2 = palette[:, 2]
        if np.array_equal(p0, p1) and np.array_equal(p0, p2):
            g = p0[idx]
            bgra[..., 0] = g
            bgra[..., 1] = g
            bgra[..., 2] = g
        else:
            bgra[..., 2] = p0[idx]
            bgra[..., 1] = p1[idx]
            bgra[..., 0] = p2[idx]
        bgra[..., 3] = 255
        return bgra.view(np.uint32).reshape(h, w)
    from pyfiji.ij1 import color_processor

    r, g, b = _lut_rgb(palette, idx)
    return color_processor.pack_rgb(np.stack((r, g, b), axis=-1))


_COMPOSITE_IDENTITY_256 = np.arange(256, dtype=np.uint8)


def _classify_composite_palette(palette: np.ndarray):
    """Classify a `(256, 3)` LUT for zero-skip, pure-channel, and grayscale fast paths."""
    if palette.shape != (256, 3) or palette.dtype != np.uint8:
        return None
    pr = palette[:, 0]
    pg = palette[:, 1]
    pb = palette[:, 2]
    r_nz = bool(pr.any())
    g_nz = bool(pg.any())
    b_nz = bool(pb.any())
    r_id = r_nz and np.array_equal(pr, _COMPOSITE_IDENTITY_256)
    g_id = g_nz and np.array_equal(pg, _COMPOSITE_IDENTITY_256)
    b_id = b_nz and np.array_equal(pb, _COMPOSITE_IDENTITY_256)
    is_gray = np.array_equal(pr, pg) and np.array_equal(pr, pb)
    return (pr, pg, pb, r_nz, g_nz, b_nz, r_id, g_id, b_id, is_gray)


def _render_composite_band(
    imp,
    active_specs: list[tuple[np.ndarray, float, float, np.ndarray, tuple | None]],
    projection: str,
    y0: int,
    y1: int,
    out_bgra: np.ndarray,
    disjoint_pure_sum: bool,
    use_u16_sum: bool,
) -> None:
    """Render rows `[y0:y1]` of a multi-channel `COMPOSITE` image into `out_bgra`."""
    w = out_bgra.shape[1]
    strip_h = max(16, min(64, 65536 // max(w, 1)))
    if disjoint_pure_sum:
        for sy0 in range(y0, y1, strip_h):
            sy1 = min(sy0 + strip_h, y1)
            band = out_bgra[sy0:sy1]
            band[..., 0] = 0
            band[..., 1] = 0
            band[..., 2] = 0
            band[..., 3] = 255
            for plane, lo, hi, _pal, info in active_specs:
                idx = _to_display_8bit(imp, plane[sy0:sy1], lo, hi)
                _, _, _, r_nz, g_nz, b_nz, _, _, _, _ = info
                if r_nz:
                    band[..., 2] = idx
                if g_nz:
                    band[..., 1] = idx
                if b_nz:
                    band[..., 0] = idx
        return

    acc_dtype = np.uint8 if projection in ("MAX", "MIN") else (np.uint16 if use_u16_sum else np.int32)
    init_val = 255 if projection == "MIN" else 0
    sh_max = min(strip_h, y1 - y0)
    r_buf = np.empty((sh_max, w), dtype=acc_dtype)
    g_buf = np.empty((sh_max, w), dtype=acc_dtype)
    b_buf = np.empty((sh_max, w), dtype=acc_dtype)

    for sy0 in range(y0, y1, strip_h):
        sy1 = min(sy0 + strip_h, y1)
        sh = sy1 - sy0
        r_acc = r_buf[:sh]
        g_acc = g_buf[:sh]
        b_acc = b_buf[:sh]
        r_acc[:] = init_val
        g_acc[:] = init_val
        b_acc[:] = init_val

        for plane, lo, hi, pal, info in active_specs:
            idx = _to_display_8bit(imp, plane[sy0:sy1], lo, hi)
            if info is not None:
                pr, pg, pb, r_nz, g_nz, b_nz, r_id, g_id, b_id, is_gray = info
                if is_gray:
                    gv = idx if r_id else pr[idx]
                    if projection == "SUM":
                        if r_nz:
                            r_acc += gv
                            g_acc += gv
                            b_acc += gv
                    elif projection == "MAX":
                        if r_nz:
                            np.maximum(r_acc, gv, out=r_acc)
                            np.maximum(g_acc, gv, out=g_acc)
                            np.maximum(b_acc, gv, out=b_acc)
                    else:
                        np.minimum(r_acc, gv, out=r_acc)
                        np.minimum(g_acc, gv, out=g_acc)
                        np.minimum(b_acc, gv, out=b_acc)
                else:
                    if projection == "SUM":
                        if r_nz:
                            r_acc += idx if r_id else pr[idx]
                        if g_nz:
                            g_acc += idx if g_id else pg[idx]
                        if b_nz:
                            b_acc += idx if b_id else pb[idx]
                    elif projection == "MAX":
                        if r_nz:
                            np.maximum(r_acc, idx if r_id else pr[idx], out=r_acc)
                        if g_nz:
                            np.maximum(g_acc, idx if g_id else pg[idx], out=g_acc)
                        if b_nz:
                            np.maximum(b_acc, idx if b_id else pb[idx], out=b_acc)
                    else:
                        np.minimum(r_acc, idx if r_id else (pr[idx] if r_nz else 0), out=r_acc)
                        np.minimum(g_acc, idx if g_id else (pg[idx] if g_nz else 0), out=g_acc)
                        np.minimum(b_acc, idx if b_id else (pb[idx] if b_nz else 0), out=b_acc)
            else:
                cr, cg, cb = _lut_rgb(pal, idx)
                if projection == "SUM":
                    r_acc += cr
                    g_acc += cg
                    b_acc += cb
                elif projection == "MAX":
                    np.maximum(r_acc, cr, out=r_acc)
                    np.maximum(g_acc, cg, out=g_acc)
                    np.maximum(b_acc, cb, out=b_acc)
                else:
                    np.minimum(r_acc, cr, out=r_acc)
                    np.minimum(g_acc, cg, out=g_acc)
                    np.minimum(b_acc, cb, out=b_acc)

        band = out_bgra[sy0:sy1]
        if projection == "SUM":
            np.minimum(r_acc, 255, out=r_acc)
            np.minimum(g_acc, 255, out=g_acc)
            np.minimum(b_acc, 255, out=b_acc)
        band[..., 2] = r_acc
        band[..., 1] = g_acc
        band[..., 0] = b_acc
        band[..., 3] = 255


def update_image(imp) -> np.ndarray:
    """CompositeImage.updateImage, `:210-338` + `ImageProcessor.updateComposite`.

    Renders the composite's current `(c, z, t)` position into a packed `(H, W)` `uint32`
    `0xFFrrggbb` raster matching `new ColorProcessor(imp.getImage()).getPixels()`:

    * **`mode != COMPOSITE`** (`COLOR` or `GRAYSCALE`): renders channel `c` through
      `lut[c-1]` in `COLOR` mode or `imp.color_model` in `GRAYSCALE` mode, using that
      channel's display range.
    * **`mode == COMPOSITE` with `n_channels == 1`**: single-channel `ip.createImage()`
      through `imp.color_model` and the channel's display range.
    * **`mode == COMPOSITE` with `n_channels >= 2`**: combines all active channels across
      `SUM` (default, additive RGB clamped to `[0, 255]`), `MAX`, `MIN`, or `INVERT`
      (selected via the `"CompositeProjection"` image property).
    """
    import sys
    from concurrent.futures import ThreadPoolExecutor

    from pyfiji.ij1.image_plus import COLOR_256, COLOR_RGB, GRAY8, GRAY16

    c, z, t = imp.position
    n_channels = imp.n_channels
    ch = min(c, n_channels)                                         # :217
    current_channel = ch - 1                                        # :221
    mode = imp.display_mode if imp.display_mode is not None else COLOR

    if imp.image_type == COLOR_RGB:
        rgb_pixels = imp.plane(ch, z, t).astype(np.uint32, copy=True)
        imp._composite_rgb = rgb_pixels
        return rgb_pixels

    if mode != COMPOSITE:                                           # :226-244
        if imp.base_color_model is not None and imp.is_threshold():
            idx = imp.display_image().pixels
            palette = imp.color_model.palette
        else:
            plane = imp.plane(ch, z, t)
            lo, hi = _channel_range(imp, current_channel, plane)
            idx = _to_display_8bit(imp, plane, lo, hi)
            palette = (imp.luts[current_channel].palette if mode == COLOR
                       else imp.color_model.palette)
        rgb_pixels = _pack_single_channel_lut_bgra(palette, idx)
        imp._composite_rgb = rgb_pixels
        return rgb_pixels

    if n_channels == 1:                                             # :246-253
        if imp.base_color_model is not None and imp.is_threshold():
            idx = imp.display_image().pixels
        else:
            plane = imp.plane(1, z, t)
            lo, hi = _channel_range(imp, 0, plane)
            idx = _to_display_8bit(imp, plane, lo, hi)
        rgb_pixels = _pack_single_channel_lut_bgra(imp.color_model.palette, idx)
        imp._composite_rgb = rgb_pixels
        return rgb_pixels

    projection = "SUM"                                              # :290-299
    prop = imp.get_prop("CompositeProjection")
    if prop is not None:
        if "Max" in prop or "max" in prop:
            projection = "MAX"
        elif "Min" in prop or "min" in prop:
            projection = "MIN"
        elif "Invert" in prop or "invert" in prop:
            projection = "INVERT"

    active = get_active_channels(imp)
    if projection == "INVERT":                                      # :307-308
        rgb_pixels = _make_inverted_composite(imp, z, t, active)
        imp._composite_rgb = rgb_pixels
        return rgb_pixels

    h, w = imp.height, imp.width
    active_specs = []
    for i in range(n_channels):
        if not active[i]:
            continue
        plane_i = imp.plane(i + 1, z, t)
        lo_i, hi_i = _channel_range(imp, i, plane_i)
        pal_i = imp.luts[i].palette
        active_specs.append((plane_i, lo_i, hi_i, pal_i, _classify_composite_palette(pal_i)))

    if (
        _fijera_accel is not None
        and os.environ.get("FIJERA_NO_ACCEL") != "1"
        and imp.image_type in (GRAY8, COLOR_256, GRAY16)
        and all(
            pal_i.shape == (256, 3)
            and pal_i.dtype == np.uint8
            and p_i.dtype == (np.uint16 if imp.image_type == GRAY16 else np.uint8)
            for p_i, _lo, _hi, pal_i, _info in active_specs
        )
    ):
        is_u16 = imp.image_type == GRAY16
        mode_int = 0 if projection == "SUM" else (1 if projection == "MAX" else 2)
        planes_a = []
        dluts_a = []
        pals_a = []
        ok_a = True
        if is_u16:
            from pyfiji.ij1 import short_processor
            for plane_i, lo_i, hi_i, pal_i, _info in active_specs:
                fmin, fmax = float(lo_i), float(hi_i)
                denom = fmax - fmin + 1.0
                if not (math.isfinite(fmin) and math.isfinite(fmax) and denom != 0.0
                        and abs(fmin) < 2147418112.0):
                    ok_a = False
                    break
                key = (fmin, fmax)
                dlut = short_processor._DISPLAY_LUT_CACHE.get(key)
                if dlut is None:
                    ramp_u16 = np.arange(65536, dtype=np.uint16)
                    dlut = short_processor.to_display(ramp_u16, lo_i, hi_i)
                planes_a.append(np.ascontiguousarray(plane_i))
                dluts_a.append(np.ascontiguousarray(dlut, dtype=np.uint8))
                pals_a.append(np.ascontiguousarray(pal_i))
        else:
            from pyfiji.ij1 import byte_processor
            for plane_i, lo_i, hi_i, pal_i, _info in active_specs:
                planes_a.append(np.ascontiguousarray(plane_i))
                dluts_a.append(np.ascontiguousarray(byte_processor.ramp(lo_i, hi_i), dtype=np.uint8))
                pals_a.append(np.ascontiguousarray(pal_i))
        if ok_a:
            out_u32 = np.empty((h, w), dtype=np.uint32)
            if is_u16:
                _fijera_accel.composite_render_u16(planes_a, dluts_a, pals_a, mode_int, out_u32)
            else:
                _fijera_accel.composite_render_u8(planes_a, dluts_a, pals_a, mode_int, out_u32)
            imp._composite_rgb = out_u32
            return out_u32

    if sys.byteorder == "little":
        out_bgra = np.empty((h, w, 4), dtype=np.uint8)
        if not active_specs:
            fill = 255 if projection == "MIN" else 0
            out_bgra[..., 0] = fill
            out_bgra[..., 1] = fill
            out_bgra[..., 2] = fill
            out_bgra[..., 3] = 255
            rgb_pixels = out_bgra.view(np.uint32).reshape(h, w)
            imp._composite_rgb = rgb_pixels
            return rgb_pixels

        # Check if all active channels write to disjoint pure identity R/G/B lanes in SUM mode.
        disjoint_pure_sum = False
        if projection == "SUM" and len(active_specs) <= 3:
            seen_lanes = 0
            ok = True
            for _p, _lo, _hi, _pal, info in active_specs:
                if info is None:
                    ok = False
                    break
                _, _, _, r_nz, g_nz, b_nz, r_id, g_id, b_id, _ = info
                if (r_nz and not r_id) or (g_nz and not g_id) or (b_nz and not b_id):
                    ok = False
                    break
                mask = (1 if r_nz else 0) | (2 if g_nz else 0) | (4 if b_nz else 0)
                if mask == 0 or (seen_lanes & mask):
                    ok = False
                    break
                seen_lanes |= mask
            disjoint_pure_sum = ok

        # Pre-warm any 16-bit display LUT once on the main thread before parallel bands.
        from pyfiji.ij1.image_plus import GRAY16
        if imp.image_type == GRAY16 and h * w >= 32768:
            from pyfiji.ij1 import short_processor
            warm_rows = min(h, (32768 + w - 1) // max(w, 1))
            for plane_i, lo_i, hi_i, _pal, _info in active_specs:
                if (float(lo_i), float(hi_i)) not in short_processor._DISPLAY_LUT_CACHE:
                    short_processor.to_display(plane_i[:warm_rows], lo_i, hi_i)

        use_u16_sum = len(active_specs) <= 257 and all(
            pal.dtype == np.uint8 for _p, _lo, _hi, pal, _info in active_specs
        )
        n_threads = min(8, os.cpu_count() or 1)
        if h * w >= 512 * 512 and h >= n_threads * 16 and n_threads > 1:
            band_h = (h + n_threads - 1) // n_threads
            ranges = [(y, min(y + band_h, h)) for y in range(0, h, band_h)]
            with ThreadPoolExecutor(max_workers=len(ranges)) as pool:
                futs = [
                    pool.submit(
                        _render_composite_band,
                        imp,
                        active_specs,
                        projection,
                        y0,
                        y1,
                        out_bgra,
                        disjoint_pure_sum,
                        use_u16_sum,
                    )
                    for y0, y1 in ranges
                ]
                for fut in futs:
                    fut.result()
        else:
            _render_composite_band(
                imp,
                active_specs,
                projection,
                0,
                h,
                out_bgra,
                disjoint_pure_sum,
                use_u16_sum,
            )
        rgb_pixels = out_bgra.view(np.uint32).reshape(h, w)
        imp._composite_rgb = rgb_pixels
        return rgb_pixels

    from pyfiji.ij1 import color_processor

    fill = 255 if projection == "MIN" else 0
    r_acc = np.full((h, w), fill, dtype=np.int32)
    g_acc = np.full((h, w), fill, dtype=np.int32)
    b_acc = np.full((h, w), fill, dtype=np.int32)
    for plane_i, lo_i, hi_i, pal_i, _info in active_specs:
        idx_i = _to_display_8bit(imp, plane_i, lo_i, hi_i)
        cr, cg, cb = _lut_rgb(pal_i, idx_i)
        cr_i, cg_i, cb_i = cr.astype(np.int32), cg.astype(np.int32), cb.astype(np.int32)
        if projection == "SUM":                                     # ImageProcessor:2760-2771
            r_acc = np.minimum(r_acc + cr_i, 255)
            g_acc = np.minimum(g_acc + cg_i, 255)
            b_acc = np.minimum(b_acc + cb_i, 255)
        elif projection == "MAX":                                   # ImageProcessor:2772-2786
            r_acc = np.maximum(r_acc, cr_i)
            g_acc = np.maximum(g_acc, cg_i)
            b_acc = np.maximum(b_acc, cb_i)
        else:                                                       # MIN_PROJECTION :2787-2802
            r_acc = np.minimum(r_acc, cr_i)
            g_acc = np.minimum(g_acc, cg_i)
            b_acc = np.minimum(b_acc, cb_i)

    rgb = np.stack((r_acc, g_acc, b_acc), axis=-1).astype(np.uint8)
    rgb_pixels = color_processor.pack_rgb(rgb)
    imp._composite_rgb = rgb_pixels
    return rgb_pixels


def get_image_rgb(imp) -> np.ndarray:
    """CompositeImage.getImage() raster as packed `(H, W)` `uint32` `0xFFrrggbb`."""
    return update_image(imp)


def update_channel_and_draw(imp) -> None:
    """CompositeImage.updateChannelAndDraw, `:107-110`."""
    imp.update_and_draw()
