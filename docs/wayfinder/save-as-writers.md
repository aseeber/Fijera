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
| `ZIP...` | `FileSaver.java:295-337`, no branch at all | `FileSaver.saveAsZip`'s `ZipOutputStream` wrap |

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
