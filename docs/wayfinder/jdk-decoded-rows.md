# The sixteen rows with no ij1 arithmetic to transcribe

Asset for [Open Samples' sixteen JDK-decoded rows, through one shim rather than three
decoders](https://github.com/aseeber/PyFiji/issues/57). All sixteen open, and each one's
whole observable matches both of Fiji's recorded cells. `File ▸ Open Samples` is now **34
rows open and 2 refusing**, and neither survivor waits on a reader.

The measurement this build rests on is [#53](https://github.com/aseeber/PyFiji/issues/53)'s
([`jdk-image-decoders.md`](jdk-image-decoders.md)) and the convention it follows is
[ADR 0015](../adr/0015-evidence-for-another-implementation.md)'s. What is new here is the
build, the packaging decision, and **five premises that turned out to be wrong** — three of
them in this repository's own documents rather than in the ticket.

```bash
./.venv/Scripts/python.exe -m pytest tests/test_jdk_decoded_rows.py tests/test_jdk_decoders.py
./.venv/Scripts/python.exe tools/jdk_decoders.py --digests    # no JVM, no Fiji
./.venv/Scripts/python.exe tools/command_survey.py --check
```

**No Fiji was launched for this ticket.** Every number below comes from the committed
tables, from the fetched sample cache, or from a package installed into a scratch tree.

## 1. The packaging decision, and the alternative that turned out to be real

The ticket made this the first act, and rightly: it is the only part not already measured.

ADR 0012 shipped `tifffile` and **explicitly declined Pillow** at a marginal cost of 15.1 MB,
naming the alternative as *"a hand-written PNG reader over stdlib `zlib`, plus a smaller JPEG
binding for the eleven, if one exists that binds libjpeg-turbo without Pillow's 15.1 MB"*.

**One exists, and it was measured rather than read about.** #53 recorded *"there is no `pip`
here"*, and that premise had expired — `uv` is on this machine. So the candidate was
installed into a scratch tree, outside `.venv`, and run against the eleven rows:

| | installed | covers | new decoder code |
| --- | --- | --- | --- |
| **Pillow 12.3.0** | **15,393,549 B** (14.68 MiB) | all 16 rows, all 9 specimens | none |
| `simplejpeg` 1.9.0 | 871,746 B (0.83 MiB) | **11 rows, exact** | PNG and GIF, by hand |

`simplejpeg` statically links libjpeg-turbo — verified from the binary's import table, which
names only the CRT and `python310.dll` — so 0.83 MiB is the whole shippable cost, and
`decode_jpeg(..., colorspace="GRAY")` reproduces every one of the eleven `img.px` digests.
A pleasant corroboration fell out: on the three grey `Nf3` rows the `GRAY` and `RGB` decodes
give the **same** digest, which is a stronger statement than *"`r == g == b`"* — it says
Cb and Cr are exactly 128, from a third implementation.

**Pillow ships anyway, and the reasons are in ADR 0012's Consequences.** In one line each:
a hand-written decoder has **no version to name**, which is the thing ADR 0015 says scopes
this kind of claim, and the PNG claim already rests on **one** real row; where fidelity is
actually hard the two candidates are *identical*, both being libjpeg-turbo, so the whole
13.85 MiB saving sits on the two lossless formats where writing a decoder is pure cost; and
this is ADR 0012's arithmetic applied rather than overturned — it refused Pillow for a format
that needed **nothing**, and these sixteen rows need something.

**The uncomfortable number, because it should not be buried: 69.9% of Pillow is unreachable
from here.** `_avif.pyd` is 7.53 MiB, `_imagingft` (FreeType) 2.07, `_webp` 0.40,
`_imagingcms` 0.26 — 10.26 MiB of the 14.68 for AVIF, WebP, text rendering and colour
management. The extension that decodes these rows is `_imaging.pyd`, **2.51 MiB**. So the
capability costs ~2.5 MiB and the packaging costs 12.2, and that belongs to the packaging
question beside the Qt prune rather than to a reader's.

**And the denominator was not re-measured, deliberately.** The venv this ran in is a
development tree carrying `wx`, `dearpygui` and the full `PySide6` metapackage — 762.8 MiB —
which is not what a user installs. Quoting it as *"the install"* would be `CONTEXT.md`'s
twenty-first caution, so ADR 0012's ~206 MB is used as recorded.

## 2. One shim, one seam, and the half of the dispatch a source reading drops

`Image.open` is the decode; everything else is the *representation* the JDK's AWT layer puts
around it, and that is decided by the **route** rather than the format. Two modules:

- **`src/pyfiji/ij1/awt_image.py`** — not a transcription. It stands in for
  `java.awt.Image` plus `java.awt.image.ColorModel`, with two entry points named after the
  JDK methods they replace: `create_image` (`Toolkit.createImage`, 15 rows) and `read`
  (`ImageIO.read`, 1 row). Pillow is imported in this module and nowhere else in `src/`.
- **`ImagePlus.from_awt_image`** — the transcription of `ImagePlus.setImage(Image)`
  (`:622-672`), and the **one seam both routes go through**.

**`setImage` has a `BufferedImage` prelude that §4 of the findings doc does not cite**, and
it is load-bearing:

```java
if (image instanceof BufferedImage) {                              // :623
    if (nBands>1 && !rgb) { ...one stack slice per band... }        // :632-638
    if (bi.getType()==TYPE_USHORT_GRAY) { new ShortProcessor(bi); } // :639-641
    else if (bi.getType()==TYPE_BYTE_GRAY) { new ByteProcessor(bi); }
}
LookUpTable lut = new LookUpTable(image);                          // :657
int type = lut.getMapSize()>0 ? GRAY8 : COLOR_RGB;                 // :659
```

`Toolkit.createImage` returns a `sun.awt.image.ToolkitImage`, which is **not** a
`BufferedImage` — so for fifteen of the sixteen rows the `instanceof` fails and the
`LookUpTable` block is the whole dispatch, exactly as the findings doc says. `ImageIO.read`
returns one, so the prelude runs, and **that is the only reason a 16-bit PNG keeps its
second byte**. Both of the prelude's constructors take the raster's own `DataBuffer` with no
`PixelGrabber` in the path and pass `cm = null` (`ShortProcessor.java:36-45`,
`ByteProcessor.java:73-82`), which is why `p-gry8` and `p-gry16` both record
`img.lut=256:f3a25aa9` while carrying **no palette at all**.

`bi_type` on `AwtImage` carries the difference — `None` for a Toolkit image — so the
distinction is a value rather than a comment.

### 2.1 One grey ramp, three ways of arriving at it

`256:f3a25aa9` is reached by a **real** 256-entry ramp `Toolkit` built for a `Nf1` JPEG, by
Pillow **dropping** a GIF's ramp palette (mode `L`), and by ij1 **synthesising** one for a
processor that has no colour model. A comparator that checked only the digest could not say
which case it was looking at, which is why `awt_image.grey_ramp_palette` exists and why the
three are asserted separately.

`Boats` and `Gel` are the specimens that made this a build problem rather than a note:
they pass `--digests` and would have recorded `img.lut=none`.

## 3. Five wrong premises

**1. The ticket's arithmetic was stale in both terms.** It says *"rows that open goes from 11
to 27, and rows refusing by decoder from 25 to 9"*. #52, #54 and #55 moved seven rows across
first, so the real move is **18 → 34 and 18 → 2**. Written down here as the last time a
document should carry it: the count is `len(OPEN_SAMPLES_BUILT)`.

**2. Two `image_window` docstrings said a branch could not fire, and four rows fire it.**
`cascade_base`'s said the `:190-194` clamp *"cannot fire for any measured row: the widest
sample is 121 px"*, and `next_location`'s said of `:179`'s cascade reset *"no measured row
reaches this"*. Both were true of #49's eleven and false of #57's sixteen:

| row | width | `img.win` x | which step |
| --- | --- | --- | --- |
| `Centipede Mivart (43KB)` | 1508 | 1042 | `2560 - 1508 - 10` |
| `Embryos` | 1600 | 950 | `2560 - 1600 - 10` |
| `Tree Rings` | 1796 | 754 | `2560 - 1796 - 10` |
| `Particles` | 2000 | 550 | `2560 - 2000 - 10` |
| `Nile Bend` | 4200 | **5** | overshot, so `maxWindow.x + 5` |

`Nile Bend` is the only row that reaches the clamp's *second* step, and it is also why the
order matters: the fitting loop reads the **clamped** base, so it settles at 0.25 against
`xbase = 5` and would have gone one rung further against the unclamped 1552. This became
`CONTEXT.md`'s **thirty-third caution**: an inertness claim is a statement about today's
inputs and nothing tests it.

The fix is structural rather than a comment — `cascade_base` takes the image width and
`next_location` takes the main window's bounds instead of a precomputed base, which is where
ij1 computes it (`:186-205`, inside the reset block).

**3. `convertGrayJpegTo8Bits`'s preference is not merely false on this JVM — it can never be
true.** `Prefs.openGrayscaleJpegsAsRGB` is declared at `Prefs.java:199` and has exactly
three appearances in 1.54p: the declaration, its one reader (`Opener.java:788`), and one
writer — `Functions.java:4794`, the `setOption` **macro** function. There is no key, no bit
constant, and nothing commented out either, which is what separates it from
`calibrateConversions`. So `false` is a property of the application rather than a
measurement of one install, and `prefs.OPEN_GRAYSCALE_JPEGS_AS_RGB` records that.

**4. `Lut` insisted on exactly 256 entries, which is stricter than ij1.** `LUT.java:19-22`'s
second constructor documents *"'size' must be less than or equal to 256"*, and
`ImageProcessor.cm` is a plain `IndexColorModel` of whatever size the palette holds.
Unobservable until a row carried a short one: `centipede-mivart.png` is 2-entry indexed and
Fiji records `img.lut=2:47e37c66`. `command_survey.lut_string` already read `len(palette)`.

**5. `AwtImage.n_bands` returned 3 for any three-dimensional array**, and `p-argb` is
`TYPE_4BYTE_ABGR` with **4**. Caught by asserting the mapping against the `io.bands` column
rather than against the shim's own idea of it — the column had it right all along.

## 4. What was refused by name, and why each is not a shortcut

Four shapes the JDK reads and no specimen here measures. None touches a menu row.

- **A CMYK or Adobe-APP14 JPEG** (`Nf` neither 1 nor 3). ij1 expects to fail too — its own
  message says *"ImageJ cannot open CMYK JPEGs"* (`Opener.java:705`).
- **An interlaced PNG.** All seven PNG specimens are `interlace=0`, and `PNGImageReader`'s
  Adam7 path is the largest untouched corner of a claim that rests on one real row.
- **A PNG colour-type/bit-depth pair outside the measured seven.** The mapping to a
  `BufferedImage` type is *measured*, entry by entry, against the specimens' `io.type`.
- **A GIF whose global colour table is shorter than 256.** All six GIF specimens carry a full
  table and record `tk.map=256`, so whether `GifImageDecoder` pads or builds short is
  unmeasured. Padding with zeros is the obvious guess and it would reach `img.lut`, which is
  a digest over the whole table.

And **one that is a routing refusal rather than a coverage one.** `getFileType`'s `case GIF`
reaches `ij.plugin.GIF_Reader` (`Opener.java:355-356`), which nothing here transcribes;
`openCachedImage` avoids that reader **by name, for a cached sample only** (`:536-537`, on
ij1's comment that it *"does not correctly handle inverting LUTs"*). So `Blobs` opens through
`File ▸ Open Samples` and the same bytes refuse through an import. That asymmetry is ij1's,
reproduced — and `Blobs` and `Particles` both record `img.lut=256:6791bece`, the inverting
LUT the comment names, while `Boats` and `Gel` carry the plain ramp. The two pairs are their
own control for taking the branch at all.

`GIF_Reader.java`'s 741 lines were not read. **And #56 narrowed the asymmetry rather than
widening it**: `openURL`'s cold `.gif` arm also avoids the reader
(`Toolkit.createImage(URL)`, `:460-461`), so a GIF by **URL** opens too and only
`File ▸ Open...` still refuses. Three doors, one reader, two ways past it —
[`import-url.md`](import-url.md) §1.

## 5. The evidence, and what it adds to `--digests`

`--digests` compares Pillow's decode against ij1's stored **array**. That is a claim about
pixels, and a row's cell holds twenty other keys the route, the white composite, the palette
and the `FileInfo` decide. So:

- **`tests/test_jdk_decoded_rows.py`** — 32 whole cells, both specimens, in the reference's
  own key order, plus the three-way `Nf1`/`Nf3`-grey/`Nf3`-colour split, the nine rows that
  carry **no** `img.lut` key, `Ctrl+Shift+B`, and the two conjuncts below.
- **`tests/test_jdk_decoders.py` §6** — the nine specimens through PyFiji's *own* seam, not
  through `jd.compare_row`. Two separate programs over one fixture: `compare_row` knows the
  answer and picks a target column, `awt_image` is handed a file. The transparency asymmetry
  is asserted against its **opaque controls**, because "these two differ" is also true of two
  unrelated files.

**19 of 19 mutations caught, and two survived the first round.** Both were the sixteenth
caution's shape — a guard every specimen satisfies for a second reason:

- **`convertGrayJpegTo8Bits`'s `getBitDepth()==24`** is redundant at PyFiji's one call site,
  because `open_jpeg_or_gif` only calls it when the type is already `COLOR_RGB`. It is *not*
  redundant in ij1, where the method is `public static` with a second caller.
- **`ColorProcessor.isGrayscale` compares `r==g` *and* `r==b`**, and all three collapsed rows
  have all three equal — so deleting either comparison passed on every real file.

Both now have a direct test on a synthetic input, which is the caution's own remedy.

## 6. What this does not decide

- **The 4:4:0 divergence**, which is [#59](https://github.com/aseeber/PyFiji/issues/59)'s and
  is **unaffected** by the packaging decision: both candidates are libjpeg-turbo, so either
  choice inherits the same 45–94 in a channel on 24–99% of a 4:4:0 file's pixels. None of the
  sixteen rows is 4:4:0.
  > **Resolved, and the "either choice inherits it" is where this was wrong.** The two
  > candidates inherit the same *default*, not the same *options*: only `simplejpeg` exposes
  > `do_fancy_upsampling`, which turns out to be the entire divergence. #59 ships it beside
  > Pillow for 4:4:0 files alone and the gap is now **zero** —
  > [ADR 0016](../adr/0016-jpeg-chroma-upsampling.md). None of the sixteen rows is 4:4:0
  > either way, and a test asserts that from their SOF markers so the day one becomes 4:4:0 it
  > is that assertion which fails rather than a digest.
- **The two rows that were still refusing.** `HeLa Cells (48-bit RGB)` and `Image with
  Overlay` waited on `TextRoi.updateBounds` re-measuring through `g.getFontMetrics`
  ([#60](https://github.com/aseeber/PyFiji/issues/60)) — an AWT surface, not a reader.
  #60 measured it and both rows are built; `executer.OPEN_SAMPLES_GAPS` is the live answer
  and is empty, which this sentence deliberately does not restate.
  (Corrected at [#124](https://github.com/aseeber/PyFiji/issues/124), which found it
  mechanically: `ij1/text_roi.py` transcribes `update_bounds` and no live table names it.)
- **`File ▸ Import ▸ URL...`** ([#56](https://github.com/aseeber/PyFiji/issues/56)), which
  this unblocks: `URLOpener`'s empty-argument arm is a dialog and five extension arms, two of
  which launch a browser.
- **Whether the packaged artifact prunes Pillow's unreachable extension modules**, which is
  the packaging question's, now carrying a 13.4 MiB term it did not have.
- **`imagecodecs`.** Still unmeasured — but *measurable* now that `uv` is known to be here,
  which is a different statement from #53's *"no `pip`"* and the one to correct if #59 wants
  it.
  > **#59 wanted it, and measured it: no libjpeg-6b-compatible path.**
  > `jpeg8_decode(data, tables, colorspace, outcolorspace, shape, out)` takes no upsampling
  > and no IDCT parameter (2025.3.30, libjpeg-turbo 3.1.0). The line above was right that the
  > statement needed correcting and right about why — so the correction is a measurement and
  > not another reading.
