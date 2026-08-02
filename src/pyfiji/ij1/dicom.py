"""TRANSCRIPTION — ij/plugin/DICOM.java, the arms `Cardio (RGB DICOM)` reaches.

**One row against 6118 lines, and 5140 of them are a table's class.** #55 opened with that
ratio as a warning — *"the worst evidence-per-line in the whole submenu"* — and counting it
changes what the warning is about. `class DicomDictionary` is `DICOM.java:979-6118`, and its
`dict` array holds **5126 entries** of `"XXXXXXXX=VRName"` at `:990-6115` — extracted verbatim
into `dicom_dictionary.txt` and checked by `tools/dicom_dictionary.py --check`. What is left is
a **978-line decoder** (`:1-978`), and one uncompressed single-frame RGB study reaches a
bounded part of it.

WHAT THE ROW'S CELL PINS
========================
Two of its keys are digests over `getDicomInfo()`'s output and neither of them shares any
arithmetic with the other:

* **`img.prop=1:601e0cf6`** is the `Info` property, which `DICOM.run` sets at `:161`.
* **`img.labels=822aed5a`** is `getStack().getSliceLabel(1)`, and for a one-slice stack with
  an `Info` and no `Slice_Label` prop that is `getTitle()+"\\n"+info` — `ImagePlus.java:1779`,
  whose own comment reads `// DICOM metadata`.

So the tag walk is asserted twice, and `docs/wayfinder/dicom-reference.tsv` plus
`cardio_dcm_zip.info.txt` are Fiji's own dump of the string itself, measured for this ticket
because the digests alone could not say *where* a walk had gone wrong.

**Which door the row comes through decides whether the prop is even there.** Opened directly,
`new Opener().openImage("cardio.dcm.zip")` returns an `ij.plugin.DICOM` — the class extends
`ImagePlus` — and `CT (16-bit DICOM)` keeps the `Slice_Label` its TIFF stores. Opened through
`File ▸ Open Samples`, `URLOpener` wraps it in `new ImagePlus(String)`, whose copy list
(`ImagePlus.java:135-158`) copies `properties` and **not** `imageProperties` — so the prop is
dropped, the class becomes a plain `ImagePlus`, and both rows fall to the `Info` arm. Measured
both ways in one launch; the reference has a `[menu]` block for exactly this.

WHAT IS BUILT AND WHAT IS REFUSED
=================================
Built: explicit-VR little-endian, the tag walk with its sequence flattening, the whole
`getHeaderInfo` value fan-out, `RGB_PLANAR` pixels, and `DICOM.run`'s window/level arm
through `color_processor`.

Refused **by name**, each because the row does not reach it and nothing else in PyFiji's
evidence does either:

* **Compressed transfer syntaxes** — `CompressedDicom`, which is ij1's own refusal
  (`:592-596`) rather than a PyFiji shortfall.
* **Big-endian transfer syntax** `1.2.840.10008.1.2.2` (`:598-599`), whose `groupWord==0x0800`
  hack at `:494-497` flips endianness mid-walk.
* **Implicit-VR files with no `DICM` at offset 128** — the ACR/NEMA fallback at `:561-570`.
* **Every pixel type but `RGB_PLANAR`.** 8- and 16-bit greyscale is where `DICOM`'s real
  arithmetic lives — `convertToUnsigned` (`:195-216`), the signed-16-bit calibration
  (`:129-134`), `Prefs.openDicomsAsFloat` and the rescale slope/intercept multiply-and-add
  (`:113-128`) — and none of it has a specimen. Interleaved `RGB` is refused too, the other
  half of a two-line fork (`:732-736`).
* **Multi-frame studies** (`:607-610`), which reach `openStack` and a mid-stack
  `setDisplayRange` (`:124-128`).
* **Palette DICOMs**, where three LUT tags turn `GRAY8` into `COLOR8` (`:719-727`).
* **`getInfo`/`gettingInfo`** (`:187-192`), the `Image ▸ Show Info...` door, and the
  `OpenDialog` arm at `:82-84`.
"""
from __future__ import annotations

import locale
import pathlib
from dataclasses import dataclass

import numpy as np

from pyfiji.ij1 import color_processor, image_plus, opener
from pyfiji.ij1.image_plus import ArrayPlanes, ImagePlus

#: The **entries'** span in `DICOM.java` — the 5126 string literals themselves, not the array
#: declaration at `:989` or the `};` at `:6116`. So the 84% claim is a number rather than a
#: figure of speech, and the number it rests on is the one this constant names. Asserted by
#: `tests/test_dicom.py`, which is also what caught this being `(989, 6117)` — a span that
#: includes two lines holding no entry.
DICTIONARY_LINES = (990, 6115)

_ASSET = pathlib.Path(__file__).with_name("dicom_dictionary.txt")

#: `new String(byte[])` uses the **platform** charset (`getString`, `:320-331`), which on this
#: desktop is windows-1252 — the same dependency `docs/agents/measuring.md` records for
#: `FileWriter` in the other direction. Cardio's own string values use only bytes ≥ 0xA0,
#: where cp1252 and latin-1 agree, so the choice is *unevidenced* on the one specimen and is
#: made the faithful way rather than the convenient one.
PLATFORM_CHARSET = locale.getpreferredencoding(False)

# --------------------------------------------------------------------------
# Tags, `DICOM.java:232-260`
# --------------------------------------------------------------------------
PIXEL_REPRESENTATION = 0x00280103
TRANSFER_SYNTAX_UID = 0x00020010
MODALITY = 0x00080060
SLICE_THICKNESS = 0x00180050
SLICE_SPACING = 0x00180088
IMAGER_PIXEL_SPACING = 0x00181164
SAMPLES_PER_PIXEL = 0x00280002
PHOTOMETRIC_INTERPRETATION = 0x00280004
PLANAR_CONFIGURATION = 0x00280006
NUMBER_OF_FRAMES = 0x00280008
ROWS = 0x00280010
COLUMNS = 0x00280011
PIXEL_SPACING = 0x00280030
BITS_ALLOCATED = 0x00280100
WINDOW_CENTER = 0x00281050
WINDOW_WIDTH = 0x00281051
RESCALE_INTERCEPT = 0x00281052
RESCALE_SLOPE = 0x00281053
RED_PALETTE = 0x00281201
GREEN_PALETTE = 0x00281202
BLUE_PALETTE = 0x00281203
ACQUISITION_CONTEXT_SEQUENCE = 0x00400555
VIEW_CODE_SEQUENCE = 0x00540220
ICON_IMAGE_SEQUENCE = 0x00880200
ITEM = 0xFFFEE000
ITEM_DELIMINATION = 0xFFFEE00D
SEQUENCE_DELIMINATION = 0xFFFEE0DD
FLOAT_PIXEL_DATA = 0x7FE00008
PIXEL_DATA = 0x7FE00010

