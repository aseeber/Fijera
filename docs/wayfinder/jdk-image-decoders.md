# Can Python match the JDK's own JPEG, GIF and PNG decoders, bit for bit?

Asset for [Can Python match the JDK's own JPEG, GIF and PNG decoders bit for bit?](https://github.com/aseeber/PyFiji/issues/53),
which blocks the sixteen `File ▸ Open Samples` rows — 11 JPEG, 4 GIF, 1 PNG — that
[#45](https://github.com/aseeber/PyFiji/issues/45) refused by decoder.

> **Built by [#57](https://github.com/aseeber/PyFiji/issues/57).** All sixteen open and each
> one's whole observable matches both of Fiji's recorded cells
> (`tests/test_jdk_decoded_rows.py`), so `File ▸ Open Samples` was **34 rows open and 2
> refusing** — both of the survivors on AWT font metrics rather than on a reader, and
> [#60](https://github.com/aseeber/PyFiji/issues/60) has since built those, taking the
> submenu to **36 and 0**. The shim is
> `src/pyfiji/ij1/awt_image.py` and the one seam all sixteen go through is
> `ImagePlus.from_awt_image`. Two things this document did not have: §11.A's open packaging
> question is **answered** (see the note there), and one number below was measured wrong —
> `n_bands` for a `TYPE_4BYTE_ABGR` image is 4 and not 3, which the `io.bands` column had
> right all along and a first draft of the shim did not.

These rows are unlike every other reader in this project: there is **no ij1 source to
transcribe**, because ij1 hands the bytes to the JDK and keeps what comes back. So the
fidelity target is another implementation's output, and
[ADR 0001](../adr/0001-fidelity-target.md) makes one wrong bit in one pixel a failed row.

Regenerate every number here with the commands below. **None of them launches Fiji** —
that is the whole reason the `jjs` route matters.

```bash
JRE=C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin
"$JRE/jjs.exe" -J-Xmx3g -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar \
    -scripting tools/jdk_decoders.js -- stress
```

```bash
./.venv/Scripts/python.exe tools/jdk_decoders.py             # pixel-level, needs the dumps
./.venv/Scripts/python.exe tools/jdk_decoders.py --stress
./.venv/Scripts/python.exe tools/jdk_decoders.py --check      # against the running-Fiji reference
./.venv/Scripts/python.exe tools/jdk_decoders.py --digests    # needs only build/samples/
```

The last of those is the one a test suite runs, and
[`tests/test_jdk_decoders.py`](../../tests/test_jdk_decoders.py) is where it does
([ADR 0015](../adr/0015-evidence-for-another-implementation.md)) — 64 tests over the same
comparison, of which the twelve committed specimens need **no network either**, their
bytes travelling under [`jdk-specimens/`](jdk-specimens). `--digests` compares
Pillow's decode against the committed ij1 digests and needs **only `build/samples/` and
[`jdk-decoders.tsv`](jdk-decoders.tsv)** — no JVM, no Fiji, and none of the 254 MB of
netpbm the pixel-level comparison reads. It prints:

```
16/16 decodes reproduce ij1's stored pixel array, digest for digest
```

and, on the synthetic set, **`169/169`** — where it read `154/169` until
[#59](https://github.com/aseeber/PyFiji/issues/59), the 15 failures having been exactly the
4:4:0 specimens of §5.2. They pass because PyFiji no longer decodes a 4:4:0 file the way
Pillow decodes it: the divergence turned out to be a **flag**, and
[ADR 0016](../adr/0016-jpeg-chroma-upsampling.md) reaches it.

> **§5.2's numbers below are unchanged and are still Pillow's**, deliberately. This document
> measures the libraries; ADR 0016 records what PyFiji ships. `jdk-decoders-stress-python.tsv`
> therefore still shows fifteen divergences while `--digests --stress` shows none, and the two
> are different subjects rather than one of them being stale. The new pane is
> [`jpeg-upsampling.tsv`](jpeg-upsampling.tsv), from
> `tools/jdk_decoders.py --upsampling`.

Versions pinned throughout, from
[`jdk-decoders-env.tsv`](jdk-decoders-env.tsv) and
[`jdk-decoders-python-env.tsv`](jdk-decoders-python-env.tsv): **Zulu OpenJDK
1.8.0_322-b06 win64** (`sun.awt.windows.WToolkit`), **ij1 1.54p** off
`C:\Utility\Fiji.app\jars\ij-1.54p.jar`, **Pillow 12.3.0 bundling libjpeg-turbo
3.1.4.1 and zlib-ng 1.3.1**, numpy 2.2.6, Python 3.10.10 — and, since
[#59](https://github.com/aseeber/PyFiji/issues/59), **simplejpeg 1.9.0**, which decodes a
4:4:0 JPEG and nothing else ([ADR 0016](../adr/0016-jpeg-chroma-upsampling.md)). Two builds
are fidelity-relevant now, not one.

This paragraph used to read *"`imagecodecs` is not installed and there is no `pip` here, so
every statement about it below is a reading of its documentation, never a measurement"*. **The
statements about it are measurements now**: #59 installed it with `uv` and found
`jpeg8_decode` exposes no upsampling parameter at all (2025.3.30, libjpeg-turbo 3.1.0). §12
carries the result, and `jdk-decoders-python-env.tsv` now derives that row by asking the
module rather than by quoting an answer.

Committed tables: [`jdk-decoders.tsv`](jdk-decoders.tsv) (the sixteen rows, 58 columns),
[`jdk-decoders-python.tsv`](jdk-decoders-python.tsv) (Pillow against them),
[`jdk-decoders-stress.tsv`](jdk-decoders-stress.tsv) (169 synthetic specimens) and
[`jdk-decoders-stress-python.tsv`](jdk-decoders-stress-python.tsv). The decoded pixels
themselves are 254 MB of netpbm under gitignored `build/jdk-decoders/`.

Committed **specimens**: **twelve** of [`jdk-specimens/`](jdk-specimens), 663.1 KiB. Nine
hold a *representation* finding rather than a bit-exactness one — `p-gry8`, `p-rgb8`,
`p-argb`, `p-gry16`, `p-bilevel`, `i-opaque` and `i-trans` in both PNG and GIF — so they
discriminate on every run where the 160 JPEGs discriminated once; ADR 0015 has the split and
its arithmetic. #59 added **three of the 160 synthetic JPEGs** at 56.9 KiB, because a 4:4:0
file turned out to hold a property of its own: `s-zone-440-q75` (the divergence),
`s-primaries-440-q75` (4:4:0 that is exact either way) and `s-zone-420-q75` (4:2:0, which the
fix would break if it were applied unconditionally). The remaining 157 stay under
`build/jdk-decoders/stress/` and come back with one `jjs` command.

## 1. The answer first

**Yes for all three — and the ticket's expected "no for JPEG" is wrong.** Bit-exact
agreement with the JDK's own decoders is reachable from Python today, with Pillow, on
every one of the sixteen rows.

| format | rows | verdict, **measured** | scale of the measurement |
| --- | --- | --- | --- |
| **JPEG** | 11 | **bit-exact**, every pixel | 11 rows / 21,221,838 px, plus **140** synthetic specimens / 9,175,040 px |
| **GIF** | 4 | **bit-exact**, pixels *and* palette | 4 rows / 2,608,636 px, plus 2 synthetic (a transparency index, and its control) |
| **PNG** | 1 | **bit-exact**, pixels *and* palette | 1 row / 1,022,424 px, plus 7 synthetic incl. 16-bit, alpha and `tRNS` |

Not "the pixels look the same". For all sixteen rows, Pillow's decode reproduces the
**exact `img.px` digest a running Fiji recorded** when a teammate's own menu row was
driven — `./.venv/Scripts/python.exe tools/jdk_decoders.py` prints `px.match=yes`
sixteen times, and `--check` shows `16/16` against
[`command-effects.tsv`](command-effects.tsv).

Three findings the ticket did not anticipate, each of which changes something:

- **JPEG is not a tolerance question at all**, because the JDK is not running its own
  IDCT: OpenJDK 8 bundles **IJG libjpeg 6b** and both of its JPEG front doors call
  `System.loadLibrary("jpeg")` on it. libjpeg-turbo's own README claims mathematical
  compatibility with 6b, and the measurement agrees. §5.
- **There is exactly one documented exception, and it is not the IDCT — it is 4:4:0
  chroma subsampling**, which libjpeg-turbo names in its README. It is measured here,
  it is enormous (up to **94** in a channel on 99% of pixels, not ±1), and **none of the
  eleven rows uses it**. §5.2.
- **`Opener.convertGrayJpegTo8Bits` fires on three of the eleven, not on the seven the
  ticket implies** — and for a reason nothing in ij1's source shows: four of the grey
  JPEGs arrive from AWT **already 8-bit indexed**, because they are one-component
  (`Nf1`) files. §7.1.

## 2. The `Toolkit.createImage` vs `ImageIO.read` finding

The ticket's crux. `Toolkit.createImage` does **not** reach
`com.sun.imageio.plugins.*`. Measured, by calling `sun.awt.image.FileImageSource`'s
protected `getDecoder()` — which sniffs the magic number and names a decoder without
decoding anything:

| file type | `Toolkit.createImage` reaches | `ImageIO.read` reaches |
| --- | --- | --- |
| JPEG | `sun.awt.image.JPEGImageDecoder` | `com.sun.imageio.plugins.jpeg.JPEGImageReader` |
| GIF | `sun.awt.image.GifImageDecoder` | `com.sun.imageio.plugins.gif.GIFImageReader` |
| PNG | `sun.awt.image.PNGImageDecoder` | `com.sun.imageio.plugins.png.PNGImageReader` |

`InputStreamImageSource.getDecoder` (`jdk/src/share/classes/sun/awt/image/InputStreamImageSource.java:213-253`
at tag `jdk8u322-b06`) reads eight bytes and dispatches on them; four decoders are live
(the three above plus `XbmImageDecoder`) and `Xpm2ImageDecoder`'s branch is commented
out. `FileImageSource.getDecoder` (`:50-77`) deliberately ignores the extension —
*"Don't believe the file suffix"* (`:61-62`).

**So the JDK really does ship six decoders for three formats — and on everything these
sixteen rows contain, all six agree.** Measured over the sixteen rows and 168 of the 169
stress specimens: `cmp.smpdiff = 0` and `cmp.diff = 0` on every one. The 169th is a real
decoder difference and is in §2.2. The reason for the agreement differs per format, and
only one of the three is trivial:

- **JPEG — one engine, two front doors.** `sun.awt.image.JPEGImageDecoder` declares
  `private native void readImage(InputStream, byte[])` (`:73-74`) and loads
  `System.loadLibrary("jpeg")` (`:59`); `JPEGImageReader` loads *the same library*
  (`com/sun/imageio/plugins/jpeg/JPEGImageReader.java:92`). Both JNI layers
  (`jpegdecoder.c`, `imageioJPEG.c`) sit in one directory beside one copy of IJG
  libjpeg 6b. Agreement here is structural, not a coincidence.
- **GIF — a C decoder against a Java decoder.** `GifImageDecoder` is partly native
  (`private native boolean parseImage(...)`, `:354`, over
  `native/sun/awt/image/gif/gifdecoder.c`), while `GIFImageReader` has **no** `native`
  and no `loadLibrary` — it is pure Java. So this agreement is non-trivial and rests
  on LZW being exactly specified.
- **PNG — two independent pure-Java decoders.** `sun.awt.image.PNGImageDecoder` (803
  lines) has its own `InflaterInputStream` (`:250`), its own `filterRow` (`:566`) and
  its own Adam7 table (`:615`); `PNGImageReader` (1420 lines) is a separate pure-Java
  implementation. Two independent programs, same bytes.

### 2.1 Which one is the target, per format

Only one of the two is ij1's, and it is not the same one for all three. ij1's dispatch,
for a **cached** sample — which is what every one of these sixteen rows opens:

```
URLOpener.run(name)  ->  new ImagePlus(url)  ->  Opener.openURL  ->  openCachedImage (:526)
     .gif   -> openJpegOrGif (:537)                                 -> Toolkit.createImage (:700)
     others -> IJ.openImage -> getFileType
                  case JPEG (:353) -> openJpegOrGif                 -> Toolkit.createImage (:700)
                  case PNG  (:359) -> openUsingImageIO (:749)       -> ImageIO.read (:754)
```

So **JPEG and GIF are `Toolkit`; PNG is `ImageIO`** — and `tools/jdk_decoders.js`
drives ij1's real methods for both (`openJpegOrGif` by reflection, since it is
package-private at `Opener.java:698`), rather than transcribing them.

### 2.2 And the route is load-bearing — just not on these sixteen rows

The one place the six decoders disagree, and two places the *route* changes the answer
even though the pixels agree. All three come from the stress specimens, and none of
them touches a menu row:

| specimen | `Toolkit` route gives ij1 | `ImageIO` route gives ij1 |
| --- | --- | --- |
| 16-bit greyscale PNG | 8-bit `ByteProcessor` — **the depth is thrown away** | 16-bit `ShortProcessor` |
| indexed PNG with `tRNS` | 8-bit `ByteProcessor`, palette kept | **24-bit `ColorProcessor`** |
| indexed GIF with a transparency index | 8-bit `ByteProcessor`, palette kept | **24-bit `ColorProcessor`** |

The first is a genuine decoder difference — `sun.awt.image.PNGImageDecoder` cannot
represent 16 bits and truncates, so 63,661 of 65,536 samples differ. ij1 takes the
`ImageIO` route for PNG and therefore keeps the 16 bits; a PyFiji that reached for the
Toolkit route "because that is what ij1 uses" would silently lose a whole byte per
sample.

The other two are not the decoder. `openUsingImageIO` tests
`img.getColorModel().hasAlpha()` and, when true, **composites onto white** before ij1
sees a pixel (`Opener.java:762-768`) — and `hasAlpha()` is true of an *indexed* model
with a transparent entry. So any transparency turns a PNG into 24-bit RGB, while the
same palette in a GIF stays 8-bit indexed, purely because the GIF went through
`Toolkit`. That is a real behavioural asymmetry between two formats, and it belongs in
whatever ticket builds these readers.

## 3. `GIF_Reader.java` is ruled out, and this is the citation

One of the ticket's acceptance criteria. `openCachedImage` sends any non-`.gif` to
`IJ.openImage` and a `.gif` to `openJpegOrGif`, with ij1's reason on the line above,
verbatim:

```java
// Opener.java:536-537
if (url.endsWith(".gif"))  // ij.plugin.GIF_Reader does not correctly handle inverting LUTs
    return openJpegOrGif(file.getParent()+File.separator, file.getName());
```

So `GIF_Reader.java`'s 741 lines are the **wrong source to read** for `Blobs`, `Boats`,
`Gel` and `Particles`. Reading them would have produced a transcription of a decoder
these rows never reach.

Two things make this more than a source reading. `getFileType`'s `case GIF` really does
go to `GIF_Reader` (`Opener.java:355-356`), so a `.gif` opened through
`File ▸ Open...` takes a *different* path from the same file opened through
`Open Samples` — the branch is live, and it is the cached-sample special case that
avoids it. **And it is one of three doors, not one of two**
([#56](https://github.com/aseeber/PyFiji/issues/56)): `openURL`'s cold `.gif` arm goes to
`openJpegOrGifUsingURL` (`:460-461`), which is `Toolkit.createImage(URL)`, so `File ▸ Import
▸ URL...` avoids `GIF_Reader` as well. Two of ij1's three GIF doors take the JDK's Toolkit
decoder and only `File ▸ Open...` wants the 741 lines — which is why #56 turned out not to
be blocked on them ([`import-url.md`](import-url.md) §1). And the reason in the comment is measurable: `Blobs` and `Particles` both
record `img.lut=256:6791bece`, an **inverting** LUT, which is exactly the class of file
the comment says `GIF_Reader` mishandles. `Boats` and `Gel` carry the plain grey ramp
`256:f3a25aa9`, so the two pairs are their own control.

## 4. What the target actually is: not the decoder's output, ij1's array

ij1 does not keep the `BufferedImage`. `ImagePlus.setImage(Image)`
(`ImagePlus.java:622-672`) decides everything from the AWT ColorModel:

```java
LookUpTable lut = new LookUpTable(image);            // ImagePlus.java:658
int type = lut.getMapSize()>0 ? GRAY8 : COLOR_RGB;   // :659
if (type==COLOR_RGB) ip = new ColorProcessor(image); // :661
if (ip==null)        ip = new ByteProcessor(image);  // :663
```

`LookUpTable(Image)` grabs a **1×1** rectangle just to read the ColorModel
(`LookUpTable.java:15-23`), so an `IndexColorModel` of any size — 2 entries or 256 —
sends the image down the 8-bit path. Then:

- **`ColorProcessor(Image)`** (`ColorProcessor.java:30-41`) is a `PixelGrabber` into an
  `int[]` and `new DirectColorModel(24, …)`. Nothing is lost and nothing is gained; the
  alpha byte is whatever `PixelGrabber` filled, which for an opaque source is `0xff`.
- **`ByteProcessor(Image)`** (`ByteProcessor.java:24-49`) grabs with `forceRGB=false`,
  so it keeps the **palette indices**, and then does one transformation: if the model
  has a transparent pixel it **rebuilds the `IndexColorModel` without it** (`:38-48`).
  The RGB triples survive that rebuild unchanged, measured — `i-trans-gif` has
  `tk.lut == ij.lut == 256:c267d12e`.

So the array PyFiji must reproduce is one of exactly two things: a `byte[]` of palette
indices with an `IndexColorModel`, or an `int[]` of packed `0xFFRRGGBB`.
`tools/jdk_decoders.js` dumps that array (`dump.ij`), and `tools/jdk_decoders.py`
compares against **it** rather than against a decoder's raw output — which is the
difference between measuring the target and measuring an intermediate.

**One conversion can lose something, and it does not.** Where
`convertGrayJpegTo8Bits` fires it calls `ImageConverter.convertToGray8`, which reaches
`TypeConverter.convertRGBToByte` (`:95-117`): `(byte)(r*rw + g*gw + b*bw + 0.5)`. The
weights sum to 1 and the branch only runs when `r==g==b` for **every** pixel
(`ColorProcessor.isGrayscale`, `:1391-1401`, a full scan), so the result is exactly
`r`. Inferred from the arithmetic, **and** measured: all three rows that take it come
back at the reference's digest.

## 5. JPEG: exact, on 140 specimens, with one exception found by measuring for it

### 5.1 Why it is not a tolerance question

The ticket framed JPEG as a spec-tolerance problem, and the framing is right about the
standard and wrong about this pair of implementations.

The standard first, because it is worth having on record. **ITU-T T.81's IDCT clause is
titled "A.3.3 FDCT and IDCT (informative)"** — the equations are informative, not
normative — and its NOTE says the equations *"contain terms which cannot be represented
with perfect accuracy"*, adding that the accuracy requirements *"are specified in Part 2
of this Specification"* (= ISO/IEC 10918-2 / ITU-T T.83). **T.83 itself could not be
read here**: the ITU page confirms the title and "in force" status but sells the text,
and the PDF endpoint returns HTTP 500. So the numeric bounds a conforming decoder must
meet are **not cited in this document**, deliberately, rather than quoted from memory or
a secondary index. Nothing below depends on them.

They do not matter here because **the two decoders are not two IDCTs**:

| | OpenJDK 8u322 | Pillow 12.3.0 |
| --- | --- | --- |
| library | IJG libjpeg **6b** — `jversion.h`: `#define JVERSION "6b  27-Mar-1998"`; `jpeglib.h:37`: `JPEG_LIB_VERSION 62`; `jdk/THIRD_PARTY_README:1257` | libjpeg-turbo **3.1.4.1**, v8-ABI build |
| default IDCT | `jpeglib.h:227-228` `JDCT_DEFAULT = JDCT_ISLOW`, not overridden in `jconfig.h`; set at `jdapimin.c:197`; resolved to `jpeg_idct_islow` at `jddctmgr.c:121-126` | libjpeg default, i.e. `JDCT_ISLOW` |
| does the caller override it? | `imageioJPEG.c`: **never** assigns `dct_method`. `jpegdecoder.c` does, and only for progressive previews — `:643` sets `JDCT_IFAST` while `buffered_mode`, `:657` restores `JDCT_ISLOW` on `JPEG_REACHED_EOI` | `JpegDecode.c:224-231` sets `dct_method`/`do_fancy_upsampling` **only** under `draft`, and `JpegImagePlugin.py:463` hard-codes the draft flag to `0` — so the branch is unreachable from Python |
| SIMD IDCT? | **none.** All 58 files in `native/sun/awt/image/jpeg/` enumerated: no `jsimd*`, no `.S`, no `.asm` | yes, but libjpeg-turbo lists only two mathematical differences from 6b, and the integer IDCT is not one |

libjpeg-turbo's README (tag `3.1.4`, §*Mathematical Compatibility*, L289-290) is
explicit: *"libjpeg-turbo should produce identical output to libjpeg v6b"*, with *"two
exceptions"* — 4:4:0 upsampling, and `JDCT_FLOAT`. Neither is the accurate integer
IDCT.

**One caveat worth carrying:** the `JDCT_IFAST` at `jpegdecoder.c:643` is real. A probe
that sampled an *intermediate* progressive pass would see a divergence. Only the final
pass is delivered, and 40 progressive specimens confirm the final pass agrees.

### 5.2 The one documented exception, measured

libjpeg-turbo's exception 1 is that it uses *"a 'fancy' (smooth) 4:4:0 upsampling
algorithm and libjpeg did not"* (README L292-294). `JPEGImageWriteParam` exposes no
subsampling control, so `tools/jdk_decoders.js` sets the sampling factors through the
writer's own `javax_imageio_jpeg_image_1.0` metadata tree and **records the SOF it
actually wrote**, so a writer that ignored the request would be visible rather than
assumed. 4 patterns × 4 samplings × 5 qualities = 80 specimens:

| luma sampling | specimens | exact | divergence |
| --- | --- | --- | --- |
| 4:4:4 (`1x1`) | 20 | **20** | — |
| 4:2:2 (`2x1`) | 20 | **20** | — |
| 4:2:0 (`2x2`) | 20 | **20** | — |
| **4:4:0 (`1x2`)** | 20 | 5 | `maxd` **45–94** in a channel, on **24.2–99.1%** of pixels |

The five 4:4:0 specimens that *are* exact are the whole reason this is a mechanism and
not a number: they are the `primaries` pattern, which is vertical bands and therefore
has **no vertical chroma variation to interpolate**. Two more columns pin it:

- **Per channel**, on `s-noise-440-q75`: R 61,592@70 / G 61,863@**39** / B 61,271@**94**.
  Green moves least and blue most — the ordering of the Cb/Cr coefficients in the
  YCbCr→RGB matrix. A luma-side difference would not be ordered that way.
- **Per row parity**: `even=32,468 odd=32,472` out of 32,768 each. The divergence is
  spread evenly over both row parities rather than confined to alternate rows, which is
  what two different *vertical filters* look like and what a one-row sampling offset
  would not. Worst single pixel: `(195, 28, blue)`, JDK `46` against Pillow `140`.

**Both implementations are conforming.** libjpeg 6b replicates the chroma row;
libjpeg-turbo interpolates it. T.81 specifies neither — upsampling is a decoder's
choice, and clause A.3.3 is informative about even the transform. So this is not a
rounding tolerance that could be papered over with a `±1`: it is two different
reconstruction filters, and the honest number is **94, not 1**.

> **And the second filter is switchable, which §11.C did not know when it costed the
> options.** libjpeg 6b has fancy upsamplers for the `h2v1` and `h2v2` groups and **none for
> `h1v2`**, so a 4:4:0 frame falls through to plain replication; libjpeg-turbo *added* an
> `h1v2` fancy upsampler and gates it on `do_fancy_upsampling`. Turning that off is therefore
> 6b for this group — measured exactly, on all twenty
> ([`jpeg-upsampling.tsv`](jpeg-upsampling.tsv)) — and it must stay gated, because the same
> flag breaks all forty 4:2:0 and 4:2:2 specimens where 6b *does* use its fancy filters.
> `#59` ships that, per [ADR 0016](../adr/0016-jpeg-chroma-upsampling.md). The numbers in this
> section remain what **Pillow** does, because that is the divergence the ADR answers.

**None of the eleven rows is 4:4:0**, measured from each file's SOF marker:

| sampling | rows |
| --- | --- |
| `Nf1` (greyscale, no chroma at all) | `AuPbSn 40`, `Cell Colony`, `Line Graph`, `Tree Rings` |
| `Nf3 2x2,1x1,1x1` (4:2:0) | `Clown`, `Dot Blot`, `Embryos`, `Nile Bend`, `Centipede Drawing` |
| `Nf3 1x1,1x1,1x1` (4:4:4) | `Leaf`, `TEM Filter` |

So the exception is out of scope for the sixteen rows and **in** scope for any file a
teammate opens. §11 proposes what to do about it; it is not "close enough", it is a
named, reproducible, 94-magnitude divergence with a specimen set that demonstrates it
and 60 controls that do not.

### 5.3 The stress fixture, and why eleven photographs were not enough

CONTEXT.md's sixteenth caution: work out what the fixture can discriminate. Eleven
photographs, all `SOF0` baseline, might all be "easy" for an IDCT. So
`tools/jdk_decoders.js -- stress` builds the inputs that are not:

- **uniform pseudorandom noise** — every DCT coefficient populated
- **a zone plate**, `cos(k(x²+y²))` — every spatial frequency once
- **hard step edges** at block and half-block pitch — maximal ringing
- **saturated primaries** — chroma clipping

× {1-component, 3-component} × {q25, q50, q75, q90, q100} × {sequential, progressive}
= 80, plus the 80 subsampling specimens above. **140 of the 160 are 4:4:0-free and all
140 are exact**, including noise at quality 100 and all 40 progressive files.

## 6. GIF: exact, pixels and palette

Lossless and fully specified, and it measures that way: 4 rows and 2 synthetic specimens
(a 256-entry non-grey palette, with and without a transparency index),
`cmp.smpdiff = 0` between the JDK's two decoders and `diff = 0` against Pillow, with the
palette agreeing entry for entry (`pal.diff = 0/256`).

**A caution on the citation, from the source reading.** The word *"lossless"* does not
appear anywhere in the GIF89a specification — checked. The spec instead specifies the
algorithm exactly, in Appendix F, *"Variable-Length-Code LZW Compression"*. So
losslessness for GIF has to be argued from the algorithm being exactly specified plus
the palette being explicit; it must **not** be attributed to the spec as a quotation.

The palette is the part that had to survive, since `Blobs` records
`img.lut=256:6791bece` and neither the grey ramp nor a channel colour. It does:

| row | ij1's LUT | Pillow's mode | palette |
| --- | --- | --- | --- |
| `Blobs` | `256:6791bece` (inverting) | `P` | 0/256 differ |
| `Particles` | `256:6791bece` (inverting) | `P` | 0/256 differ |
| `Boats` | `256:f3a25aa9` (grey ramp) | `L` | see below |
| `Gel` | `256:f3a25aa9` (grey ramp) | `L` | see below |

**Pillow returns `L` and no palette when a GIF's palette is the grey ramp, and that
loses nothing.** Not an assertion — the probe's `tk.ramp=yes` column *measures* that the
JDK's palette is `r=g=b=i` for every entry, and ij1's own
`ImageProcessor.getColorModel()` synthesises exactly that ramp when a `ByteProcessor` has
no model (`:159-165` → `:219` → `getDefaultColorModel`, `:2668-2680`). So the two agree
by construction once the ramp is measured, and the comparator says which case it is
rather than scoring it as a match.

Independently confirmed from the other side, which is what makes it more than an
argument: for a `Nf1` JPEG the `ImageIO` route hands ij1 a `TYPE_BYTE_GRAY` image with
**no palette at all**, and `ijio.lut` still reads `256:f3a25aa9` — the same digest the
`Toolkit` route's real 256-entry palette produces. Two different absences of a palette,
one digest.

## 7. The three side-questions

### 7.1 `Opener.convertGrayJpegTo8Bits` fires on three of the eleven, not seven

The ticket says *"a grey JPEG arrives from AWT as packed RGB and ij1 collapses it back
to 8-bit — so the row's recorded `img.bd` is a property of that call"*. Measured, that
is true of **three** of the eleven and false of the four *other* greyscale ones — and it
is those four that are interesting.

`sun.awt.image.JPEGImageDecoder` hands AWT an image whose ColorModel depends on the
JPEG's **component count** (`Nf` in the SOF marker, T.81 Table B.2):

| `Nf` | AWT ColorModel | `LookUpTable.getMapSize()` | ij1's type | `convertGrayJpegTo8Bits`? |
| --- | --- | --- | --- | --- |
| 1 | `IndexColorModel`, 256 entries, grey ramp | 256 | `GRAY8` | **never reached** — the guard is `getType()==COLOR_RGB` |
| 3 | `DirectColorModel` | 0 | `COLOR_RGB` | reached; fires iff every pixel has `r==g==b` |

So the eleven split three ways, not two:

| | rows | why `img.bd` is what it is |
| --- | --- | --- |
| **`Nf1`, indexed on arrival** | `AuPbSn 40`, `Cell Colony`, `Line Graph`, `Tree Rings` | `bd=8` is the **decoder's** doing. `ij.type=0` before any postlude; `convertGrayJpegTo8Bits` cannot run |
| **`Nf3`, grey pixels** | `Dot Blot`, `TEM Filter`, `Centipede Drawing` | `bd=8` **is** that call's doing — 24 before, 8 after, and `ij.isgray=true` is ij1's own full-image `r==g==b` scan |
| **`Nf3`, real colour** | `Clown`, `Embryos`, `Leaf`, `Nile Bend` | `bd=24`; the call runs and declines |

Two corollaries. `Prefs.openGrayscaleJpegsAsRGB` is the switch that would disable the
middle group (`Opener.java:788`) and reads **false** on this JVM, so its default is
load-bearing for three rows. And a PyFiji that implemented the ticket's stated rule —
collapse every grey JPEG after decoding — would be right on three rows and would reach
the right answer on the other four by a different route; the difference only becomes
visible on a `Nf1` JPEG whose palette is *not* the identity ramp, which the JDK does not
produce. Worth writing down as a rule with a reason rather than a coincidence.

### 7.2 `GIF_Reader.java` — §3.

### 7.3 The `ImagePlus`/`ColorProcessor` conversion — §4.

## 8. What a decoder alone does not cover: two representation gaps

Both are gaps in *what Pillow hands back*, not in the pixels. Both are mechanical, and
both need naming so the build ticket does not discover them as bugs.

**A 1-bit greyscale PNG loses its 2-entry palette.** ij1 keeps an `IndexColorModel` of
exactly two entries — measured as `(0,0,0)` and `(255,255,255)`, digest `2:47e37c66` —
and Pillow returns mode `1` with no palette. The reader must synthesise the two
entries; the indices themselves agree (`maxd=0`), because Pillow's `1` is 0/255 with
0 = black, matching index 0 = black.

The real menu row **is not affected**: `centipede-mivart.png` carries a `PLTE` chunk, so
Pillow reads it as mode `P` and the palette matches 0/2. The synthetic `p-bilevel`,
written by ImageIO as 1-bit *greyscale* with no `PLTE`, is the specimen that separates
the two — a distinction one PNG could never have shown.

**An alpha image must be composited onto white, not onto black.** `Opener.java:762-768`
fills white and draws over it; Pillow's `convert("RGB")` drops alpha, which composites
onto black. `tools/jdk_decoders.py` does what ij1 does — and keeps the wrong answer
measured in the `naive.*` columns, because a number a reader can check beats a paragraph
saying it would be wrong:

| specimen | composited onto white | naive `convert("RGB")` (black) |
| --- | --- | --- |
| `p-argb` — a real alpha ramp | **exact** | 65,280 / 65,536 px (99.6%), `maxd` **255** |
| `i-trans-png` — one transparent palette entry | **exact** | 256 / 65,536 px (**0.39%**), `maxd` 238 |

The second is the dangerous one. 0.39% of pixels is small enough to survive a visual
check and small enough that a mean-error tolerance would swallow it, while `img.px` is a
digest and fails outright. It is a two-line fix rather than a decoder problem.

## 9. The method note, because the first run produced a false finding

The first version of this probe reported that the JDK's two JPEG decoders **disagree on
grey JPEGs by up to 73 on 99% of pixels**, with a full delta histogram and a worst
pixel. Every number was real and the finding was wrong.

`BufferedImage.getRGB` converts *through* the ColorModel, and `TYPE_BYTE_GRAY`'s is a
**linear** grey ColorSpace — measured, `io.cs = type=6 sRGB=false comps=1`. So `getRGB`
applies the sRGB transfer function on the way out: a raw sample of 58 comes back as
`0x838383` = 131, which is exactly `round(255·(1.055·(58/255)^(1/2.4) − 0.055))`. The
subject was fine; the **baseline** was modelled instead of measured, which is
CONTEXT.md's twenty-first caution — a derived quantity inherits the weakest provenance
of its terms, and a delta is always derived.

The fix is `cmp.smp*`, which compares raw one-band samples with no ColorModel in the
path, and the artifact is kept measurable rather than deleted. Two habits it earns:

- **The tell was the shape of the numbers.** A histogram spanning 1..73 that peaks at
  the top (94,608 samples at delta 73) is not what a rounding difference looks like;
  a rounding difference dies out. A monotone rise to the maximum is a *transfer
  function*.
- **A three-band specimen would never have caught it**, because `TYPE_3BYTE_BGR`'s
  ColorSpace is sRGB and `getRGB` is then exact. Seven of the eleven rows are
  three-band, and every one of them agreed. The false finding was confined to exactly
  the rows whose representation differed — which is the case a per-format summary
  averages away.

## 10. Corroboration: the probe agrees with a running Fiji

None of this rests on a headless probe agreeing with itself.
`tools/jdk_decoders.py --check` joins the probe's `ij.bd` / `ij.px` / `ij.lut` onto
[`command-effects.tsv`](command-effects.tsv), which a **running Fiji** wrote by driving
each of these sixteen menu rows for real, on a different day, from a different program:

```
16/16 rows of the headless probe agree with the running Fiji's effect reference
```

`img.lut` is compared only where the reference printed it, because the effect
reference's after-side is the union of the fields *either* specimen moved — so an
absent `img.lut` means "equal to the specimen's", not "disagrees".

That join is what makes this evidence. `jjs` in Fiji's bundled JRE reaches the same
`WToolkit` and the same `libjpeg.dll` that a running Fiji does, and driving
`Opener.openJpegOrGif` by reflection means ij1's own postlude — the grey collapse, the
EXIF rotation check at `:716-745` — runs for real rather than being reconstructed. The
collapse fires on three rows and the rotation on none, both recorded per row
(`ij.grayjpeg`, `ij.exif`) so "it did not fire" is an entry and not a silence.

## 11. Proposal: **three tickets, and one of them is an ADR**

The ticket asks whether the follow-on is one or three. The measurement makes the answer
neither of those exactly: **the build is one ticket, not three, and there are two more
that are not builds.** Raising them is left to a human.

### A. One build ticket, not three — `Open Samples`' sixteen JDK-decoded rows

The reason to merge what the ticket imagined as three is that the three formats now
share *all* of their hard parts and none of their easy ones. There is no per-format
decoder to write: `Image.open` plus a representation shim is the whole of it. What is
left is one seam, used sixteen times:

- pick the representation ij1 picks, which is decided by the **route** and not by the
  format: a `Nf1` JPEG, an opaque indexed GIF and an opaque indexed PNG all become
  `ByteProcessor` + `IndexColorModel`; a `Nf3` JPEG becomes `ColorProcessor`; a 16-bit
  PNG becomes `ShortProcessor`; and an indexed **PNG** with `tRNS` becomes
  `ColorProcessor` while the same palette in a **GIF** stays `ByteProcessor` (§2.2) —
  that last asymmetry is the trap, and it has a specimen
- synthesise the identity grey ramp when Pillow returns `L` (§6) and the two-entry
  black/white palette when it returns `1` (§8)
- composite alpha onto **white** (§8)
- run `convertGrayJpegTo8Bits` on the `Nf3` grey files and not on the others (§7.1)
- drop the transparent index from the `IndexColorModel`, as `ByteProcessor` does (§4)

Splitting that three ways would triplicate the shim and give each copy one third of the
specimens. The evidence is already in the tree: sixteen `img.px` digests and their
`img.lut` and `img.bd`, plus 169 stress specimens regenerable in one command. Estimated
scope is a reader module and a table, not a decoder.

**But it does add Pillow to `src/`, which is a packaging decision, not this ticket's.**
[ADR 0012](../adr/0012-reader-packages.md) shipped `tifffile` and explicitly did not
ship Pillow, at a marginal cost measured at **15.1 MB** — CONTEXT.md's fourteenth
caution. Nothing here weighs Pillow against that decision; it only shows Pillow is
sufficient. Whether these sixteen rows are worth 15.1 MB, or whether a hand-written PNG
reader over stdlib `zlib` plus a smaller JPEG binding is better, is a live question this
document does not answer.

> **Answered by [#57](https://github.com/aseeber/PyFiji/issues/57): Pillow ships, and the
> alternative was measured rather than argued.** `simplejpeg` 1.9.0 exists, binds the same
> statically-linked libjpeg-turbo for **0.83 MiB**, and reproduces **all eleven** JPEG rows'
> `img.px` digests exactly — so the question this document left open had a real second answer,
> not a hypothetical one. #53's *"there is no `pip` here"* had expired too: `uv` is on the
> machine, so the candidate was installed into a scratch tree and run.
>
> It loses on three grounds, and the first is ADR 0015's own: a hand-written PNG and GIF
> decoder — which the 0.83 MiB does not include — would have **no version to name**, and the
> PNG claim already rests on one real row (§12). Where fidelity is hard the two candidates are
> *identical*, both being libjpeg-turbo, so the whole 13.85 MiB saving is on the two lossless
> formats where writing a decoder is pure cost. And the honest counterweight, which belongs
> here rather than only in the ADR: **69.9% of Pillow is capabilities PyFiji never uses** —
> `_avif.pyd` alone is 7.53 MiB against `_imaging.pyd`'s 2.51 — so the irreducible cost of
> this capability is nearer 2.5 MiB and the other 12.2 is packaging that cannot be installed
> apart. ADR 0012's Consequences carry the whole weighing.

### B. An ADR: how a reader row is evidenced when the target is another implementation

> **Answered by [#58](https://github.com/aseeber/PyFiji/issues/58) —
> [ADR 0015](../adr/0015-evidence-for-another-implementation.md).** The three-part claim
> below is adopted as written. The open question it names — fetch, skip, or carry a smaller
> set — turned out to be **three questions**, because the specimens are two sets doing two
> jobs: the sixteen rows' bytes come from a URL pinned by SHA-256 and are fetched, while the
> nine *representation* specimens (§2.2, §6, §8) come from no URL at all and are now
> committed at 606.2 KiB under [`jdk-specimens/`](jdk-specimens). The 160 synthetic JPEGs
> stay regenerable. And the premise that losing `--digests`' no-Fiji property *"would be a
> regression"* was wrong in the useful direction: **nothing asserted any of this** — no test
> file mentioned the tool, and `--digests --stress` exited 0 on a fresh checkout having
> measured nothing. `tests/test_jdk_decoders.py` is the tripwire that was missing.

Not a build, and it is the thing #53 was really protecting. Every reader row so far has
been evidenced by transcription-plus-digest. These sixteen cannot be, and the honest
statement of what replaces it is:

> A digest match against `command-effects.tsv`, plus a named library version, plus a
> stress fixture whose specimens are chosen to separate the candidate implementations.

The version is load-bearing in a way a transcription's never is: this document is true
of **libjpeg-turbo 3.1.4.1** and says nothing about 3.2, and a Pillow upgrade is
therefore a fidelity event. The ADR should say what the suite does about that, and the
cheap answer already exists: `tools/jdk_decoders.py --digests` needs no Fiji, no JVM and
none of the dumps — only `build/samples/` and a committed table of sixteen digests. The
open question the ADR has to settle is that `build/samples/` is **63 MB and gitignored**
([#48](https://github.com/aseeber/PyFiji/issues/48) commits their SHA-256 instead), so a
suite that asserts these rows has to decide whether it fetches them, skips loudly when
absent — which is what `--digests` does today — or carries a smaller specimen set of its
own alongside the digests.

### C. A narrow ticket for the 4:4:0 divergence

Small, and separable from A because it cannot be fixed in A. A 4:4:0 JPEG opened in
PyFiji will differ from Fiji by 45–94 in a channel on 24–99% of its pixels (§5.2). Three
options, none of them free, and the ticket's job is to pick one:

1. **Declare it**, ADR 0005-style: a named divergence, with the specimen set and the
   number, and a test asserting the divergence is *exactly* the documented one and has
   not grown. Cheapest, and honest.
2. **Refuse a 4:4:0 file by name.** The SOF marker is four bytes to read
   (`jpegSOF` in `tools/jdk_decoders.js` already does it) and a refusal is visible where
   a wrong pixel is not. Costs a file Fiji opens.
3. **Reproduce libjpeg 6b's replication.** Only reachable by decoding chroma planes
   separately and upsampling by hand, i.e. not with `Image.open`. Expensive; and
   `imagecodecs` is **not measurable here** so whether it offers a 6b-compatible path
   is unknown rather than ruled out.

Not part of A because the sixteen rows do not need it, and putting it there would make
a green suite depend on a file none of the rows contains.

> **Decided by #59: option 3, and this costing of it was wrong.** Reproducing 6b needs no
> hand-written upsampler and no chroma-plane decode — it needs `do_fancy_upsampling = FALSE`,
> because 6b has no `h1v2` fancy filter to begin with. Exact on all twenty specimens. The
> flag is unreachable from Pillow (its `draft` flag is the literal `0` in
> `JpegImagePlugin.draft`; calling `draft()` returns a byte-identical array) and absent from
> `imagecodecs` (`jpeg8_decode` has no upsampling parameter) — **both measured, the second
> closing the unknown this option's own text named**. `simplejpeg` exposes it, so it ships at
> 0.83 MiB beside Pillow and a file whose SOF says 4:4:0 goes through it. The two rejected
> options and their reasons are in [ADR 0016](../adr/0016-jpeg-chroma-upsampling.md); the
> short of it is that option 1 was only cheapest while option 3 was believed expensive, and
> option 2 would now refuse a file this repository can decode exactly.

## 12. What this does not say

- ~~**Nothing about `imagecodecs`.**~~ **Measured by #59, and the answer is no.** Installed
  with `uv` at 2025.3.30 (libjpeg-turbo 3.1.0): `jpeg8_decode(data, tables, colorspace,
  outcolorspace, shape, out)` exposes **no upsampling parameter and no IDCT parameter**, so it
  offers no libjpeg-6b-compatible path. This entry stood for three tickets as *"unknown rather
  than ruled out"*, then as *"measurable now and still unmeasured"* — worth noting that the
  distinction was maintained honestly each time rather than collapsing into a guess, because
  the guess available all along ("a codec library surely exposes its codec's flags") was
  wrong.
- **Nothing about T.83's numeric bounds.** The text is sale-only and the ITU PDF
  endpoint returned HTTP 500. No bound is quoted anywhere above, and nothing here
  needs one — the two implementations share an IDCT rather than merely conforming to
  the same tolerance.
- **Nothing about a CMYK or Adobe-APP14 JPEG.** `openJpegOrGif` has an error message
  naming exactly that case (*"ImageJ cannot open CMYK JPEGs"*, `Opener.java:705`), so
  ij1 expects to fail on it, and no specimen here has one.
- **Nothing about arithmetic-coded, 12-bit, or lossless JPEG.** libjpeg 6b cannot read
  arithmetic-coded JPEG at all, so a file ij1 refuses is out of the fidelity target by
  construction — but that is a source reading, not a measurement.
- **Nothing about animated GIF.** `GifImageDecoder` handles multiple frames and
  `openJpegOrGif` keeps one `Image`; no specimen here is animated.
- **Nothing about interlaced PNG, `gAMA`, `iCCP` or `sRGB` chunks.** The stress set
  covers bit depth, palette, alpha and `tRNS`; the colour-management chunks are
  untouched, and `PNGImageReader` and Pillow could legitimately differ on them. This is
  the largest remaining gap in the PNG claim, and it rests on **one** real row.
- **Nothing about the eleven rows' *windows*.** This is pixels, palettes and bit depth.
  Title, position, magnification and the status line are the effect reference's, and
  `Nile Bend` alone opens at `img.mag=0.25`.
- **Nothing about a JPEG with an EXIF orientation tag.** `openJpegOrGif` rotates the
  processor for one (`:716-745`), and that branch is measured only in the not-taken
  direction: `ij.exif` reads **`none` on all sixteen rows**, i.e. `ImageInfo.getExifData`
  (`ImageInfo.java:91`) returns null and the rotation cannot run. Worth measuring rather
  than inferring from the dimensions, because a 180° rotation would not swap them.
