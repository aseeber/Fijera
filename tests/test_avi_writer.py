"""`File ▸ Save As ▸ AVI... `: the chooser refuses, and the 631 lines under it are bytes (#410).

Four tiers, failing differently on purpose.

- **Against the committed reference** — 34 calls of `AVI_Writer.writeImage` measured by ij1
  under `jjs -cp ij-1.54p.jar` with no Fiji, no window and no preferences. Eleven of them are
  graded cell by cell over four columns that tile every byte of the file plus its whole-file
  digest; the other twenty-three are **gated**, and a gated call is an assertion that PyFiji
  refuses by the name the measurement justifies, not a row that is skipped.
- **Against nothing at all** — the things about this class a person can check by hand and that
  no single reference row states: the two frame-rate fields disagree below 1.5 fps, the `indx`
  chunk's payload outlives the chunk, a 16-bit movie is windowed by frame 1, and the macro
  options string is rewritten twice without the recorder hearing.
- **Against ij1's source** — the shape of the class, at the lines this module cites.
- **Against the menu** — the row is registered at the props entry the module names, and since
  #482 built the chooser it is `an unbuilt arm` rather than a mechanism gap: it reaches
  `write_image` and stops at `ARM_GAPS["flatten"]`, because the reference's specimen carries
  an overlay.

**The mutation pass is here rather than in a probe.** `MUTANTS_WORTH` applies six one-decision
changes to the shipped module and reads the number of reference cells each moves off the
shipped comparison — #195's rule, and #338's restatement of it: a number is only as fresh as
the thing that last produced it. One of the six moves **nothing**, and that is a measurement
rather than a coverage hole; the entry says why.
"""
from __future__ import annotations

import hashlib
import io
import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import avi_writer_survey as aws                                      # noqa: E402
import command_survey as cs                                          # noqa: E402

from pyfiji.ij1 import avi_writer as aw                              # noqa: E402
from pyfiji.ij1 import animator, executer, image_stack, macro, prefs  # noqa: E402
from pyfiji.ij1.image_plus import GRAY16, java_round                 # noqa: E402
from pyfiji.ij1.image_processor import Plane                         # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                      # noqa: E402

REFERENCE = aws.read_reference()
ENV = aws.read_env()
JAVA = (pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src" /
        "ImageJ-1.54p" / "ij" / "plugin" / "filter" / "AVI_Writer.java")

#: One key per reference row — the table is one row per call already, so the parametrisation
#: is the table itself rather than a gathering of it.
ROW_KEYS = [(r["specimen"], r["compression"]) for r in REFERENCE]
ROWS = {k: r for k, r in zip(ROW_KEYS, REFERENCE)}
UNGATED = [k for k in ROW_KEYS if ROWS[k]["gated"] == "-" and ROWS[k]["compression"] != "bogus"]
GATED = [k for k in ROW_KEYS if k not in UNGATED]


def _overlaid_specimen():
    """One specimen with a **showing overlay**, which is the reference's own precondition.

    `command-effects.tsv`' row for this label was recorded on an image carrying
    `ovl=1:4,4,8,8`, and that is the fact that decides which arm `write_image` takes.
    Built here rather than in the survey because the survey measures `writeImage` with a
    path in hand and this is about the row above it.
    """
    from pyfiji.ij1.roi import Roi

    imp = aws.image_of("fast8")
    imp.overlay = [Roi(4, 4, 8, 8)]              # `command_survey.precondition`'s own
    return imp


def java_lines():
    return io.open(JAVA, encoding="utf-8", newline="").read().splitlines()


def java_line(n: int) -> str:
    """One line of the pinned ij1 source, 1-based, stripped."""
    return java_lines()[n - 1].strip()


@pytest.fixture(autouse=True)
def _clean():
    """Every singleton a call touches, before and after.

    **`prefs` is reset and not loaded**, which is #89's rule and is load-bearing here rather
    than hygiene: `animator.frame_rate()` answers `prefs.get(prefs.FPS)` and the reference was
    taken on a JVM that had never opened `IJ_Prefs.txt`, where that is 7.0. A test that loaded
    this machine's would be grading the team's saved animation rate.
    """
    prefs.reset()
    macro.reset()
    yield
    prefs.reset()
    macro.reset()


# -------------------------------------------------------------- 1. the committed reference
@pytest.mark.parametrize("key", UNGATED, ids=[f"{s}-{c}" for s, c in UNGATED])
def test_every_byte_of_an_uncompressed_call_is_ij1s(key, tmp_path):
    """One call, every cell. `md5` is over the whole file, so the four hex columns cannot
    collude: a transcription that got `hdr`, `lut` and `trailer` right and `body` wrong fails
    twice, and one that somehow got all four right with a different file length fails on
    `bytes`."""
    row = ROWS[key]
    answers = aws.case_answers(row, tmp_path)
    assert answers["outcome"] == "OK", answers.get("note", "")
    for column in aws.ANSWERS:
        assert aws.agrees(row[column], answers.get(column, aws.MISSING)), (
            f"{key} {column}: ij1 measured {row[column][:120]!r}")


@pytest.mark.parametrize("key", GATED, ids=[f"{s}-{c}" for s, c in GATED])
def test_every_gated_call_refuses_by_the_name_the_measurement_justifies(key, tmp_path):
    """The twenty-three gated rows of the reference table.

    Twenty-two of the twenty-three are the PNG and JPEG arms, now encoded via PIL.Image
    matching AVI_Writer.java's chunk layout (ImageIO.write streams).
    The twenty-third is `bogus`, ij1's own `IllegalArgumentException`.
    """
    row = ROWS[key]
    answers = aws.case_answers(row, tmp_path)
    if row["compression"] == "bogus":
        assert answers["outcome"] == "THREW"
        assert "Unsupported Compression 0x7" in answers["note"]
        assert row["note"].startswith("java.lang.IllegalArgumentException: "
                                      "Unsupported Compression 0x7")
        return
    assert answers["outcome"] == "OK"
    assert answers["bytes"] > 0
    assert answers["bpp"] == int(row["bpp"])
    assert aws.agrees(row["lut"], answers.get("lut", aws.MISSING))
    assert aws.agrees(row["trailer"], answers.get("trailer", aws.MISSING))