#: The value representations, as the two ASCII letters packed into an int — `:262-266`.
#: Held as a dict so a citation reads, and because `getHeaderInfo` switches on the int.
VR = {name: (ord(name[0]) << 8) | ord(name[1]) for name in (
    "AE AS AT CS DA DS DT FD FL IS LO LT PN SH SL SS ST TM UI UL US UT "
    "OB OW SQ UN QQ OF OL OD UC UR OV SV UV".split())}

#: `:281` — `'--'`, the sentinel for a tag whose four length bytes were not a VR.
IMPLICIT_VR = 0x2D2D

#: `getLength`'s first arm: an explicit VR whose length field is 32 bits (`:469-479`).
VR_32BIT = frozenset(VR[n] for n in
                     ("OB", "OW", "SQ", "UN", "UT", "OF", "OL", "OD", "UC", "UR",
                      "OV", "SV", "UV"))
#: `getLength`'s second arm: an explicit VR with a 16-bit length (`:480-487`). **`UT` is in
#: the first set and not this one, and `QQ` is in this one and not the dictionary** — the two
#: lists are ij1's and neither is the DICOM standard's.
VR_16BIT = frozenset(VR[n] for n in
                     ("AE", "AS", "AT", "CS", "DA", "DS", "DT", "FD", "FL", "IS",
                      "LO", "LT", "PN", "SH", "SL", "SS", "ST", "TM", "UI", "UL",
                      "US", "QQ"))

#: `getHeaderInfo`'s plain-string arm, `:829-832`.
VR_STRING = frozenset(VR[n] for n in
                      ("AE", "AS", "AT", "CS", "DA", "DS", "DT", "IS", "LO", "LT",
                       "PN", "SH", "ST", "TM", "UI"))

#: `FileInfo`'s pixel types, the seven `DicomDecoder` can assign. `opener` already holds the
#: ones a TIFF reaches and those are shared; the other three are declared here with their own
#: citations rather than widened into `opener`, whose set is *"what a TIFF reaches"*.
GRAY8 = opener.TYPE_GRAY8                       # FileInfo.java:11
GRAY16_SIGNED = opener.TYPE_GRAY16_SIGNED       # :15
GRAY16_UNSIGNED = opener.TYPE_GRAY16_UNSIGNED   # :18
GRAY32_INT = opener.TYPE_GRAY32_INT             # :22
GRAY32_FLOAT = opener.TYPE_GRAY32_FLOAT         # :25
COLOR8 = 5                                      # :28
RGB = opener.TYPE_RGB                           # :31
#: `FileInfo.java:34` — three separate byte planes, not three interleaved samples. **7, and
#: `BITMAP` is 8**: guessing the two the other way round would send Cardio's pixels through a
#: one-bit unpack, so the numbers are read off the file rather than inferred from the order.
RGB_PLANAR = 7
GRAY32_UNSIGNED = 11                            # :47

#: `:272` — where `DICM` lives, and the only offset this module will look for it at.
ID_OFFSET = 128
DICM = b"DICM"


class NotTranscribed(opener.NotTranscribed):
    """A DICOM arm PyFiji has not been taught, named rather than guessed at."""


class CompressedDicom(NotTranscribed):
    """**ij1's own refusal**, not PyFiji's — `DICOM.java:592-596`, verbatim:

        if (s.indexOf("1.2.4")>-1||s.indexOf("1.2.5")>-1) {
            throw new IOException("ImageJ cannot open compressed DICOM images...");
        }

    A subclass so a caller can tell "Fiji would refuse this too" from "PyFiji is behind",
    which are different sentences to put in front of a user. The substring test is ij1's and
    it is looser than a UID prefix check: any transfer syntax containing `1.2.4` anywhere is
    refused, which is deliberate breadth rather than a bug.
    """


def builtin_dictionary() -> dict[str, str]:
    """`DicomDictionary.getDictionary()`, `DICOM.java:981-987`::

        for (int i=0; i<dict.length; i++)
            p.put(dict[i].substring(0,8), dict[i].substring(9));

    A **positional split**, not a parse — which is why the asset is not read through
    `prefs.parse_properties`. That parser is for ij1's *other* route to the same table (see
    `dictionary`), and it unescapes where this does not.

    Not cached: the caller caches, because ij1 caches on a `static` field whose lifetime is
    the JVM's and PyFiji has no equivalent scope to borrow.
    """
    out = {}
    for row in _ASSET.read_text(encoding="utf-8").splitlines():
        out[row[:8]] = row[9:]
    return out


_DICTIONARY: dict[str, str] | None = None


def dictionary() -> dict[str, str]:
    """`DicomDecoder`'s constructor, `DICOM.java:296-318` — the override file, then the table.

        if (dictionary==null && IJ.getApplet()==null) {
            path = Prefs.getImageJDir()+"DICOM_Dictionary.txt";
            ... dictionary.load(is);
        }
        if (dictionary==null) { ... new DicomDictionary().getDictionary(); }

    **A file in the ImageJ directory silently replaces all 5126 entries**, and it is parsed
    as a `Properties` file — so it unescapes, where the built-in table is split by position.
    Two representations of one table with two parsers, and both are ij1's.

    Worth having rather than refusing: `prefs.parse_properties` and `prefs.imagej_dir` both
    already exist (ADR 0011, #46), so the branch costs four lines. The team's install has no
    such file, which is what says the built-in table is the one that produced the reference —
    checked before the digests were trusted rather than after.

    `IJ.getApplet()` is `null` always here; applets are not in the fidelity target.
    """
    global _DICTIONARY
    if _DICTIONARY is None:
        from pyfiji.ij1 import prefs
        override = pathlib.Path(prefs.imagej_dir()) / "DICOM_Dictionary.txt"
        if override.exists():
            try:
                _DICTIONARY = prefs.parse_properties(
                    override.read_text(encoding=PLATFORM_CHARSET, errors="replace"))
            except OSError:
                _DICTIONARY = None                                  # :309-311
        if _DICTIONARY is None:
            _DICTIONARY = builtin_dictionary()
    return _DICTIONARY


