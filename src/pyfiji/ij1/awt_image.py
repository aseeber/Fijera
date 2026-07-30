"""NOT A TRANSCRIPTION — what the JDK's decoders hand AWT, and ij1 keeps.

Every other reader in this repository transcribes ij1. **These sixteen rows have no ij1
arithmetic to transcribe**: `Opener` hands the bytes to the JDK and keeps what comes back —
`Toolkit.getDefaultToolkit().createImage` at `Opener.java:700` and `ImageIO.read` at
`:754`. So this module's target is *another implementation's output*, which is a different
kind of claim and has its own convention:
[ADR 0015](../../../docs/adr/0015-evidence-for-another-implementation.md) — a digest match
against the effect reference, a **named library version**, and specimens chosen to
discriminate between the candidates.

The library is **Pillow**, and ADR 0012's Consequences record why it is now a baseline
dependency where that ADR refused it. The version that the claim is true of is recorded in
`docs/wayfinder/jdk-decoders-python-env.tsv` beside the numbers it was measured with, and
`tests/test_jdk_decoders.py` is the tripwire that fails when an upgrade moves a pixel.

WHAT THIS MODULE STANDS IN FOR, AND WHY IT IS ONE MODULE AND NOT THREE
=====================================================================
`java.awt.Image` plus `java.awt.image.ColorModel`, as the six JDK decoders produce them.
That is the whole surface ij1 reads — `ImagePlus.setImage(Image)` (`:622-672`) looks at a
`BufferedImage`'s type, its band count and its `ColorModel`, and at nothing else — so
reproducing those four facts reproduces every one of the sixteen rows.

**The formats share all of their hard parts and none of their easy ones**, which is why
#53 proposed one ticket rather than three: there is no per-format decoder to write here.
`Image.open` is the decode; everything below is the *representation* the JDK's AWT layer
puts around it, and that is decided by the **route** rather than by the format:

| arrives as                                              | ij1 ends up with              |
| ------------------------------------------------------- | ----------------------------- |
| one-component (`Nf1`) JPEG, opaque indexed GIF or PNG   | `ByteProcessor` + palette     |
| three-component (`Nf3`) JPEG                            | `ColorProcessor`              |
| 16-bit PNG                                              | `ShortProcessor`              |
| indexed PNG **with `tRNS`**                             | `ColorProcessor`              |
| the *same palette* in a GIF                             | `ByteProcessor`               |

**That last pair is the trap**, and it is not a decoder difference at all:
`openUsingImageIO` tests `img.getColorModel().hasAlpha()` and composites onto **white**
before ij1 sees a pixel (`Opener.java:762-768`), and `hasAlpha()` is true of an *indexed*
model carrying a transparent entry. A GIF with the identical palette stays 8-bit indexed
purely because `openCachedImage` sent it through `Toolkit` instead. `i-trans.png` and
`i-trans.gif` are the two committed specimens that separate them, and they differ by
`img.px` outright rather than by a tolerance.

THE TWO ENTRY POINTS ARE NAMED AFTER THE JDK METHODS THEY REPLACE
================================================================
`create_image` is `Toolkit.createImage`, which reaches `sun.awt.image.{JPEG,Gif,PNG}ImageDecoder`
and returns something that is **not** a `BufferedImage`. `read` is `ImageIO.read`, which
reaches `com.sun.imageio.plugins.*` and returns one that is. `bi_type` carries that
difference — `None` for the Toolkit route — because `ImagePlus.setImage` has a whole
`BufferedImage` prelude that a Toolkit image skips, and that prelude is the only reason a
16-bit PNG keeps its second byte.

**The six decoders agree on everything these rows contain** — measured, `cmp.smpdiff = 0`
on the sixteen rows and 168 of the 169 stress specimens. The 169th is `p-gry16`, where
`sun.awt.image.PNGImageDecoder` cannot represent 16 bits and truncates: a PyFiji that
reached for the Toolkit route *"because that is what ij1 uses"* would silently lose a byte
per sample on 63,661 of 65,536 samples. Which route each format takes is therefore
load-bearing and is `opener`'s to decide, not this module's.

WHAT IS REFUSED BY NAME, AND WHY EACH REFUSAL IS NOT A SHORTCUT
==============================================================
Three shapes the JDK reads and no specimen here measures. ADR 0012's rule is that a
transcription with no specimen is a guess wearing a citation, and the same holds a fortiori
for a *reproduction* of another implementation:

* **A CMYK or Adobe-APP14 JPEG** (`Nf` neither 1 nor 3). `openJpegOrGif` has an error
  message naming exactly this case — *"ImageJ cannot open CMYK JPEGs"*, `Opener.java:705` —
  so ij1 expects to fail on it too.
* **An interlaced PNG.** All seven PNG specimens are `interlace=0`, and `PNGImageReader`'s
  Adam7 path is the largest untouched corner of the PNG claim (findings §12) — it rests on
  **one** real row as it is.
* **A GIF whose global colour table is shorter than 256 entries.** All six GIF specimens
  carry a full 256-entry GCT and all six record `tk.map=256`, so whether `GifImageDecoder`
  pads a short table or builds a short model is *unmeasured here*. Padding with zeros
  would be the obvious guess and it would be a guess.

None of the three touches a `File ▸ Open Samples` row.
"""
from __future__ import annotations