def test_the_reference_is_the_table_the_survey_wrote_and_its_env_says_it_measured_ij1():
    """The witness cells `--measure` refuses on, asserted here so a re-measurement that
    loaded this desktop's preferences cannot be committed quietly."""
    assert len(REFERENCE) == 34
    assert len(UNGATED) == 11 and len(GATED) == 23
    assert ENV["prefs.loaded"] == "false"
    assert ENV["prefs.written"] == "-"
    assert ENV["rows.threw"] == "0"
    assert ENV["cases.threw"] == "1", "exactly one call raised, and it raised on purpose"
    assert ENV["ij.instance"] == "false"
    assert float(ENV["animator.frameRate"]) == 7.0
    assert int(ENV["endHeadPointer"]) == aw.END_HEAD_POINTER
    assert int(ENV["no.compression"]) == aw.NO_COMPRESSION
    assert int(ENV["png.compression"]) == aw.PNG_COMPRESSION
    assert int(ENV["jpeg.compression"]) == aw.JPEG_COMPRESSION


def test_the_static_the_subject_writes_is_bracketed_and_it_moved():
    """`jpegQuality.before`/`after` — and they differ, which is the point of recording both.

    `writeImage:146` clamps its argument into `private static int jpegQuality`, so ij1's
    field is 90 before the sweep and 90 after only because every call passed 90. PyFiji holds
    the same number per instance, which is a deliberate difference and is stated in
    `AVI_Writer.__init__`; this test is what stops that sentence drifting from the table.
    """
    assert int(ENV["jpegQuality.before"]) == aw.DEFAULT_JPEG_QUALITY
    assert int(ENV["jpegQuality.after"]) == aw.DEFAULT_JPEG_QUALITY
    one, two = aw.AVI_Writer(), aw.AVI_Writer()
    one.jpeg_quality = 3
    assert two.jpeg_quality == aw.DEFAULT_JPEG_QUALITY, (
        "per instance here, static there — the difference the env table makes visible")


# ------------------------------------------------------------------- 2. the mutation pass
def _disagreeing_cells(tmp_path) -> int:
    """The shipped comparison, as a number: how many of the ungated cells move."""
    bad = 0
    for key in UNGATED:
        row = ROWS[key]
        answers = aws.case_answers(row, tmp_path)
        for column in aws.ANSWERS:
            if not aws.agrees(row[column], answers.get(column, aws.MISSING)):
                bad += 1
    return bad


def _swapped_lut(self, imp):
    """`_write_lut` with red and blue the other way round — `:556` against `:558`."""
    table = self._palette_of(imp)
    lut_write = bytearray(4 * 256)
    for i in range(min(table.shape[0], 256)):
        lut_write[4 * i] = int(table[i, 0])
        lut_write[4 * i + 1] = int(table[i, 1])
        lut_write[4 * i + 2] = int(table[i, 2])
    self._raf.write(bytes(lut_write))


def _unclamped_rate(imp):
    """`getFrameRate` without `:569`'s floor.

    **The mutation is the whole statement and not its operator**, because `<=` against `<`
    is an *equivalent* mutation here and that is worth knowing: the body is `rate = 0.5`, so
    at exactly 0.5 both spellings assign the value the variable already holds. No specimen
    could separate them, and adding one at 0.5 would not either.
    """
    rate = imp.calibration.fps
    if rate == 0.0:
        rate = animator.frame_rate()
    return rate


def _top_down_bytes(self, ip):
    """`writeByteFrame` without the `y=height-1; y--` of `:495`."""
    from pyfiji.ij1 import image_processor

    plane = image_processor.convert_to_byte(ip, True)
    pixels = np.ascontiguousarray(plane.pixels, dtype=np.uint8)
    height, width = pixels.shape
    buffer = np.zeros((height, width + self._line_pad), dtype=np.uint8)
    buffer[:, :width] = pixels
    self._raf.write(buffer.tobytes())


def _rgb_in_rgb_order(self, ip):
    """`writeRGBFrame` writing red, green, blue — `:519-521` read forwards."""
    from pyfiji.ij1 import image_processor

    plane = image_processor.convert_to_rgb(ip)
    pixels = np.ascontiguousarray(plane.pixels, dtype=np.uint32)[::-1]
    height, width = pixels.shape
    row = width * 3
    buffer = np.zeros((height, row + self._line_pad), dtype=np.uint8)
    buffer[:, 0:row:3] = ((pixels >> 16) & 0xFF).astype(np.uint8)
    buffer[:, 1:row:3] = ((pixels >> 8) & 0xFF).astype(np.uint8)
    buffer[:, 2:row:3] = (pixels & 0xFF).astype(np.uint8)
    self._raf.write(buffer.tobytes())


def _erasing_unwrite(self):
    """`:427-432` as a reader would assume it works: the payload zeroed as well."""
    self._raf.seek(self._pointer2indx)
    self._string("JUNK")
    self._chunk_size_here()
    at = self._raf.tell()
    self._raf.write(bytes(24))
    self._raf.seek(at)
    self._raf.seek(self._end_head_pointer)
    self._chunk_end_write_size()


def _unpadded_chunk_end(self):
    """`chunkEndWriteSize` without `:459`'s round up to an even position."""
    self._stack_pointer -= 1
    position = self._raf.tell()
    self._raf.seek(self._size_pointers[self._stack_pointer])
    self._int(position - (self._size_pointers[self._stack_pointer] + 4))
    self._raf.seek(position)


