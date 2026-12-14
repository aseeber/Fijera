"""NOT A TRANSCRIPTION — `java.util.zip.ZipOutputStream` and `java.util.zip.ZipEntry`, as far
as `FileSaver.saveAsZip` drives them.

**The fourth module in `ij1/` whose target is not an ij1 source file**, after `awt_image.py`,
`shortfall.py` and `system_properties.py`, and it is `awt_image.py`'s shape rather than the
other two's: a target outside ij1 whose *output* is the thing to be reproduced. There is no
ij1 arithmetic here to transcribe — `FileSaver.java:321` constructs a JDK stream and
`:323-326` hands it a `TiffEncoder` — so the claim this module makes is the one
[ADR 0015](../../../docs/adr/0015-evidence-for-another-implementation.md) governs: the bytes
match, measured, against files that implementation wrote.

The guarantee a reader loses is none. No citation of an ij1 line resolves here; `saveAsZip`'s
six statements are in `ij1/file_saver.py` where the one-module-per-ij1-source-file rule puts
them, and this module is the JDK stream those statements write through.

WHY THIS FILE EXISTS AT ALL, WHEN `zipfile` IS IN THE STANDARD LIBRARY
=====================================================================
Because `zipfile` writes a **different archive** for the same entry, and the difference was
measured rather than suspected. `java.util.zip.ZipOutputStream` streams a DEFLATED entry
whose size it does not know in advance, so it writes zeroes into the local header's
`crc`/`csize`/`size` and a 16-byte data descriptor after the data, with general-purpose bit 3
set; and it sets bit 11 (`EFS`, the UTF-8 name flag) **whatever the name is**, because its
coder is UTF-8. Python's `zipfile` does neither for an ASCII name written to a seekable file:
it seeks back and patches the local header, and it sets bit 11 only when the name needs it.

So a `zipfile` archive of the identical entry differs from ij1's in the local header's flag
and in 16 bytes that are present in one file and absent from the other. What is the same is
the part that was in doubt — see `DEFLATE_IS_THE_SAME_LIBRARY` below.

EVERY FIELD WIDTH AND EVERY CONSTANT HERE IS GRADED AGAINST ij1's OWN BYTES
===========================================================================
`docs/wayfinder/writer-reference.tsv`'s `bytes` group
([#546](https://github.com/aseeber/PyFiji/issues/546)) holds six archives Fiji's own JVM
wrote, in full hex, one per specimen. `tools/writer_survey.py --compare` rebuilds each of the
six through this module and compares byte for byte, and `tests/test_writer.py` asserts the
comparison. That is the oracle for every number below, and it is why this file cites a
measurement where a transcription would normally cite a Java line: the JDK's source is not in
this tree, so a claim about `writeLOC` would be a claim nothing here could check.

What the measurement says, as a shape:

    LOC   signature 04034b50, version 20, flag 0x808, method 8, dostime, crc 0,
          csize 0, size 0, namelen, extralen 0, name
    data  the raw deflate stream
    EXT   signature 08074b50, crc, csize, size
    CEN   signature 02014b50, version made by 20, version needed 20, flag 0x808,
          method 8, dostime, crc, csize, size, namelen, extralen 0, commentlen 0,
          disk 0, internal attrs 0, external attrs 0, local offset, name
    END   signature 06054b50, disk 0, cd disk 0, count, count, cd size, cd offset,
          comment length 0

DEFLATE_IS_THE_SAME_LIBRARY, AND THAT IS THE MEASUREMENT THE ROW TURNED ON
==========================================================================
`java.util.zip.Deflater` is zlib and so is Python's `zlib`, but "the same algorithm" and "the
same bytes" are different claims and only one of them makes a row gradeable. Measured on the
`g8` archive: the JDK deflated a 184-byte TIFF to 94 bytes, and
`zlib.compressobj(-1, DEFLATED, -15)` over the same 184 bytes returns **those 94 bytes**.
Level, strategy, window and the flush discipline all agree, and the agreement holds on all six
specimens through `--compare`.

The one thing that had to be got right to keep it holding is that nothing may flush the
deflater mid-entry. `write` below feeds the compressor and keeps whatever it hands back; the
only `flush` is `close_entry`'s, which is zlib's `Z_FINISH`. A `Z_SYNC_FLUSH` anywhere in the
middle would insert an empty stored block and the stream would still inflate to the same TIFF
while no longer being ij1's file.

THE FOUR BYTES THAT ARE NOT THE IMAGE
=====================================
`FileSaver.java:323` is `zos.putNextEntry(new ZipEntry(name))` and nothing calls `setTime`, so
`put_next_entry` stamps the entry from the clock. Measured, by writing every specimen twice
2.1 s apart: the two archives differ at **exactly two offsets** — `10` and the corresponding
byte of the central record — which are the low bytes of the DOS time field in the local header
(`LOC+10`) and in the central record (`CEN+12`). The field is four bytes wide at each place,
so eight bytes of an archive are a clock reading and every other byte is the image. The date
and the high byte of the time did not move because 2.1 s is not a day; they move on the same
rule.

That is what `--compare` masks and the *only* thing it masks, and `java_to_dos_time` is graded
separately against the stamp the reference itself carries, so the eight bytes are checked too
— just not against a clock reading taken on another day.

**A clock reading is recoverable, which is the thing nobody had tried.** The `ZIP...` cell in
`command-effects.tsv:74` records a four-byte digest of an archive Fiji wrote on a date nobody
wrote down. Enumerating every two-second slot of 2026 and writing the candidate into those
eight bytes finds **exactly one** stamp per specimen that digests to the committed value —
2026-08-20 10:57:24 and 11:12:46 local, fifteen minutes apart, which is the shape of one sweep
run rather than of a collision. So the cell is graded whole, digest included, by
`tests/test_zip_output_stream.py`, and `sampled-cells.tsv:6`'s ruling that it is *a coin* is
true of a re-drive and no longer true of a comparison.

ZIP64, MEASURED ON JDK 8u322 RATHER THAN ON A 4 GiB FILE
========================================================
A `TiffEncoder` stack can pass 4 GiB, so the zip64 records are written, and every one of them
was read off the bundled JRE (`zulu8.60.0.21`, 8u322) under headless `jjs` with no large file
anywhere: the JDK stream wrote into a `ByteArrayOutputStream` while reflection set its private
`written` counter (and the `CRC32`'s private `crc` for a `STORED` entry) to the boundary being
asked about. The bytes are committed as hex in `tests/test_zip_output_stream.py`, which
rebuilds each through this module with the same synthetic counter. The rules, all of them
`>=` and not `>`:

* An entry whose `size` or `csize` is `>= 0xffffffff` and whose sizes are in the local header
  (no data descriptor) writes version 45, `0xffffffff` twice, and a 20-byte zip64 extra
  (`0x0001`, 16, `size`, `csize`). A data-descriptor entry's local header never changes; its
  descriptor widens to two 8-byte sizes instead.
* A central record widens field by field: each of `csize`, `size` and the local-header offset
  that is `>= 0xffffffff` is written `0xffffffff` and appended, as 8 bytes, to a `0x0001` extra
  in the order **size, csize, offset**; any one of them makes both version shorts 45.
* The end record is preceded by a zip64 end record (`0x06064b50`) and its locator
  (`0x07064b50`) when the directory's offset or length is `>= 0xffffffff` **or the entry count
  is `>= 0xffff`** — 65,535 entries already, not 65,536 — and the plain record then carries
  `0xffff` for the count and `0xffffffff` for each wide field.

Ordinary archives are untouched: every branch above is taken only at a boundary no measured
specimen comes near, and below it the bytes are the six references' bit for bit.

NOT TRANSCRIBED:

* **Entry comments, extra fields and the archive comment.** All three are empty in every
  measured archive, and `ZipEntry.setComment`/`setExtra` have no caller in `FileSaver`.
* **`jdk.util.zip.inhibitZip64`**, the system property that suppresses the count-only zip64
  end record. It is unset in Fiji, and unset is what is written here.
"""
from __future__ import annotations

