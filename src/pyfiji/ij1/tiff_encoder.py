"""TRANSCRIPTION — ij/io/TiffEncoder.java, an uncompressed TIFF from a `FileInfo`.

Eight bytes of header, one IFD per image, the variable-length blocks the IFD points at,
the pixels through `ImageWriter`, and then the remaining IFDs. 556 lines in ij1, and the
whole of it is arithmetic about offsets — which is why the reference for this ticket
records **the entire file** as hex rather than a list of fields: an off-by-one in
`imageOffset` produces a file every field of which is individually plausible.

THE CONSTRUCTOR DECIDES EVERYTHING AND WRITES NOTHING
=====================================================
`nEntries`, `bitsPerSample`, `photoInterp`, `samplesPerPixel`, `colorMapSize`,
`imageSize`, `stackSize`, `metaDataSize`, `ifdSize` and `imageOffset` are all computed in
`TiffEncoder(fi)` (`:32-105`), and `write` only lays them down. Two of those computations
reach back out and **mutate the caller's `FileInfo`**: `fi.intelByteOrder = littleEndian`
(`:34`) and, for RGB48, `fi.nImages /= 3` (`:75`), plus `fi.offset = imageOffset` (`:103`)
at the end. So constructing an encoder is not a read-only act, and the reference's `fi_n`
and `fi_off` columns are how that is asserted rather than assumed.

`nEntries` STARTS AT TEN AND FIVE THINGS CAN ADD TO IT
=====================================================
Ten unconditional entries, then `+1` for a colour map (16- and 32-bit only — the 8-bit
arms add it in the `COLOR8` case instead), `+3` for the resolution triple, `+1` for
`SampleFormat` on 32-bit float, `+1` for a description, and `+2` for the metadata pair.
The order those `if`s run in does not matter to the count and **does** matter to
`writeIFD`, which must emit them in ascending tag order; the two lists are in different
orders in the source and agree by construction rather than by a shared table.

`littleEndian` IS A PREFERENCE AND ITS FIELD INITIALISER LIES
============================================================
`private boolean littleEndian = ij.Prefs.intelByteOrder` (`:27`) is read **once per
encoder**, at construction. `Prefs.intelByteOrder`'s own field initialiser is `true`
(`Prefs.java:94`) and `Prefs.loadOptions` assigns it from bit 13 of `prefs.options`
(`:568`) — a bit that is clear in ij1's `defaultOptions` and clear in the team's file. So
**a running Fiji writes big-endian TIFFs** and only a JVM in which the preferences were
never loaded writes little-endian. See `prefs.INTEL_BYTE_ORDER`; both settings are swept
by the reference, and `docs/wayfinder/tiff-writer.md` §2 has the measurement.

THE STACK'S IFD CHAIN, AND THE ONE PLACE METADATA IS DROPPED
============================================================
For `nImages>1` the first IFD's `nextIFD` points *past* the pixels
(`imageOffset+stackSize`) and the remaining IFDs are written after them, each 12 bytes
shorter per dropped entry: `write` zeroes `metaDataSize`, subtracts 2 from `nEntries` and
takes `2*12` off the stride (`:131-136`), because the metadata block is written once and
belongs to slice 1 alone. So slices 2..n have an IFD of a different size from slice 1's,
and a transcription that reused `ifdSize` would put every one of them at the wrong offset.

`bigTiff` (`:115-117`) is the guard: if the chain would run past 4 GB it writes
`nextIFD = 0` for the first IFD, writes the pixels, and then logs `fi.toString()` telling
the user how to reopen the file as raw. Unreachable from any specimen small enough to
diff — and `FileInfo.__str__` exists for it.
"""
from __future__ import annotations

import struct

import numpy as np

from pyfiji.ij1 import file_info as fi_mod
from pyfiji.ij1 import image_writer
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_converter import NotTranscribed

# TiffEncoder.java:6-9
HDR_SIZE = 8
MAP_SIZE = 768                  # in 16-bit words
BPS_DATA_SIZE = 6
SCALE_DATA_SIZE = 16