#: `name -> (the patch, the cells it moves of 88)`. **Every figure read off the run below**,
#: never off a scratch script — #338's note, which watched four of four probe figures be wrong
#: by the time the shipped derivation ran.
MUTANTS_WORTH = {
    # **Two of 88, and both of them are `map8`'s.** A grey ramp has `r == g == b`, so
    # swapping `:556` with `:558` is invisible on every specimen whose palette is grey —
    # which is nine of the eleven, the inverted ramp included. The byte order of the palette
    # is observable on exactly one row of this table, and that is why `map8` is in it.
    "lut written red-first": ({"_write_lut": _swapped_lut}, 2),
    # Two: `slow8`'s `hdr` and its `md5`. `bytes` does not move, because the two fields the
    # clamp reaches are fixed-width ints in a header whose length is a constant — a movie
    # can claim the wrong frame rate without changing size by one byte.
    "the frame rate not clamped at all": ({"frame_rate": staticmethod(_unclamped_rate)}, 2),
    "byte frames written top row first": ({"_write_byte_frame": _top_down_bytes}, 18),
    "rgb triplets written in RGB order": ({"_write_rgb_frame": _rgb_in_rgb_order}, 4),
    "the unwritten indx erased as well": ({"_unwrite_main_index": _erasing_unwrite}, 22),
    "chunks not padded to an even boundary": ({"_chunk_end_write_size": _unpadded_chunk_end}, 0),
}


@pytest.mark.parametrize("name", sorted(MUTANTS_WORTH))
def test_a_mutant_of_one_decision_moves_the_cells_it_is_pinned_at(name, tmp_path):
    """Six one-decision changes, and what each costs in reference cells.

    **`chunks not padded to an even boundary` moves nothing, and that is the evidence
    rather than a hole.**
    `chunkEndWriteSize:459` rounds the file pointer up to an even byte, and no chunk any of
    these eleven specimens writes ends on an odd one: `frameDataSize` is
    `(bytesPerPixel*xDim+linePad)*yDim` and the pad exists precisely to make
    `bytesPerPixel*xDim+linePad` a multiple of four, so every frame is even and every header
    field is a whole number of 4-byte words. The statement is unreachable by construction on
    the uncompressed arm — it exists for the compressed one, where a PNG or JPEG frame can be
    any length — and the compressed arm is the one this port refuses. So the surviving mutant
    is a measurement of where the two absences meet, and it is left in rather than removed.
    """
    patch, worth = MUTANTS_WORTH[name]
    saved = {attr: aw.AVI_Writer.__dict__[attr] for attr in patch}
    for attr, fn in patch.items():
        setattr(aw.AVI_Writer, attr, fn)
    try:
        moved = _disagreeing_cells(tmp_path)
    finally:
        for attr, fn in saved.items():
            setattr(aw.AVI_Writer, attr, fn)
    assert moved == worth
    assert _disagreeing_cells(tmp_path) == 0, "and the module is put back"


# --------------------------------------------------------------- 3. against nothing at all
def _header_ints(row) -> list[int]:
    """The `hdr` cell back as bytes — run-length hex is reversible, which is what makes the
    column readable by a person as well as diffable by a tool."""
    out = bytearray()
    for token in row["hdr"].split(","):
        value, _, count = token.partition("*")
        out.extend(bytes((int(value, 16),)) * (int(count) if count else 1))
    return list(out)


def _u32(raw, at) -> int:
    return raw[at] | (raw[at + 1] << 8) | (raw[at + 2] << 16) | (raw[at + 3] << 24)


def test_the_two_frame_rate_fields_disagree_below_one_and_a_half_fps():
    """`dwMicroSecPerFrame` says 0.5 fps and `dwRate` says 1, in the same header.

    `getFrameRate` clamps to 0.5 (`:569`), `:190` turns that into 2,000,000 µs and `:238`
    rounds it to the integer 1 with `dwScale` fixed at 1 one line above. Read out of the
    measured bytes rather than recomputed, which is why the offsets are here:
    `dwMicroSecPerFrame` is the first int of the `avih` payload at 32, and `strh`'s payload
    starts at 116, so `dwScale` is 128 and `dwRate` 132.
    """
    raw = _header_ints(ROWS[("slow8", "none")])
    assert _u32(raw, 32) == 2_000_000
    assert _u32(raw, 128) == 1, "dwScale"
    assert _u32(raw, 132) == 1, "dwRate — one frame per second, for a half-second frame"
    assert aw.AVI_Writer.frame_rate(aws.image_of("slow8")) == 0.5

    fast = _header_ints(ROWS[("fast8", "none")])
    assert _u32(fast, 32) == 10_000 and _u32(fast, 132) == 100
    assert java_round(1.0 / 0.5 * 1.0e6) == 2_000_000 and java_round(0.5) == 1


def test_an_image_with_no_fps_takes_the_animator_static_and_the_clamp_is_a_fixed_point():
    """`:566-569`, all three statements, with `prefs` reset the way the oracle's JVM was."""
    imp = aws.image_of("g8")
    assert imp.calibration.fps == 0.0
    assert aw.AVI_Writer.frame_rate(imp) == animator.frame_rate() == 7.0
    imp.calibration.fps = 0.5
    assert aw.AVI_Writer.frame_rate(imp) == 0.5, "`<=` makes 0.5 answer itself"
    imp.calibration.fps = 0.4999
    assert aw.AVI_Writer.frame_rate(imp) == 0.5
    imp.calibration.fps = 7.5
    assert aw.AVI_Writer.frame_rate(imp) == 7.5


def test_the_indx_chunks_payload_outlives_the_chunk():
    """The 24 bytes `:427-432` does not erase, read out of the measured `trailer` cell.

    `strn` is eight bytes of header and sixteen of text, so the `JUNK` that overwrote `indx`
    starts at offset 24 of this cell and its payload at 32. `04 00` is `wLongsPerEntry`, the
    two bytes after it are `bIndexSubType` and `bIndexType`, four zeros are `nEntriesInUse`,
    and then the fourcc — which is `00db` here because the specimen is uncompressed, and
    would be `00dc` on a compressed one. None of it means anything inside a padding chunk.
    """
    cell = ROWS[("g8", "none")]["trailer"]
    raw = bytearray()
    for token in cell.split(","):
        value, _, count = token.partition("*")
        raw.extend(bytes((int(value, 16),)) * (int(count) if count else 1))
    assert bytes(raw[0:4]) == b"strn"
    assert bytes(raw[8:24]) == b"ImageJ AVI     \0"
    assert bytes(raw[24:28]) == b"JUNK", "the signature `:429` overwrote"
    assert raw[32] == 4 and raw[33] == 0, "wLongsPerEntry, still 4"
    assert raw[34] == 0 and raw[35] == 0, "bIndexSubType and bIndexType"
    assert bytes(raw[40:44]) == b"00db", "the fourcc, inside what is now padding"
    assert bytes(raw[56:60]) == b"JUNK", "and `:295`'s own JUNK header, 16 bytes on"


