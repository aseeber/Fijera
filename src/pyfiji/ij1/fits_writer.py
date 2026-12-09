"""TRANSCRIPTION — ij/plugin/FITS_Writer.java, the whole class, 353 lines.

`File ▸ Save As ▸ FITS...` is `ij.plugin.filter.Writer` at the argument `fits` ->
`FileSaver.saveAsFits()` -> `okForFits` -> the chooser
[#482](https://github.com/aseeber/PyFiji/issues/482) built -> `saveAsFits(path)`, which is
`okForFits` a second time and then `IJ.runPlugIn(imp, "ij.plugin.FITS_Writer", path)`
(`FileSaver.java:465-466`). Findings: `docs/wayfinder/plain-writers-rows.md`
([#494](https://github.com/aseeber/PyFiji/issues/494)).

THE FILE IS BUILT BY APPENDING TO IT FOUR TIMES, EACH THROUGH A NEW STREAM
=========================================================================
`appendFile` (`:156-165`) opens a `FileWriter(path, true)`, writes one `char[]` and closes it,
and `run` calls it — through `createHeader` — once per card, once for `END`, once for the
header filler and once for the trailing filler, with `writeData` opening its own
`FileOutputStream(path, true)` in between. `:48`'s `if (f.exists()) f.delete()` is what makes
that safe on a second save. Transcribed as one stream opened once: the append order is fixed
and the intermediate states are unobservable to anything in this port.

**Except that they are not unobservable to `FileWriter`'s charset.** `appendFile` writes
`char`s through the platform encoding (`Cp1252` on this desktop, recorded in
`docs/wayfinder/plain-writers-env.tsv`), and everything it is handed is ASCII or `\\u0000`,
both of which Cp1252 and UTF-8 agree on. The one place that could stop being true is a card
copied out of the image's `Info` property, which `eighty` truncates to 80 **characters** and
not to 80 bytes.

THE TWO FILLERS ARE DIFFERENT BYTES AND ONLY ONE OF THEM IS SPACES
==================================================================
`createHeader:346-348` fills its `char[fillerSize]` with `' '` in a loop. `run:87`'s
`new char[fillerLength]` is **not** filled, so it is Java's default `\\u0000` and the file
ends in NUL bytes. Both are 2880-byte-block padding and they are padded with different
characters, which is the kind of thing only a byte-for-byte reference finds: the header pads
to the FITS standard's blank and the data pads to whatever `new` left behind.

And `fillerLength = 2880 - ((numBytes*w*h) % 2880)` (`:76`) is never zero — a data segment
that is already a whole number of blocks gets a **whole extra block** of NULs.

`numCards` IS COUNTED IN TWO PLACES AND SPENT IN ONE
====================================================
Both `writeCard` overloads increment it (`:134`, `:140`) and `:343`'s
`fillerSize = 2880 - ((numCards*80+3) % 2880)` is the only reader, where the `+3` is `END`.
Five cards always, seven when `bZero != 0 || bScale != 1.0`, plus one per surviving card of a
copied header — so a header long enough pushes the whole thing into a second 2880 block and
the arithmetic still lands.

WHAT `okForFits` ALREADY REFUSED, THIS CLASS REFUSES AGAIN UNDER A DIFFERENT TITLE
=================================================================================
`:32-35` is `IJ.error("RGB images are not supported")` — the **one-argument** form, so the
dialog is titled `ImageJ` where `FileSaver.okForFits` says `FITS Writer`. Unreachable from the
row, because `saveAsFits(path)` returns false before it (`FileSaver.java:465`), and
transcribed anyway: `IJ.runPlugIn` is a public door and a macro can reach this arm.
"""
from __future__ import annotations

import os

import numpy as np

from pyfiji.ij1 import calibration as cal_mod
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import COLOR_256, GRAY8, GRAY16, GRAY32, java_double_string
from pyfiji.ij1.save_dialog import SaveDialog

#: `:76` and `:343` — FITS' block size, and the only number in the class that is not a card
#: offset. Both fillers are computed against it and neither can be zero-length.
BLOCK = 2880

#: `:125` — every card is exactly this many characters, and `:129`, `:131-133` are offsets
#: into it: `=` at 8, the value at 10, `/` at 31 and the comment at 33.
CARD = 80