import io
import struct
from dataclasses import dataclass

import numpy as np

from pyfiji.ij1.image_converter import NotTranscribed

# `java.awt.image.BufferedImage`'s type constants, for the seven this reproduces.
# `ImagePlus.setImage` dispatches on these by value (`:625-644`), so they are the
# vocabulary rather than an implementation detail.
TYPE_CUSTOM = 0                 # BufferedImage.java:88
TYPE_INT_RGB = 1                # :96
TYPE_INT_ARGB = 2               # :107
TYPE_INT_BGR = 4                # :131
TYPE_3BYTE_BGR = 5              # :142
TYPE_4BYTE_ABGR = 6             # :155
TYPE_BYTE_GRAY = 10             # :199
TYPE_USHORT_GRAY = 11           # :210
TYPE_BYTE_BINARY = 12           # :222
TYPE_BYTE_INDEXED = 13          # :236

#: `DataBuffer.TYPE_BYTE` / `TYPE_USHORT`. Read only by `openUsingImageIO`'s
#: `custom8Bit` test, which no specimen reaches — see `AwtImage.custom_8bit`.
DATA_TYPE_BYTE = 0
DATA_TYPE_USHORT = 1

#: `ImagePlus.setImage`'s `rgb` set, `:626-628`. The name is ij1's. Membership decides
#: whether a multi-band image is split into one slice per band, and nothing else.
RGB_TYPES = frozenset({TYPE_INT_RGB, TYPE_INT_ARGB, TYPE_INT_BGR,
                       TYPE_3BYTE_BGR, TYPE_4BYTE_ABGR, TYPE_BYTE_INDEXED})


def grey_ramp_palette() -> np.ndarray:
    """`r = g = b = i` for 256 entries — the identity ramp, as a (256, 3) uint8.

    Three different absences of a palette all come out as this one, which is the finding
    that makes it a function rather than three literals:

    * `sun.awt.image.JPEGImageDecoder` builds a **real** 256-entry ramp
      `IndexColorModel` for a one-component JPEG (measured, `tk.ramp=yes`);
    * Pillow returns mode `L` and **no** palette for a GIF whose GCT is the ramp, where
      the JDK's model is the real thing (findings §6);
    * and a `ByteProcessor` with no colour model at all synthesises exactly this ramp
      when asked for one (`ImageProcessor.java:159-165` -> `:219` ->
      `getDefaultColorModel`, `:2668-2680`), which is what a collapsed grey JPEG ends on.

    All three record `img.lut=256:f3a25aa9`. Two different absences and one presence, one
    digest — so the comparator says which case it is rather than scoring it as a match.
    """
    i = np.arange(256, dtype=np.uint8)
    return np.stack([i, i, i], axis=1)


def bilevel_palette() -> np.ndarray:
    """The two entries `ImageIO` synthesises for a 1-bit **greyscale** PNG: black, white.

    Measured as `(0,0,0)` and `(255,255,255)`, digest `2:47e37c66`. Pillow returns mode
    `1` with no palette, so this is the synthesis findings §8 names — and the indices need
    no remap, because Pillow's `1` is 0/255 with 0 = black, matching index 0 = black.

    `p-bilevel` is the only specimen that can show this. The real row,
    `centipede-mivart.png`, carries a `PLTE` chunk and so arrives as mode `P` with its two
    entries intact — a distinction one PNG could never have drawn.
    """
    return np.array([[0, 0, 0], [255, 255, 255]], dtype=np.uint8)