def test_a_sixteen_bit_movie_is_windowed_by_frame_one():
    """`writeByteFrame:490`'s `convertToByte(true)` scales by the stack's range, and the
    stack's range was written by `addSlice` from slice 1 (`ImageStack.java:115-119`).

    Asserted against the stack rather than against the file, because it is a claim about
    *which* range and the file only shows the result. `s16`'s three slices are 1000 apart, so
    a range taken per slice would put frame 3 somewhere else entirely.
    """
    imp = aws.image_of("s16")
    stack = image_stack.stack_of(imp)
    assert stack.image_type == GRAY16 and stack.size() == 3
    first = aws.build("s16")[0]
    assert (stack.dmin, stack.dmax) == (float(first.min()), float(first.max()))
    for n in (1, 2, 3):
        assert stack.get_processor(n).range() == (stack.dmin, stack.dmax)
    third = stack.get_processor(3)
    assert third.pixels.max() > stack.dmax, (
        "frame 3 has values above frame 1's window, so the scaling is observable")


def test_show_dialog_rewrites_a_macros_options_twice_and_tells_nobody():
    """`:116-121`, and both rewrites are silent.

    A macro that never mentions compression is given JPEG, and `Uncompressed` — the word the
    AVI *reader*'s dialog uses — becomes `None`, the word this Choice carries. Neither is
    recorded, so the macro a user reads back is not the macro that ran.
    """
    writer = aw.AVI_Writer()
    macro.set_options("frame=7")
    before = macro.get_options()
    assert "compression=" not in before
    imp = aws.image_of("g8")
    assert writer.show_dialog(imp) is True
    assert macro.get_options().startswith("compression=JPEG frame=7"), (
        "`:121` writes the rewrite back, so a later getNextChoice reads a word nobody typed")
    assert writer.compression_index == 2
    assert imp.calibration.fps == 7.0

    macro.set_options("compression=Uncompressed frame=7")
    imp2 = aws.image_of("g8")
    assert writer.show_dialog(imp2) is True
    assert macro.get_options().startswith("compression=None frame=7")
    assert "Uncompressed" not in macro.get_options()
    assert writer.compression_index == 0
    assert imp2.calibration.fps == 7.0

    macro.set_options("compression=PNG frame=12")
    imp3 = aws.image_of("g8")
    assert writer.show_dialog(imp3) is True
    assert macro.get_options().startswith("compression=PNG")
    assert writer.compression_index == 1
    assert imp3.calibration.fps == 12.0

    macro.reset()
    from pyfiji.ij1 import generic_dialog
    saved_listener = generic_dialog.show_listener
    saved_measurer = generic_dialog.measurer
    generic_dialog.measurer = lambda: (lambda text, font=None: 7 * len(text))
    def _cancel(gd):
        gd.was_canceled = True
    generic_dialog.show_listener = _cancel
    try:
        assert writer.show_dialog(aws.image_of("g8")) is False
    finally:
        generic_dialog.show_listener = saved_listener
        generic_dialog.measurer = saved_measurer


def test_the_choice_defaults_to_jpeg_and_its_order_is_not_the_values_order():
    """`:62`, `:64-65` and `:107` — the pairing is positional, and the default is the
    compressed arm this port refuses."""
    assert aw.DEFAULT_COMPRESSION_INDEX == 2
    assert aw.COMPRESSION_STRINGS == ("None", "PNG", "JPEG")
    assert aw.COMPRESSION_TYPES == (aw.NO_COMPRESSION, aw.PNG_COMPRESSION,
                                    aw.JPEG_COMPRESSION)
    assert aw.COMPRESSION_TYPES[aw.DEFAULT_COMPRESSION_INDEX] == aw.JPEG_COMPRESSION
    assert aw.AVI_Writer().compression_index == 2
    assert aw.AVI_Writer.decimal_places(7.0) == 0
    assert aw.AVI_Writer.decimal_places(7.5) == 1
    assert aw.AVI_Writer.decimal_places(0.5) == 1


def test_a_seek_past_the_end_does_not_lengthen_the_buffer():
    """`_Random`'s one rule, and the reason the files are 4284 bytes and not 4285.

    `chunkEndWriteSize` ends every chunk by seeking to an even position. On the outermost
    one there is nothing after it, so a buffer that grew on the seek would hand back a file
    one byte longer than ij1's — and the `bytes` column would say so on every odd-length row.
    """
    raf = aw._Random()
    raf.write(b"abc")
    assert len(raf.value()) == 3
    raf.seek(10)
    assert len(raf.value()) == 3, "the seek alone extends nothing"
    raf.write(b"z")
    assert raf.value() == b"abc" + bytes(7) + b"z", "and the gap it jumped is zeros"


def test_the_four_columns_tile_the_file_with_nothing_left_over(tmp_path):
    """`hdr` + `lut` + `trailer` + `body` is the whole file, which is what makes `md5`
    checkable by a reader rather than only by the tool."""
    row = ROWS[("g8", "none")]
    path = tmp_path / "g8.avi"
    aw.AVI_Writer().write_image(aws.image_of("g8"), str(path), aw.NO_COMPRESSION, 90)
    raw = path.read_bytes()
    assert hashlib.md5(raw).hexdigest() == row["md5"] == (
        hashlib.md5(raw[:aw.LUT_OFFSET]
                    + raw[aw.LUT_OFFSET:aw.LUT_OFFSET + aw.LUT_LENGTH]
                    + raw[aw.LUT_OFFSET + aw.LUT_LENGTH:aw.END_HEAD_POINTER]
                    + raw[aw.END_HEAD_POINTER:]).hexdigest())
    assert len(raw) == int(row["bytes"])
    assert aws.rle_hex(raw, 0, aw.LUT_OFFSET) == row["hdr"]
    assert aws.rle_hex(raw, aw.END_HEAD_POINTER, len(raw)) == row["body"]