import struct
import time
import zlib

#: `ZipEntry.STORED` and `ZipEntry.DEFLATED`. The second is `ZipOutputStream`'s default
#: method and the only one `saveAsZip` ever selects.
STORED = 0
DEFLATED = 8

#: The four signatures, little-endian on the wire. Read off the measured archives rather
#: than off `ZipConstants`, and they are the format's and not the JDK's.
LOCSIG = 0x04034B50
EXTSIG = 0x08074B50
CENSIG = 0x02014B50
ENDSIG = 0x06054B50

#: General-purpose bit 3: the sizes and the CRC follow the data instead of preceding it.
#: Set for a DEFLATED entry whose size is unknown when the header is written, which is every
#: entry `saveAsZip` writes.
HAS_DATA_DESCRIPTOR = 0x0008

#: General-purpose bit 11, the JDK's `EFS`: the name is UTF-8. **Set unconditionally**, and
#: that is the measurement rather than a reading — the reference's entry names are all plain
#: ASCII (`out.dat.tif`) and the flag is `0x808` in all six. A `ZipOutputStream` built on a
#: UTF-8 coder, which is JDK 8's default, says so about every name whether or not it had to.
EFS = 0x0800

#: The two `version` shorts: 10 (1.0) for `STORED` and 20 (2.0) for `DEFLATED`.
VERSION_STORED = 10
VERSION_DEFLATED = 20