@dataclass(frozen=True)
class AwtImage:
    """The four facts `ImagePlus.setImage(Image)` reads, and nothing else.

    `palette is None` means the ColorModel is not an `IndexColorModel` — a
    `DirectColorModel` for a `Nf3` JPEG, a `ComponentColorModel` for an ImageIO PNG that
    is not indexed. `LookUpTable.getMapSize()` is then 0, which is the whole of what
    `setImage`'s fall-through path tests.
    """

    #: `(h, w)` uint8 palette indices, `(h, w)` uint16 samples, or `(h, w, 3)` uint8 RGB.
    pixels: np.ndarray
    #: `(n, 3)` uint8 — the `IndexColorModel`'s entries — or None.
    palette: np.ndarray | None
    #: `IndexColorModel.getTransparentPixel()`, or -1. Only ever set with a palette.
    transparent: int = -1
    #: `BufferedImage.getType()`, or **None for a Toolkit image**, which is not one.
    bi_type: int | None = None

    @property
    def n_bands(self) -> int:
        """`getSampleModel().getNumBands()`. An indexed model is one band, not three.

        The **array's** third extent and not a constant 3, which is not pedantry:
        `TYPE_4BYTE_ABGR` has four bands and `setImage`'s multi-band arm reads this
        (`:632`). A version of this returning 3 for every three-dimensional array agreed
        with every specimen except `p-argb`, whose `io.bands` column says 4.
        """
        if self.palette is not None:
            return 1
        return self.pixels.shape[2] if self.pixels.ndim == 3 else 1

    @property
    def data_type(self) -> int:
        """`getSampleModel().getDataType()`."""
        return DATA_TYPE_USHORT if self.pixels.dtype == np.uint16 else DATA_TYPE_BYTE

    @property
    def has_alpha(self) -> bool:
        """`getColorModel().hasAlpha()` — the **ColorModel's** alpha, not the image's.

        True of an `IndexColorModel` with a transparent entry, which is the whole of why
        an indexed PNG with `tRNS` comes out 24-bit and the same palette in a GIF does
        not. `openUsingImageIO` reads this and nothing else to decide whether to
        composite onto white (`Opener.java:761`).
        """
        if self.palette is not None:
            return self.transparent != -1
        return self.bi_type == TYPE_4BYTE_ABGR or self.bi_type == TYPE_INT_ARGB

    @property
    def custom_8bit(self) -> bool:
        """`openUsingImageIO`'s `custom8Bit`, `Opener.java:760`.

            boolean custom8Bit = img.getType()==0 && img.getSampleModel().getDataType()==0;

        **Inert on every specimen**, and worth having as a named property rather than
        being folded into the caller's condition so that its inertness is a statement.
        `TYPE_CUSTOM` is what `ImageIO` produces for a colour model it has no standard
        type for; all ten measured PNG and GIF specimens come back 5, 6, 10, 11, 12 or 13,
        so no measured file reaches the white composite by this arm rather than by
        `hasAlpha`.
        """
        return self.bi_type == TYPE_CUSTOM and self.data_type == DATA_TYPE_BYTE


# --------------------------------------------------------------------------- sniffing
def _bytes_of(path) -> bytes:
    """The file's bytes, from a `Path` or anything `open` accepts."""
    if hasattr(path, "read_bytes"):
        return path.read_bytes()
    with open(path, "rb") as fh:
        return fh.read()


def jpeg_segments(raw: bytes):
    """Walk a JPEG's marker segments, yielding `(marker, payload)` up to the first `SOS`.

    One walk with two readers, because there are two facts in a JPEG's header that this
    project needs and reading them two different ways is how the two come to disagree:
    `_sof_components` wants the frame's component count and
    `opener._refuse_exif_rotation` wants to know whether an `APP1`/`Exif` segment exists.

    Stops at `SOS` (`0xDA`) rather than running to `EOI`, because the entropy-coded scan
    after it is full of `0xFF` bytes that are not markers. Standalone markers — `SOI`,
    `TEM` and the eight `RST`n — carry no length and are skipped by two rather than by a
    length word.
    """
    i, n = 2, len(raw)                                   # past SOI
    while i + 3 < n:
        if raw[i] != 0xFF:
            i += 1
            continue
        marker = raw[i + 1]
        if marker == 0xDA:                               # SOS - the scan starts here
            return
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            i += 2                                       # standalone, no length
            continue
        length = struct.unpack(">H", raw[i + 2:i + 4])[0]
        yield marker, raw[i + 4:i + 2 + length]
        i += 2 + length