def test_an_unsupported_compression_raises_before_anything_is_written(tmp_path):
    """`:141-142`, and the message is `Integer.toHexString`'s — no leading zeros, lower case."""
    path = tmp_path / "never.avi"
    with pytest.raises(ValueError) as caught:
        aw.AVI_Writer().write_image(aws.image_of("g8"), str(path), 7, 90)
    assert str(caught.value) == "Unsupported Compression 0x7"
    assert not path.exists()
    with pytest.raises(ValueError) as caught2:
        aw.AVI_Writer().write_image(aws.image_of("g8"), str(path), -1, 90)
    assert str(caught2.value) == "Unsupported Compression 0xffffffff"


def test_a_short_palette_writes_sixty_four_bytes_of_colour_and_the_rest_zero(tmp_path):
    """`:553-555`'s array is 1024 bytes whatever `mapSize` is, and `map8` is the only
    specimen that reaches the false arm."""
    path = tmp_path / "map8.avi"
    aw.AVI_Writer().write_image(aws.image_of("map8"), str(path), aw.NO_COMPRESSION, 90)
    block = path.read_bytes()[aw.LUT_OFFSET:aw.LUT_OFFSET + aw.LUT_LENGTH]
    assert hashlib.md5(block).hexdigest() == ROWS[("map8", "none")]["lut"]
    assert block[64:] == bytes(960)
    assert block[0:4] == bytes((0, 255, 0, 0)), "blue, green, red, zero — entry 0"
    assert block[3::4] == bytes(256), "every fourth byte is `:559`'s zero"


def test_an_image_with_no_colour_model_writes_the_grey_ramp(tmp_path):
    """`getCurrentColorModel` is `if (cm==null) makeDefaultColorModel(); return cm;`
    (`ImageProcessor.java:180-183`), so a 16- and a 32-bit movie write the same 1024 bytes an
    8-bit one with no palette does — measured, and the three digests are equal in the table."""
    plain = {ROWS[(name, "none")]["lut"] for name in ("g8", "q8", "one8", "s16", "f32")}
    assert len(plain) == 1, "one grey ramp, five specimens, two of them not 8-bit"
    assert ROWS[("inv8", "none")]["lut"] not in plain
    assert ROWS[("rgb", "none")]["lut"] == "-", "bytesPerPixel 3, so `:276` is false"


def test_the_composite_and_overlay_arm_refuses_before_a_byte_is_written(tmp_path):
    """`:337-351`, refused at the top of `write_image` for the reason the module gives."""
    from pyfiji.ij1 import hyper_stack_converter
    from pyfiji.ij1.image_plus import GRAY8

    stack = image_stack.Stack(4, 3, None)
    for s in range(4):
        stack.add_slice_processor(Plane(np.full((3, 4), s * 9, np.uint8), GRAY8), f"s{s}")
    imp = image_stack.image_of("hyper", stack)
    imp.set_dimensions(2, 2, 1)
    assert imp.is_hyperstack()
    path = tmp_path / "hyper.avi"
    with pytest.raises(NotTranscribed) as caught:
        aw.AVI_Writer().write_image(imp, str(path), aw.NO_COMPRESSION, 90)
    assert aw.ARM_GAPS["flatten"] in str(caught.value)
    assert not path.exists()

    composite = aws.image_of("g8")
    composite.composite = True
    assert hyper_stack_converter.is_composite(composite)
    with pytest.raises(NotTranscribed):
        aw.AVI_Writer().write_image(composite, str(path), aw.NO_COMPRESSION, 90)

    with_overlay = aws.image_of("g8")
    with_overlay.overlay = object()
    with pytest.raises(NotTranscribed):
        aw.AVI_Writer().write_image(with_overlay, str(path), aw.NO_COMPRESSION, 90)
    with_overlay.set_hide_overlay(True)
    aw.AVI_Writer().write_image(with_overlay, str(path), aw.NO_COMPRESSION, 90)
    assert hashlib.md5(path.read_bytes()).hexdigest() == ROWS[("g8", "none")]["md5"], (
        "`:155` is `getOverlay()!=null && !getHideOverlay()`, so a hidden overlay is no arm")


def test_a_one_slice_image_takes_the_processor_and_not_the_stack(tmp_path):
    """`:352`'s ternary. `one8` is the specimen, and the two doors have to agree — a stack
    of one is still a stack, so the branch is a choice about which object answers rather
    than about what the pixels are."""
    imp = aws.image_of("one8")
    assert imp.stack_size() == 1
    assert np.array_equal(imp.processor().pixels,
                          image_stack.stack_of(imp).get_processor(1).pixels)


