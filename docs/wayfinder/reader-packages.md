# Which reader packages, measured against files Fiji wrote

Asset for [Decide which reader packages PyFiji ships, and which formats it reads itself](https://github.com/aseeber/PyFiji/issues/31),
decided in [ADR 0012](../adr/0012-reader-packages.md).

[`slice-readers.md`](slice-readers.md) measured **pixels**, and said so: the slice's
own TIFF was written by `tifffile.py` and carries no ImageJ header, so nothing there
covered the metadata an ij1-written TIFF puts in `ImageDescription` and in private
tags 50838/50839. This is that gap closed. The subject is a file **Fiji wrote** and
the reference is **Fiji's own read of it**.

Regenerate with two commands. The first needs Fiji once; the second never does:

```bash
"C:/Utility/Fiji.app/ImageJ-win64.exe" -- --allow-multiple --run tools/tiff_reference.js
```

```bash
python tools/tiff_compressed.py
```

Versions pinned throughout: **Fiji 2.14.0 / ij1 1.54p** at `C:\Utility\Fiji.app`;
tifffile 2025.5.10, Pillow 12.3.0 (bundling libtiff 4.7.1), numpy 2.2.6, and
**imagecodecs absent**, which is the condition under test. Committed as
[`tiff-reference.tsv`](tiff-reference.tsv) (193 rows), the header strings verbatim as
[`tiff-descriptions.txt`](tiff-descriptions.txt), and the specimens themselves under
[`tiff-specimens/`](tiff-specimens) — 261 KB, so `tests/test_readers.py` asserts every
claim below on a machine with no Fiji.

## 1. The answer first

**`tifffile` ships. Pillow does not. `imagecodecs` does not.** And four of the
ticket's premises were wrong:

| the ticket said | measured |
| --- | --- |
| "Pillow — already a baseline dependency" | **it is not.** `pyproject.toml` ships PySide6-Essentials and numpy; Pillow is a `tools` extra, imported nowhere in `src/`. Its marginal cost is **15.1 MB**, against tifffile's **1.5 MB** |
| `imagecodecs` "mandatory in practice for LZW, Deflate or JPEG-in-TIFF" | **LZW only.** Deflate goes through stdlib `zlib` and PackBits is pure Python inside tifffile — §3 |
| Pillow "reads none of" the ImageJ metadata | true, and beside the point: it **cannot open** an ij1-written 16-bit TIFF with an inverting LUT at all — §4 |
| JPEG-in-TIFF is one of the codecs to decide about | **ij1 cannot read it either**, so decoding it would be an improvement rather than fidelity — §3 |

The two live decisions were therefore not the ones the ticket framed. What replaced
them: where the seam between tifffile and transcribed ij1 code falls (§5, and the
assertion it demanded fired immediately), and what happens when a file needs LZW
(§3).

## 2. Five specimens Fiji wrote, and what Fiji recovers from them

`tools/tiff_reference.js` builds each one in ij1's own classes, saves it with
`FileSaver.saveAsTiff` — the call `File ▸ Save As ▸ Tiff...` makes — then reopens it
and records what came back, at both the `FileInfo` and the `ImagePlus` level.

| specimen | what it is for | header (`ImageDescription`) |
| --- | --- | --- |
| `composite.tif` | c=2 z=3 t=2, per-channel LUTs and ranges, 12 slice labels, `Info`, calibration | `images=12 channels=2 slices=3 frames=2 hyperstack=true mode=composite unit=micron finterval=0.25 spacing=1.5 loop=false min=500.0 max=9000.0` |
| `single.tif` | one 16-bit plane, an **inverted LUT**, an ROI and a 2-ROI overlay | `unit=inch min=100.0 max=900.0` |
| `micron.tif` | the escape path — `setUnit("um")`, plus `zunit` and `spacing` | `unit=\u00B5m finterval=2.5 zunit=nm spacing=0.5 …` |
| `float.tif` | GRAY32, `SAMPLE_FORMAT=3` | `min=0.5 max=60.25` |
| `rgb.tif` | 24-bit, `photometric=2`, where "bit depth" stops being a number | `ImageJ=1.54p` alone |

Three facts worth reading off the reference rather than the source:

- **A TIFF Fiji wrote is never compressed.** `fi.compression` is 1 for all five, and
  `TiffEncoder.java:292` is `writeEntry(out, COMPRESSION, 3, 1, 1)` with the comment
  `//No Compression` — unconditional, no branch. So a codec is only ever needed for a
  file some other program produced, and a Fiji→PyFiji round trip cannot need one.
- **The header carries what the tags cannot.** `fi.pixelDepth` reads 1 and
  `fi.frameInterval` reads 0 on `micron.tif`, while the `ImagePlus` ends up with 0.5
  and 2.5: both come from the description, applied by `decodeDescriptionString`
  *after* the tags (`FileOpener.java:617-645`). A reader that stopped at the TIFF tags
  would report the defaults and look right.
- **The pixel size does not round-trip, and the loss is the writer's.**
  `TiffEncoder.java:339-341` stores `(int)(1.0/pixelWidth * 1000000)` over `1000000`,
  so 0.325 becomes the rational `3076923/1000000` and comes back as
  `0.32500000812500024`. The last digit then depends on how the *reader* spells the
  reciprocal: ij1 divides twice (`1.0/(num/den)`, `TiffDecoder.java:472-478`) where
  the one-division form `den/num` gives `0.3250000081250002`. Fiji reports the first,
  so the transcription divides twice too.

## 3. The codec set is closed, four entries long, and only one entry costs anything

`ImageReader.uncompress` dispatches on five constants and has no `else`
(`ImageReader.java:946-952`): PackBits, LZW, LZW-with-differencing, ZIP (Deflate) and
ZIP-with-differencing. Everything outside that is outside the fidelity target by
construction — Bio-Formats is out of scope, and it is Bio-Formats that reads the rest.

Measured, with no imagecodecs installed (`tools/tiff_compressed.py`):

| specimen | tag | tifffile | Pillow | Fiji |
| --- | --- | --- | --- | --- |
| `none` | NONE | exact | exact | exact |
| `packbits` | PACKBITS | exact | exact | exact |
| `deflate` | ADOBE_DEFLATE | exact | exact | exact |
| `deflate_pred` | ADOBE_DEFLATE, predictor 2 | exact | exact | exact |
| `lzw` | LZW | **needs imagecodecs** | exact | exact |
| `lzw_pred` | LZW, predictor 2 | **needs imagecodecs** | exact | exact |
| `jpeg` | JPEG | needs imagecodecs | decodes (lossy) | **garbage** |

Fiji's column is a real read, not an inference: all six 16-bit specimens come back to
**one digest**, `629f60630a73663c1dbff2661064a737`, from six different
`fi.compression` values. So an LZW file is one Fiji opens and PyFiji does not, and
that is a gap rather than a shared limit.

**The JPEG row is an ij1 defect, caught firing.** `TiffDecoder` never assigns
`FileInfo.JPEG`; compression tag 7 falls into the error branch — *"ImageJ cannot open
TIFF files compressed in this fashion"* — **except** when `fi.width<500`, exempted to
tolerate "Spot camera compressed thumbnails" (`TiffDecoder.java:437-443`). The 64×64
specimen takes that exemption, so `fi.compression` stays 1 and the JPEG stream is read
as samples. Fiji shows an image whose digest is unrelated to the picture. PyFiji
refuses instead, and the reason it is not reproduced is not squeamishness: the output
is whatever bytes the JPEG stream happens to hold, so there is nothing to be faithful
*to*.

**A transcribed LZW decoder is refuted on speed.** `ImageReader.lzwUncompress` is 55
lines and ports directly, and a straight port took **26.8 s** for one 2048² plane
against libtiff's **0.05 s** — 500×, because LZW is inherently sequential and numpy
cannot vectorise it. For scale: reading and digesting the whole 1.6 GB slice three
times over took 26 s (#28).

So LZW is the whole of the question, and ADR 0012 answers it by refusing loudly and
naming `pyfiji[codecs]`.

## 4. Pillow cannot open a file class Fiji writes

```
PIL.UnidentifiedImageError: cannot identify image file 'single.tif'
```

The chain, all in ij1's source:

1. `ImagePlus.getFileInfo` sets `fi.whiteIsZero = isInvertedLut()` (`ImagePlus.java:2387`)
2. `TiffEncoder` writes `photoInterp = fi.whiteIsZero?0:1` (`TiffEncoder.java:43`)
3. Pillow's `TiffImagePlugin.OPEN_INFO` has **no 16-bit MINISWHITE entry**, so `_open`
   raises before any pixel is read.

An inverting LUT is not exotic in ImageJ — `Image ▸ Lookup Tables ▸ Invert LUT` does
it, and `Prefs.useInvertingLut` makes it the default for new 8-bit images, which is
the flag `ImageConverter`'s postlude already reads (#29). Pillow opens `rgb.tif`,
`float.tif` and `composite.tif` from the same writer, so this is about the file and
not about ij1's writer in general.

That is the disqualification. The metadata is the second reason and the weight is the
third: 15.1 MB against 1.5, for less.

## 5. What tifffile recovers, and the one place it disagrees with ij1

Everything, including the private tag: `channels slices frames hyperstack mode unit
finterval spacing loop min max Info Labels Ranges LUTs Properties ROI Overlays`. And
`series[0].axes` is **`TZCYX`** with shape `(2, 3, 2, 64, 64)` — ADR 0007's canonical
plane order exactly.

The disagreement is in the description, and it is the reason ADR 0012's chosen seam
asserts rather than trusts:

```
on disk           unit=\u00B5m
ij1 reports       µm
tifffile reports  \u00B5m        (seven literal characters)
```

`FileSaver.appendEscapedLine` writes every character outside `0x20..0x7e` as
`\uXXXX`, and `decodeDescriptionString` parses the whole string back with
**`Properties.load`** (`FileOpener.java:613`). tifffile splits on `=` itself and does
no unescaping. Since `Calibration.sanitizeUnit` turns `"um"` into `"µm"`, this hits
the commonest unit in microscopy — a PyFiji taking tifffile's parse verbatim would
show `\u00B5m` in the status bar.

The fix was already in the repository: `prefs.parse_properties`, ADR 0011's parser,
written because `IJ_Prefs.txt` is a Properties file too. So the description goes
through it and only the *binary* metadata comes from `imagej_metadata`, where there is
no escaping to get wrong.

`getDescriptionString` also ends the header with a NUL (`sb.append((char)0)`), which
`Properties` treats as an ordinary line and which therefore becomes a key with an
empty value. Harmless, and stripping it would be a divergence.

## 6. The display range on open is three rules, and the header picks

| file | rule | result |
| --- | --- | --- |
| the team's `.tif` (no ImageJ header) | slice 1's extent, `Opener.java:905-911` | `0..10870`, where plane 2's extent is `0..992` |
| `micron.tif` (`min=3.0 max=1700.0`) | the header overrides, `FileOpener.java:453-461` | `3..1700`, where plane 1's extent is `0..4095` |
| a stack whose slice 1 is uniform | the whole stack's extent, `FileOpener.java:301-303` | fires only when min still equals max |

Both of `Opener`'s stack paths call `setCalibration`, so rule 2 applies whichever way
the file was read — which is what makes an ij1-written TIFF reopen at the range it was
saved with and a foreign one autoscale. `micron.tif` is the specimen that separates
them, and it separates them the right way round: a reader that only autoscaled would
report `0..4095` and look plausible.

Two guards in the same function land on opposite sides of the same question, and both
are ij1's:

- **display ranges are discarded whole** when the channel count disagrees —
  `if (displayRanges!=null && channels!=displayRanges.length/2) displayRanges = null`
  (`CompositeImage.java:151-152`);
- **LUTs are applied partially**, bounded by `i<channelLuts.length` with no such test
  (`:158`);
- **slice labels** need `length<=stack.size()` (`FileOpener.java:285`), so fewer is
  fine and more discards every one.

## 7. PGM needs no package, and its reader has a reproducible defect

Four greyscale branches transcribed — P1/P4 bitmap and P2/P5 graymap, ASCII and raw,
8- and 16-bit — with P3/P6 colour recognised by magic number and refused by name.
`src/pyfiji/ij1/pgm_reader.py`, and the team's own 68 files come back byte-identical
to Fiji's read.

Three details are the whole job, and #28 named two of them:

- **big-endian samples** (`PGM_Reader.java:283`, commented `//big endian`);
- **the header eats exactly one whitespace byte after `maxval`**, because
  `StreamTokenizer` holds the character that ended a number in its own `peekc`. That
  is why the slice's headers are exactly 19 bytes, why netpbm allows only one
  whitespace character there, and why a hard-coded 19 would have passed every test
  that used only this slice;
- **the rescaling is asymmetric**: the 8-bit branch divides by `maxval` with integer
  division and masks to a byte, so 50/100 becomes **127** and a sample above `maxval`
  wraps rather than clipping (200 with maxval 100 gives 254); the 16-bit branch does
  not rescale at all.

**One defect reproduced.** The raw-PBM unpack writes into the array it reads
(`PGM_Reader.java:139-145`), and for byte 0 the `bit=7` pass overwrites `pixels[0]`
before the `bit=6` pass reads it — so the first eight pixels come out uniform,
decided by bit 7 alone. Byte 1 expands correctly, which is what makes it a defect
rather than a misreading of the format. Deterministic, so ADR 0005 applies.

**One not reproduced.** `openRawImage` assigns `InputStream.read`'s per-call return to
its running offset (`:269-273`), so a third short read overwrites the second. Whether
it fires depends on how a Java `BufferedInputStream` chunks a local file, which is a
property of the runtime rather than of ij1 — there is no behaviour to be faithful to.

## 8. What mutation testing changed, which was more than the tests

**67 mutations, all caught, and three needed a code change rather than a test.** Nine
of the first sixty-one survived; six were plain test gaps and are now closed. The
other three, and one of them found the next:

| survivor | what it meant |
| --- | --- |
| `header: photometric 1 is whiteIsZero` | `TiffHeader.white_is_zero` was **set and never read**. `FileOpener.createColorModel` makes it the fallback palette's argument, so it now selects `lut.inverting()` — a MINISWHITE TIFF with no ColorMap opens inverted, as ij1's does |
| `range: 8-bit autoscales too` | `display_range`'s fallback scanned the data for **every** type, so ij1's exclusion of 8-bit from the open-time autoscale (`Opener.java:905-907` lists five types and not GRAY8) was unobservable. `ByteProcessor.java:20` is `int min=0, max=255` with no `findMinAndMax` behind it — the same absence #29 pinned for `resetMinAndMax` |
| `range: the fixed range beats an explicit one` | the *fix* for the row above, mutated: returning 0..255 before consulting the LUT would make `Brightness/Contrast` a no-op on every 8-bit image. The fallback is per type; the answer is not |
| `shaped: not refused` | found while writing a test, not by a mutation: `tifffile.imwrite` of a 3-D array writes **one** page holding every plane unless told otherwise, and that reached `ArrayPlanes` as an error about "4 dimensions" three calls later. Refused by name now, because ij1 would read the first plane only and nothing here has measured it |

Two of the nine were artifacts of the run rather than of the code, and both are worth
knowing before running one:

- **a mutant can hang instead of failing.** Switching off `_Tokenizer`'s comment branch
  leaves a scan that returns an empty token without advancing, so `number()`'s
  skip-the-wrong-token loop spins. No test passes, so it is caught — but it stalls the
  whole run, and a caught mutation is indistinguishable from a slow one without a
  per-mutation timeout.
- **a mutation can be a no-op you wrote yourself.** One meant to *repair* ij1's PBM
  unpacking defect copied the array and then went on reading the copy it was writing,
  so it reproduced the defect it claimed to remove and "survived" without changing
  anything.

And one test passed on somebody else's exception: a guard raising
`ValueError("…the stack has 6")` asserted with `"6" in str(e)` is satisfied by numpy's
own *"cannot reshape array of size 96"* once the guard is deleted.

## 9. What this does not say

- **Nothing about the 17 formats without readers.** TIFF and PGM are transcribed;
  `Opener` sniffs 19 and defers in four places (#5).
- **Nothing about writing.** ij1 saves as well as opens, and `TiffEncoder` is read
  here only for what it tells us about the files it produced.
- **Nothing about ROI or overlay contents.** The bytes are recovered onto
  `TiffHeader` and dropped: `RoiDecoder` is 700 lines and nothing yet draws an
  overlay, so a TIFF saved with a selection reopens without one.
- **Nothing about the three composite modes.** `mode=color` and `mode=grayscale` look
  different on screen from `mode=composite`, and ADR 0007's single `composite` flag
  represents none of the three. `opener.MODES` names them so the gap has a shape.
- **Nothing about codecs ij1 cannot read either** — JPEG-2000, ZSTD, WebP, LERC,
  JPEG-XL. Those are the bulk of what `imagecodecs` exists for, and they are out of
  scope for the same reason Bio-Formats is.