#: `ZipEntry.DOSTIME_BEFORE_1980` — 1 January 1980, 00:00:00, the earliest a DOS timestamp can
#: express. Anything older is clamped to it rather than wrapping.
DOSTIME_BEFORE_1980 = (1 << 21) | (1 << 16)

#: A 32-bit field's ceiling, and the value written in its place once a size or offset reaches
#: it. **Reaches**, measured: `0xfffffffe` is written plainly and `0xffffffff` itself already
#: moves to the zip64 extra.
ZIP64_MAGICVAL = 0xFFFFFFFF
#: The entry-count ceiling of the plain end record; 65,535 entries already take zip64.
ZIP64_MAGICCOUNT = 0xFFFF
#: The zip64 extended-information extra field's header id.
ZIP64_EXTID = 0x0001
#: The zip64 end record and its locator, read off the measured archives.
ZIP64_ENDSIG = 0x06064B50
ZIP64_LOCSIG = 0x07064B50
#: The zip64 end record's fixed length; its own size field is this less the 12 bytes of
#: signature and size field, and is measured as 44.
ZIP64_ENDHDR = 56
#: "Version needed" 4.5, written on every record that carries zip64 data.
VERSION_ZIP64 = 45


class ZipException(OSError):
    """`java.util.zip.ZipException`, which is an `IOException` — so `FileSaver.saveAsZip`'s
    `catch (IOException e)` would catch it, as `file_saver`'s `except OSError` does."""


def java_to_dos_time(millis: float) -> int:
    """`ZipUtils.javaToDosTime` — epoch milliseconds to a packed DOS date-and-time word.

    The low sixteen bits are the time (hours `<<11`, minutes `<<5`, **seconds halved**) and
    the high sixteen the date (years since 1980 `<<9`, month `<<5`, day). Two seconds is the
    format's whole resolution, which is why two writes of the same image 2.1 s apart differ
    and two writes 0.5 s apart may not.

    **Local time, not UTC.** The JDK's `javaToDosTime` builds the fields through the
    deprecated `java.util.Date` getters, which read the default time zone; `time.localtime`
    is the same reading. A UTC derivation would be off by the offset and would look right on
    one machine in winter.

    Graded against the reference: the `g8` archive carries `0x5d498cdd`, which unpacks to
    2026-10-09 17:39:58 local, and `tests/test_writer.py` runs that date back through this
    function. `java.util.Date.getSeconds()` can report 60 on a leap second and `>>1` carries
    it to 30 rather than overflowing the field, so the shift is written as a shift.
    """
    if millis < 0:
        return DOSTIME_BEFORE_1980
    t = time.localtime(millis / 1000.0)
    if t.tm_year < 1980:
        return DOSTIME_BEFORE_1980
    return (((t.tm_year - 1980) << 25) | ((t.tm_mon) << 21) | (t.tm_mday << 16)
            | (t.tm_hour << 11) | (t.tm_min << 5) | (t.tm_sec >> 1))


def dos_time_parts(dostime: int) -> tuple:
    """The inverse of `java_to_dos_time`, as `(year, month, day, hour, minute, second)`.

    Not ij1's — `ZipEntry.getTime` goes the other way through a `Calendar` — but the
    reference's archives carry a stamp and a reader of this module wants to be able to say
    what it was without a hex dump. `tools/writer_survey.py` reports it beside the two offsets
    it masks, so the thing being masked is legible rather than merely excluded.
    """
    return (1980 + ((dostime >> 25) & 0x7F), (dostime >> 21) & 0x0F,
            (dostime >> 16) & 0x1F, (dostime >> 11) & 0x1F,
            (dostime >> 5) & 0x3F, (dostime & 0x1F) * 2)


