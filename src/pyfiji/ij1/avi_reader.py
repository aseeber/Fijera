"""TRANSCRIPTION — ij/plugin/AVI_Reader.java, `File > Import > AVI...`.

**1,634 lines — the largest class of the seven this submenu's ticket touched — and the
dialog in front of them is 56 of them.** From
[#331](https://github.com/aseeber/PyFiji/issues/331) to
[#500](https://github.com/aseeber/PyFiji/issues/500) the row did not reach the demuxer
*or* the dialog, because the dialog's second statement asked for a directory PyFiji could
not name:

    if (path==null || path.length()==0)                                            :512
        path = Prefs.get(PATH_KEY, IJ.getDir("downloads")+"movie.avi");            :513

`path` is `arg` (`:303`), and every menu row's argument is `""` — the props entry
(`import11`) is a bare class name. **Java evaluates that second argument before it calls
`Prefs.get`**, so `IJ.getDir("downloads")` runs on every invocation of this row whether
the `avi.reader.path` preference exists or not.

#500 built that arm, and **this module's own prediction of what would happen next was
exact**: *"Build it and the next absence is the demuxer."* `show_dialog` is transcribed
whole below and needed nothing PyFiji lacks but the `Recorder` flag every dialog in this
tree already names, so the refusal travelled all 56 lines and landed on `run`'s `:307`.
What the prediction did not say — and what is worth keeping — is that *a mechanism in
front of a dialog hides whether the dialog is buildable*: this row looked like a 1,634-line
wall with a one-line gate, and it is a 56-line dialog, a one-line gate and a 1,578-line
wall. Nothing in the tree could have told the two apart while the gate was shut, which is
`docs/wayfinder/empty-cells.tsv`'s argument arriving at a refusal rather than at a cell.

THE WALL IS BUILT, AND IT NEEDED A REFERENCE BEFORE IT NEEDED A TRANSCRIBER
===========================================================================
[#637](https://github.com/aseeber/PyFiji/issues/637). `docs/wayfinder/
avi-reader-reference.tsv` is **76 rows measured under `jjs`** with no Fiji running and no
window shown, over **64 AVI files this repository now holds** where it held none: 33 written
by ij1's own `ij.plugin.filter.AVI_Writer`, 16 assembled byte by byte for the layouts that
writer never emits, 8 more for the YUV ones, and 7 malformed for the error arms. ADR 0012's
rule is that a transcription with no specimen is a guess wearing a citation, and this class
was the tree's largest worked example of having none.

46 of the 76 are compared on **every column and PyFiji disagrees on none**, including eight
private fields of the reader read back by reflection — `scanLineSize` and `dataTopDown` are
two of them, and they are what makes a *compensating* pair of errors fail rather than cancel.
30 are gated, under two arms with measured prices: `ARM_GAPS["imageio"]` for the compressed
frames and `ARM_GAPS["yuv"]` for the eight YUV layouts.

**THE ROW RUNS ON THE ARM ITS COMMITTED CELL RECORDS, WHICH IS THREE STATEMENTS IN.** See
`CELL_IS_THE_ERROR_ARM` below: the whole of what `command-effects.tsv:58` reached is
`:632-633`'s `new RandomAccessFile` throwing and `:1484` spelling the message. So the queue
entry that priced this row at 1,634 lines was pricing something the cell never ran — and that
table's second-narrowest `name` reading, `2 / 422` on `openAndReadHeader` and behind only
`the JVM's own property table`'s 1, was pointing at the same method the whole time. A site is
a method, and a method is not one thing. (`tools/mechanism_reach.py`'s ledger paragraph and
`docs/wayfinder/avi-reader-rows.md` §4 each called that figure *the narrowest* in a first
draft; the correction is recorded in both.)

TWO DEFECTS IN ij1 FOUND BY MEASURING WHAT IT DOES
===================================================
Neither is repaired — [ADR 0005](../../../docs/adr/0005-divergences.md).

1. **`:165-166` hold each other's values.** `Y422_COMPRESSION` is `0x564E5955`, which spells
   `UYNV`, and `UYNV_COMPRESSION` is `0x32323459`, which spells `Y422`. Only the second
   reaches a `case` label, so a file tagged `Y422` is decoded and a file tagged `UYNV` — ij1's
   own comment calls it another name for the same thing — is refused as unsupported. Found by
   the test that reads ij1's hex and ij1's comment and requires them to agree, which is #636's
   lesson arriving on the next class along.
2. **`Convert to Grayscale` on a 16-bit movie walks off its own scan line.** `:1228` sends
   every non-8-bit `convertToGray` frame to `unpackGray`, which reads three bytes per pixel
   whatever `biBitCount` says. Measured: `ArrayIndexOutOfBoundsException: 48` at `:1253`, and
   `makeStack` returns null.

THE CELL, AND WHY EVEN THE ERROR PATH HAS NO FAITHFUL FORM
==========================================================
`docs/wayfinder/command-effects.tsv:58`, both specimens:

    outcome=OK   wins=Results>Results|Log
    log=none>AVI Reader: An error occurred reading the AVI file.
        java.io.FileNotFoundException: <home>/...
        java.io.RandomAccessFile.open0(Native Method)
        java.io.RandomAccessFile.open(RandomAccessFile.java:316)

The reference's `path=` key is `open=`/`avi=` here (`:507-510` rewrites it) and never
matched, so the run used whatever `avi.reader.path` held on the measuring machine — a
`<home>` path the redaction pass collapsed (`docs/wayfinder/command-effects.md:595-596`) —
`openAndReadHeader` threw `FileNotFoundException` at `new RandomAccessFile` (`:633`), and
`exceptionMessage` (`:1479-1486`) built the message as

    e + "\\n" + e.getStackTrace()[0] + "\\n" + e.getStackTrace()[1]

**Those last two lines are JVM stack frames of the JDK's own native file open, and nothing
transcribed in Python can produce them.** `open0(Native Method)` is not a fact about ij1 at
all. So this cell is *unanswerable* in the sense `tests/test_gel_analyzer.py` counts, and
that reading survives #500 unchanged: paying the `downloads` arm moved the row 56
statements and did not make its recorded observable reproducible.

**It also explains why that cell has no `prefs=` term where `File ▸ Save As ▸ Image
Sequence... `'s has one.** Both rows write a preference in their dialog — `:534` here,
`StackWriter:209` there — and both writes ran. The difference is that the measuring
machine already held `avi.reader.path`, so `Prefs.set` wrote back what was there and the
snapshot saw nothing move; it held no `save.sequence.dir`, so that one shows as `+`.
A preference write is invisible to this instrument exactly when the preference already
agrees, which is a property of the machine and not of the row.

WHAT A FAITHFUL FORM NEEDED, AND WHICH PARTS OF IT ARE PAID
============================================================
~~The demuxer: a RIFF chunk walk, `BITMAPINFOHEADER`, the AVI-2 `indx`/`ix00` indices, eight
uncompressed pixel layouts and four YUV subsamplings, MJPG with Huffman tables synthesised
(`:1488-1560`), and **no AVI file anywhere in this repository's evidence**~~ — the reference
is the first half of that sentence answered and `ARM_GAPS` is the rest of it named:

    paid     the RIFF walk, 'avih', 'strh', the BITMAPINFOHEADER and its palette, the
             'idx1' index, every uncompressed layout (8-bit with or without a palette,
             'Y800'/'Y8  '/'GREY', 'Y16 '/'MIL ', 24- and 32-bit RGB, top-down and
             bottom-up, padded and unpadded), the grayscale conversion, the vertical flip,
             both halves of the virtual/in-memory fork, readCompressedFrame (JPEG/MJPG/PNG),
             all six YUV layout groups (AYUV, UYVY, YUY2, YVYU, and planar 4:2:0),
             VirtualStack.translate, and the AVI-2 'indx'/'ix00' indices
    refused  the oversized AVI-1 offset rollover

**The half a *click* wants is the virtual one and it is built.** `staticIsVirtual` is `true`
(`:204`), so the *Use Virtual Stack* box is ticked by default and `makeStack:420-421` hands
`this` back as the stack — this class **is** a `VirtualStack`, and `ij1/virtual_stack.py` is
what it extends. The reference's macro arm read the box unticked
(`docs/wayfinder/macro-fork.tsv:58`'s *one arm of two* on the `checkbox` family), so the two
arms are different code and both are driven: `pal8/virtual` and `noindex/virtual` take the
index and the sequential scan respectively, and each must answer the same pixels as its
non-virtual twin.

THE OTHER TWO DOORS, AND A SECOND TABLE FOR THE METHOD BOTH OF THEM GO THROUGH
===============================================================================
[#643](https://github.com/aseeber/PyFiji/issues/643). `File ▸ Import ▸ AVI...` is not the
only way ij1 reaches this class. `Opener.openImage`'s `case AVI:` (`Opener.java:367-371`)
is a `File ▸ Open...` on a `.avi`, and `DragAndDrop.java:186-187` is a drop on the
toolbar's right edge; both are built and both go through **`run`**, which the table above
does not grade at all — it grades `makeStack`, the method `run:315` calls.

`docs/wayfinder/avi-reader-run.tsv` is the second table: **128 rows** over the same 64
specimens, each driven twice at `setVirtual(true)` and `false`, through exactly `Opener`'s
five statements with `displayDialog(false)`. 114 driven, 14 `SKIPPED`, 54 compared on
eighteen columns, 60 gated, **0 disagreeing**. Fourteen of the eighteen columns are things
`makeStack` never produces: the title through `WindowManager.makeUniqueName`, the 16-bit
display range `:336-337` resets, the frame rate the private `setFramesPerSecond` computes,
and the two `FileInfo` fields `:340-341` sets.

**It found that `run`'s success arm had never executed.** `command-effects.tsv:58` is the
error arm and returns at `:310`, thirty-five lines above the method's last statement at
`:345`, so `:335` and
`:339-342` were transcribed with correct citations and run by nothing; both were wrong, and
`_image_plus_for`'s virtual arm was dropping the palette besides. `run`'s own docstring has
the three. A transcription whose only exercised path returns early is a transcription
nothing has read.
"""
from __future__ import annotations

import math
import pathlib

import numpy as np

from pyfiji.ij1 import generic_dialog, image_plus, image_stack, prefs
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import FONT10, IJ, add_separator, d2s
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.virtual_stack import VirtualStack


def _fourcc(s: str) -> int:
    """One of `AVI_Reader.java:118-186`'s four-character codes, as the int ij1 spells in hex.

    ij1 writes each of them twice — `0x5453494c` and `//'LIST'` — and the two halves are a
    pair that can drift, which is the shape
    [#636](https://github.com/aseeber/PyFiji/issues/636) found in a `TextRoi` constructor
    written out twice 400 lines apart. So this port spells the **characters** and
    `tests/test_avi_reader.py` reads ij1's hex literals out of `build/ij1src` and requires
    every one of them to equal what this function answers for the comment beside it: both
    halves read, neither restated.
    """
    return int.from_bytes(s.encode("latin-1"), "little")


# `AVI_Reader.java:118-152` — RIFF structure.
FOURCC_RIFF = _fourcc("RIFF")                                 # :136
FOURCC_AVI = _fourcc("AVI ")                                  # :137
FOURCC_AVIX = _fourcc("AVIX")                                 # :138
FOURCC_indx = _fourcc("indx")                                 # :139
FOURCC_idx1 = _fourcc("idx1")                                 # :140
FOURCC_LIST = _fourcc("LIST")                                 # :141
FOURCC_hdrl = _fourcc("hdrl")                                 # :142
FOURCC_avih = _fourcc("avih")                                 # :143
FOURCC_strl = _fourcc("strl")                                 # :144
FOURCC_strh = _fourcc("strh")                                 # :145
FOURCC_strf = _fourcc("strf")                                 # :146
FOURCC_movi = _fourcc("movi")                                 # :147
FOURCC_rec = _fourcc("rec ")                                  # :148
FOURCC_JUNK = _fourcc("JUNK")                                 # :149
FOURCC_vids = _fourcc("vids")                                 # :150
FOURCC_00db = _fourcc("00db")                                 # :151
FOURCC_00dc = _fourcc("00dc")                                 # :152

#: AVI-2 sub-index `readAvi2Index` follows an `indx` entry to.
FOURCC_ix00 = _fourcc("ix00")                                 # AVI_Reader.java:138

# `:154-186` — the compression four-character codes, in ij1's own order and grouping.
NO_COMPRESSION = 0                                            # :155
NO_COMPRESSION_RGB = _fourcc("RGB ")                          # :156
NO_COMPRESSION_RAW = _fourcc("RAW ")                          # :157
NO_COMPRESSION_Y800 = _fourcc("Y800")                         # :158
NO_COMPRESSION_Y8 = _fourcc("Y8  ")                           # :159
NO_COMPRESSION_GREY = _fourcc("GREY")                         # :160
NO_COMPRESSION_Y16 = _fourcc("Y16 ")                          # :161
NO_COMPRESSION_MIL = _fourcc("MIL ")                          # :162
AYUV_COMPRESSION = _fourcc("AYUV")                            # :163
UYVY_COMPRESSION = _fourcc("UYVY")                            # :164
#: **`:165-166` HOLD EACH OTHER'S VALUES, AND THE TEST THAT READS BOTH HALVES IS WHAT FOUND
#: IT.** ij1 declares
#:
#:     Y422_COMPRESSION = 0x564E5955; //'Y422' -another name for of UYVY      :165
#:     UYNV_COMPRESSION = 0x32323459; //'UYNV' -another name for of UYVY      :166
#:
#: and little-endian, `0x564E5955` spells **UYNV** while `0x32323459` spells **Y422**. The
#: names and the comments are swapped against the values, in a pair of lines written one
#: after the other.
#:
#: **It is not inert, because only one of the two reaches a `case` label.** `:1021` is
#: `case UYNV_COMPRESSION:` and `Y422_COMPRESSION` appears nowhere in the switch -- the only
#: compression constant of the twenty-eight that does not. So the *behaviour* is the reverse
#: of what the table reads as: a file tagged `'Y422'` is decoded as UYVY, and a file tagged
#: `'UYNV'` -- which ij1's own comment calls another name for the same thing -- is refused as
#: an unsupported compression. Measured, both ways: the `y422` row of
#: `docs/wayfinder/avi-reader-reference.tsv` comes back `OK` with
#: `dataCompression=0x59565955`, and the `uynv` row comes back `NULL` with
#: *"Unsupported compression: 564e5955 'UYNV'"*.
#:
#: Reproduced rather than repaired -- [ADR 0005](../../../docs/adr/0005-divergences.md) --
#: so these two lines carry ij1's **values** under ij1's names, spelled as the characters
#: those values really are.
Y422_COMPRESSION = _fourcc("UYNV")                            # :165, declared //'Y422'
UYNV_COMPRESSION = _fourcc("Y422")                            # :166, declared //'UYNV'
CYUV_COMPRESSION = _fourcc("cyuv")                            # :167
V422_COMPRESSION = _fourcc("V422")                            # :168
YUY2_COMPRESSION = _fourcc("YUY2")                            # :169
YUNV_COMPRESSION = _fourcc("YUNV")                            # :170
YUYV_COMPRESSION = _fourcc("YUYV")                            # :171
YVYU_COMPRESSION = _fourcc("YVYU")                            # :172
I420_COMPRESSION = _fourcc("I420")                            # :174
IYUV_COMPRESSION = _fourcc("IYUV")                            # :175
YV12_COMPRESSION = _fourcc("YV12")                            # :176
NV12_COMPRESSION = _fourcc("NV12")                            # :177
NV21_COMPRESSION = _fourcc("NV21")                            # :178
JPEG_COMPRESSION = _fourcc("jpeg")                            # :180
JPEG_COMPRESSION2 = _fourcc("JPEG")                           # :181
JPEG_COMPRESSION3 = 0x04                                      # :182 — BI_JPEG
MJPG_COMPRESSION = _fourcc("MJPG")                            # :183
PNG_COMPRESSION = _fourcc("png ")                             # :184
PNG_COMPRESSION2 = _fourcc("PNG ")                            # :185
PNG_COMPRESSION3 = 0x05                                       # :186 — BI_PNG