def reset_dictionary() -> None:
    """Drop the cached table, so a test can exercise both of `dictionary`'s routes.

    ij1's cache is a `static` field and has no reset either; this exists because a Python
    process outlives a JVM in the only way that matters — the suite reuses it.
    """
    global _DICTIONARY
    _DICTIONARY = None


def tag_name(tag: int) -> str | None:
    """`DICOM.getTagName`'s lookup, minus its `replaceAll(",","")` — `:217-225`.

    Returns the name with the two VR characters stripped, or `None` for a tag the table does
    not hold. **The 88 entries whose key contains a literal `x`** — `6000xx00` and friends,
    the repeating groups — can never be reached from here, because the lookup is an exact
    match on eight hex digits. They are dead in ij1 too.
    """
    hit = dictionary().get(i2hex(tag))
    return None if hit is None else hit[2:]


def i2hex(value: int) -> str:
    """`DicomDecoder.i2hex`, `:919-926` — eight **upper-case** hex digits, no separator.

    `Tools.hexDigits` is `{'0'..'9','A'..'F'}` (`Tools.java:15`), so a lower-cased key misses
    every entry in the table and every tag prints `---:`. The dictionary's own keys are
    upper-case, which is the corroboration.
    """
    return "%08X" % (value & 0xFFFFFFFF)


def tag2hex(tag: int) -> str:
    """`DicomDecoder.tag2hex`, `:929-943` — and it returns **eleven** characters.

        buf10 = new char[11];
        buf10[4] = ','; buf10[9] = ' ';
        int pos = 8;
        while (pos>=0) { buf10[pos] = Tools.hexDigits[tag&0xf]; tag >>>= 4; pos--;
                         if (pos==4) pos--; }

    The loop fills 8 down to 0 skipping 4, so index **10 is never assigned** and stays
    `'\\u0000'` for the life of the buffer. `getDicomInfo` then maps every character below
    `' '` except `\\n` to a space (`:762-763`), so what reaches the `Info` string is
    `gggg,eeee` followed by **two** spaces.

    Nobody would write that rule down from intent. It was read off `ct.dcm.tif`'s saved
    `Info` header — a TIFF ImageJ wrote after opening a DICOM — before this module existed,
    and Fiji's own dump of Cardio agrees character for character.
    """
    return "%04X,%04X \x00" % ((tag >> 16) & 0xFFFF, tag & 0xFFFF)


def java_trim(s: str) -> str:
    """`String.trim()` — strips every character **≤ U+0020**, not just whitespace.

    Python's `str.strip()` removes six whitespace characters; Java's `trim` removes anything
    with a code point at or below the space, **NUL included**. `Double.valueOf` runs it first
    (`FloatingDecimal.readJavaFormatString` opens with `in = in.trim()`), and that is the
    difference between reading this row's window tags and not.

    `Cardio.dcm` pads `0\\127` to an even length with a NUL, so after `_after_backslash` the
    text is `127\\u0000`. Java parses that as 127.0; Python's `float("127\\x00")` raises. The
    first pass of this module did exactly that, took the `ValueError` branch, left
    `windowWidth` at 0.0, skipped `DICOM.run`'s whole window/level step and produced
    `img.dmax=255` — a silent 1-off in one key with no error anywhere. The `Info` string was
    byte-identical to Fiji's the whole time, which is why the second digest was worth having.
    """
    return s.strip("".join(chr(c) for c in range(0x21)))


def s2d(s: str | None) -> float:
    """`DicomDecoder.s2d`, `:945-956` — a leading backslash is dropped, a bad parse is 0.0.

        if (s==null) return 0.0;
        if (s.startsWith("\\\\")) s = s.substring(1);
        try {d = Double.valueOf(s);} catch (NumberFormatException e) {d = null;}
        return d!=null ? d.doubleValue() : 0.0;

    **The backslash test is on the untrimmed string**, so a value beginning with a control
    character and then a backslash keeps the backslash and parses as 0.0. The trim happens
    inside `Double.valueOf` — see `java_trim`, which is where this went wrong once.

    Two forms Java accepts and Python does not, neither of them in any DICOM value here:
    a trailing `d`/`f` type suffix (`1.0f`), and hexadecimal float literals. Python accepts
    `nan`/`inf` and `1_000`, which Java does not; a DICOM `DS` holding any of those would
    parse here and yield 0.0 in Fiji. Named rather than guarded, because nothing in evidence
    is shaped that way and a guard would be untested code.
    """
    if s is None:
        return 0.0
    if s.startswith("\\"):
        s = s[1:]
    try:
        return float(java_trim(s))
    except ValueError:
        return 0.0


def check_transfer_syntax(uid: str) -> None:
    """`:589-600`. Raises for a syntax the walk cannot honour, and returns nothing otherwise.

    Split out of the walk so both refusals can be tested without a file, and because the first
    of them is the one place where the error is **ij1's** rather than PyFiji's.

    It used to return "whether the walk is big-endian", which was a claim it could not make:
    the big-endian branch *raises*, so the only reachable return was `False` and no caller
    read it. A returned value that has one possible answer is `CONTEXT.md`'s twelfth caution
    in miniature.
    """
    if "1.2.4" in uid or "1.2.5" in uid:                        # :592
        raise CompressedDicom(
            "ImageJ cannot open compressed DICOM images.\n \n"    # :594-596, verbatim
            f"Transfer Syntax UID = {uid}")
    if "1.2.840.10008.1.2.2" in uid:                            # :598
        raise NotTranscribed(
            "DICOM.java:598-599 sets bigEndianTransferSyntax, which flips `littleEndian` "
            "mid-walk on the first 0x0800 group word (`:494-497`). No specimen: "
            "`Cardio.dcm` is 1.2.840.10008.1.2.1, explicit VR little-endian")


