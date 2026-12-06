"""`java.util.zip.ZipOutputStream`, and the `File ▸ Save As ▸ ZIP...` row it lands.

[#546](https://github.com/aseeber/PyFiji/issues/546). The ticket asked one question of four
rows — *can the port's bytes equal the JDK's?* — and this file is the half of the answer that
is `yes`.

Four tiers, each failing differently on purpose.

- **Against ij1's own archives.** `docs/wayfinder/writer-reference.tsv`'s `bytes` group holds
  six ZIP files Fiji's JVM wrote, in full hex, one per specimen.
  `tools/writer_survey.py --compare` rebuilds each through `ij1/file_saver.save_as_zip` and
  compares byte for byte with the measured clock offsets zeroed, and
  `tests/test_writer.py::test_pyfiji_agrees_with_every_cell_of_the_committed_reference`
  is where that comparison is asserted. What this file adds is the *reading* of those cells:
  which bytes moved between ij1's two writes, that they are the timestamp and only the
  timestamp, and that the other three formats moved not at all.
- **Against the committed cell.** `command-effects.tsv:74`, driven through `executer.run` on
  both specimens with the reference's own options string — `test_save_dialog.py`'s recipe for
  `Tiff...`, which is #150's landing rule.
- **Against ij1's source.** The name rewrite at `FileSaver.java:298-305`, which is the reason
  the file is not where the caller put it.
- **Against nothing at all.** That `java_to_dos_time` returns the word the reference carries;
  that a `STORED` entry and a 4 GiB one refuse by name; and that the archive this port writes
  is one `zipfile` can read, which is a property no reference states and every user has.
"""
from __future__ import annotations

import binascii
import hashlib
import io
import pathlib
import struct
import sys
import threading
import time
import zipfile
import zlib

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                          # noqa: E402
import writer_survey as survey                                       # noqa: E402

from pyfiji.ij1 import executer, macro, zip_output_stream as zos     # noqa: E402
from pyfiji.ij1.file_saver import FileSaver                          # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                      # noqa: E402

REPO = pathlib.Path(__file__).resolve().parent.parent
SOURCE = REPO / "build" / "ij1src" / "ImageJ-1.54p" / "ij" / "io" / "FileSaver.java"
needs_tree = pytest.mark.skipif(not SOURCE.exists(), reason="vendored ij1 tree absent")

ROW = {r["label"]: r for r in cs.effects()}["ZIP..."]


def bytes_cells():
    """`(case, specimen) -> field -> value` over the reference's `bytes` group."""
    out: dict = {}
    for row in survey.read_reference():
        if row["group"] == "bytes":
            out.setdefault((row["case"], row["specimen"]), {})[row["field"]] = row["value"]
    return out


CELLS = bytes_cells()


# ------------------------------------------------- 1. what the measurement actually says
def test_the_group_measured_every_format_on_every_specimen_twice():
    """Thirty cases, and the shape of the table before anything is read out of it."""
    assert len(CELLS) == len(survey.BYTE_ARGS) * len(survey.SPECIMEN_ORDER) == 30
    assert {case for case, _ in CELLS} == set(survey.BYTE_ARGS)
    assert {spec for _, spec in CELLS} == set(survey.SPECIMEN_ORDER)
    for fields in CELLS.values():
        assert set(fields) == {"name", "size", "md5", "hex", "size2", "md52", "diff"}


@pytest.mark.parametrize("case", ["tiff", "gif", "jpeg", "png"])
def test_four_of_the_five_formats_write_the_same_bytes_twice(case):
    """**The finding, and the half of it that says what is *not* in the way.**

    ij1 wrote every specimen twice, 2.1 s apart. For TIFF, GIF, JPEG and PNG the two files
    are identical — same length, same digest, `diff` reading `none` — so nothing outside the
    image decides a byte of any of them. Whatever stands between `Gif...`, `Jpeg...` and
    `PNG...` and their cells, it is an encoder and not a clock, and that is a sharper
    statement than the refusal sentences could make before this was measured.

    `tiff` is the control: #89 built that encoder and #517 graded it byte-exact against
    Fiji, so a `tiff` row reading anything but `none` would indict the apparatus.
    """
    for spec in survey.SPECIMEN_ORDER:
        fields = CELLS[(case, spec)]
        assert fields["diff"] == "none", (case, spec)
        assert fields["md5"] == fields["md52"]
        assert fields["size"] == fields["size2"]