class ZipEntry:
    """`java.util.zip.ZipEntry(String name)`.

    The five fields `ZipOutputStream` reads and writes back. `-1` is the JDK's "not set" in
    every one of them, and it is load-bearing in two places: `put_next_entry` stamps the clock
    only when `xdostime` is still `-1`, which is the sentence `saveAsZip` leans on, and it
    chooses the data-descriptor flag on the three size fields being unset.
    """

    def __init__(self, name):
        if name is None:
            raise ValueError("ZipEntry name is null")
        #: The entry name, exactly as it goes on the wire under UTF-8.
        self.name = name
        self.xdostime = -1
        self.method = -1
        self.crc = -1
        self.size = -1
        self.csize = -1
        self.flag = 0

    def set_time(self, millis):
        """`ZipEntry.setTime(long)`. The JDK keeps the sub-second remainder in the high half
        of `xdostime` and writes only the low 32 bits, so the remainder cannot reach a file
        and is not modelled."""
        self.xdostime = java_to_dos_time(millis)

    # The four setters below are measured on 8u322 (`tests/test_zip_output_stream.py`'s
    # `MEASURED_REFUSALS`): each refusal is an `IllegalArgumentException`, here `ValueError`.
    def set_method(self, method: int) -> None:
        """`ZipEntry.setMethod(int)` — only `STORED` and `DEFLATED`."""
        if method not in (STORED, DEFLATED):
            raise ValueError("invalid compression method")
        self.method = method

    def set_size(self, size: int) -> None:
        """`ZipEntry.setSize(long)`. Negative refuses; 4 GiB and past do **not** — JDK 8
        accepts any non-negative `long` and leaves the width to the writer's zip64 records."""
        if size < 0:
            raise ValueError("invalid entry size")
        self.size = size

    def set_compressed_size(self, csize: int) -> None:
        """`ZipEntry.setCompressedSize(long)`, which checks nothing."""
        self.csize = csize

    def set_crc(self, crc: int) -> None:
        """`ZipEntry.setCrc(long)` — an unsigned 32-bit value or a refusal."""
        if crc < 0 or crc > 0xFFFFFFFF:
            raise ValueError("invalid entry crc-32")
        self.crc = crc

    def __repr__(self):
        return f"ZipEntry({self.name!r})"


