"""TRANSCRIPTION — ij/gui/ImageRoi.java, the ROI whose pixels are another image's.

151 lines, built by [#519](https://github.com/aseeber/PyFiji/issues/519) because two rows
construct one and nothing else in ij1 does: `Image > Overlay > Add Image...` and
`Edit > Selection > Image to Selection...` are `OverlayCommands.addImage(false)` and
`addImage(true)`, one method and two doors (`OverlayCommands.java:235-241`).

**A MODULE OF FUNCTIONS AND NOT A SUBCLASS, WHICH IS ADR 0007 §6 AND NOT A SHORTCUT**
=====================================================================================
[#519](https://github.com/aseeber/PyFiji/issues/519)'s body says *"`ImageRoi` built as a
`Roi` subclass"* and cites ADR 0007 §6 as listing it *"among the planned subclasses"*. The
ADR's text says the opposite and the #152 addendum is where: a `super_class` walk over
`ij-1.54p.jar` finds **eleven** `Roi` subclasses, `ImageRoi` is the first name on that list,
and the ADR declines the tree entire — *"a PyFiji `Roi` holds no back-pointer … the ADR's §5
value object carries the constant, not the class"*. So the shape here is `ij1/text_roi.py`'s
and `ij1/arrow`'s: **the state goes on the one `Roi` dataclass, keyed by `subtype`, and the
behaviour is a module of functions over it.** The state is three new fields —
`roi.processor`, `roi.opacity`, `roi.zero_transparent` — plus `roi.angle`, which ij1
declares twice (`ImageRoi.java:15` and `TextRoi.java:32`) and the value object already
carried for the second, since no `Roi` can be both. `roi_decoder.SUBTYPE_IMAGE` is what
says a `Roi` is one.

That is not a smaller thing than a subclass. It is the thing the four refusals around this
class were already written against: `roi.type_as_string`'s five `instanceof` arms are five
`subtype` tests, `_delete_after_add`'s `roi instanceof ImageRoi` disjunct
(`OverlayCommands.java:402`) is one comparison, and `roi_encoder` and `roi_decoder` both
spell the subtype rather than the class. A Python subclass would have left all four reading
a field they do not read.

WHAT THE TWO ROWS ACTUALLY EXERCISE, AND WHAT THEY DO NOT
=========================================================
Under the effect sweep's one options string (`command_effects.js:517`,
`path=<tmp>/o.tif`) `addImage` takes its macro arm (`OverlayCommands.java:190-193`), which
pins `opacity = 100` and `zeroTransparent = false` before the dialog is built. So the
measured path through this file is exactly: the processor constructor, `set_name`, the
`opacity!=100` test that is **false**, and a `set_zero_transparent(False)` whose guard
(`:97`) is false too. Everything else here is transcribed for the click arm and for the
decoder, and `docs/wayfinder/overlay-elements.md` says which is which.

NOT TRANSCRIBED, and all three are one absence with three faces
===============================================================
* **`draw(Graphics)`** (`:34-58`) — a `Graphics2D`, an `AlphaComposite`, a rotated
  `ColorProcessor` and `g.drawImage`. `docs/wayfinder/canvas-pixels.md` is the surface and
  ~~`ImagePlus.flatten` is the mechanism name four other labels wait on~~; this is the same
  Java2D and it refuses by name in `draw`.
* **`setComposite`** (`:61-63`) and the `composite` field (`:13`) — an `AlphaComposite`
  built by `set_opacity` and read by `draw` alone. The *opacity* is the state and is kept;
  the composite is the drawing, and `set_opacity` names it where ij1 builds it.
* **`makeZeroTransparent`** (`:108-122`) — a `DirectColorModel(32, …)` with an alpha mask
  and a per-pixel `|0xff000000` / `&0xffffff` over a `ColorProcessor`. ADR 0007 §3 gives a
  `Plane` a `palette` and no alpha channel at all, so the method has nowhere to put the bits
  it sets. `set_zero_transparent` refuses on the arm that reaches it and **runs on the arm
  the reference took**, which is the `:97` guard's own doing rather than a carve-out.

`getSerializedImage` (`:78-81`) is a fourth and is a different kind: it is not Java2D, it is
`FileSaver.serialize` — a TIFF written into a byte array (`FileSaver.java`'s pair with
`Opener.deserialize`, `Opener.java:1081-1096`). `ij1/file_saver.py` has no `serialize`, its
one caller is `RoiEncoder.saveImageRoi`, and `roi_encoder` refuses that subtype already. So
the absence is named once, here, at the method that would need the bytes.

THE FILE SIDE DOES NOT CLOSE ON THIS TICKET, AND THE REASON IS NOT THIS CLASS
============================================================================
#519 asks whether `roi_decoder`'s `SUBTYPE_IMAGE` refusal can close now that the class
exists. **It cannot, and what stops it is one call in a different ticket's queue.**
`RoiDecoder.getImageRoi` (`:494-507`) reads `imageSize` bytes out of the blob and hands them
to `new Opener().deserialize(bytes)` — which is *not* Java object serialisation, as the name
suggests and as this project assumed until it was read: `Opener.java:1081-1096` wraps the
array in a `ByteArrayInputStream`, builds a `TiffDecoder` over it and calls
**`TiffDecoder.getTiffInfo`**, then opens `info[0]` through `FileOpener`.
[#510](https://github.com/aseeber/PyFiji/issues/510) built `FileOpener` and
`TiffDecoder.getTiffInfo` is `command_survey.MECHANISM_NAMES`' own entry, gating
`File > Import > TIFF Virtual Stack...` and queued as
[#518](https://github.com/aseeber/PyFiji/issues/518)(d). So the subtype's refusal **re-files
onto `Opener.deserialize`** rather than closing: the class it named is built, which is
`claim_audit`'s rule that a refusal naming a built class is a claim the code has retired,
and the call under it is somebody else's row.
"""
from __future__ import annotations