def test_a_zip_moves_at_exactly_two_offsets_and_both_are_the_dos_clock():
    """**The other half: an archive is the image plus one timestamp, written twice.**

    Each of the six ZIP cases differs from its own second write at exactly two byte offsets.
    One is `10` on every specimen — the low byte of the DOS time word in the local file
    header — and the other is `CEN+12`, the same byte of the same word in the central
    directory record. Not two bytes because the field is two wide: the field is **four** wide
    at each of the two places, and 2.1 s moves only the lowest byte of the time half, the
    date and the high byte staying put until a minute or a day turns over.

    So eight bytes of an archive are a clock reading and every other byte is the image, which
    is what makes `ZIP...` gradeable at all — and which contradicts
    [#517](https://github.com/aseeber/PyFiji/issues/517)'s *"at least one byte beyond the
    clock is still unaccounted for"*, a reading taken from a hand-built container rather than
    from ij1's own bytes.
    """
    for spec in survey.SPECIMEN_ORDER:
        fields = CELLS[("zip", spec)]
        assert fields["size"] == fields["size2"], spec
        assert fields["md5"] != fields["md52"], spec
        moved = [int(p) for p in fields["diff"].split(",")]
        blob = binascii.unhexlify(fields["hex"])
        cen = blob.find(b"PK\x01\x02")
        assert moved == [10, cen + 12], spec
        assert set(moved) <= survey.zip_clock_offsets(blob)


def test_the_measured_archive_is_the_shape_the_module_writes():
    """Every constant in `ij1/zip_output_stream.py`, read back out of ij1's own `g8` archive.

    The module cites a measurement where a transcription would normally cite a Java line, for
    the reason its docstring gives — the JDK's source is not in this tree. This is that
    measurement, unpacked field by field, so a constant edited there is red here rather than
    merely producing a different file.
    """
    blob = binascii.unhexlify(CELLS[("zip", "g8")]["hex"])
    (sig, version, flag, method, _stamp, crc, csize,
     size, namelen, extralen) = struct.unpack("<IHHHIIIIHH", blob[:30])
    assert sig == zos.LOCSIG
    assert version == zos.VERSION_DEFLATED == 20
    assert flag == zos.HAS_DATA_DESCRIPTOR | zos.EFS == 0x808, (
        "the EFS bit is set on a plain ASCII entry name, which is the one field a "
        "`zipfile`-built container would get wrong without changing the length")
    assert method == zos.DEFLATED
    assert (crc, csize, size, extralen) == (0, 0, 0, 0)
    assert blob[30:30 + namelen] == b"out.dat.tif"

    ext = blob.find(b"PK\x07\x08")
    esig, ecrc, ecsize, esize = struct.unpack("<IIII", blob[ext:ext + 16])
    assert esig == zos.EXTSIG
    payload = blob[30 + namelen:ext]
    assert (ecsize, esize) == (len(payload), 184)
    assert ecrc == zlib.crc32(zlib.decompress(payload, -15)) & 0xFFFFFFFF

    cen = blob.find(b"PK\x01\x02")
    fields = struct.unpack("<IHHHHIIIIHHHHHII", blob[cen:cen + 46])
    assert fields[0] == zos.CENSIG
    assert fields[1] == fields[2] == zos.VERSION_DEFLATED
    assert (fields[3], fields[4]) == (0x808, zos.DEFLATED)
    assert fields[9:] == (namelen, 0, 0, 0, 0, 0, 0), (
        "no extra field, no comment, disk 0, no attributes, and the entry at offset 0")

    end = blob.find(b"PK\x05\x06")
    esig2, disk, cdisk, here, total, cenlen, cenoff, comment = struct.unpack(
        "<IHHHHIIH", blob[end:end + 22])
    assert esig2 == zos.ENDSIG
    assert (disk, cdisk, here, total, comment) == (0, 0, 1, 1, 0)
    assert (cenlen, cenoff) == (end - cen, cen)


def test_python_zlib_is_the_jdks_deflater_on_every_measured_entry():
    """The measurement the row turned on, and it is one line of each archive.

    *The same algorithm* and *the same bytes* are different claims. Inflating each measured
    entry and deflating it again with Python's `zlib` at the default level returns the JDK's
    own compressed stream, on all six specimens — so level, strategy, window size and the
    flush discipline all agree, and the container was the only thing in the way.
    """
    for spec in survey.SPECIMEN_ORDER:
        blob = binascii.unhexlify(CELLS[("zip", spec)]["hex"])
        namelen = struct.unpack("<H", blob[26:28])[0]
        payload = blob[30 + namelen:blob.find(b"PK\x07\x08")]
        raw = zlib.decompress(payload, -15)
        again = zlib.compressobj(zlib.Z_DEFAULT_COMPRESSION, zlib.DEFLATED, -15)
        assert again.compress(raw) + again.flush() == payload, spec


