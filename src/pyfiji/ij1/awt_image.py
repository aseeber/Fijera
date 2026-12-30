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

There are two exceptions. A **4:4:0** JPEG
goes through `simplejpeg` instead, because that is the only binding measured to expose
`do_fancy_upsampling` — the flag that is the whole of libjpeg-turbo's documented divergence
from the libjpeg 6b the JDK bundles. `_decode_440` has the mechanism and
[ADR 0016](../../../docs/adr/0016-jpeg-chroma-upsampling.md) the decision. So **two** library
versions are fidelity-relevant here where ADR 0015 named one, and the routing is decided by
the file's own SOF marker rather than by a format.

The second exception is **16-bit RGB PNG**. Pillow's RGB mode discards the low bytes,
so `_decode_rgb16` reconstructs the samples from the PNG stream.

WHAT THIS MODULE STANDS IN FOR, AND WHY IT IS ONE MODULE AND NOT THREE
=====================================================================
`java.awt.Image` plus `java.awt.image.ColorModel`, as the six JDK decoders produce them.
That is the whole surface ij1 reads — `ImagePlus.setImage(Image)` (`:622-672`) looks at a
`BufferedImage`'s type, its band count and its `ColorModel`, and at nothing else — so
reproducing those four facts reproduces every one of the sixteen rows.

The JDK's AWT representation determines how ij1 handles the result.

| arrives as                                              | ij1 ends up with              |
| ------------------------------------------------------- | ----------------------------- |
| one-component (`Nf1`) JPEG, opaque indexed GIF or PNG   | `ByteProcessor` + palette     |
| three-component (`Nf3`) JPEG                            | `ColorProcessor`              |
| 16-bit grey or RGB PNG                                  | `ShortProcessor` per band     |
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
Two shapes the JDK reads and this module does not produce. ADR 0012's rule is that a
transcription with no specimen is a guess wearing a citation, and the same holds a fortiori
for a *reproduction* of another implementation — and W1 added the converse case, where the
specimen exists and is what rules the shape out:

* **A CMYK or Adobe-APP14 JPEG** (`Nf` neither 1 nor 3). `openJpegOrGif` has an error
  message naming exactly this case — *"ImageJ cannot open CMYK JPEGs"*, `Opener.java:705` —
  so ij1 expects to fail on it too.
* **A 16-bit PNG with alpha** — `(4,16)` and `(6,16)`. These require the JDK's
  compositing of ushort samples onto white. Pillow drops the low bytes before compositing.

**Three refusals this file carried are retired, and the measurement that retired them is
`docs/wayfinder/jdk-decoders-w1.tsv`** — fifteen 7x5 specimens written by
`tools/jdk_decoders.py --synthesize` and measured by `tools/jdk_decoders.js -- w1` on the
same headless JDK 8 as the sixteen rows:

* **16-bit RGB PNG.** `w-rgb16` reaches ij1 as three ushort bands in a `TYPE_CUSTOM`
  raster. `ImagePlus.setImage` splits them into three 16-bit stack slices.
* **An interlaced PNG.** `w-il-g8`, `w-il-p4` and `w-il-rgb8` carry `IHDR` interlace byte
  1 over all seven Adam7 passes, and the JDK reports the same `io.type`, `io.map` and
  pixel digest for each as for its sequential twin. Adam7 is transport, not
  representation.
* **A GIF whose global colour table is shorter than 256 entries.** `w-gct2` and `w-gct16`
  measure `tk.map=2` and `tk.map=16`: `GifImageDecoder` builds a model of **exactly** the
  table's size and does not pad. The guess the previous paragraph here declined to make —
  padding with zeros — would have been wrong on both.

None of this touches a `File ▸ Open Samples` row.
"""
from __future__ import annotations

import io
import struct
import zlib
from dataclasses import dataclass

import numpy as np

from pyfiji.ij1.shortfall import NotTranscribed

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

#: `DataBuffer.TYPE_BYTE` / `TYPE_USHORT` for `openUsingImageIO`'s `custom8Bit` test.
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

    The one-bit case of `sub_byte_grey_palette`, kept under its own name because that is
    the name `read` carried through three tickets and `2:47e37c66` is the digest measured
    against it.
    """
    return sub_byte_grey_palette(1)