#: The one compression constant of the twenty-eight that reaches no `case` label of
#: `readBitMapInfo:995-1067`, so a file carrying its code takes the `default` arm and is
#: refused as unsupported. **That code is the fourcc `UYNV`** and the constant holding it is
#: named `Y422_COMPRESSION`, for the swap recorded above. Derived from ij1's own source by
#: `tests/test_avi_reader.py` rather than hand-listed here, and measured by the `uynv` row
#: of the reference: a first draft of this tuple had two members and the second was wrong,
#: because `:1030` really is `case YUYV_COMPRESSION:`.
UNUSED_COMPRESSION_CODES = (Y422_COMPRESSION,)

BITMASK24 = 0x10000                                           # :188
SIZE_MASK = 0xFFFFFFFF                                        # :189
FOUR_GB = 0x100000000                                         # :190

AVIF_HASINDEX = 0x00000010                                    # :193
AVIF_MUSTUSEINDEX = 0x00000020                                # :194
AVIF_ISINTERLEAVED = 0x00000100                               # :195

AVI_INDEX_OF_CHUNKS = 0x01                                    # AVI_Reader.java:198
AVI_INDEX_OF_INDEXES = 0x00                                   # AVI_Reader.java:199

#: `private static final String PATH_KEY`, `:207` — the preference this row remembers its
#: last file in, and the key whose *default* refused until
#: [#500](https://github.com/aseeber/PyFiji/issues/500).
#:
#: Derived from `prefs.AVI_READER_PATH` rather than spelled, which is
#: `stack_writer.DIR_KEY`'s shape and arrived for the same reason in the same ticket: the
#: key is in the registry now, and the registry's name carries the leading dot `ijPrefs`
#: stores dotted keys under.
PATH_KEY = prefs.AVI_READER_PATH.name.lstrip(".")

#: `:513`'s file name, appended to the directory the `downloads` arm answers.
#: `prefs.AVI_READER_PATH` is where the two are composed.
DEFAULT_FILE_NAME = "movie.avi"

#: The arm of `IJ.getDirectory` `:513` reaches. `IJ.getDir` is an alias
#: (`IJ.java:1927-1930`), and the title is lower-cased before dispatch (`:1867`), so this
#: is the spelling `ij.NAMED_DIRECTORY_TITLES` carries.
DIRECTORY_ARM = "downloads"

#: `GenericDialog("AVI Reader")`, `:514`'s dialog title, and `error`'s title at `:1476`.
DIALOG_TITLE = "AVI Reader"

#: `exceptionMessage`'s leading sentence, `:1485`. The two lines after it are
#: `e.getStackTrace()[0]` and `[1]` — see the module docstring on why that makes this row's
#: recorded cell unanswerable rather than merely unbuilt.
ERROR_PREFIX = "An error occurred reading the AVI file.\n \n"


#: `staticIsVirtual`, `staticConvertToGray`, `staticFlipVertical` (`:202-204`) — the three
#: dialog parameters that outlive a click, read at `:503-505` and written at `:549-551`,
#: both behind `if (!IJ.isMacro())`. **`staticIsVirtual` is the one with an initialiser**,
#: so a click's *Use Virtual Stack* box is ticked by default and the reference's macro arm
#: read it unticked — `docs/wayfinder/macro-fork.tsv:58`'s *one arm of two*.
STATIC_IS_VIRTUAL = True
STATIC_CONVERT_TO_GRAY = False
STATIC_FLIP_VERTICAL = False

#: `:517`'s message, under the file field. `IJ.font10` and `Color.darkGray` are its other
#: two arguments, the same three-argument `addMessage` `FolderOpener` and `StackWriter` use.
DRAG_AND_DROP_MESSAGE = "drag and drop target"

#: `:528`'s message, under the *Last:* field. Two lines, and the second is indented by
#: three spaces in ij1's literal — which makes it a `MultiLineLabel` rather than a `Label`
#: (`GenericDialog.java:794-795`), so the dialog's height is not a peer's.
LAST_FRAME_NOTE = ("* Leave empty or set to 0 for reading to the end.\n"
                   "   Also accepts e.g. -5 to skip last 5 frames.")

#: The mechanism **a click** on this row waits on, and it is nine lines short of the reader.
#:
#: **Not the `MENU_GAPS` value since [#507](https://github.com/aseeber/PyFiji/issues/507)** —
#: see that declaration for why, and `DEMUXER_SENTENCE` below for what replaced it. Kept,
#: because a click really does stop here and the two-arm reading is the finding; it is just
#: not the reading the queue counts.
#:
#: One sentence, because `tests/test_command_registry.py`'s
#: `test_the_patterns_are_disjoint_over_every_live_refusal` requires exactly one
#: `MECHANISM_NAMES` entry to match a live refusal. **It no longer matches one at all**,
#: because #507 retired `ij.gui.MultiLineLabel` from that table, so this string is now prose
#: rather than vocabulary and `mechanism_named` would answer `None` for it.
#:
#: **[#500](https://github.com/aseeber/PyFiji/issues/500) re-aimed this and the prediction
#: it was re-aimed on turned out to be half right.** This module had written down what
#: would happen when `IJ.getDir("downloads")` was built — *"Build it and the next absence
#: is the demuxer"* — and the demuxer is what the **macro** arm reaches, `DEMUXER_SENTENCE`
#: below. A *click* does not get that far: `:529`'s `addMessage` is a two-line string, so
#: `GenericDialog.addMessage` builds an `ij.gui.MultiLineLabel` rather than a `Label`
#: (`GenericDialog.java:794-795`) and `ij1/generic_dialog.py` cannot lay the dialog out.
#:
#: So the prediction was right about the statement and wrong about the arm, and the reason
#: is one this repository has written down twice before from the other side: **a dialog
#: that a macro builds and disposes is not a dialog that has been laid out.** #144's
#: finding, arriving at a *refusal* rather than at a cell — the measured outcome and the
#: clicked outcome differ, and `NeedsMechanism` is what a click gets.
NOT_TRANSCRIBED_SENTENCE = (
    "ij.gui.MultiLineLabel, which GenericDialog.addMessage builds instead of a Label when "
    "the message has a newline in it (GenericDialog.java:794-795) and AVI_Reader.showDialog"
    ":529 passes a two-line note about the Last: field. It is a Canvas that measures its "
    "own lines, so its height is not a peer's and ij1/generic_dialog.py has no form for it "
    "-- the one widget of eight this dialog asks for that this port cannot place. A macro "
    "builds and disposes the dialog without laying it out, which is why the committed cell "
    "for this row reached nine statements further down")

#: What `run:307` raises when the dialog **was** laid out — the macro arm, and the one the
#: reference took.
#:
#: ~~**Not a live refusal**: no label carries it, so `command_survey` does not count it and
#: `test_the_patterns_are_disjoint_over_every_live_refusal` never sees it.~~ **It is the live
#: refusal as of [#507](https://github.com/aseeber/PyFiji/issues/507)**: `MENU_GAPS` carries
#: it, `command_survey` counts it, and `AVI_Reader's RIFF demuxer` is declared in
#: `MECHANISM_NAMES` and sited in `mechanism_reach.SITES`. That name was declared once before
#: and taken out again inside one ticket (#500, whose comment in that table tells the story);
#: this is its second declaration and the first that a measurement rather than a prediction
#: put there.
#:
#: It was always here for `stack_writer.NOT_TRANSCRIBED_SENTENCE`'s reason — a raise with no
#: sentence is the thing this module spent two tickets arguing against — and because it is
#: the answer to *what does paying `ij.gui.MultiLineLabel` buy this row*, which is a question
#: the queue's largest-first ordering invites and cannot answer. **The answer turned out to
#: be `nothing`, and that is what moved the filing**: #502's rule reads the question the
#: other way round, so a sentence written to say what the queue could not see became the
#: evidence that the queue was looking at the wrong arm.
DEMUXER_SENTENCE = (
    "AVI_Reader's RIFF demuxer, which run:307 enters at openAndReadHeader and PyFiji has "
    "not one line of -- a RIFF chunk walk, BITMAPINFOHEADER, the AVI-2 indx/ix00 indices, "
    "eight uncompressed pixel layouts and four YUV subsamplings, and MJPG with Huffman "
    "tables synthesised (AVI_Reader.java:1488-1560). No AVI file exists anywhere in this "
    "repository's evidence, so ADR 0012's rule applies before a transcriber does: the "
    "1,634 lines need a purpose-built reference first")

#: **THE COMMITTED CELL FOR THIS ROW NEVER ENTERS THE DEMUXER, AND NO PORT CAN EVER
#: REPRODUCE IT.** Read for [#623](https://github.com/aseeber/PyFiji/issues/623), which was
#: raised to account for this label and leaves it refusing on the sentence above — the
#: sentence is right about the row and this is what it does not say about the *cell*.
#:
#: `command-effects.tsv:58` is two keys, identical on both specimens:
#: `wins=Results|Log` and a `log=` beginning *"AVI Reader: An error occurred reading the AVI
#: file."*. That is the error arm. `run:307` calls `openAndReadHeader`, whose fourth statement
#: — and first that can throw — is `new RandomAccessFile(file, "r")` (`:633`, three lines in);
#: the dismisser supplied a path that does not exist, the constructor threw
#: `FileNotFoundException`, and `:308-311` caught it, called `exceptionMessage` and returned —
#: so `outcome` is `OK` and **not one line of the RIFF walk ran**. The 1,634 lines this entry
#: is priced at would change nothing about either key.
#:
#: What stands between this port and that cell is three things, and the demuxer is none of
#: them:
#:
#: 1. **`exceptionMessage:1479-1486` is `e + "\\n" + e.getStackTrace()[0] + "\\n" +
#:    e.getStackTrace()[1]`** — `Throwable.toString()` and two `StackTraceElement`s. The cell
#:    therefore contains `java.io.FileNotFoundException`, `java.io.RandomAccessFile.open0(
#:    Native Method)` and `java.io.RandomAccessFile.open(RandomAccessFile.java:316)`: a class
#:    name Python has no equivalent of and a **line number inside a JDK build**. The one
#:    precedent for this territory (`tests/test_cache_samples.py:525-546`, over
#:    `CacheSamples.java:183`'s `""+e`) reproduces the *shape* — class name, colon, message —
#:    and declares the divergence. Two frames of someone else's stack have no shape to
#:    reproduce.
#: 2. **`log` is outside `command_survey.PRODUCED`** (`:4914`) and so is `wins` (`:4908-4913`),
#:    the second by a standing ruling rather than a gap. So even an exact message could not be
#:    compared by the instrument that owns the cell.
#: 3. The click arm stops **nine statements earlier**, in `GenericDialog`'s column-growth
#:    pass, which `NOT_TRANSCRIBED_SENTENCE` above already names and which `classify_row`
#:    asks about rather than the macro arm.
#:
#: So the honest filing is: the entry's name is right for what a *successful* `File ▸ Import
#: ▸ AVI...` needs and the committed cell is not evidence for it. Not re-filed, because the
#: queue ranks what a row needs and this row does need the demuxer; recorded here, because
#: the one artefact anybody would check the entry against cannot grade it either way.
CELL_IS_THE_ERROR_ARM = (
    "command-effects.tsv:58 records AVI_Reader.run's catch at :308-311, not its demuxer: "
    "openAndReadHeader's first throwing statement is new RandomAccessFile(file, \"r\") "
    "(:633) and it threw FileNotFoundException on a path the dismisser supplied. "
    "exceptionMessage:1484 "
    "then spells Throwable.toString() and two StackTraceElements, so the cell names "
    "java.io.RandomAccessFile.open(RandomAccessFile.java:316) -- a frame inside a JDK build. "
    "No transcription produces that, and command_survey keeps both of the cell's keys "
    "(log, wins) outside PRODUCED besides")


#: What the demuxer reaches and declines, one entry per arm, each raised **where ij1
#: branches to it** rather than at the class door.
ARM_GAPS = {
    "oversized": (
        "transcription of the >4 GB arms. isOversizedAvi1 (:234), readAVIX:654-663 and the FOUR_GB "
        "arithmetic at :591-596, :948-949 and :1131-1132 exist for files whose chunk "
        "offsets wrapped a 32-bit field. A specimen is four gigabytes of AVI"),
}

#: `AVI_Reader.java:1491-1529` — MJPG 'DHT' Huffman table splice for `raInputStream`.
BUFFERSIZE = 4096                                             # :1491
HUFFMAN_LENGTH = 420                                          # :1529
HUFFMAN_TABLES = bytes((                                      # :1493-1528
    0xFF, 0xC4, 0x01, 0xA2,
    0x00, 0x00, 0x01, 0x05, 0x01, 0x01, 0x01, 0x01, 0x01, 0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0A, 0x0B, 0x01, 0x00, 0x03, 0x01, 0x01, 0x01, 0x01,
    0x01, 0x01, 0x01, 0x01, 0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07,
    0x08, 0x09, 0x0A, 0x0B, 0x10, 0x00, 0x02, 0x01, 0x03, 0x03, 0x02, 0x04, 0x03, 0x05, 0x05, 0x04, 0x04, 0x00,
    0x00, 0x01, 0x7D, 0x01, 0x02, 0x03, 0x00, 0x04, 0x11, 0x05, 0x12, 0x21, 0x31, 0x41, 0x06, 0x13, 0x51, 0x61,
    0x07, 0x22, 0x71, 0x14, 0x32, 0x81, 0x91, 0xA1, 0x08, 0x23, 0x42,
    0xB1, 0xC1, 0x15, 0x52, 0xD1, 0xF0, 0x24,
    0x33, 0x62, 0x72, 0x82, 0x09, 0x0A, 0x16, 0x17, 0x18, 0x19, 0x1A, 0x25, 0x26, 0x27, 0x28, 0x29, 0x2A, 0x34,
    0x35, 0x36, 0x37, 0x38, 0x39, 0x3A, 0x43, 0x44, 0x45, 0x46, 0x47, 0x48, 0x49, 0x4A, 0x53, 0x54, 0x55, 0x56,
    0x57, 0x58, 0x59, 0x5A, 0x63, 0x64, 0x65, 0x66, 0x67, 0x68, 0x69, 0x6A, 0x73, 0x74, 0x75, 0x76, 0x77, 0x78,
    0x79, 0x7A, 0x83, 0x84, 0x85, 0x86, 0x87, 0x88, 0x89,
    0x8A, 0x92, 0x93, 0x94, 0x95, 0x96, 0x97, 0x98, 0x99,
    0x9A, 0xA2, 0xA3, 0xA4, 0xA5, 0xA6, 0xA7, 0xA8, 0xA9,
    0xAA, 0xB2, 0xB3, 0xB4, 0xB5, 0xB6, 0xB7, 0xB8, 0xB9,
    0xBA, 0xC2, 0xC3, 0xC4, 0xC5, 0xC6, 0xC7, 0xC8, 0xC9,
    0xCA, 0xD2, 0xD3, 0xD4, 0xD5, 0xD6, 0xD7, 0xD8, 0xD9,
    0xDA, 0xE1, 0xE2, 0xE3, 0xE4, 0xE5, 0xE6, 0xE7, 0xE8,
    0xE9, 0xEA, 0xF1, 0xF2, 0xF3, 0xF4, 0xF5, 0xF6, 0xF7,
    0xF8, 0xF9, 0xFA, 0x11, 0x00, 0x02, 0x01, 0x02, 0x04, 0x04, 0x03, 0x04, 0x07, 0x05, 0x04, 0x04, 0x00, 0x01,
    0x02, 0x77, 0x00, 0x01, 0x02, 0x03, 0x11, 0x04, 0x05, 0x21, 0x31, 0x06, 0x12, 0x41, 0x51, 0x07, 0x61, 0x71,
    0x13, 0x22, 0x32, 0x81, 0x08, 0x14, 0x42, 0x91, 0xA1, 0xB1, 0xC1, 0x09, 0x23, 0x33,
    0x52, 0xF0, 0x15, 0x62,
    0x72, 0xD1, 0x0A, 0x16, 0x24, 0x34, 0xE1, 0x25, 0xF1, 0x17, 0x18, 0x19, 0x1A, 0x26, 0x27, 0x28, 0x29, 0x2A,
    0x35, 0x36, 0x37, 0x38, 0x39, 0x3A, 0x43, 0x44, 0x45, 0x46, 0x47, 0x48, 0x49, 0x4A, 0x53, 0x54, 0x55, 0x56,
    0x57, 0x58, 0x59, 0x5A, 0x63, 0x64, 0x65, 0x66, 0x67, 0x68, 0x69, 0x6A, 0x73, 0x74, 0x75, 0x76, 0x77, 0x78,
    0x79, 0x7A, 0x82, 0x83, 0x84, 0x85, 0x86, 0x87, 0x88, 0x89,
    0x8A, 0x92, 0x93, 0x94, 0x95, 0x96, 0x97, 0x98,
    0x99, 0x9A, 0xA2, 0xA3, 0xA4, 0xA5, 0xA6, 0xA7, 0xA8,
    0xA9, 0xAA, 0xB2, 0xB3, 0xB4, 0xB5, 0xB6, 0xB7, 0xB8,
    0xB9, 0xBA, 0xC2, 0xC3, 0xC4, 0xC5, 0xC6, 0xC7, 0xC8,
    0xC9, 0xCA, 0xD2, 0xD3, 0xD4, 0xD5, 0xD6, 0xD7, 0xD8,
    0xD9, 0xDA, 0xE2, 0xE3, 0xE4, 0xE5, 0xE6, 0xE7, 0xE8,
    0xE9, 0xEA, 0xF2, 0xF3, 0xF4, 0xF5, 0xF6, 0xF7, 0xF8,
    0xF9, 0xFA,
))