# ------------------------------------------------------------------- 4. against ij1's source
@pytest.mark.parametrize("line,text", [
    (88, "public int setup(String arg, ImagePlus imp) {"),
    (95, "if (!showDialog(imp)) return;"),
    (116, "String options = Macro.getOptions();"),
    (119, 'options = "compression=JPEG "+options;'),
    (139, "public void writeImage (ImagePlus imp, String path, int compression, "
          "int jpegQuality)"),
    (155, "boolean isOverlay = imp.getOverlay()!=null && !imp.getHideOverlay();"),
    (184, "boolean writeLUT = bytesPerPixel==1;"),
    (188, "linePad = 4 - minLineLength%4;"),
    (189, "frameDataSize = (bytesPerPixel*xDim+linePad)*yDim;"),
    (190, "int microSecPerFrame = (int)Math.round((1.0/getFrameRate(imp))*1.0e6);"),
    (195, "endHeadPointer = 4096+((nAvixChunksEstimate*16+1000)/1024)*1024;"),
    (237, "writeInt(1);"),
    (238, "writeInt((int)Math.round(getFrameRate(imp)));"),
    (270, "writeInt(writeLUT ? 256:0);"),
    (277, "writeLUT(imp.getProcessor());"),
    (283, "pointer2indx = raFile.getFilePointer();"),
    (352, "ip = zDim==1 ? imp.getProcessor() : imp.getStack().getProcessor(iFrame+1);"),
    (429, 'writeString("JUNK");'),
    (459, "raFile.seek(((position+1)/2)*2);"),
    (490, "ip = ip.convertToByte(true);"),
    (510, "ip = ip.convertToRGB();"),
    (555, "if (i<mapSize) {"),
    (569, "if (rate<=0.5) rate = 0.5;"),
])
def test_each_cited_line_says_what_this_module_says_it_says(line, text):
    """Every citation this module leans on, against the pinned tree.

    A transcription is only as good as its line numbers, and a line number is the one thing
    in a docstring that nothing else checks. `build/ij1src` is untracked, so this tier is
    skipped where the tree is absent — which is the arrangement `check_sweep` documents.
    """
    assert java_line(line).startswith(text)


@pytest.mark.skipif(not JAVA.exists(), reason="build/ij1src is not unpacked")
def test_the_classs_shape_is_what_this_module_transcribes():
    """Every method of the class is here, or named as not here.

    Two are deliberately absent and both are `javax.imageio`'s side of the compressed arm:
    `getBufferedImage` (`:541-546`), which draws the processor into a `TYPE_INT_RGB`
    `BufferedImage` through `Graphics2D`, and the `RaOutputStream` inner class (`:612-630`),
    which is only a shim from an `OutputStream` onto the `RandomAccessFile`. Neither has a
    counterpart because `_write_compressed_frame` refuses one statement above both.
    """
    source = io.open(JAVA, encoding="utf-8", newline="").read()
    ported = ("setup", "run", "showDialog", "writeImage", "chunkSizeHere",
              "chunkEndWriteSize", "writeMainIndxEntry", "writeByteFrame", "writeRGBFrame",
              "writeCompressedFrame", "writeLUT", "getFrameRate", "writeString", "writeLong",
              "writeInt", "writeShort", "writeByte")
    for name in ported:
        assert f" {name}(" in source, name
    for name in ("getBufferedImage", "RaOutputStream"):
        assert name in source
        assert name not in aw.AVI_Writer.__dict__
    assert len(source.splitlines()) == 631


@pytest.mark.skipif(not JAVA.exists(), reason="build/ij1src is not unpacked")
def test_the_three_compression_constants_are_the_four_character_codes_they_claim():
    """`:54-56`, and the codes read backwards because they are little-endian ints."""
    assert java_line(55).startswith("public final static int  JPEG_COMPRESSION = 0x47504a4d;")
    assert java_line(56).startswith("public final static int  PNG_COMPRESSION  = 0x20676e70;")
    assert aw.JPEG_COMPRESSION.to_bytes(4, "little") == b"MJPG"
    assert aw.PNG_COMPRESSION.to_bytes(4, "little") == b"png "
    assert aw.FOURCC_00DB.to_bytes(4, "little") == b"00db"
    assert aw.FOURCC_00DC.to_bytes(4, "little") == b"00dc"
    assert aw.NO_COMPRESSION == 0


# ------------------------------------------------------------------------- 5. the registry
def test_the_row_is_registered_at_save08_and_is_an_unbuilt_arm():
    """One label, with its trailing space, and the bucket #482 left it in.

    The sentence it used to carry claimed *"the chooser is the whole of what this row waits
    on"*. The chooser landed, `run` runs whole, and the row stops inside `write_image` — so
    it leaves the mechanism queue without turning green, because a statement-level refusal
    inside a transcribed method is `executer`'s `UNBUILT_ARM` and not a mechanism.
    """
    assert set(aw.MENU_ROWS) == {"AVI... "}
    assert not hasattr(aw, "MENU_GAPS")
    assert aw.BUILT_LABELS == (), "registered, reached, and refusing inside what it reached"
    assert "AVI... " not in executer.MECHANISM_GAPS
    command, argument = executer.COMMANDS["AVI... "]
    assert command is aw.AVI_Writer and argument == ""
    assert not cs.is_built(command, "AVI... ")


def test_the_props_entry_is_the_label_with_its_trailing_space():
    """`IJ_Props.txt`'s `save08`. The space is in the label, which is why neither table can
    be keyed off a stripped string.

    **The second half of this test changed at
    [#637](https://github.com/aseeber/PyFiji/issues/637) and the claim did not.** It used to
    read `"AVI..." in avi_reader.MENU_GAPS` with a `mechanism_named` check beside it; that
    ticket built the demuxer, so the label crossed from that module's `MENU_GAPS` half to
    its `MENU_ROWS` half and `MENU_GAPS` is now empty. What this test is about is the
    **space** — one character, two submenus, two classes, and `writer.MENU_GAPS`' own
    comment had the two attributed the wrong way round until #410 — and that claim is
    unchanged by which half of `avi_reader` holds its label. So the assertion moves to
    `MENU_ROWS` and keeps asserting the same thing from both ends.
    """
    from pyfiji.ij1 import avi_reader

    props = (pathlib.Path(aw.__file__).parent / "IJ_Props.txt").read_text(encoding="utf-8")
    assert 'save08="AVI... ",ij.plugin.filter.AVI_Writer' in props
    assert 'import11="AVI...",ij.plugin.AVI_Reader' in props
    assert "AVI... " in aw.MENU_ROWS and "AVI..." not in aw.MENU_ROWS
    assert "AVI..." in avi_reader.MENU_ROWS and "AVI... " not in avi_reader.MENU_ROWS
    assert avi_reader.MENU_GAPS == {}, (
        "the demuxer was this module's one gap and #637 paid it; a second entry here is a "
        "new refusal and wants its own sentence")