def sub_byte_grey_palette(depth: int) -> np.ndarray:
    """`ImageIO`'s grey `IndexColorModel` for a `(0, depth)` PNG — `2**depth` entries.

    `PNGImageReader` cannot give a `DataBuffer` fewer than eight bits per sample, so a
    greyscale PNG at 1, 2 or 4 bits arrives as **indices into a synthesised ramp** rather
    than as grey levels: `io.type` is 12 (`TYPE_BYTE_BINARY`) and `io.map` is 2, 4 or 16
    on all three (`docs/wayfinder/jdk-decoders-w1.tsv`, rows `w-g2` and `w-g4`).

    The entries are `i * 255 / (2**depth - 1)` — the ramp stretched to full range, not
    truncated. Measured, from the probe's own palette dump:

        depth 1   (0,0,0) (255,255,255)                       digest 2:47e37c66
        depth 2   0 85 170 255                                digest 4:97088966
        depth 4   0 17 34 ... 255                              digest 16:ff0286c8

    Pillow reports these files as mode `L` with the **same stretch already applied to the
    samples**, which is why `read` divides rather than reading indices off: Pillow's 102 is
    index 6 of 16, and handing 102 to a four-bit palette would index past its end.
    """
    n = (1 << depth) - 1
    i = (np.arange(n + 1, dtype=np.uint16) * 255 // n).astype(np.uint8)
    return np.stack([i, i, i], axis=1)


@dataclass(frozen=True)
class AwtImage:
    """The four facts `ImagePlus.setImage(Image)` reads, and nothing else.

    `palette is None` means the ColorModel is not an `IndexColorModel` — a
    `DirectColorModel` for a `Nf3` JPEG, a `ComponentColorModel` for an ImageIO PNG that
    is not indexed. `LookUpTable.getMapSize()` is then 0, which is the whole of what
    `setImage`'s fall-through path tests.
    """

    #: `(h, w)` indices or grey, or `(h, w, bands)` samples. RGB can be uint8 or uint16.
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
        if self.bi_type == TYPE_CUSTOM and (
            self.n_bands == 2 or (self.n_bands == 4 and self.data_type == DATA_TYPE_USHORT)
        ):
            # Grey+alpha PNGs `(4, 8)`/`(4, 16)` and RGBA16 `(6, 16)`. `ImageIO` builds a
            # `ComponentColorModel` with no standard type, and `w-ga8`, `w-ga16` and
            # `w-rgba16` all measure `io.alpha=true` on it.
            return True
        return self.bi_type == TYPE_4BYTE_ABGR or self.bi_type == TYPE_INT_ARGB

    @property
    def custom_8bit(self) -> bool:
        """`openUsingImageIO`'s `custom8Bit`, `Opener.java:760`.

            boolean custom8Bit = img.getType()==0 && img.getSampleModel().getDataType()==0;

        Both `w-ga8` and `w-rgb16` have type 0. Only the former has byte samples.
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


def _sof_payload(raw: bytes) -> bytes:
    """The frame header's payload — T.81 Table B.2, `P(1) Y(2) X(2) Nf(1)` then `Nf`x3.

    Two facts are read off it and they must come from the *same* frame: the component
    count (findings §7.1) and the per-component sampling factors (§5.2). Two independent
    walks could in principle land on two different SOF markers in a malformed file and
    then disagree about one frame, which is the class of bug where each half is right.

    Every `SOF` marker from `SOF0` to `SOF15` lays these fields out identically, so this
    accepts all of them and does not privilege baseline: `0xC4`, `0xC8` and `0xCC` are
    `DHT`, `JPG` and `DAC`, which sit inside that range without being frames.
    """
    for marker, payload in jpeg_segments(raw):
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            return payload
    raise NotTranscribed("no SOF marker in this JPEG, so neither its component count nor "
                         "its sampling factors can be read — both callers need this frame")


def _sof_components(raw: bytes) -> int:
    """`Nf` from the JPEG's SOF marker — byte 5 of the payload.

    The component count is what `sun.awt.image.JPEGImageDecoder` dispatches on, and
    therefore what decides whether ij1 gets a `ByteProcessor` or a `ColorProcessor`
    (findings §7.1). Read from the file rather than inferred from Pillow's mode, because
    Pillow's mode is a *second* notion of the same fact.
    """
    return _sof_payload(raw)[5]


def jpeg_sampling(raw: bytes) -> tuple[tuple[int, int], ...]:
    """`(Hi, Vi)` per component, in frame order — T.81 Table B.2's `Ci Hi/Vi Tqi` triples.

    Transcribed against `jpegSOF` in `tools/jdk_decoders.js:310-341`, which read the same
    bytes from the JVM side and wrote the `sof` column of
    `docs/wayfinder/jdk-decoders-stress.tsv`. That column is where §5.2's *"none of the
    eleven rows is 4:4:0"* comes from, so the two parsers agreeing is load-bearing for a
    claim beyond this function; `test_jdk_decoders.py` asserts them against each other over
    every JPEG in the tree.

    `Hi` and `Vi` are the high and low nibbles of one byte, which is the whole of the
    encoding — the JS spells it `(b >> 4) + "x" + (b & 15)` and this returns the pair
    unjoined, because the caller does arithmetic on it rather than string matching.
    """
    payload = _sof_payload(raw)
    nf = payload[5]
    out = []
    for i in range(nf):
        hv = payload[6 + i * 3 + 1]                      # Ci(1) HiVi(1) Tqi(1)
        out.append(((hv >> 4) & 0xF, hv & 0xF))
    return tuple(out)


def needs_replicated_upsampling(sampling: tuple[tuple[int, int], ...]) -> bool:
    """True for a **4:4:0** frame — the one case libjpeg 6b and libjpeg-turbo disagree on.

    ADR 0016 has the decision and `docs/wayfinder/jpeg-upsampling.tsv` the measurement.
    The mechanism, which is what this transcribes:

    libjpeg picks an upsampler per component from that component's **upsampling group** —
    how far its samples have to be stretched to reach the frame's maximum, `max_h/Hi` by
    `max_v/Vi`. libjpeg 6b has fancy (triangle-filter) upsamplers for the `h2v1` and
    `h2v2` groups and **none for `h1v2`**, so a vertically-subsampled-only frame falls
    through to plain replication. libjpeg-turbo added an `h1v2` fancy upsampler and gates
    it on `do_fancy_upsampling` — its README's first named mathematical difference from 6b.
    So turning that flag off *is* 6b for this group, and measured, it is: exact on all
    twenty 4:4:0 specimens.

    **Computed from the ratios, not matched against the string `1x2`**, and the difference
    is not academic. A **one-component** JPEG whose single component reads `1x2` has its own
    factors as the maximum, so its group is `(1, 1)`, nothing is upsampled and no divergence
    exists. Four of the eleven `Open Samples` JPEG rows are one-component, and a substring
    test would have re-routed them onto a second decoder for nothing.

    The flag must stay gated for the opposite reason as well: 6b *does* use its fancy
    filters for `h2v1` and `h2v2`, so replicating there is wrong on every 4:2:0 and 4:2:2
    specimen measured — 40 of them, `maxd` to 143 for 4:2:0 and 114 for 4:2:2.

    **And a frame that mixes h1v2 with another upsampled group refuses, because the flag is
    per-file and the answer would be per-component.** T.81 lets each component carry its own
    `Hi`/`Vi`, so `2x2,1x1,2x1` is legal: its `Cr` lands in the h1v2 group while `Cb` lands in
    h2v2, and 6b would replicate one and fancy-upsample the other. `do_fancy_upsampling` is a
    single decompression parameter, so **neither value is right** for such a file and no
    specimen in evidence is one — every sampling measured has uniform chroma. Returning True
    would be the 40-specimen error on one component; returning False would be the 20-specimen
    error on the other. Refusing by name is the only honest answer, and it is this ADR's own
    rule (a transcription with no specimen is a guess wearing a citation) rather than caution.
    """
    if not sampling:
        return False
    if any(h <= 0 or v <= 0 for h, v in sampling):
        # T.81 Table B.2 gives `Hi`/`Vi` the range 1-4, so a zero is a malformed frame and
        # not a sampling. Named rather than left to divide: `max_h // h` would raise
        # `ZeroDivisionError` from inside a predicate, which tells a reader nothing.
        raise NotTranscribed(
            f"this JPEG's frame header gives a sampling factor of zero ({sampling}), which "
            "T.81 Table B.2 does not permit (Hi and Vi are 1-4), so which upsampler libjpeg "
            "would choose for it is undefined rather than measured")
    max_h = max(h for h, _v in sampling)
    max_v = max(v for _h, v in sampling)
    # Integer division is what libjpeg does; a non-integral ratio is not a sampling a
    # conforming encoder writes, and if one arrives it simply is not the h1v2 group.
    groups = {(max_h // h, max_v // v) for h, v in sampling}
    if (1, 2) not in groups:
        return False
    # (1, 1) is "already full size, nothing to upsample", so it never conflicts.
    mixed = groups - {(1, 1), (1, 2)}
    if mixed:
        raise NotTranscribed(
            f"this JPEG mixes the h1v2 upsampling group with {sorted(mixed)}, and "
            "`do_fancy_upsampling` is one flag for the whole file — so libjpeg 6b would "
            "replicate one component and interpolate another, and no single decode "
            "reproduces it. Every sampling measured here has uniform chroma (ADR 0016)")
    return True


def _decode_440(raw: bytes) -> np.ndarray:
    """A 4:4:0 JPEG, upsampled the way libjpeg 6b does — `(h, w, 3)` uint8 RGB.

    **`simplejpeg` and not Pillow, and that is the whole of why a second JPEG binding
    ships** (ADR 0016). All three candidates link libjpeg-turbo and only this one exposes
    `do_fancy_upsampling`; both refusals were measured rather than read:

    * **Pillow 12.3.0** sets the flag only under its `draft` path, and
      `JpegImagePlugin.draft` ends `self.decoderconfig = (scale, 0)` with that `0` the draft
      flag — a literal, assigned nowhere else. Measured: calling `draft("RGB", im.size)`
      leaves `decoderconfig` at `(1, 0)` and returns a **byte-identical** array.
    * **imagecodecs 2025.3.30** offers `jpeg8_decode(data, tables, colorspace,
      outcolorspace, shape, out)` — no upsampling and no IDCT parameter at all. #53 §12
      recorded this as *unknown rather than ruled out* because nothing could install it;
      `uv` made it measurable and this is the measurement.

    `fastupsample=True` is simplejpeg's spelling of `do_fancy_upsampling = FALSE`. The
    other flag stays default: `fastdct=False` keeps `JDCT_ISLOW`, which is the accurate
    integer IDCT both libraries share and the reason everything *except* this upsampler
    already agreed (findings §5.1). Turning both off would fix the chroma and move the luma.

    The import is local because it is reached only by a 4:4:0 file, so an install missing
    the wheel fails here — naming this decision — rather than at import time on every
    launch. The refusal it raises is `NotTranscribed`'s neighbour in spirit: a named cause
    beats an `ImportError` from a module a reader has no reason to expect.
    """
    try:
        import simplejpeg
    except ImportError as exc:                                    # pragma: no cover
        raise NotTranscribed(
            "this JPEG is 4:4:0, which libjpeg 6b upsamples by replicating the chroma row "
            "and libjpeg-turbo interpolates — a 45-94 divergence in a channel on up to "
            "99% of pixels (ADR 0016). Reproducing 6b needs simplejpeg, which is a "
            "baseline dependency and is not installed") from exc
    return simplejpeg.decode_jpeg(raw, colorspace="RGB", fastupsample=True)


def _png_header(raw: bytes) -> tuple[int, int, int]:
    """`(bit_depth, colour_type, interlace)` from the IHDR — PNG spec 11.2.2.

    IHDR is always the first chunk and always 13 bytes, so this is a fixed slice rather
    than a chunk walk.
    """
    _w, _h, depth, colour, _comp, _filt, interlace = struct.unpack(">IIBBBBB",
                                                                   raw[16:29])
    return depth, colour, interlace


#: The `BufferedImage` type `ImageIO` materialises a PNG as, keyed by
#: `(colour_type, bit_depth)`. **Measured, not read**: every entry is one specimen's own
#: `io.type` column, and `test_jdk_decoders.py` asserts the mapping against it. The first
#: seven came from `jdk-decoders-stress.tsv`; the other six from
#: `docs/wayfinder/jdk-decoders-w1.tsv`, measured on the 7x5 specimens
#: `tools/jdk_decoders.py --synthesize` writes.
_PNG_BI_TYPE = {
    (0, 1): TYPE_BYTE_BINARY,       # p-bilevel, and a 2-entry model ImageIO synthesises
    (0, 2): TYPE_BYTE_BINARY,       # w-g2  — io.map=4,  lut 4:97088966
    (0, 4): TYPE_BYTE_BINARY,       # w-g4  — io.map=16, lut 16:ff0286c8
    (0, 8): TYPE_BYTE_GRAY,         # p-gry8
    (0, 16): TYPE_USHORT_GRAY,      # p-gry16
    (2, 8): TYPE_3BYTE_BGR,         # p-rgb8, and w-il-rgb8 interlaced
    (2, 16): TYPE_CUSTOM,           # w-rgb16 — 3 ushort bands, ijio.n=3
    (3, 1): TYPE_BYTE_BINARY,       # centipede-mivart.png, the real row
    (3, 2): TYPE_BYTE_BINARY,       # w-p2  — io.map=4,  lut 4:9d119248
    (3, 4): TYPE_BYTE_BINARY,       # w-p4, w-il-p4 — io.map=16, lut 16:a52650e0
    (3, 8): TYPE_BYTE_INDEXED,      # i-opaque.png, i-trans.png
    (4, 8): TYPE_CUSTOM,            # w-ga8 — ComponentColorModel, 2 bands, hasAlpha=true
    (4, 16): TYPE_CUSTOM,           # w-ga16 — ComponentColorModel, 2 ushort bands, hasAlpha=true
    (6, 8): TYPE_4BYTE_ABGR,        # p-argb
    (6, 16): TYPE_CUSTOM,           # w-rgba16 — ComponentColorModel, 4 ushort bands, hasAlpha=true
}

#: `(colour_type, bit_depth)` pairs measured and still refused (empty since GA16/RGBA16
#: decode directly from IDAT and composite using JDK 8's ComponentColorModel arithmetic).
_PNG_MEASURED_LOSS: dict[tuple[int, int], str] = {}


def _unfilter_wavefront(kinds: np.ndarray, padded: np.ndarray) -> None:
    """Undo PNG filters in place over a whole block of rows, one anti-diagonal at a time.

    `padded` is `(h + 1, w + 1, 6)` uint8: row 0 is the reconstructed row above the block
    (zeros at the top of a pass), column 0 is zeros, and `[1:, 1:]` holds the filtered
    bytes. Pixel `(r, c)` reads only its left `(r, c-1)`, above `(r-1, c)` and upper-left
    `(r-1, c-1)` neighbours, all on the two previous anti-diagonals `r + c`, so every pixel
    of one anti-diagonal is independent and is reconstructed by one vector step, whatever
    filter its row carries. The working arrays are one anti-diagonal long and int16.
    """
    h = len(kinds)
    w = padded.shape[1] - 1
    bpp = padded.shape[2]
    flat = padded.reshape(-1, bpp)          # a view: `padded` is C-contiguous
    width = w + 1
    uniform = int(kinds[0]) if (kinds == kinds[0]).all() else None
    for d in range(h + w - 1):
        r0, r1 = max(0, d - w + 1), min(h - 1, d)
        # Pixel (r, d - r) sits at flat index (r + 1) * width + (d - r) + 1, so along the
        # anti-diagonal the index steps by `width - 1 = w`.
        start = width + d + 1 + r0 * w
        span = slice(start, start + (r1 - r0) * w + 1, w)
        cur = flat[span]
        a = flat[span.start - 1:span.stop - 1:w].astype(np.int16)
        b = flat[span.start - width:span.stop - width:w].astype(np.int16)
        if uniform == 1:
            pred = a
        elif uniform == 2:
            pred = b
        elif uniform == 3:
            pred = (a + b) >> 1
        else:
            c = flat[span.start - width - 1:span.stop - width - 1:w].astype(np.int16)
            # Paeth (RFC 2083 §6.6) with p = a + b - c: |p-a| = |b-c|, |p-b| = |a-c|.
            pa, pb, pc = np.abs(b - c), np.abs(a - c), np.abs(a + b - 2 * c)
            paeth = np.where((pa <= pb) & (pa <= pc), a, np.where(pb <= pc, b, c))
            if uniform == 4:
                pred = paeth
            else:
                k = kinds[r0:r1 + 1, None]
                pred = np.select([k == 1, k == 2, k == 3, k == 4],
                                 [a, b, (a + b) >> 1, paeth], 0)
        cur += pred.astype(np.uint8)


def _unfilter_rgb16(kinds: np.ndarray, filtered: np.ndarray) -> np.ndarray:
    """Undo the PNG filters (RFC 2083 §6) of one pass; six bytes per RGB16 pixel.

    `filtered` is the pass's `(h, w, 6)` uint8 bytes and `kinds` its `h` filter types.
    Rows before the first Average or Paeth row are undone a row at a time, since None,
    Sub and Up need no left neighbour that is still being reconstructed; from there on
    `_unfilter_wavefront` takes every row, whatever its filter.
    """
    bad = kinds[kinds > 4]
    if bad.size:
        raise OSError(f"invalid RGB16 PNG filter {int(bad[0])}")
    h, w, bpp = filtered.shape
    padded = np.zeros((h + 1, w + 1, bpp), dtype=np.uint8)
    padded[1:, 1:] = filtered
    slow = np.flatnonzero(kinds >= 3)
    first = int(slow[0]) if slow.size else h
    for r in range(first):
        row = padded[r + 1, 1:]
        if kinds[r] == 1:  # Sub, a running sum for each of the six byte positions
            np.add.accumulate(row, axis=0, dtype=np.uint8, out=row)
        elif kinds[r] == 2:  # Up
            row += padded[r, 1:]
    if first < h:
        _unfilter_wavefront(kinds[first:], padded[first:])
    return padded[1:, 1:]


def _decode_rgb16(
    raw: bytes, width: int, height: int, interlace: int, n_channels: int = 3
) -> np.ndarray:
    """Read 16-bit multi-channel PNG samples (`RGB16`, `GA16`, `RGBA16`) from IDAT.

    Pillow has checked the header, image size and chunk CRCs. Read the IDAT stream
    before conversion to Pillow's eight-bit modes can discard low sample bytes.
    """
    if raw[26:28] != b"\0\0" or interlace not in (0, 1):
        raise OSError("invalid 16-bit PNG compression, filter or interlace method")
    compressed = bytearray()
    pos = 8  # skip the PNG signature
    seen = ended = False
    while pos + 12 <= len(raw):
        length, tag = struct.unpack_from(">I4s", raw, pos)
        if tag == b"IEND":
            break
        if tag == b"IDAT":
            # PNG §5.6: multiple IDAT chunks shall be consecutive. An ancillary chunk
            # after the last IDAT (tEXt, tIME) is legal; another IDAT after it is not.
            if ended:
                raise OSError("invalid RGB16 PNG: IDAT chunks are not consecutive")
            seen = True
            compressed.extend(memoryview(raw)[pos + 8:pos + 8 + length])
        elif seen:
            ended = True
        pos += 12 + length
    else:
        raise OSError("truncated RGB16 PNG")
    if not seen:
        raise OSError("invalid RGB16 PNG: no IDAT chunk")

    # Adam7 (PNG §8.2): x origin, y origin, x step, y step. Empty passes emit
    # no filter bytes. Bound inflation to `2*n_channels` bytes per pixel plus one per row.
    bpp = 2 * n_channels
    passes = ((0, 0, 1, 1),)
    if interlace:
        passes = ((0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4),
                  (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2))
    expected = bpp * width * height + sum(len(range(y, height, dy))
                                          for x, y, _, dy in passes if x < width)
    stream = zlib.decompressobj()
    try:
        data = np.frombuffer(stream.decompress(compressed, expected + 1), np.uint8)
    except zlib.error as exc:
        raise OSError("invalid RGB16 PNG compressed data") from exc
    if not stream.eof or len(data) != expected:
        raise OSError("invalid RGB16 PNG scanline length")
    del compressed

    pixels = np.empty((height, width, n_channels), dtype=np.uint16)
    pos = 0
    for x, y, dx, dy in passes:
        if x >= width or y >= height:
            continue
        pass_w, pass_h = len(range(x, width, dx)), len(range(y, height, dy))
        lines = data[pos:pos + pass_h * (1 + bpp * pass_w)].reshape(pass_h, -1)
        rows = _unfilter_rgb16(lines[:, 0], lines[:, 1:].reshape(pass_h, pass_w, bpp))
        pixels[y::dy, x::dx] = np.ascontiguousarray(rows).view(">u2")
        pos += lines.size
    return pixels


#: The sizes a GIF's colour table can have: `2**(k+1)` for the three-bit `Size of Global
#: Color Table` field (GIF89a spec 18), so eight values and nothing between them.
#: Measured at 2, 16 and 256 — `w-gct2`, `w-gct16` and the six 256-entry specimens —
#: and the rule they establish is that `GifImageDecoder` builds a model of **exactly the
#: table's size** rather than padding to 256.
_GIF_TABLE_SIZES = frozenset(1 << k for k in range(1, 9))


def _palette_of(im) -> np.ndarray:
    """Pillow's flat palette as an (n, 3) uint8, at the table's own size."""
    flat = im.getpalette()
    n = len(flat) // 3
    return np.array(flat[:n * 3], dtype=np.uint8).reshape(n, 3)


def _gif_palette_of(im) -> np.ndarray:
    """The colour table a GIF's decoder builds — `tk.map` entries, **not padded to 256**.

    The refusal this replaces said *"what the JDK's decoder builds for a short table is
    unmeasured here"*, and `docs/wayfinder/jdk-decoders-w1.tsv` is the measurement:
    `w-gct2` reports `tk.map=2` and `w-gct16` reports `tk.map=16`, each with a `tk.lut`
    digest over exactly that many entries (`2:e7d57e3a`, `16:a52650e0`). Padding with
    zeros — the obvious guess the module docstring named — would have produced a
    256-entry model and a different digest on both.

    What stays refused is a table whose size is not one of the eight the spec's three-bit
    field can express, because then Pillow has padded or truncated and the number here is
    its arithmetic rather than the file's.
    """
    pal = _palette_of(im)
    if len(pal) not in _GIF_TABLE_SIZES:
        raise NotTranscribed(
            f"Pillow reports a {len(pal)}-entry colour table for this GIF, and the "
            "Size of Global Color Table field holds three bits (spec 18), so a conforming "
            "file's table is 2, 4, 8 ... 256 entries — this number is Pillow's padding "
            "rather than the file's, and what GifImageDecoder built for it is unmeasured")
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
    # **Before `Image.open`, not inside it.** A 4:4:0 file is decoded by `_decode_440` and
    # Pillow's answer is never used, so letting `im.load()` run first would decode the
    # whole image twice — and these are the only files in the tree where two decoders
    # could both be asked.
    if is_jpeg and needs_replicated_upsampling(jpeg_sampling(raw)):
        return AwtImage(_decode_440(raw), None)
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
            pal = _gif_palette_of(im)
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

    `openPngUsingURL` (`Opener.java:679-696`) passes the same reader a byte source.
    Only the disk route wraps a 16-bit stack as a composite (`Opener.java:770-771`).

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
    # **Adam7 is a transport encoding and nothing else**, which is the W1 measurement
    # rather than a reading of the spec: `w-il-g8`, `w-il-p4` and `w-il-rgb8` are the same
    # rasters as `p-gry8`-style, `w-p4` and `w-rgb8`-style progressions written over seven
    # passes, and `PNGImageReader` reports the identical `io.type`, `io.map` and `ij.px`
    # for the interlaced file as for the sequential one — `w-il-p4` and `w-p4` both end on
    # `a2599876`. Pillow reassembles the passes except for RGB16, where _decode_rgb16
    # handles them before splitting the raster into bands.
    bi_type = _PNG_BI_TYPE.get((colour, depth))
    if bi_type is None:
        loss = _PNG_MEASURED_LOSS.get((colour, depth))
        if loss is not None:
            raise NotTranscribed(
                f"a PNG with colour type {colour} at {depth} bits per sample is "
                f"**measured** rather than unknown — {loss} — and it refuses because of "
                "the measurement: Pillow has no 16-bit colour mode and hands back 8-bit "
                "RGB/RGBA, so the low byte of every sample is gone before this module "
                "sees it (ADR 0015, docs/wayfinder/jdk-decoders-w1.tsv)")
        raise NotTranscribed(
            f"a PNG with colour type {colour} at {depth} bits per sample: the measured "
            "specimens cover (0,1) (0,2) (0,4) (0,8) (0,16) (2,8) (2,16) (3,1) (3,2) (3,4) "
            "(3,8) (4,8) and (6,8), and what `ImageIO` materialises for the rest is "
            "unmeasured here")

    with Image.open(io.BytesIO(raw)) as im:
        # PngImagePlugin reports a broken chunk (bad CRC, unreadable chunk header) as
        # `SyntaxError`, its parser's convention; to a caller of `read` it is an unreadable
        # file like any other, so it surfaces as the `OSError` every other path raises.
        # `load` already refuses a PNG with no IDAT as an `OSError`; `verify` instead
        # indexes the empty tile list and raises `IndexError`, so that case is named here.
        raw_16_channels = {2: 3, 4: 2, 6: 4}.get(colour) if depth == 16 else None
        if raw_16_channels is not None and not im.tile:
            raise OSError("invalid RGB16 PNG: no IDAT chunk")
        try:
            if raw_16_channels is not None:
                im.verify()
            else:
                im.load()
        except SyntaxError as exc:
            raise OSError(f"invalid PNG: {exc}") from exc
        if raw_16_channels is not None:
            pixels = _decode_rgb16(raw, im.width, im.height, interlace, n_channels=raw_16_channels)
            return AwtImage(pixels, None, bi_type=bi_type)
        mode = im.mode
        if colour == 0 and depth in (2, 4):
            # Greyscale below eight bits. `PNGImageReader` keeps the **index** and
            # synthesises the ramp (`w-g2`: io.map=4, ij.px=71e97717 over the values
            # 0..3); Pillow applies that same ramp to the samples and returns `L`. So
            # undo the stretch — `255 // (2**depth - 1)` is exactly the step the ramp
            # climbs by — rather than handing a stretched sample to a four-entry palette.
            step = 255 // ((1 << depth) - 1)
            a = (np.asarray(im, dtype=np.uint8) // step).astype(np.uint8)
            return AwtImage(a, sub_byte_grey_palette(depth), -1, bi_type)
        if mode == "LA":
            # Greyscale + alpha, `(4, 8)`. `ImageIO` has no standard `BufferedImage` type
            # for it: `w-ga8` reports `io.type=0` with a two-band `ComponentColorModel`
            # and `hasAlpha=true`, so `openUsingImageIO` composites it onto white by
            # **both** of its tests at once (`Opener.java:760-761`) — `custom8Bit` is
            # true here for the first time any specimen has made it true. The two bands
            # are kept as they arrive, as `(6,8)`'s four are, and the composite is
            # `composite_onto_white`'s to do.
            return AwtImage(np.asarray(im, dtype=np.uint8), None, -1, bi_type)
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


def from_screen_capture(rgb: np.ndarray) -> AwtImage:
    """`Robot.createScreenCapture(Rectangle)`'s return, as the four facts `setImage` reads.

    **The first `AwtImage` in this package that no decoder produced**, and it is named
    rather than constructed at the call site for that reason: every other one comes out of
    `read` or `create_image` with a file behind it, and ADR 0015 is about what a decoder
    may be trusted to report. A screen read has no file and no decoder, so the four facts
    are asserted here, once, against the JDK method that supplies them.

    `Robot.createScreenCapture` builds its result as
    `new BufferedImage(width, height, BufferedImage.TYPE_INT_RGB)` and fills it from the
    peer's raster, so:

        pixels      the (h, w, 3) uint8 raster the caller read
        palette     None -- a `DirectColorModel`, so `LookUpTable.getMapSize()` is 0
        transparent -1, which only ever accompanies a palette
        bi_type     TYPE_INT_RGB, which is in `RGB_TYPES`

    Those four send `ImagePlus.from_awt_image` down `:657-661`'s `ColorProcessor` arm —
    not `:632`'s multi-band split, because `TYPE_INT_RGB` is an RGB type — which is what
    makes the captured image 24-bit with a `direct` LUT. `command-effects.tsv:395-397`
    records `img.bd=24` and `img.lut=direct` on all three capture rows, and those two terms
    are this function's whole observable consequence.

    [#599](https://github.com/aseeber/PyFiji/issues/599).
    """
    if rgb.ndim != 3 or rgb.shape[2] != 3 or rgb.dtype != np.uint8:
        raise ValueError(
            f"a screen capture is an (h, w, 3) uint8 raster, not {rgb.shape} {rgb.dtype}")
    return AwtImage(pixels=rgb, palette=None, transparent=-1, bi_type=TYPE_INT_RGB)


def linear_grey_to_srgb(grey: np.ndarray) -> np.ndarray:
    """`ColorSpace.CS_GRAY` to sRGB — the gamma a two-band `ComponentColorModel` carries.

    **The finding `w-ga8` exists to catch**, and it is a colour-space difference rather
    than a decoder one. `PNGImageReader` materialises a `(4, 8)` grey+alpha PNG as a
    `ComponentColorModel` over `CS_GRAY`, which is **linear**; every other representation
    in this module is already sRGB. So when `Opener.java:766`'s `g.drawImage` asks that
    model for a pixel, the JDK encodes the linear sample before compositing, and a
    straight copy of the raster is wrong by up to 27 of 255 — measured: sample 108 with
    alpha 104 lands on 222, not the 195 a straight copy gives.

    The encoding is sRGB's own transfer function (IEC 61966-2-1), rounded to eight bits,
    and it reproduces all 35 of `w-ga8`'s samples exactly — `ijio.px=dfb175db`.

    Scalar arithmetic on a normalised float array rather than a 256-entry lookup, because
    the JDK's own `tosRGB8LUT` is the lookup and the function is what builds it.
    """
    scale = 65535.0 if grey.dtype == np.uint16 else 255.0
    g = grey.astype(np.float64) / scale
    s = np.where(g <= 0.0031308, g * 12.92, 1.055 * np.power(g, 1 / 2.4) - 0.055)
    return np.floor(s * 255.0 + 0.5).astype(np.uint8)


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
        if src.dtype == np.uint16:
            scaled = np.floor(src.astype(np.float64) * (255.0 / 65535.0) + 0.5).astype(np.uint8)
            rgb, alpha = scaled[..., :3], scaled[..., 3]
        else:
            rgb, alpha = src[..., :3], src[..., 3]
    elif src.ndim == 3 and src.shape[2] == 2:
        # Grey + alpha, `(4, 8)` or `(4, 16)`. Two bands, and the grey one feeds all three
        # channels through linear CS_GRAY -> sRGB gamma (`linear_grey_to_srgb`).
        grey = linear_grey_to_srgb(src[..., 0])
        if src.dtype == np.uint16:
            alpha = np.floor(src[..., 1].astype(np.float64) * (255.0 / 65535.0) + 0.5).astype(np.uint8)
        else:
            alpha = src[..., 1]
        rgb = np.repeat(grey[..., None], 3, axis=2)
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
