# The compressed writers, and the question that turned out to be three questions

[#517](https://github.com/aseeber/PyFiji/issues/517) was raised to settle one thing before
building anything: **can the bytes ij1 writes be matched?** Five labels were behind it —
`File ▸ Save` and the four of `File ▸ Save As` that [#494](
https://github.com/aseeber/PyFiji/issues/494) had left — and the ticket's own framing was
that each of the four had *a compression codec between the pixels and the file*: `javax.imageio`
for PNG, a GIF LZW encoder, a JPEG encoder and `java.util.zip`.

That framing was a reading of ij1's class names. Read instead at the **branch** each row
actually takes, three of the four are not about a codec at all, and the one that is turns out
to be mostly already here.

| label | what the cell was taken on | what it waits on now |
|---|---|---|
| `Save` | `IJ.saveAs`'s first arm, into the TIFF encoder | **runs** |
| `PNG...` | `PNG_Writer.java:59-60`, the overlay branch | **runs** (#572) |
| `Jpeg...` | `JpegWriter.java:49` and `:59`, the same test | `an ImageIO encoder` (#526) |
| `Gif...` | `GifWriter.java:80-89`, the animated arm | `ij.plugin.GifWriter` |
| `ZIP...` | `FileSaver.java:295-337`, no branch at all | **runs** (#546) |

---

## 1. The oracle came first, and it was not where the ticket said to look

The ticket said to *measure before building*, and to take a `jjs` reference where a cell was
too coarse. No reference was needed and none was taken: **every cell in this family already
carries the bytes.** `command_effects.js`'s `filesStr` (`:1247-1259`) records each file in the
working directory as `name:length:digest`, where the digest is `dfile` (`:695-705`) — a
SHA-256 truncated to four bytes by `hex8` (`:670-677`). A row that writes a file is graded on
that file byte for byte, by a value that has been committed since 2026-07-28.

What was missing was the other end. **The sweep's own working directory was staged by
`tifffile`**, not by PyFiji's `TiffEncoder`, and `command_survey._write_specimen`'s docstring
said so in as many words:

> `FileSaver.saveAsTiffStack` is what Fiji used, and PyFiji has no writer — ADR 0012 bought a
> reader. […] The bytes on disk are not Fiji's; the pixels, the labels and the dimensions that
> come back out are, and the digests are what proves it.

[#89](https://github.com/aseeber/PyFiji/issues/89) built the TIFF arm and #494 built six
beside it. By the time this ticket arrived the first clause had been false for a long while,
and nothing had re-asked it — **a docstring is not an oracle**, which is the fourth time this
repo has paid for that and the first time the cost was a whole column of the reference.

The cost was exact and is worth stating as a number. Fiji's `o.tif` is **224 big-endian
bytes**; `tifffile` wrote **400 little-endian** ones. Fiji's specimen A is **72,223** bytes;
`tifffile` wrote **72,832**. So no row's `files=` key could be graded, whatever the port's
encoder did — the comparison would have been against a third party's file. `files` is not in
`command_survey.PRODUCED`, so no whole-cell comparison ever asked, and the absence was silent
in exactly the way `CONTEXT.md`'s twenty-ninth caution describes.

Staging both files through `ij1/file_saver.py` instead:

```
o.tif    224  ff14f723      Fiji's own, byte for byte
s.tif  72223  249b9eb4      specimen A
s.tif 199075  2a05a415      specimen B
```

All three are the reference's own pre-state values. **PyFiji's `TiffEncoder` and ij1's agree
on every byte of all three files**, and that — not anything about PNG or JPEG — is what made
the rest of the ticket possible.

---

## 2. `File ▸ Save` runs, and it is the first row graded on a `files=` key

`FileSaver.save` (`FileSaver.java:42-69`) resaves in place when four things hold: the title
still equals the original `FileInfo`'s file name, the format is TIFF, the directory is
non-empty and the URL is not. The harness opened the specimen from `s.tif` and left it called
`s.tif`, so all four hold, and `:62`'s `getStackSize()>1` is true on both committed specimens
— which sends the row to `IJ.saveAs(imp, "tif", path)` at `:63`.

Driven through `executer.run("Save")`, PyFiji reproduces `command-effects.tsv:69` whole:

```
a   s.tif  72223:249b9eb4 > 72503:a62a4922     img.chg=1>0
b   s.tif 199075:2a05a415 > 199355:c20f095f    img.chg=1>0
```

The +280 bytes on both specimens are the selection and the overlay: `saveAsTiffStack` sets
`fi.roi` from `RoiEncoder.saveAsByteArray` and `fi.overlay` from `getOverlay`, and the ADR
0014 precondition gives both specimens the same `roi=32,32,16,16` and `ovl=1:4,4,8,8`. The
same two structures, the same size, on an 8-bit and a 16-bit stack.

**The dispatcher was built whole rather than down to the arm the row takes**, and the reason
is that the refusal sentence had already argued for it: *"a transcription of the one arm this
row takes would be naming a dispatcher after a single outcome."* All sixteen arms are in
`ij1/ij.py`, the thirteen that re-enter the command table included, which is why
`executer.run_with_options` exists — `IJ.run(ImagePlus, String, String)` (`IJ.java:410-420`)
over `IJ.run(String, String)` (`:310-331`). As far as this table's history goes, **that clause
is the only one written as a warning and then honoured by the ticket that retired the entry.**

Three statements were transcribed and found to be provably inert here, each with a grep behind
the claim rather than an argument:

* **`Roi.endPaste`** (`:1770-1777`) — its guard is `Roi.clipboard`, which this port has no
  `Edit ▸ Paste` to set, and its remaining statement writes `activeOverlayRoi`, a private
  field whose name occurs **exactly twice in all of 1.54p**: its declaration and that write.
  A field nothing reads cannot be an absence.
* **`testAbort`** (`IJ.java:329`) — `IJ.abort` (`:2477-2480`) throws only when
  `(ij!=null || Interpreter.isBatchMode()) && macroInterpreter==null`, and PyFiji has neither
  an `ImageJ` instance nor an interpreter, so both disjuncts are false.
* **`convert`** (`:322`) — a thirty-entry rename table. The thirteen labels the dispatcher
  composes are **disjoint from its keys and from its values**, so the missing statement cannot
  change any of them. The near miss is instructive: the table maps `"Measurements..."` to
  `"Results... "` *with a trailing space*, and the dispatcher composes `"Results..."` without
  one. A comparison done by eye would have called them the same label.

---

## 3. Three of the four refusals were never about a codec

Every arm of all three writers paints before it encodes, when the image has a visible overlay:

```
PNG_Writer.java:59      else if (imp.getOverlay()!=null && !imp.getHideOverlay() && !imp.tempOverlay())
PNG_Writer.java:60          ImageIO.write(imp.flatten().getBufferedImage(), "png", new File(path));

JpegWriter.java:49      boolean overlay = imp.getOverlay()!=null && !imp.getHideOverlay();
JpegWriter.java:59          img = imp.flatten().getImage();

GifWriter.java:47-48    if (overlay!=null) imp = imp.flatten();      // the one-slice arm
GifWriter.java:89           tmp = tmp.flatten();                     // once per slice, animated
```

ADR 0014's precondition gives every specimen `ovl=1:4,4,8,8`. So **all three measured cells
were taken on a flattening arm**, and `ImagePlus.flatten` (`ImagePlus.java:3211-3243`) is not
a codec: it constructs an `ImageCanvas`, calls `ic2.paint(g)` into a `Graphics2D` over a
`TYPE_INT_ARGB` `BufferedImage`, and returns the result as a `ColorProcessor`. The bytes under
those cells are a *paint* before they are an encoding.

`PNG...` and `Jpeg...` therefore re-file onto `ImagePlus.flatten`, which the vocabulary
already held with two labels of its own. That makes them **the first two names this table has
retired by re-filing** rather than by a landing or a refutation, and the queue's four against
that one name is now the whole of what `Image ▸ Overlay ▸ Flatten` landing would turn green.

> **CORRECTION ([#526](https://github.com/aseeber/PyFiji/issues/526)): the last clause was
> wrong by three rows, and the paragraph above it was right.** #526 built `ImagePlus.flatten`
> and **one** of the four labels turned green — `Flatten` itself. `Calibration Bar...` stops
> *inside* the built method at its `TextRoi` labels; `PNG...` and `Jpeg...` stop one statement
> past it, at `PNG_Writer.java:60` and `JpegWriter.java:62-76`, which are the same
> `javax.imageio` subsystem and are now one mechanism name, `an ImageIO encoder`. So the two
> writer classes this ticket retired were not wrong about *what* these rows need — only about
> the order, and they come back as one name rather than two. What #517 got exactly right is
> the reading this correction leaves standing: the bytes under those cells really are a paint
> before they are an encoding, and the paint really was in front.

`Gif...` keeps a writer's name, and the ticket body that raised #517 had the reason backwards.
It said *a single image goes through `ImageIO.write`; only the animated encoder is ij1's own
LZW*. True — and both committed specimens are stacks, so `GifWriter.java:45-46`'s
`nSlices==1` is **false** and the row takes the arm ij1 wrote itself: `AnimatedGifEncoder2`
(1,900 lines of the same file) with `ImageConverter.convertRGBtoIndexedColor(256)`'s median
cut in front of it. `javax.imageio` is on the arm this row does not take.

---

## 4. `ZIP...`: the length is Fiji's and the digest is a clock

`FileSaver.saveAsZip` (`:295-337`) is the one of the four with no branch and no paint. It sets
the same seven `FileInfo` fields `saveAsTiffStack` sets and runs the **same** `TiffEncoder`,
over a `ZipOutputStream` instead of a `FileOutputStream`. Since §1 established that PyFiji's
encoder is byte-exact, the entry's content is already here — and what is left is the container.

Measured, with Python's `zlib` at `Z_DEFAULT_COMPRESSION` and `java.util.zip`'s own framing
for one DEFLATED entry of unknown size (a 30-byte local header plus the name, a 16-byte data
descriptor, a 46-byte central record plus the name, a 22-byte end record — 124 bytes with a
five-character name):

| specimen | entry | deflated | + framing | cell |
|---|---|---|---|---|
| a | 72,503 | 2,206 | **2,330** | 2,330 |
| b | 199,355 | 9,645 | **9,769** | 9,769 |

Both lengths, to the byte, from two independent inputs. Java's `Deflater` is zlib, so the
agreement is expected rather than lucky; what it establishes is that the compression level and
the framing are right, which is the only part of the archive a transcription has to choose.

**The committed digest is not reproduced, and it is not a property of the image.** `:323` is
`zos.putNextEntry(new ZipEntry(name))` and nothing calls `setTime`, so `putNextEntry` stamps
the entry from `System.currentTimeMillis()` and the DOS date and time land in both the local
header and the central record. A second run of `ZIP...` on an unchanged specimen, seconds
later, writes different bytes.

A search over every two-second slot of 75 days against twelve spellings of the surrounding
fields — 59 million candidates — reproduced neither specimen's digest, so **at least one byte
beyond the clock is still unaccounted for** and the row is *not* claimed to be one timestamp
away. The row keeps refusing. What the two readings settle is what its cell can grade: the
length, yes; the digest, by nobody, including ij1.

This is [`command-effects.md`](command-effects.md)'s third-gap section with the clock in place
of the desktop — *two full cells, from two different computations, because something outside
the JVM decided them* — and it is the second row in the reference known to be of that shape.

> **CORRECTION ([#546](https://github.com/aseeber/PyFiji/issues/546)): the unaccounted byte
> was the general-purpose flag, both digests reproduce, and the row runs.** Every sentence
> above is true and the expensive one is the last: *the row keeps refusing*. The missing byte
> is in the first thirty of any archive — the JDK writes flag `0x808`, where bit 11 (`EFS`,
> *the name is UTF-8*) is set on every name whether it needs it or not, and a container built
> at `0x008` has this section's right length and a different digest. With the flag right,
> `adaacb03` and `60ed1a41` each have **exactly one** preimage in all of 2026, fifteen minutes
> apart on 20 August. What this section could not do is what nothing derived from a
> specification can: say which byte it had wrong. §6 is the measurement that could.

---

## 5. What moved

* Queue **91 → 90**; `Save` runs.
* `MECHANISM_NAMES` **42 → 39**, and `mechanism_reach.SITES` with it: `IJ.saveAs` retired by
  landing, `ij.plugin.JpegWriter` and `ij.plugin.PNG_Writer` retired by re-filing. Three out,
  none in — the first purely negative movement that pin has had.
* `NARROW` **10 → 8**, its fourth way of losing a member. Both departures kept the property the
  tuple records: `IJ.runPlugIn("ij.plugin.PNG_Writer"` still has exactly one call site in the
  tree. Every way this tuple has lost a member has had nothing to do with how many callers the
  member has.
* `mechanism-reach.tsv` **42 rows → 39**, `git diff --numstat` reading `30 48` — not `0 48`,
  because that entry's own `name` reading moved with the labels behind it. (#526 moved it
  again: 204 → 210 rows, with the entry retired and two declared in its place.)
* `port_barrier` `REFUSING_DEFS` **295 → 294** and `WHOLE_BODY_REFUSALS` **95 → 94**, on the
  one `def` that stopped refusing. Five new `def`s raise nothing and two more *delegate* to a
  refusal, all seven invisible to both pins by construction.
* `BACKLOG_ROWS` **133 → 132** and `BACKLOG_GROUPS` **44 → 43**, on the same row: the
  `File @ specimen-dependent` group held `File ▸ Save` and nothing else, so the row and the
  line go together. That is rare — a backlog group usually survives on somebody else — and it
  is the opposite extreme to #516, where five rows emptied one group.
* **No ticket in the backlog spans three tiers any more.** `Save` was `ij.plugin.Commands`'
  only specimen-dependent row, so `tests/test_menus.py`'s assertion that a class ticket carries
  every tier lost the strongest witness it had. It now asserts the three-tier case **absent**,
  so the day one returns the line goes red; a pinned `== 2` would have passed quietly.
* `ROW_EXPOSURE` **163 → 164**, +1 against a queue that fell by 1.
* `claim_audit`'s ceiling held at 62, and its own specimen ran out of the tree: across all 85
  live mechanisms there is no longer a `Class.method` name whose class this port has and whose
  method is a whole-body refusal. `tests/test_claim_audit.py` derives that emptiness rather
  than naming a replacement.

**No Fiji was launched, no window was opened, no `jjs` was run and no reference was taken.**

---

## 6. [#546](https://github.com/aseeber/PyFiji/issues/546): somebody opened an archive

§4 ends *"the row keeps refusing"*, on the strength of a search that failed. This section is
what happened when the question was put to Fiji's JVM instead of to the ZIP specification,
and the short version is that **every refusal in the table at the top of this page was right
about its own format and one of them was priced by nobody.**

### 6.1 The measurement

`tools/writer_reference.js` already drove all eleven arms over six specimens and threw the
files away — #449 only needed to know *that* something appeared. It keeps them now, in a
sixth group called `bytes`: full hex, written **twice, 2.1 s apart**, into two directories of
each case's own. Two seconds is a DOS timestamp's whole resolution, so two writes that far
apart cannot land in the same slot and a format that stamps the clock cannot hide it.

Thirty cases — five formats × six specimens — and the 275 rows of the four earlier groups
**reproduced byte for byte** on the re-run, `git diff --numstat` reading `210 0`. That is the
only available control on whether this desktop, this JRE and this jar are still the ones
#449 measured against.

| format | two writes agree? | `diff` |
|---|---|---|
| `tiff` (the control, built since #89) | yes, 6/6 | `none` |
| `png` | yes, 6/6 | `none` |
| `jpeg` | yes, 6/6 | `none` |
| `gif` | yes, 6/6 | `none` |
| `zip` | **no, 0/6** | two offsets, every time |

**Three of the four refusing formats are a function of the image and nothing else.** No
clock, no counter, no machine state: whatever stands between `PNG...`, `Jpeg...` and `Gif...`
and their cells, it is an *encoder*. That is a sharper thing for those refusals to say than
anything they could say before, and it is why their names did not move.

And a ZIP's two writes differ at **exactly two byte offsets**: `10`, which is the low byte of
the DOS time word in the local file header, and `CEN+12`, the same byte of the same word in
the central directory record. The field is four bytes wide at each place; 2.1 s moves only
the lowest byte of the time half, because the date and the high bits do not turn over that
fast. **Eight bytes of an archive are a clock reading, and every other byte is the image.**

### 6.2 `ZIP...` runs

`src/pyfiji/ij1/zip_output_stream.py` is `java.util.zip.ZipOutputStream` and `ZipEntry`,
built around the DEFLATED streaming path `saveAsZip` drives (zeroes in the local header and
a 16-byte data descriptor following the data) and now also writing JDK 8u322-measured
`STORED` and `zip64` boundary records (`>= 0xffff` entries, `>= 0xffffffff` sizes/offsets),
leaving only entry/archive comments and `jdk.util.zip.inhibitZip64` untranscribed.

Two things made it cheap, and only one of them was in doubt:

* **Python's `zlib` *is* the JDK's `Deflater`, to the byte.** Inflating each measured entry
  and re-deflating it with `zlib.compressobj(-1, DEFLATED, -15)` returns the JDK's own
  compressed stream, on all six specimens. Level, strategy, window and flush discipline all
  agree. "The same algorithm" and "the same bytes" are different claims and this is the
  second one.
* **`zipfile` would not have done.** The standard library writes a *different* archive for
  the identical entry: it seeks back and patches the local header instead of writing a data
  descriptor, and it sets the UTF-8 name flag only when the name needs it. The JDK sets it
  always, which is the next section.

`tools/writer_survey.py --compare` rebuilds all six archives through
`ij1/file_saver.save_as_zip` and compares them with the reference **byte for byte, with the
measured clock offsets zeroed on both sides and nothing else excluded**. All six agree. The
mask is itself checked: every offset the reference's own `diff` cell names must fall inside
it, so a mask hiding one byte more than the clock is a red cell rather than a quiet pass.

### 6.3 §4's missing byte was the flag, and the digests reproduce

§4 says *"at least one byte beyond the clock is still unaccounted for"*. **That was exactly
right**, and the byte is in the first thirty of any archive: the general-purpose flag is
`0x808`, not the `0x008` the format's documentation implies. Bit 3 is the data descriptor;
bit 11 is `EFS`, the *name is UTF-8* flag, and JDK 8's `ZipOutputStream` sets it on every
name whether or not the name needs it, because its coder is UTF-8. Every entry name here is
plain ASCII. A container built with `0x008` has the archive's **right length** and a
different digest — which is precisely the failure #517 reported, and twelve spellings of the
surrounding fields did not include that one.

With the flag right, the search closes. Enumerating every two-second slot of 2026 —
16,070,400 candidates per specimen — and writing the candidate into the eight clock bytes of
an archive this port built finds **exactly one hit per specimen in the whole year**:

| specimen | `command-effects.tsv:74` | DOS word | local date-time |
|---|---|---|---|
| a | `o.tif.zip:2330:adaacb03` | `0x5d14572c` | **2026-08-20 10:57:24** |
| b | `o.tif.zip:9769:60ed1a41` | `0x5d145997` | **2026-08-20 11:12:46** |

A lone 4-byte match in 16 million candidates has a 0.37% chance of being a collision. These
two land **on the same day, fifteen minutes and twenty-two seconds apart**, in the order the
sweep drives its specimens — which is the shape of one run and not of two coincidences.
(They also correct a date this page implies: §1 cites the cell as committed on 2026-07-28, so
#517's 75-day window very likely never contained 20 August.)

So the `ZIP...` cell is graded **whole, digest included**, by
`tests/test_zip_output_stream.py`: drive the row, take the payload it wrote, rebuild the
archive with the entry stamped at the moment Fiji stamped it, and compare `length:digest`
with the committed term. `cell-reproducibility.tsv:74` calling the cell irreproducible and
`sampled-cells.tsv:6` calling it `a coin` are both true of a **re-drive** and neither is true
of a comparison any more: a coin whose bias is four bytes at two named offsets is not a coin
once you know the four bytes.

### 6.4 The three that keep refusing, and what is now measured about them

They are byte-stable, so the question is only whether a Python encoder reproduces the JDK's.
Measured under the friendliest comparison available — decode the JDK's own file with Pillow
and re-encode it, so the pixels and the palette are the JDK's and only the *encoder* differs
— **Pillow matches none of the eighteen**, and the first difference is structural every time:

| format | first difference | what it is |
|---|---|---|
| `png` | offset 36 | chunk lengths: a different IDAT chunking |
| `gif` | offset 4 | the JDK writes `GIF89a`, Pillow `GIF87a` |
| `jpeg` | offset 12 | the JFIF `APP0` segment |

The sizes say the same thing more loudly: the JDK's GIF of a `GRAY8` 6×4 image is **813**
bytes and Pillow's is **69**, because ij1's goes out with a full 768-byte palette.

So `an ImageIO encoder` and `ij.plugin.GifWriter` **stay, and the measurement confirms them
rather than refuting them** — which is why this ticket did not re-name them. What changed is
what their sentences can say: not *we have not got to it* but *the bytes are the image's, no
library here produces them, and here is the offset where the nearest candidate diverges*.
`ij1/writer.py`'s `MENU_GAPS` comment carries that, and it is the one of the two outcomes
#546 was raised to choose between that the evidence picked.

### 6.5 What moved

* Queue **65 → 64**, vocabulary **32 → 31**, `BACKLOG_ROWS` **106 → 105**, with
  `BACKLOG_GROUPS` at 37 and `TICKETS` at 37/20/17 all holding.
* `mechanism-reach.tsv` **32 → 31** entries and `git diff --numstat` reading **`0 6`** — the
  first movement in that asset's history that rewrites no surviving row. The retired entry's
  `sealed` reach was **1**, so it was between nobody and nothing; `sealed == guarded` is the
  table's own name for that, and this is the first time anything has read that column as a
  prediction of what a retirement will cost.
* `port_barrier` **`+1, +3, 0`**, and the barrier census is `built` **flat** at 769 with
  `refuses` 801 → 802 — on the commit that makes the row run. `FileSaver.save_as_zip` reads
  `refuses` on **both** sides: it was a whole-body refusal and is now thirty statements with
  one `raise` on a virtual-stack arm no click reaches. The `+1` is `_encode_zip_to`, a
  private helper the landing introduced.
* `ROW_EXPOSURE` holds at **181**, breaking a five-landing run of `+1` on the ticket's own
  row, and it holds for **two** reasons at once rather than one. Neither `ij1/writer.py` nor
  `ij1/file_saver.py` has ever carried that sweep's marker, so `ZIP...` was never in that
  pin's population to leave it. And `ij1/zip_output_stream.py` *does* join the corpus — the
  named-absence count goes 492 → 495 over 160 files where there were 159 — while adding
  **zero** exposed rows, because it backs no menu row at all. A module can join that sweep
  and move its row figure by nothing, which nothing had recorded, and the reason is the same
  one `MODULES`' ninth direction records: a JDK stand-in has no row.
* `claim_audit`'s residue loses `FileSaver.` + `saveAsZip`, four of that family becoming
  three, and the one that left is the one that named a *method of a class the port had
  whole*. `--check` green with no stale claim anywhere in the tree.

**No Fiji was launched, no window was opened and no desktop lock was taken.** `jjs` ran once,
in `tools/fiji_locks.py`'s *neither* tier, through `tools/writer_survey.py --measure`.

---

## 7. [#572](https://github.com/aseeber/PyFiji/issues/572): the JDK's PNG writer, measured

§6.4 ends with three refusals confirmed rather than refuted, and with a sentence each could
say that it could not say before: *the bytes are the image's, no library here produces them,
and here is the offset where the nearest candidate diverges*. For `PNG...` that offset was
**36** and the cause was named as *a different IDAT chunking*. This section is what happened
when the question was put to the JDK's own encoder instead of to Pillow, and the short
version is that the named cause was **one of four** and the smallest of them.

`PNG...` runs. `command-effects.tsv:79` reproduces whole on the first drive, on both
specimens, digest included:

```
a   o.tif  1350:00803d13      a 64x64x17 8-bit stack, flattened
b   o.tif   733:8b1c84d0      a 96x64x16 16-bit stack, flattened
```

### 7.1 The source could not be read, so the rule was measured

[`measuring.md`](../agents/measuring.md) §2 is unambiguous: when what you need is a **rule**
rather than a value, *"measurement can only confirm a guess, and fitting a grammar to six
samples is how you get it subtly wrong"* — and it gives the `curl` that fetches ij1's source
at the pinned tag. That door does not open here. `com.sun.imageio.plugins.png` is not in ij1's
tree, the bundled Java is a JRE with no `src.zip`, and this session reaches no network. The
rule was not readable at any price.

What *was* available is the encoder, and `tools/png_reference.js` drives it: **115 cases**
over seven `BufferedImage` shapes, four content patterns and five sizes, each written twice
2.1 s apart, with no `-cp` and no ij1 class resolved anywhere in the run. 4,740 scanlines and
739,235 bytes of PNG. `tools/png_survey.py --compare` rebuilds every case through
`ij1/png_image_writer.py` and compares length, MD5 and — on the 98 small enough to commit —
the full hex. **115 of 115 agree byte for byte.**

Six specimens would not have done, and the matrix says which questions they could not have
asked: none of §6.1's six is a palette image, so none of them filters a row; none is larger
than 24 bytes of pixels, so none cuts an IDAT; and none carries transparency, so none
exercises the permutation below. That group graded the *encoder* on three colour types out of
five and on one row-filter decision out of two.

### 7.2 Four free choices, and the format decides none of them

| choice | the JDK's answer | how it was found |
|---|---|---|
| deflate level | **9** (`78da`), where `ZipOutputStream` uses the default 6 (`789c`) | the zlib header of all 115 |
| IDAT chunking | a flat cap of **32,768 bytes**, remainder last | three cases big enough to pass it |
| row filter | **0 on every row of every colour type except palette** | 3,300 rows, not one filtered |
| a transparent palette entry | **moved to index 0, with every pixel remapped to follow** | 16 `palt` cases at four indices |

The third is the one worth the page. Every PNG encoder's documentation says to filter
adaptively and that palette images are the one case where you should not; the JDK does exactly
the opposite, and it is not a close call. 3,300 scanlines of grey, 16-bit grey, truecolour and
truecolour-with-alpha — including pure-random images where `Sub` or `Paeth` would compress far
better — come out filter 0 to the last row. 1,440 palette scanlines come out filtered, and
filter 0 is chosen **zero** times among them:

```
Sub 36    Up 710    Average 634    Paeth 60    None 0
```

So the discriminator is the colour type and nothing else. It is not the bit depth: an 8-bit
grey image and an 8-bit palette image are both one byte per pixel and get opposite treatment.
A port that filtered everywhere, or nowhere, would be right on one half of the matrix.

### 7.3 The badness is computed on the difference before it is truncated

The palette arm picks one of five filters per row, and the textbook heuristic — the sum of
`abs` of each *filtered byte* read as a signed byte, which is what libpng and every
description of PNG filtering use — reproduces **2 of the first 18 rows measured**. It is not
nearly right: it is wrong on sixteen rows out of eighteen, and it picks `None` four times
where the JDK never picks `None` at all.

What reproduces all 18, and then all 1,440 palette rows of the committed matrix, is the sum of
`abs` of the difference **before** it is wrapped into a byte:

```
badness(SUB)  = sum over i of abs(cur[i] - left[i])      # -255..255, not (x & 255)
badness(NONE) = sum over i of cur[i]                     # the row itself, unsigned
```

That single difference explains the whole shape of §7.2's histogram. On random data `None`
scores about 128 per byte and `Average` about 64, because `(left+up)/2` concentrates near the
middle of the range — so `Average` wins almost every row, `None` wins none, and the files come
out visibly worse filtered than an encoder trying to compress them would manage. **The rule
was not guessable from the outputs**: a heuristic fitted to which filter won would have got
the easy rows right and been silently wrong on the rest, which is precisely the failure
`measuring.md` §2 warns about — reached from the other direction, because here there was no
source to read and the fitting had to be disciplined by a matrix instead.

### 7.4 A transparent palette entry rewrites the image

`tRNS` for a palette image is one byte per entry up to the last non-opaque one, so an
`IndexColorModel` whose transparent index is 200 could have needed a 201-byte chunk. The JDK
instead **lifts that entry to index 0**, shifts `0..t-1` up by one, and rewrites every pixel
index to match — so `tRNS` is always the single byte `00` and the colours a decoder recovers
are unchanged.

This is the one finding here that a specification actively argues against: a writer is not
expected to renumber the image it was handed. It was found because `PNG_Writer`'s
`writeImageWithTransparency` arm (`PNG_Writer.java:80-99`) builds exactly such a model, and it
is graded at four transparent indices — 0, where the permutation is the identity, 3, 200, and
255, where it moves all 256 entries.

With one non-opaque entry a stable partition and a rotation of `0..t` are the same
permutation, so the measurement does not say which the JDK computes. `png_image_writer`
refuses a palette with more than one non-opaque entry by name rather than picking.

One refusal of this ticket's own was a guess and was replaced by a measurement in the same
session. `png_image_writer`'s short-palette refusal said *the JDK writes a 1-, 2- or 4-bit
IHDR below 256 entries*; driven under `jjs`, the depth follows the `IndexColorModel`'s **own
pixel size** and not its entry count — a 2-entry model declared at 1 bit writes depth 1 and
the same model declared at 8 bits writes depth 8. So a short palette is not by itself a short
bit depth, and the refusal now says what was measured. It is worth recording because the
guess was the plausible one and because a refusal is the one kind of sentence nothing in this
repo grades: `claim_audit` reads which *class* it names, not whether its explanation is true.

### 7.5 `Gif...` and `Jpeg...`, re-read — and neither got cheaper

The ticket asked. The answer is no for both, and for different reasons.

* **`Gif...`** takes `GifWriter`'s animated arm on both committed specimens (§3), which is
  `AnimatedGifEncoder2` — 1,900 lines ij1 wrote itself — with
  `ImageConverter.convertRGBtoIndexedColor(256)`'s median cut in front of it. Nothing learned
  here is about ij1's LZW or about a median cut. `javax.imageio` is on the arm this row does
  not take, so the landing does not touch it at all.
* **`Jpeg...`** stays on `an ImageIO encoder`, and the collision that name records has turned
  out to be the shallower of the two claims it was making. #526 put `png` and `jpeg` on one
  name because both stop in `javax.imageio` — true about the package, and weak about the
  work. PNG's encoder had the four free choices above and every one was measurable in one
  `jjs` round. JPEG's is a DCT, a quantisation table and a Huffman coder, and
  `JpegWriter.java:62-76` additionally spends `FileSaver.getJpegQuality()` on an
  `ImageWriteParam` — a **lossy** parameter, which is a fifth free choice of a kind PNG has
  none of. So **two rows shared a package and never shared a difficulty**, and the vocabulary
  could not say so while the name was all either row had.

`MECHANISM_NAMES` therefore keeps `an ImageIO encoder` with one label where it had two, which
is why the queue falls by a label and the vocabulary does not move.

### 7.6 What moved

Every figure here is read off the tool that derives it, against `origin/main` at `df0b3fc`
([#569](https://github.com/aseeber/PyFiji/issues/569)) — which is the base this branch was
rebased onto, three landings after the one it was first written against. The *deltas* below
are therefore not the ones the first draft of this section carried, and that is the point of
re-deriving rather than copying: #571 and #569 each moved four of these pins between the
measurement and the merge.

* Queue **49 → 48**, vocabulary flat at **26** — `an ImageIO encoder` keeps `Jpeg...`. A
  fourth consecutive one-and-none landing.
* `writer.PATH_ARMS` **3 → 2** and `BUILT_ARMS` **7 → 8**, with `NOT_TRANSCRIBED` and
  `MENU_GAPS` derived from the first and so losing their `PNG...` sentence without anybody
  deleting one. `file_saver._OTHER_FORMATS` **4 → 3**.
* `BACKLOG_ROWS` **89 → 88**, with `BACKLOG_GROUPS` **33** and `TICKETS` **30/14/16** all
  flat: `File > Save As @ specimen-dependent` keeps `Gif...` and `Jpeg...`, and
  `ij.plugin.filter.Writer` is still a class key because it still backs more than one row.
* `port_barrier` `MODULES` **281 → 283**, `REFUSING_DEFS` **302 → 306**,
  `WHOLE_BODY_REFUSALS` flat at **83**. Every one of the four new raises is a *table edge* —
  a BufferedImage type outside the measured five, a palette that is not 256 entries, a bit
  depth that is not 8 or 16 — and not a wall in front of a mechanism.
* **The barrier census moved four and none of the four is this ticket's.** `built`
  **801 → 797**, `refuses` **845 → 849**, with `arrived` and `left` both **empty**: neither
  new module defines an ij1 class, so 23 Python `def`s landed and that census's population did
  not move by one. The four are `MaximumFinder._sorted_max_points`,
  `NextImageOpener.get_next`, `TiffEncoder.<init>` and `TiffEncoder._make_description_string`,
  all `built → refuses`, all complete, and all because `png_image_writer.write` is the first
  member of the `by-name` pool for `write` that can raise. #555 warned that three such flips
  *"could as easily have been thirty"*; this is the same mechanism carried by a **method name**
  rather than by a hub class, and the ledger beside `port_barrier.MODULES` is where the cost
  is argued rather than designed around.
* `silent_arms`' corpus **504 → 511** over **164 → 166** files, with `ROW_EXPOSURE`
  **flat at 193** — two modules join that corpus and expose no row, which is §6.5's reading
  for `zip_output_stream` arriving a second time and now for a module that *is* ij1's:
  `PNG...` is backed by `ij.plugin.filter.Writer`, so the row's module is `ij1/writer.py` and
  `png_writer.py` is a level below it.
* **One stale figure fell out of the landing and it had been wrong since #546.**
  `stack_writer.NOT_TRANSCRIBED_SENTENCE` — the sentence `StackWriter`'s write loop raises on
  a machine where the output folder exists — said *"six formats write and four refuse"*. `ZIP`
  has written since #546 and `PNG` since this ticket, so the count was wrong three tickets
  before anything here touched it, and it is re-counted as **eight and two**.

  The reason it survived is the finding. `claim_audit` exempts a claim whose row is in
  `MECHANISM_GAPS`; `silent_arms` reads refusal *sentences* in docstrings; the disjointness
  test reads `live_refusals()`. This string is carried by **no label at all** —
  `stack_writer.MENU_GAPS` has been empty since #500 — so every one of those instruments
  looks straight past it, and the only thing that has ever caught a figure in it is a ticket
  that happened to open the file. **A refusal with no row is outside every oracle this repo
  has**, which is `CONTEXT.md`'s twenty-ninth caution one level further in than it has been
  stated before. `tests/test_save_as_rows.py` now ties the sentence's plurality to the live
  queue, which catches the *next* one; the count of built arms is still a hand count and the
  module says so.
* `claim_audit`'s residue **44 → 43**, losing `FileSaver.` + `saveAsPng` **by the same route
  `saveAsZip` left at #546**: a JDK stand-in landing under a method this port already had
  whole. That route has now been taken twice and the pair bounds it — there the *through* was
  a container around an encoder already present, here it was the encoder itself. The two
  members of that family that are left are the two whose sentences name something the port
  genuinely lacks. The triage ceiling holds at **64**.
* `mechanism-reach.tsv` **byte-identical** after `--write`, which is the *first* hold since
  #569 ended a six-commit run of them. `an ImageIO encoder` keeps a label, so the entry does
  not retire; and none of its six readings moves, because the two new modules are a level
  below `ij1/writer.py` and so change nothing about what `name` greps for.
* `claim_audit`'s triage ceiling flat at **64**; `test_hotkeys`' delegated-target tuple gains
  its third class; the `MENU_ROWS` wall moves again, **nine and two**.
* `check_sweep`'s population unchanged at **60** — `tools/png_survey.py` spells its gate
  `--compare`, like the reference graders it is a sibling of — so `CLAUDE.md`'s running total
  needed no correction a **twenty-eighth** consecutive time.

**No Fiji was launched, no window was opened and no desktop lock was taken.** `jjs` ran twice,
in `tools/fiji_locks.py`'s *neither* tier, through `tools/png_survey.py --measure`.

### 7.7 A rebase is where a landing's pins go stale, and only the tools can say by how much

This branch was measured against `267936a` (#563) and merged against `df0b3fc` (#569), with
#571 and #569 landing in between. Of the eleven pins §7.6 names, **six had a different value
on the merge base than on the measurement base** — the queue, `BACKLOG_ROWS`, `MODULES`,
`WHOLE_BODY_REFUSALS`, both halves of the barrier census, the `Recorder` ratio and the
`silent_arms` corpus — and **not one of the deltas changed**: still one label, still one
backlog row, still `+2` modules, still `-4 / +4` in the census. So the arithmetic a landing
*does* is stable under a rebase and the arithmetic it *reports* is not, which is the whole
case for re-running every derivation after a rebase rather than re-adding the numbers by
hand. The one figure that is genuinely a different reading is
`mechanism-reach.tsv`'s streak: *sixth consecutive* was true on the old base and false on the
new one, because #569 broke the run in between — a sentence about a **history** cannot be
rebased at all, only re-read.

The reverse case is `WHOLE_BODY_REFUSALS`, which read *flat at 81* and now reads *flat at 83*:
the claim was never about the value. A pin whose ledger entry is about a **hold** survives a
rebase with its reading intact and its number wrong, which is the quietest way a figure in
this repo goes stale, because nothing about the sentence looks like it has a number in it.

### 7.8 Seven assertions this landing moves in files it never opened

The branch was cut off by a usage limit with its `pytest` still running, so its own report
names fifteen modules *"run individually and green"* and the full suite had never returned.
Seven assertions were red, and **not one of them is in a file this landing touches**:

| assertion | moved | and the reading is |
|---|---|---|
| `test_clipboard`'s `held` | **9/7 → 10/8**, gap flat at 2 | the arrival is a **new name** — `('an ImageIO encoder', 'PNG_Writer', 'writeImage')` — held by a label that never reaches the built site. An entry retires on its *labels*; this set is keyed on its *defs*; the two populations need not intersect. |
| `file_saver`'s needles | 3 → 2 | the `png`/`jpeg` collision §6 measured at #517 **dies with the row**. A shared sentence is a fact about where two refusals *stop*, so paying either dissolves it. |
| `test_gel_analyzer`'s unanswerable rows | **108 → 109** | `files=` by `ZIP...`'s route a second time. The pair now *bounds* #546's reading rather than illustrating it: ZIP's by-hand grading had to recover the DOS clock, and PNG's carves out nothing, because the bytes are a function of the image alone. |
| `test_plugin_filter_runner`'s `is_filter` union | **99 → 100** | an eighth consecutive arrival of one shape with an eighth cause, and the first whose cause is a refusal that was **true** the whole way: a package in no ij1 tree, behind a JRE with no `src.zip`, on a machine with no network. |
| `test_provenance`'s cited negatives | 4 → **5** | `png_image_writer.py` is `zip_output_stream.py`'s shape exactly and so is the first to bring none of its own — which turns *a target outside ij1* from a pair into a category with a grading rule: a stand-in is gradeable exactly when the other runtime's output is a function of its input alone. |
| `test_save_dialog`'s eighteen | 13/1/3/1 → **14/1/2/1** | `ZIP...`'s kind of build with the reference **made** rather than found, because none of #546's six specimens is a palette, big enough to cut an IDAT, or transparent. |
| `test_xy_coordinates`'s `runs` and `MENU_GAPS` | 11 → **12**; 3/2 → **2/2** | the many-to-one is gone and the mapping is **injective** for the first time in four readings. It took three landings and three different deaths: #546 removed a row with a name to itself, #517 had created the collision by measuring where two arms *stop*, and here one of the pair was paid. |

The general form is about the loop rather than about PNG: **a cut-off iteration's report is
written from what it had run so far**, and the gap between *green individually* and *green* is
exactly the set of pins a landing moves in files it never opened. A resumed branch's first job
is the full suite.

## 8. [#606](https://github.com/aseeber/PyFiji/issues/606): `Gif...` runs, and the encoder was never the JDK's

§7.5 re-read this row one landing before this one and answered *no, it did not get cheaper*.
That was right about the work and wrong about the kind of work. The sentence it left --
*"nothing learned here is about ij1's LZW or about a median cut"* -- reads as though the row
were waiting on a measurement; it was waiting on a **reading**, and the reading was 2,057
lines of `GifWriter.java` plus 527 of `MedianCut.java` sitting in `build/ij1src` the whole
time.

Both committed digests come back on the first comparison: `command-effects.tsv:71` is
`o.tif:29000:9e65e54b` on specimen a and `o.tif:41683:2c5e134b` on specimen b, and this port
reproduces both, byte for byte. **No Fiji was launched, no `jjs` was run, no capture was
taken and no lock was held.**

### 8.1 One cell, two digests, and the fork is a bit depth read after the image changed

§3 found that ADR 0014's precondition gives every specimen `ovl=1:4,4,8,8`, so every measured
cell here is on a flattening arm. What it did not go on to read is what the flatten does to
the *dispatch*. `GifWriter.java:84-92`, once per slice:

```java
if (overlay!=null) {
    Overlay overlay2 = overlay.duplicate();
    overlay2.crop(i, i);
    if (overlay2.size()>0) {
        tmp.setOverlay(overlay2);
        tmp = tmp.flatten();                                   // :89  -> RGB
        if (imp.getBitDepth()==8)
            new ImageConverter(tmp).convertRGBtoIndexedColor(256);   // :91
    }
}
```

`Overlay.crop(i,i)` keeps an unpositioned ROI on every slice, so `overlay2.size()>0` is true
17 times for a and 16 for b and **neither specimen is ever encoded from its own pixels**.
Both are RGB by `:89`. Then `:90` reads `imp.getBitDepth()` -- the **original** image's, not
`tmp`'s, and `tmp` stopped being `imp`'s type one statement earlier -- so:

| specimen | after `:89` | `:90` | quantiser | palette |
|---|---|---|---|---|
| a, 8-bit  | RGB | true  | `ij.process.MedianCut`, Heckbert over a 32x32x32 histogram | 33 entries, padded to 768 |
| b, 16-bit | RGB | false | `NeuQuant`, a 256-neuron Kohonen net in BGR | 256 entries, exactly 768 |

A transcription that had dispatched on `tmp.getType()` -- the obvious reading, and the one the
method's shape invites -- would have found RGB on both and sent specimen a through `NeuQuant`.
It would have produced a valid animated GIF of about the right size with the wrong palette,
and the only thing in this tree that says so is the digest.

### 8.2 `javax.imageio` is on the arm, and it is the arm nobody reaches

`run:46` is `if (nSlices==1)`, and the single-slice branch is the only place this class names
`ImageIO`. Both committed specimens are stacks. So the name `ij.plugin.GifWriter` carried a
JDK encoder in its file and never in its row -- which the entry's own paragraph in
`command_survey.MECHANISM_NAMES` had already said in its last three sentences. What it could
not say is the consequence: **a mechanism whose body is ij1's source costs a reading, and one
whose body is the JDK's costs a measurement**, and nothing in the queue distinguishes the
two. `PNG...` (#572) and `ZIP...` (#546) each bought their answer from a running JVM; this
bought nothing from one.

`ij1/gif_writer.SINGLE_SLICE_ABSENT` is that arm, refused by name, with the guard above it
transcribed as a live statement with a false condition.

### 8.3 Two divisions by the same quantity, three dozen lines apart

`MedianCut` is Heckbert's algorithm with Michael Schmid's 2023-11-26 refinement on top, and
the refinement is where the care is. Each 15-bit histogram bin accumulates the sum of its
pixels' offsets *inside* the 8x8x8 box, so a colour is the exact mean of the pixels that made
it rather than the box's origin. That mean is computed twice:

```java
:314   double rBin = red(i) + sumOffsetR[i]/hist[i];                      // long / int
:388   rLUT[k] = (byte)Math.round(red(h) + sumOffsetR[h]*(1./hist[h]));   // double
```

`:314`'s divisor is an `int` and its dividend a `long`, so Java truncates **before** the sum
is promoted, and the distance search sees `+4` where the colour assignment sees `+4.75`. No
comment in ij1 marks it and no reading of the surrounding prose would predict it.
`tests/test_gif_writer.py::test_median_cut_divides_by_hist_twice_and_does_it_differently_each_time`
reads both lines out of the pinned source, so a version that unified them turns red.

Beside it: `Math.round(double)` is `floor(x+0.5)` and Python's `round` is banker's, at five
sites that narrow a channel mean to a byte. A port using `round` would be wrong on exactly
the halves -- which is where a two-colour bin lands most often.

### 8.4 A dangling `if` that is not one, and a dialog that asks nothing

Two readings of `AnimatedGifEncoder2` that only a parse gets right:

* **`addFrame:267-275`.** `if(gctused)` has no braces, so `writeLSDgct();` alone is its
  consequent and the `if (GCTloadedExternal)` under it -- indented as though nested -- runs
  unconditionally. Both flags are false on every path this row reaches, so the arm is inert;
  it is inert because of the flags and not because of the brace structure, and a
  transcription that honoured the indentation would have been right for the wrong reason.
* **`setoptions:340-403`.** It builds four `String[]` menus of choices, computes a `gctType`
  and a `setTrans` from flags, **clears the flags it just read**, switches on the cleared
  value, clears three more and returns `true`. It declares no `GenericDialog` and shows
  nothing; every local it assigns is dead. The one statement with an effect is `setRepeat(0)`
  at `:361`, which is the whole reason every file this class writes carries a NETSCAPE loop
  extension. `run:67-68` tests the return value and would write nothing had it been false.

### 8.5 The frame delay loses ten frames a second in two different units

`:69-73` and `setDelay:573` are three operations and the order matters. `Calibration.fps` is
0 on both specimens, so the rate is `Animator.getFrameRate()`, which ADR 0014's preference
file has at **60** -- exactly the value `:72`'s `fps>60.0` clamp does not catch. Then
`(int)((1.0/60.0)*1000.0)` truncates 16.666... to 16 **milliseconds**, and
`Math.round(16/10.0f)` rounds 1.6 to 2 **hundredths**. The file plays at 50 frames a second
and not at 60, and the ten are lost to two truncations in different units.

### 8.6 What moved

Every figure read off the tool that derives it.

| instrument | before | after | the reading |
|---|---|---|---|
| mechanism queue | 28 labels / 19 names | **27 / 18** | a one-and-one. `ij.plugin.GifWriter` had one label and it was the only label on that name. |
| `mechanism-reach.tsv` | 19 x 6 | **18 x 6**, `0 6` | a **seventh** consecutive `0 6`, and the first whose cause is a transcription rather than a re-filing: the landing added no ij1 node, so not one surviving reading moved. |
| `port_barrier` | 859/1179/1 over 2039 | **869/1187/1 over 2057** | eighteen arrived, none left, **none flipped** -- 10 `built` to 8 `refuses`, and the 10 are the two encoders' leaf methods, which call nothing that can refuse. |
| `MODULES` | 299 | **301** | `ij1/gif_writer.py` and `ij1/median_cut.py`, breaking a three-landing run of flat readings. |
| `REFUSING_DEFS` / `WHOLE_BODY_REFUSALS` | 332 / 82 | **335 / 82** | five arriving raisers, seven `raise` sites, **zero doors** -- every one a complete transcription with a named arm refused in place. |
| `silent_arms` | 554 sites / 176 files / `ROW_EXPOSURE` 211 | **565 / 178 / 211** | the corpus rises by eleven and **`ROW_EXPOSURE` does not move**, which breaks a twelve-landing streak -- see 8.7. |
| `silent_arms.GATED["subject"]` | 10 | **11** | the gate's plainest specimen: an item leading with the transparency setters and then *explaining* that `Prefs.getTransparentIndex()` supplies `-1`, which is a live call. The lead has the subject; the live call is the condition. |
| `claim_audit` | residue carries `GifWriter` | **gone** | `ij1/prefs.py` said *"`ij1/writer.py` keeps `gif` refusing"* -- true for one landing, and the tool printed it inside the session that falsified it. |
| `check_sweep` | 60 | **60** | no tool added. Both new files are under `src/pyfiji/ij1/`, not `tools/`. |

### 8.7 The row that ran did not join `silent_arms`' blind spot, and that is a finding

Twelve consecutive landings have raised `ROW_EXPOSURE` by exactly the rows they made run, and
[#607](https://github.com/aseeber/PyFiji/issues/607)'s entry in that tool stated it as a
rule: *every row this project makes run joins this blind spot on the commit that frees it,
because a module honest enough to have run a row is a module that wrote down what it
skipped.*

`Gif...` does not. The corpus rises by eleven sites across two new files and the pin sits
still at 211, because **the module that names the absences is not the module that backs the
row**. `Gif...`'s class is `ij.plugin.filter.Writer`, which is `ij1/writer.py`; the eleven
sentences are in `ij1/gif_writer.py` and `ij1/median_cut.py`, and `--rows` puts both of those
in its *backing no row* list. The encoder is one hop below the registry class.

So the rule holds for every row whose class is its own worker, and fails for a row that
dispatches -- and `File > Save As` is eleven rows of dispatch. The pin is a property of the
module a row is answered by, which is what #607 said in the sentence *after* the rule; this
is the first landing on which the two halves of that paragraph disagree about one commit.

### 8.8 `Jpeg...`, accounted for: the optional measurement was not attempted

The ticket offered an optional `jjs` round -- whether libjpeg's `islow` DCT with the JDK's
tables at `FileSaver.getJpegQuality()` reproduces the JDK's bytes, and what
`JpegWriter.java:83-123`'s chroma-subsampling arm changes. **It was not run**, and the label
keeps `an ImageIO encoder`.

The reason is scope rather than difficulty: the GIF arm was a 2,500-line transcription, and a
JPEG round would have been a second landing with its own reference asset, its own survey tool
and its own `--check`. 7.5's reading of why that row is harder is unchanged and nothing here
touches it. What 8.2 adds is the *category*: `an ImageIO encoder` is, as of this landing, the
only entry left in `MECHANISM_NAMES` whose body is genuinely a JDK encoder on the arm its row
takes -- so the next reader pricing it should expect a measurement, and should expect the
reading to be cheap and the asset to be the whole cost.

### 8.9 Declared and not paid

* **`writeImage`/`writeImageWithTransparency` (`:109-136`)** -- the single-slice
  `javax.imageio` arm. No committed cell reaches it.
* **`AnimatedGifEncoder2`'s global-colour-table half** -- `loadGCT8bit`, `extractGCTrgb`,
  `loadGCTrgb`, `setGCT`, `GlobalColorTableused`, `writeLSDgct`'s body and the `gctused` arms
  of three methods. Nothing in 1.54p sets the flag; the `if`s that read it are transcribed
  and false.
* **The transparency override** -- `TransparentIndex:322-335`, `findClosest:798-815` and
  `Process8bitCLT`'s `autotransparent` arm. Reachable only through a
  `Prefs.getTransparentIndex()` in `0..255`, which `Edit > Options > Input/Output` would
  write and which is not built.
* **An 8-bit display window that is not `0..255` in `Process8bitCLT`** -- ij1 keeps that
  window *inside* the processor's `IndexColorModel` and ADR 0007 keeps it beside an unramped
  palette, so the two stores disagree exactly there. Refused by name; paying it is composing
  `byte_processor.ramp` onto the palette.
* **`:96-102`'s `catch(Exception e)`**, which would write a truncated GIF and report success.
* **`MedianCut.convert(int)`, `getColorCount`, `getModalColor` and `Cube.toString`** -- four
  methods with no caller in the pinned tree.
* **`LZWEncoder` (`:1741-2056`)**, byte-identical to `LZWEncoder2` and constructed by
  nothing. The port transcribes the one with a caller and names the other.

## 9. [#628](https://github.com/aseeber/PyFiji/issues/628): the JPEG encoder, measured — and the reading of it was wrong

§8.8 ended by pricing this row for whoever took it next: *the next reader pricing it should
expect a measurement, and should expect the reading to be cheap and the asset to be the whole
cost.* Half of that is right. The asset is **323,528 bytes against a 56,899,349-byte tracked
tree, 0.57%**, and one `jjs` round took it — ADR 0012's arithmetic, measured rather than
assumed. The reading was not cheap, because **the reading that was already written down was
wrong**, and what found that out was the measurement rather than a second read of the source.

`Jpeg...` runs. `command-effects.tsv:72` reproduces whole on the first drive, on both
specimens, digest included:

```
a   o.tif  1953:ecdd7cd3      a 64x64x17 8-bit stack, flattened, thresholded
b   o.tif  1017:f96b4c9b      a 96x64x16 16-bit stack, flattened
```

`writer.PATH_ARMS` is now **empty** — all eleven arms of `ij.plugin.filter.Writer` run, for
the first time since #449 opened the submenu — and `an ImageIO encoder` leaves
`MECHANISM_NAMES` and `mechanism_reach.SITES`. The queue falls 18 → 17 and the vocabulary
12 → 11.

### 9.1 The quantisation tables are not libjpeg's, and the disagreement reaches quality 85

`file_saver.py`'s #623 paragraph named the bill exactly: *`jccolor`'s RGB-to-YCbCr,
`jcsample`'s 2x2 box filter, `jfdctint`'s `JDCT_ISLOW` integer DCT, `jcdctmgr`'s quantisation
off the baseline tables scaled by the quality, `jchuff`'s standard Huffman tables and
`jcmarker`'s JFIF header*. Six of those seven are IJG's and are transcribed as IJG wrote them.
The seventh is not.

IJG scales a quantisation table with integers (`jcparam.c`):

```c
temp = ((long) basic_table[i] * scale_factor + 50L) / 100L;
```

where `scale_factor` is itself the integer `5000/quality` or `200 - quality*2`. The JDK never
calls that function. It uses `javax.imageio.plugins.jpeg.JPEGQTable.getScaledInstance`, which
is **float**:

```java
sv = (int) ((qTable[i] * scaleFactor) + 0.5f)
```

seeded from the `float` quality `JpegWriter.java:76` hands over as `quality/100f`. Against the
101 DQT segments the reference reads off the encoder's own output, the IJG rule misses **1,032
of 12,928 entries, over 57 of the 202 tables and 35 distinct qualities**.

**One of those 35 is 85**, which is what `prefs.JPEG` holds on this install, so the
disagreement is not confined to the ends of the range. At quality 85 it is four entries of the
luminance table and all four are rounding ties: `2.0f - 2.0f*0.85f` is `0.29999995231628418`,
a hair *below* three tenths, so a base of 35 scales to `10.9999983` and truncates to 10 where
`(35*30 + 50)/100` is exactly 11. The bases are 35, 55, 55 and 95; their exact products are
10.5, 16.5, 16.5 and 28.5.

Three independent decisions have to go the same way to land those four bytes:

* the scale must be seeded from the **float** quality. The same expression seeded from the
  integer percent — `50.0f/quality`, which is what a reader coming from IJG reaches for —
  misses 8 of the 12,928;
* the arithmetic must be **float32**. In double, `2.0 - 2.0*0.85` is `0.30000000000000004`, a
  hair *above*, and answers IJG's wrong number by a different route;
* the truncation must be a cast and not a round.

Each is a test in `tests/test_jpeg_writer.py`. The general form is the one `measuring.md`
states, and this is an unusually sharp instance of it: **the source was available to read, the
reading was accurate about libjpeg, and libjpeg is not the whole of what runs.**

### 9.2 The other five free choices, each read rather than assumed

| choice | what the reference says |
|---|---|
| Huffman tables | the standard T.81 K.3 four, unoptimised — byte-identical across all 36 RGB cases including `flat` (a 6-byte scan) and `rand` |
| marker order | `SOI,APP0,DQT,DQT,SOF0,DHT,DHT,DHT,DHT,SOS,ECS,EOI`; one table per DQT marker, never two in one; no `DRI` at any quality |
| JFIF version | **1.02**. libjpeg 6b's own `jpeg_set_defaults` leaves `JFIF_minor_version` at 1, so the JDK sets it itself |
| density | unit 0, 1×1, no thumbnail |
| the `quality>=90` fork | `JpegWriter.java:85-123` walks a DOM tree to set two attributes, and it moves **one byte of SOF0** — `0x22` to `0x11`. Same markers, same two DQTs, same four DHTs |

The last one is why `jpeg_image_writer.write` takes a `subsampling` argument instead of
growing a metadata tree: thirty-eight lines of ij1 resolve `ImageTypeSpecifier`, `IIOMetadata`
and three `org.w3c.dom` interfaces to write a nibble pair, and the reference measured both
arms rather than reasoning about either.

### 9.3 `g.drawImage` onto `TYPE_BYTE_GRAY` is the identity, which a reading would not predict

`JpegWriter.java:53` makes the destination and `:60` draws into it, so what the encoder sees
is what Java2D's blit left. `BufferedImage.TYPE_BYTE_GRAY`'s colour space is
`ColorSpace.CS_GRAY`, a *linear* grey ICC profile, and sRGB is not linear — so a reading
predicts a gamma curve here, out by up to 70 grey levels.

It is not one. The `blit` group drove all 256 greys and 256 non-grey colours through the real
`drawImage`, and the answer is

```
gray = (77*r + 150*g + 29*b + 128) >> 8
```

over all 512 samples. The three weights sum to exactly 256, so a grey `(v,v,v)` comes back as
`v` **exactly**. And `:51`'s first conjunct is `isDefaultLut()`, so a default LUT — the
identity ramp — is the only thing that can reach that arm: the conversion is real, and it is
the identity everywhere the row can get to it.

### 9.4 Two defects the `NO_ENCODER` sentinel had been standing in front of

`writer-reference.tsv`'s `bytes` group holds six JPEGs Fiji's own JVM wrote through
`FileSaver.saveAsJpeg` — a second oracle, independent of the designed matrix, and the one that
reaches the **greyscale** and `COLOR_256` arms the committed cell cannot. While the arm
refused, `writer_survey`'s `NO_ENCODER` sentinel excused all 18 of those cells. Unexcusing them
turned up two defects and **neither is in the JPEG encoder**:

* **`png_writer._is_default_lut` answered `true` for an RGB plane.**
  `ImageProcessor.java:390-392` returns false when `getIndexColorModel()` is null, and
  `ColorProcessor.java:61` installs a `DirectColorModel` — so ij1 never looks at a ramp for an
  RGB processor. ADR 0007's one `Plane` hands an RGB processor the *identity ramp* as its
  palette, so the fall-through found a default LUT and said so. Inert in `PNG_Writer`, whose
  two callers both decide `COLOR_RGB` one statement earlier; live at `JpegWriter.java:51`,
  where the `rgb` specimen came out as a one-component JPEG against Fiji's three.
* **`writer_survey.bytes_row` produced every JPEG cell at quality 100**, because the `jpegq`
  group runs before `bytes` and leaves `FileSaver.jpegQuality` wherever its last case put it.
  `writer-env.tsv:17` says `jpeg.quality 85`.

The second is the one worth generalising. **A sentinel that stands in for a comparison stands
in for its preconditions too**, and that one had nothing to do with the format: it was a
module-level slot another group had moved, of exactly the kind the `animator.reset()` three
lines above it exists for. A cell nobody compares is a cell whose setup nobody checks.

### 9.5 What the instruments say, and the one that says nothing

* **The barrier census is byte-identical at 909/1277/1 over 2187**, across two new modules and
  about nine hundred lines. `ij1/jpeg_writer.py` holds `ij.plugin.JpegWriter` as module
  functions, so it is the **ninth** instance of #615's module-not-a-class blind spot; and
  `ij1/jpeg_image_writer.py` is a JDK stand-in with no `.java` citation to key on, which is
  `zip_output_stream`'s and `png_image_writer`'s position.
* **`silent_arms`' corpus rises 607 → 612 over 185 → 186 files and `ROW_EXPOSURE` does not
  move**, holding at 221 with `--rows`' own total flat at 234. All five arriving sites are on
  `ij1/jpeg_writer.py`, measured per file. **The module that carries them is not the module
  the row is registered on**: `Jpeg...` is an argument of `ij.plugin.filter.Writer`, so
  `executer` registers it from `ij1/writer.py` — which carries no sites at all, because its
  refusal sentences are derived from a table rather than written — while
  `ij1/jpeg_writer.py` is `ij.plugin.JpegWriter`, which no menu row names and which `--rows`
  files under *backing no row*. So a landing can add five declarations and expose nothing,
  and a rise in the corpus and a rise in that count are shown to be different events for the
  first time.
* **`mechanism-reach.tsv` is a `0 6` by numstat a thirteenth time** and a pure subtraction a
  third consecutive one. What the `0` hides is that this entry had been measuring **two** rows
  since #526 and one of them ran at #572: `("ij.plugin.PNG_Writer", "writeImage")` stopped
  being an absence 56 tickets ago and stayed in the site set, because `--check` asks whether a
  site is reachable and never whether it is still missing. #622 found exactly this on the key
  next to it, 59 tickets after the fact. Two consecutive retirements have now each carried a
  built site, which makes it a property of the derivation rather than two accidents.

### 9.6 Declared and not paid

* **`:132-137`'s `catch (Exception e)`**, which turns a disk error into an `IJ.error` and a
  returned string. `png_writer.run`, `bmp_writer.run` and `pnm_writer.run` decline the same
  catch for the same reason. The consequence is sharper here and is named in the module: ij1
  reaches `updateImp` only on `err==null` and an exception reaches it never, so the two agree
  on *not renaming* and differ on whether a dialog appeared.
* **`:58`'s `!imp.tempOverlay()`**, dropped and named — `PNG_Writer.java:59`'s treatment of
  the same expression. An overlay this port holds is always a real one.
* **`:77-78`'s `setSourceSubsampling(1, 1, 0, 0)` at quality 100.** It is the identity, and
  that is now a measurement rather than a reading: the `quality` group encoded q=100 *with*
  that call, and an encoder that does not model it reproduces those bytes.
* **`:28`'s `imp.startTiming()` and `:30`'s `IJ.showTime`**, which `run` spends on the status
  line. `run` is unreachable from this row.
* **Progressive, arithmetic-coded and 12-bit output, and restart intervals.** The JDK's writer
  can be asked for the first two through metadata and ij1 never does; `restart_interval` is 0
  on every measured case. `jpeg_image_writer.write` refuses a sampling it was not measured on
  rather than guessing a third SOF shape.