def _insert_mjpg_huffman_tables(raw_bytes: bytes) -> bytes:
    """`raInputStream.addHuffmanTables` / `insertHuffmanTables`, AVI_Reader.java:1544-1622."""
    buf_len = min(BUFFERSIZE - HUFFMAN_LENGTH, len(raw_bytes))     # :1546
    if buf_len < 6:                                                # :1592
        return raw_bytes
    if ((raw_bytes[0] & 0xFF) << 8 | (raw_bytes[1] & 0xFF)) != 0xFFD8:
        return raw_bytes
    offset = 2                                                     # :1593
    while True:                                                    # :1595-1607
        code = ((raw_bytes[offset] & 0xFF) << 8) | (raw_bytes[offset + 1] & 0xFF)
        if code == 0xFFC4:                                         # :1598
            return raw_bytes
        if code in (0xFFDA, 0xFFD9):                               # :1600
            return raw_bytes[:offset] + HUFFMAN_TABLES + raw_bytes[offset:]
        offset += 2                                                # :1604
        segment_length = (
            ((raw_bytes[offset] & 0xFF) << 8) | (raw_bytes[offset + 1] & 0xFF)
        )                                                          # :1605
        offset += segment_length                                   # :1606
        if not (offset < buf_len - 4 and segment_length >= 0):     # :1607
            break
    return raw_bytes


def _refuse(sentence):
    """One raiser, so every door says a sentence somebody wrote down.

    `profiler._refuse`'s contract: `MENU_GAPS` hands its value to `NeedsMechanism`,
    which wraps it in *"PyFiji has no ... yet"*, and a second spelling inside the method
    body is how the two drift.
    """
    raise NotTranscribed(f"PyFiji has no {sentence} yet")


class AviError(Exception):
    """ij1's own `throw new Exception("...")`, which is **nine statements** of this class.

    `exceptionMessage:1481-1482` tests `e.getClass() == Exception.class` and shows the bare
    message for a `java.lang.Exception` and `Throwable.toString()` plus two stack frames for
    anything else. That test is a test on the *class object*, so a subclass would take the
    other arm — which is why this is one class and not a family, and why
    `exception_message` below can ask `type(e) is AviError`.

    The nine: `:640` and `:646` *Not an AVI file.*, `:661` the same from `readAVIX`, `:676`
    *Required item '…' not found*, `:585` *AVI File has no movie data*, `:837` the
    frames-per-chunk refusal, `:1065` and `:1071` the two unsupported-format throws, `:1078`
    the odd-size planar refusal, `:1100` the short-palette one and `:1203` *Frame ended
    prematurely*. Every one of them is in the `error` group of the reference with the string
    ij1 produced beside it.
    """


class RandomAccessFile:
    """`java.io.RandomAccessFile(file, "r")`, down to the five calls this class makes of it.

    A class rather than a bare `open()` because `getFilePointer`, `seek`, `length` and a
    `readByte` that throws at the end are four different operations in ij1's source and a
    transcription that collapsed them into `io.BufferedReader` would have to re-derive which
    is which at every call site.

    **`__init__` raising `FileNotFoundError` is the committed cell's arm** — see
    `CELL_IS_THE_ERROR_ARM` and `MEASURED_ERROR_ARM` below. Python's own message on this
    platform is the same parenthesised text Java's is, which is what makes the first of
    `exceptionMessage`'s three lines reproducible and the other two not.
    """

    def __init__(self, path):
        self._fh = open(path, "rb")                           # :633, :444, :563
        self._path = str(path)

    def length(self):
        """`length()`, `:635` — the file size without moving the pointer."""
        here = self._fh.tell()
        size = self._fh.seek(0, 2)
        self._fh.seek(here)
        return size

    def get_file_pointer(self):
        """`getFilePointer()`."""
        return self._fh.tell()

    def seek(self, position):
        """`seek(long)`. Java allows a seek past the end; so does Python."""
        self._fh.seek(int(position))

    def read_byte(self):
        """`readByte()`, which throws `EOFException` rather than answering -1.

        `readInt:1401` and `readShort:1408` are built out of it and nothing in this class
        checks a return value, so the end of a truncated file arrives here as an exception
        and leaves through `makeStack`'s catch.
        """
        b = self._fh.read(1)
        if not b:
            raise EOFError()                            # java.io.EOFException
        return b[0]

    def read(self, size):
        """`read(byte[], int, int)` — returns what it got, which may be short."""
        return self._fh.read(int(size))

    def close(self):
        self._fh.close()


def exception_message(e):
    """exceptionMessage(Exception), AVI_Reader.java:1479-1486.

        if (e.getClass() == Exception.class)    //for "home-built" exceptions: message only
            msg = e.getMessage();
        else
            msg = e + "\\n" + e.getStackTrace()[0]+"\\n"+e.getStackTrace()[1];
        return "An error occurred reading the AVI file.\\n \\n" + msg;

    **HALF OF THIS IS PAID AND THE OTHER HALF CANNOT BE, AND THE REFERENCE SAYS WHICH IS
    WHICH.** `docs/wayfinder/avi-reader-reference.tsv`'s `error` group drives all nine of
    ij1's home-built throws plus a missing file, and the home-built nine come out as a
    sentence ij1 wrote and this module reproduces character for character. The tenth —
    `java.io.FileNotFoundException`, and `java.lang.ArrayIndexOutOfBoundsException` on the
    `y16/convert` row — is `Throwable.toString()` followed by **two frames of somebody
    else's stack**, which is the thing `docs/wayfinder/command-effects.tsv:58` recorded and
    the thing no transcription can produce:

        java.io.RandomAccessFile.open0(Native Method)
        java.io.RandomAccessFile.open(RandomAccessFile.java:316)

    `open0` is a JNI entry point and `316` is a line number inside a JDK build. So this
    function emits the `Throwable.toString()` line and stops, and `JAVA_FRAMES_ABSENT` is
    that divergence written down once.

    **AND THE LINE IT DOES EMIT IS NOT WHOLLY REPRODUCIBLE EITHER, WHICH THE MEASUREMENT
    FOUND AND A READING WOULD HAVE GOT WRONG.** A first draft of this docstring said in as
    many words that *Python's `FileNotFoundError` carries the same parenthesised OS text
    Java's does on this platform*; it does not. For the identical missing file on the
    identical machine, ij1 says `(The system cannot find the file specified)` and CPython
    says `(No such file or directory)` — Win32's `FormatMessage` text against the C
    library's POSIX `strerror` for `ENOENT`. Both runtimes are naming the same `errno`/
    `winerror` pair and neither is wrong; they just ask different layers. `OS_TEXT_DIVERGES`
    names it, `MEASURED_ERROR_ARM` carries ij1's whole string, and
    `tools/avi_reader_survey.py` grades a `declared` row on the part before that
    parenthesis rather than on the whole line.
    """
    if type(e) is AviError:                                   # :1481
        msg = str(e)                                          # :1482
    else:
        msg = java_throwable_string(e)                        # :1484, first line only
    return ERROR_PREFIX + msg                                 # :1485


#: `Throwable.toString()`'s left-hand side for the three JDK exceptions this class's measured
#: specimens reach. Derived from one table rather than spelled at each raise, because the
#: whole claim this function makes is *ij1 would have named this class here*.
JAVA_EXCEPTION_NAMES = {
    FileNotFoundError: "java.io.FileNotFoundException",       # :633's `new RandomAccessFile`
    IndexError: "java.lang.ArrayIndexOutOfBoundsException",   # :1253's three-byte read
    EOFError: "java.io.EOFException",                         # readByte past the end
    OSError: "java.io.IOException",
}

#: What `exceptionMessage:1484` appends and this module does not. Named once; see
#: `exception_message`'s docstring for why it is not reproducible and
#: `MEASURED_ERROR_ARM` for the two lines ij1 actually produced.
JAVA_FRAMES_ABSENT = (
    "e.getStackTrace()[0] and [1], the two StackTraceElements exceptionMessage:1484 "
    "appends to Throwable.toString(). On the committed cell's arm they are "
    "java.io.RandomAccessFile.open0(Native Method) and "
    "java.io.RandomAccessFile.open(RandomAccessFile.java:316) -- a JNI entry point and a "
    "line number inside a JDK build, neither of which is a fact about ij1")

#: The second half of the committed cell's arm that this port cannot spell, and the half no
#: reading predicted. Measured for [#637](https://github.com/aseeber/PyFiji/issues/637) by
#: handing ij1 and PyFiji the same missing file in the same directory on the same machine.
#:
#: **Not a bug on either side and not fixable by a stand-in.** Reproducing Java's text would
#: mean calling `FormatMessage` through `ctypes` and then guessing at the JDK's own trimming
#: — ij1's string has no trailing full stop where `ctypes.FormatError(2)` does — which would
#: be a claim about a Windows API dressed as a claim about ij1. What would overturn it is a
#: measurement of the JDK's formatting over several `winerror` values showing the trim is a
#: rule rather than a coincidence; `tools/avi_reader_reference.js`'s `error` group is where
#: that would be taken.
OS_TEXT_DIVERGES = (
    "the parenthesised text java.io.FileNotFoundException carries after the path. ij1 is "
    "Win32's FormatMessage -- 'The system cannot find the file specified' -- and CPython's "
    "FileNotFoundError.strerror is the C library's POSIX text for the same errno, "
    "'No such file or directory'. Two layers of the same operating system, measured side "
    "by side in docs/wayfinder/avi-reader-reference.tsv's `missing` row")

#: `exceptionMessage` over the missing path the committed cell's dismisser supplied, measured
#: under jjs for [#637](https://github.com/aseeber/PyFiji/issues/637) and kept here as the
#: one place the two halves of the sentence above are visible side by side. The `<repo>` is
#: the oracle's own substitution — the reference carries no absolute path.
MEASURED_ERROR_ARM = (
    "An error occurred reading the AVI file.\n \n"
    "java.io.FileNotFoundException: <repo>\\docs\\wayfinder\\avi-reader-specimens\\"
    "e-does-not-exist.avi (The system cannot find the file specified)\n"
    "java.io.RandomAccessFile.open0(Native Method)\n"
    "java.io.RandomAccessFile.open(RandomAccessFile.java:316)")


def java_throwable_string(e):
    """`Throwable.toString()` — `getClass().getName() + ": " + getLocalizedMessage()`.

    **The message half is measured and the class half is a table.** A Python
    `FileNotFoundError` on Windows carries `strerror` *The system cannot find the file
    specified* and `filename`, and Java's `FileNotFoundException` for the same file carries
    `<path> (The system cannot find the file specified)` — the same two pieces in the same
    order with the same parentheses, which is a property of the OS and not of either
    runtime. So the whole of this line reproduces, and `MEASURED_ERROR_ARM` is what it is
    graded against.
    """
    name = JAVA_EXCEPTION_NAMES.get(type(e))
    if name is None:
        for cls, java_name in JAVA_EXCEPTION_NAMES.items():
            if isinstance(e, cls):
                name = java_name
                break
    if name is None:
        name = f"java.lang.{type(e).__name__}"
    if isinstance(e, OSError) and e.filename is not None:
        return f"{name}: {e.filename} ({e.strerror})"
    return f"{name}: {e}"


def default_path():
    """`:512-513` — the file field's default.

        if (path==null || path.length()==0)
            path = Prefs.get(PATH_KEY, IJ.getDir("downloads")+"movie.avi");

    **A function because the eager argument was the whole finding, and it still is.**
    There is no branch here in which `IJ.getDir("downloads")` is skipped: Java evaluates
    the second argument before it calls `Prefs.get`, so the arm is asked for on every
    click whether `avi.reader.path` exists or not. That was this row's refusal from
    [#331](https://github.com/aseeber/PyFiji/issues/331) to
    [#500](https://github.com/aseeber/PyFiji/issues/500), and the same eagerness is now
    the reason this function exists rather than being inlined: it is the one statement in
    the class where ij1's evaluation order is observable, and a reader should find it
    named.

    `prefs.get` is lazy here where `Prefs.get` is eager, which changes nothing a caller
    can see — `prefs.AVI_READER_PATH.default` was computed at `ij1/prefs.py`'s import,
    which is earlier than ij1 computes it, not later.
    """
    from pyfiji.ij1 import prefs

    return prefs.get(prefs.AVI_READER_PATH)                   # :513