from pyfiji.ij1 import roi as roi_module, roi_decoder
from pyfiji.ij1.shortfall import NotTranscribed

#: `Color.black`, which `ImageRoi`'s two constructors both assign (`:23`, `:31`) and which
#: `docs/wayfinder/image-census.pristine.a.tsv:123` records as the installed ROI's
#: `stroke=0xff000000`. A three-tuple because ADR 0007 §6 has no alpha in a stroke colour —
#: `roi.update_wide_line` is where that costs something and here it costs nothing, since
#: `Color.black` is opaque.
BLACK = (0, 0, 0)


def new(x, y, processor):
    """`ImageRoi(int,int,ImageProcessor)`, ImageRoi.java:27-32 — the only constructor reached.

        super(x, y, ip.getWidth(), ip.getHeight());
        img = ip.createImage();
        this.ip = ip;
        setStrokeColor(Color.black);

    Returns a `roi.Roi` of type `RECTANGLE` carrying `SUBTYPE_IMAGE`, which is what makes
    `roi.type_as_string` answer `"Image"` while `getType()` answers 0 — the pair that
    explains why `command-effects.tsv:125` records `Edit > Selection > Image to Selection...`
    as moving nothing at all. The reference's `roi=` key is type-and-bounds, the installed
    ROI is a rectangle at the old selection's origin with the added image's size, and on the
    recorded precondition those are the same four numbers.

    **`img = ip.createImage()` is not here and `ip` is**; see `Roi.processor`'s own note for
    why the AWT image has no reachable reader in this port.

    **`setStrokeColor` is a field assignment here and that is not a reduction**:
    `Roi.setStrokeColor` (`Roi.java:1962-1966`) is `strokeColor = c` with two commented-out
    lines under it, so the method *is* the write. `_apply_default_stroke` in
    `overlay_commands` reads the same field the same way, and `Roi.set_fill_color` is a
    method here only because *that* one has a second statement (`:1987`).

    The other constructor (`:20-24`, from a `BufferedImage`) has **no caller in ij1 at all**
    outside its own tests, so it is named rather than written: `RoiDecoder.getImageRoi:502`
    and both `OverlayCommands.addImage` doors take the processor form.
    """
    out = roi_module.Roi(x, y, processor.width, processor.height)  # :28
    out.processor = processor                                      # :30
    out.subtype = roi_decoder.SUBTYPE_IMAGE
    out.stroke_color = BLACK                                       # :31
    return out