def _sof_components(raw: bytes) -> int:
    """`Nf` from the JPEG's SOF marker — T.81 Table B.2, byte 5 of the payload.

    The component count is what `sun.awt.image.JPEGImageDecoder` dispatches on, and
    therefore what decides whether ij1 gets a `ByteProcessor` or a `ColorProcessor`
    (findings §7.1). Read from the file rather than inferred from Pillow's mode, because
    Pillow's mode is a *second* notion of the same fact.

    Every `SOF` marker from `SOF0` to `SOF15` carries `Nf` in the same place, so this
    accepts all of them and does not privilege baseline: `0xC4`, `0xC8` and `0xCC` are
    `DHT`, `JPG` and `DAC`, which sit inside that range without being frames.
    """
    for marker, payload in jpeg_segments(raw):
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            return payload[5]                            # P(1) Y(2) X(2) Nf(1)
    raise NotTranscribed("no SOF marker in this JPEG, so its component count is unknown")


def _png_header(raw: bytes) -> tuple[int, int, int]:
    """`(bit_depth, colour_type, interlace)` from the IHDR — PNG spec 11.2.2.

    IHDR is always the first chunk and always 13 bytes, so this is a fixed slice rather
    than a chunk walk.
    """
    _w, _h, depth, colour, _comp, _filt, interlace = struct.unpack(">IIBBBBB",
                                                                   raw[16:29])
    return depth, colour, interlace


#: The `BufferedImage` type `ImageIO` materialises a PNG as, keyed by
#: `(colour_type, bit_depth)`. **Measured, not read**: every entry is one of the seven PNG
#: specimens' own `io.type` column, and `test_jdk_decoders.py` asserts the mapping against
#: it. `PNGImageReader` has other combinations — 2/16, 4/8, 6/16, 3/2, 3/4 — and they are
#: absent here rather than guessed, so an unmeasured PNG refuses by name.
_PNG_BI_TYPE = {
    (0, 1): TYPE_BYTE_BINARY,       # p-bilevel, and a 2-entry model ImageIO synthesises
    (0, 8): TYPE_BYTE_GRAY,         # p-gry8
    (0, 16): TYPE_USHORT_GRAY,      # p-gry16 — the one place the two PNG decoders differ
    (2, 8): TYPE_3BYTE_BGR,         # p-rgb8
    (3, 1): TYPE_BYTE_BINARY,       # centipede-mivart.png, the real row
    (3, 8): TYPE_BYTE_INDEXED,      # i-opaque.png, i-trans.png
    (6, 8): TYPE_4BYTE_ABGR,        # p-argb
}


def _palette_of(im, size: int | None = None) -> np.ndarray:
    """Pillow's flat palette as an (n, 3) uint8, refusing a table shorter than `size`."""
    flat = im.getpalette()
    n = len(flat) // 3
    pal = np.array(flat[:n * 3], dtype=np.uint8).reshape(n, 3)
    if size is not None and n != size:
        raise NotTranscribed(
            f"this file's colour table holds {n} entries where every measured specimen "
            f"holds {size}; what the JDK's decoder builds for a short table is "
            "unmeasured here (see the module docstring)")
    return pal