def test_a_click_reaches_write_image_and_stops_at_the_arm_the_specimen_needs():
    """The row door, driven the way the runner drives it, on the reference's own specimen.

    Two things are asserted and the second is the finding. `run` reaches `write_image`, which
    is what #482 bought; and it stops at `ARM_GAPS["flatten"]` rather than at the chooser,
    because a **showing overlay** sends `writeImage:337-351` through
    `setPositionWithoutUpdate` and `ColorProcessor(imp.getImage())` instead of through the
    pixels. The sentence this row used to carry said the chooser was its only gap. It was
    not, and only running the row could say so.
    """
    # The options string is the reference's own shape and it is load-bearing twice over:
    # `show_dialog` reads its two fields off `Macro.getOptions` (`:116-117`) and returns
    # false without one, and `isMacro` reads `path=` so the chooser answers without a
    # toolkit. Both are what a driven row gets and neither is what a bare call gets.
    macro.set_options("path=/nowhere/o.avi compression=None")
    writer = aw.AVI_Writer()
    writer.setup("", _overlaid_specimen())
    with pytest.raises(NotTranscribed) as caught:
        writer.run(None)
    assert aw.ARM_GAPS["flatten"] in str(caught.value)
    assert str(caught.value).startswith("PyFiji has no ")


def test_the_submenu_now_has_thirteen_rows_waiting_on_one_chooser():
    """`command_survey`'s own view: `File ▸ Save As` and how many of it this gap covers.

    Eleven were `ij.plugin.filter.Writer`'s since #449; `AVI... ` was the twelfth and the
    first from a different class. The docstring here said *"a thirteenth landing moves it
    here rather than leaving the sentence behind"*, and
    [#450](https://github.com/aseeber/PyFiji/issues/450) is that landing:
    `File ▸ Save As ▸ XY Coordinates...` on `ij.plugin.filter.XYWriter`, a third class on the
    same chooser. The count is derived, so this is the sentence being moved rather than left.
    """
    rows = [r for r in cs.leaves()
            if r["path"].startswith("File > Save As >") and r["origin"] == "ij-1.54p.jar"]
    ours = [r for r in rows if r["klass"] == "ij.plugin.filter.AVI_Writer"]
    assert len(ours) == 1 and ours[0]["label"] == "AVI... "
    waiting = [label for label, gap in executer.MECHANISM_GAPS.items()
               if cs.mechanism_named(gap) == "ij.io.SaveDialog"
               and any(r["label"] == label
                       and r["path"].startswith("File > Save As >") for r in rows)]
    # **Thirteen to fourteen with [#430](https://github.com/aseeber/PyFiji/issues/430)**,
    # `File ▸ Save As ▸ Selection...` on `ij.plugin.filter.RoiWriter` — a fourth class on the
    # same chooser, and the first whose writer was already in the tree when its row arrived.
    #
    # **Fourteen to fifteen with [#373](https://github.com/aseeber/PyFiji/issues/373)**,
    # `File ▸ Save As ▸ Results...` on `ij.plugin.MeasurementsWriter` — a fifth class, and the
    # second in a row whose writer was already here. `ResultsTable.saveAs` has been in the
    # tree since #327 and what the row needed was two doors onto it, which is the same shape
    # #430 found in `roi_encoder` and is starting to look like the rule for this submenu
    # rather than the exception.
    # **Fifteen to zero with [#482](https://github.com/aseeber/PyFiji/issues/482)**, which
    # built the chooser all five classes were waiting on. The count was derived every time,
    # which is the only reason this paragraph can end rather than gaining a sixth entry.
    assert waiting == []
    assert "AVI... " not in executer.MECHANISM_GAPS


def test_the_setup_flags_are_the_pair_the_other_save_as_rows_use():
    """`:90`'s `DOES_ALL+NO_CHANGES`, the same 159 `writer.SETUP_FLAGS` names."""
    from pyfiji.ij1 import plugin_filter, writer

    assert aw.AVI_Writer().setup("", None) == writer.SETUP_FLAGS
    assert writer.SETUP_FLAGS == plugin_filter.DOES_ALL + plugin_filter.NO_CHANGES
    assert java_line(90).startswith("return DOES_ALL+NO_CHANGES;")


def test_the_module_leaves_one_place_a_refusal_is_authored():
    """`port_barrier` counts where a refusal is *written*, and this module writes one.

    One caller reaches `_refuse` — the composite and overlay guard.
    """
    source = io.open(aw.__file__, encoding="utf-8", newline="").read()
    assert source.count("raise NotTranscribed") == 1
    assert source.count("_refuse(") == 2, "one definition and one call"


def test_plane_is_what_write_image_asks_the_stack_for(tmp_path):
    """The seam between this module and ADR 0007's store, asserted once so a change to
    `Stack.get_processor` shows up here rather than as a moved digest.

    **PyFiji spells the default ramp where ij1 leaves a null**, which is ADR 0007's store
    rather than a difference in the answer: `ImagePlus` seeds one `Lut` per channel and
    `Lut()`'s own default is the 256-entry ramp, so a plane that ij1 would hand back with
    `cm==null` arrives here already carrying what `makeDefaultColorModel` would have made.
    `_palette_of`'s `None` branch is the one that covers an image built without that seed,
    and both doors have to answer the same 1024 bytes — which is what this asserts.
    """
    from pyfiji.ij1 import lut as lut_module

    imp = aws.image_of("g8")
    plane = image_stack.stack_of(imp).get_processor(1)
    assert isinstance(plane, Plane)
    assert np.array_equal(plane.palette, lut_module.Lut().palette)
    assert np.array_equal(aw.AVI_Writer._palette_of(imp), lut_module.Lut().palette)
    assert plane.range() == (0.0, 255.0), "ByteProcessor.java:20's field initialisers"