def is_image_roi(roi):
    """`roi instanceof ImageRoi`, as the three call sites in ij1 spell it.

    `OverlayCommands.java:402`'s `_delete_after_add` disjunct, `Roi.java:2352`'s
    `getTypeAsString` arm and `RoiEncoder.java`'s subtype write are the three, and all three
    are one `subtype` comparison here. A function rather than the comparison inline so that
    the day a fourth site arrives there is one spelling of it — `roi.type_as_string` reads
    the field directly because it is reading *all five* subtypes in one ladder.
    """
    return roi.subtype == roi_decoder.SUBTYPE_IMAGE


def set_opacity(roi, opacity):
    """`ImageRoi.setOpacity(double)`, ImageRoi.java:67-75 — the clamp, and the composite.

        if (opacity<0.0) opacity = 0.0;
        if (opacity>1.0) opacity = 1.0;
        this.opacity = opacity;
        if (opacity!=1.0)
            composite = AlphaComposite.getInstance(AlphaComposite.SRC_OVER, (float)opacity);
        else
            composite = null;

    **The clamp is the transcribed half and the composite is the named one.** `:71-74` keeps
    `composite` in step with `opacity` so that `draw` can install it on a `Graphics2D`
    (`:40-43`); `draw` refuses here, so the object has no reader and the number it is derived
    from is kept instead. That is `roi.update_wide_line`'s split applied to a second field:
    ij1's value is recorded, the drawing that would spend it refuses by name.

    Not reached by either measured row — `addImage`'s `opacity!=100` guard (`:237`) is false
    under the sweep's macro arm — and reached by `RoiDecoder.getImageRoi:503` on every image
    ROI in a `.roi` file, which is the door that refuses one class up.
    """
    opacity = max(0.0, min(1.0, float(opacity)))                   # :68-69
    roi.opacity = opacity                                          # :70
    # `:71-74` — `AlphaComposite.getInstance(SRC_OVER, opacity)`, or null. Java2D, and
    # `draw` below is its only reader. See the docstring.


def get_opacity(roi):
    """`ImageRoi.getOpacity()`, ImageRoi.java:84-86 — `return opacity;`."""
    return roi.opacity


def rotate(roi, angle):
    """`ImageRoi.rotate(double)`, ImageRoi.java:88-90 — `this.angle += angle;`.

    **The one accumulating rotation in ij1's ROI tree**, which is why it is a separate method
    from `set_angle` below rather than a convenience over it: two calls of 45 leave 90, and
    `TextRoi.setAngle` — the other writer of the same field here — assigns.
    """
    roi.angle += angle                                             # :89


def set_angle(roi, angle):
    """`ImageRoi.setAngle(double)`, ImageRoi.java:92-94 — `this.angle = angle;`.

    `TextRoi.setAngle` (`TextRoi.java:704-708`) writes the same field on this port and does
    two further things — it forces antialiasing on for a non-zero angle. Neither setter can
    be reached on a ROI carrying the other's subtype, so the shared field is safe; see
    `Roi.angle`.

    The angle is read by `draw` alone (`:45-53`, a `ColorProcessor.rotate` into a fresh
    image), so nothing here spends it yet.
    """
    roi.angle = float(angle)                                       # :93


def get_zero_transparent(roi):
    """`ImageRoi.getZeroTransparent()`, ImageRoi.java:104-106."""
    return roi.zero_transparent