# --------------------------------------------------------------------------- the routes
def create_image(path, raw=None) -> AwtImage:
    """`Toolkit.getDefaultToolkit().createImage(path)` — `Opener.java:700`'s decode.

    `raw` is the file's bytes when the caller already has them: `open_jpeg_or_gif` reads
    them once for `_refuse_exif_rotation` and hands the same buffer here, so a 4200x4200
    JPEG is not read off disk twice for two header sniffs.

    **The decode is always from the buffer, never from `path` again**, which is what lets
    `openJpegOrGifUsingURL` (`Opener.java:668-677`) reach this at all: `Toolkit.createImage`
    is overloaded on `String` *and* `URL` and both land on the same
    `InputStreamImageSource`, so a URL's bytes are the same decoder input as a file's. When
    a caller has no file it passes the name as `path` — used only for the messages below —
    and the bytes as `raw`. It also removes a second disk read this docstring already
    claimed was gone: `Image.open(path)` reopened the file the sniffs had just read.

    Reaches `sun.awt.image.JPEGImageDecoder` or `GifImageDecoder`, and returns something
    that is **not** a `BufferedImage` — so `bi_type` stays None and `ImagePlus.setImage`
    skips its whole `BufferedImage` prelude. Fifteen of the sixteen rows come through here.

    Dispatch is on the **magic number** and never the extension, as
    `FileImageSource.getDecoder` insists: *"Don't believe the file suffix"* (`:61-62`).
    That is not pedantry here — `openCachedImage` picks this route for a `.gif` by name
    (`:536-537`) and for a JPEG by `getFileType`'s bytes, so the two callers arrive with
    different confidence and this one needs none of it.
    """
    from PIL import Image

    if raw is None:
        raw = _bytes_of(path)
    is_jpeg = raw[:3] == b"\xff\xd8\xff"                  # :1348-1349's own JPEG test
    is_gif = raw[:4] == b"GIF8"                           # :1352-1353
    if not (is_jpeg or is_gif):
        raise NotTranscribed(
            f"{getattr(path, 'name', path)}: Toolkit.createImage reaches four live "
            "decoders (InputStreamImageSource.java:213-253) and only JPEG and GIF are "
            "reproduced — PNG goes through `read`, because that is ij1's route for it")
    nf = _sof_components(raw) if is_jpeg else 0
    if is_jpeg and nf not in (1, 3):
        raise NotTranscribed(
            f"this JPEG has {nf} components, and ij1 says so itself: "
            '"ImageJ cannot open CMYK JPEGs" (Opener.java:705)')
    with Image.open(io.BytesIO(raw)) as im:
        im.load()
        mode = im.mode
        if is_jpeg and nf == 1:
            # A one-component JPEG arrives from AWT **already 8-bit indexed**, with a
            # real 256-entry ramp — which is why `convertGrayJpegTo8Bits` can never
            # reach those four rows (findings §7.1).
            return AwtImage(np.asarray(im, dtype=np.uint8), grey_ramp_palette())
        if is_jpeg:
            rgb = im if mode == "RGB" else im.convert("RGB")
            return AwtImage(np.asarray(rgb, dtype=np.uint8), None)
        if mode == "P":
            pal = _palette_of(im, size=256)
        elif mode == "L":
            # Pillow drops the palette when a GIF's GCT *is* the grey ramp, and the JDK's
            # model is the real 256-entry thing. Not an assertion: the probe's `tk.ramp`
            # column measures that the JDK's entries are `r=g=b=i` for every one.
            pal = grey_ramp_palette()
        else:
            raise NotTranscribed(
                f"Pillow reads this GIF as mode {mode!r}; the measured specimens are 'P' "
                "and 'L' only, and an animated GIF is out of scope (findings §12 — no "
                "specimen here has more than one frame)")
        return AwtImage(np.asarray(im, dtype=np.uint8), pal,
                        im.info.get("transparency", -1))


