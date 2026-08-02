"""TRANSCRIPTION — ij/plugin/CompositeConverter.java, the two statics `RGBStackMerge` calls.

**Not the row.** `Image ▸ Color ▸ Make Composite` is this class's `run(String)` (`:14-79`),
which is mostly window bookkeeping — `getLocation`, `setNextLocation`, `hide`, a
`GenericDialog` with one Choice, `IJ.wait(250)` — and it belongs to its own ticket. What is
here is `makeComposite` and the private `convertRGBToComposite` behind it, because
`RGBStackMerge.mergeStacks()`' third dispatch arm calls the first of them (`:192`) and
[#90](https://github.com/aseeber/PyFiji/issues/90) is that arm's ticket.

TWO ARMS AND ONE `null`, AND ONLY ONE OF THE ARMS CONSUMES ITS ARGUMENT
======================================================================

    24-bit, one plane    `new CompositeImage(imp, COMPOSITE)`, whose own constructor
                         splits the packed pixels through `getRGBStack`
                         (`CompositeImage.java:53-57`). Three channels, one z, one t,
                         **`openAsHyperStack` false**, and the source is untouched.
    24-bit, a stack      `convertRGBToComposite`, which walks the stack **deleting slice
                         1** and appending R, G and B — so it empties its argument, and
                         the result is `3 x z x t` with `openAsHyperStack` **true**.
    anything else        `null` (`:86-87`), which a Java caller then dereferences.

Both measured, and the pair is the point: one call, two answers about whether the image you
handed in survives. `RGBStackMerge` has the same asymmetry between its `keep` arms, and
between them they are the second instance of #88's *"a public static can consume the object
you handed it"* caution.

`convertRGBToComposite`'s own `getStackSize()==1` early return (`:93-94`) is what routes the
single-plane case to the constructor, and `:91-92`'s `IllegalArgumentException` is
unreachable through `makeComposite`, which has already tested the bit depth.

NOT TRANSCRIBED
===============

`Recorder.scriptMode()`/`recordCall` (`:83-84`) — the macro Recorder is fog, and it is a
`recordCall` rather than a `record`, so it emits a line of script and changes nothing.
"""
from __future__ import annotations

from pyfiji.ij1 import color_processor, composite_image, image_stack
from pyfiji.ij1.image_plus import GRAY8, ImagePlus


def make_composite(imp: ImagePlus) -> ImagePlus | None:
    """makeComposite, CompositeConverter.java:81-88.

        if (imp.getBitDepth()==24) {
            ...
            return convertRGBToComposite(imp);
        } else
            return null;

    **`null` for every depth but 24**, and `RGBStackMerge` dereferences it immediately
    (`:192-193` does `imp2.setTitle`), so an 8-bit source reaching that arm is a
    `NullPointerException` in ij1. It cannot: the arm is guarded by `isRGB`. Three
    reference rows say the null is the answer rather than an error.
    """
    if imp.bit_depth() == 24:                                       # :82
        return _convert_rgb_to_composite(imp)                       # :85
    return None                                                     # :86-87


def _convert_rgb_to_composite(imp: ImagePlus) -> ImagePlus:
    """convertRGBToComposite, CompositeConverter.java:90-117 — the private, and it consumes.

        if (imp.getStackSize()==1)
            return new CompositeImage(imp, IJ.COMPOSITE);            // :93-94
        ...
        for (int i=0; i<n; i++) {
            ColorProcessor ip = (ColorProcessor)stack1.getProcessor(1);
            stack1.deleteSlice(1);                                   // :104
            ...
            ip.getRGB(R, G, B);
            stack2.addSlice(null, R);                                // :109-111
            stack2.addSlice(null, G);
            stack2.addSlice(null, B);
        }
        ImagePlus imp2 = new ImagePlus(imp.getTitle(), stack2);
        imp2.setDimensions(3, z, t);
        imp2 = new CompositeImage(imp2, IJ.COMPOSITE);

    Three things worth keeping straight:

    * **The single-plane arm goes through `CompositeImage`'s constructor**, which does its
      own split (`getRGBStack`, `CompositeImage.java:53-57`) and leaves the source's stack
      alone. So a one-plane RGB image survives the call and a stack does not — measured,
      `srcsizes` 1 against 0.
    * **The interleave is R, G, B per slice**, so the merged order is channel-fastest, which
      is what `setDimensions(3, z, t)` then reads it as.
    * **The title is the source's, unchanged** — where `RGBStackMerge` overwrites it with
      `"Composite"` at its own `:193`, so the two write different titles onto the same
      object one line apart.

    `n = z*t` (`:100`) rather than `getStackSize()`, which for an RGB stack are the same
    number because an RGB image has one channel.
    """
    if imp.stack_size() == 1:                                       # :93-94
        # `new CompositeImage(imp, COMPOSITE)`, whose own 24-bit arm does the split —
        # `composite_image.wrap` carries it (`CompositeImage.java:52-61`), and #90 is what
        # made that arm reachable. The source is left alone, which is the half of this
        # method's asymmetry the loop below does not have.
        return composite_image.wrap(imp, composite_image.COMPOSITE)
    width, height = imp.width, imp.height                           # :95-96
    stack1 = image_stack.stack_of(imp)                               # :97
    z, t = imp.n_slices, imp.n_frames                                # :98-99
    n = z * t                                                        # :100
    stack2 = image_stack.Stack(width, height, GRAY8)                 # :101
    for _i in range(n):                                             # :102
        plane = stack1.get_processor(1)                              # :103
        stack1.delete_slice(1)                                      # :104
        r, g, b = color_processor.get_rgb(plane)                     # :105-108
        stack2.add_slice(r)                                         # :109
        stack2.add_slice(g)                                         # :110
        stack2.add_slice(b)                                         # :111
    imp2 = ImagePlus(imp.title,                                     # :113
                     stack2.volume().reshape(1, stack2.size(), 1, height, width),
                     GRAY8)
    imp2.set_dimensions(3, z, t)                                    # :114
    return composite_image.wrap(imp2, composite_image.COMPOSITE)     # :115
