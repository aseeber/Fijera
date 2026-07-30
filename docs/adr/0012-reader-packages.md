---
status: accepted
date: 2026-07-27
deciders: aseeber
supersedes:
superseded-by:
---

# 12. PyFiji ships tifffile, reads PGM itself, and refuses LZW by name

## Context

[Decide which reader packages PyFiji ships, and which formats it reads itself](https://github.com/aseeber/PyFiji/issues/31)
asked three questions: whether PGM needs a dependency, `tifffile` or Pillow for TIFF,
and whether `imagecodecs` ships at 68.1 MB. [#28](https://github.com/aseeber/PyFiji/issues/28)
had removed the reason it could not be asked — every file in the slice is layer 1 and
every plane comes back byte-identical — so it was a trade-off between weight and
fidelity rather than a coverage gap.

The ticket also named the one thing #28 had not measured: the metadata an ij1-written
TIFF carries in `ImageDescription` and in private tags 50838/50839. The slice's TIFF
was written by `tifffile.py` and has no such header, so *"no measurement here covers
it"*.

Measuring it first changed the question. `tools/tiff_reference.js` writes five
specimens through Fiji's own `FileSaver` and records what Fiji recovers from each; the
whole of it is [`reader-packages.md`](../wayfinder/reader-packages.md). **Four of the
ticket's premises were wrong.**

**Pillow is not a baseline dependency.** `pyproject.toml` shipped PySide6-Essentials
and numpy; Pillow was a `tools` extra, imported nowhere in `src/`. So its marginal cost
is **15.1 MB installed** and tifffile's is **1.5 MB** with numpy its only requirement —
the cheaper package, and also the more capable one. `slice-readers.md` §8 and
`pure-python-readers.md` both said otherwise and are corrected.

**Pillow cannot open an ij1-written 16-bit TIFF with an inverting LUT.**
`ImagePlus.java:2387` sets `fi.whiteIsZero = isInvertedLut()`, `TiffEncoder.java:43`
writes `photometric=0`, and Pillow's `OPEN_INFO` has no 16-bit MINISWHITE entry — so
`Image.open` raises `UnidentifiedImageError` on a file Fiji saved. Not a metadata
shortfall: a whole file class, produced by a menu item
(`Image ▸ Lookup Tables ▸ Invert LUT`) and by the `Prefs.useInvertingLut` default that
`ImageConverter`'s postlude already reads.

**`imagecodecs` is needed for LZW and for nothing else in scope.** ij1's codec set is
closed and four entries long — `ImageReader.uncompress` dispatches on PackBits, LZW,
LZW-with-differencing, ZIP and ZIP-with-differencing and has no `else`
(`ImageReader.java:946-952`). Of those, tifffile does Deflate through stdlib `zlib` and
PackBits in pure Python, both exact and both with a horizontal predictor. Only LZW
fails. And `TiffEncoder.java:292` writes `COMPRESSION = 1` unconditionally, so **a TIFF
Fiji wrote is never compressed** and a Fiji→PyFiji round trip cannot need a codec at
all.

**JPEG-in-TIFF is not in the fidelity target.** `TiffDecoder` never assigns
`FileInfo.JPEG`; compression 7 hits its error branch — *"ImageJ cannot open TIFF files
compressed in this fashion"* — except below 500 px wide, where it is exempted for "Spot
camera compressed thumbnails" (`TiffDecoder.java:437-443`) and the JPEG stream is read
as samples. Measured: Fiji opens the 64×64 specimen and shows garbage.

Two things measured on the other side. tifffile recovers the **whole** ImageJ header
including the private tag parsed into `Ranges`, `LUTs`, `Labels`, `Info`,
`Properties`, `ROI` and `Overlays`, and its `series[0].axes` is `TZCYX` — ADR 0007's
canonical plane order exactly. And a transcribed LZW decoder is refuted on speed: a
straight port of `lzwUncompress` took **26.8 s** for one 2048² plane against libtiff's
**0.05 s**, where reading the whole 1.6 GB slice takes 26 s.

## Decision

**1. `tifffile` ships, and the seam is: tifffile supplies the structure and the tags,
`ij1/` transcribes what ij1 *does with* them.** So `TiffDecoder`'s 881 lines of IFD
walking are not reproduced and `FileOpener.setCalibration` is — the calibration, the
`spacing`/`finterval` the tags do not carry, the dimension product test, the
`min=`/`max=` override, the slice-label and channel-LUT guards. Pillow is not a
dependency; the `tools` extra stays.

**The condition on taking tifffile's metadata was that it be asserted against Fiji's
own read of the same file, and the assertion fired immediately.**
`FileSaver.appendEscapedLine` writes every character outside `0x20..0x7e` as `\uXXXX`
and `decodeDescriptionString` parses the header back with `Properties.load`
(`FileOpener.java:613`); tifffile splits on `=` and does no unescaping. Since
`Calibration.sanitizeUnit` turns `"um"` into `"µm"`, a micron image's `unit` comes back
from tifffile as seven literal characters. So the **description** goes through
`prefs.parse_properties` — ADR 0011's parser, which exists because `IJ_Prefs.txt` is a
Properties file too — and only the *binary* metadata comes from `imagej_metadata`,
where there is no escaping to get wrong. The divergence is pinned by a test rather than
only routed around, so a future tifffile that starts unescaping fails loudly instead of
silently double-handling.

**2. PGM is transcribed, four greyscale branches of six.** P1/P4 bitmap and P2/P5
graymap, ASCII and raw, 8- and 16-bit, in `ij1/pgm_reader.py`; P3/P6 colour is
recognised by magic number and refused by name, because ij1 packs it through
`ColorProcessor`'s `(r*255/maxValue)<<16` and a 48-bit PPM through three
`ShortProcessor` slices — arrangements nothing else in PyFiji exercises and no file the
team owns would test. Pillow was rejected here twice over: 15.1 MB for a format that
needs nothing, and its mode `I` is int32, which would double a 1.6 GB stack's peak
footprint behind an easily-forgotten cast.

**3. An LZW page refuses by name and points at `pyfiji[codecs]`.** Nothing ships:
`imagecodecs` is 68.1 MB against a ~206 MB install, no file in evidence needs it, and
whether it belongs in the artifact is the open packaging question's arithmetic rather
than this one's. `CompressionNotAvailable` says LZW *is* something ij1 reads, so the
message states a gap rather than blaming the file. Anything outside ij1's four codecs —
JPEG included — raises `NotTranscribed`, which makes PyFiji **stricter than Fiji by one
branch**: the sub-500 px JPEG exemption is not reproduced, because its output is
whatever bytes the JPEG stream holds and there is nothing to be faithful to.

## Consequences

**`python -m pyfiji --open` works on both formats the team has.** Dispatch is
`Opener.getFileType`'s byte sniff and never an extension, so a `.dat` holding a `P5` is
a PGM. The team's own `.tif` and all 68 `.pgm` files come back byte-identical to Fiji's
read, and the TIFF still opens at `0..10870`.

**The display range on open is three rules, and which applies is the file's doing.**
Slice 1's extent for a foreign TIFF (`Opener.java:905-911`), the header's `min=`/`max=`
where there is one (`FileOpener.java:453-461`), and the whole stack's extent when slice
1 is uniform (`FileOpener.java:301-303`). `micron.tif` is the specimen that separates
the first two: it opens at `3..1700` where its plane 1 runs `0..4095`.

**`ImagePlus` grew three things and refused a fourth.** `set_dimensions` (over
`PlaneSource.reshaped`, a relabelling rather than a reordering — legitimate because
`stack_index` is already a C-order flat index into the canonical axes), `slice_labels`,
and `info`. It did **not** grow a composite *mode*: ADR 0007's single `composite` flag
means "per-channel ranges are independent", which all three of ij1's modes share, so
`mode=color` and `mode=grayscale` are a named gap in `opener.MODES` rather than a
represented one. ROI and overlay bytes are recovered onto `TiffHeader` and dropped —
`RoiDecoder` is 700 lines — so a TIFF saved with a selection reopens without one.

> **Closed by [#54](https://github.com/aseeber/PyFiji/issues/54), and the sentence above
> was wrong twice.** `RoiDecoder.java` is **603 lines**, not 700 — a round number that
> was never counted. And the size was the wrong reason to give: most of those lines
> build ij1 `Roi` subclasses that decide *appearance*, while what a reopened selection
> needs is type and bounds, which is a fraction of the file. `ij1/roi_decoder.py`
> replaces the drop: `single.tif`'s selection and its two-ROI overlay now match a
> running Fiji's own read of them (`tiff-reference.tsv`, the specimen this ADR
> commissioned), and every stored type decodes.
>
> **What replaced the gap is a narrower one, and it is not in this decoder.** Five
> subtypes are refused **by name** because ij1 recomputes their bounds *after* decoding,
> so the numbers in the file are not the numbers Fiji shows: `TextRoi.updateBounds`
> re-measures width and height through `g.getFontMetrics` (`TextRoi.java:489-504`) and
> `Arrow.getBounds` returns the arrowhead's envelope (`Arrow.java:290-295`). Both
> `File ▸ Open Samples` rows that carry an overlay are held by exactly that, so what
> they wait on is the AWT font-metric surface `awt-peer-metrics.tsv` measures for
> dialogs — not a reader.
>
> **One consequence of this ADR reverses.** A TIFF whose overlay holds a refused subtype
> now **fails to open** where it used to open without its overlay. Under
> [ADR 0001](0001-fidelity-target.md) that is the correct direction: an image silently
> missing its text is a visible deviation from what Fiji draws, so opening it is a wrong
> answer rather than a partial one.

> **The composite-mode gap is closed by [#52](https://github.com/aseeber/PyFiji/issues/52),
> and it turned out to be two gaps rather than one.** `ij1/composite_image.py` transcribes
> all three modes, and `opener.MODES` is gone: the constants live there and
> `ImagePlus.display_mode` holds which one an image has.
>
> **The first gap was not the mode — it was a second palette store.** This ADR's sentence
> said all three modes *"share"* ADR 0007's single flag, which is true of the display range
> and false of the palette. `CompositeImage.lut[]` is what the channels are blended through
> and `ImageProcessor.cm` is what a single plane is drawn through, and
> `CompositeImage.updateImage`'s COLOR arm (`:227-228`) is the one line that connects them.
> This ADR's own `composite.tif` is the file that proves it: `mode=composite`, with
> `imp ch1 lut md5` recording the file's green channel LUT and `imp isInvertedLut`
> recording the grayscale ramp the front processor kept. #52 made `luts[]` do both jobs
> first and failed that reference, which is what the specimen was commissioned for.
>
> **The second gap was RGB48**, refused here by name; `opener.rgb48_channels` reads it, so
> three interleaved 16-bit samples per pixel become three channels labelled Red/Green/Blue
> and `refuse_file_type` is gone with its one arm. `hela-cells.tif` is the specimen and it
> is Fiji's own `img.px` that says the de-interleave is right.
>
> **And one line of this ADR's reader was in the wrong place.** `fi.displayRanges` and
> `fi.channelLuts` are read by `CompositeImage` and by nothing else in ij1, so applying
> them during the read reached a single-channel image — which ij1 never wraps. They moved
> to `composite_image.setup_luts`, and `Opener.makeComposite`'s four-conjunct gate replaced
> a one-conjunct stand-in (`n_channels > 1`) that was neither of ij1's two gates.

**RGB has a fixed display range, and finding that out was this ticket's doing.**
`ColorProcessor.java:18` is `protected int min=0, max=255`, a field initialiser with no
`findMinAndMax` behind it, so `display_range` returns 0..255 for `COLOR_RGB` instead of
the extent of the packed `0xFFrrggbb` ints — which for the specimen is about 4.28
billion. Nothing could open an RGB image before, so nothing had asked.

> **"Fixed" was the wrong word, and [#55](https://github.com/aseeber/PyFiji/issues/55) is
> the specimen that shows it.** That ticket was raised partly to resolve this sentence
> against `Cardio (RGB DICOM)`'s recorded `img.dmax=254`, and the answer is that **this ADR
> is right about the fallback and wrong about "fixed"**. There is no open-time autoscale for
> RGB — no reader moves the range, which is all this ADR could measure — but
> `ColorProcessor.setMinAndMax` exists (`:161-186`) and `DICOM.run` calls it from the Window
> Center and Window Width tags (`DICOM.java:144-154`).
>
> **And it is a third rule rather than a second.** `ColorProcessor` stores
> `this.min = (int)min` — a **truncation** — where `ByteProcessor.java:436-437` and
> `ShortProcessor.java:272-273` both apply `Math.round`. The window tags give `-0.5` and
> `254.5`, so `254` is the truncation's own witness: rounding would have recorded `0..255`
> and been indistinguishable from the fallback. `ImagePlus.TRUNCATED_RANGE_TYPES` carries it,
> beside the two that round.
>
> **The range is not all it moves.** `setMinAndMax` on a `ColorProcessor` builds a 256-entry
> table and runs it over all three samples of every pixel in place (`:181-185`), because
> there is no palette to remap. On this one file the table is the **identity** —
> `(int)(256.0*i/255.0)` is `i` for `0..254` — so `img.px` agrees with a plain planar
> de-interleave and cannot witness the step at all. `ij1/color_processor.py` says so where
> the arithmetic is, because a pixel digest that agrees for the wrong reason is worse than
> one that disagrees.
>
> `ADR 0012`'s own arithmetic is untouched: this is a sentence about a *fallback* that
> over-reached into a claim about a *value*.

**Two ij1 defects reproduced and three deliberately not, each with a stated reason.**
Reproduced: `getColor`'s reachable sentinel is ADR 0011's, and here a raw PBM's first
eight pixels come out uniform because the unpack loop reads what it has just written
(`PGM_Reader.java:139-145`) — deterministic, so ADR 0005 applies. Not reproduced:
`Opener.types`' missing name, because nothing calls `getFileFormat` and reproducing it
would mean shipping the defect *and* dead API to hold it; `openRawImage`'s running
offset, because whether it fires is a property of Java's stream chunking; and the
sub-500 px JPEG exemption, because its output is undefined rather than
wrong-but-fixed. **A defect whose output is arbitrary cannot be reproduced, only
imitated** — which is a narrower rule than ADR 0005's and does not weaken it.

**708 tests pass** (597 before), and `tests/test_readers.py` has six tiers that fail
differently: against Fiji's own read of a file Fiji wrote, against the codec table,
against the two divergences the decision rests on, against `PGM_Reader`'s arithmetic
for the branches no real file exercises, against the guards, and against tags Fiji's
own writer never produces. The specimens are committed (261 KB) so all of it runs with
no Fiji.

> **Qualified by [#51](https://github.com/aseeber/PyFiji/issues/51): still no Fiji, but the
> network once.** [#45](https://github.com/aseeber/PyFiji/issues/45) put this reader on
> `File ▸ Open Samples`, and its fixture fetches the 36 sample images — **63.0 MiB** — into
> the build tree once, pinned file-by-file by SHA-256 in
> [`open-samples-digests.tsv`](../wayfinder/open-samples-digests.tsv). No JVM and no install
> are involved either way; what changed is that a cold checkout needs one round trip before
> the sample tests can run.
>
> **This is the arithmetic above, not an exception to it.** The specimens were committed
> because 261 KB against a then-5.8 MiB repository is nothing, and `imagecodecs` was refused
> because 68.1 MB against a ~206 MB install is not. 63.0 MiB is the same rule reaching the
> same answer as the 15.1 MB it already refused: a tenfold repository for bytes that a URL
> and a digest pin just as tightly. Committing them would have contradicted the decision this
> ADR turns on.
>
> Two properties keep the qualification narrow. The bytes arrive through PyFiji's own
> transcription of `Cache Sample Images ` rather than a side-channel downloader, so the fetch
> is load-bearing rather than scaffolding; and a test whose samples are missing **fails by
> name and never skips**, so "runs with no Fiji" cannot quietly decay into "passes having
> measured nothing". The 708 tests in this ADR's own count still need neither.
>
> **[ADR 0015](0015-evidence-for-another-implementation.md) adds one exception, in the
> honest direction.** Nine specimens are now committed at **606.2 KiB** —
> `docs/wayfinder/jdk-specimens/` — because unlike the 36 samples they exist in no other
> form: no URL serves them, no `command-effects.tsv` row records them, and regenerating
> them needs Fiji's bundled JRE. They are the first reader evidence here that needs neither
> Fiji nor the network. **The arithmetic above is unchanged and is what chose the number**:
> the other 160 specimens from the same probe stay in `build/` at 5.58 MiB, which against a
> 7.09 MiB tree is the multiple this ADR refused 63.0 MiB and 15.1 MB for. What separates
> them is not size but what each set is evidence *of* — the nine discriminate every run, the
> 160 discriminated once and their result is already tabulated.

**67 mutations, all caught — and three of them were caught by changing the code.**
Nine of the first sixty-one survived, and unlike [#33](https://github.com/aseeber/PyFiji/issues/33)
most were plain test gaps; but three were not, and the third arrived while writing the
test for the second:

- `white_is_zero` was **dead** — set from photometric and read by nothing, which is
  #33's lesson recurring. `FileOpener.createColorModel` makes it the fallback
  palette's argument, so it now selects `lut.inverting()` and a MINISWHITE TIFF with
  no ColorMap opens inverted, as ij1's does.
- `display_range`'s fallback **scanned the data for every type**, so ij1's deliberate
  exclusion of 8-bit from the open-time autoscale was unobservable — putting GRAY8
  inside the gate or leaving it out gave the same numbers. Fixed as above, and then a
  second mutation caught the fix's own bug: returning 0..255 *before* consulting the
  LUT would have made `Brightness/Contrast` a no-op on every 8-bit image.
- tifffile's **single-page "shaped" layout** — a 3-D array written as one page with
  `{"shape": [...]}` — reached `ArrayPlanes` and produced an error about "4
  dimensions" three calls downstream. Refused by name now, with the reason stated:
  ij1 would read the first plane only and nothing here has measured that.

Two survivors were artifacts of the run rather than of the code, and both are now
`CONTEXT.md`'s twelfth caution: one mutant **hung** instead of failing (a tokenizer
whose comment branch is off returns an empty token without advancing), and one was a
**no-op I wrote myself** — a mutation meant to repair ij1's PBM defect that went on
reading the array it was mutating, so it reproduced the defect it claimed to remove.

**What this does not decide.** Whether `imagecodecs` ships in the packaged artifact,
which belongs to the packaging question along with the Qt prune; the other 17 formats
`Opener` sniffs; writing anything at all; and the three composite modes, which need
something that renders more than one channel.

> **One of the 17 is decided by [#55](https://github.com/aseeber/PyFiji/issues/55): DICOM.**
> `ij1/dicom.py` transcribes `DicomDecoder`'s tag walk and `DICOM.run`'s uncompressed
> single-frame RGB arm, so `Opener.openZip`'s `.dcm` branch opens instead of refusing. The
> seam is the same one this ADR set for TIFF read backwards: there is **no third-party
> decoder** here at all, because ij1's DICOM reader is a hand-rolled byte walk with no
> library equivalent whose output could be compared — so the whole of it is `ij1/`'s, and the
> tag dictionary travels as data (`ij1/dicom_dictionary.txt`, 5126 entries) in the same
> `KEY=VRName` format ij1's own optional `DICOM_Dictionary.txt` override uses.
>
> **The reason the ticket looked expensive was a line count that was 84% table.**
> `DICOM.java` is 6118 lines and `DicomDictionary.dict` is `:990-6115`; the decoder is 978.
> Everything the one row does not reach — greyscale and 32-bit pixels, palettes, multi-frame
> studies, compressed and big-endian transfer syntaxes, the ACR/NEMA fallback, interleaved
> RGB — is refused **by name** with its ij1 lines cited, on this ADR's own rule that a
> transcription with no specimen is a guess wearing a citation.