def set_zero_transparent(roi, zero_transparent):
    """`ImageRoi.setZeroTransparent(boolean)`, ImageRoi.java:96-102.

        if (this.zeroTransparent!=zeroTransparent) {
            ip = makeZeroTransparent(new ColorProcessor(img), zeroTransparent);
            img = ip.createImage();
        }
        this.zeroTransparent = zeroTransparent;

    **The guard is the whole of why this runs at all here.** `makeZeroTransparent`
    (`:108-122`) sets a `DirectColorModel` with an alpha mask and then walks every pixel
    turning the alpha bits on or off, and ADR 0007 §3 gives a `Plane` a `palette` and no
    alpha channel — so the body is refused. The guard is ij1's own and it is false whenever
    the new value equals the old, which is the call `OverlayCommands.addImage:239` makes on
    every row the effect sweep drove: `zeroTransparent` is pinned false at `:192` under a
    macro and the field starts false.

    So this is not an arm carved out to make a row pass. It is ij1's test, transcribed,
    with the body behind it named — the same shape `overlay_commands._delete_after_add`
    takes on `brushRoi`, where a non-composite selection cannot reach the raise.
    """
    if roi.zero_transparent != zero_transparent:                   # :97
        raise NotTranscribed(
            "PyFiji cannot turn an ImageRoi's zero pixels transparent: "
            "ImageRoi.makeZeroTransparent (ImageRoi.java:108-122) installs a "
            "DirectColorModel(32,0x00ff0000,0x0000ff00,0x000000ff,0xff000000) on a "
            "ColorProcessor and then sets or clears the alpha bits of every pixel, and "
            "ADR 0007 section 3 gives a Plane a palette and no alpha channel at all. The "
            "guard at :97 is ij1's: a value equal to the one already held reaches nothing, "
            "which is every call OverlayCommands.addImage makes under a macro (:192 pins "
            "it false)")
    roi.zero_transparent = zero_transparent                        # :101


def get_processor(roi):
    """`ImageRoi.getProcessor()`, ImageRoi.java:132-139.

        if (ip!=null) return ip;
        else { ip = new ColorProcessor(img); return ip; }

    **One arm, and the other is unreachable rather than skipped.** `ip` is null only on a
    ROI built from the `BufferedImage` constructor (`:20-24`), which nothing in ij1 or in
    PyFiji calls — `RoiDecoder.getImageRoi:502` and both `addImage` doors use the processor
    form, which assigns it at `:30`. So the `else` would be rebuilding a processor out of an
    AWT image this port does not keep, for a ROI it cannot construct.
    """
    if roi.processor is None:                                      # :133
        raise NotTranscribed(
            "PyFiji has no java.awt.Image for an ImageRoi built without a processor: "
            "ImageRoi.getProcessor's else arm (ImageRoi.java:136-137) is "
            "new ColorProcessor(img), and img is set only by the BufferedImage "
            "constructor (:20-24), which neither RoiDecoder.getImageRoi nor either "
            "OverlayCommands.addImage door calls")
    return roi.processor                                           # :134


def set_processor(roi, processor):
    """`ImageRoi.setProcessor(ImageProcessor)`, ImageRoi.java:141-150.

        img = ip.createImage();
        this.ip = ip;
        if (zeroTransparent) { setZeroTransparent(false); setZeroTransparent(true); }
        width = ip.getWidth();
        height = ip.getHeight();

    **The off/on pair at `:145-146` is not a no-op**: it is how ij1 re-applies the alpha
    mask to pixels that have just been replaced, and it works precisely because
    `setZeroTransparent`'s guard fires twice. On a ROI whose flag is already false the pair
    is skipped entirely, which is the only shape this port can take — `set_zero_transparent`
    refuses the transition and `:144`'s guard is what decides whether one is asked for.

    **`width`/`height` are written and `x`/`y` are not**, so a processor of a different size
    resizes the ROI in place around its own origin. Its one caller is `clone` (`:127`).
    """
    roi.processor = processor                                      # :143
    if roi.zero_transparent:                                       # :144
        set_zero_transparent(roi, False)                           # :145
        set_zero_transparent(roi, True)                            # :146
    roi.width = processor.width                                    # :148
    roi.height = processor.height                                  # :149