def read(path) -> AwtImage:
    """`ImageIO.read(file)` — `Opener.java:754`'s decode. PNG only, which is ij1's use.

    Reaches `com.sun.imageio.plugins.png.PNGImageReader` and returns a **`BufferedImage`**,
    so `bi_type` is set and `ImagePlus.setImage`'s prelude runs. That prelude is the whole
    of why `p-gry16` keeps sixteen bits.

    **No `raw` parameter here, where `create_image` has one**, and the asymmetry is the
    honest state rather than an oversight. ij1's second entry point,
    `openPngUsingURL` (`Opener.java:679-696`), is `ImageIO.read(url.openStream())` — the same
    reader over a stream — so a `raw` is exactly what it would need. But
    `opener.open_png_using_url` **refuses**, so nothing would pass one: a parameter for a
    refused arm is a hook for a need the spec does not have. The ticket that builds that arm
    adds it, and this paragraph is the note it will find.

    `getFileType`'s `case PNG` is the only arm of `Opener.openImage` that goes to
    `openUsingImageIO` (`:359-360`), so nothing else reaches this. A `.gif` opened through
    `File ▸ Open...` would take `GIF_Reader` instead (`:355-356`) — a different path from
    the same file opened through `Open Samples`, and the reason ij1's own comment gives is
    that `GIF_Reader` *"does not correctly handle inverting LUTs"*.
    """
    from PIL import Image

    raw = _bytes_of(path)
    if raw[:4] != b"\x89PNG":
        raise NotTranscribed(
            f"{getattr(path, 'name', path)}: `openUsingImageIO` is reached only by "
            "`getFileType`'s `case PNG` (Opener.java:359-360), and this is not a PNG")
    depth, colour, interlace = _png_header(raw)
    if interlace:
        raise NotTranscribed(
            "this PNG is interlaced, and `PNGImageReader`'s Adam7 path is unmeasured "
            "here — all seven PNG specimens are interlace=0 (findings §12)")
    bi_type = _PNG_BI_TYPE.get((colour, depth))
    if bi_type is None:
        raise NotTranscribed(
            f"a PNG with colour type {colour} at {depth} bits per sample: the seven "
            "measured specimens cover (0,1) (0,8) (0,16) (2,8) (3,1) (3,8) and (6,8), "
            "and what `ImageIO` materialises for the rest is unmeasured here")

    with Image.open(io.BytesIO(raw)) as im:
        im.load()
        mode = im.mode
        if mode == "P":
            # An indexed PNG. `tRNS` is what makes `hasAlpha()` true and so decides
            # `ColorProcessor` against `ByteProcessor` — the trap, and `i-trans.png` is
            # its specimen. The table's own size is kept: `PNGImageReader` builds the
            # model from `PLTE`'s length, where `GifImageDecoder` builds 256.
            return AwtImage(np.asarray(im, dtype=np.uint8), _palette_of(im),
                            im.info.get("transparency", -1), bi_type)
        if mode == "1":
            # 1-bit greyscale, no `PLTE`. Pillow's "1" is 0/255; the indices are 0/1.
            a = (np.asarray(im, dtype=np.uint8) > 0).astype(np.uint8)
            return AwtImage(a, bilevel_palette(), -1, bi_type)
        if mode == "L":
            return AwtImage(np.asarray(im, dtype=np.uint8), None, -1, bi_type)
        if mode in ("I;16", "I;16B", "I;16L"):
            return AwtImage(np.asarray(im).astype(np.uint16), None, -1, bi_type)
        if mode in ("RGB", "RGBA"):
            # RGBA is kept as four bands here and composited by `openUsingImageIO`, not
            # by `convert("RGB")` — Pillow's drop composites onto **black** and ij1 fills
            # **white** first (`Opener.java:762-768`). On `i-trans.png` the difference is
            # 0.39% of pixels, small enough to survive a visual check and enough to fail
            # `img.px` outright.
            return AwtImage(np.asarray(im, dtype=np.uint8), None, -1, bi_type)
        raise NotTranscribed(f"Pillow reads this PNG as mode {mode!r}, which no "
                             "specimen here measures")


def composite_onto_white(awt: AwtImage) -> AwtImage:
    """`Opener.java:762-768` — fill white, draw over it, keep the ARGB result.

        BufferedImage bi = new BufferedImage(width, height, TYPE_INT_ARGB);
        Graphics g = bi.getGraphics();
        g.setColor(Color.white);
        g.fillRect(0,0,width,height);
        g.drawImage(img, 0, 0, null);
        img = bi;

    **Onto white, not onto black**, which is the whole finding. `Image.convert("RGB")`
    drops the alpha channel and so composites onto black; on `p-argb` that is wrong on
    99.6% of pixels with `maxd=255`, and on `i-trans.png` on 0.39% with `maxd=238`. The
    second is the dangerous one — a mean-error tolerance would swallow it.

    The result is `TYPE_INT_ARGB`, which is in `RGB_TYPES`, so `setImage` falls through to
    the `LookUpTable` path and gets a `ColorProcessor`. An indexed source loses its
    palette here, and that is not a defect: ij1 has genuinely turned it into 24-bit RGB.
    """
    src = awt.pixels
    if awt.palette is not None:
        rgb = awt.palette[src]                            # index -> triple
        alpha = np.full(src.shape, 255, dtype=np.uint8)
        if awt.transparent != -1:
            alpha[src == awt.transparent] = 0
    elif src.ndim == 3 and src.shape[2] == 4:
        rgb, alpha = src[..., :3], src[..., 3]
    elif src.ndim == 3:
        rgb, alpha = src, np.full(src.shape[:2], 255, dtype=np.uint8)
    else:
        rgb = np.repeat(src[..., None], 3, axis=2)
        alpha = np.full(src.shape, 255, dtype=np.uint8)
    # `g.drawImage` over an opaque white fill is `src*a + 255*(1-a)`, and every alpha in
    # evidence is 0 or 255 — a `tRNS` index and a PNG alpha ramp both are. The general
    # blend is written out anyway because `p-argb` *is* a ramp in its alpha channel and
    # relying on the two-valued case would be relying on the specimen.
    a = alpha.astype(np.uint16)[..., None]
    out = (rgb.astype(np.uint16) * a + 255 * (255 - a) + 127) // 255
    return AwtImage(out.astype(np.uint8), None, -1, TYPE_INT_ARGB)