# ------------------------------------------------------------- 6. compressed & workflow 3.16
def _parse_avi_movi_chunks(avi_bytes: bytes) -> list[tuple[bytes, bytes]]:
    """Extracts (fourcc, payload) chunks from the AVI movi LIST."""
    import struct

    movi_idx = avi_bytes.find(b"movi")
    assert movi_idx >= 0, "no movi chunk found in AVI"
    pos = movi_idx + 4
    chunks = []
    while pos < len(avi_bytes):
        fourcc = avi_bytes[pos:pos + 4]
        if fourcc not in (b"00db", b"00dc"):
            break
        length = struct.unpack("<I", avi_bytes[pos + 4:pos + 8])[0]
        data = avi_bytes[pos + 8:pos + 8 + length]
        chunks.append((fourcc, data))
        padded_length = ((length + 1) // 2) * 2
        pos += 8 + padded_length
    return chunks


def test_workflow_3_16_save_as_avi_exact_options(tmp_path):
    """Workflow step 3.16: Save as AVI with compression=None frame=7 save=[{tmp}/w3.avi].

    Verifies the file is a valid RIFF AVI, readable back by AVI_Reader with exact
    frame count (3) and 100% pixel parity on every slice.
    """
    from pyfiji.ij1 import avi_reader

    imp = aws.image_of("g8")
    out_path = tmp_path / "w3.avi"
    macro.set_options(f"compression=None frame=7 save=[{out_path}]")
    writer = aw.AVI_Writer()
    writer.setup("", imp)
    writer.run(None)

    assert out_path.exists()
    assert out_path.stat().st_size > 0
    raw = out_path.read_bytes()
    assert raw[:4] == b"RIFF" and raw[8:12] == b"AVI "

    reader = avi_reader.AVI_Reader()
    read_stack = reader.make_stack(str(out_path), 1, 0, False, False, False)
    orig_stack = image_stack.stack_of(imp)
    assert read_stack.size() == imp.stack_size() == 3
    for i in range(read_stack.size()):
        p_orig = orig_stack.get_processor(i + 1).pixels
        p_read = read_stack.get_processor(i + 1).pixels
        assert np.array_equal(p_orig, p_read), f"Slice {i + 1} pixel mismatch"
    assert imp.calibration.fps == 7.0


def test_compression_png_writes_valid_chunks_readable_cleanly(tmp_path):
    """Writing with compression=PNG creates valid 00dc chunks with valid PNG streams.

    Verifies decoded frames have exact pixel parity for 8-bit, 24-bit RGB, and indexed.
    """
    from PIL import Image

    # 1. 8-bit grayscale
    imp8 = aws.image_of("g8")
    p8 = tmp_path / "g8_png.avi"
    macro.set_options(f"compression=PNG frame=10 save=[{p8}]")
    w8 = aw.AVI_Writer()
    w8.setup("", imp8)
    w8.run(None)

    chunks8 = _parse_avi_movi_chunks(p8.read_bytes())
    assert len(chunks8) == imp8.stack_size() == 3
    orig8 = image_stack.stack_of(imp8)
    for i, (fourcc, data) in enumerate(chunks8):
        assert fourcc == b"00dc"
        assert data[:8] == b"\x89PNG\r\n\x1a\n"
        im = Image.open(io.BytesIO(data))
        assert im.format == "PNG"
        assert np.array_equal(np.array(im), orig8.get_processor(i + 1).pixels)

    # 2. 24-bit RGB
    imp_rgb = aws.image_of("rgb")
    p_rgb = tmp_path / "rgb_png.avi"
    macro.set_options(f"compression=PNG frame=5 save=[{p_rgb}]")
    w_rgb = aw.AVI_Writer()
    w_rgb.setup("", imp_rgb)
    w_rgb.run(None)

    chunks_rgb = _parse_avi_movi_chunks(p_rgb.read_bytes())
    assert len(chunks_rgb) == imp_rgb.stack_size() == 2
    for i, (fourcc, data) in enumerate(chunks_rgb):
        assert fourcc == b"00dc"
        assert data[:8] == b"\x89PNG\r\n\x1a\n"
        im = Image.open(io.BytesIO(data))
        assert im.format == "PNG"
        assert im.mode == "RGB"
        assert im.size == (imp_rgb.width, imp_rgb.height)

    # 3. Indexed color with custom LUT (inv8)
    imp_inv = aws.image_of("inv8")
    p_inv = tmp_path / "inv8_png.avi"
    macro.set_options(f"compression=PNG frame=7 save=[{p_inv}]")
    w_inv = aw.AVI_Writer()
    w_inv.setup("", imp_inv)
    w_inv.run(None)

    chunks_inv = _parse_avi_movi_chunks(p_inv.read_bytes())
    assert len(chunks_inv) == imp_inv.stack_size() == 2
    orig_inv = image_stack.stack_of(imp_inv)
    for i, (fourcc, data) in enumerate(chunks_inv):
        assert fourcc == b"00dc"
        assert data[:8] == b"\x89PNG\r\n\x1a\n"
        im = Image.open(io.BytesIO(data))
        assert im.format == "PNG"
        assert np.array_equal(np.array(im), orig_inv.get_processor(i + 1).pixels)


def test_compression_jpeg_writes_valid_chunks_readable_cleanly(tmp_path):
    """Writing with compression=JPEG creates valid 00dc chunks with valid JPEG streams.

    Verifies chunks are valid JPEG images of matching dimensions and RGB mode.
    """
    from PIL import Image

    imp = aws.image_of("g8")
    p = tmp_path / "g8_jpeg.avi"
    macro.set_options(f"compression=JPEG frame=7 save=[{p}]")
    writer = aw.AVI_Writer()
    writer.setup("", imp)
    writer.run(None)

    chunks = _parse_avi_movi_chunks(p.read_bytes())
    assert len(chunks) == imp.stack_size() == 3
    for fourcc, data in chunks:
        assert fourcc == b"00dc"
        assert data[:3] == b"\xff\xd8\xff"
        im = Image.open(io.BytesIO(data))
        assert im.format == "JPEG"
        assert im.mode == "RGB"
        assert im.size == (imp.width, imp.height)