# ------------------------------------------------------------------- 2. the clock itself
def test_the_timestamp_derivation_returns_the_word_the_reference_carries():
    """`java_to_dos_time` against a stamp ij1 wrote, rather than against its own inverse.

    The `g8` archive carries `0x5d498cdd`, which `dos_time_parts` reads as 2026-10-09
    17:39:58 local. Running that date-time back through `java_to_dos_time` has to return the
    same word — which grades the *local*-time reading as well as the packing, because a UTC
    derivation would be off by this desktop's offset and would still round-trip against
    itself.
    """
    blob = binascii.unhexlify(CELLS[("zip", "g8")]["hex"])
    stamp = struct.unpack("<I", blob[10:14])[0]
    year, month, day, hour, minute, second = zos.dos_time_parts(stamp)
    assert (year, month, day) == (2026, 10, 9)
    millis = time.mktime((year, month, day, hour, minute, second, 0, 0, -1)) * 1000.0
    assert zos.java_to_dos_time(millis) == stamp
    # The format's whole resolution is two seconds, so an odd second packs to the even one
    # below it and `dos_time_parts` can never report an odd one.
    assert second % 2 == 0
    assert zos.java_to_dos_time(millis + 1000.0) == stamp


def test_a_date_before_1980_clamps_rather_than_wrapping():
    """`DOSTIME_BEFORE_1980`, which is the one branch of the derivation no archive here
    exercises — a ZIP cannot express 1979 and the JDK answers with the floor."""
    assert zos.java_to_dos_time(-1) == zos.DOSTIME_BEFORE_1980
    before = time.mktime((1979, 6, 1, 12, 0, 0, 0, 0, -1)) * 1000.0
    assert zos.java_to_dos_time(before) == zos.DOSTIME_BEFORE_1980
    assert zos.dos_time_parts(zos.DOSTIME_BEFORE_1980) == (1980, 1, 1, 0, 0, 0)


# ------------------------------------------------------------- 3. the module's own edges
def test_an_entry_nobody_timed_is_stamped_when_its_header_is_written():
    """`put_next_entry`, and it is the statement that makes a `ZIP...` digest unreproducible.

    `FileSaver.java:323` constructs a bare `ZipEntry`, so `xdostime` is still `-1` when the
    header goes out and the stream fills it from the clock. Asserted from both ends: an entry
    given a time keeps it, and an entry given none comes back holding *now*.
    """
    entry = zos.ZipEntry("x.tif")
    assert entry.xdostime == -1
    stream = zos.ZipOutputStream(io.BytesIO())
    stream.put_next_entry(entry)
    assert entry.xdostime == zos.java_to_dos_time(time.time() * 1000.0)

    fixed = zos.ZipEntry("y.tif")
    fixed.set_time(time.mktime((2001, 2, 3, 4, 5, 6, 0, 0, -1)) * 1000.0)
    before = fixed.xdostime
    zos.ZipOutputStream(io.BytesIO()).put_next_entry(fixed)
    assert fixed.xdostime == before
    assert zos.dos_time_parts(before) == (2001, 2, 3, 4, 5, 6)


def test_stored_and_zip64_refuse_by_name():
    """`STORED` was transcribed in B36-2; >4 GiB `zip64` still refuses by name."""
    import zlib

    data = b"abcd"
    entry = zos.ZipEntry("x.tif")
    entry.method = zos.STORED
    entry.size = len(data)
    entry.csize = len(data)
    entry.crc = zlib.crc32(data) & 0xFFFFFFFF
    buf = io.BytesIO()
    s = zos.ZipOutputStream(buf)
    s.put_next_entry(entry)
    s.write(data)
    s.finish()
    assert len(buf.getvalue()) > 0
    s.close()

    stream = zos.ZipOutputStream(io.BytesIO())
    stream.put_next_entry(zos.ZipEntry("x.tif"))
    stream._uncompressed = zos.ZIP64_MAGICVAL + 1
    with pytest.raises(NotTranscribed, match="zip64"):
        stream.close_entry()