class ZipOutputStream:
    """`java.util.zip.ZipOutputStream(OutputStream)`, for the one shape `saveAsZip` drives.

    Used exactly as ij1 uses it::

        zos = ZipOutputStream(open(path, "wb"))
        zos.put_next_entry(ZipEntry(name))
        TiffEncoder(fi).write(zos)
        zos.close()

    `close` is what writes the central directory, which is why ij1's `out.close()` at
    `FileSaver.java:326` is not housekeeping: the archive is a partial file until it runs.
    """

    def __init__(self, out):
        self.out = out
        #: Bytes written to `out`, which is also the next entry's local-header offset.
        self.written = 0
        #: `(entry, local header offset)` per entry, in write order — the central directory.
        self.entries = []
        self.current = None
        self._deflater = None
        self._crc = 0
        self._uncompressed = 0
        self._compressed = 0
        self._finished = False
        #: `ZipOutputStream.method`, the default for an entry that names none.
        self.method = DEFLATED

    def set_method(self, method: int) -> None:
        """`ZipOutputStream.setMethod(int)` — default compression method for entries.
        Measured: anything else is `IllegalArgumentException("invalid compression method")`."""
        if method not in (STORED, DEFLATED):
            raise ValueError("invalid compression method")
        self.method = method

    # -- the entry ---------------------------------------------------------
    def put_next_entry(self, entry) -> None:
        """`ZipOutputStream.putNextEntry(ZipEntry)` — close the open entry, stamp the clock,
        choose the flag, write the local header.

        **The stamp is here and not in `ZipEntry`**, and that is the whole of why a `ZIP...`
        cell's digest is not a property of the image: an entry that nobody gave a time to gets
        one at the moment its header is written. See the module docstring's fourth section.
        """
        if self.current is not None:
            self.close_entry()
        if entry.xdostime == -1:
            entry.set_time(time.time() * 1000.0)
        if entry.method == -1:
            entry.method = self.method
        if entry.method == STORED:
            if entry.size == -1:
                entry.size = entry.csize
            elif entry.csize == -1:
                entry.csize = entry.size
            elif entry.size != entry.csize:
                raise ValueError(
                    f"invalid entry size (expected {entry.size} but got {entry.csize} bytes)"
                )
            if entry.size == -1 or entry.crc == -1:
                raise ValueError("STORED entry missing size, compressed size, or crc-32")
            entry.flag = EFS
            self._deflater = None
        elif entry.method == DEFLATED:
            entry.flag = 0
            if entry.size == -1 or entry.csize == -1 or entry.crc == -1:
                entry.flag = HAS_DATA_DESCRIPTOR
            entry.flag |= EFS
            self._deflater = zlib.compressobj(zlib.Z_DEFAULT_COMPRESSION, zlib.DEFLATED, -15)
        else:
            # Measured: an entry whose method field holds anything else (reachable in the JDK
            # only by reflection, since `setMethod` refuses first) is a `ZipException`.
            raise ZipException("unsupported compression method")
        offset = self.written
        self._write_loc(entry)
        self.current = (entry, offset)
        self._crc = 0
        self._uncompressed = 0
        self._compressed = 0

    def write(self, data) -> None:
        """`DeflaterOutputStream.write` — the CRC and the length over the *input*, the file
        over the output. Takes anything the buffer protocol accepts, because `TiffEncoder`
        hands it `bytes` and `numpy` arrays both."""
        if self.current is None:
            raise ValueError("no current ZIP entry")
        entry, _offset = self.current
        view = data if isinstance(data, (bytes, bytearray)) else bytes(data)
        self._crc = zlib.crc32(view, self._crc)
        self._uncompressed += len(view)
        if entry.method == STORED:
            self._emit(view)
            self._compressed += len(view)
        else:
            chunk = self._deflater.compress(view)
            if chunk:
                self._emit(chunk)
                self._compressed += len(chunk)

    def close_entry(self) -> None:
        """`ZipOutputStream.closeEntry` — finish the stream, validate/fill sizes,
        and write the data descriptor when `HAS_DATA_DESCRIPTOR` is set."""
        if self.current is None:
            return
        entry, _offset = self.current
        if entry.method == STORED:
            if self._uncompressed != entry.size:
                raise ValueError(
                    f"invalid entry size (expected {entry.size} but got {self._uncompressed} bytes)"
                )
            if (self._crc & 0xFFFFFFFF) != (entry.crc & 0xFFFFFFFF):
                raise ValueError(
                    f"invalid entry crc-32 (expected {entry.crc:#x} "
                    f"but got {self._crc & 0xFFFFFFFF:#x})"
                )
        else:
            tail = self._deflater.flush()
            if tail:
                self._emit(tail)
                self._compressed += len(tail)
            entry.crc = self._crc & 0xFFFFFFFF
            entry.size = self._uncompressed
            entry.csize = self._compressed
            self._write_ext(entry)
        self.entries.append(self.current)
        self.current = None
        self._deflater = None

    def finish(self) -> None:
        """`ZipOutputStream.finish` — the central directory and the end record. Idempotent,
        as the JDK's is."""
        if self._finished:
            return
        if self.current is not None:
            self.close_entry()
        offset = self.written
        for entry, local in self.entries:
            self._write_cen(entry, local)
        self._write_end(offset, self.written - offset)
        self._finished = True

    def close(self) -> None:
        """`ZipOutputStream.close` — `finish`, then close what we were given. ij1 reaches this
        through `DataOutputStream.close()` (`FileSaver.java:326`), which closes the chain."""
        self.finish()
        self.out.close()

    # -- the four records --------------------------------------------------
    def _emit(self, raw) -> None:
        self.out.write(raw)
        self.written += len(raw)

    def _name_bytes(self, entry):
        return entry.name.encode("utf-8")

    def _write_loc(self, entry) -> None:
        name = self._name_bytes(entry)
        version = VERSION_STORED if entry.method == STORED else VERSION_DEFLATED
        if entry.flag & HAS_DATA_DESCRIPTOR:
            # The sizes follow the data, so the header has no width to outgrow: measured
            # unchanged on a 4 GiB DEFLATED entry.
            self._emit(struct.pack(
                "<IHHHIIIIHH", LOCSIG, version, entry.flag, entry.method,
                entry.xdostime & 0xFFFFFFFF, 0, 0, 0, len(name), 0))
            self._emit(name)
            return
        # Sizes in the header: `>= 0xffffffff` on either moves both to a 20-byte zip64 extra
        # (id, 16, size, csize) and the version to 45 — the `stored ffffffff` measurement.
        zip64 = entry.csize >= ZIP64_MAGICVAL or entry.size >= ZIP64_MAGICVAL
        if zip64:
            self._emit(struct.pack(
                "<IHHHIIIIHH", LOCSIG, VERSION_ZIP64, entry.flag, entry.method,
                entry.xdostime & 0xFFFFFFFF, entry.crc, ZIP64_MAGICVAL, ZIP64_MAGICVAL,
                len(name), 20))
            self._emit(name)
            self._emit(struct.pack("<HHQQ", ZIP64_EXTID, 16, entry.size, entry.csize))
            return
        self._emit(struct.pack(
            "<IHHHIIIIHH", LOCSIG, version, entry.flag, entry.method,
            entry.xdostime & 0xFFFFFFFF, entry.crc, entry.csize, entry.size, len(name), 0))
        self._emit(name)

    def _write_ext(self, entry) -> None:
        if not entry.flag & HAS_DATA_DESCRIPTOR:
            return
        if entry.csize >= ZIP64_MAGICVAL or entry.size >= ZIP64_MAGICVAL:
            # Measured on a 0xffffffff-byte DEFLATED entry: 24 bytes, both sizes 8 wide.
            self._emit(struct.pack("<IIQQ", EXTSIG, entry.crc, entry.csize, entry.size))
            return
        self._emit(struct.pack("<IIII", EXTSIG, entry.crc, entry.csize, entry.size))

    def _write_cen(self, entry, local_offset) -> None:
        name = self._name_bytes(entry)
        version = VERSION_STORED if entry.method == STORED else VERSION_DEFLATED
        # Field by field: each that reaches 0xffffffff is written as the magic value and
        # carried at 8 bytes in one `0x0001` extra, in the order size, csize, offset.
        wide = []
        csize, size, offset = entry.csize, entry.size, local_offset
        if size >= ZIP64_MAGICVAL:
            size = ZIP64_MAGICVAL
            wide.append(entry.size)
        if csize >= ZIP64_MAGICVAL:
            csize = ZIP64_MAGICVAL
            wide.append(entry.csize)
        if offset >= ZIP64_MAGICVAL:
            offset = ZIP64_MAGICVAL
            wide.append(local_offset)
        if wide:
            version = VERSION_ZIP64
        extra = (struct.pack(f"<HH{len(wide)}Q", ZIP64_EXTID, 8 * len(wide), *wide)
                 if wide else b"")
        self._emit(struct.pack(
            "<IHHHHIIIIHHHHHII", CENSIG, version, version,
            entry.flag, entry.method, entry.xdostime & 0xFFFFFFFF,
            entry.crc, csize, size,
            len(name), len(extra), 0, 0, 0, 0, offset))
        self._emit(name)
        self._emit(extra)

    def _write_end(self, cen_offset, cen_length) -> None:
        count = len(self.entries)
        xlen = min(cen_length, ZIP64_MAGICVAL)
        xoff = min(cen_offset, ZIP64_MAGICVAL)
        zip64 = (cen_length >= ZIP64_MAGICVAL or cen_offset >= ZIP64_MAGICVAL
                 or count >= ZIP64_MAGICCOUNT)
        if zip64:
            # Measured at 65,535 entries and at a directory offset of 0xffffffff: the zip64
            # end record (size 44, versions 45, disks 0, the true count twice, length,
            # offset) and its locator (disk 0, the record's own offset, 1 disk).
            here = self.written
            self._emit(struct.pack("<IQHHIIQQQQ", ZIP64_ENDSIG, ZIP64_ENDHDR - 12,
                                   VERSION_ZIP64, VERSION_ZIP64, 0, 0, count, count,
                                   cen_length, cen_offset))
            self._emit(struct.pack("<IIQI", ZIP64_LOCSIG, 0, here, 1))
            count = min(count, ZIP64_MAGICCOUNT)
        self._emit(struct.pack("<IHHHHIIH", ENDSIG, 0, 0, count, count, xlen, xoff, 0))
