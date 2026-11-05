# `File > Import > AVI...` — the reader, the reference, and what two measurements found

[#637](https://github.com/aseeber/PyFiji/issues/637). One row, one class, 1,634 lines of
`ij/plugin/AVI_Reader.java`, and a repository that until this ticket **held no AVI file at
all**. `tools/avi_reader_reference.js` is the oracle, `docs/wayfinder/
avi-reader-reference.tsv` its 76 rows, `docs/wayfinder/avi-reader-specimens/` its 64 files,
and `tools/avi_reader_survey.py --compare` what diffs PyFiji against them.

Findings for the *writer* are `docs/wayfinder/avi-writer-rows.md` (#410); the two share the
eleven specimens and nothing else.

## 1. The reference had to make its own evidence, and it made it two ways

ADR 0012: a transcription with no specimen is a guess wearing a citation. `AVI_Reader` had
none — no `command-effects.tsv` cell reads an AVI, no `File > Open Samples` row is one, and
the row's own committed cell is an error arm that never opens a file. So the oracle writes
its specimens before it reads them, from two sources, because the first cannot reach:

| group     | files | how                                                              |
| --------- | ----: | ---------------------------------------------------------------- |
| `written` |    33 | `ij.plugin.filter.AVI_Writer.writeImage`, 11 specimens x 3 compressions |
| `synth`   |    16 | assembled byte by byte in the oracle, for layouts `AVI_Writer` never emits |
| `yuv`     |     8 | likewise, for the eight layouts this port refuses                 |
| `error`   |     7 | malformed on purpose, one per home-built `throw`                  |

`AVI_Writer` emits exactly two uncompressed layouts — 8 bits with a 256-entry palette, and
24-bit RGB — so a reference built only from it would have graded two of the eight arms
`readBitMapInfo` admits and nothing at all of `'Y16 '`, of a negative `biHeight`, of a padded
scan line, of a file with no index, of a 'JUNK' chunk, or of an audio stream in front of the
video one. **ij1 is still the oracle for every one of those**: the synthetic files are
*inputs*, and nothing in this tree asserts what they mean — only what `AVI_Reader` returns
when it is handed one.

## 2. The table records the demuxer's own state, not only its pixels

Sixteen of the thirty columns are `private` fields of the reader, read back by reflection
after the stack is built: `biBitCount`, `biCompression`, `biWidth`, `biHeight`, `biClrUsed`,
`scanLineSize`, `dataCompression`, `dataTopDown`, `variableLength`, `isPlanarFormat`,
`dwTotalFrames`, `dwMicroSecPerFrame`, `dwStreamRate`, `dwStreamScale`, `dwFlags` and
`streamNumber`.

That is not belt and braces. `readBitMapInfo:1080-1081` computes `scanLineSize` and
`readFixedLengthFrame:1223-1235` computes the row order, and **the two can be wrong in
matching directions and produce the right picture**. A pixel digest alone would pass such a
pair; two numbers side by side will not.

## 3. `makeStack` is driven and `run` is not, and the reason is `IJ.error`

`run:299-346` is the menu door and its failure arm is `error(exceptionMessage(e))` at `:309`,
which is `IJ.error("AVI Reader", msg)` — an AWT dialog on a JVM that is not headless, and the
`jjs` one is not (`avi-reader-env.tsv` records it). Driving `run` would put a modal window on
somebody's desktop, which is what `tools/fiji_locks.py` exists to prevent.

`makeStack(path, first, last, virtual, gray, flip)` at `:397` is `public`, is what `run:315`
calls, and routes **every** exception into `errorText` at `:411` through the same
`exceptionMessage` the dialog arm uses. So the error strings measured here are the strings
the menu row would have shown, and nothing is drawn. `tools/avi_reader_reference.js` is in
`fiji_locks`' *neither* bucket for that reason.

## 4. The committed cell is three statements in, and the queue was pricing 1,634

`command-effects.tsv:58` is the error arm: `openAndReadHeader:633`'s
`new RandomAccessFile(file, "r")` throwing `FileNotFoundException` on the path the dismisser
supplied, caught at `:308-311`. Not one byte of the RIFF walk ran on the measuring machine.

So the mechanism queue's entry — `AVI_Reader's RIFF demuxer`, declared at #500, retired
inside the same ticket, re-declared at #507 — was pricing the row at a thousand lines its own
evidence never reached. And `mechanism-reach.tsv` had its second-narrowest `name` reading on
it, `2 / 422` — behind only `the JVM's own property table`'s 1, and ahead of
`java.awt.print.PrinterJob`'s 7 — which says that almost nothing in ij1 calls
`openAndReadHeader`. That reading was true at every declaration and **it still could not say
which arm of the method a click takes**. A `(class, method)` site is a method, and a method
is not one thing. That is the eighth distinct way this repository has recorded for a
mechanism filing to be wrong, and the first about granularity rather than about identity.

The first draft of this section, and of `mechanism_reach`'s own ledger paragraph for #637,
both called `2 / 422` *the narrowest* — a claim about the whole table read off one row of it,
written twice in two files on the same day. `the JVM's own property table` has read `name 1`
since #596 and sits four lines above this entry in the same `.tsv`.

## 5. `exceptionMessage` is paid in halves, and the second half is paid twice over

```java
if (e.getClass() == Exception.class)    //for "home-built" exceptions: message only
    msg = e.getMessage();                                                      :1482
else
    msg = e + "\n" + e.getStackTrace()[0]+"\n"+e.getStackTrace()[1];           :1484
```

Seven of ij1's nine home-built `throw new Exception(...)` sites have a specimen in the
`error` group, and **all seven reproduce character for character**. The other arm cannot:

| what                            | ij1                                            | PyFiji                       |
| ------------------------------- | ---------------------------------------------- | ---------------------------- |
| `Throwable.toString()`'s class  | `java.io.FileNotFoundException`                | the same, from a table        |
| the path                        | the same                                       | the same                      |
| the parenthesised OS text       | `(The system cannot find the file specified)`  | `(No such file or directory)` |
| `getStackTrace()[0]` and `[1]`  | `java.io.RandomAccessFile.open0(Native Method)` and `open(RandomAccessFile.java:316)` | **absent** |

The frames were expected — `open0` is a JNI entry point and `316` is a line number inside a
JDK build, so `avi_reader.JAVA_FRAMES_ABSENT` had been written down before the measurement.
**The parenthesis was not.** A first draft of that docstring said in as many words that
*Python's `FileNotFoundError` carries the same parenthesised OS text Java's does on this
platform*; it does not. Java reads Win32's `FormatMessage` and CPython reads the C library's
POSIX `strerror` for the same `errno`, on the same machine for the same file.
`avi_reader.OS_TEXT_DIVERGES` is that, and it is a measurement correcting a reading about the
*runtime* rather than about ij1 — the same shape as #635's JPEG quantisation tables, one
layer further down.

**What would overturn it**: a measurement of the JDK's own formatting over several `winerror`
values showing that its trim of `FormatMessage`'s trailing full stop is a rule rather than a
coincidence. `ctypes.FormatError(2)` returns the Win32 text *with* a full stop and ij1's
string has none, so reproducing it today would be a guess about a Windows API wearing a
citation about ij1. The `error` group of `tools/avi_reader_reference.js` is where that
measurement would be taken.

## 6. Two defects in ij1, reproduced rather than repaired (ADR 0005)

### `Y422_COMPRESSION` and `UYNV_COMPRESSION` hold each other's values

```java
private final static int   Y422_COMPRESSION  = 0x564E5955; //'Y422' -another name for of UYVY
private final static int   UYNV_COMPRESSION  = 0x32323459; //'UYNV' -another name for of UYVY
```

Little-endian, `0x564E5955` spells **UYNV** and `0x32323459` spells **Y422**. Two
consecutive lines, each with the other's value, each with a comment agreeing with its name
and disagreeing with its number.

It is not inert. `:1021` is `case UYNV_COMPRESSION:` and `Y422_COMPRESSION` is the **one
compression constant of the twenty-eight that reaches no `case` label at all**. So the
behaviour is the reverse of what the table reads as: a file tagged `Y422` is decoded as UYVY,
and a file tagged `UYNV` is refused as an unsupported compression. Both halves are measured —
the `y422` row comes back `OK` with `dataCompression=0x59565955`, and the `uynv` row comes
back `NULL` with *"Unsupported compression: 564e5955 'UYNV'"*.

**Found by the test that reads both halves**, which is #636's lesson arriving on the next
class along: `test_every_four_character_code_is_the_int_ij1_spells_in_hex` reads ij1's hex
literal and ij1's own comment and requires them to agree, over all 36 pairs. Exactly two
disagree, and the test requires the disagreeing set to be those two rather than exempting
them.

### `Convert to Grayscale` on a 16-bit movie reads past its own scan line

`readFixedLengthFrame:1228` sends every `convertToGray` frame that is not 8-bit to
`unpackGray`, and `unpackGray:1253-1256` reads **three bytes per pixel whatever `biBitCount`
says**. A `'Y16 '` movie has two. Measured on the `y16/convert` row:
`java.lang.ArrayIndexOutOfBoundsException: 48` at `AVI_Reader.java:1253` for a 48-byte frame,
`makeStack` returns null, and the dialog would have shown a JDK stack trace. The same file
with the box unticked reads perfectly.

The index is the **array's length**, not the last index the loop wanted, because ij1 reads
one byte at a time and the JVM names the first that is out of bounds. A first draft of the
port said 50 and the reference said 48.

## 7. `setFramesPerSecond` runs after every label has been made

```java
if (dwMicroSecPerFrame<1000 && dwStreamRate>0)
    dwMicroSecPerFrame = (int)(dwStreamScale*1e6/dwStreamRate);                :1434-1435
if (dwMicroSecPerFrame>=1000) imp.getCalibration().fps = 1e6/dwMicroSecPerFrame;  :1436-1437
```

`run:338` is its only caller and `makeStack` never calls it, so a file whose AVI header says
zero microseconds per frame gets its rate from the *stream* header — and every slice label
was built from the old value. The `ratefps` specimen is that case: labels `0.00 s|0.00 s`,
`fps` 25, and the field reading 40000 afterwards.

A transcription that computed the rate before labelling would agree about `fps` and differ
about both labels. That is a compensating pair no pixel digest would catch, and it is why the
table carries `labels` as a column of its own.

## 8. What the arithmetic actually is, in four lines worth keeping

- **The frame's width comes from `avih` and its height from the `BITMAPINFOHEADER`**
  (`:1123-1124`, `:468`, `:473`). The pair is not symmetric, `biWidth` and `dwHeight` are used
  for nothing but log lines, and every specimen here has them equal — so this is a reading and
  the comment in `get_height` says so.
- **`'00db' + (streamNumber<<8)`** (`:839`). Little-endian, so the addition lands on the
  *second* character and stream 1 is `'01db'` and not `'00dc'`. The `audiofirst` specimen is
  the proof: an `'auds'` stream in front returns false from `readContents:757`, bumps
  `streamNumber`, and the video chunks really are `'01db'`.
- **A 32-bit frame's fourth byte is read past and the alpha is forced to `0xff`** (`:1289-1290`).
  The `rgb32` specimen stores `0x7f` there, so a transcription that passed it through would
  agree with ij1 on every other row and fail that one.
- **`idx1` offsets are relative to the file *or* to the `'movi'` fourcc, and ij1 finds out by
  looking** (`:929-945`): it seeks each candidate and keeps the one whose four bytes equal the
  entry's own `dwChunkId`. A file written neither way returns with no frames rather than
  throwing.

## 9. What is still refused, with a price on each

`avi_reader.ARM_GAPS`, five entries, each raised where ij1 branches to it:

| arm           | what it is                                             | specimen                       |
| ------------- | ------------------------------------------------------ | ------------------------------ |
| `imageio`     | `readCompressedFrame:1174`'s `ImageIO.read`, plus the MJPG Huffman splice at `:1616` | 22 rows, measured |
| `yuv`         | six `case` groups and 120 lines of `unpack`/`unpackPlanarImage` | 8 rows, measured |
| `avi2index`   | `readAvi2Index:845-911`, the `'indx'`/`'ix00'` pair      | **none** — see below           |
| `oversized`   | `readAVIX`, `isOversizedAvi1` and the `FOUR_GB` arithmetic | **none** — four gigabytes of AVI |
| `hyperstack`  | `VirtualStack.translate`, which `:438` calls            | identity on every row here     |

The `avi2index` arm has no specimen **and this repository cannot make one**: ij1's own
`AVI_Writer` writes an `'indx'` at `:150-155` and then overwrites its four signature bytes
with `'JUNK'` at `:426-432`, leaving the payload behind — which `avi-writer-rows.md` already
records from the writer's side. So every AVI this tree can produce has an `'idx1'` and none
has a readable `'indx'`, and the arm would be transcribed blind.

## 10. One departure from ij1's control flow, in the direction of saying so

`run:308` and `makeStack:410` are `catch (Exception e)`. A literal transcription would
**swallow a `NotTranscribed`** and turn a refusal into a logged error that looks like ij1's
own — a false green a reader would have to run the row to notice. Both clauses re-raise
`NotTranscribed` first and catch everything else, and both say so in their docstrings. It is
the same argument `ij1/avi_writer.py` makes about its own `catch`, from the other side.

`makeStack:407`'s `catch (OutOfMemoryError e)` is **not** transcribed, and that is a different
reason: Java's heap is bounded by `-Xmx` and raises before the OS is asked, where CPython asks
the OS and a 64-bit host answers until it swaps. The branch would be dead code with a
citation.

## 11. The other two doors into `AVI_Reader`, re-filed rather than wired

#637's fourth item. `File ▸ Import ▸ AVI...` is not the only way ij1 reaches this class, and
both of the others were refusing with a sentence this ticket made **false**.

| door | ij1 | before #637 | after |
| --- | --- | --- | --- |
| `File ▸ Open...` on a `.avi` | `Opener.openImage`'s `case AVI:` (`Opener.java:367-371`) | `AVI` is in `READER_TYPES` and not in `TRANSCRIBED_TYPES`; the derived message said *"PyFiji has no reader for"* | still refuses, **named**: the reader exists, the door's five statements do not |
| a drop on the toolbar's right edge | `IJ.run("AVI...", "open=[...] use")` (`DragAndDrop.java:186-187`) | *"PyFiji has no AVI reader"* | still refuses, **named**: `executer.run_with_options` is one statement away |

**Neither is blocked by a missing transcription any more, and that is the whole finding.**
`executer.run_with_options` has been `IJ.run(String,String)` since it was written, and
`avi_reader.run` reads `Macro.getOptions` at `:300-302` and `show_dialog` reads the
option string off the dialog it builds — which is the arm
`avi-reader-reference.tsv` measured. The drag-and-drop arm is therefore one statement long
and the `Opener` arm is five, and both are left for their own ticket for the same reason:
the evidence in this tree grades `makeStack`, which is the door **below** both of them.
`command-effects.tsv` has no `File ▸ Open...` on an AVI and no right-edge drop at all, so
either wiring would be ADR 0012's guess wearing a citation — a short guess, but a guess
about a *different row*, and `classify_row` asks what a click reaches per row.

**What a sentence like that costs when it goes stale, and what caught it.**
`tests/test_drag_and_drop.py` pinned that arm by quoting it, `match="PyFiji has no AVI
reader"`, and the quotation was chosen in the first place because a mutation survivor had
shown that matching on `"AVI"` alone agreed for the wrong reason. So the phrase was
*hardened* against one failure and left exposed to the other: a pin that quotes a refusal is
a second copy of its reason, and it goes stale on the day the reason does. Nothing in this
tree found it — `claim_audit` is green on it, because `AVI_Reader` is not one of the class
names that sentence spells, and `port_barrier` cannot see a module's prose at all. **It was
found by re-reading the ticket's own fourth item**, which is the weakest instrument there is.