# Tags, from `ij.io.TiffDecoder:15-45` — the encoder cites them there rather than
# declaring its own, which is why they are named after that class here too.
NEW_SUBFILE_TYPE = 254
IMAGE_WIDTH = 256
IMAGE_LENGTH = 257
BITS_PER_SAMPLE = 258
COMPRESSION = 259
PHOTO_INTERP = 262
IMAGE_DESCRIPTION = 270
STRIP_OFFSETS = 273
SAMPLES_PER_PIXEL = 277
ROWS_PER_STRIP = 278
STRIP_BYTE_COUNT = 279
X_RESOLUTION = 282
Y_RESOLUTION = 283
RESOLUTION_UNIT = 296
COLOR_MAP = 320
SAMPLE_FORMAT = 339
META_DATA_BYTE_COUNTS = 50838   # private tag registered with Adobe
META_DATA = 50839               # private tag registered with Adobe

# TiffDecoder.java:48-53 — SampleFormat's values and the two field types
# `writeEntry` distinguishes.
FLOATING_POINT = 3
SHORT = 3
LONG = 4
RATIONAL = 5
ASCII = 2
BYTE = 1

#: `Integer.MAX_VALUE`, which `writeScale` compares a `double` against.
_INT_MAX = 2147483647

#: TiffDecoder.java:56-65 — the eight metadata type codes, and `MAGIC_NUMBER` which
#: heads the block. Each is four ASCII bytes read as a big-endian int, which is why
#: `"roi "` has a trailing space: the code has to be exactly four characters.
MAGIC_NUMBER = 0x494A494A       # "IJIJ"
INFO = 0x696E666F               # "info"
LABELS = 0x6C61626C             # "labl"
RANGES = 0x72616E67             # "rang"
LUTS = 0x6C757473               # "luts"
PLOT = 0x706C6F74               # "plot"
ROI = 0x726F6920                # "roi "
PROPERTIES = 0x70726F70         # "prop"
OVERLAY = 0x6F766572            # "over"


