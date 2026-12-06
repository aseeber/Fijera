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

`getSerializedImage` (`:78-81`) is now transcribed via `file_saver.FileSaver(imp).serialize()`
so `roi_encoder.save_image_roi` and `roi_decoder.get_image_roi` round-trip `ImageRoi` blobs.
"""
from __future__ import annotations

import numpy as np

from pyfiji.ij1 import roi as roi_module, roi_decoder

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


def new_from_image(x, y, img):
    """`ImageRoi(int,int,BufferedImage)`, `ImageRoi.java:20-24`."""
    cp = _image_to_color_processor(img)
    out = roi_module.Roi(x, y, cp.width, cp.height)                # :21
    out.image = img                                                # :22
    out.processor = None
    out.subtype = roi_decoder.SUBTYPE_IMAGE
    out.stroke_color = BLACK                                       # :23
    return out


def _image_to_color_processor(img):
    """Convert a `Plane`, `ImagePlus`, `AwtImage`, or ndarray to a `COLOR_RGB` `Plane`."""
    from pyfiji.ij1 import (color_processor, image_plus,             # noqa: PLC0415
                            image_processor, type_converter)

    if isinstance(img, image_processor.Plane):
        return _ensure_color_processor(img)
    if isinstance(img, image_plus.ImagePlus):
        return _ensure_color_processor(img.processor())
    if hasattr(img, "n_bands") and hasattr(img, "pixels"):
        imp = image_plus.ImagePlus.from_awt_image("", img)
        return _ensure_color_processor(imp.processor())
    arr = np.asarray(img)
    if arr.ndim == 3 and arr.shape[2] == 3:
        return image_processor.Plane(
            color_processor.pack_rgb(arr.astype(np.uint8)),
            image_plus.COLOR_RGB,
        )
    if arr.ndim == 3 and arr.shape[2] == 4:
        a = arr[..., 3].astype(np.uint32) << 24
        r = arr[..., 0].astype(np.uint32) << 16
        g = arr[..., 1].astype(np.uint32) << 8
        b = arr[..., 2].astype(np.uint32)
        return image_processor.Plane(a | r | g | b, image_plus.COLOR_RGB)
    if arr.ndim == 2:
        if arr.dtype == np.uint32:
            return image_processor.Plane(arr.copy(), image_plus.COLOR_RGB)
        if arr.dtype == np.uint16:
            return _ensure_color_processor(
                image_processor.Plane(arr, image_plus.GRAY16))
        return _ensure_color_processor(
            image_processor.Plane(arr.astype(np.uint8), image_plus.GRAY8))
    raise TypeError(f"Unsupported image for ImageRoi: {type(img)!r}")


def _ensure_color_processor(plane):
    """Return a `COLOR_RGB` `Plane` copy matching `new ColorProcessor(ip.createImage())`."""
    from pyfiji.ij1 import (color_processor, image_plus,             # noqa: PLC0415
                            image_processor, lut as lut_mod, type_converter)

    if plane.image_type == image_plus.COLOR_RGB:
        return image_processor.Plane(
            np.asarray(plane.pixels, dtype=np.uint32).copy(),
            image_plus.COLOR_RGB,
        )
    if plane.palette is not None and plane.image_type in (
            image_plus.GRAY8, image_plus.COLOR_256):
        palette = np.asarray(plane.palette, dtype=np.uint8)
        idx = np.asarray(plane.pixels, dtype=np.intp)
        return image_processor.Plane(
            color_processor.pack_rgb(palette[idx]),
            image_plus.COLOR_RGB,
        )
    rgb_plane = type_converter.convert_to_rgb(plane)
    if rgb_plane is plane:
        return image_processor.Plane(
            np.asarray(plane.pixels, dtype=np.uint32).copy(),
            image_plus.COLOR_RGB,
        )
    if rgb_plane.image_type == image_plus.COLOR_RGB:
        return image_processor.Plane(
            np.asarray(rgb_plane.pixels, dtype=np.uint32).copy(),
            image_plus.COLOR_RGB,
        )
    palette = lut_mod.grayscale().palette
    idx = np.asarray(rgb_plane.pixels, dtype=np.intp)
    return image_processor.Plane(
        color_processor.pack_rgb(np.asarray(palette)[idx]),
        image_plus.COLOR_RGB,
    )


def _make_zero_transparent(plane, transparent):
    """`ImageRoi.makeZeroTransparent(ImageProcessor, boolean)`, `ImageRoi.java:108-122`."""
    from pyfiji.ij1 import color_processor, image_plus, image_processor  # noqa: PLC0415

    cp = _ensure_color_processor(plane)
    if transparent:                                                # :109
        packed = np.asarray(cp.pixels, dtype=np.uint32).copy()
        rw, gw, bw = color_processor.weighting_factors()
        r = ((packed >> 16) & 0xFF).astype(np.float64)
        g = ((packed >> 8) & 0xFF).astype(np.float64)
        b = (packed & 0xFF).astype(np.float64)
        # `ColorProcessor.getPixelValue(x, y)` returns `(float)(r*rWeight + g*gWeight + b*bWeight)`.
        v = (r * rw + g * gw + b * bw).astype(np.float32)         # :113
        opaque = v > 1.0                                           # :114
        packed = np.where(
            opaque,
            packed | np.uint32(0xFF000000),                        # :115
            packed & np.uint32(0x00FFFFFF),                        # :117
        ).astype(np.uint32)
        return image_processor.Plane(packed, image_plus.COLOR_RGB)
    return cp


def set_zero_transparent(roi, zero_transparent):
    """`ImageRoi.setZeroTransparent(boolean)`, `ImageRoi.java:96-102`."""
    zero_transparent = bool(zero_transparent)
    if roi.zero_transparent != zero_transparent:                   # :97
        cp = _ensure_color_processor(get_processor(roi))           # :98
        if zero_transparent:
            roi.processor = _make_zero_transparent(cp, True)       # :98-99
        else:
            roi.processor = cp.like(
                np.asarray(cp.pixels, dtype=np.uint32) | np.uint32(0xFF000000)
            )
    roi.zero_transparent = zero_transparent                        # :101


def get_processor(roi):
    """`ImageRoi.getProcessor()`, `ImageRoi.java:132-139`."""
    if roi.processor is not None:                                  # :133
        return roi.processor                                       # :134
    if getattr(roi, "image", None) is not None:                    # :135-137
        roi.processor = _image_to_color_processor(roi.image)
        return roi.processor
    from pyfiji.ij1 import image_plus, image_processor             # noqa: PLC0415

    roi.processor = image_processor.Plane(                         # :136-137
        np.zeros((max(0, int(roi.height)), max(0, int(roi.width))), dtype=np.uint32),
        image_plus.COLOR_RGB,
    )
    return roi.processor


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
    """`ImageRoi.getSerializedImage()`, ImageRoi.java:78-81 — TIFF-encoded bytes."""
    from pyfiji.ij1 import file_saver, image_plus, lut as lut_mod  # noqa: PLC0415

    plane = get_processor(roi)                                     # :79
    luts = (None if plane.palette is None
            else [lut_mod.Lut(plane.palette, plane.dmin, plane.dmax)])
    imp = image_plus.ImagePlus.from_array(                         # :79
        "", plane.pixels, image_type=plane.image_type, luts=luts)
    if luts is None and plane.dmin is not None and plane.dmax is not None:
        imp.set_display_range(plane.dmin, plane.dmax)
    return file_saver.FileSaver(imp).serialize()                   # :80


def draw(roi, graphics=None, sx=None, sy=None, sw=None, sh=None, mag=1.0,
         overlay=False):
    """`ImageRoi.draw(Graphics)`, `ImageRoi.java:34-58` — SRC_OVER alpha-composited draw."""
    if graphics is None:
        raise ValueError("ImageRoi.draw requires a graphics/Painter target")
    from pyfiji.ij1 import image_processor                         # noqa: PLC0415

    sx1 = int(roi.x) if sx is None else int(sx)                    # :54
    sy1 = int(roi.y) if sy is None else int(sy)
    dw = max(0, int(roi.width * mag)) if sw is None else max(0, int(sw))
    dh = max(0, int(roi.height * mag)) if sh is None else max(0, int(sh))
    opacity = max(0.0, min(1.0, float(roi.opacity)))               # :40-43

    cp = _ensure_color_processor(get_processor(roi))
    if roi.angle != 0.0:                                           # :45-53
        cp = image_processor.rotate(
            cp, roi.angle, method=image_processor.BILINEAR, background=0.0
        )                                                          # :47-49
        if roi.zero_transparent:                                   # :50-51
            cp = _make_zero_transparent(cp, True)

    src_argb = np.asarray(cp.pixels, dtype=np.uint32)
    if not roi.zero_transparent:
        # `ColorProcessor.createImage()` uses `DirectColorModel(24, ...)` (no alpha),
        # so pixels are opaque unless `zeroTransparent` enabled 32-bit alpha.
        src_argb = src_argb | np.uint32(0xFF000000)

    src_h, src_w = src_argb.shape[:2]
    if dw > 0 and dh > 0 and src_w > 0 and src_h > 0:
        if hasattr(graphics, "buffer"):
            _composite_onto_raster(graphics, src_argb, sx1, sy1, dw, dh, opacity)
        elif hasattr(graphics, "qp"):
            _draw_onto_qt(graphics, src_argb, sx1, sy1, dw, dh, opacity)
        elif hasattr(graphics, "draw_image"):
            graphics.draw_image(src_argb, sx1, sy1, dw, dh, opacity)
        elif hasattr(graphics, "ops"):
            graphics.ops.append(
                ("draw_image", sx1, sy1, dw, dh, opacity, roi.angle, roi.zero_transparent)
            )
    if getattr(roi, "active_overlay_roi", False) and not overlay:  # :56-57
        plain = roi.clone()
        plain.subtype = 0
        roi_module.draw_roi(
            graphics, sx1, sy1, dw, dh, mag, show_handles=True, roi=plain
        )


def _composite_onto_raster(painter, src_argb: np.ndarray, sx1: int, sy1: int,
                           dw: int, dh: int, opacity: float) -> None:
    """Alpha-composite `src_argb` (`0xAARRGGBB`) onto `painter.buffer` with `SRC_OVER`."""
    buf = painter.buffer
    buf_h, buf_w = buf.shape[:2]
    x0 = max(0, sx1)
    y0 = max(0, sy1)
    x1 = min(buf_w, sx1 + dw)
    y1 = min(buf_h, sy1 + dh)
    if x0 >= x1 or y0 >= y1:
        return
    src_h, src_w = src_argb.shape[:2]
    if dw == src_w and dh == src_h:
        patch = src_argb[y0 - sy1:y1 - sy1, x0 - sx1:x1 - sx1]
    else:
        ys_idx = np.clip(
            ((np.arange(y0, y1) - sy1) * src_h) // dh, 0, src_h - 1
        )
        xs_idx = np.clip(
            ((np.arange(x0, x1) - sx1) * src_w) // dw, 0, src_w - 1
        )
        patch = src_argb[np.ix_(ys_idx, xs_idx)]

    sa_u8 = (patch >> 24) & np.uint32(0xFF)
    sa = (sa_u8.astype(np.float64) / 255.0) * opacity
    nonzero = sa > 0.0
    if not np.any(nonzero):
        return
    dst = buf[y0:y1, x0:x1]
    da = ((dst >> 24) & np.uint32(0xFF)).astype(np.float64) / 255.0
    inv_sa = 1.0 - sa
    ao = sa + da * inv_sa
    safe_ao = np.where(ao > 0.0, ao, 1.0)
    out = dst.copy()
    for shift in (16, 8, 0):
        sc = ((patch >> shift) & np.uint32(0xFF)).astype(np.float64)
        dc = ((dst >> shift) & np.uint32(0xFF)).astype(np.float64)
        numer = sc * sa + dc * da * inv_sa
        oc = np.clip(np.rint(numer / safe_ao), 0, 255).astype(np.uint32)
        out = (out & ~np.uint32(0xFF << shift)) | (oc << shift)
    oa = np.clip(np.rint(ao * 255.0), 0, 255).astype(np.uint32)
    out = (out & np.uint32(0x00FFFFFF)) | (oa << 24)
    buf[y0:y1, x0:x1] = np.where(nonzero, out, dst).astype(np.uint32)


def _draw_onto_qt(painter, src_argb: np.ndarray, sx1: int, sy1: int,
                  dw: int, dh: int, opacity: float) -> None:
    """Draw `src_argb` onto `QtPainter.qp` with `opacity`."""
    from PySide6.QtCore import QRectF                            # noqa: PLC0415
    from PySide6.QtGui import QImage                             # noqa: PLC0415

    h, w = src_argb.shape[:2]
    arr = np.ascontiguousarray(src_argb, dtype=np.uint32)
    qimg = QImage(arr.data, w, h, w * 4, QImage.Format_ARGB32).copy()
    qp = painter.qp
    old_opacity = qp.opacity()
    qp.setOpacity(old_opacity * opacity)
    try:
        qp.drawImage(QRectF(sx1, sy1, dw, dh), qimg)
    finally:
        qp.setOpacity(old_opacity)