@dataclass
class DicomHeader:
    """`FileInfo` as `DicomDecoder.getFileInfo` fills it, plus the `Info` string.

    Not `opener.FileInfo` and not `opener.TiffHeader`: this is the third thing, ij1's
    decoder-to-`FileOpener` transport, and the fields are the ones `DICOM.run` and
    `FileOpener.open` read back. `opener.FileInfo` is what survives onto the `ImagePlus`, and
    `open_header` builds one of those from one of these.
    """
    file_name: str = ""
    width: int = 0
    height: int = 0
    offset: int = 0
    n_images: int = 1
    #: `:540` — the field initialiser, before any tag has spoken.
    file_type: int = GRAY16_UNSIGNED
    samples_per_pixel: int = 1
    planar_configuration: int = 0
    photometric_interpretation: str = ""
    bits_allocated: int = 16
    white_is_zero: bool = False
    pixel_width: float = 1.0
    pixel_height: float = 1.0
    pixel_depth: float = 1.0
    unit: str | None = None
    window_center: float = 0.0
    window_width: float = 0.0
    rescale_intercept: float = 0.0
    #: `:290` — the one field with a non-zero initialiser, and `DICOM.run`'s
    #: `rescaleSlope!=1.0` test at `:115` is what makes that matter.
    rescale_slope: float = 1.0
    modality: str | None = None
    reds: bytes | None = None
    greens: bytes | None = None
    blues: bytes | None = None
    lut_size: int = 0
    dicm_found: bool = False
    odd_locations: bool = False
    #: `getDicomInfo()`'s output — every tag, one per line, control characters scrubbed.
    info: str = ""