def test_the_archive_is_one_any_zip_reader_accepts():
    """A property no reference states and every user has.

    The six measured archives say this port writes ij1's bytes; they do not say those bytes
    are a *valid* archive, because a reference can only ever say the two agree. `zipfile` is
    an independent reader and it is asked here for the entry's name, its CRC and its content.
    """
    buf = io.BytesIO()
    stream = zos.ZipOutputStream(buf)
    stream.put_next_entry(zos.ZipEntry("o.tif"))
    stream.write(b"II*\x00" + bytes(range(256)) * 8)
    stream.finish()
    with zipfile.ZipFile(io.BytesIO(buf.getvalue())) as zf:
        assert zf.testzip() is None
        assert zf.namelist() == ["o.tif"]
        assert zf.read("o.tif") == b"II*\x00" + bytes(range(256)) * 8
        assert zf.getinfo("o.tif").compress_type == zipfile.ZIP_DEFLATED


def test_close_is_idempotent_and_finish_is_what_writes_the_directory():
    """ij1 reaches `finish` through a `close` on the outermost stream (`FileSaver.java:326`),
    and `file_saver._encode_zip_to` has a `with` around that call. Both have to be harmless
    twice, and an archive whose `finish` never ran has to be the thing a reader rejects —
    otherwise the `with` would be hiding a missing statement rather than backing it up."""
    buf = io.BytesIO()
    stream = zos.ZipOutputStream(buf)
    stream.put_next_entry(zos.ZipEntry("o.tif"))
    stream.write(b"x" * 64)
    stream.close_entry()
    assert b"PK\x01\x02" not in buf.getvalue(), (
        "the directory is finish's and not close_entry's")
    with pytest.raises(zipfile.BadZipFile):
        zipfile.ZipFile(io.BytesIO(buf.getvalue()))
    stream.finish()
    stream.finish()
    whole = buf.getvalue()
    stream.close()                                 # closes `buf`, as ij1's close does
    assert whole.count(b"PK\x05\x06") == 1, "the second finish wrote a second end record"
    assert buf.closed
    with zipfile.ZipFile(io.BytesIO(whole)) as zf:
        assert zf.read("o.tif") == b"x" * 64


# ------------------------------------------------------------- 4. the arm, and the source
@needs_tree
def test_the_name_rewrite_is_the_four_lines_this_arm_cites():
    """`FileSaver.java:298-305`, the reason the file is not where the caller put it."""
    lines = SOURCE.read_text(encoding="utf-8").splitlines()
    assert 'if (!path.endsWith(".zip"))' in lines[297]                  # :298
    assert "path = path+\".zip\";" in lines[298]                        # :299
    assert "name = imp.getTitle();" in lines[300]                       # :301
    assert 'if (name.endsWith(".zip"))' in lines[301]                   # :302
    assert 'if (!name.endsWith(".tif"))' in lines[303]                  # :304
    assert "zos.putNextEntry(new ZipEntry(name));" in lines[322]        # :323
    assert ".setTime" not in "\n".join(lines[294:337]), (
        "a setTime in this method would make the archive a function of the image after all")


@pytest.mark.parametrize("title, entry", [("o.tif", "o.tif"), ("plain", "plain.tif"),
                                          ("x.zip", "x.tif"), ("x.zip.zip", "x.zip.tif")])
def test_the_entry_name_is_the_rewrite_and_not_the_path(title, entry, tmp_path):
    """`:300-305` as four cases. The `.zip` is stripped **before** the `.tif` is appended, so
    a file called `x.zip` goes into an archive as `x.tif` — and `x.zip.zip` loses one `.zip`
    and keeps the other, which is `substring(0, length-4)` and not a loop."""
    saver = FileSaver(survey.build("g8"))
    saver.name = title
    saver.directory = str(tmp_path) + "/"
    assert saver.save_as_zip(str(tmp_path / "out.dat")) is True
    with zipfile.ZipFile(tmp_path / "out.dat.zip") as zf:
        assert zf.namelist() == [entry]


def test_the_archive_holds_exactly_the_bytes_the_tiff_arm_would_have_written(tmp_path):
    """The payload is `saveAsTiffStack`'s, which #517 graded byte for byte against Fiji.

    Said as an equality rather than inherited: `saveAsZip` sets its seven `FileInfo` fields in
    a different order from `saveAsTiffStack` and sets `sliceLabels` where that method loops,
    so "the same encoder" is an argument and this is the measurement. Run on the stack
    specimen, which is the one whose labels and `nImages` could differ.
    """
    plain = tmp_path / "plain.tif"
    assert FileSaver(survey.build("g8stack")).save_as_tiff(str(plain)) is True
    saver = FileSaver(survey.build("g8stack"))
    saver.name, saver.directory = "plain.tif", str(tmp_path) + "/"
    assert saver.save_as_zip(str(tmp_path / "zipped")) is True
    with zipfile.ZipFile(tmp_path / "zipped.zip") as zf:
        assert zf.read("plain.tif") == plain.read_bytes()


