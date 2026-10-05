# The six plain-bytes `File ▸ Save As` rows: the line is the output, not the class

[#494](https://github.com/aseeber/PyFiji/issues/494). [#482](https://github.com/aseeber/PyFiji/issues/482)
built `ij.io.SaveDialog` and eighteen labels left that name at once; ten `File ▸ Save As` rows
re-entered the mechanism queue on nine encoder names, one statement past the chooser. This
ticket built the **six whose output is plain bytes** and left the four with a compression codec
in the way.

    label            arg    was                        now
    Raw Data...      raw    ij.io.ImageWriter          runs
    LUT...           lut    ij.io.ImageWriter          runs
    Text Image...    text   ij.io.TextEncoder          runs
    PGM...           pgm    ij.plugin.PNM_Writer       runs
    BMP...           bmp    ij.plugin.BMP_Writer       runs
    FITS...          fits   ij.plugin.FITS_Writer      runs
    ---- and the four that stay, each with a codec between the pixels and the file ----
    Gif...           gif    ij.plugin.GifWriter        a GIF LZW encoder
    Jpeg...          jpeg   ij.plugin.JpegWriter       a JPEG encoder
    PNG...           png    ij.plugin.PNG_Writer       javax.imageio
    ZIP...           zip    FileSaver.saveAsZip's …    java.util.zip

**That last line was measured by [#517](https://github.com/aseeber/PyFiji/issues/517) and is
right about one of the four.** `PNG...`, `Jpeg...` and `Gif...` each branch on the image
having a visible overlay and each then call `ImagePlus.flatten`, and ADR 0014's precondition
gives every specimen one — so three of the four measured cells were taken on an arm that
*paints* before it encodes, and two of them re-filed off their writer's name onto the paint.
([#526](https://github.com/aseeber/PyFiji/issues/526) then built the paint, and those two
re-filed a second time, onto `an ImageIO encoder` — one name for the subsystem both writers
reach one statement later. The branch reading above is unaffected and is what made the
second re-file predictable.)
The reading above was taken from ij1's class names rather than from its branches, which is the
same mistake one line up that `ij.io.ImageWriter` is the standing example of.
[`save-as-writers.md`](save-as-writers.md) is the measurement.

Six labels left the queue, **five** names did — `Raw Data...` and `LUT...` shared
`ij.io.ImageWriter` — so `command_survey`'s queue falls 126 → 120 and its
`MECHANISM_NAMES` 48 → 43. `ij1/writer.py`'s `MENU_ROWS` goes from one row to seven and its
`PATH_ARMS` from ten to four.

**No Fiji was launched and no window was opened.** The reference is
`.venv/Scripts/python.exe tools/plain_writers_survey.py --measure`, which drives
`tools/plain_writers_reference.js` under `jjs -cp ij-1.54p.jar` — ij1 measuring itself with no
instance up, `docs/agents/measuring.md` §3 — and `tools/fiji_locks.py --census` puts that
oracle in the *neither* bucket. The tables are `plain-writers-reference.tsv` (62 cases) and
`plain-writers-env.tsv`; `tests/test_plain_writers.py` reads both back.

## 1. How the reference was taken, and what a case is

One case is **a specimen, a format and three settings** — `Prefs.intelByteOrder`,
`Analyzer.getPrecision()` and the `SCIENTIFIC_NOTATION` bit — driven through the
`String`-taking arm of `FileSaver`, with the whole file recorded as length, md5 **and hex**,
plus what the save did to the image: its title, its `changes` flag and its display range.
Fifteen graded cells a case over 62 cases, and `--compare` reports **681 of 681 agreeing** with
one cell gated.

The hex column is there rather than the digest alone because a digest says only *different*.
Every byte-level finding in §3 below was read off a hex diff.

Eight formats over six menu rows: `raw` and `rawstack` are `saveAsRaw(String)` and
`saveAsRawStack(String)`, which one row forks between (`FileSaver.java:485-488`), and `textcsv`
and `texttxt` are one method at two paths, because the delimiter is decided by the filename
(`FileSaver.java:594`).

Twelve specimens cover the branches each writer forks on: 8-bit plain, inverted-LUT and
palette; 16-bit plain, signed, straight-line-calibrated, display-range-narrowed and carrying a
FITS header in `Info`; 32-bit float with NaN, ±Inf and −0.0 at indices 0..3; RGB; and 8- and
16-bit stacks. The images are 7×5 on purpose: `7*3 % 4` is 1 and `7 % 4` is 3, so BMP's 24-bit
rows pad by 3 bytes and its 8-bit rows by 1 — two different non-zero pads out of one width.

### The mirror, which is read before a single graded cell

`env.spec.<name>`, `env.pixels.<name>`, `env.lut.<name>` and `env.disp.<name>` are four
readings of each specimen the oracle wrote and `plain_writers_survey.build` rebuilds. The
recipes are **mirrored and not shared**, so those four are the assertion that the two sides are
saving the same image; a recipe that drifted would otherwise produce 62 byte differences and no
explanation. `--compare` prints the mirror's diff first and `mirror_check` is asserted
separately in the test file.

`pixels` is big-endian whatever the case writes, so it grades the specimen and never the byte
order under test.

### Three cases are not agreements and all three are ij1 refusing

`lut_rgb` and `fits_rgb` are the two guards that answer before they write, and `rawst_g8_le` is
`saveAsRawStack` handed a single image. None of the three leaves a file, so `size`, `md5` and
`hex` are `<null>` on both sides and what is graded is the **message** — which headless is
`System.out.println` on ij1's side (`IJ.java:816-817`) and `IJ.logs` on PyFiji's.

### The one gated cell, named rather than dropped

`raw_st8_le.message`. `java.lang.ClassCastException`'s own text names the JVM's array type
spellings (`[Ljava.lang.Object;` and `[B`), which no Python exception can carry. Everything
else about that case is compared and agrees: `threw`, the empty file, the `<null>` return and
the three unrecorded image readings. What is gated is the wording of a message, not the
behaviour behind it.

## 2. `ij.io.ImageWriter` was never the gap, and the queue could not say so

`Raw Data...` and `LUT...` sat in the mechanism queue under the name `ij.io.ImageWriter`. That
class has been transcribed whole in this tree since
[#89](https://github.com/aseeber/PyFiji/issues/89). What the two rows actually lacked was a
`FileInfo` assembly (`FileSaver.saveAsRaw:492-525`) and a palette flatten
(`saveAsLut:623-663`) — both statements of `ij.io.FileSaver` itself.

That is [#290](https://github.com/aseeber/PyFiji/issues/290)'s ruling working as intended: a
mechanism is named for what a row **stops at**, and what a reader of the sentence sees in front
of those statements is the encoder. It is also the cost of the ruling. Two labels sat in this
queue for nine tickets under the name of a file with nothing missing in it, and no instrument
here could say so, because the queue grades a sentence's *vocabulary* and never its truth.

[#495](https://github.com/aseeber/PyFiji/issues/495) found two refusal sentences wrong in two
different ways and wrote that *a refusal sentence has two independent ways of being wrong*.
This is a third, and it is the quietest: the sentence names a real class, the class really is
what the row reaches next, and the class is already here. Nothing is false — the sentence is
just no longer about a gap. `port_barrier`'s census counts it as a refusal and cannot tell it
from a live one, which is the same blind spot #495 recorded for `NewPlugin.createTable`.

**The check that would have caught it is cheap and nothing in the tree runs it**: for each
queue entry, ask whether `claim_audit.transcribed_classes` already credits the class named. It
would have answered `ij.io.ImageWriter` on the day #482 wrote it.

`mechanism_reach.NARROW`'s entry for #482 has the reading from the other side, and it was
already half-written: `ij.io.ImageWriter` was named there as *"the exception and the control"*,
the one of the nine with two rows rather than one and the one whose `SITES` node sits inside
its own class. The one that stayed broad is the one whose class PyFiji already held whole.

## 3. Six writers, and what only a byte-for-byte reference finds

### `IJ.d2s`' scientific arm was three characters wrong per sample

`ij1/ij.py`'s `d2s` carried a written divergence since it was transcribed: *"Scientific
notation for `decimal_places < 0` is here as a Python format rather than as ij1's nine
`DecimalFormat`s."* The divergence was in the **exponent**, not the rounding.
`sf[3]` is `new DecimalFormat("0.000E0", dfs)` (`IJ.java:1016`), and `E0` is a
one-digit-minimum **unsigned** exponent field: ij1 writes `5.000E-1` and `1.000E0` where
`f"{n:.3E}"` writes `5.000E-01` and `1.000E+00`.

Nothing had put that arm in a file. `FileSaver.saveAsText:588-592` negates the precision when
`Analyzer`'s `SCIENTIFIC_NOTATION` bit is set and `TextEncoder:43` hands every pixel to `d2s`,
so `txtcsv_g32_sci` is the case that put it in one — and the whole file was wrong by three
characters per sample. `:1008-1009`'s clamp to nine came with the fix; the old arm had no place
for it.

### `PGM...` on a 16-bit image widens its display range

`PNM_Writer.save16BitImage:92` is `ip.resetMinAndMax()` on `img.getProcessor()` itself, not on
a copy — the 16-bit arm is the one that never replaced `ip`. So saving a 16-bit image whose
display range had been narrowed **widens it back to the data range**, and the file's `maxval`
is the data maximum rather than the displayed one. `pgm_g16disp` is set to `1000..2000` before
the save and reads `0.0..61200.0` after it, with `61200` in the header. This is the only one of
the six rows that changes the image it saved.

`max<256 → 256` (`:94`) is a floor and not a clamp: a 16-bit image whose samples are all under
256 still writes `maxval` 256, so the file is two bytes a sample and says so.

### FITS pads two blocks with two different characters

`createHeader:346-348` fills its `char[fillerSize]` with `' '` in a loop. `run:87`'s
`new char[fillerLength]` is **not** filled, so it is Java's default `\u0000` and the file ends
in NUL bytes. Both are 2880-byte-block padding and they are padded with different characters —
the header to the FITS standard's blank and the data to whatever `new` left behind. And
`fillerLength = 2880 - ((numBytes*w*h) % 2880)` (`:76`) is never zero, so a data segment that is
already a whole number of blocks gets a whole extra block of NULs.

### BMP writes its rows bottom-up through two streams, and the order is load-bearing

`saveBitmap:84-90` opens a `FileOutputStream` **and** a `BufferedOutputStream` over it;
`save:100-107` then writes the two headers to the *unbuffered* one and the palette and pixels to
the *buffered* one. That works only because the unbuffered writes all happen first. Transcribed
as a single ordered stream, with that observation as the reason it is safe to.

The pad is computed twice, identically, at `:136-140` and `:158-162`, both carrying ij1's own
`// <==== Bug correction` comment: `4 - (n % 4)` is 4 when `n` is a multiple of 4 and the
correction turns that back into 0. `biSizeImage` is left at 0 and nothing sets it.

### `Text Image...` and `LUT...` leave `imp.changes` true

Four of the six call `updateImp`, which sets `imp.changes = false` (`FileSaver.java:677`).
`saveAsText` and `saveAsLut` do not — they have no `updateImp` call at all. So two rows of one
submenu save an image and leave it saying it is unsaved. Measured over all 62 cases' `changes`
column.

### `saveAsRaw` handed a stack throws, and the file it leaves is empty

`saveAsRaw:493` pins `fi.nImages = 1` as its **first** statement, and `ImageWriter.write`'s
single-image arms cast (`ImageWriter.java:287`'s `(byte[])fi.pixels` and its three siblings at
`:296`, `:307`, `:315`). There is no guard for that direction — `:275` tests only the *stack*
case — so a caller who hands `saveAsRaw(path)` a stack reaches the cast and gets
`ClassCastException`, which `FileSaver` does not catch (`:512` catches `IOException`). The file
is created and left empty. That is `raw_st8_le`, and it is unreachable through the menu row,
which forks at `:485-488`.

**RGB48 is the arm with no `nImages` test at all.** `:299` is
`writeRGB48Image(out, (Object[])fi.pixels)` unconditionally, so a *single* RGB48 image is
always a list there. A first draft of the guard sat beside `:275-276` and refused a file ij1
writes; `tiff_writer_survey`'s `rgb48` case found it. The cast is per-arm in ij1's switch and
the guard has to be too.

### A 24-bit raw dump is three bytes a pixel and ignores the byte-order preference

`Prefs.intelByteOrder` is driven both ways over seven matched pairs and moves the file in
four: `raw` on `g16`, `g16sig` and `g32`, and `rawstack` on `st16`. `g8` and `st8` have no
ends to swap. **`rgb` is the one worth stating**, because it is not four bytes with its ends
left alone: `ImageWriter.writeRGBImage` builds three bytes a pixel — red, green, blue — so a
24-bit raw file is 3/4 the size an `int[]` dump would give and the preference never reaches
it at all. 7×5 writes 105 bytes.

`PGM...`'s 16-bit arm ignores the preference for a different reason: it writes through a
`DataOutputStream`, which is big-endian by contract and has no opinion to ignore. It is the
one of the six that could have read the preference and does not.

### Three copies of `getPixelValue` became one

`TextEncoder` needed the four `getPixelValue` overrides over a whole plane, which
`ij1/xy_coordinates.py` and `ij1/line_graph_analyzer.py` each already spelled out. They are now
`image_processor.pixel_values` and both callers delegate to it. `xy_coordinates.pixel_values`
keeps its name because it is the seam `tests/test_xy_coordinates.py`'s mutation fixture rebinds.
`maximum_finder._pixel_values` stays its own: it omits the `cTable` arm.

## 4. Three named divergences, and each is a refusal to reproduce a swallow

These are written rather than transcribed, and all three have the same shape — ij1 loses
information on a failure and PyFiji does not.

1. **`PNM_Writer:86`'s `IJ.handleException`.** ij1 catches `IOException` around the whole
   write, prints a stack trace to the Log window and returns silently; `saveAsPgm` returns
   `true` regardless (`FileSaver.java:432`), so the row reports success on a full disk.
   Python's `OSError` propagates instead. `BMP_Writer` and `FITS_Writer` are the same shape and
   the same ruling.
2. **`saveAsRaw`'s signed-16-bit shift.** ij1 shifts the image's own `short[]` down by 32768
   (`:504-505`) and shifts it back at `:520-521`, **below** the `catch` that returns false — so
   an `IOException` on a signed raw save leaves the open image's pixels 32768 lower than they
   were. PyFiji shifts a copy on the way to the stream: the bytes are ij1's and the bug is not.
   Reproducing it would mean corrupting a user's image on a full disk.
3. **`TextEncoder`'s calibration table.** `:26-29` installs `cal.getCTable()` on the processor
   the image is still holding, so a calibrated `Text Image...` leaves it installed afterwards.
   PyFiji builds a new `Plane` with `c_table` replaced. No later reader can tell — the table ij1
   installs is the one `ImagePlus.getProcessor` would have installed anyway
   (`ImagePlus.java:1988-1991`) — and reproducing it would mean a writer that mutates its
   argument.

One more is transcribed rather than named: `ResultsTable.clone`-style aliasing has no analogue
here, but `saveAsLut`'s second guard (`mapSize<256`, `:630-633`) has **no caller in this tree**.
Nothing here produces a sub-256 map through a menu; `ij.plugin.LutLoader` can, and
`ij1/lut_viewer.py`'s docstring names the same gap from the other side. It is transcribed
because the door is public.

## 5. What this leaves behind

* **The four that stay** each have a codec whose exact output bytes are a separate question:
  `javax.imageio` for PNG, a GIF LZW encoder, a JPEG encoder, `java.util.zip` for ZIP. The line
  #494 drew is a property of the **output**, not of the class, and a ticket taking any of those
  four is taking a codec-fidelity question and not a transcription.
* **`FileSaver.saveAsZip` is the closest of the four**, because its TIFF half is already built:
  what is missing is the `ZipOutputStream` wrap and one entry name.
* **`mechanism_reach.SEALED_KEEPS` moved to `File ▸ Close All` / `ij.gui.ImageWindow.close`.**
  The `File ▸ Save As` submenu supplied that pin twice and has no third candidate: the property
  it needs is a `SITES` node inside its own class, and the four names that are left are all
  reached by string, so their nodes are dispatcher substitutes and a sealed walk cannot lose a
  witness that ends at one. `--check` raised `KeyError` rather than reporting a finding when the
  old pair's mechanism retired, which is the loudest way that pin has ever worked.

  `File ▸ Close` was tried first and is the reading worth keeping. Its witness is five hops
  rather than four, through `Commands.closeImage`, and sealing `ImagePlus.close` does **not**
  delete it — the walk finds a sixteen-hop route out of `closeImage` through `Recorder.record`
  into the macro interpreter and back out at `Functions.close`. So on that row the defect
  *replaces* the witness instead of removing it; the clause still fires, on its other branch,
  but a fixture proving it has to seal two methods and by doing so moves the discrimination
  reading it must not touch. A pin wants the row where the fault has one consequence.