def clone(roi):
    """`ImageRoi.clone()`, ImageRoi.java:124-130.

        ImageRoi roi2 = (ImageRoi)super.clone();
        ImagePlus imp = new ImagePlus("", img);
        roi2.setProcessor(imp.getProcessor());
        roi2.setOpacity(getOpacity());
        return roi2;

    `Roi.clone` is the shallow field copy (`roi.Roi.clone`), and the two statements after it
    are ij1 **re-deriving the processor through a throwaway `ImagePlus`** — `new
    ImagePlus("", img)` wraps the AWT image and `getProcessor()` builds a `ColorProcessor`
    from it. Here the processor is the field, so the round trip through an image this port
    does not keep collapses to handing `set_processor` the copy's own processor: same object
    identity as ij1's source, where ij1's is a fresh `ColorProcessor` with the same pixels.

    **That difference is visible in exactly one way and it is worth saying**: ij1's clone
    does not share pixels with its original and this one does. No caller in ij1 writes
    through a cloned `ImageRoi`'s processor — `OverlayCommands.addSelection:124` clones the
    *selection*, and an `ImageRoi` reaching there is deleted from the image a line later
    (`:157-158`) — so nothing distinguishes them, and a defensive copy here would be a
    `Plane` duplicated on every overlay crop. `Overlay.crop`'s clone (`Overlay.java:233`) is
    the call that would pay it.

    `setOpacity` at `:128` re-derives the composite on the copy, which `Roi.clone`'s field
    copy had already carried as a number; it is kept because the clamp is in it.
    """
    out = roi.clone()                                              # :125
    set_processor(out, get_processor(roi))                         # :126-127
    set_opacity(out, get_opacity(roi))                             # :128
    return out


def get_serialized_image(roi):
    """`ImageRoi.getSerializedImage()`, ImageRoi.java:78-81 — refused, and not for Java2D.

        ImagePlus imp = new ImagePlus("",img);
        return new FileSaver(imp).serialize();

    **`serialize` writes a TIFF into a byte array**, which is the pair of
    `Opener.deserialize` (`Opener.java:1081-1096`) and is why `RoiDecoder.getImageRoi` can
    read one back with a `TiffDecoder`. Its one caller is `RoiEncoder.saveImageRoi`
    (`RoiEncoder.java:384-401`), and `roi_encoder` refuses that subtype at the blob. So this
    refusal is the same gap read from the class that owns the bytes.
    """
    raise NotTranscribed(
        "PyFiji has no FileSaver.serialize for an ImageRoi's pixels: "
        "ImageRoi.getSerializedImage (ImageRoi.java:78-81) wraps the ROI's image in an "
        "ImagePlus and asks FileSaver for a TIFF in a byte array, which is what "
        "Opener.deserialize reads back (Opener.java:1081-1096). ij1/file_saver.py writes "
        "files and has no serialize; its one caller is RoiEncoder.saveImageRoi "
        "(RoiEncoder.java:384-401), which roi_encoder already refuses by subtype")


def draw(roi, graphics=None):
    """`ImageRoi.draw(Graphics)`, ImageRoi.java:34-58 — refused: it is Java2D entire.

    A `Graphics2D` cast, an `AlphaComposite` swapped in and out, a `ColorProcessor.rotate`
    at `interpolate` for a non-zero angle, and `g.drawImage(img2, …)` scaled between two
    screen rectangles. `docs/wayfinder/canvas-pixels.md` is this project's surface for that
    layer. ~~`ImagePlus.flatten` is the mechanism name the four `Image > Overlay > Flatten`
    family labels wait on~~ — that method is **built** since
    [#526](https://github.com/aseeber/PyFiji/issues/526) and this absence survived it
    untouched, which is the sharper reading: `RasterPainter` draws four Java2D primitives
    exactly and `AlphaComposite` is none of them, so an `ImageRoi` hung on an overlay stops
    a flatten that a rectangle beside it would not.

    `isActiveOverlayRoi()` at `:56` is the second half and is absent for its own reason:
    `Roi.activeOverlayRoi` occurs exactly twice in all of 1.54p and `ij1/roi.py:end_paste`
    is where PyFiji records that it has no writer for it.
    """
    raise NotTranscribed(
        "PyFiji has no java.awt.Graphics2D for ImageRoi.draw (ImageRoi.java:34-58): it "
        "installs an AlphaComposite on the canvas's Graphics2D, rotates a ColorProcessor "
        "with interpolation when the ROI carries an angle, and scales the result onto the "
        "screen with g.drawImage. None of the three is a primitive PyFiji draws: "
        "docs/wayfinder/flatten-reference.tsv measures drawRect, fillRect, an "
        "axis-aligned drawLine and an odd BasicStroke as reproducible and nothing else, "
        "and an AlphaComposite is not even a shape")