# ------------------------------------------------------------------------ 5. the row's cell
@pytest.fixture(params=["a", "b"])
def ran(request, tmp_path):
    """Drive `File ▸ Save As ▸ ZIP...` under the reference's own options string.

    `tests/test_save_dialog.py`'s recipe for `Tiff...`: precondition, a `Run$_` thread name,
    the options, `executer.run`, and the options cleared in a `finally`. The key is `save`
    rather than `path` because `Macro.trimKey` cuts `"Save as TIFF/ZIP"` at the first space —
    `writer-reference.tsv`'s `key` group is where that is measured, for all eleven titles.
    """
    which = request.param
    directory = tmp_path / which
    directory.mkdir()
    cs.precondition(which, directory)
    threading.current_thread().name = f"Run$_test_zip_{which}"
    macro.set_options(f"save=[{directory}/o.tif]")
    try:
        executer.run("ZIP...")
    finally:
        macro.set_options(None)
    return which, directory


def test_the_row_reproduces_every_producible_term_of_its_committed_cell(ran):
    """`command-effects.tsv:74`, five of six terms, re-serialised in the reference's order."""
    which, _directory = ran
    recorded = ROW["after_" + which]
    keys = [key for key, _value in cs.cell_keys(recorded)]
    assert keys == ["titles", "front", "files", "img.title", "img.chg", "img.fi"]
    producible = [key for key in keys if key in cs.PRODUCED]
    assert "files" not in cs.PRODUCED                      # the one exclusion, named
    expected = "; ".join(f"{k}={v}" for k, v in cs.cell_keys(recorded) if k in cs.PRODUCED)
    assert cs.observable(producible) == expected


def test_the_archive_the_row_writes_is_fijis_length_and_fijis_payload(ran):
    """The `files=` term's two halves that a live drive can state on its own.

    `command_effects.js:1247-1259` lists the directory as `name:length:digest`. The length of
    `o.tif.zip` is Fiji's exactly on both specimens, and the entry is `Save`'s own output,
    which is Fiji's byte for byte (`save-as-writers.md` §2). The digest a live drive cannot
    match, because this archive carries *this* run's clock — see the test below, which matches
    it anyway.
    """
    which, directory = ran
    recorded = dict(cs.cell_keys(ROW["after_" + which]))
    fiji = dict(part.split(":", 1) for part in recorded["files"].split(";"))
    live = {p.name: (p.stat().st_size, hashlib.sha256(p.read_bytes()).hexdigest()[:8])
            for p in sorted(directory.iterdir()) if p.is_file()}
    assert set(live) == set(fiji) == {"o.tif", "o.tif.zip", "s.tif"}

    length, _digest = fiji["o.tif.zip"].split(":")
    assert live["o.tif.zip"][0] == int(length), (
        "the container's length is a function of the image and is Fiji's")
    archive = directory / "o.tif.zip"
    with zipfile.ZipFile(archive) as zf:
        assert zf.namelist() == ["o.tif"]
        payload = zf.read("o.tif")
    assert len(payload) == {"a": 72503, "b": 199355}[which], (
        "the entry is what File ▸ Save writes, which #517 measured against Fiji")


