# `ij.plugin.filter.AVI_Writer` — one row, one chooser, and 631 lines of bytes under it

[#410](https://github.com/aseeber/PyFiji/issues/410). `File ▸ Save As ▸ AVI... `
(`IJ_Props.txt`'s `save08`), measured by ij1 under `jjs -cp ij-1.54p.jar` with no Fiji
running, no window shown and no preference file read.

    .venv/Scripts/python.exe tools/avi_writer_survey.py --write-synth
    .venv/Scripts/python.exe tools/avi_writer_survey.py --measure
    .venv/Scripts/python.exe tools/avi_writer_survey.py --compare

**34 calls, 88 graded cells over 11 of them, 23 gated, and every ungated byte agrees.**
The reference is `docs/wayfinder/avi-writer-reference.tsv`; the witness cells `--measure`
refuses on are `docs/wayfinder/avi-writer-env.tsv`. The port is `src/pyfiji/ij1/avi_writer.py`
and the tests are `tests/test_avi_writer.py`, 87 of them.

## 1. The row's answer, and why the class's is a different answer

The row is `NeedsMechanism` on **`ij.io.SaveDialog`** — the twelfth row of `File ▸ Save As`
to name that chooser, after the eleven `ij.plugin.filter.Writer` has named since
[#449](https://github.com/aseeber/PyFiji/issues/449). `run:94-113` asks twice:

    if (!showDialog(imp)) return;                                          :95
    SaveDialog sd = new SaveDialog("Save as AVI...", imp.getTitle(), ".avi");   :96

The first is a `GenericDialog` with one `addChoice` and one `addNumericField` — widgets this
port has — and `avi_writer.show_dialog` is its arithmetic. The second is the AWT file
chooser, and it is the whole of what the row waits on.

**The class's answer is the opposite of the row's, and no pin in this tree can tell them
apart.** `writeImage(imp, path, compression, jpegQuality)` (`:139-439`) is `public`, takes
the path the chooser would have produced, and is the entire file format. Every byte of it is
transcribed and graded: the RIFF nesting, the `avih`/`strh`/`strf` headers, the palette, the
`indx` index-of-indices, the frames and the `idx1` index. So the row moved one bucket and the
class moved all the way, and `command_survey`'s queue counts the first.

Two arms of `writeImage` are refused rather than built, and both are named at the statement:

| arm | the gap | why |
| --- | --- | --- |
| PNG and JPEG frames | `javax.imageio`'s encoders (`writeCompressedFrame:530-539`) | the frame bytes are the JDK's, not ij1's |
| composite / hyperstack / overlay | `ImagePlus.setPositionWithoutUpdate` and `ColorProcessor(imp.getImage())` (`:337-351`) | ij1 renders the *drawn* image through AWT |

The compressed arms are **measured** — length and digest for all 22 calls — so the refusal
stands on a recorded difference rather than on an assertion, and `--compare` checks that
PyFiji *raises* on exactly those rows. A gated row that silently produced bytes would be a
port claiming an encoder it does not have.

## 2. The `indx` chunk is unwritten rather than erased, and 24 bytes of it survive

`:283-298` always writes an AVI-2 `indx` index-of-indices and then a `JUNK` pad out to
`endHeadPointer`. A file small enough not to need that index — which is every file under
about 0.9 GB, and therefore every file anybody is likely to write — reaches `:427-432`:

    raFile.seek(pointer2indx);
    writeString("JUNK");        // overwrite 'indx'
    chunkSizeHere();
    raFile.seek(endHeadPointer);
    chunkEndWriteSize();

Four bytes of signature and four of size. **Nothing zeroes the payload.** Measured, out of
the `trailer` column of every one of the 34 rows:

    strn ....  "ImageJ AVI     \0"
    4a554e4b   'JUNK', where 'indx' was
    ec0a0000   the new size
    04 00      wLongsPerEntry = 4          <- the old indx payload, still there
    00 00      bIndexSubType, bIndexType
    00000000   nEntriesInUse
    30306462   '00db'                      <- the frame fourcc, inside a padding chunk
    00 x12     dwReserved[3]
    4a554e4b   'JUNK' again, 16 bytes on   <- :295's own header, now inside the padding
    ...        2798 zeros

It is harmless — a `JUNK` chunk means *skip me* and every reader does — and a transcription
that wrote zeros there would differ from ij1 in bytes nobody would think to look at. The
`00db`/`00dc` in it tracks the compression, so the residue is not even constant.

`test_the_indx_chunks_payload_outlives_the_chunk` reads it back out of the committed cell,
and the `the unwritten indx erased as well` mutant — `_unwrite_main_index` zeroing those 24
bytes the way a reader would assume it does — moves **22 of 88** cells.

## 3. The two frame-rate fields disagree by construction below 1.5 fps

`getFrameRate:565-571` is the calibration's `fps`, then `Animator.getFrameRate()`, then a
floor at 0.5. The header then writes that number **twice, in two different units**:

    :190   int microSecPerFrame = (int)Math.round((1.0/getFrameRate(imp))*1.0e6);
    :237   writeInt(1);                                   // dwScale
    :238   writeInt((int)Math.round(getFrameRate(imp)));  // dwRate

`dwScale`/`dwRate` is a rational and `dwRate` is an integer, so at half a frame per second
the `avih` says 2,000,000 µs per frame and the `strh` says **1 frame per second**. Measured,
`slow8` (fps 0.2, clamped to 0.5):

| field | offset | value |
| --- | --: | --: |
| `dwMicroSecPerFrame` | 32 | 2,000,000 |
| `dwScale` | 128 | 1 |
| `dwRate` | 132 | 1 |

Every rate under 1.5 fps lands on 1 or 2 in `dwRate` while `dwMicroSecPerFrame` keeps the
real interval. Nothing above `getFrameRate` protects it: the clamp's job is to stop a
division by zero at `:190`, and it has no opinion about `:238`.

**And `<=` against `<` at `:569` is an equivalent mutation.** The body is `rate = 0.5`, so at
exactly 0.5 both spellings assign the value the variable already holds; no specimen can
separate them and adding one at 0.5 would not either. What the reference *can* separate is
the clamp against its absence, which moves **2 of 88** cells — `slow8`'s `hdr` and its `md5`,
and not its `bytes`, because a movie can claim the wrong frame rate without changing size by
one byte.

## 4. Every frame of a 16- or 32-bit movie is windowed by frame 1

`writeByteFrame:490` is `ip.convertToByte(true)` — scaling by the *processor's* display
range — and the processor came from `ImageStack.getProcessor`, which passes the stack's
`min`/`max`. Those were written once, by `addSlice`, from the **first** slice
(`ImageStack.java:115-119`). So a 16-bit stack whose slices climb is not auto-windowed per
frame; it is windowed by frame 1 and everything above that clips to 255.

`s16`'s three slices are 1000 apart and it is in the reference for this. The claim is
asserted against the stack rather than against the file
(`test_a_sixteen_bit_movie_is_windowed_by_frame_one`), because it is a claim about *which*
range and the file only shows the result.

## 5. The palette's byte order is observable on one specimen of eleven

`writeLUT:550-563` writes `4*256` bytes of **blue, green, red, zero** — Windows' order — and
the array is always 1024 bytes however small `mapSize` is, so a 16-entry `IndexColorModel`
writes 64 bytes of colour and 960 of nothing.

Swapping `:556` with `:558` — red first — moves **2 of 88** cells, and both are `map8`'s.
A grey ramp has `r == g == b`, so the swap is invisible on nine of the eleven specimens, the
*inverted* ramp included. `map8` exists because of that: without a specimen carrying a
genuine colour LUT, the byte order of the palette is untested and the test suite would say
so with a green tick.

Two further readings ride with it:

* **`getCurrentColorModel` is `if (cm==null) makeDefaultColorModel(); return cm;`**
  (`ImageProcessor.java:180-183`), so a 16-bit and a 32-bit movie write the same grey ramp an
  8-bit one with no palette does. `g8`, `q8`, `one8`, `s16` and `f32` share one `lut` digest,
  `25d8e508124e9a619a2feda7f449b1c5`, and two of the five are not 8-bit.
* **`writeLUT` is skipped whenever `bytesPerPixel` is 3**, which includes every JPEG file
  regardless of pixel type (`:180`). So the same 8-bit stack saved uncompressed carries a
  palette and saved as MJPG does not, and `biClrUsed` goes 256 to 0 with it.

## 6. What the reference is, and why `md5` is the column that cannot be satisfied piecemeal

`endHeadPointer` is `4096+((nAvixChunksEstimate*16+1000)/1024)*1024` (`:195`) and the
estimate is 0 for every specimen here — the `(1000)/1024` is **integer** division — so the
reserved header region is exactly 4096 bytes on all of them. Inside it the palette, when
written, is a fixed 1024 bytes at offset 212. Four columns therefore tile the file:

    hdr      [0, 212)          RIFF, avih, strh and the 40-byte BITMAPINFOHEADER
    lut      [212, 1236)       writeLUT's 4*256 bytes, or `-` when bytesPerPixel==3
    trailer  [212+lutLen, 4096)  'strn', the 'indx'-overwritten-by-'JUNK' region, padding
    body     [4096, EOF)       LIST 'movi', the frames, and 'idx1'

and `md5` is taken over the whole file, so getting three of the four right does not make a
row agree. The three hex columns are run-length encoded (`xx`, or `xx*n` for a run of four or
more), which is what makes a 4 KiB file with a 2.8 KiB zero pad fit in a table cell and still
be readable by a person — `test_the_indx_chunks_payload_outlives_the_chunk` decodes one by
hand.

Eleven specimens, chosen for the decisions they separate:

| name | bits | w×h×z | palette | fps | what it is for |
| --- | --: | --- | --- | --: | --- |
| `g8` | 8 | 5×4×3 | ramp | 0 | `linePad` 3, and the `Animator` default |
| `q8` | 8 | 4×3×2 | ramp | 7.5 | `linePad` 0 |
| `inv8` | 8 | 5×4×2 | inverted | 0 | a non-default palette that is still grey |
| `map8` | 8 | 5×4×2 | 16 entries | 0 | `:555`'s false arm, and the only colour LUT |
| `one8` | 8 | 5×4×1 | ramp | 0 | `:352`'s `zDim==1` ternary |
| `s16` | 16 | 5×4×3 | — | 0 | `convertToByte(true)` over a stack range |
| `f32` | 32 | 5×4×2 | — | 0 | the same, through `FloatProcessor.getMin` |
| `rgb` | 24 | 5×4×2 | — | 0 | `writeRGBFrame`, `linePad` 1 |
| `qrgb` | 24 | 4×3×2 | — | 3 | `writeRGBFrame`, `linePad` 0 |
| `slow8` | 8 | 4×4×2 | ramp | 0.2 | the clamp, and §3 |
| `fast8` | 8 | 4×4×2 | ramp | 100 | the other end of `dwRate` |

plus a `bogus` call that asks for compression `7` and gets ij1's own
`IllegalArgumentException: Unsupported Compression 0x7` (`:141-142`) — the one statement of
`writeImage` above the file that can refuse.

## 7. The mutation pass, and the mutant that survives

Six one-decision changes, applied to the shipped module and scored by the shipped
comparison. **Every figure is read off `tests/test_avi_writer.py` and none off a probe** —
[#195](https://github.com/aseeber/PyFiji/issues/195)'s rule and
[#338](https://github.com/aseeber/PyFiji/issues/338)'s restatement of it.

| mutant | cells moved, of 88 |
| --- | --: |
| the unwritten `indx` erased as well | 22 |
| byte frames written top row first | 18 |
| rgb triplets written in RGB order | 4 |
| the frame rate not clamped at all | 2 |
| lut written red-first | 2 |
| chunks not padded to an even boundary | **0** |

**The last one moving nothing is a measurement rather than a coverage hole.**
`chunkEndWriteSize:459` rounds the file pointer up to an even byte, and no chunk any of these
eleven specimens writes ends on an odd one: `frameDataSize` is
`(bytesPerPixel*xDim+linePad)*yDim`, the pad exists precisely to make
`bytesPerPixel*xDim+linePad` a multiple of four, and every header field is a whole number of
4-byte words. The statement is unreachable by construction on the uncompressed arm — it
exists for the compressed one, where a PNG or JPEG frame can be any length — **and the
compressed arm is the one this port refuses.** So the surviving mutant measures exactly where
the two absences meet, and it is left in the table rather than removed from it.

`rgb triplets written in RGB order` scoring 4 rather than 8 is the same shape one specimen
smaller: `rgb` and `qrgb` each move `body` and `md5`, and nothing else in the file mentions a
colour.

## 8. What is deliberately not here

* **`getBufferedImage` (`:541-546`) and the `RaOutputStream` inner class (`:612-630`).**
  Both are `javax.imageio`'s side of the compressed arm, and `_write_compressed_frame`
  refuses one statement above them.
* **`IJ.showProgress`/`IJ.showStatus` (`:332-334`, `:436`) and `imp.startTiming()` (`:150`).**
  No byte of the file depends on any of them.
* **The virtual-stack guard, `run:101-104`.** It is above the chooser and below the
  `GenericDialog`, and `imp.getOriginalFileInfo()` on a stack this port can hold is `None`,
  so the branch is dead. Read, not built.
* **`writeMainIndxEntry` is transcribed and unmeasured.** It needs a `movi` list over 950 MiB
  and no in-memory specimen reaches one. Its other half, `_unwrite_main_index`, runs on every
  file — which is §2.

## 9. One deliberate difference

ij1 writes through a `RandomAccessFile` and seeks backwards eleven times to fill in chunk
sizes it did not know when it wrote the header. `avi_writer._Random` is that access pattern
over a `bytearray`, and the whole buffer is written to the path once at the end. The
difference shows in exactly one situation: an `IOException` part way through leaves ij1 a
truncated `.avi` and leaves this nothing at all.

**The one rule that had to be got right is that a seek past the end lengthens nothing.**
`chunkEndWriteSize` ends every chunk by seeking to an even position; on the outermost one
there is nothing after it, so a buffer that grew on the seek would hand back a file one byte
longer than ij1's — and the `bytes` column would have said so on every odd-length row.
`test_a_seek_past_the_end_does_not_lengthen_the_buffer` is that rule on its own.

## 10. And a correction one module over

`ij1/writer.py` said, of the two rows of `File ▸ Save As` it does not back, that they *"are
`stack_writer`'s and `avi_reader`'s and name different mechanisms entirely"*. `AVI... ` is
`ij.plugin.filter.AVI_Writer`'s, not the reader's — the reader's row is
`File ▸ Import ▸ AVI...` with no trailing space and its gap is
`IJ.getDirectory("downloads")`. So the clause was true of the reader and false of the writer,
and the sentence that undercounted this chooser's queue was the one asserting the opposite.
Twelve rows, not eleven.