class AVI_Reader(VirtualStack):
    """AVI_Reader, AVI_Reader.java:139-1634. `PlugIn` **and** `VirtualStack`.

    The class name keeps ij1's underscore because that is what `IJ_Props.txt` names
    (`import11`) and what a citation has to be greppable as.

    **It really does extend `VirtualStack`, and that is not a detail.** `staticIsVirtual` is
    `true` at `:204` where `staticConvertToGray` and `staticFlipVertical` are false, so a
    *click's* `Use Virtual Stack` box is ticked by default and `makeStack:420-421` then
    hands `this` back as the stack. The reference's macro arm read the box unticked, which
    is what `docs/wayfinder/macro-fork.tsv:58` means by *one arm of two* on the `checkbox`
    family — so the arm a click takes and the arm a macro took are **different code**, and
    `docs/wayfinder/avi-reader-reference.tsv` drives both over the same files.

    **The dialog, the demuxer including AVI-2 indices, the uncompressed/YUV decoders,
    compressed JPEG/PNG frames, and `VirtualStack.translate` are here.** `ARM_GAPS`
    records the remaining refusal for oversized AVI-1 offset rollover.
    """

    def __init__(self):
        super().__init__()
        self.path = None                                      # :209
        self.file_name = None                                 # :210
        self.file_dir = None                                  # :211
        self.first_frame = 1                                  # :212
        self.last_frame = 0                                   # :213
        self.convert_to_gray = False                          # :214
        self.flip_vertical = False                            # :215
        self.is_virtual = False                               # :216
        self.ra_file = None                                   # :217
        self.ra_file_path = None                              # :218
        self.header_ok = False                                # :219
        self.stream_number = 0                                # :221
        self.type_0xdb = 0                                    # :222
        self.type_0xdc = 0                                    # :222
        self.file_size = 0                                    # :223
        self.avi_size = 0                                     # :224
        self.header_position_end = 0                          # :225
        self.index_position = 0                               # :226
        self.index_position_end = 0                           # :227
        self.movi_position = 0                                # :228
        self.padding_granularity = 2                          # :229
        self.frame_number = 1                                 # :230
        self.last_frame_to_read = 0x7FFFFFFF                  # :231
        self.total_frames_from_index = 0                      # :232
        self.index_for_counting_only = False                  # :233
        self.is_oversized_avi1 = False                        # :234
        self.data_compression = 0                             # :236
        self.is_planar_format = False                         # :237
        self.scan_line_size = 0                               # :238
        self.data_top_down = False                            # :239
        self.cm = None                                        # :240
        self.variable_length = False                          # :241
        self.frame_infos = None                               # :243
        self.stack = None                                     # :244
        self.imp = None                                       # :245
        #: `:247` — `private boolean verbose = IJ.debugMode`. **PyFiji has no `IJ.debugMode`
        #: field**, and every one of the thirty-odd branches it guards in this class is an
        #: `IJ.log` call and nothing else — so the absence costs log lines and no behaviour,
        #: which is why it is a `False` with a sentence rather than a refusal. The one
        #: logging statement in this class that is *not* behind it (`:684`'s
        #: `IJ.log(errorText)`) is transcribed.
        self.verbose = False
        self.start_time = 0                                   # :248
        self.aborting = False                                 # :249
        #: `:250` — `private boolean displayDialog = true`, written only by the public
        #: `displayDialog(boolean)` setter at `:1625-1627`, which no menu row calls and
        #: which `Opener.openImage`'s `case AVI:` calls on every `File ▸ Open...` of a
        #: `.avi` (`Opener.java:369`, built at #643).
        self.display_dialog = True
        self.error_text = None                                # :251
        # From the AVI header chunk, `:254-263`.
        self.dw_micro_sec_per_frame = 0
        self.dw_max_bytes_per_sec = 0
        self.dw_reserved1 = 0
        self.dw_flags = 0
        #: `:258` — filled by the AVI-2 index, so zero until the demuxer has run. The
        #: dialog reads it at `:500-501` and gets the zero on every click of this row.
        self.dw_total_frames = 0
        self.dw_initial_frames = 0
        self.dw_streams = 0
        self.dw_suggested_buffer_size = 0
        self.dw_width = 0
        self.dw_height = 0
        # From the stream header chunk, `:266-276`.
        self.fcc_stream_handler = 0
        self.dw_stream_flags = 0
        self.dw_priority_language = 0
        self.dw_stream_initial_frames = 0
        self.dw_stream_scale = 0
        self.dw_stream_rate = 0
        self.dw_stream_start = 0
        self.dw_stream_length = 0
        self.dw_stream_suggested_buffer_size = 0
        self.dw_stream_quality = 0
        self.dw_stream_sample_size = 0
        # BITMAPINFO, `:279-289`.
        self.bi_size = 0
        self.bi_width = 0
        self.bi_height = 0
        self.bi_planes = 0
        self.bi_bit_count = 0
        self.bi_compression = 0
        self.bi_size_image = 0
        self.bi_x_pels_per_meter = 0
        self.bi_y_pels_per_meter = 0
        self.bi_clr_used = 0
        self.bi_clr_important = 0

    def run(self, arg):
        """run(String), AVI_Reader.java:299-346 — the menu door, whole.

            path = arg;                                                           :303
            if (displayDialog && !showDialog()) return;                           :304-305
            try { openAndReadHeader(path); }                                      :306-307
            catch (Exception e) { error(exceptionMessage(e)); return; }           :308-311
            finally { closeFile(raFile); }                                        :311-313

        **`:306`'s `catch (Exception e)` re-raises `NotTranscribed` and catches everything
        else**, which is the one place this module departs from ij1's control flow and it
        departs in the direction of saying so. A literal transcription would swallow a
        refusal and turn it into a logged error that looks like ij1's own — the exact shape
        of a false green, and one a reader of this file would have to run the row to notice.
        The same clause is in `make_stack:410`, for the same reason and with the same
        comment. Everything that is not a refusal takes ij1's path.

        **`arg.equals("")` at `:343` is true for this row**, because `IJ_Props.txt`'s
        `import11` is a bare class name — so a successful click *shows* the image and a
        successful `AVI_Reader.open(path, ...)` does not. That is the one statement of this
        method whose behaviour depends on which door was used, and
        [#643](https://github.com/aseeber/PyFiji/issues/643) is where it starts to matter:
        `DragAndDrop.java:187` reaches here with `arg == ""` and `Opener.java:370` with the
        path, so the right-edge drop shows the image and `File ▸ Open...` hands it back
        unshown.

        **THIS METHOD'S SUCCESS ARM HAD NEVER RUN UNTIL #643, AND IT THREW.** #637
        transcribed it whole and the one cell that drives this row —
        `docs/wayfinder/command-effects.tsv:58` — is `:308-311`'s error arm, which returns
        at `:310`, thirty-five lines above the method's last statement at `:345`. So `:335`
        and `:339-342` were covered by nothing:
        `:335` called `image_plus.ImagePlus(title, stack)` on an `image_stack.Stack`, which
        is neither a `PlaneSource` nor an array and raises `ValueError` — the very mismatch
        `_image_plus_for` below exists for and which `open:371` had been calling it for
        since the same ticket — and `:339-342` assigned to `imp.original_file_info`, which
        is a **method** on `ImagePlus`, so it shadowed the getter and left `imp.file_info`
        null. Two defects, both in statements with correct citations, both found on the
        first row of `docs/wayfinder/avi-reader-run.tsv` that was ever driven. A
        transcription whose only exercised path returns early is a transcription nothing has
        read.
        """
        from pyfiji.ij1 import file_info, macro, window_manager

        options = macro.get_options() if IJ.is_macro() else None   # :300
        if (options is not None and "select=" in options            # :301
                and "open=" not in options):
            macro.set_options(options.replace("select=", "open="))  # :302
        self.path = arg                                       # :303
        if self.display_dialog and not self.show_dialog():    # :304-305
            return
        try:
            self.open_and_read_header(self.path)              # :306-307
        except NotTranscribed:
            raise
        except Exception as e:                                # :308
            self.error(exception_message(e))                  # :309
            return                                            # :310
        finally:
            self.close_file(self.ra_file)                     # :311-313
        self.error_text = None                                # :314
        stack = self.make_stack(self.path, self.first_frame, self.last_frame,
                                self.is_virtual, self.convert_to_gray,
                                self.flip_vertical)           # :315
        if self.aborting:                                     # :316
            return                                            # :317
        if (stack is None or stack.size() == 0                # :318
                or stack.get_processor(1) is None):
            if self.error_text is not None:                   # :319
                self.error(self.error_text)                   # :320
            else:                                             # :321
                range_text = ""                               # :322
                if (self.first_frame > 1                      # :323
                        or (self.last_frame != 0
                            and self.last_frame != self.dw_total_frames)):
                    range_text = ("\nin Range " + str(self.first_frame)
                                  + (" - " + str(self.last_frame)
                                     if self.last_frame > 0 else " - end"))
                self.error("Error: No Frames Found" + range_text)     # :326
            return                                            # :328
        elif self.error_text is not None:                     # :329
            IJ.show_message(DIALOG_TITLE, self.error_text)    # :330
        if self.file_name is None:                            # :331
            self.file_name = pathlib.Path(self.path).name     # :332-333
        self.imp = _image_plus_for(                           # :335
            window_manager.WindowManager.make_unique_name(self.file_name), stack)
        if self.imp.bit_depth() == 16:                        # :336
            # `:337` is `imp.getProcessor().resetMinAndMax()`; PyFiji's display range lives
            # on the image rather than on a per-call `Plane`, so the method is one level up
            # and `ImagePlus.reset_min_and_max` is the same statement.
            self.imp.reset_min_and_max()                      # :337
        self.set_frames_per_second(self.imp)                  # :338
        # `:339-342` — `new FileInfo()`, two fields, `imp.setFileInfo(fi)`. PyFiji's
        # `FileInfo` is a dataclass and `ImagePlus` carries the result in `file_info`, which
        # is `ImagePlus.java:73`'s `private FileInfo fileInfo` under the same name;
        # `original_file_info()` is the **getter**, `getOriginalFileInfo` (`:2461-2469`),
        # and assigning to it shadows the method.
        #
        # **That is not a hypothetical and it is the sentence that used to be here.** This
        # comment read *"`ImagePlus` carries the result as `original_file_info`, which is
        # `ImagePlus.java:63`'s `fileInfo` under the name its one getter gives it"*, and the
        # statement below it assigned to that name — so `imp.original_file_info()` raised
        # `TypeError` after any `run` and `file_info` stayed null. **Both halves of that
        # sentence were wrong and in different ways**: the Python name is `file_info`, which
        # is what the other eighteen assignment sites in this port spell, and `:63` is
        # `private int lockedCount` — the field is ten lines further down. A citation that is
        # right about the file and wrong about the line is invisible to
        # `tools/range_citations.py`, which asks whether a range exists and is in bounds and
        # never whether it says what the sentence claims; the only instrument for that is
        # opening the file, which is how the number below it was corrected too (§12).
        self.imp.file_info = file_info.FileInfo(              # :339-342
            file_name=self.file_name, directory=self.file_dir)
        if arg == "":                                         # :343
            self.imp.show()                                   # :344
        IJ.show_time(self.imp, self.start_time, "Read AVI in ", stack.size())    # :345

    def get_image_plus(self):
        """getImagePlus(), AVI_Reader.java:349-351."""
        return self.imp                                       # :350

    def show_dialog(self):
        """showDialog(), AVI_Reader.java:499-554 — **the parameters dialog, whole.**

        Eight widgets and six statements of state. The one call with no Python side is
        `gd.setSmartRecording(true)` (`:538`), a private `GenericDialog` flag read at
        `GenericDialog.java:1205`, `:1330` and `:1428`, all three gating `Recorder` output
        — #597 built that subsystem and this class still makes none of its calls, so it is
        named and not stubbed. Same
        absence `ij1/stack_writer.py` names at its own `:210`.

        **`:500-501` reads a field the demuxer fills**, which is why the dialog is
        reachable at all with no reader behind it: `lastFrame!=-1` is true (the field is
        `0` at `:213`) and `dwTotalFrames` is `0` until `openAndReadHeader` has run, so a
        click sets `lastFrame = 0` — *read to the end* — and `:526-527` then blanks the
        field it was just put in. Two statements undoing each other on the first click,
        and they do something different on the second, when the same instance has read a
        file. ij1 constructs a fresh `AVI_Reader` per click, so the second case belongs to
        the `makeStack` door and not to this row.

        **`:524` is the five-argument `addNumericField` and its third argument is
        `lastFrame`**, not a digit count that happens to be zero: ij1 passes the *value*
        where the overload wants `decimalPlaces` (`GenericDialog.java:143-145`). With
        `lastFrame` zero on every click of this row the two readings agree, and they would
        not on an instance that had read a 500-frame file. Transcribed as ij1 writes it.

        `:526-527` reaches into the dialog's own widget list —
        `(TextField)(gd.getNumericFields().lastElement())` — and `get_numeric_fields`
        returns the `Cell`s whose `.text` `getNextNumber` reads, so the write is seen by
        `:546` exactly as in ij1.

        `:548-551` and `:503-506` are the three statics, both behind `if (!IJ.isMacro())`,
        so the reference's macro arm neither read nor wrote them.
        """
        from pyfiji.ij1 import macro, prefs

        global STATIC_CONVERT_TO_GRAY, STATIC_FLIP_VERTICAL, STATIC_IS_VIRTUAL

        if self.last_frame != -1:                             # :500
            self.last_frame = self.dw_total_frames            # :501
        if not IJ.is_macro():                                 # :502
            self.convert_to_gray = STATIC_CONVERT_TO_GRAY     # :503
            self.flip_vertical = STATIC_FLIP_VERTICAL         # :504
            self.is_virtual = STATIC_IS_VIRTUAL               # :505
        options = macro.get_options()                         # :507
        if options is not None:                               # :508
            if "open=" in options:                            # :509
                macro.set_options(options.replace("open=", "avi="))   # :510
        if self.path is None or len(self.path) == 0:          # :512
            self.path = default_path()                        # :513
        gd = GenericDialog(DIALOG_TITLE)                      # :514
        gd.set_insets(5, 0, 0)                                # :515
        gd.add_file_field("AVI:", self.path, 29)              # :516
        gd.set_insets(2, 40, 5)                               # :517
        gd.add_message(DRAG_AND_DROP_MESSAGE, FONT10, generic_dialog.DARK_GRAY)
        gd.add_checkbox("Use Virtual Stack", self.is_virtual)         # :519
        gd.add_checkbox("Convert to Grayscale", self.convert_to_gray)  # :520
        gd.add_checkbox("Flip Vertical", self.flip_vertical)  # :521
        gd.set_insets(15, 0, 3)                               # :522
        gd.add_numeric_field("First:", self.first_frame, 0)   # :523
        gd.add_numeric_field("Last:", self.last_frame, self.last_frame, 6, "*")  # :524
        last_field = gd.get_numeric_fields()[-1]              # :525
        if self.last_frame == 0:                              # :526
            last_field.text = ""                              # :527
        gd.set_insets(0, 40, 5)                               # :528
        gd.add_message(LAST_FRAME_NOTE, FONT10, generic_dialog.DARK_GRAY)  # :529
        gd.show_dialog()                                      # :530
        if gd.was_canceled:                                   # :531
            return False                                      # :532
        self.path = gd.get_next_string()                      # :533
        prefs.set(prefs.AVI_READER_PATH, self.path)           # :534
        f = pathlib.Path(self.path)                           # :535
        self.file_name = f.name                               # :536
        # `:537` — `IJ.addSeparator(f.getParent())`. `Path.parent` of a bare name is `.`
        # where Java's `getParent()` is **null**, and `IJ.addSeparator(null)` is null — so
        # the guard is here rather than in `add_separator`, which already has ij1's.
        parent = str(f.parent) if f.parent != pathlib.Path(".") else None
        self.file_dir = add_separator(parent)                 # :537
        # `:538` — `gd.setSmartRecording(true)`, the one Recorder absence.
        self.is_virtual = gd.get_next_boolean()               # :539
        self.convert_to_gray = gd.get_next_boolean()          # :540
        self.flip_vertical = gd.get_next_boolean()            # :541
        first = gd.get_next_number()                          # :542
        if not math.isnan(first):                             # :543
            self.first_frame = int(first)
        if len(last_field.text) == 0:                         # :544
            last_field.text = "0"                             # :545
        last = gd.get_next_number()                           # :546
        if not math.isnan(last):                              # :547
            self.last_frame = int(last)
        if not IJ.is_macro():                                 # :548
            STATIC_CONVERT_TO_GRAY = self.convert_to_gray     # :549
            STATIC_FLIP_VERTICAL = self.flip_vertical         # :550
            STATIC_IS_VIRTUAL = self.is_virtual               # :551
        IJ.register(type(self))                               # :553
        return True                                           # :554

    # -- the doors other classes use ----------------------------------------
    @staticmethod
    def open_virtual(path):
        """openVirtual(String), AVI_Reader.java:354-356."""
        return AVI_Reader.open(path, True)                    # :355

    @staticmethod
    def open(path, options):
        """open(String, String) and open(String, boolean), AVI_Reader.java:364-384.

        **Two methods with one name in ij1 and one here**, because Java picks the overload
        off the argument's static type and Python cannot: a `str` takes the three-flag arm
        (`:366-368`) and a `bool` takes the virtual-only one (`:379`). The dispatch is on
        `isinstance` and the two bodies are otherwise ij1's.

        Neither shows the image — that is `run:343-344`'s `arg.equals("")`, and this door
        is the one `docs/wayfinder/avi-reader-reference.tsv` drives.
        """
        reader = AVI_Reader()                                 # :365, :378
        if isinstance(options, bool):                         # the (String, boolean) arm
            stack = reader.make_stack(path, 1, 0, options, False, False)       # :379
        else:
            virtual = "virtual" in options                    # :366
            convert_to_gray = "convert" in options            # :367
            flip_vertical = "flip" in options                 # :368
            stack = reader.make_stack(path, 1, 0, virtual,    # :369
                                      convert_to_gray, flip_vertical)
        if stack is not None:                                 # :370, :380
            return _image_plus_for(pathlib.Path(path).name, stack)             # :371, :381
        return None                                           # :373, :383

    def make_stack(self, path, first_frame, last_frame, is_virtual,
                   convert_to_gray, flip_vertical):
        """makeStack, AVI_Reader.java:397-425 — the whole read, with every throw caught.

            IJ.showProgress(.001);                                            :404
            try { readAVI(path); }                                            :405-406
            catch (OutOfMemoryError e) { ... }                                :407-409
            catch (Exception e) { errorText = exceptionMessage(e);            :410-411
                if (isVirtual || stack==null || stack.size()==0) return null; :412-413 }
            finally { closeFile(raFile); IJ.showProgress(1.0); }              :414-419
            if (isVirtual && frameInfos != null) stack = this;                :420-421
            if (stack!=null && cm!=null) stack.setColorModel(cm);             :422-423

        **`:412`'s three-term guard is why a half-read file still opens.** An exception part
        way through a non-virtual read leaves the frames already in `stack` and returns
        them, with `errorText` set — which `run:329-330` then shows in a message box *beside*
        the image. The reference's `error` group has no such row because every one of its
        six fails before the first frame, and the guard is transcribed rather than measured
        for exactly that reason: it is named here as the one branch of this method with no
        specimen.

        **`:407`'s `OutOfMemoryError` arm is not transcribed**, and the reason is that it is
        not reachable the same way: Java's heap is bounded by `-Xmx` and raises before the
        OS is asked, where CPython asks the OS and a 64-bit host answers until it swaps. The
        branch would be dead code with a citation.

        `except Exception` re-raises `NotTranscribed` first — see `run`'s docstring for the
        argument, which is the same one and is load-bearing in both places.
        """
        self.first_frame = first_frame                        # :399
        self.last_frame = last_frame                           # :400
        self.is_virtual = is_virtual                          # :401
        self.convert_to_gray = convert_to_gray                # :402
        self.flip_vertical = flip_vertical                    # :403
        IJ.show_progress(.001)                                # :404
        try:
            self.read_avi(path)                               # :405-406
        except NotTranscribed:
            raise
        except Exception as e:                                # :410
            self.error_text = exception_message(e)            # :411
            if (is_virtual or self.stack is None               # :412
                    or self.stack.size() == 0):
                return None                                   # :413
        finally:
            self.close_file(self.ra_file)                     # :415
            IJ.show_progress(1.0)                             # :418
        if self.is_virtual and self.frame_infos is not None:  # :420
            self.stack = self                                 # :421
        if self.stack is not None and self.cm is not None:    # :422
            self.stack.palette = self.cm                      # :423
        return self.stack                                     # :424

    def get_error_text(self):
        """getErrorText(), AVI_Reader.java:428-430."""
        return self.error_text                                # :429

    # -- the VirtualStack half ----------------------------------------------
    def get_processor(self, n):
        """getProcessor(int), AVI_Reader.java:435-464 — **one frame, re-read every call.**

        `synchronized` in ij1 and not here: PyFiji drives this from one thread, and a lock
        with no second thread is a claim about concurrency nobody can check.

        **It opens the file again rather than keeping `raFile`**, which is why a virtual AVI
        survives `makeStack`'s `finally { closeFile(raFile); }`. `:444`'s
        `new RandomAccessFile` can throw the same `FileNotFoundException` the committed cell
        records, and `:447-449` routes it into the same `error(exceptionMessage(e))` — so
        this is the second door onto that arm and the reference drives the first.
        """
        if (self.frame_infos is None or len(self.frame_infos) == 0        # :436
                or self.ra_file_path is None):
            return None                                       # :437
        n = self.translate(n)                                 # :438
        if n < 1 or n > len(self.frame_infos):                # :439
            raise ValueError(f"Argument out of range: {n}")   # :440
        pixels = None
        r_file = None
        try:
            r_file = RandomAccessFile(self.ra_file_path)      # :444
            frame_info = self.frame_infos[n - 1]              # :445
            pixels = self.read_frame(r_file, frame_info[0], int(frame_info[1]))     # :446
        except NotTranscribed:
            raise
        except Exception as e:                                # :447
            self.error(exception_message(e))                  # :448
            return None                                       # :449
        finally:
            self.close_file(r_file)                           # :451
        if pixels is None:                                    # :453
            return None
        # `:455-460` — the array's class picks the processor, and `cm` goes to the two that
        # take one. PyFiji's `Plane` carries both, so the three-way `instanceof` is the same
        # three-way test on the dtype `read_fixed_length_frame` chose.
        from pyfiji.ij1.image_processor import Plane

        return Plane(pixels, _image_type_of(pixels), palette=self.cm)

    def get_width(self):
        """getWidth(), AVI_Reader.java:467-469 — `dwWidth`, the **AVI header's** width."""
        return self.dw_width                                  # :468

    def get_height(self):
        """getHeight(), AVI_Reader.java:472-474 — `biHeight`, the **bitmap's** height.

        The pair is ij1's and it is not symmetric: the width comes from `avih` and the
        height from the `BITMAPINFOHEADER`, so a file whose two headers disagree reads as
        `dwWidth` x `biHeight` and neither `biWidth` nor `dwHeight` is used for anything
        but a log line. Every specimen in the reference has them equal, which is what makes
        this a reading rather than a measurement — and the comment is here so that nobody
        "fixes" it later.
        """
        return self.bi_height                                 # :473

    def size(self):
        """`ImageStack.size()`, which ij1 inherits and `getSize` below answers."""
        return self.get_size()

    def get_size(self):
        """getSize(), AVI_Reader.java:477-480."""
        if self.frame_infos is None:                          # :478
            return 0
        return len(self.frame_infos)                          # :479

    def get_slice_label(self, n):
        """getSliceLabel(int), AVI_Reader.java:483-487."""
        if (self.frame_infos is None or n < 1                 # :484
                or n > len(self.frame_infos)):
            raise ValueError(                                 # :485
                f"No Virtual Stack or argument out of range: {n}")
        return self.frame_label(self.frame_infos[n - 1][2])   # :486

    def delete_slice(self, n):
        """deleteSlice(int), AVI_Reader.java:491-496."""
        if self.frame_infos is None or len(self.frame_infos) == 0:     # :492
            return
        if n < 1 or n > len(self.frame_infos):                # :493
            raise ValueError(f"Argument out of range: {n}")   # :494
        del self.frame_infos[n - 1]                           # :495

    # -- the demuxer ---------------------------------------------------------
    def read_avi(self, path):
        """readAVI(String), AVI_Reader.java:558-625 — the read, in four decisions.

            if (!headerOK) openAndReadHeader(path);                           :559-560
            else raFile = new RandomAccessFile(file, "r");                    :562-563
            startTime += System.currentTimeMillis();                          :565
            if (lastFrame > 0)  lastFrameToRead = lastFrame;                  :567-568
            if (lastFrame < 0 && dwTotalFrames > 0) ...                       :569-570
            if (lastFrameToRead < firstFrame) return;                         :571-572

        **`:574`'s `isVirtual || firstFrame>1` is the whole index path**, and it is the one
        a *click* takes: `staticIsVirtual` is `true`, so the box is ticked and the reader
        goes looking for an index rather than scanning. `:577-580` tries the AVI-2 `indx`
        first and `:581-598` falls back to `idx1`; `:602-603` then returns without ever
        reading a frame, which is what makes a virtual open of a 500-frame file cheap.

        **`:591-596`'s four-gigabyte loop is refused by name.** It re-tries `idx1` at
        successive 4 GB offsets for an AVI-1 file whose index wrapped a 32-bit field, and
        `ARM_GAPS["oversized"]` says why there is no specimen. The guard is written so the
        refusal fires only for a file that is actually that large, which no file this
        repository holds is — so the arm is named and unreachable rather than skipped.
        """
        if not self.header_ok:                                # :559
            self.open_and_read_header(path)                   # :560
        else:
            self.ra_file = RandomAccessFile(path)             # :562-563
        self.start_time += _current_time_millis()             # :565
        if self.last_frame > 0:                               # :567
            self.last_frame_to_read = self.last_frame         # :568
        if self.last_frame < 0 and self.dw_total_frames > 0:  # :569
            self.last_frame_to_read = self.dw_total_frames + self.last_frame   # :570
        if self.last_frame_to_read < self.first_frame:        # :571
            return                                            # :572
        has_index = (self.dw_flags & AVIF_HASINDEX) != 0      # :573
        if self.is_virtual or self.first_frame > 1:           # :574
            self.frame_infos = []                             # :575
            if self.index_position > 0:                       # :577
                self.ra_file.seek(self.index_position)        # :578
                self.find_fourcc_and_read(FOURCC_indx, False, # :579
                                          self.index_position_end, False)
            if has_index and len(self.frame_infos) == 0:      # :581
                self.ra_file.seek(self.header_position_end)   # :582
                self.movi_position = self.find_fourcc_and_skip(                # :583
                    FOURCC_movi, True, self.file_size)
                if self.movi_position < 0:                    # :584
                    raise AviError("AVI File has no movie data")               # :585
                position_behind_movie = self.ra_file.get_file_pointer()         # :586
                while position_behind_movie < self.file_size - 8:               # :587
                    self.ra_file.seek(position_behind_movie)  # :590
                    if position_behind_movie > FOUR_GB:       # :591
                        _refuse(ARM_GAPS["oversized"])        # :592
                    next_position = self.find_fourcc_and_read(                  # :593
                        FOURCC_idx1, False, self.file_size, False)
                    if next_position >= 0:                    # :594
                        break                                 # :595
                    position_behind_movie += FOUR_GB          # :596
        if self.is_virtual and len(self.frame_infos) > 0:     # :602
            return                                            # :603
        self.ra_file.seek(self.header_position_end)           # :606
        if self.first_frame > 1 and len(self.frame_infos) > 0:          # :607
            frame_info = self.frame_infos[0]                  # :608
            self.ra_file.seek(frame_info[0] - 8)              # :609
            self.frame_number = self.first_frame              # :610
            self.read_movie_data(self.file_size)              # :613
        else:
            self.frame_number = 1                             # :615
            self.find_fourcc_and_read(FOURCC_movi, True, self.file_size, True)  # :616
        pos = self.ra_file.get_file_pointer()                 # :619
        while pos > 0 and pos < self.file_size and self.frame_number < self.last_frame_to_read + 1:
            pos = self.find_fourcc_and_read(FOURCC_RIFF, False, self.file_size, False)
        return                                                # :624

    def open_and_read_header(self, path):
        """openAndReadHeader(String), AVI_Reader.java:628-651 — **the committed cell's arm.**

            File file = new File(path);
            raFile = new RandomAccessFile(file, "r");                          :632-633
            fileSize = raFile.length();                                        :635
            int fileType = readInt();                                          :636
            if (fileType != FOURCC_RIFF) throw new Exception("Not an AVI file.");  :639-640
            aviSize = readInt() & SIZE_MASK;                                   :641
            int riffType = readInt();                                          :642
            if (riffType != FOURCC_AVI) throw new Exception("Not an AVI file."); :645-646
            findFourccAndRead(FOURCC_hdrl, true, fileSize, true);              :648

        **`:633` is the third statement and the first that can throw**, and what it throws
        for a path that does not exist is what `docs/wayfinder/command-effects.tsv:58`
        recorded. Not one byte of the RIFF walk below it ran on the measuring machine — so
        the 1,634 lines this row's queue entry was priced at would have changed neither of
        that cell's two keys, which is what `CELL_IS_THE_ERROR_ARM` says and what the
        `error` group of `docs/wayfinder/avi-reader-reference.tsv` now measures rather than
        argues.

        **The two `Not an AVI file.` throws are the same string from two different tests**,
        one on the file's magic and one on the RIFF form, and the `error` group drives both
        — `notriff` and `notavi` — to the identical message. A reader of the Log cannot tell
        them apart, and neither can a test that asserts only the message.
        """
        self.start_time = _current_time_millis()              # :629
        self.ra_file = RandomAccessFile(path)                 # :632-633
        self.ra_file_path = str(path)                         # :634
        self.file_size = self.ra_file.length()                # :635
        file_type = self.read_int()                           # :636
        if file_type != FOURCC_RIFF:                          # :639
            raise AviError("Not an AVI file.")                # :640
        self.avi_size = self.read_int() & SIZE_MASK           # :641
        riff_type = self.read_int()                           # :642
        if riff_type != FOURCC_AVI:                           # :645
            raise AviError("Not an AVI file.")                # :646
        self.find_fourcc_and_read(FOURCC_hdrl, True, self.file_size, True)      # :648
        self.start_time -= _current_time_millis()             # :649
        self.header_ok = True                                 # :650

    def read_avix(self, end_position):
        """readAVIX(long), AVI_Reader.java:654-663 — the second and later RIFF chunks."""
        riff_type = self.read_int()                           # :657
        if riff_type != FOURCC_AVIX:                          # :660
            raise AviError("Not an AVI file.")                # :661
        self.find_fourcc_and_read(FOURCC_movi, True, self.file_size, True)      # :662

    def find_fourcc_and_read(self, fourcc, is_list, end_position,
                             throw_not_found_exception):
        """findFourccAndRead, AVI_Reader.java:668-703 — **the walk, and it is a `do/while`.**

        The loop reads a type and a size, decides whether `nextPos` is sane, unwraps a
        `LIST`, and calls `readContents` when the type matches. `contentOk` is what breaks
        it, and `readContents` answering **false** — which only `:751-758`'s non-video
        stream and `:740-741`'s missing `strh` do — keeps the walk going. That is how the
        `audiofirst` specimen's 'auds' stream is skipped and `streamNumber` reaches 1.

        **`:682-689` is a damaged-file branch that writes a Log line and keeps reading.**
        It is the one place in this class where `errorText` is set without an exception, and
        the `IJ.log` at `:684` is the one logging statement not behind `verbose`. The first
        draft of `tools/avi_reader_reference.js` hit it by declaring a 56-byte audio stream
        header and writing 52, which is this branch catching the oracle's own bug.
        """
        next_pos = -1
        content_ok = False
        while True:
            type_ = self.read_type(end_position)              # :673
            if type_ == 0:                                    # :674
                if throw_not_found_exception:                 # :675
                    raise AviError(                           # :676
                        f"Required item '{fourcc_string(fourcc)}' not found")
                return -1                                     # :678
            size = self.read_int() & SIZE_MASK                # :680
            next_pos = self.ra_file.get_file_pointer() + size  # :681
            if next_pos > end_position or next_pos > self.file_size:            # :682
                self.error_text = (                           # :683
                    f"AVI File Error: '{fourcc_string(type_)}' @ 0x"
                    f"{self.ra_file.get_file_pointer() - 8:x} has invalid length. "
                    f"File damaged/truncated?")
                IJ.log(self.error_text)                       # :684
                if fourcc == FOURCC_movi:                     # :685
                    next_pos = self.file_size                 # :686
                else:
                    return -1                                 # :688
            if is_list and type_ == FOURCC_LIST:              # :690
                type_ = self.read_int()                       # :691
            if type_ == fourcc:                               # :694
                content_ok = self.read_contents(fourcc, next_pos)               # :695
            self.ra_file.seek(next_pos)                       # :698
            if content_ok:                                    # :699
                return next_pos                               # :700
        return next_pos                                       # :702 — unreachable, as in ij1

    def find_fourcc_and_skip(self, fourcc, is_list, end_position):
        """findFourccAndSkip, AVI_Reader.java:709-726 — position, do not read.

        **It returns `chunkPos`, which is the position of the fourcc that follows a LIST's
        size** — so for 'movi' the answer is where the four characters `movi` sit, and that
        is what `readOldFrameIndex:917` adds to a relative `dwOffset`. Getting this four
        bytes wrong makes every `idx1` entry point four bytes into a chunk header, which
        `:937`'s own check would then reject — see that method.
        """
        while True:
            type_ = self.read_type(end_position)              # :711
            if type_ == 0:                                    # :712
                return -1                                     # :713
            size = self.read_int() & SIZE_MASK                # :714
            chunk_pos = self.ra_file.get_file_pointer()       # :715
            next_pos = chunk_pos + size                       # :716
            if is_list and type_ == FOURCC_LIST:              # :717
                type_ = self.read_int()                       # :718
            self.ra_file.seek(next_pos)                       # :722
            if type_ == fourcc:                               # :723
                return chunk_pos                              # :724

    def read_contents(self, fourcc, end_position):
        """readContents, AVI_Reader.java:729-779 — the switch the walk dispatches through."""
        if fourcc == FOURCC_hdrl:                             # :731
            self.header_position_end = end_position           # :732
            self.find_fourcc_and_read(FOURCC_avih, False, end_position, True)   # :733
            self.find_fourcc_and_read(FOURCC_strl, True, end_position, True)    # :734
            return True                                       # :735
        if fourcc == FOURCC_avih:                             # :736
            self.read_avi_header()                            # :737
            return True                                       # :738
        if fourcc == FOURCC_strl:                             # :739
            next_position = self.find_fourcc_and_read(        # :740
                FOURCC_strh, False, end_position, False)
            if next_position < 0:                             # :741
                return False
            self.index_position = self.find_fourcc_and_read(  # :742
                FOURCC_strf, False, end_position, True)
            self.index_position_end = end_position            # :743
            self.index_for_counting_only = True               # :744
            self.total_frames_from_index = 0                  # :745
            next_position = self.find_fourcc_and_read(        # :746
                FOURCC_indx, False, end_position, False)
            if next_position > 0 and self.total_frames_from_index > self.dw_total_frames:
                self.dw_total_frames = self.total_frames_from_index             # :748
            self.index_for_counting_only = False              # :749
            return True                                       # :750
        if fourcc == FOURCC_strh:                             # :751
            stream_type = self.read_int()                     # :752
            if stream_type != FOURCC_vids:                    # :753
                self.stream_number += 1                       # :756
                return False                                  # :757
            self.read_stream_header()                         # :759
            return True                                       # :760
        if fourcc == FOURCC_strf:                             # :761
            self.read_bit_map_info(end_position)              # :762
            return True                                       # :763
        if fourcc in (FOURCC_indx, FOURCC_ix00):              # :764-765
            self.read_avi2_index(end_position)                # :766
            return True                                       # :767
        if fourcc == FOURCC_idx1:                             # :768
            self.read_old_frame_index(end_position)           # :769
            return True                                       # :770
        if fourcc == FOURCC_RIFF:                             # :771
            self.read_avix(end_position)                      # :772
            return True                                       # :773
        if fourcc == FOURCC_movi:                             # :774
            self.read_movie_data(end_position)                # :775
            return True                                       # :776
        raise AviError(f"Program error, type {fourcc_string(fourcc)}")          # :778

    def read_avi_header(self):
        """readAviHeader, AVI_Reader.java:781-807 — ten little-endian ints, 'avih'."""
        self.dw_micro_sec_per_frame = self.read_int()         # :782
        self.dw_max_bytes_per_sec = self.read_int()           # :783
        self.dw_reserved1 = self.read_int()                   # :784
        self.dw_flags = self.read_int()                       # :785
        self.dw_total_frames = self.read_int()                # :786
        self.dw_initial_frames = self.read_int()              # :787
        self.dw_streams = self.read_int()                     # :788
        self.dw_suggested_buffer_size = self.read_int()       # :789
        self.dw_width = self.read_int()                       # :790
        self.dw_height = self.read_int()                      # :791
        # `:792` — `dwReserved[4]` follows and is not read. The chunk's declared size is
        # what moves the pointer past it, not a seek here.

    def read_stream_header(self):
        """readStreamHeader, AVI_Reader.java:809-841 — eleven ints and the two chunk ids.

        **`:839-840` is where the stream number becomes a four-character code.** `type0xdb`
        is `'00db' + (streamNumber<<8)`, and because the fourcc is stored little-endian that
        addition lands on the *second* character — so stream 1 is '01db' and not '00dc'.
        ij1's own comment says `(inverse byte order!)`, and the `audiofirst` specimen in the
        reference is the one that proves it: an 'auds' stream in front bumps `streamNumber`
        to 1 and the video chunks really are '01db'.
        """
        self.fcc_stream_handler = self.read_int()             # :810
        self.dw_stream_flags = self.read_int()                # :811
        self.dw_priority_language = self.read_int()           # :812
        self.dw_stream_initial_frames = self.read_int()       # :813
        self.dw_stream_scale = self.read_int()                # :814
        self.dw_stream_rate = self.read_int()                 # :815
        self.dw_stream_start = self.read_int()                # :816
        self.dw_stream_length = self.read_int()               # :817
        self.dw_stream_suggested_buffer_size = self.read_int()   # :818
        self.dw_stream_quality = self.read_int()              # :819
        self.dw_stream_sample_size = self.read_int()          # :820
        if self.dw_stream_sample_size > 1:                    # :836
            raise AviError(                                   # :837
                f"Video stream with {self.dw_stream_sample_size} "
                "(more than 1) frames/chunk not supported")
        self.type_0xdb = FOURCC_00db + (self.stream_number << 8)   # :839
        self.type_0xdc = FOURCC_00dc + (self.stream_number << 8)   # :840

    def read_avi2_index(self, end_position):
        """readAvi2Index, AVI_Reader.java:845-911 — count or locate OpenDML frames.

        The header pass (:744-749) counts every entry in matching standard indices.
        The second pass (:577-580) records payload positions in index order. Blank
        entries still occupy a frame number and thus affect later timestamps.
        """
        longs_per_entry = self.read_short()                   # AVI_Reader.java:846
        self.ra_file.read_byte()                              # AVI_Reader.java:847 — subtype
        index_type = self.ra_file.read_byte()                 # AVI_Reader.java:848
        entries_in_use = self.read_int()                      # AVI_Reader.java:849
        chunk_id = self.read_int()                            # AVI_Reader.java:850
        base_offset = self.read_long()                        # AVI_Reader.java:851
        self.read_int()                                       # AVI_Reader.java:852 — reserved

        if index_type == AVI_INDEX_OF_INDEXES:                # AVI_Reader.java:865
            if longs_per_entry != 4:                          # AVI_Reader.java:866
                return
            for _ in range(entries_in_use):                   # AVI_Reader.java:867
                offset = self.read_long()                     # AVI_Reader.java:868
                size = self.read_int()                        # AVI_Reader.java:869
                self.read_int()                               # AVI_Reader.java:870 — duration
                next_entry = self.ra_file.get_file_pointer()  # AVI_Reader.java:873
                self.ra_file.seek(offset)                     # AVI_Reader.java:874
                self.find_fourcc_and_read(                    # AVI_Reader.java:875
                    FOURCC_ix00, False, offset + size, False)
                self.ra_file.seek(next_entry)                 # AVI_Reader.java:876
                if self.frame_number > self.last_frame_to_read:  # AVI_Reader.java:877
                    break
        elif index_type == AVI_INDEX_OF_CHUNKS:               # AVI_Reader.java:879
            if longs_per_entry != 2:                          # AVI_Reader.java:884
                return
            if chunk_id not in (self.type_0xdb, self.type_0xdc):  # AVI_Reader.java:885-889
                return
            if self.index_for_counting_only:                  # AVI_Reader.java:891
                self.total_frames_from_index += entries_in_use  # AVI_Reader.java:892
                return                                        # AVI_Reader.java:893
            for _ in range(entries_in_use):                   # AVI_Reader.java:895
                offset = self.read_int() & SIZE_MASK          # AVI_Reader.java:896
                pos = base_offset + offset                    # AVI_Reader.java:897
                size = self.read_int()                        # AVI_Reader.java:898
                if self.is_virtual:                           # AVI_Reader.java:899
                    IJ.show_progress(self.frame_number / self.last_frame_to_read)
                if self.frame_number >= self.first_frame and size > 0:  # AVI_Reader.java:900
                    self.frame_infos.append(                  # AVI_Reader.java:901
                        [pos, size, self.frame_number * self.dw_micro_sec_per_frame])
                self.frame_number += 1                        # AVI_Reader.java:905
                if self.frame_number > self.last_frame_to_read:  # AVI_Reader.java:906
                    break

    def read_old_frame_index(self, end_position):
        """readOldFrameIndex, AVI_Reader.java:914-963 — 'idx1', sixteen bytes an entry.

        **`dwOffset` is relative to one of two things and ij1 finds out which by looking.**
        `:917`'s `offsetsToTry` is `{0, (int)moviPosition}`; for the first usable entry it
        seeks each candidate in turn and reads the four bytes there, keeping the one whose
        fourcc equals the entry's own `dwChunkId` (`:929-945`). So a file written either way
        reads, and a file written neither way returns with no frames rather than throwing.
        `AVI_Writer` writes offsets relative to 'movi', and the reference's `synth` group
        drives that arm; the absolute arm is named and has no specimen.

        **`frameInfos` stores `framePos+8`** (`:952`) — past the chunk header — where
        `readMovieData:1140` stores `pos`, which is already past it. Two code paths, one
        convention, and the eight bytes are the difference between a frame and a fourcc.
        """
        offset = -1                                           # :916
        offsets_to_try = (0, int(self.movi_position))         # :917
        last_frame_pos = 0                                    # :918
        while True:
            if (self.ra_file.get_file_pointer() + 16) > end_position:           # :920
                break
            dw_chunk_id = self.read_int()                     # :922
            self.read_int()                                   # :923 — dwFlags, unused
            dw_offset = self.read_int()                       # :924
            dw_size = self.read_int()                         # :925
            if ((dw_chunk_id == self.type_0xdb                # :928
                 or dw_chunk_id == self.type_0xdc) and dw_size > 0):
                if offset < 0:                                # :929
                    temp = self.ra_file.get_file_pointer()    # :930
                    for candidate in offsets_to_try:          # :931
                        pos = (dw_offset + candidate) & SIZE_MASK              # :932
                        if pos < self.movi_position:          # :933
                            continue
                        self.ra_file.seek(pos)                # :934
                        chunk_id_at_pos = self.read_int()     # :935
                        if chunk_id_at_pos == dw_chunk_id:    # :937
                            offset = candidate                # :938
                            break                             # :939
                    self.ra_file.seek(temp)                   # :944
                    if offset < 0:                            # :945
                        return                                # :945
                frame_pos = (dw_offset & SIZE_MASK) + offset  # :947
                if self.is_oversized_avi1:                    # :948
                    _refuse(ARM_GAPS["oversized"])            # :949
                last_frame_pos = frame_pos                    # :950
                if self.frame_number >= self.first_frame:     # :951
                    self.frame_infos.append(                  # :952
                        [frame_pos + 8, dw_size,
                         self.frame_number * self.dw_micro_sec_per_frame])
                self.frame_number += 1                        # :956
                if self.frame_number > self.last_frame_to_read:                 # :957
                    break                                     # :957
        del last_frame_pos                                    # `:918`'s only other reader
                                                              # is the refused :949 loop

    def read_bit_map_info(self, end_position):
        """readBitMapInfo, AVI_Reader.java:967-1112 — eleven fields and a switch of sixteen.

        The switch decides four things at once — `dataCompression`, `dataTopDown`,
        `allowedBitCount` and whether a palette follows — and **`:1020-1027` is a fallthrough
        nobody would write twice**: `UYVY` and `UYNV` set `dataTopDown = true` and then fall
        into `CYUV`/`V422`, which do not, so four names share one body and two of them are
        top-down. Transcribed as the four-name test it is.

        **One of ij1's twenty-eight compression constants reaches no `case`, and it is the
        one whose value is in the wrong variable**: `Y422_COMPRESSION` (`:165`) holds the
        fourcc `UYNV` and `UYNV_COMPRESSION` (`:166`) holds `Y422`, so `:1021`'s
        `case UYNV_COMPRESSION:` decodes a `Y422` file and a `UYNV` file falls to `default`.
        See those two declarations, and the `y422` and `uynv` rows of the reference, which
        measure both halves. `UNUSED_COMPRESSION_CODES` is the one that cannot be reached.

        `:1084-1086`'s `spaceForPalette` is `endPosition - getFilePointer()`, so **whether a
        default palette is invented at all depends on how long the `strf` chunk is** — a
        40-byte one leaves no space and `biClrUsed` stays zero, and one byte more makes it
        `1<<biBitCount`. The `pal4` specimen pins the `biClrUsed>0` arm and `y800` the arm
        where `readPalette` was never true.
        """
        self.bi_size = self.read_int()                        # :968
        self.bi_width = self.read_int()                       # :969
        self.bi_height = self.read_int()                      # :970
        self.bi_planes = self.read_short()                    # :971
        self.bi_bit_count = self.read_short()                 # :972
        self.bi_compression = self.read_int()                 # :973
        self.bi_size_image = self.read_int()                  # :974
        self.bi_x_pels_per_meter = self.read_int()            # :975
        self.bi_y_pels_per_meter = self.read_int()            # :976
        self.bi_clr_used = self.read_int()                    # :977
        self.bi_clr_important = self.read_int()               # :978

        allowed_bit_count = 0                                 # :993
        read_palette = False                                  # :994
        comp = self.bi_compression
        if comp in (NO_COMPRESSION, NO_COMPRESSION_RGB, NO_COMPRESSION_RAW):    # :996-998
            self.data_compression = NO_COMPRESSION            # :999
            self.data_top_down = self.bi_height < 0           # :1000
            allowed_bit_count = 8 | BITMASK24 | 32            # :1001
            read_palette = self.bi_bit_count <= 8             # :1002
        elif comp in (NO_COMPRESSION_Y8, NO_COMPRESSION_GREY,  # :1004-1006
                      NO_COMPRESSION_Y800):
            self.data_top_down = True                         # :1007
            self.data_compression = NO_COMPRESSION            # :1008
            allowed_bit_count = 8                             # :1009
        elif comp in (NO_COMPRESSION_Y16, NO_COMPRESSION_MIL):  # :1011-1012
            self.data_compression = NO_COMPRESSION            # :1013
            allowed_bit_count = 16                            # :1014
        elif comp == AYUV_COMPRESSION:                        # :1016
            self.data_compression = AYUV_COMPRESSION          # :1017
            allowed_bit_count = 32                            # :1018
        elif comp in (UYVY_COMPRESSION, UYNV_COMPRESSION,     # :1020-1025
                      CYUV_COMPRESSION, V422_COMPRESSION):
            if comp in (UYVY_COMPRESSION, UYNV_COMPRESSION):  # :1020-1022
                self.data_top_down = True
            self.data_compression = UYVY_COMPRESSION          # :1025
            allowed_bit_count = 16                            # :1026
        elif comp in (YUY2_COMPRESSION, YUNV_COMPRESSION,     # :1028-1030
                      YUYV_COMPRESSION):
            self.data_top_down = True                         # :1031
            self.data_compression = YUY2_COMPRESSION          # :1032
            allowed_bit_count = 16                            # :1033
        elif comp == YVYU_COMPRESSION:                        # :1035
            self.data_top_down = True                         # :1036
            self.data_compression = YVYU_COMPRESSION          # :1037
            allowed_bit_count = 16                            # :1038
        elif comp in (IYUV_COMPRESSION, I420_COMPRESSION,     # :1040-1044
                      YV12_COMPRESSION, NV12_COMPRESSION,
                      NV21_COMPRESSION):
            self.data_compression = (                         # :1045-1046
                I420_COMPRESSION if self.data_compression == IYUV_COMPRESSION
                else self.bi_compression)
            self.data_top_down = self.bi_height > 0           # :1047
            self.is_planar_format = True                      # :1048
            allowed_bit_count = 12                            # :1049
        elif comp in (JPEG_COMPRESSION, JPEG_COMPRESSION2,    # :1051-1054
                      JPEG_COMPRESSION3, MJPG_COMPRESSION):
            self.data_compression = JPEG_COMPRESSION          # :1055
            self.variable_length = True                       # :1056
        elif comp in (PNG_COMPRESSION, PNG_COMPRESSION2, PNG_COMPRESSION3):     # :1058-1060
            self.variable_length = True                       # :1061
            self.data_compression = PNG_COMPRESSION           # :1062
        else:
            raise AviError(                                   # :1065-1066
                f"Unsupported compression: {comp & SIZE_MASK:x}"
                + (f" '{fourcc_string(comp)}'" if comp >= 0x20202020 else ""))

        bit_count_test = BITMASK24 if self.bi_bit_count == 24 else self.bi_bit_count  # :1069
        if allowed_bit_count != 0 and (bit_count_test & allowed_bit_count) == 0:      # :1070
            raise AviError(                                   # :1071-1072
                f"Unsupported: {self.bi_bit_count} bits/pixel for compression "
                f"'{fourcc_string(self.bi_compression)}'")

        if self.bi_height < 0:                                # :1074
            self.bi_height = -self.bi_height                  # :1075

        if self.is_planar_format and (self.bi_width & 1 or self.bi_height & 1):  # :1077
            raise AviError(                                   # :1078
                f"Odd size ({self.bi_width}x{self.bi_height}) unsupported with "
                f"{fourcc_string(self.bi_compression)} compression")
        self.scan_line_size = (                               # :1080-1081
            (self.bi_width * self.bi_bit_count) // 8 if self.is_planar_format
            else ((self.bi_width * self.bi_bit_count + 31) // 32) * 4)

        space_for_palette = end_position - self.ra_file.get_file_pointer()      # :1084
        if read_palette and self.bi_clr_used == 0 and space_for_palette != 0:   # :1085
            self.bi_clr_used = 1 << self.bi_bit_count         # :1086

        if read_palette and self.bi_clr_used > 0:             # :1096
            if space_for_palette < self.bi_clr_used * 4:      # :1099
                raise AviError(                               # :1100
                    f"Not enough data ({space_for_palette}) for palette of size "
                    f"{self.bi_clr_used * 4}")
            table = np.zeros((self.bi_clr_used, 3), dtype=np.uint8)             # :1101-1103
            for i in range(self.bi_clr_used):                 # :1104
                table[i, 2] = self.ra_file.read_byte()        # :1105 — blue
                table[i, 1] = self.ra_file.read_byte()        # :1106 — green
                table[i, 0] = self.ra_file.read_byte()        # :1107 — red
                self.ra_file.read_byte()                      # :1108 — and a fourth, dropped
            self.cm = table                                   # :1110

    def read_movie_data(self, end_position):
        """readMovieData, AVI_Reader.java:1115-1154 — the chunk loop over 'movi'.

            while (true) {
                int type = readType(endPosition); if (type==0) break;         :1126-1127
                long size = readInt() & SIZE_MASK;                            :1128
                if ((type==type0xdb || type==type0xdc) && size>0) { ... }     :1134
                if (nextPos > endPosition) break;                             :1151
                raFile.seek(nextPos); }                                       :1152

        **`:1123-1124` builds the stack `dwWidth` wide and `biHeight` tall**, which is the
        asymmetric pair `get_width` and `get_height` answer; see those.

        **The virtual arm stores `pos` and the in-memory arm reads the frame**, and the two
        differ by eight bytes from `readOldFrameIndex`'s convention — that method adds 8 to
        a chunk-header position and this one is already past the header. Both end up
        pointing at the first pixel byte, by different arithmetic, and a transcription that
        unified them would be right on one path and eight bytes out on the other.
        """
        if self.is_virtual:                                   # :1120
            if self.frame_infos is None:                      # :1121
                self.frame_infos = []                         # :1122
        elif self.stack is None:                              # :1123
            self.stack = image_stack.Stack(self.dw_width, self.bi_height, None)  # :1124
        while True:                                           # :1125
            type_ = self.read_type(end_position)              # :1126
            if type_ == 0:                                    # :1127
                break
            size = self.read_int() & SIZE_MASK                # :1128
            pos = self.ra_file.get_file_pointer()             # :1129
            next_pos = pos + size                             # :1130
            if (next_pos > end_position and next_pos < self.file_size - 8       # :1131
                    and self.file_size > FOUR_GB):
                end_position = self.file_size                 # :1132
            if (type_ == self.type_0xdb or type_ == self.type_0xdc) and size > 0:  # :1134
                IJ.show_progress(self.frame_number / self.last_frame_to_read)   # :1135
                if self.frame_number >= self.first_frame:     # :1138
                    if self.is_virtual:                       # :1139
                        self.frame_infos.append(              # :1140
                            [pos, size,
                             self.frame_number * self.dw_micro_sec_per_frame])
                    else:
                        pixels = self.read_frame(self.ra_file, pos, int(size))  # :1142
                        label = self.frame_label(              # :1143
                            self.frame_number * self.dw_micro_sec_per_frame)
                        self._add_slice(pixels, label)        # :1144
                self.frame_number += 1                        # :1147
                if self.frame_number > self.last_frame_to_read:                 # :1148
                    break                                     # :1148
            if next_pos > end_position:                       # :1151
                break
            self.ra_file.seek(next_pos)                       # :1152

    def _add_slice(self, pixels, label):
        """`stack.addSlice(label, pixels)` with ij1's own bit-depth-from-the-array rule.

        Not an ij1 method. `ImageStack.addSlice(String, Object)` takes whatever array it is
        handed and `getBitDepth` derives the depth from its class later
        (`ImageStack.java:634-638`); `image_stack.Stack.add_slice` refuses a stack whose
        `image_type` is still `None`, deliberately, because *"ij1 would take the array and
        let `getBitDepth` disagree with the caller later, which is a class of bug a port can
        simply not have"*. So the derivation happens here, once, on the first slice, out of
        the same dtype ij1 reads the class of — and every later slice goes through
        `add_slice`'s own check, which is ij1's missing one.
        """
        if self.stack.image_type is None:
            self.stack.image_type = _image_type_of(pixels)
        self.stack.add_slice(pixels, label)

    def read_frame(self, r_file, file_pos, size):
        """readFrame, AVI_Reader.java:1157-1166 — seek, then branch on `variableLength`."""
        r_file.seek(file_pos)                                 # :1159
        if self.variable_length:                              # :1162
            return self.read_compressed_frame(r_file, size)   # :1163
        return self.read_fixed_length_frame(r_file, size)     # :1165

    def read_compressed_frame(self, r_file, size):
        """readCompressedFrame, AVI_Reader.java:1171-1192 — JPEG/MJPG/PNG via Pillow/awt_image."""
        import io

        from PIL import Image, UnidentifiedImageError

        from pyfiji.ij1 import awt_image, image_processor, type_converter

        raw = r_file.read(size)                               # :1173
        if not raw:
            raise AviError("can't read frame, ImageIO returns null")             # :1175
        if self.bi_compression == MJPG_COMPRESSION:           # :1173
            raw = _insert_mjpg_huffman_tables(raw)
        ip = None
        if raw[:3] == b"\xff\xd8\xff":
            try:
                sampling = awt_image.jpeg_sampling(raw)
            except NotTranscribed:
                sampling = ()
            if sampling and awt_image.needs_replicated_upsampling(sampling):
                rgb = awt_image._decode_440(raw)
                packed = (
                    np.uint32(0xFF000000)
                    | (rgb[..., 0].astype(np.uint32) << 16)
                    | (rgb[..., 1].astype(np.uint32) << 8)
                    | rgb[..., 2].astype(np.uint32)
                )
                ip = image_processor.Plane(packed, image_plus.COLOR_RGB)
        if ip is None:
            try:
                with Image.open(io.BytesIO(raw)) as im:       # :1174
                    im.load()
                    mode = im.mode
                    is_binary_png = (
                        mode == "P"
                        and raw[:4] == b"\x89PNG"
                        and awt_image._png_header(raw)[0] < 8
                    )
                    if mode == "L":                           # :1178-1179 TYPE_BYTE_GRAY
                        ip = image_processor.Plane(
                            np.asarray(im, dtype=np.uint8).copy(), image_plus.GRAY8)
                    elif mode == "P" and not is_binary_png:   # :1180-1182 TYPE_BYTE_INDEXED
                        flat = im.getpalette()
                        n_entries = len(flat) // 3
                        self.cm = np.array(
                            flat[:n_entries * 3], dtype=np.uint8).reshape(n_entries, 3)
                        ip = image_processor.Plane(
                            np.asarray(im, dtype=np.uint8).copy(), image_plus.GRAY8,
                            palette=self.cm)
                    elif mode == "RGBA":                      # :1184 ColorProcessor
                        rgba = np.asarray(im, dtype=np.uint32)
                        packed = (
                            (rgba[..., 3] << 24)
                            | (rgba[..., 0] << 16)
                            | (rgba[..., 1] << 8)
                            | rgba[..., 2]
                        )
                        ip = image_processor.Plane(packed, image_plus.COLOR_RGB)
                    else:                                     # :1184 ColorProcessor
                        rgb = np.asarray(im.convert("RGB"), dtype=np.uint32)
                        packed = (
                            np.uint32(0xFF000000)
                            | (rgb[..., 0] << 16)
                            | (rgb[..., 1] << 8)
                            | rgb[..., 2]
                        )
                        ip = image_processor.Plane(packed, image_plus.COLOR_RGB)
            except UnidentifiedImageError as exc:
                raise AviError("can't read frame, ImageIO returns null") from exc  # :1175
        if self.convert_to_gray:                              # :1185
            ip = type_converter.convert_to_byte(ip, False)    # :1186
        if self.flip_vertical:                                # :1187
            ip = image_processor.flip_vertical(ip)            # :1188
        if ip.width != self.dw_width or ip.height != self.bi_height:            # :1189
            ip = image_processor.resize(ip, self.dw_width, self.bi_height)      # :1190
        return ip.pixels                                      # :1191

    def read_fixed_length_frame(self, r_file, size):
        """readFixedLengthFrame, AVI_Reader.java:1197-1239 — one uncompressed frame.

            if (size < scanLineSize*biHeight) size = scanLineSize*biHeight;   :1198-1199
            byte[] rawData = new byte[size]; int n = rFile.read(...);         :1200-1201
            if (n < rawData.length) throw new Exception("Frame ended ...");   :1202-1203
            boolean topDown = flipVertical ? !dataTopDown : dataTopDown;      :1205

        **`:1198`'s "bugfix for RGB odd-width files" enlarges the read past the chunk's own
        declared size**, so a frame whose `idx1` entry understates it is read to the end of
        its scan lines anyway — and then `:1202` throws if the file could not supply them.
        The two statements are a pair: the first makes the read optimistic and the second is
        what turns a truncated file into a message instead of a short array.

        **The row order is one expression and it is the only place `flipVertical` acts.**
        `offset` starts at `0` or `(biHeight-1)*dwWidth` and steps by `±dwWidth`, which is
        the output row running forwards or backwards while `rawOffset` always runs forwards
        — so a flip is a reversal of the destination and never of the source.
        """
        if size < self.scan_line_size * self.bi_height:       # :1198
            size = self.scan_line_size * self.bi_height       # :1199
        raw_data = r_file.read(size)                          # :1200-1201
        if len(raw_data) < size:                              # :1202
            raise AviError(                                   # :1203
                f"Frame ended prematurely after {len(raw_data)} bytes")
        raw = np.frombuffer(raw_data, dtype=np.uint8)
        top_down = (not self.data_top_down) if self.flip_vertical else self.data_top_down
        w = self.dw_width                                     # :1211 and friends
        h = self.bi_height
        if self.bi_bit_count <= 8 or self.convert_to_gray:    # :1210
            pixels = np.zeros((h, w), dtype=np.uint8)         # :1211
        elif self.bi_bit_count == 16 and self.data_compression == NO_COMPRESSION:  # :1213
            pixels = np.zeros((h, w), dtype=np.uint16)        # :1214
        else:
            pixels = np.zeros((h, w), dtype=np.uint32)        # :1217
        if self.is_planar_format and not self.convert_to_gray:                  # :1220
            self.unpack_planar_image(raw, pixels, top_down)   # :1221
            return pixels
        row = 0 if top_down else h - 1                        # :1223
        raw_offset = 0                                        # :1224
        for _i in range(h - 1, -1, -1):                       # :1225
            if self.bi_bit_count <= 8 or self.is_planar_format:                 # :1226
                self.unpack8bit(raw, raw_offset, pixels, row, w)                # :1227
            elif self.convert_to_gray:                        # :1228
                self.unpack_gray(raw, raw_offset, pixels, row, w)               # :1229
            elif (self.bi_bit_count == 16                     # :1230
                  and self.data_compression == NO_COMPRESSION):
                self.unpack_short(raw, raw_offset, pixels, row, w)              # :1231
            else:
                self.unpack(raw, raw_offset, pixels, row, w)  # :1233
            raw_offset += w if self.is_planar_format else self.scan_line_size   # :1234
            row += 1 if top_down else -1                      # :1235
        return pixels                                         # :1238

    # -- the four line unpackers --------------------------------------------
    def unpack8bit(self, raw_data, raw_offset, pixels, row, w):
        """unpack8bit, AVI_Reader.java:1242-1245 — one line, byte for byte."""
        pixels[row, :w] = raw_data[raw_offset:raw_offset + w]                   # :1244

    def unpack_gray(self, raw_data, raw_offset, pixels, row, w):
        """unpackGray, AVI_Reader.java:1248-1268 — the `Convert to Grayscale` box.

            pixels[j++] = (byte)((b0*934 + b1*4809 + b2*2449 + 4096)>>13);     :1257

        Three integers summing to 8192 and a rounding term of half of it: 0.114, 0.587 and
        0.299 of 8192 to the nearest whole number, applied to the *stored* order, which on
        Windows is blue, green, red. So `b0` is the blue byte and the comment beside it
        reads `0.299*R+0.587*G+0.114*B` — correct, and in the reverse order from the
        arithmetic it annotates.

        **IT READS THREE BYTES PER PIXEL WHATEVER `biBitCount` SAYS, AND THAT IS AN ij1
        DEFECT THIS PORT REPRODUCES** (ADR 0005). `readFixedLengthFrame:1228` sends every
        `convertToGray` frame here except an 8-bit one, so a 16-bit 'Y16 ' movie opened with
        the box ticked walks off the end of its own scan line. Measured: the `y16/convert`
        row of `docs/wayfinder/avi-reader-reference.tsv` is
        `java.lang.ArrayIndexOutOfBoundsException: 48` at `AVI_Reader.java:1253`, `makeStack`
        returns null and the row's `error` cell carries a JDK stack trace. PyFiji raises
        `IndexError`, which `exception_message` spells with the same Java class name — the
        two frames below it are `JAVA_FRAMES_ABSENT`, as they are for the committed cell.

        The `dataCompression != 0` arm at `:1259-1267` is the YUV one and is refused with
        the rest of them in `read_bit_map_info`, so it is unreachable here.
        """
        if self.data_compression != 0:                        # :1251
            k = raw_offset                                    # :1250
            if self.data_compression in (UYVY_COMPRESSION, AYUV_COMPRESSION):   # :1260
                k += 1                                        # :1261
            step = 4 if self.data_compression == AYUV_COMPRESSION else 2        # :1262
            pixels[row, :w] = raw_data[k:k + step * w:step]   # :1263-1266
            return
        step = 4 if self.bi_bit_count == 32 else 3            # :1253-1256
        if raw_offset + step * w > raw_data.size:
            # ij1 reads `rawData[k++]` one byte at a time, so the index the JVM names is the
            # **first** that is out of bounds — which is the array's own length whenever the
            # line started inside it. Measured: the `y16/convert` row of the reference says
            # `48` for a 48-byte frame, where a first draft computed the *last* index it
            # wanted and said 50.
            raise IndexError(str(max(raw_offset, raw_data.size)))               # :1253-1255
        line = raw_data[raw_offset:raw_offset + step * w].reshape(w, step).astype(np.int32)
        grey = (line[:, 0] * 934 + line[:, 1] * 4809          # :1257
                + line[:, 2] * 2449 + 4096) >> 13
        pixels[row, :w] = grey.astype(np.uint8)

    def unpack_short(self, raw_data, raw_offset, pixels, row, w):
        """unpackShort, AVI_Reader.java:1271-1277 — little-endian 16-bit, one line."""
        line = raw_data[raw_offset:raw_offset + 2 * w].reshape(w, 2).astype(np.uint16)
        pixels[row, :w] = line[:, 0] | (line[:, 1] << 8)      # :1275

    def unpack(self, raw_data, raw_offset, pixels, row, w):
        """unpack, AVI_Reader.java:1280-1336 — RGB and four interleaved YUV orders."""
        comp = self.data_compression
        if comp == NO_COMPRESSION:                            # :1284
            step = 4 if self.bi_bit_count == 32 else 3        # :1289
            line = raw_data[raw_offset:raw_offset + step * w].reshape(w, step).astype(np.uint32)
            pixels[row, :w] = (0xFF000000 | line[:, 0]        # :1290
                               | (line[:, 1] << 8) | (line[:, 2] << 16))
        elif comp == YUY2_COMPRESSION:                        # :1293
            pairs = w // 2
            if pairs > 0:
                q = raw_data[raw_offset:raw_offset + 4 * pairs].reshape(pairs, 4).astype(np.int32)
                u = q[:, 1] - 128                             # :1296
                v = q[:, 3] - 128                             # :1298
                pixels[row, 0:2 * pairs:2] = _yuv_to_rgb(q[:, 0], u, v)         # :1299
                pixels[row, 1:2 * pairs:2] = _yuv_to_rgb(q[:, 2], u, v)         # :1300
        elif comp == UYVY_COMPRESSION:                        # :1303
            pairs = w // 2
            if pairs > 0:
                q = raw_data[raw_offset:raw_offset + 4 * pairs].reshape(pairs, 4).astype(np.int32)
                u = q[:, 0] - 128                             # :1305
                v = q[:, 2] - 128                             # :1307
                pixels[row, 0:2 * pairs:2] = _yuv_to_rgb(q[:, 1], u, v)         # :1309
                pixels[row, 1:2 * pairs:2] = _yuv_to_rgb(q[:, 3], u, v)         # :1310
        elif comp == YVYU_COMPRESSION:                        # :1313
            pairs = w // 2
            if pairs > 0:
                q = raw_data[raw_offset:raw_offset + 4 * pairs].reshape(pairs, 4).astype(np.int32)
                v = q[:, 1] - 128                             # :1316
                u = q[:, 3] - 128                             # :1318
                pixels[row, 0:2 * pairs:2] = _yuv_to_rgb(q[:, 0], u, v)         # :1319
                pixels[row, 1:2 * pairs:2] = _yuv_to_rgb(q[:, 2], u, v)         # :1320
        elif comp == AYUV_COMPRESSION:                        # :1323
            q = raw_data[raw_offset:raw_offset + 4 * w].reshape(w, 4).astype(np.int32)
            pixels[row, :w] = _yuv_to_rgb(                    # :1325-1329
                q[:, 1], q[:, 3] - 128, q[:, 2] - 128)

    def unpack_planar_image(self, raw_data, c_pixels, top_down):
        """unpackPlanarImage, AVI_Reader.java:1337-1367 — YV12, I420, NV12, NV21."""
        w, h = self.dw_width, self.dw_height                  # :1338
        u_p = w * h                                           # :1339
        v_p = w * h                                           # :1339
        uv_inc = (2 if self.data_compression in (NV12_COMPRESSION, NV21_COMPRESSION)
                  else 1)                                     # :1340-1341
        if self.data_compression == YV12_COMPRESSION:         # :1342
            u_p += (w * h) // 4                               # :1343
        elif self.data_compression == I420_COMPRESSION:       # :1344
            v_p += (w * h) // 4                               # :1345
        elif self.data_compression == NV12_COMPRESSION:       # :1346
            v_p += 1                                          # :1347
        else:                                                 # :1348 — NV21_COMPRESSION
            u_p += 1                                          # :1349
        flat = c_pixels.reshape(-1)
        line_out_inc = w if top_down else -w                  # :1350
        for line in range(0, h, 2):                           # :1351
            p_raw0 = line * w                                 # :1352
            p_raw_end = p_raw0 + w                            # :1353
            p_out = line * w if top_down else (h - line - 1) * w  # :1354
            p_raw = p_raw0
            while p_raw < p_raw_end:                          # :1355
                u = int(raw_data[u_p]) - 128                  # :1356
                v = int(raw_data[v_p]) - 128                  # :1357
                self.write_rgb_from_yuv(int(raw_data[p_raw]), u, v, flat, p_out)
                self.write_rgb_from_yuv(int(raw_data[p_raw + w]), u, v, flat, p_out + line_out_inc)
                p_raw += 1
                p_out += 1
                self.write_rgb_from_yuv(int(raw_data[p_raw]), u, v, flat, p_out)
                self.write_rgb_from_yuv(int(raw_data[p_raw + w]), u, v, flat, p_out + line_out_inc)
                p_raw += 1
                p_out += 1
                u_p += uv_inc
                v_p += uv_inc

    def write_rgb_from_yuv(self, y, u, v, pixels, int_array_index):
        """writeRGBfromYUV, AVI_Reader.java:1373-1384."""
        r = (9535 * y + 13074 * v - 148464) >> 13             # :1377
        g = (9535 * y - 6660 * v - 3203 * u - 148464) >> 13   # :1378
        b = (9535 * y + 16531 * u - 148464) >> 13             # :1379
        if r > 255:
            r = 255
        if r < 0:
            r = 0
        if g > 255:
            g = 255
        if g < 0:
            g = 0
        if b > 255:
            b = 255
        if b < 0:
            b = 0
        pixels[int_array_index] = 0xFF000000 | (r << 16) | (g << 8) | b         # :1383

    # -- the primitives -------------------------------------------------------
    def read_long(self):
        """readLong, AVI_Reader.java:1389-1394 — two little-endian ints, low first."""
        low = self.read_int() & SIZE_MASK                     # :1390
        high = self.read_int() & SIZE_MASK                    # :1391
        return (high << 32) | low                             # :1392

    def read_int(self):
        """readInt, AVI_Reader.java:1398-1403 — four bytes, Intel order, **signed**.

        ij1's `int` is 32-bit two's complement, so a fourcc whose last character has its
        high bit set comes back negative and every comparison in this class is against
        another such int. The `& SIZE_MASK` at each call site is what turns a size into a
        length; a transcription that made this unsigned would agree about sizes and
        disagree about `biCompression >= 0x20202020` at `:1066`.
        """
        result = 0
        for shift_by in range(0, 32, 8):                      # :1400
            result |= (self.ra_file.read_byte() & 0xFF) << shift_by             # :1401
        return result - 0x100000000 if result & 0x80000000 else result

    def read_short(self):
        """readShort, AVI_Reader.java:1407-1411 — two bytes, Intel order, **signed**."""
        low = self.ra_file.read_byte() & 0xFF                 # :1408
        high = self.ra_file.read_byte() & 0xFF                # :1409
        value = (high << 8) | low                             # :1410
        return value - 0x10000 if value & 0x8000 else value

    def read_type(self, end_position):
        """readType, AVI_Reader.java:1415-1431 — the next non-JUNK type, padded to even.

        **The padding is applied before the bounds test**, so a chunk that ends on an odd
        byte one short of `endPosition` reads as "nothing left" rather than as a type. The
        `junk` specimen drives the skip; the odd-address arm is reached by every synthetic
        frame whose byte count is odd.
        """
        while True:
            pos = self.ra_file.get_file_pointer()             # :1417
            if pos % self.padding_granularity != 0:           # :1418
                pos = (pos // self.padding_granularity + 1) * self.padding_granularity
                self.ra_file.seek(pos)                        # :1420
            if pos >= end_position:                           # :1422
                return 0
            type_ = self.read_int()                           # :1423
            if type_ != FOURCC_JUNK:                          # :1424
                return type_                                  # :1425
            size = self.read_int() & SIZE_MASK                # :1426
            self.ra_file.seek(self.ra_file.get_file_pointer() + size)           # :1429

    # -- the small answers ----------------------------------------------------
    def set_frames_per_second(self, imp):
        """setFramesPerSecond, AVI_Reader.java:1433-1438 — and it **mutates the header**.

            if (dwMicroSecPerFrame<1000 && dwStreamRate>0)
                dwMicroSecPerFrame = (int)(dwStreamScale*1e6/dwStreamRate);    :1434-1435
            if (dwMicroSecPerFrame>=1000) imp.getCalibration().fps = 1e6/...;  :1436-1437

        **It runs after every label has been made**, so a file with a zero
        `dwMicroSecPerFrame` gets slice labels of *0.00 s* and a correct `fps` — the two
        read the same field on either side of the write. The `ratefps` specimen is that
        case: labels `0.00 s|0.00 s`, `fps` 25, `dwMicroSecPerFrame` 40000 afterwards. A
        transcription that computed the rate before labelling would agree about `fps` and
        differ about both labels, which is a compensating pair no pixel digest would catch.

        `run:338` is its only caller; `makeStack` does not call it, which is why
        `AVI_Reader.open(path, options)` returns an image with `fps` 0 and the reference
        invokes it by reflection.
        """
        if self.dw_micro_sec_per_frame < 1000 and self.dw_stream_rate > 0:      # :1434
            self.dw_micro_sec_per_frame = int(                # :1435
                self.dw_stream_scale * 1e6 / self.dw_stream_rate)
        if self.dw_micro_sec_per_frame >= 1000:               # :1436
            imp.calibration.fps = 1e6 / self.dw_micro_sec_per_frame             # :1437

    def frame_label(self, time_micro_sec):
        """frameLabel, AVI_Reader.java:1440-1442 — `IJ.d2s(t/1e6)+" s"`, two decimals."""
        return d2s(time_micro_sec / 1.0e6) + " s"          # :1441

    def close_file(self, r_file):
        """closeFile, AVI_Reader.java:1468-1472 — null-safe and exception-swallowing."""
        if r_file is not None:                                # :1469
            try:
                r_file.close()                                # :1470
            except Exception:                                 # :1471
                pass

    def error(self, msg):
        """error(String), AVI_Reader.java:1474-1477 — sets `aborting` and shows the box."""
        self.aborting = True                                  # :1475
        IJ.error(DIALOG_TITLE, msg)                           # :1476

    def display_dialog_(self, display_dialog):
        """displayDialog(boolean), AVI_Reader.java:1625-1627.

        The trailing underscore is the field's name taken by the attribute, which is how
        Java can spell a setter and its field alike and Python cannot. No menu row calls it:
        its one caller in ij1 is `Opener.openImage`'s `case AVI:` (`Opener.java:369`), which
        is `opener.open_image`'s AVI arm here. `docs/wayfinder/avi-reader-reference.tsv`
        does not call it either, because it drives `makeStack` rather than `run`;
        `docs/wayfinder/avi-reader-run.tsv` calls it on all 114 of its driven rows, with
        `False` — the arm `!IJ.macroRunning()` selects, and the only arm a reference with no
        desktop may take.
        """
        self.display_dialog = display_dialog                  # :1626

    def set_virtual(self, virtual):
        """setVirtual(boolean), AVI_Reader.java:1630-1632."""
        self.is_virtual = virtual                             # :1631


def _yuv_to_rgb(y, u, v):
    """Vectorised `writeRGBfromYUV`, AVI_Reader.java:1373-1384."""
    r = np.clip((9535 * y + 13074 * v - 148464) >> 13, 0, 255).astype(np.uint32)
    g = np.clip((9535 * y - 6660 * v - 3203 * u - 148464) >> 13, 0, 255).astype(np.uint32)
    b = np.clip((9535 * y + 16531 * u - 148464) >> 13, 0, 255).astype(np.uint32)
    return np.uint32(0xFF000000) | (r << 16) | (g << 8) | b


def fourcc_string(fourcc):
    """fourccString(int), AVI_Reader.java:1457-1465 — four characters, lowest byte first.

    **It builds a string out of whatever the bytes are**, so `fourccString(0)` is four NUL
    characters and `readBitMapInfo:1071`'s message about an unsupported bit count for
    uncompressed data reads *"for compression '\\0\\0\\0\\0'"*. Measured: the `badbits` row
    of `docs/wayfinder/avi-reader-reference.tsv` carries them, escaped by the oracle's own
    `cell()` because a raw NUL in a `.tsv` is not a cell.
    """
    out = ""
    for _i in range(4):                                       # :1459
        out += chr(fourcc & 0xFF)                             # :1460-1461
        fourcc >>= 8                                          # :1462
    return out                                                # :1464


def _current_time_millis():
    """`System.currentTimeMillis()`, for the three statements of this class that read it.

    `:629`, `:649` and `:565` add and subtract it so that `startTime` ends up holding the
    moment the whole read began across two methods, and `IJ.showTime` at `:345` is the only
    thing that reads the result. Named rather than inlined because the three statements are
    a single piece of arithmetic spread over two methods and a reader should find it.
    """
    import time

    return int(time.time() * 1000)


def _image_type_of(pixels):
    """Which `ImagePlus` type `readFixedLengthFrame`'s array stands for.

    ij1 does this with `instanceof` at `:455-460` and `:1210-1219` chose the array; the
    dtype is the same three-way answer. **`uint8` is GRAY8 and never COLOR_256**, even for a
    file with a colour palette: `ImagePlus.setProcessor2:794-795` answers GRAY8 for every
    `ByteProcessor` whatever its colour model, and `setTypeToColor256` is the only thing
    that changes it — which this class never calls. See `image_plus.set_type_to_color256`,
    where the same collapse is read from the writer's side.
    """
    if pixels.dtype == np.uint8:
        return image_plus.GRAY8
    if pixels.dtype == np.uint16:
        return image_plus.GRAY16
    return image_plus.COLOR_RGB


def _image_plus_for(title, stack):
    """`new ImagePlus(String, ImageStack)` over either stack this class can return.

    Not an ij1 method: ij1 has one `ImageStack` type and a `VirtualStack` subclass of it,
    and `new ImagePlus(title, stack)` takes either. PyFiji's `ImagePlus` takes a
    `PlaneSource` or an array, and `image_stack.Stack` is neither — so the in-memory arm
    hands over its volume and the virtual arm hands over itself, because `VirtualStack`
    **is** a `PlaneSource` (`ij1/virtual_stack.py`, and ADR 0007's reading of it).

    The slice labels travel with it, which is `ImagePlus.slice_labels` and the other half of
    `image_stack.set_stack`'s bridge.

    **The palette travels on both arms, and it did not until
    [#643](https://github.com/aseeber/PyFiji/issues/643).** `makeStack:422-423` is
    `stack.setColorModel(cm)` with no virtual/in-memory fork, and `:421`'s `stack = this`
    means the reader itself is the stack that gets it — so `stack.palette` answers on either
    arm and ij1's `imp.getStack().getColorModel()` is non-null on both. The virtual arm here
    used to drop it, which `docs/wayfinder/avi-reader-run.tsv`'s `cm` column shows on 30 of
    its 60 virtual rows; `get_processor:1091` was handing the palette to each frame
    individually, so the pixels were right and only the image's own LUT was missing.
    """
    if isinstance(stack, VirtualStack):
        imp = image_plus.ImagePlus(title, stack)
        imp.slice_labels = [stack.get_slice_label(n)
                            for n in range(1, stack.size() + 1)]
        palette = getattr(stack, "palette", None)
        if palette is None:
            palette = getattr(stack, "cm", None)
    else:
        palette = getattr(stack, "palette", None)
        imp = image_plus.ImagePlus(title, stack.volume(), stack.image_type)
        if any(label is not None for label in stack.labels):
            imp.slice_labels = list(stack.labels)
    if palette is not None:
        from pyfiji.ij1.lut import Lut

        imp.luts = [Lut(np.asarray(palette, dtype=np.uint8))]
    return imp


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers. No trailing space — `IJ_Props.txt`'s `import11` has
#: none.
#:
#: **The value is `DEMUXER_SENTENCE` as of
#: [#507](https://github.com/aseeber/PyFiji/issues/507), and was `NOT_TRANSCRIBED_SENTENCE`
#: from #331 to #507.** Both sentences are still here and both are still true of the arm they
#: describe; what moved is which arm the queue is entitled to count.
#: [#502](https://github.com/aseeber/PyFiji/issues/502) settled that: the queue's published
#: meaning is *one label here is one label that runs the day that mechanism lands*, and
#: `DEMUXER_SENTENCE`'s own comment below had already answered the question that rule asks —
#: *what does paying `ij.gui.MultiLineLabel` buy this row* — with **nothing**. A label whose
#: own module records that the named mechanism buys it nothing is a label filed under the
#: wrong name, and this one had been saying so in its own prose for two tickets.
#:
#: Measured rather than reasoned, which is #507's whole method: `executer.run("AVI...")` on a
#: `Run$_` thread with `command_effects.js`'s own options string and either ADR 0014 specimen
#: staged stops at `_refuse()` below, nine statements past the widget. The registry's declared
#: reason and the code's own raise had disagreed since the day the two sentences were written,
#: and nothing in the tree compares them — `tools/claim_audit.py` reads prose against
#: `MECHANISM_GAPS` and `MECHANISM_GAPS` against nothing.
#: **EMPTY SINCE [#637](https://github.com/aseeber/PyFiji/issues/637)**, which built the
#: demuxer against a reference of its own making and left this class with no door that
#: refuses. The row ran on the arm its committed cell records -- `openAndReadHeader:633`
#: throwing on a path that is not there -- and it runs on a real file too, uncompressed, in
#: memory or virtual.
#:
#: The original sentence is `DEMUXER_SENTENCE` above. `AVI_Writer:426-432` overwrites
#: its own 'indx' signature with 'JUNK', so `tests/test_avi2_index_w6.py` constructs
#: OpenDML indices directly. Only oversized AVI-1 rollover remains in `ARM_GAPS`.
MENU_GAPS: dict[str, str] = {}

#: The one label this class answers. No trailing space -- `IJ_Props.txt`'s `import11` has
#: none, where `ij.plugin.filter.AVI_Writer`'s `save08` carries one and the two labels are
#: otherwise the same six characters. `ij1/writer.py:418` records the ticket that had them
#: attributed the wrong way round.
MENU_ROWS = {
    "AVI...": "",                                             # IJ_Props.txt import11
}

MENU_COMMAND = AVI_Reader

#: Declared and **built**, which is what moved this row out of `NeedsMechanism`. A click
#: reaches `showDialog`, the dialog lays out, `openAndReadHeader` opens the file the field
#: names, and what happens next is ij1's: a RIFF walk on a file that is one, and
#: `error(exceptionMessage(e))` on a path that is not -- which is the arm
#: `docs/wayfinder/command-effects.tsv:58` recorded.
BUILT_LABELS = ("AVI...",)