class TiffEncoder:
    """`TiffEncoder(FileInfo)` — construct to compute, `write` to emit."""

    def __init__(self, fi, little_endian=None):
        """TiffEncoder.java:32-105.

        `little_endian` defaults to the preference, read here because ij1's field
        initialiser is read here (`:27`, evaluated per instance). Passing it explicitly is
        what the reference's byte-order sweep does, and it is the same door
        `Edit ▸ Options ▸ Input/Output...` writes through.
        """
        from pyfiji.ij1 import prefs

        self.fi = fi
        self.little_endian = (prefs.bit(prefs.INTEL_BYTE_ORDER_BIT)
                             if little_endian is None else little_endian)
        fi.intel_byte_order = self.little_endian                  # :34
        self.bits_per_sample = 8                                  # :35
        self.samples_per_pixel = 1                                # :36
        self.n_entries = 10                                       # :37
        bytes_per_pixel = 1                                       # :38
        bps_size = 0                                              # :39
        self.colour_map_size = 0                                  # :29
        self.photo_interp = 0
        self.n_slice_labels = 0
        self.n_metadata_types = 0
        self.n_metadata_entries = 0
        self.extra_metadata_entries = 0

        t = fi.file_type
        if t == fi_mod.GRAY8:                                     # :42-44
            self.photo_interp = 0 if fi.white_is_zero else 1
        elif t in (fi_mod.GRAY16_UNSIGNED, fi_mod.GRAY16_SIGNED):  # :45-54
            self.bits_per_sample = 16
            self.photo_interp = 0 if fi.white_is_zero else 1
            if fi.lut_size > 0:
                self.n_entries += 1
                self.colour_map_size = MAP_SIZE * 2
            bytes_per_pixel = 2
        elif t == fi_mod.GRAY32_FLOAT:                            # :55-63
            self.bits_per_sample = 32
            self.photo_interp = 0 if fi.white_is_zero else 1
            if fi.lut_size > 0:
                self.n_entries += 1
                self.colour_map_size = MAP_SIZE * 2
            bytes_per_pixel = 4
        elif t == fi_mod.RGB:                                     # :64-69
            self.photo_interp = 2
            self.samples_per_pixel = 3
            bytes_per_pixel = 3
            bps_size = BPS_DATA_SIZE
        elif t == fi_mod.RGB48:                                   # :70-77
            self.bits_per_sample = 16
            self.photo_interp = 2
            self.samples_per_pixel = 3
            bytes_per_pixel = 6
            # **The encoder edits its caller's FileInfo.** Three 16-bit planes are one
            # 48-bit image, so the slice count that reached here as 3 is 1 from now on —
            # which is also what stops `write` chaining IFDs for it.
            fi.n_images //= 3                                     # :75
            bps_size = BPS_DATA_SIZE
        elif t == fi_mod.COLOR8:                                  # :78-82
            self.photo_interp = 3
            self.n_entries += 1
            self.colour_map_size = MAP_SIZE * 2
        else:                                                     # :83-84, `default:`
            # ij1 sets photoInterp 0 and carries on, producing a header for pixels
            # `ImageWriter` will then decline to write. `ImageWriter.write` is where
            # PyFiji refuses instead; this arm is left as ij1 has it so the refusal
            # comes from the one place that can describe the consequence.
            self.photo_interp = 0

        # `fi.unit!=null && fi.pixelWidth!=0 && fi.pixelHeight!=0` — three conditions,
        # and the two zero tests are what stop `writeScale` dividing by zero at `:339`.
        self.scaled = bool(fi.unit is not None and fi.pixel_width != 0
                           and fi.pixel_height != 0)
        if self.scaled:                                           # :86-87
            self.n_entries += 3
        if fi.file_type == fi_mod.GRAY32_FLOAT:                   # :88-89
            self.n_entries += 1
        self.description = self._make_description_string()        # :90
        if self.description is not None:                          # :91-92
            self.n_entries += 1

        # `long size` then `imageSize = size<=0xffffffffL?(int)size:0`. The **zero** is
        # not a guard, it is what gets written into StripByteCount for an image over 4 GB
        # — so such a file claims no pixels at all. Transcribed rather than raised
        # because `bigTiff` below is the branch that reports it.
        size = fi.width * fi.height * bytes_per_pixel             # :93
        self.image_size = int(size) if size <= 0xFFFFFFFF else 0   # :94
        self.stack_size = self.image_size * fi.n_images            # :95
        self.metadata_size = self._get_metadata_size()             # :96
        if self.metadata_size > 0:                                # :97-98
            self.n_entries += 2
        self.ifd_size = 2 + self.n_entries * 12 + 4               # :99
        description_size = 0 if self.description is None else len(self.description)
        self.scale_size = SCALE_DATA_SIZE if self.scaled else 0    # :101
        self.image_offset = (HDR_SIZE + self.ifd_size + bps_size + description_size
                             + self.scale_size + self.colour_map_size
                             + self.n_metadata_entries * 4 + self.metadata_size)  # :102
        fi.offset = int(self.image_offset)                        # :103
        self.bps_size = bps_size

    # -- the description ---------------------------------------------------
    def _make_description_string(self):
        """TiffEncoder.makeDescriptionString, TiffEncoder.java:477-485.

            if (fi.description.charAt(fi.description.length()-1)!=(char)0)
                fi.description += " ";
            description = fi.description.getBytes();
            description[description.length-1] = (byte)0;

        The net effect is *"the last character is always a NUL"*, reached two ways: a
        description that already ends in one keeps its length, and one that does not gets
        a space appended which is then overwritten — so nothing is ever truncated.
        `FileSaver.getDescriptionString` always ends with `(char)0` (`:806`), so the
        append arm is reachable only from a caller that set `fi.description` itself.

        **`String.getBytes()` is the platform charset**, windows-1252 on this machine.
        That is safe *here* and only because `getDescriptionString` escapes every
        character outside 0x20..0x7e into `\\uXXXX` (`FileSaver.java:812-823`) — so the
        bytes are pure ASCII plus `\\n` and the trailing NUL. A caller that assigned a
        description containing a non-ASCII character would get this machine's encoding
        baked into the file, which is `measuring.md`'s `FileWriter` hazard in a place
        nobody would look for it. Encoded here as latin-1, which agrees with
        windows-1252 over every byte a description can legally contain and raises rather
        than substituting for anything else.
        """
        if self.fi.description is None:                           # :483-484
            return None
        text = self.fi.description
        if text[-1:] != "\x00":                                   # :479-480
            text += " "
            self.fi.description = text
        raw = bytearray(text.encode("latin-1"))                   # :481
        raw[-1] = 0                                               # :482
        return bytes(raw)

    # -- the metadata block ------------------------------------------------
    def _get_metadata_size(self):
        """TiffEncoder.getMetaDataSize, TiffEncoder.java:153-241.

        Counts three things at once — the total byte size, the number of *entries* (one
        per string or blob, plus one for the header) and the number of *types* (one per
        kind present) — and the three are not proportional, which is why one pass
        computes all three.

        Two details a re-derivation gets wrong. The slice-label arm is bounded by
        `min(fi.sliceLabels.length, fi.nImages)` (`:164`) because
        `ImageStack.getSliceLabels()` hands back the stack's **internal** array, longer
        than the stack; and it counts `nSliceLabels` for every slice in that range while
        adding *size* only for the non-null ones (`:173-177`), so a null label is a real
        entry with a zero byte count rather than a skipped one. The reference's
        `stack8lbl` has an empty middle label for that reason.

        The `isNonNullLabel` pre-pass (`:165-171`) is the gate: a stack whose labels are
        all null or empty contributes **nothing**, not even entries. That is what makes a
        plain three-slice stack carry no metadata at all while `getSliceLabels()` returned
        a non-null array.

        `size>0` guards the header addition (`:238`), so a `FileInfo` with, say, an empty
        `info` string and nothing else counts one entry and one type and then returns 0 —
        and `nEntries` is left un-incremented by the caller because `metaDataSize==0`.
        The entries counted in that case are still added to `n_metadata_entries`, which
        `imageOffset` multiplies by 4. Kept as ij1 has it.
        """
        fi = self.fi
        self.n_slice_labels = 0                                   # :154
        self.n_metadata_entries = 0                               # :155
        size = 0
        n_types = 0

        if fi.info:                                               # :158-162
            self.n_metadata_entries = 1
            size = len(fi.info) * 2
            n_types += 1

        if fi.slice_labels:                                       # :163-181
            n = min(len(fi.slice_labels), fi.n_images)            # :164
            labels = fi.slice_labels[:n]
            if any(label for label in labels):                    # :165-172
                for label in labels:                              # :173-177
                    self.n_slice_labels += 1
                    if label is not None:
                        size += len(label) * 2
                if self.n_slice_labels > 0:                       # :178
                    n_types += 1
                self.n_metadata_entries += self.n_slice_labels    # :179

        if fi.display_ranges:                                     # :183-187
            self.n_metadata_entries += 1
            size += len(fi.display_ranges) * 8
            n_types += 1

        if fi.channel_luts:                                       # :189-196
            for lut in fi.channel_luts:
                if lut is not None:
                    size += len(lut)
            n_types += 1
            self.n_metadata_entries += len(fi.channel_luts)

        if fi.plot is not None:                                   # :198-202
            self.n_metadata_entries += 1
            size += len(fi.plot)
            n_types += 1

        if fi.roi is not None:                                    # :204-208
            self.n_metadata_entries += 1
            size += len(fi.roi)
            n_types += 1

        if fi.overlay:                                            # :210-217
            for blob in fi.overlay:
                if blob is not None:
                    size += len(blob)
            n_types += 1
            self.n_metadata_entries += len(fi.overlay)

        if fi.properties:                                         # :219-224
            for prop in fi.properties:
                size += len(prop) * 2
            n_types += 1
            self.n_metadata_entries += len(fi.properties)

        # `:226-235` — the plugin escape hatch. The guard is four conditions including
        # `fi.metaData[0]!=null`, so a first entry of null disables the whole block.
        if (fi.metadata_types and fi.metadata and fi.metadata[0] is not None
                and len(fi.metadata_types) == len(fi.metadata)):
            self.extra_metadata_entries = len(fi.metadata)
            n_types += self.extra_metadata_entries
            self.n_metadata_entries += self.extra_metadata_entries
            for blob in fi.metadata:
                if blob is not None:
                    size += len(blob)

        if self.n_metadata_entries > 0:                           # :236
            self.n_metadata_entries += 1      # the header's own entry
        hdr_size = 4 + n_types * 8                                # :237
        if size > 0:                                              # :238
            size += hdr_size
        self.n_metadata_types = n_types                           # :239
        return size

    # -- primitives --------------------------------------------------------
    def _short(self, out, v):
        """TiffEncoder.writeShort, `:487-495` — two bytes, `v&255` first when little."""
        out.write(struct.pack("<H" if self.little_endian else ">H", v & 0xFFFF))

    def _int(self, out, v):
        """TiffEncoder.writeInt, `:497-509`.

        `>>>` throughout, so the value is written as an **unsigned** 32-bit pattern.
        `writeIFD` passes `imageOffset` and `nextIFD` through here as `int`s, which is
        what the `bigTiff` guard above exists to keep meaningful.
        """
        out.write(struct.pack("<I" if self.little_endian else ">I", v & 0xFFFFFFFF))

    def _double(self, out, v):
        """TiffEncoder.writeDouble -> writeLong(Double.doubleToLongBits(v)), `:511-537`.

        The eight bytes of an IEEE 754 double, byte-reversed under `littleEndian`. Used
        only for `fi.displayRanges`, whose values therefore round-trip exactly — and a
        NaN keeps its payload, `doubleToLongBits` being applied to whatever is there.
        """
        out.write(struct.pack("<d" if self.little_endian else ">d", v))

    def _chars(self, out, s):
        """TiffEncoder.writeChars, `:539-554` — **UTF-16 code units, two bytes each**.

        Not the platform charset the description goes through, and not UTF-8: ij1 writes
        `s.charAt(i)` as a 16-bit value, so the metadata block's strings are UTF-16 in
        the encoder's byte order. That is why a slice label counts `length()*2` bytes in
        `getMetaDataSize` and why the reference's `third\\u00b5` label survives
        unescaped where the *description*'s `unit=` line does not.

        Python's `str` is code points, not code units, so a character outside the BMP
        would be one `len()` here and two `charAt`s in Java. `encode("utf-16-le")` gets
        the bytes right and the *count* wrong, which would put every later offset out —
        so it is refused by name rather than silently mis-sized.
        """
        if any(ord(ch) > 0xFFFF for ch in s):
            raise NotTranscribed(
                "TiffEncoder.writeChars over a character outside the BMP "
                "(TiffEncoder.java:539-554): Java counts UTF-16 code **units** and "
                "`getMetaDataSize` sizes the block with `length()*2`, so an astral "
                "character is two units to ij1 and one to Python and every offset after "
                "it would move")
        out.write(s.encode("utf-16-le" if self.little_endian else "utf-16-be"))

    def _entry(self, out, tag, field_type, count, value):
        """TiffEncoder.writeEntry, `:269-278` — one 12-byte IFD entry.

            if (count==1 && fieldType==TiffDecoder.SHORT) {
                writeShort(out, value); writeShort(out, 0);
            } else
                writeInt(out, value);

        A single SHORT is left-justified in the four value bytes with two zero bytes
        after it, which is TIFF's rule and **not** the same as writing the int: under
        big-endian a `1` becomes `00 01 00 00` here and `00 00 00 01` through the other
        arm. The condition is `count==1 && SHORT`, so the three-value BitsPerSample of an
        RGB file takes the int arm and carries an offset.
        """
        self._short(out, tag)
        self._short(out, field_type)
        self._int(out, count)
        if count == 1 and field_type == SHORT:                    # :273-275
            self._short(out, value)
            self._short(out, 0)
        else:
            self._int(out, value)                                 # :277

    # -- the blocks --------------------------------------------------------
    def _write_header(self, out):
        """TiffEncoder.writeHeader, `:243-266` — `II`/`MM`, 42, and 8."""
        if self.little_endian:                                    # :246-254
            out.write(b"II\x2a\x00\x08\x00\x00\x00")
        else:                                                     # :255-263
            out.write(b"MM\x00\x2a\x00\x00\x00\x08")

    def _write_ifd(self, out, image_offset, next_ifd):
        """TiffEncoder.writeIFD, `:281-327` — the entries, in ascending tag order.

        `tagDataOffset` starts at `HDR_SIZE + ifdSize` and is advanced by each
        variable-length block as its entry is written, so the order of the `if`s here is
        the order of the blocks after the IFD — and `write` emits them in exactly that
        order (`:119-128`). The two lists agree by construction and nothing checks it,
        which is why the reference compares the whole file.

        **`tagDataOffset` is recomputed from scratch on every IFD**, so slices 2..n of a
        stack point their description, scale and colour-map entries at the *same* bytes
        slice 1's do. Only `imageOffset` moves. That is correct and is why an ij1 stack
        does not repeat its description per slice.
        """
        fi = self.fi
        tag_data_offset = HDR_SIZE + self.ifd_size                # :282
        self._short(out, self.n_entries)                          # :283
        self._entry(out, NEW_SUBFILE_TYPE, LONG, 1, 0)            # :284
        self._entry(out, IMAGE_WIDTH, LONG, 1, fi.width)          # :285
        self._entry(out, IMAGE_LENGTH, LONG, 1, fi.height)        # :286
        if fi.file_type in (fi_mod.RGB, fi_mod.RGB48):            # :287-290
            self._entry(out, BITS_PER_SAMPLE, SHORT, 3, tag_data_offset)
            tag_data_offset += BPS_DATA_SIZE
        else:                                                     # :291
            self._entry(out, BITS_PER_SAMPLE, SHORT, 1, self.bits_per_sample)
        self._entry(out, COMPRESSION, SHORT, 1, 1)                # :292 — no compression
        self._entry(out, PHOTO_INTERP, SHORT, 1, self.photo_interp)   # :293
        if self.description is not None:                          # :294-297
            self._entry(out, IMAGE_DESCRIPTION, ASCII, len(self.description),
                        tag_data_offset)
            tag_data_offset += len(self.description)
        self._entry(out, STRIP_OFFSETS, LONG, 1, image_offset)    # :298
        self._entry(out, SAMPLES_PER_PIXEL, SHORT, 1, self.samples_per_pixel)  # :299
        self._entry(out, ROWS_PER_STRIP, LONG, 1, fi.height)      # :300
        self._entry(out, STRIP_BYTE_COUNT, LONG, 1, self.image_size)   # :301
        if self.scaled:                                           # :302-312
            self._entry(out, X_RESOLUTION, RATIONAL, 1, tag_data_offset)
            self._entry(out, Y_RESOLUTION, RATIONAL, 1, tag_data_offset + 8)
            tag_data_offset += SCALE_DATA_SIZE
            # Three named units and everything else is 1 (NONE). `nm`, `um` and `mm` all
            # land on 1, so a TIFF written from a nanometre-calibrated image carries its
            # scale as a bare ratio and its unit only in the ImageJ description.
            unit = 1
            if fi.unit == "inch":
                unit = 2
            elif fi.unit == "cm":
                unit = 3
            self._entry(out, RESOLUTION_UNIT, SHORT, 1, unit)
        if fi.file_type == fi_mod.GRAY32_FLOAT:                   # :313-316
            self._entry(out, SAMPLE_FORMAT, SHORT, 1, FLOATING_POINT)
        if self.colour_map_size > 0:                              # :317-320
            self._entry(out, COLOR_MAP, SHORT, MAP_SIZE, tag_data_offset)
            tag_data_offset += MAP_SIZE * 2
        if self.metadata_size > 0:                                # :321-325
            self._entry(out, META_DATA_BYTE_COUNTS, LONG, self.n_metadata_entries,
                        tag_data_offset)
            self._entry(out, META_DATA, BYTE, self.metadata_size,
                        tag_data_offset + 4 * self.n_metadata_entries)
            tag_data_offset += self.n_metadata_entries * 4 + self.metadata_size
        self._int(out, next_ifd)                                  # :326

    def _write_bits_per_pixel(self, out):
        """TiffEncoder.writeBitsPerPixel, `:330-335` — the same value three times."""
        bits = 16 if self.fi.file_type == fi_mod.RGB48 else 8
        for _ in range(3):
            self._short(out, bits)

    def _write_scale(self, out):
        """TiffEncoder.writeScale, `:338-348` — two RATIONALs, and a clamp.

            double xscale = 1.0/fi.pixelWidth;
            double scale = 1000000.0;
            if (xscale*scale>Integer.MAX_VALUE||yscale*scale>Integer.MAX_VALUE)
                scale = (int)(Integer.MAX_VALUE/Math.max(xscale,yscale));
            writeInt(out, (int)(xscale*scale)); writeInt(out, (int)scale); ...

        The denominator is 1,000,000 unless either numerator would overflow a signed
        int, in which case it becomes the largest value that does not — computed from
        `max(xscale, yscale)`, so the **same** denominator serves both axes and the
        coarser one loses precision. `(int)` truncates toward zero throughout, three
        times.

        Reached by the reference's `bigscale` specimen (a 0.1 nm pixel), which is the
        only way to see the clamp: at 1e-7 the plain form would want 1e13.
        `java_cast_int` is the truncation, and the values here stay inside `int` by
        construction once the clamp has run.
        """
        fi = self.fi
        xscale = 1.0 / fi.pixel_width                             # :339
        yscale = 1.0 / fi.pixel_height                            # :340
        scale = 1000000.0                                         # :341
        if xscale * scale > _INT_MAX or yscale * scale > _INT_MAX:  # :342-343
            scale = float(int(_INT_MAX / max(xscale, yscale)))
        self._int(out, int(xscale * scale))                       # :344
        self._int(out, int(scale))                                # :345
        self._int(out, int(yscale * scale))                       # :346
        self._int(out, int(scale))                                # :347

    def _write_colour_map(self, out):
        """TiffEncoder.writeColorMap, `:356-366` — 1536 bytes, and the packing is odd.

            byte[] colorTable16 = new byte[MAP_SIZE*2];
            int j = littleEndian?1:0;
            for (int i=0; i<fi.lutSize; i++) {
                colorTable16[j] = fi.reds[i];
                colorTable16[512+j] = fi.greens[i];
                colorTable16[1024+j] = fi.blues[i];
                j += 2;
            }

        Each 8-bit entry becomes a 16-bit word whose **other byte is left zero**, so the
        colour map ij1 writes is 0x??00 big-endian or 0x00?? little-endian — that is,
        the 8-bit value in the *high* byte either way, since `j` starts at 1 for
        little-endian. TIFF's ColorMap is 16-bit and a reader is meant to scale by 257;
        ij1 shifts by 8 instead, so an ij1 colour map maxes at 0xFF00 rather than 0xFFFF.
        Not a bug the writer can fix — `TiffDecoder` reads its own files back the same
        way — but it is why the block is transcribed as a byte layout rather than as
        `value * 257`.

        The three planes sit at 0, 512 and 1024, and `fi.lutSize` bounds the loop, so a
        palette shorter than 256 leaves the tail zero rather than repeating.
        """
        fi = self.fi
        table = np.zeros(MAP_SIZE * 2, dtype=np.uint8)
        j = 1 if self.little_endian else 0                        # :358
        n = fi.lut_size
        idx = j + 2 * np.arange(n)
        table[idx] = fi.palette[:n, 0]                            # :360
        table[512 + idx] = fi.palette[:n, 1]                      # :361
        table[1024 + idx] = fi.palette[:n, 2]                     # :362
        out.write(table.tobytes())

    def _write_metadata(self, out):
        """TiffEncoder.writeMetaData, `:371-472` — byte counts, then types, then bodies.

        Three passes over the same eight kinds in the same order, and the order is the
        contract: `TiffDecoder.getMetaData` walks the type header and the byte counts in
        parallel. Every count is written even where the body is empty — a null slice
        label writes `0` (`:378-379`) — because the counts array is indexed by entry.

        The first `writeInt` is the **header's own** byte count, `4+nMetaDataTypes*8`
        (`:374`), which is why `n_metadata_entries` was incremented by one in
        `getMetaDataSize`. Miss it and every subsequent count is off by one slot.

        `fi.info` is guarded by `length()>0` in the *counting* pass (`:158`) and by
        `!=null` alone in both writing passes (`:406`, `:444`), so an **empty** info
        string writes a type header and a body of nothing while contributing no count.
        Transcribed as ij1 has it: the asymmetry is real and the result is a metadata
        block whose type list is longer than its counts, which `TiffDecoder` survives
        because the count for it was never written. PyFiji's `FileSaver` never produces
        it — `getInfoProperty` returns null for an empty string
        (`ImagePlus.java:1639-1640`) — so the arm exists and is unreachable from here.
        """
        fi = self.fi
        # -- byte counts (the META_DATA_BYTE_COUNTS block) ------------------
        self._int(out, 4 + self.n_metadata_types * 8)             # :374
        if fi.info:                                               # :375-376
            self._int(out, len(fi.info) * 2)
        for i in range(self.n_slice_labels):                      # :377-382
            label = fi.slice_labels[i]
            self._int(out, 0 if label is None else len(label) * 2)
        if fi.display_ranges:                                     # :383-384
            self._int(out, len(fi.display_ranges) * 8)
        if fi.channel_luts:                                       # :385-388
            for lut in fi.channel_luts:
                self._int(out, len(lut))
        if fi.plot is not None:                                   # :389-390
            self._int(out, len(fi.plot))
        if fi.roi is not None:                                    # :391-392
            self._int(out, len(fi.roi))
        if fi.overlay:                                            # :393-396
            for blob in fi.overlay:
                self._int(out, len(blob))
        if fi.properties:                                         # :397-400
            for prop in fi.properties:
                self._int(out, len(prop) * 2)
        for i in range(self.extra_metadata_entries):              # :401-402
            self._int(out, len(fi.metadata[i]))

        # -- the type header ------------------------------------------------
        self._int(out, MAGIC_NUMBER)                              # :405
        if fi.info is not None:                                   # :406-409
            self._int(out, INFO)
            self._int(out, 1)
        if self.n_slice_labels > 0:                               # :410-413
            self._int(out, LABELS)
            self._int(out, self.n_slice_labels)
        if fi.display_ranges:                                     # :414-417
            self._int(out, RANGES)
            self._int(out, 1)
        if fi.channel_luts:                                       # :418-421
            self._int(out, LUTS)
            self._int(out, len(fi.channel_luts))
        if fi.plot is not None:                                   # :422-425
            self._int(out, PLOT)
            self._int(out, 1)
        if fi.roi is not None:                                    # :426-429
            self._int(out, ROI)
            self._int(out, 1)
        if fi.overlay:                                            # :430-433
            self._int(out, OVERLAY)
            self._int(out, len(fi.overlay))
        if fi.properties:                                         # :434-437
            self._int(out, PROPERTIES)
            self._int(out, len(fi.properties))
        for i in range(self.extra_metadata_entries):              # :438-441
            self._int(out, fi.metadata_types[i])
            self._int(out, 1)

        # -- the bodies -----------------------------------------------------
        if fi.info is not None:                                   # :444-445
            self._chars(out, fi.info)
        for i in range(self.n_slice_labels):                      # :446-449
            if fi.slice_labels[i] is not None:
                self._chars(out, fi.slice_labels[i])
        if fi.display_ranges:                                     # :450-453
            for v in fi.display_ranges:
                self._double(out, v)
        if fi.channel_luts:                                       # :454-457
            for lut in fi.channel_luts:
                out.write(bytes(lut))
        if fi.plot is not None:                                   # :458-459
            out.write(fi.plot)
        if fi.roi is not None:                                    # :460-461
            out.write(fi.roi)
        if fi.overlay:                                            # :462-465
            for blob in fi.overlay:
                out.write(blob)
        if fi.properties:                                         # :466-469
            for prop in fi.properties:
                self._chars(out, prop)
        for i in range(self.extra_metadata_entries):              # :470-471
            out.write(fi.metadata[i])

    # -- the whole file ----------------------------------------------------
    def write(self, out) -> None:
        """TiffEncoder.write(OutputStream), TiffEncoder.java:110-147.

        Header, first IFD, then each variable-length block **in the order `writeIFD`
        advanced `tagDataOffset` through them**, then the pixels, then the remaining
        IFDs. Nothing here recomputes an offset: the constructor did, and this method's
        only arithmetic is the stack chain.

        `stackSize` is a `long` in ij1 and the `bigTiff` test is
        `nextIFD+fi.nImages*ifdSize>=0xffffffffL` — an unsigned comparison ij1 makes in
        64-bit and then throws away by casting `nextIFD` to `int` at `:118`. Python's
        ints are unbounded so the test is exact here; the cast is in `_int`'s mask.
        """
        fi = self.fi
        self._write_header(out)                                   # :111
        next_ifd = 0                                              # :112
        if fi.n_images > 1:                                       # :113-114
            next_ifd = self.image_offset + self.stack_size
        big_tiff = next_ifd + fi.n_images * self.ifd_size >= 0xFFFFFFFF   # :115
        if big_tiff:                                              # :116-117
            next_ifd = 0
        image_offset = self.image_offset
        self._write_ifd(out, int(image_offset), int(next_ifd))     # :118
        if fi.file_type in (fi_mod.RGB, fi_mod.RGB48):            # :119-120
            self._write_bits_per_pixel(out)
        if self.description is not None:                          # :121-122
            out.write(self.description)                           # `writeDescription`
        if self.scale_size > 0:                                   # :123-124
            self._write_scale(out)
        if self.colour_map_size > 0:                              # :125-126
            self._write_colour_map(out)
        if self.metadata_size > 0:                                # :127-128
            self._write_metadata(out)
        image_writer.write(out, fi)                               # :129
        if next_ifd > 0:                                          # :130-144
            ifd_size2 = self.ifd_size
            if self.metadata_size > 0:
                # Slice 1 owns the metadata; every later IFD is two entries shorter.
                self.metadata_size = 0                            # :133
                self.n_entries -= 2                               # :134
                ifd_size2 -= 2 * 12                               # :135
            for i in range(2, fi.n_images + 1):                   # :137-143
                next_ifd = 0 if i == fi.n_images else next_ifd + ifd_size2
                image_offset += self.image_size
                self._write_ifd(out, int(image_offset), int(next_ifd))
        elif big_tiff:                                            # :145-146
            IJ.log("Stack is larger than 4GB. Most TIFF readers will only open the "
                   "first image. Use this information to open as raw:\n" + str(fi))