#: `:330-335` — the six prefixes `createHeader` refuses to copy out of the image's own header,
#: because it has just written its own version of each. `NAXIS` catches `NAXIS1` and `NAXIS2`
#: by prefix, which is why there are six tests and seven keywords.
_OWN_KEYWORDS = ("SIMPLE", "BITPIX", "NAXIS", "BZERO", "BSCALE", "END")


def _s2ch(card: list[str], text: str, offset: int) -> None:
    """FITS_Writer.s2ch, FITS_Writer.java:146-150.

        for (int i = offset; i < 80 && i < str.length()+offset; i++) ch[i] = str.charAt(j++);

    Truncating at the card's end and never raising, so a `BZERO` value long enough to reach
    index 31 writes over the `/` the caller puts there afterwards — the order in `writeCard`
    is value first, separator second, so the separator wins.
    """
    for i in range(offset, min(CARD, len(text) + offset)):
        card[i] = text[i - offset]


def _eighty(text: str) -> str:
    """FITS_Writer.eighty, FITS_Writer.java:274-283 — 80 **characters**, padded or cut."""
    return text[:CARD].ljust(CARD)


class FitsWriter:
    """`new FITS_Writer()` — five fields, and four of them are decided in `run`.

    A class rather than four free functions because `numCards`, `bZero`, `bScale` and
    `unsigned16` are written in one method and read in another, and `numCards` is written in
    two. ij1 makes a fresh instance per `IJ.runPlugIn`, so the fields are per-save and the
    initialisers at `:21-25` are the whole of their reset.
    """

    def __init__(self):
        self.num_cards = 0                                         # :21
        self.cal = None                                            # :22
        self.unsigned16 = False                                    # :23
        self.b_zero = 0.0                                          # :24
        self.b_scale = 1.0                                         # :25

    def run(self, imp, path=None) -> None:
        """FITS_Writer.run(String), FITS_Writer.java:27-89.

        `imp` stands in for `IJ.getImage()` at `:28`, which `FileSaver` supplies through
        `IJ.runPlugIn(imp, ...)`'s temporary current image (`IJ.java:186-195`).

        **`:30`'s `numImages` is dead** — read and never used, so a stack saves its current
        slice and nothing says so. `:45-47`'s `directory` and `name` are dead the same way.
        Both are named here rather than transcribed as unused locals.

        **`:41` has no cancel test.** `path = sd.getDirectory()+sd.getFileName()` with no
        `getFileName()==null` guard, so a cancelled chooser here produces the literal path
        `"nullnull"` in ij1 and a file of that name in the working directory. PyFiji's
        `SaveDialog` returns `None` for both, and `None + None` is a `TypeError` rather than a
        file called `nullnull` — a divergence recorded in the findings and not smoothed over,
        because the row never reaches this arm (`FileSaver.getPath` has the guard).
        """
        plane = imp.processor()                                    # :29
        bit_depth = imp.bit_depth()                                # :31
        if bit_depth == 24:                                        # :32-35
            IJ.error("RGB images are not supported")
            return

        if path is None or path.strip() == "":                     # :38
            sd = SaveDialog("Write FITS image", "image.fits", ".fits")   # :39-40
            path = sd.get_directory() + sd.get_file_name()         # :41

        if os.path.exists(path):                                   # :48
            os.remove(path)

        self.cal = imp.calibration                                 # :51
        coefficients = self.cal.coefficients
        self.unsigned16 = (bit_depth == 16                         # :52
                           and self.cal.function == cal_mod.NONE
                           and coefficients is None)

        num_bytes = 0                                              # :49
        if bit_depth == 8:                                         # :55-60
            num_bytes = 1
            if self.cal.function != cal_mod.NONE and coefficients is not None:
                self.b_zero = coefficients[0]                      # :58
                if coefficients[1] != 0:                           # :59
                    self.b_scale = coefficients[1]
        elif plane.image_type == GRAY16:                           # :61, ShortProcessor
            num_bytes = 2
            if self.unsigned16:                                    # :63-65
                self.b_zero = 32768.0
                self.b_scale = 1.0
            else:
                # `:67-68` reads `cal.getCoefficients()[1]` with no null test, and reaches it
                # whenever a 16-bit image is calibrated *or* carries coefficients without a
                # function. ij1 throws `NullPointerException` on the second of those; PyFiji
                # raises `TypeError` out of the same subscript, which is the same defect with
                # a different name and is left as ij1 wrote it.
                if coefficients[1] != 0:
                    self.b_scale = coefficients[1]
                self.b_zero = coefficients[0] + 32768.0 * self.b_scale   # :68
        elif plane.image_type == GRAY32:                           # :70-73, FloatProcessor
            num_bytes = 4
            self.b_zero = 0.0
            self.b_scale = 1.0

        filler_length = BLOCK - ((num_bytes * imp.width * imp.height) % BLOCK)   # :76

        header = self.get_header(imp)                              # :79
        with open(path, "ab") as out:
            self.create_header(header, out, plane, num_bytes)      # :83
            self.write_data(out, plane)                            # :86
            out.write(bytes(filler_length))                        # :87-88, and the fill is NUL

    # -- the cards ---------------------------------------------------------
    def write_card(self, title: str, value: str, comment: str) -> str:
        """FITS_Writer.writeCard(String,String,String), FITS_Writer.java:124-136.

        Eighty spaces, then four writes at fixed offsets. `:129`'s `card[8] = '='` lands
        between the keyword and the value and `:131-132`'s `'/'` and `' '` between the value
        and the comment — so a keyword longer than eight characters loses its last letters to
        the `=` and a value longer than 21 loses its tail to the `/`.
        """
        card = [" "] * CARD                                        # :125-127
        _s2ch(card, title, 0)                                      # :128
        card[8] = "="                                              # :129
        _s2ch(card, value, 10)                                     # :130
        card[31] = "/"                                             # :131
        card[32] = " "                                             # :132
        _s2ch(card, comment, 33)                                   # :133
        self.num_cards += 1                                        # :134
        return "".join(card)

    def create_header(self, header, out, plane, num_bytes) -> None:
        """FITS_Writer.createHeader, FITS_Writer.java:288-351.

        `:292-309` is right-justification written as eight `if`s: `wbuf` starts at fifteen
        spaces and gains one for each power of ten the width is *below*, so `wbuf + imw` is
        twenty characters for any width under 100000 and one character longer for each digit
        past that — the same twenty `:311-313`'s `bitperpix` literals are.

        **`numCards` is read after the copied cards and not before**, so the filler is the
        whole header's and the arithmetic is exact: `numCards*80 + 3` is every card plus
        `END`, and `2880 - (that % 2880)` pads to the next block.
        """
        bits_per_pixel = {2: "                  16",                # :311
                          4: "                 -32",                # :312
                          1: "                   8"}.get(num_bytes, "")   # :313, and `""`
        width, height = plane.width, plane.height                  # :290-291
        cards = [
            self.write_card("SIMPLE", "                   T",
                            "Created by ImageJ FITS_Writer"),      # :314
            self.write_card("BITPIX", bits_per_pixel,
                            "number of bits per data pixel"),      # :315
            self.write_card("NAXIS", "                   2",
                            "number of data axes"),                # :316
            self.write_card("NAXIS1", _justify(width),
                            "length of data axis 1"),              # :317
            self.write_card("NAXIS2", _justify(height),
                            "length of data axis 2"),              # :318
        ]
        if self.b_zero != 0 or self.b_scale != 1.0:                # :319
            cards.append(self.write_card("BZERO", java_double_string(self.b_zero),
                                         "data range offset"))     # :320
            cards.append(self.write_card("BSCALE", java_double_string(self.b_scale),
                                         "scaling factor"))        # :321

        if header is not None:                                     # :324
            for line in header:                                    # :327
                card = _eighty(line)                               # :329
                if (not line.startswith(_OWN_KEYWORDS)             # :330-335
                        and len(line.strip()) > 1):                # :336
                    cards.append(card)                             # :337
                    self.num_cards += 1                            # :140

        filler_size = BLOCK - ((self.num_cards * CARD + 3) % BLOCK)   # :343
        out.write("".join(cards).encode("ascii"))
        out.write(b"END")                                          # :344-345, :349
        out.write(b" " * filler_size)                              # :346-348, :350

    @staticmethod
    def get_header(imp):
        """FITS_Writer.getHeader, FITS_Writer.java:221-269 — the image's own FITS cards.

        A stack reads the **current slice's label** first (`:232-234`) and only falls back to
        the `Info` property when that is null, so a stack whose labels are `s0`/`s1`/`s2` —
        the reference's `st16` — takes the slice-label arm, finds no `SIMPLE` in `s0`, and
        returns null. Which is the same answer as having no header at all, by a different
        route, and is why `fits_st16` and `fits_g16` are the same 5760 bytes.

        `:264-268` rebuilds the slice by joining with `\\n` and splitting again, which is a
        no-op on every input that reached it — `String.split("\\n")` had already removed them.
        Transcribed as the slice, with this sentence as the reading.
        """
        content = None
        if imp.stack_size() == 1:                                  # :225
            props = imp.get_properties()                           # :226
            if props is None:                                      # :227-228
                return None
            content = props.get("Info")                            # :229
        elif imp.stack_size() > 1:                                 # :231
            content = imp.slice_label(imp.current_slice)           # :232-234
            if content is None:                                    # :235
                props = imp.get_properties()                       # :236
                if props is None:                                  # :237-238
                    return None
                content = props.get("Info")                        # :239
        if content is None:                                        # :242-243
            return None

        lines = _java_split_lines(content)                         # :247
        istart = len(lines)                                        # :251, :255's sentinel
        for i, line in enumerate(lines):                           # :252-254
            if line.startswith("SIMPLE"):
                istart = i
                break
        if istart == len(lines):                                   # :255
            return None
        for iend in range(istart + 1, len(lines)):                 # :257-261
            stripped = lines[iend].strip()
            if stripped == "END" or stripped.startswith("END "):
                break
        else:
            return None                                            # :262
        return lines[istart:iend + 1]                              # :264-268

    # -- the samples -------------------------------------------------------
    def write_data(self, out, plane) -> None:
        """FITS_Writer.writeData, FITS_Writer.java:170-210.

        Three arms, all **bottom-up** — `for (int i = h-1; i >= 0; i--)` over rows — and all
        big-endian, because `DataOutputStream` has no byte-order option. So this is the second
        of the six formats that cannot honour `Prefs.intelByteOrder`, and the third that
        writes its rows in the opposite order from the raw one.

        `:191`'s `dos.writeShort(pixels[j]^0x8000)` is the encoder half of the `BZERO 32768.0`
        card: the samples go out as **signed** shorts offset by 32768 and the header says how
        to undo it. A 16-bit image with a straight-line calibration writes the same XOR with a
        `BZERO` computed from the coefficients instead (`:67-68`), so the bytes are identical
        and the two files differ only in one card.

        **There is no fourth arm**, so a `COLOR_256` image reaches the `ByteProcessor` one
        (it is one) and an image that is none of the three writes **no data at all** while the
        header has already promised `NAXIS1*NAXIS2` samples. Unreachable here — `run` has
        already refused 24-bit and there is no other type — and named rather than raised for
        that reason.
        """
        rows = plane.pixels[::-1]                                  # :177, :189, :201
        if plane.image_type in (GRAY8, COLOR_256):                 # :173, ByteProcessor
            out.write(np.ascontiguousarray(rows, dtype=np.uint8).reshape(-1).tobytes())
        elif plane.image_type == GRAY16:                           # :185, ShortProcessor
            samples = np.ascontiguousarray(rows, dtype=np.uint16).reshape(-1)
            out.write((samples ^ 0x8000).astype(">u2").tobytes())  # :191
        elif plane.image_type == GRAY32:                           # :197, FloatProcessor
            samples = np.ascontiguousarray(rows, dtype=np.float32).reshape(-1)
            out.write(samples.astype(">f4").tobytes())             # :203


def _justify(value: int) -> str:
    """`:292-309` — fifteen spaces and one more for each power of ten `value` is below.

    Written as ij1's eight `if`s rather than as `str(value).rjust(20)`, because the two part
    company at five digits: a width of 100000 gets fifteen spaces and is 21 characters long,
    which `s2ch` then lets run into the `/` column. `rjust` would have silently truncated the
    number instead of the card.
    """
    buffer = " " * 15                                              # :292-293
    for threshold in (10000, 1000, 100, 10):                       # :294-309
        if value < threshold:
            buffer += " "
    return buffer + str(value)


def _java_split_lines(content: str) -> list[str]:
    """`content.split("\\n")` at `:247` — Java's `split`, which **drops trailing empties**.

    `"a\\nb\\n".split("\\n")` is `["a", "b"]` in Java and `["a", "b", ""]` in Python, and the
    difference decides whether the `END` search at `:257-261` runs off the end of the array.
    `results_table._java_split` is the same correction for the same method.
    """
    parts = content.split("\n")
    while parts and parts[-1] == "":
        parts.pop()
    return parts