#: **The moment Fiji wrote each committed `ZIP...` archive, recovered from the cell itself.**
#:
#: [#517](https://github.com/aseeber/PyFiji/issues/517) searched 59 million candidates for
#: these and found neither, and wrote down that *"at least one byte beyond the clock is still
#: unaccounted for"*. That was exactly right and the byte was the **high half of the
#: general-purpose flag** — the JDK sets bit 11 (`EFS`) on every name because its coder is
#: UTF-8, and a container built with `0x008` has the archive's right length and the wrong
#: digest, which is the failure #517 reported. At the stamps below, a `0x008` container
#: digests to `4e0e5890` and `aa005a53` instead.
#:
#: Recovered by enumerating every two-second slot of 2026 — 16,070,400 candidates per
#: specimen — writing the four bytes into the local header and the central record of an
#: archive this port built, and hashing. **Exactly one hit per specimen in the whole year**,
#: and the two land on the same day **15 minutes 22 seconds apart**, which is the shape of one
#: sweep run and is what makes them a reading rather than a 4-byte collision: a lone match has
#: a 0.37% chance of being chance, and two of them agreeing on a date does not.
#:
#: The dates also correct a figure in `save-as-writers.md` §4: `command-effects.tsv` is cited
#: there as committed on 2026-07-28, and the `ZIP...` cell was written on **2026-08-20**, so
#: #517's 75-day window very likely never contained it.
RECOVERED_STAMPS = {
    "a": (0x5D14572C, (2026, 8, 20, 10, 57, 24)),
    "b": (0x5D145997, (2026, 8, 20, 11, 12, 46)),
}


@pytest.mark.parametrize("which", ["a", "b"])
def test_the_committed_digest_is_this_ports_archive_with_fijis_clock_in_it(which, tmp_path):
    """**The whole `files=` term, digest included — which nothing in this family has had.**

    `cell-reproducibility.tsv:74` records ij1 *disagreeing with its own committed value* on a
    re-drive and `sampled-cells.tsv:6` calls the cell `a coin`, prescribing *"assert the
    `ZipOutputStream` write and its entry name, not `files`"*. Both readings are correct about
    a **re-drive** and both are superseded as a prescription: a coin whose bias is four bytes
    at two named offsets is not a coin once you know the four bytes.

    So this test grades the cell exactly. It takes the payload the driven row wrote — which
    the test above asserted is `Save`'s output and therefore Fiji's — rebuilds the archive
    through `ZipOutputStream` with the entry stamped at the moment Fiji wrote it, and asks for
    the committed length **and** the committed digest. Every byte of
    `command-effects.tsv:74`'s `o.tif.zip` term is on the hook: a different flag, a different
    version word, a missing data descriptor, a different deflate level or one byte of a
    different payload all break the digest.
    """
    stamp, parts = RECOVERED_STAMPS[which]
    directory = tmp_path / which
    directory.mkdir()
    cs.precondition(which, directory)
    threading.current_thread().name = f"Run$_test_zip_digest_{which}"
    macro.set_options(f"save=[{directory}/o.tif]")
    try:
        executer.run("ZIP...")
    finally:
        macro.set_options(None)
    with zipfile.ZipFile(directory / "o.tif.zip") as zf:
        payload = zf.read("o.tif")

    buf = io.BytesIO()
    stream = zos.ZipOutputStream(buf)
    entry = zos.ZipEntry("o.tif")
    entry.xdostime = stamp
    stream.put_next_entry(entry)
    stream.write(payload)
    stream.finish()
    rebuilt = buf.getvalue()

    fiji = dict(part.split(":", 1)
                for part in dict(cs.cell_keys(ROW["after_" + which]))["files"].split(";"))
    assert f"{len(rebuilt)}:{hashlib.sha256(rebuilt).hexdigest()[:8]}" == fiji["o.tif.zip"]
    assert zos.dos_time_parts(stamp) == parts
    assert zos.java_to_dos_time(time.mktime(parts + (0, 0, -1)) * 1000.0) == stamp


def test_this_port_puts_the_clock_where_ij1_puts_it_and_nowhere_else():
    """The determinism measurement, asked of this side.

    ij1's six `diff` cells say an archive of the same image moves at the DOS stamp and
    nowhere else. The same claim about *this* port would need two writes 2.1 s apart, which
    is a sleep in a test for a fact a stamped entry states without one: two archives of
    identical content whose entries carry two different times differ at exactly the offsets
    `zip_clock_offsets` names — all eight of them here, because these two times were chosen a
    year apart rather than two seconds.
    """
    content = b"II*\x00" + bytes(range(256)) * 40

    def archive(when):
        buf = io.BytesIO()
        stream = zos.ZipOutputStream(buf)
        entry = zos.ZipEntry("o.tif")
        entry.set_time(time.mktime(when + (0, 0, -1)) * 1000.0)
        stream.put_next_entry(entry)
        stream.write(content)
        stream.finish()
        return buf.getvalue()

    one = archive((2026, 10, 9, 17, 39, 58))
    two = archive((2025, 3, 1, 4, 5, 6))
    assert len(one) == len(two)
    moved = {i for i in range(len(one)) if one[i] != two[i]}
    assert moved == survey.zip_clock_offsets(one)