class DicomDecoder:
    """`class DicomDecoder`, `DICOM.java:230-976`. A class because the state is real.

    ij1 threads eight mutable fields through the walk — `location`, `littleEndian`,
    `elementLength`, `vr`, `inSequence`, `acquisitionSequence`, `oddLocations` and the
    `dicomInfo` buffer — and two of them are read by methods that also write them. So this is
    not a mode that collapses into a function the way `CompositeImage` did (#52); it is a
    cursor.

    **Reads from `bytes` rather than a stream.** ij1 wraps a `BufferedInputStream` and tracks
    `location` by hand precisely so it can report the pixel-data offset; here the whole file
    is already in memory because `Opener.openZip` inflated it (`Opener.java:1050-1053` hands
    the `ZipInputStream` straight to `new DICOM(zis)`). `location` is still a field and still
    the answer, so `fi.offset` means what it means in ij1.
    """

    def __init__(self, raw: bytes, file_name: str):
        self.raw = raw
        self.file_name = file_name
        self.location = 0
        self.little_endian = True                   # :277
        self.element_length = 0
        self.vr = 0
        self.in_sequence = False
        self.acquisition_sequence = False
        self.odd_locations = False
        self.dicm_found = False
        self.dicom_info: list[str] = []
        self.dictionary = dictionary()

    # -- the byte readers, `:322-437` -------------------------------------
    def get_byte(self) -> int:
        if self.location >= len(self.raw):
            raise EOFError("unexpected EOF")        # :342-343
        b = self.raw[self.location]
        self.location += 1
        return b

    def get_string(self, length: int) -> str:
        """`:320-331`. Decoded with the **platform** charset — see `PLATFORM_CHARSET`."""
        if self.location + length > len(self.raw):
            raise EOFError("unexpected EOF")        # :325-326
        buf = self.raw[self.location:self.location + length]
        self.location += length
        return buf.decode(PLATFORM_CHARSET, errors="replace")

    def get_un_string(self, length: int) -> str:
        """`:333-338` — a `UN` value is truncated to **60 characters**, not 60 bytes.

        The truncation is on the decoded string, so a multi-byte value loses more bytes than
        characters. The bytes are still all consumed, which is what keeps the cursor right.
        """
        s = self.get_string(length)
        return s[:60] if len(s) > 60 else s

    def get_short(self) -> int:
        b0, b1 = self.get_byte(), self.get_byte()   # :348-355
        return (b1 << 8) + b0 if self.little_endian else (b0 << 8) + b1

    def get_sshort(self) -> int:
        """`:357-364`. ij1 casts each byte to `short` **before** shifting, which for a byte
        read as 0..255 is a no-op — so this differs from `getShort` only in the return being
        used where a signed value is wanted, and it is *not* sign-extended. Transcribed as
        written: a `SS` value of 0xFFFF prints `65535` in Fiji, not `-1`.
        """
        return self.get_short()

    def get_int(self) -> int:
        b = [self.get_byte() for _ in range(4)]     # :366-375
        if self.little_endian:
            return (b[3] << 24) + (b[2] << 16) + (b[1] << 8) + b[0]
        return (b[0] << 24) + (b[1] << 16) + (b[2] << 8) + b[3]

    def get_uint(self) -> int:
        """`:377-386` — the same bytes as `getInt` widened to `long`, so no sign flip."""
        return self.get_int() & 0xFFFFFFFF

    def get_double(self) -> float:
        raw = bytes(self.get_byte() for _ in range(8))          # :388-418
        return float(np.frombuffer(raw if self.little_endian else raw[::-1], "<f8")[0])

    def get_float(self) -> float:
        raw = bytes(self.get_byte() for _ in range(4))           # :420-437
        return float(np.frombuffer(raw if self.little_endian else raw[::-1], "<f4")[0])

    def get_lut(self, length: int) -> bytes | None:
        """`:440-450` — an **odd** length returns null after consuming the bytes, and the
        entries are 16-bit with only the **high** byte kept (`(byte)(getShort()>>>8)`).
        """
        if length & 1:
            self.get_string(length)
            return None
        return bytes((self.get_short() >> 8) & 0xFF for _ in range(length // 2))

    # -- the length guess, `:452-496` -------------------------------------
    def get_length(self) -> int:
        """`getLength` — four bytes that are either a VR plus a length or a 32-bit length.

            vr = (b0<<8) + b1;
            case OB: case OW: ... :
                if ( (b2 == 0) || (b3 == 0) ) return getInt();
                vr = IMPLICIT_VR;  return 32-bit from b0..b3;
            case AE: case AS: ... :
                return ((b3<<8) + b2);
            default:
                vr = IMPLICIT_VR;  return 32-bit from b0..b3;

        **`(b2==0) || (b3==0)`, not `&&`** (`:473`). The standard reserves both bytes as zero,
        so `&&` would be the natural reading and the wrong one: ij1 accepts an explicit
        32-bit VR when *either* reserved byte is zero, which makes a private tag whose first
        four value bytes happen to spell `OB`/`SQ`/`UN` and hold one zero read as explicit.
        Deliberate looseness in a decoder that has to guess; the comment above it says so.
        """
        b = [self.get_byte() for _ in range(4)]
        self.vr = (b[0] << 8) + b[1]
        if self.vr in VR_32BIT:
            if b[2] == 0 or b[3] == 0:                       # :473
                return self.get_int()
            self.vr = IMPLICIT_VR                            # :475
            return self._implicit_length(b)
        if self.vr in VR_16BIT:
            return ((b[3] << 8) + b[2] if self.little_endian  # :484-487
                    else (b[2] << 8) + b[3])
        self.vr = IMPLICIT_VR                                # :490
        return self._implicit_length(b)

    def _implicit_length(self, b) -> int:
        """The 32-bit length shared by `getLength`'s two implicit arms (`:476-479`, `:491-494`).

        **Signed**, because ij1 returns an `int`: `0xFFFFFFFF` arrives as `-1`, which is the
        sentinel `getNextTag` tests for. Returning an unsigned value would break the
        undefined-length branch and so flatten no sequences at all.
        """
        if self.little_endian:
            v = (b[3] << 24) + (b[2] << 16) + (b[1] << 8) + b[0]
        else:
            v = (b[0] << 24) + (b[1] << 16) + (b[2] << 8) + b[3]
        return v - (1 << 32) if v >= (1 << 31) else v

    def get_next_tag(self) -> int:
        """`getNextTag`, `:498-520`, including both of its hacks.

        * **`elementLength==13` becomes 10** unless a tag has been seen at an odd location
          (`:510`) — *"hack needed to read some GE files"*, and it fires on a length that is
          legitimately 13 too. `ct.dcm`'s own header came out of a GE scanner, which is where
          that hack earns its place.
        * **`elementLength==-1` becomes 0 and opens a sequence** (`:514-517`). The
          undefined-length bracket is how a `SQ` and its `ITEM`s are entered rather than
          skipped, and `inSequence` is a single boolean — so a **nested** sequence's first
          `ITEM_DELIMINATION` pops all the way out. That is ij1's behaviour and Cardio has
          nested sequences, so the flattening is in the reference.
        """
        group_word = self.get_short()
        # `:500-503`'s big-endian flip is unreachable: `check_transfer_syntax` refuses
        # 1.2.840.10008.1.2.2 before the walk can meet a 0x0800 group word.
        element_word = self.get_short()
        tag = ((group_word << 16) | element_word) & 0xFFFFFFFF
        self.element_length = self.get_length()
        if self.element_length == 13 and not self.odd_locations:     # :510
            self.element_length = 10
        if self.element_length == -1:                                # :514-517
            self.element_length = 0
            self.in_sequence = True
        return tag

    # -- the info string, `:758-914` --------------------------------------
    def add_info(self, tag: int, value) -> None:
        """`addInfo`, `:768-790`.

            String info = getHeaderInfo(tag, value);
            if (inSequence && info!=null && vr!=SQ) info = ">" + info;
            if (info!=null &&  tag!=ITEM)
                dicomInfo.append(tag2hex(tag)+info+"\\n");

        **The `vr` tested here is the one `getHeaderInfo` may have just rewritten** from the
        dictionary (`:809-810`), so the `>` prefix depends on a field mutated inside the call
        above it. That is why `vr` is an attribute and not a return value, and why a
        `Sequence:` line is *not* marked as nested while its contents are — visible 17 times
        in Cardio's dump and reproduced from it.

        An `ITEM` never reaches the buffer even when it has a name, which is why the line
        count is not the tag count.
        """
        info = self.get_header_info(tag, value)
        if self.in_sequence and info is not None and self.vr != VR["SQ"]:
            info = ">" + info
        if info is not None and tag != ITEM:
            self.dicom_info.append(tag2hex(tag) + info + "\n")

    def get_header_info(self, tag: int, value) -> str | None:
        """`getHeaderInfo`, `:796-914`. The value fan-out, and the three-way return.

        Order is load-bearing twice:

        1. **The delimiters close the sequence before anything else** (`:797-800`), and return
           `None` outside debug mode — so they contribute no line and `inSequence` drops.
        2. **`vr` is taken from the dictionary before the name is stripped** (`:804-809`):
           `vr = (id.charAt(0)<<8) + id.charAt(1)` reads the two VR characters, *then*
           `id = id.substring(2)`. An implicit-VR tag therefore gets its type from the table,
           which is the whole reason the table is needed to read the values and not only to
           name them.

        The three-way return at `:908-913` is the arm that surprises: a value with **no name
        and no content** yields `None` — no line at all — where a nameless tag with content
        yields `---: `. So a file's line count depends on which of its unknown tags are empty.
        """
        if tag in (ITEM_DELIMINATION, SEQUENCE_DELIMINATION):       # :789
            self.in_sequence = False
            return None
        ident = self.dictionary.get(i2hex(tag))
        if ident is not None:
            if self.vr == IMPLICIT_VR:                              # :806-807
                self.vr = (ord(ident[0]) << 8) + ord(ident[1])
            ident = ident[2:]                                       # :808
        if tag == ITEM:                                             # :810-811
            return f"{ident}:" if ident is not None else None
        if value is not None:                                       # :812-813
            return f"{ident}: {value}"

        n = self.element_length
        vr = self.vr
        if vr == VR["FD"]:                                          # :815-820
            value = (_java_number(self.get_double(), "double") if n == 8
                     else self._skip_bytes(n))
        elif vr == VR["FL"]:                                        # :821-826
            value = (_java_number(self.get_float(), "float") if n == 4
                     else self._skip_bytes(n))
        elif vr in VR_STRING:                                       # :829-832
            value = self.get_string(n)
        elif vr == VR["UN"]:                                        # :833-835
            value = self.get_un_string(n)
        elif vr == VR["US"]:                                        # :836-847
            value = (str(self.get_short()) if n == 2
                     else "".join(f"{self.get_short()} " for _ in range(n // 2)))
        elif vr == VR["SS"]:                                        # :849-861
            value = (str(self.get_sshort()) if n == 2
                     else "".join(f"{self.get_sshort()} " for _ in range(n // 2)))
        elif vr == VR["UL"]:                                        # :862-874
            value = (str(self.get_uint()) if n == 4
                     else "".join(f"{self.get_uint()} " for _ in range(n // 4)))
        elif vr == VR["SL"]:                                        # :875-887
            value = (str(self.get_int()) if n == 4
                     else "".join(f"{self.get_int()} " for _ in range(n // 4)))
        elif vr == IMPLICIT_VR:                                     # :888-891
            value = self.get_string(n)
            if n > 44:
                value = None
        elif vr == VR["SQ"]:                                        # :892-901
            value = ""
            if tag == ACQUISITION_CONTEXT_SEQUENCE:
                self.acquisition_sequence = True
            if tag == VIEW_CODE_SEQUENCE:
                self.acquisition_sequence = False
            private_tag = ((tag >> 16) & 1) != 0
            if tag == ICON_IMAGE_SEQUENCE or private_tag:
                # falls through to `default:` and skips the whole sequence
                value = self._skip_bytes(n)
        else:                                                       # :902-907
            value = self._skip_bytes(n)

        if value is not None and ident is None and value != "":      # :908-909
            return f"---: {value}"
        if ident is None:                                            # :910-911
            return None
        return f"{ident}: {value}"

    def _skip_bytes(self, n: int) -> str:
        """`default:`'s skip, `:903-906` — the bytes go by and the value becomes `""`.

        ij1 loops on `f.skip(skipCount)` because a stream may return short; over a `bytes` the
        advance is one addition, and `location += elementLength` is the line that matters.
        """
        self.location += n
        return ""

    def get_dicom_info(self) -> str:
        """`getDicomInfo`, `:758-766` — every character below `' '` except `\\n` becomes `' '`.

        This is what turns `tag2hex`'s unassigned eleventh `\\u0000` into the second space of
        every line, and it also flattens a `\\r` or a tab inside a value. So the string can be
        split on `\\n` safely, which `img.labels` and `img.prop` both rely on.
        """
        s = "".join(self.dicom_info)
        return "".join(" " if c < " " and c != "\n" else c for c in s)

    # -- the walk, `:522-756` --------------------------------------------
    def get_file_info(self) -> DicomHeader:
        """`getFileInfo`, `:522-756`. One pass, ending at the pixel data.

        The preamble check is `:557-574`. `DICM` at offset 128 sets `dicmFound`; anything else
        rewinds to offset 0 and reads the file as ACR/NEMA with implicit VR, which is
        **refused here** — the fallback needs an endianness nothing declares, and
        `dicmFound()` then changes which message the caller shows. One row, `DICM` present.
        """
        h = DicomHeader(file_name=self.file_name)
        signed = False
        self.location = ID_OFFSET
        if self.raw[ID_OFFSET:ID_OFFSET + 4] != DICM:               # :561
            first = self.raw[:4]
            if not (len(first) >= 4 and first[0] in (8, 2)
                    and first[1] == 0 and first[3] == 0):
                raise NotTranscribed(
                    "not a DICOM: no `DICM` at offset 128 and the first four bytes are "
                    "not an ACR/NEMA tag either (DICOM.java:561-563)")
            raise NotTranscribed(
                "DICOM.java:561-570's ACR/NEMA fallback rewinds to offset 0 and walks with "
                "implicit VR. No specimen: `Cardio.dcm` has `DICM` at offset 128")
        self.dicm_found = True                                      # :572
        self.location = ID_OFFSET + 4

        while True:
            tag = self.get_next_tag()
            if self.location & 1:                                   # :581-582
                self.odd_locations = True
            if self.in_sequence and not self.acquisition_sequence:   # :583-586
                self.add_info(tag, None)
                continue
            if tag == TRANSFER_SYNTAX_UID:                           # :589-600
                s = self.get_string(self.element_length)
                self.add_info(tag, s)
                check_transfer_syntax(s)
            elif tag == MODALITY:                                    # :601-604
                h.modality = self.get_string(self.element_length)
                self.add_info(tag, h.modality)
            elif tag == NUMBER_OF_FRAMES:                            # :605-611
                s = self.get_string(self.element_length)
                self.add_info(tag, s)
                if s2d(s) > 1.0:
                    h.n_images = int(s2d(s))
            elif tag == SAMPLES_PER_PIXEL:                            # :612-615
                h.samples_per_pixel = self.get_short()
                self.add_info(tag, str(h.samples_per_pixel))
            elif tag == PHOTOMETRIC_INTERPRETATION:                   # :616-619
                h.photometric_interpretation = self.get_string(self.element_length)
                self.add_info(tag, h.photometric_interpretation)
            elif tag == PLANAR_CONFIGURATION:                         # :620-623
                h.planar_configuration = self.get_short()
                self.add_info(tag, str(h.planar_configuration))
            elif tag == ROWS:                                          # :624-627
                h.height = self.get_short()
                self.add_info(tag, str(h.height))
            elif tag == COLUMNS:                                       # :628-631
                h.width = self.get_short()
                self.add_info(tag, str(h.width))
            elif tag in (IMAGER_PIXEL_SPACING, PIXEL_SPACING):          # :632-636
                scale = self.get_string(self.element_length)
                _spatial_scale(h, scale)
                self.add_info(tag, scale)
            elif tag in (SLICE_THICKNESS, SLICE_SPACING):               # :637-641
                spacing = self.get_string(self.element_length)
                h.pixel_depth = s2d(spacing)
                self.add_info(tag, spacing)
            elif tag == BITS_ALLOCATED:                                 # :642-649
                h.bits_allocated = self.get_short()
                if h.bits_allocated == 8:
                    h.file_type = GRAY8
                elif h.bits_allocated == 32:
                    h.file_type = GRAY32_UNSIGNED
                self.add_info(tag, str(h.bits_allocated))
            elif tag == PIXEL_REPRESENTATION:                           # :650-657
                representation = self.get_short()
                if representation == 1:
                    h.file_type = GRAY16_SIGNED
                    signed = True
                self.add_info(tag, str(representation))
            elif tag == WINDOW_CENTER:                                  # :658-664
                centre = _after_backslash(self.get_string(self.element_length))
                h.window_center = s2d(centre)
                self.add_info(tag, centre)
            elif tag == WINDOW_WIDTH:                                   # :665-671
                width = _after_backslash(self.get_string(self.element_length))
                h.window_width = s2d(width)
                self.add_info(tag, width)
            elif tag == RESCALE_INTERCEPT:                              # :672-676
                intercept = self.get_string(self.element_length)
                h.rescale_intercept = s2d(intercept)
                self.add_info(tag, intercept)
            elif tag == RESCALE_SLOPE:                                  # :677-681
                slope = self.get_string(self.element_length)
                h.rescale_slope = s2d(slope)
                self.add_info(tag, slope)
            elif tag in (RED_PALETTE, GREEN_PALETTE, BLUE_PALETTE):      # :682-693
                lut = self.get_lut(self.element_length)
                name = {RED_PALETTE: "reds", GREEN_PALETTE: "greens",
                        BLUE_PALETTE: "blues"}[tag]
                setattr(h, name, lut)
                self.add_info(tag, str(self.element_length // 2))
            elif tag in (FLOAT_PIXEL_DATA, PIXEL_DATA):                  # :694-705
                if tag == FLOAT_PIXEL_DATA:
                    h.file_type = GRAY32_FLOAT
                if self.element_length != 0:
                    h.offset = self.location
                    self.add_info(tag, str(self.location))
                    break
                self.add_info(tag, None)
            elif tag == 0x7F880010:                                      # :706-712
                if self.element_length != 0:
                    h.offset = self.location + 4
                    break
            else:                                                        # :713-715
                self.add_info(tag, None)

        # -- the post-loop fixups, `:719-741` ----------------------------
        if h.file_type == GRAY8:                                          # :719-727
            if (h.reds is not None and h.greens is not None and h.blues is not None
                    and len(h.reds) == len(h.greens) == len(h.blues)):
                h.file_type = COLOR8
                h.lut_size = len(h.reds)
        if h.file_type == GRAY32_UNSIGNED and signed:                     # :729-730
            h.file_type = GRAY32_INT
        if (h.samples_per_pixel == 3
                and h.photometric_interpretation.startswith("RGB")):       # :732-736
            h.file_type = RGB if h.planar_configuration == 0 else RGB_PLANAR
        elif h.photometric_interpretation.endswith("1 "):                  # :737-738
            # `MONOCHROME1 ` — the trailing space is the DICOM even-length pad, so the test
            # is on a *padded* value and a `MONOCHROME1` with no pad does not match. ij1's
            # rule, reproduced with its dependence on the padding.
            h.white_is_zero = True
        h.dicm_found = self.dicm_found
        h.odd_locations = self.odd_locations
        h.info = self.get_dicom_info()
        return h


def _after_backslash(s: str) -> str:
    """`:660-661` and `:667-668` — a multi-valued Window Center or Width keeps the **last**.

        int index = center.indexOf('\\\\');
        if (index!=-1) center = center.substring(index+1);

    `Cardio.dcm` carries `0\\127` and `0\\255`, so taking the first value would leave
    `windowWidth` at 0, fail `if (dd.windowWidth>0.0)` (`:144`) and skip the window entirely —
    and the row's `img.dmax` would read 255 rather than 254. One `substring`.

    `indexOf` finds the **first** backslash and the substring runs to the end, so a
    three-valued tag keeps everything after the first separator rather than the last value.
    That is ij1's, and `s2d` then parses `"127\\42"` as 0.0.
    """
    index = s.find("\\")
    return s if index == -1 else s[index + 1:]


def _spatial_scale(h: DicomHeader, scale: str) -> None:
    """`getSpatialScale`, `:958-970` — and **y comes first**.

        int i = scale.indexOf('\\\\');
        if (i>0) { yscale = s2d(scale.substring(0, i)); xscale = s2d(scale.substring(i+1)); }

    Pixel Spacing is row spacing then column spacing in the standard, so the first value is
    the *height*. Both must be non-zero or nothing is set — including the unit, which means an
    unparseable spacing leaves `fi.unit` null and so leaves `FileOpener.setCalibration`'s
    whole spatial block switched off (`FileOpener.java:398`).

    `i>0` and not `i!=-1`: a value *beginning* with a backslash is ignored rather than read as
    an empty y. **No test can tell the two apart** and a mutation sweep proved it rather than
    assuming it: `i==0` is the only input where they differ, and it forces `yscale = s2d("")`
    = 0.0, which the `xscale!=0.0 && yscale!=0.0` guard below rejects anyway. So the first
    test is redundant *given* the second, in ij1 as here. Transcribed because it is there;
    recorded as unassertable rather than covered by a test that would pass either way.
    """
    i = scale.find("\\")
    xscale = yscale = 0.0
    if i > 0:
        yscale = s2d(scale[:i])
        xscale = s2d(scale[i + 1:])
    if xscale != 0.0 and yscale != 0.0:
        h.pixel_width = xscale
        h.pixel_height = yscale
        h.unit = "mm"


def _java_number(value: float, width: str) -> str:
    """`Double.toString` (`:817`) or `Float.toString` (`:823`) — **one shape, two widths**.

    Both are `getHeaderInfo` arms and both print the same way: at least one digit after the
    point, and `E` notation outside `1e-3 .. 1e7`. The only difference is the precision the
    value round-trips at, so `width` picks it rather than a second copy of the function
    existing — ij1 has two library calls, not two implementations.

    **The E-notation branch refuses rather than approximating.** Python's `repr` gives
    `1e+22` where Java gives `1.0E22`, and reproducing Java's shortest-round-trip float text
    is its own problem. That is not hypothetical: `ct.dcm.tif`'s saved `Info` shows ij1
    producing `1.4E-45` and `4.1494753E-34` through the `FL` arm, which is what says the arm
    is live on real files — **and `Cardio.dcm` has no `FL` or `FD` tag**, so PyFiji's version
    of it is transcribed rather than measured, and the part that would need measuring is
    exactly the part refused.
    """
    if value != value or value in (float("inf"), float("-inf")):
        return {float("inf"): "Infinity", float("-inf"): "-Infinity"}.get(value, "NaN")
    if 1e-3 <= abs(value) < 1e7 or value == 0.0:
        s = repr(float(value) if width == "double" else np.float32(value).item())
        return s if "." in s or "e" in s else s + ".0"
    kind = "Double" if width == "double" else "Float"
    line = 817 if width == "double" else 823
    raise NotTranscribed(
        f"{kind}.toString's E-notation form for {value!r} (DICOM.java:{line}) — Python's "
        "`repr` uses `e+22` where Java uses `E22`, and no file in evidence needs it from "
        "PyFiji")


# --------------------------------------------------------------------------
# `DICOM.run`, `DICOM.java:81-167`
# --------------------------------------------------------------------------
def open_header(header: DicomHeader, raw: bytes) -> ImagePlus:
    """`FileOpener.open`'s RGB arm plus `DICOM.run`'s postlude, for the one shape built.

    `DICOM.run` opens the pixels through a real `FileOpener` (`:111-112`) and then copies the
    result onto itself (`:155-162`), which is what makes the returned object an
    `ij.plugin.DICOM`. PyFiji has no subclass to copy onto — ADR 0007 made `ImagePlus` one
    class — so the two steps collapse, and the observable difference is exactly the one
    `URLOpener` erases anyway: `new ImagePlus(String)` turns the subclass back into a plain
    `ImagePlus` before any sample row is measured.

    The refusals are ordered widest-first so a 16-bit multi-frame study is refused for being
    16-bit, which is the more useful sentence.
    """
    if header.file_type != RGB_PLANAR:
        raise NotTranscribed(_refusal(header.file_type))
    if header.n_images != 1:
        raise NotTranscribed(
            f"a multi-frame DICOM ({header.n_images} frames) reaches `openStack` and "
            "`DICOM.run`'s mid-stack `setDisplayRange` (DICOM.java:124-128, :605-611); "
            "`Cardio.dcm` is single-frame and nothing in evidence is not")
    if header.rescale_slope != 1.0:
        raise NotTranscribed(
            f"rescaleSlope={header.rescale_slope} sends `DICOM.run` down its "
            "open-as-float branch — `IJ.run(imp,\"32-bit\")` then Multiply and Add "
            "(DICOM.java:113-130). Cardio's slope is 1.0")

    planes = _read_planar_rgb(raw, header)
    imp = ImagePlus(header.file_name, ArrayPlanes(planes),
                    image_type=image_plus.COLOR_RGB)               # FileOpener.java:111-114

    if header.window_width > 0.0:                                   # DICOM.java:144
        # `:145-146`, and the halves are computed in `double` before anything truncates.
        # `cal.getRawValue` at `:149-150` is the identity for an uncalibrated image
        # (`Calibration.getRawValue` returns its argument when `function==NONE`), and
        # `Cardio.dcm` sets no calibration function — its rescale intercept is 0.
        low = header.window_center - header.window_width / 2
        high = header.window_center + header.window_width / 2
        color_processor.set_min_and_max(imp, low, high)              # :152-153

    imp.info = header.info                                          # :161, setProperty("Info")
    # `:162`, and its comment is `// needed for revert`. Not decoration: `Opener.openZip`
    # guards its own fi fixup on `fi!=null` (`Opener.java:1070`), so without this the row's
    # `img.fi` loses the archive name and reads `-|<url>`. The directory stays `None`
    # because `getFileInfo` fills it only when there is no input stream (`:532-535`), and a
    # zipped DICOM always has one — `openZip` then overwrites both fields anyway.
    # `directory` and `url` are passed as **null explicitly**, which is a divergence
    # from `new FileInfo()` and the measured cell is why. ij1's constructor leaves both
    # `""` and `DicomDecoder` then fills the directory; PyFiji's DICOM path has no
    # directory to fill, and #55's `img.fi` reading for `Cardio (RGB DICOM)` is what the
    # four-way branch in `command_survey.fi_string` was asserted against. Since #89 gave
    # `FileInfo` ij1's own defaults for the writer's sake, saying so here is what keeps
    # that reading true. See `ij1/file_info.py` on why `None` and `""` differ.
    imp.file_info = opener.FileInfo(file_name=header.file_name,
                                    directory=None, url=None,
                                    file_format=opener.FORMAT_DICOM,   # :541
                                    file_type=header.file_type)
    return imp


def _refusal(file_type: int) -> str:
    """One sentence per unbuilt pixel type, naming the ij1 lines rather than the shortfall."""
    if file_type in (GRAY8, GRAY16_SIGNED, GRAY16_UNSIGNED):
        bits = 8 if file_type == GRAY8 else 16
        return (f"a {bits}-bit DICOM needs `DICOM.run`'s greyscale arms — "
                "convertToUnsigned (DICOM.java:195-216), the signed-16-bit calibration "
                "(:129-134) and a ShortProcessor window/level (:144-154). "
                "`Cardio (RGB DICOM)` is the only DICOM in PyFiji's evidence and it is "
                "8-bit RGB, so none of that has a specimen")
    if file_type == COLOR8:
        return ("a palette DICOM: three LUT tags turn GRAY8 into COLOR8 "
                "(DICOM.java:719-727) and `FileOpener.createColorModel` draws through it. "
                "No specimen")
    if file_type in (GRAY32_FLOAT, GRAY32_INT, GRAY32_UNSIGNED):
        return ("a 32-bit DICOM, from BITS_ALLOCATED==32 or the FLOAT_PIXEL_DATA tag "
                "(DICOM.java:643-644, :694-696). No specimen")
    if file_type == RGB:
        return ("an interleaved RGB DICOM — planarConfiguration==0, the other half of "
                "DICOM.java:732-736's fork. The de-interleave is three lines and no file in "
                "evidence takes it, so building it would be a guess wearing a citation")
    return f"DICOM file type {file_type}, which DICOM.java does not assign"


def _read_planar_rgb(raw: bytes, header: DicomHeader) -> np.ndarray:
    """`ImageReader.readPlanarRGB`, `ImageReader.java:508-540` — three planes, then packed.

        dis.readFully(buffer); pixels[i] = 0xff000000 | (r<<16);
        dis.readFully(buffer); pixels[i] |= g<<8;
        dis.readFully(buffer); pixels[i] |= b;

    Read as three whole planes and not per pixel, which is the same bytes in the same order.
    The alpha is set on the **first** pass and the other two OR into it, so a short read would
    leave a plane at zero rather than raising — ij1's `readFully` does raise, and so does the
    slice bound here.
    """
    n = header.width * header.height
    end = header.offset + 3 * n
    if end > len(raw):
        raise EOFError(f"unexpected EOF: need {3 * n} pixel bytes at {header.offset}, "
                       f"file is {len(raw)}")
    planes = [np.frombuffer(raw, np.uint8, n, header.offset + i * n).astype(np.uint32)
              for i in range(3)]
    packed = (0xFF000000 | (planes[0] << 16) | (planes[1] << 8) | planes[2])
    return packed.astype(np.uint32).reshape(1, header.height, header.width)


def open_dicom(raw: bytes, file_name: str) -> ImagePlus:
    """`Opener.openZip`'s `.dcm` arm, `Opener.java:1050-1053`::

        DICOM dcm = new DICOM(zis);
        dcm.run(name);
        imp = dcm;

    `run(name)` with a non-empty argument, so `arg.equals("")` is false at `:163` and the
    image is **not** shown here — `URLOpener` shows it. And `new OpenDialog("Open Dicom...",
    name)` decodes the argument as a path rather than prompting, which is why a zipped DICOM
    opens without a file chooser: the directory comes out empty and the name is the entry's.
    """
    decoder = DicomDecoder(raw, file_name)
    header = decoder.get_file_info()
    if not (header.width > 0 and header.height > 0 and header.offset > 0):   # :110
        raise NotTranscribed(
            "DICOM.java:165's `Unable to decode DICOM header` — width, height or offset is "
            f"zero ({header.width}x{header.height} at {header.offset})")
    return open_header(header, raw)
