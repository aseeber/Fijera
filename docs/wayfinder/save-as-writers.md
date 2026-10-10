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
| `PNG...` | `PNG_Writer.java:59-60`, the overlay branch | `an ImageIO encoder` (#526) |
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

`src/pyfiji/ij1/zip_output_stream.py` is `java.util.zip.ZipOutputStream` and `ZipEntry` for
the one shape `saveAsZip` drives: a single DEFLATED entry of unknown size, so the local
header carries zeroes and a 16-byte data descriptor follows the data. `STORED` and zip64
refuse by name, because ij1 never asks for either and no reference here grades them.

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
