"""`ij.plugin.AVI_Reader` against ij1's own answers, and against ij1's own source.

`docs/wayfinder/avi-reader-reference.tsv` is 76 rows measured under `jjs` with no Fiji
running ([#637](https://github.com/aseeber/PyFiji/issues/637)) and
`tools/avi_reader_survey.py --compare` is what diffs PyFiji against it; the first test below
runs that comparison row by row, so a failure names the case and the column rather than a
count. The rest are the claims the table cannot make: that the four-character codes are the
characters ij1's hex literals spell, that each named arm refuses where a real file reaches
it, and that the two divergences this port declares are the two it has.

**THE SPECIMENS ARE COMMITTED AND THE RE-TAKE RE-MAKES THEM.** `docs/wayfinder/
avi-reader-specimens/` holds 64 AVI files: 33 written by `ij.plugin.filter.AVI_Writer`, 16
assembled byte by byte for the layouts that writer never emits, 8 more for the YUV layouts
this port refuses, and 7 malformed ones for the error arms. ADR 0012's rule is that a transcription with no specimen is a guess wearing a
citation, and before this ticket *no AVI file existed anywhere in this repository's
evidence*.

**AND THERE IS A SECOND TABLE OVER THE SAME 64 FILES**, added by
[#643](https://github.com/aseeber/PyFiji/issues/643): `docs/wayfinder/avi-reader-run.tsv`,
128 rows, each specimen driven twice through `Opener.openImage`'s `case AVI:`
(`Opener.java:367-371`) at `setVirtual(true)` and `false`. It grades `AVI_Reader.run`, which
is `makeStack` plus the fourteen observables `run:331-345` builds on top of it — the title,
the 16-bit display range, the frame rate and the `FileInfo`. 114 rows are driven and 14 are
`SKIPPED` by a derivation rather than a list: the oracle runs `run:318`'s three tests and
`:329`'s one on a throwaway reader first, and drives `run` only on a specimen that passes
all four, so neither `IJ.error` nor `IJ.showMessage` can be reached. The second table is
what both of this class's *other* doors are graded on — `File ▸ Open...` here, the
toolbar's right edge in `tests/test_drag_and_drop.py`.
"""
from __future__ import annotations

import io
import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))

import avi_reader_survey as ars                                      # noqa: E402
import avi_writer_survey as aws                                      # noqa: E402

from pyfiji.ij1 import avi_reader as ar                              # noqa: E402
from pyfiji.ij1 import executer                                      # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                      # noqa: E402

REPO = pathlib.Path(__file__).resolve().parent.parent
REFERENCE = ars.read_reference()
ENV = ars.read_env()
SPECIMENS = ars.SPECIMENS
JAVA = REPO / "build" / "ij1src" / "ImageJ-1.54p" / "ij" / "plugin" / "AVI_Reader.java"

ROW_KEYS = [r["case"] for r in REFERENCE]
ROWS = {k: r for k, r in zip(ROW_KEYS, REFERENCE)}
GATED = [k for k in ROW_KEYS if ROWS[k]["gated"] != "-"]
UNGATED = [k for k in ROW_KEYS if k not in GATED]


def java_line(n: int) -> str:
    return io.open(JAVA, encoding="utf-8", newline="").read().splitlines()[n - 1].strip()


# ---------------------------------------------------------------- the reference
@pytest.mark.parametrize("key", UNGATED)
def test_pyfiji_answers_every_ungated_row_as_ij1_did(key):
    """One case, every column the oracle measured.

    The columns are not only the picture: eight of them are private fields of the reader
    read back by reflection on ij1's side (`scanLineSize`, `dataTopDown`, `dataCompression`
    and friends), and they are what makes a *compensating* pair of errors fail. A
    transcription that had the scan-line padding and the row order both wrong in matching
    directions would produce the right pixels and the wrong two numbers.
    """
    row = ROWS[key]
    cells = ars.drive(SPECIMENS / row["file"], row["options"])
    bad = {c: (row[c], cells[c]) for c in ars.ANSWERS if cells[c] != row[c]}
    assert bad == {}


@pytest.mark.parametrize("key", GATED)
def test_pyfiji_refuses_every_gated_row_by_the_name_the_oracle_gave_it(key):
    """A gated row is an assertion, not a skip, **and ij1 read every one of them.**

    Two arms and thirty rows. `readCompressedFrame:1171-1192` hands a frame's bytes to
    `ImageIO.read`, so 22 of them are `javax.imageio`'s decoder output rather than ij1's
    arithmetic — and the reference measured those too, so the price is known: PNG comes back
    identical to the uncompressed twin and JPEG comes back lossy *and* 24-bit, because
    `AVI_Writer:530` hands the encoder an RGB `BufferedImage` whatever the source was. The
    other eight are the YUV layouts, which ij1 decodes with 120 lines this port has not got.

    The arm a row must raise for is the oracle's `gated` cell, so a refusal that moved to a
    different `ARM_GAPS` key would fail here rather than pass by raising something.
    """
    row = ROWS[key]
    with pytest.raises(NotTranscribed) as excinfo:
        ars.drive(SPECIMENS / row["file"], row["options"])
    assert ar.ARM_GAPS[ars.GATED_ARMS[row["gated"]]] in str(excinfo.value)


def test_the_whole_comparison_is_green_and_its_three_tallies_are_what_they_are():
    """`--compare` over all 76 rows, which is the landing rule (#150) in one call.

    The three tallies are pinned because each is a different claim: 46 rows compared on
    every column, 30 refused by name under two different arms, and **2** carrying a
    stack-trace divergence this port declares rather than hides. A fall in the third without
    a ticket would mean somebody had started emitting a JDK stack frame.
    """
    assert ars.compare() == 0
    declared = [k for k in ROW_KEYS if ars.classify_error(ROWS[k]["error"]) == "declared"]
    assert sorted(declared) == ["missing", "y16/convert"]
    assert len(GATED) == 30
    assert len(UNGATED) == 46
    assert sorted({ROWS[k]["gated"] for k in GATED}) == ["javax.imageio", "yuv"]


def test_the_oracle_and_the_writers_survey_fix_the_same_eleven_specimens():
    """The `written` group is `tools/avi_writer_reference.js`'s table, re-driven.

    Nashorn has no module system, so the oracle spells the eleven specimens a second time.
    This is the one place a drift between the two spellings can be caught, and it is read
    off `avi_writer_survey.SPECIMENS` rather than restated here.
    """
    written = {k.rsplit("-", 1)[0] for k in ROW_KEYS
               if ROWS[k]["group"] == "written" and "/" not in k}
    assert written == set(aws.SPECIMENS)
    assert int(ENV["written"]) == len(aws.SPECIMENS) * 3


def test_the_specimens_on_disk_are_the_bytes_the_oracle_measured():
    """Every committed AVI is the file ij1 was handed, digest for digest.

    The oracle writes the files and the table in one run, so a specimen edited afterwards
    would silently re-point every row that reads it. `<absent>` is the one case with no
    file: the `missing` row, whose whole subject is that there is none.
    """
    import hashlib

    for row in REFERENCE:
        path = SPECIMENS / row["file"]
        if row["filemd5"] == ars.MISSING:
            assert not path.exists()
            continue
        assert hashlib.md5(path.read_bytes()).hexdigest() == row["filemd5"], row["case"]


# ---------------------------------------------------------------- the row
def test_the_row_runs_and_the_class_declares_no_mechanism_gap():
    """`File > Import > AVI...` is `MENU_ROWS` and `BUILT_LABELS`, and `MENU_GAPS` is empty.

    #525's rule is that `classify_row` asks what a **click** reaches, so the claim that
    matters is that `executer.run` does not raise `NotTranscribed` — which it did, at
    `avi_reader._refuse`, from #507 to this ticket.
    """
    assert ar.MENU_GAPS == {}
    assert ar.MENU_ROWS == {"AVI...": ""}
    assert ar.BUILT_LABELS == ("AVI...",)
    assert executer.COMMANDS["AVI..."][0] is ar.AVI_Reader


def test_the_mechanism_name_has_left_the_vocabulary_with_no_label_on_it():
    """`AVI_Reader's RIFF demuxer` is gone from `MECHANISM_NAMES` and from `SITES`.

    Both halves, because the two tables are edited separately and
    `mechanism_reach.py --check` compares each against the **live** refusals rather than
    against the other.
    """
    import command_survey
    import mechanism_reach

    names = {name for name, _pattern in command_survey.MECHANISM_NAMES}
    assert "AVI_Reader's RIFF demuxer" not in names
    assert "AVI_Reader's RIFF demuxer" not in mechanism_reach.SITES
    # **9 -> 8 with [#649](https://github.com/aseeber/PyFiji/issues/649)**, which retired
    # `a preference write`. Nothing about this row moved; the count is a property of the
    # whole vocabulary, which is why it is pinned here rather than asserted as a difference.
    #
    # **8 -> 7 with [#648](https://github.com/aseeber/PyFiji/issues/648)**, which retired
    # `the JVM's own property table` under #646's R1 — the second consecutive retirement on
    # a ruling, and again nothing about this row moved. Two landings in a row have made this
    # pin false without touching `AVI_Reader`, which is the clearest case yet for the
    # sentence above: a whole-vocabulary count placed in a row's own file is a bystander pin
    # by construction, and it is kept here anyway because the two assertions above it are
    # about this row and the count is what says the vocabulary they are a part of is the
    # live one.
    #
    # **7 -> 6 with [#655](https://github.com/aseeber/PyFiji/issues/655)**, a **third**
    # consecutive retirement on a clause of #646 and a third landing making this pin
    # false without touching `AVI_Reader`. The sentence above said two in a row was the
    # clearest case yet for calling a whole-vocabulary count in a row's own file a
    # bystander pin by construction; three in a row is the same case and no stronger,
    # which is worth saying rather than counting again -- the argument was complete at
    # two and the pin is kept for the reason given there.
    #
    # **6 -> 5 with [#647](https://github.com/aseeber/PyFiji/issues/647)**, a **fourth**
    # consecutive landing making this pin false without touching `AVI_Reader` -- and the
    # first of the four whose cause is **not** a clause of #646. `ij.measure.ResultsTable
    # .sort` was built, not ruled on. That changes nothing about the bystander argument,
    # which is the point: it was complete at two and is indifferent to *why* the vocabulary
    # moved.
    # **5 -> 4 with Batch 6 (`B6-7`)**, `OverlayCommands.options` retired `ij.gui.RoiProperties`.
    assert len(names) == 4


# ---------------------------------------------------------------- the committed cell
def test_the_committed_cell_is_the_error_arm_and_pyfiji_pays_the_half_it_can():
    """`command-effects.tsv:58`, and the two reasons the other half is unreachable.

    The row's recorded `log=` is `exceptionMessage` over a `FileNotFoundException`, which is
    `Throwable.toString()` and **two frames of the JDK's own stack**. PyFiji produces the
    first of those three lines and names the rest: `JAVA_FRAMES_ABSENT` for the frames and
    `OS_TEXT_DIVERGES` for the parenthesis, which a reading would not have predicted at all
    — Win32's `FormatMessage` text against the C library's POSIX `strerror` for the same
    `errno`, measured side by side in the `missing` row.
    """
    row = ROWS["missing"]
    measured = ars.unescape(row["error"]).split("\n")
    assert len(measured) == 5
    assert measured[0] == "An error occurred reading the AVI file."
    assert measured[3] == "java.io.RandomAccessFile.open0(Native Method)"
    assert measured[4] == "java.io.RandomAccessFile.open(RandomAccessFile.java:316)"
    assert ar.MEASURED_ERROR_ARM == "\n".join(measured)

    reader = ar.AVI_Reader()
    assert reader.make_stack(str(SPECIMENS / row["file"]), 1, 0, False, False, False) is None
    ours = reader.get_error_text().split("\n")
    assert len(ours) == 3
    assert ours[:2] == measured[:2]
    assert ours[2].startswith("java.io.FileNotFoundException: ")
    assert ours[2].endswith("(No such file or directory)")
    assert measured[2].endswith("(The system cannot find the file specified)")
    ours_repo = ars.unescape(ars.escape(ours[2]))      # the `<repo>` the oracle substitutes
    assert ars._before_os_text(ours_repo) == ars._before_os_text(measured[2])


def test_every_home_built_exception_reproduces_character_for_character():
    """`exceptionMessage:1481-1482`'s first arm, over every error specimen that takes it.

    A `java.lang.Exception` shows its message and nothing else, so these are the arms a
    transcription can pay in full — and `classify_error` reads which arm a row took off the
    measured string rather than off a list, so an arm nobody has driven yet classifies
    itself the first time it is.
    """
    exact = [k for k in ROW_KEYS
             if ROWS[k]["group"] == "error" and ars.classify_error(ROWS[k]["error"]) == "exact"]
    assert sorted(exact) == ["badbits", "badcomp", "nohdrl", "notavi", "notriff",
                             "samplesize", "uynv"]
    for key in exact:
        row = ROWS[key]
        cells = ars.drive(SPECIMENS / row["file"], row["options"])
        assert cells["error"] == row["error"], key


def test_fourcc_string_builds_four_nul_characters_for_an_uncompressed_bitmap():
    """`fourccString(0)`, which `readBitMapInfo:1071`'s message interpolates.

    Measured: the `badbits` row's `error` cell carries four escaped NULs, because a first
    draft of the oracle wrote them raw into a `.tsv`.
    """
    assert ar.fourcc_string(0) == "\0\0\0\0"
    assert "'\\x00\\x00\\x00\\x00'" in ROWS["badbits"]["error"]
    assert ars.unescape(ROWS["badbits"]["error"]).endswith("compression '\0\0\0\0'")


# ---------------------------------------------------------------- what still refuses
def test_every_named_arm_is_reached_by_a_real_specimen_or_says_why_not():
    """`ARM_GAPS`' five entries, and which of them a file in this tree can reach.

    **Two are driven and three are not**, and the two are derived here rather than spelled:
    `imageio` by the 22 compressed rows of the reference, and `yuv` by the 8 the oracle
    assembles byte by byte, because no `AVI_Writer` compression emits one. The other three
    are named with the reason each has no specimen — an `indx` this repository cannot
    produce (`AVI_Writer:426-432` overwrites its own signature with `'JUNK'`), four
    gigabytes of AVI, and a `translate` that is the identity on every row here.

    A first draft of this docstring said *four entries* and *the YUV layouts by none*, and
    the assertions two lines below it said five and said `yuv` is driven. A docstring is the
    one part of a test nothing checks.
    """
    assert set(ar.ARM_GAPS) == {"imageio", "yuv", "avi2index", "oversized", "hyperstack"}
    driven = {ars.GATED_ARMS[ROWS[k]["gated"]] for k in GATED}
    assert driven == {"imageio", "yuv"}
    with pytest.raises(NotTranscribed) as excinfo:
        ar.AVI_Reader().read_avi2_index(0)
    assert ar.ARM_GAPS["avi2index"] in str(excinfo.value)
    # The remaining two are named and have no specimen, and each says so in its own words.
    assert "four gigabytes" in ar.ARM_GAPS["oversized"]
    assert "no such method" in ar.ARM_GAPS["hyperstack"] or "carries no" in ar.ARM_GAPS["hyperstack"]


def test_ij1s_y422_and_uynv_constants_hold_each_others_values():
    """ij1's defect, reproduced rather than repaired — ADR 0005.

        Y422_COMPRESSION = 0x564E5955; //'Y422' -another name for of UYVY      :165
        UYNV_COMPRESSION = 0x32323459; //'UYNV' -another name for of UYVY      :166

    Little-endian, `0x564E5955` spells **UYNV** and `0x32323459` spells **Y422**: the names
    and the comments are swapped against the values, on two consecutive lines. It is not
    inert, because `:1021` is `case UYNV_COMPRESSION:` and `Y422_COMPRESSION` reaches no
    `case` at all — so a file tagged `Y422` is decoded as UYVY and a file tagged `UYNV`, which
    ij1's own comment calls another name for the same thing, is refused.

    **Measured in both directions**, which is the only way this is a finding rather than a
    reading: the `y422` row comes back `OK` with `dataCompression` UYVY, and the `uynv` row
    comes back `NULL` naming its own fourcc in the refusal.
    """
    assert ar.Y422_COMPRESSION == 0x564E5955
    assert ar.Y422_COMPRESSION.to_bytes(4, "little") == b"UYNV"
    assert ar.UYNV_COMPRESSION == 0x32323459
    assert ar.UYNV_COMPRESSION.to_bytes(4, "little") == b"Y422"

    assert ROWS["y422"]["outcome"] == "OK"
    assert ROWS["y422"]["biCompression"] == "0x32323459"
    assert ROWS["y422"]["dataCompression"] == "0x59565955"          # UYVY
    assert ROWS["uynv"]["outcome"] == "NULL"
    assert ars.unescape(ROWS["uynv"]["error"]).endswith(
        "Unsupported compression: 564e5955 'UYNV'")


# ---------------------------------------------------------------- ij1's own defects
def test_convert_to_grayscale_on_a_16_bit_movie_walks_off_its_own_scan_line():
    """ij1's defect, reproduced rather than repaired — ADR 0005.

    `readFixedLengthFrame:1228` sends every `convertToGray` frame that is not 8-bit to
    `unpackGray`, which reads **three bytes per pixel whatever `biBitCount` says**. A 'Y16 '
    movie has two. Measured: `java.lang.ArrayIndexOutOfBoundsException: 48` at
    `AVI_Reader.java:1253` for a 48-byte frame, and `makeStack` returns null.

    **The index is the array's length and not the last index wanted**, because ij1 reads one
    byte at a time and the JVM names the first that is out of bounds. A first draft said 50.
    """
    row = ROWS["y16/convert"]
    measured = ars.unescape(row["error"]).split("\n")
    assert measured[2] == "java.lang.ArrayIndexOutOfBoundsException: 48"
    assert measured[3] == "ij.plugin.AVI_Reader.unpackGray(AVI_Reader.java:1253)"
    assert row["outcome"] == "NULL"
    cells = ars.drive(SPECIMENS / row["file"], row["options"])
    assert cells["outcome"] == "NULL"
    assert ars.unescape(cells["error"]).split("\n")[2] == measured[2]
    # And the same file without the box ticked reads perfectly.
    assert ROWS["y16"]["outcome"] == "OK"
    assert ROWS["y16"]["bits"] == "16"


def test_the_frame_rate_is_computed_after_every_label_has_been_made():
    """`setFramesPerSecond:1434-1435` mutates `dwMicroSecPerFrame` and `run:338` calls it late.

    So the `ratefps` specimen — `dwMicroSecPerFrame` 0, `dwStreamRate` 25 — has slice labels
    of *0.00 s* and a frame rate of 25, with the field reading 40000 afterwards. The two
    read the same number on either side of the write. A transcription that computed the rate
    before labelling would agree about `fps` and differ about both labels, which is a
    compensating pair no pixel digest would catch.
    """
    row = ROWS["ratefps"]
    assert row["labels"] == "0.00 s|0.00 s"
    assert row["fps"] == "25"
    assert row["dwMicroSecPerFrame"] == "40000"


def test_a_negative_bitmap_height_turns_the_same_frame_bytes_upside_down():
    """`:1000` and `:1074-1075` — the sign is the top-down flag and then it is the height.

    `rgb24` and `rgb24top` carry byte-identical frames and differ only in that sign, so the
    pair isolates the one statement. Their pixel digests must differ and their shapes must
    not.
    """
    a, b = ROWS["rgb24"], ROWS["rgb24top"]
    assert (a["w"], a["h"]) == (b["w"], b["h"]) == ("5", "4")
    assert a["dataTopDown"] == "false" and b["dataTopDown"] == "true"
    assert a["px"] != b["px"]
    assert a["biHeight"] == b["biHeight"] == "4"


def test_a_32_bit_frames_alpha_byte_is_read_past_and_forced_opaque():
    """`unpack:1289-1290` — the fourth byte is skipped and the top byte is always 0xff.

    `rgb32` stores `0x7f` there for exactly this reason: a transcription that passed the
    stored byte through would agree with ij1 on every other row of the reference.
    """
    row = ROWS["rgb32"]
    assert row["biBitCount"] == "32" and row["bits"] == "24"
    assert row["scanLineSize"] == "16"
    reader = ar.AVI_Reader()
    stack = reader.make_stack(str(SPECIMENS / row["file"]), 1, 0, False, False, False)
    assert np.all((np.asarray(stack.slices[0], dtype=np.uint32) >> 24) == 0xFF)


def test_an_audio_stream_in_front_makes_the_video_chunks_01db():
    """`:756` bumps `streamNumber` and `:839` adds it to the *second* byte of the fourcc.

    Little-endian, so `'00db' + (1<<8)` is `'01db'` and not `'00dc'` — which is a separate
    constant for a separate thing. The `audiofirst` and `dcchunks` specimens are the two
    halves of that distinction.
    """
    assert ROWS["audiofirst"]["streamNumber"] == "1"
    assert ROWS["dcchunks"]["streamNumber"] == "0"
    reader = ar.AVI_Reader()
    reader.stream_number = 1
    reader.read_int = lambda: 0                   # eleven zeros, then :836's guard passes
    reader.read_stream_header()
    assert reader.type_0xdb.to_bytes(4, "little") == b"01db"
    assert reader.type_0xdc.to_bytes(4, "little") == b"01dc"


# ---------------------------------------------------------------- ij1's own source
@pytest.mark.skipif(not JAVA.exists(), reason="build/ij1src is not unpacked")
def test_every_four_character_code_is_the_int_ij1_spells_in_hex():
    """Both halves read, neither restated — #636's lesson one row along, **and it fired.**

    ij1 writes each code twice, `0x5453494c` and `//'LIST'`, and a pair written twice is a
    pair that can drift. This reads the **hex** out of ij1's own source and requires it to
    equal what `_fourcc` answers for the **characters** in the comment beside it. Thirty-six
    pairs, and the port spells none of the hex.

    **Exactly two of the thirty-six disagree**, and they are `Y422` and `UYNV` — see
    `test_ij1s_y422_and_uynv_constants_hold_each_others_values` for what that costs. They
    are the derivation's output, not an exemption: the test requires the disagreeing set to
    be those two and requires PyFiji's constants to carry ij1's **value** in both cases.
    """
    import re

    source = io.open(JAVA, encoding="utf-8", newline="").read()
    pattern = re.compile(
        r"private final static int\s+(\w+)\s*=\s*(0x[0-9a-fA-F]+);\s*//'(.{4})'")
    pairs = pattern.findall(source)
    assert len(pairs) >= 30
    disagreeing = []
    seen = 0
    for name, hex_literal, chars in pairs:
        if int(hex_literal, 16) != ar._fourcc(chars):
            disagreeing.append(chars)
        if hasattr(ar, name):
            assert getattr(ar, name) == int(hex_literal, 16), name
            seen += 1
    assert sorted(disagreeing) == ["UYNV", "Y422"]
    assert seen >= 30


@pytest.mark.skipif(not JAVA.exists(), reason="build/ij1src is not unpacked")
def test_the_classs_shape_is_what_this_module_transcribes():
    """Every method of the class is here, or named as not here.

    The four that are deliberately absent are `ARM_GAPS`' own: `readCompressedFrame` and
    `unpackPlanarImage` have bodies here that refuse, `writeRGBfromYUV` has none at all
    because nothing can reach it, and the `raInputStream` inner class is the MJPG Huffman
    splice that only `readCompressedFrame` builds.
    """
    source = io.open(JAVA, encoding="utf-8", newline="").read()
    ported = ("run", "showDialog", "makeStack", "readAVI", "openAndReadHeader", "readAVIX",
              "findFourccAndRead", "findFourccAndSkip", "readContents", "readAviHeader",
              "readStreamHeader", "readOldFrameIndex", "readBitMapInfo", "readMovieData",
              "readFrame", "readFixedLengthFrame", "unpack8bit", "unpackGray",
              "unpackShort", "unpack", "readLong", "readInt", "readShort", "readType",
              "setFramesPerSecond", "frameLabel", "fourccString", "closeFile",
              "exceptionMessage", "getProcessor", "getWidth", "getHeight", "getSize",
              "getSliceLabel", "deleteSlice", "getErrorText", "getImagePlus")
    for name in ported:
        assert f" {name} (" in source or f" {name}(" in source, name
    for name in ("writeRGBfromYUV", "raInputStream", "unpackPlanarImage"):
        assert name in source
    assert len(source.splitlines()) == 1634


@pytest.mark.skipif(not JAVA.exists(), reason="build/ij1src is not unpacked")
def test_the_three_statements_the_committed_cell_ran_are_where_this_module_says():
    """`:632-633` and `:1484`, the whole of what `command-effects.tsv:58` reached."""
    assert java_line(632).startswith("File file = new File(path);")
    assert java_line(633).startswith('raFile = new RandomAccessFile(file, "r");')
    assert java_line(1484).startswith(
        'msg = e + "\\n" + e.getStackTrace()[0]+"\\n"+e.getStackTrace()[1];')
    assert java_line(1481).startswith(
        "if (e.getClass() == Exception.class)")


# ---------------------------------------------------------------- the two tables agree
def test_every_reader_state_column_names_an_attribute_that_exists():
    """`avi_reader_survey._STATE_COLUMNS` is the oracle's reflection list, mapped.

    A rename on either side has to be a failure rather than a silent `-`, because the eight
    state columns are what catch a compensating pair of pixel errors and a `-` would compare
    equal to a `-`.
    """
    reader = ar.AVI_Reader()
    for column, attribute in ars._STATE_COLUMNS.items():
        assert column in ars.ANSWERS, column
        assert hasattr(reader, attribute), (column, attribute)
    header = io.open(ars.REFERENCE, encoding="utf-8").readline().rstrip("\n").split("\t")
    for column in ars._STATE_COLUMNS:
        assert column in header, column


def test_the_escaper_and_the_unescaper_are_inverses_over_what_the_table_holds():
    """`tools/avi_reader_reference.js`'s `cell()` and `avi_reader_survey.unescape`.

    Spelled through `chr()` and concatenation rather than as literals, so this file cannot
    become its own corpus hit for a sweep over the tree — `tools/redaction_sweep.py`'s rule,
    and the hazard that caught `prose_pins` (#241) and `range_citations` (#235) in a row.
    """
    for text in ("plain", "a" + chr(10) + "b", "x" + chr(9) + "y", chr(0) * 4,
                 "C:" + chr(92) + "a" + chr(92) + "b", "e" + chr(13) + "f"):
        assert ars.unescape(ars.escape(text)) == text


def test_the_oracle_measured_ij1_rather_than_this_machine():
    """#89's witness: no preferences loaded, none written, and no case the driver dropped."""
    assert ENV["prefs.loaded"] == "false"
    assert ENV["prefs.written"] == "-"
    assert ENV["cases.threw"] == "0"
    assert ENV["jar"] == "ij-1.54p.jar"
    assert int(ENV["rows"]) == len(REFERENCE) == 76


# ---------------------------------------------- the run reference, #643
RUN = ars.read_run_reference()
RUN_ENV = ars.read_run_env()
RUN_KEYS = [f"{r['case']}/{r['virtual']}" for r in RUN]
RUN_ROWS = {k: r for k, r in zip(RUN_KEYS, RUN)}
RUN_DRIVEN = [k for k in RUN_KEYS
              if RUN_ROWS[k]["outcome"] != "SKIPPED" and RUN_ROWS[k]["gated"] == "-"]
RUN_GATED = [k for k in RUN_KEYS if RUN_ROWS[k]["gated"] != "-"]
RUN_SKIPPED = [k for k in RUN_KEYS if RUN_ROWS[k]["outcome"] == "SKIPPED"]


@pytest.mark.parametrize("key", RUN_DRIVEN)
def test_run_answers_every_ungated_row_as_ij1_did(key):
    """`Opener.java:367-371`'s five statements, one specimen, one `setVirtual` value.

    Eighteen columns, fourteen of which `makeStack` never produces: the title
    `WindowManager.makeUniqueName` gave, the display range `:336-337` resets on a 16-bit
    movie, the frame rate the private `setFramesPerSecond` computes, and the two `FileInfo`
    fields `:340-341` sets. The other four — the pixels, the palette, the labels and the
    stack's shape — are carried over so that a door which returned the *wrong image*
    correctly decorated would still fail.
    """
    row = RUN_ROWS[key]
    cells = ars.drive_run(SPECIMENS / row["file"], row["virtual"] == "true")
    bad = {c: (row[c], cells[c]) for c in ars.RUN_ANSWERS if cells[c] != row[c]}
    assert bad == {}


@pytest.mark.parametrize("key", RUN_SKIPPED)
def test_the_oracle_refused_to_drive_run_on_exactly_the_files_pyfiji_also_stops_on(key):
    """A `SKIPPED` row is the instrument's own refusal, and it is an assertion here.

    The oracle never calls `run` on a specimen that fails `run:318`'s three tests or
    `run:329`'s one, which is how it guarantees that neither `IJ.error` nor `IJ.showMessage`
    can be reached — *the ticket's belt*, derived rather than listed. This test is the other
    end: PyFiji must stop on the same file for a reason of the same kind. A port that sailed
    past `:318` where ij1 stopped would call `error(...)` where ij1 calls it and then build
    an image out of an empty stack.

    The reasons themselves are not compared. `avi_reader.JAVA_FRAMES_ABSENT` already records
    that an `exceptionMessage` carrying a JDK stack trace cannot agree whole, and this is a
    claim about control flow rather than about wording.

    **Only one of the derivation's four tests fires on today's tree, and that is asserted
    rather than left to be noticed**: all 14 skipped rows read *"makeStack returned null"*,
    so the empty-stack, null-frame-1 and non-null-`errorText` arms are carried for arms of
    `run` no specimen reaches — a half-read movie, which every `e-` file fails before its
    first frame. A specimen that exercised one of the other three would change this set and
    ought to.
    """
    row = RUN_ROWS[key]
    assert row["group"] == "error", "only the e- specimens should disqualify themselves"
    assert row["skipped"] == "makeStack returned null"
    verdict = ars._skip_verdict(SPECIMENS / row["file"], row["virtual"] == "true")
    assert verdict is not None


def test_the_whole_run_comparison_is_green_and_its_four_tallies_are_what_they_are():
    """`--compare-run` over all 128 rows, which is the landing rule (#150) in one call.

    Four tallies rather than the other comparison's three, and the fourth is the new one:
    **14 rows nobody drove on either side**. That is the derived-refusal mechanism saying it
    fired, and a fall in it without a ticket would mean a malformed specimen had started
    decoding — or that the derivation had stopped running.
    """
    assert ars.compare_run() == 0
    assert len(RUN) == 128
    assert len(RUN_DRIVEN) == 54
    assert len(RUN_GATED) == 60
    assert len(RUN_SKIPPED) == 14
    assert sorted({RUN_ROWS[k]["gated"] for k in RUN_GATED}) == ["javax.imageio", "yuv"]
    assert {RUN_ROWS[k]["virtual"] for k in RUN_KEYS} == {"true", "false"}


def test_the_run_oracle_drew_nothing_and_measured_ij1_rather_than_this_machine():
    """The acceptance criterion of #643 as four numbers, read off the oracle's own env.

    `windows.max` is the one that matters and it is recorded *per row*, not once at the end:
    a dialog that opened and was dismissed between two rows would leave `before` and `after`
    both zero and the maximum at one. `ij.instance` is the premise under it —
    `IJ.showMessage:805` builds a `MessageDialog` only when there is an `ImageJ`, and the
    oracle refuses to start without that being false.
    """
    assert RUN_ENV["windows.before"] == RUN_ENV["windows.max"] == "0"
    assert RUN_ENV["windows.after"] == "0"
    assert RUN_ENV["images.open"] == "0"
    assert RUN_ENV["ij.instance"] == "false"
    assert RUN_ENV["headless"] == "false"
    assert RUN_ENV["prefs.loaded"] == "false"
    assert RUN_ENV["prefs.written"] == "-"
    assert RUN_ENV["cases.threw"] == "0"
    assert int(RUN_ENV["rows"]) == len(RUN) == 128
    assert int(RUN_ENV["driven"]) == 114
    assert int(RUN_ENV["skipped"]) == 14


def test_the_two_tables_grade_the_same_bytes_and_gate_them_the_same_way():
    """Every run row's specimen is a specimen of the other table, with the same MD5.

    The run oracle writes **no** AVI file — it reads the 64 #637 committed — so the two
    tables could drift apart silently if a re-take of `--measure` changed a specimen. The
    `gated` half is the stronger of the two: the two scripts derive it independently, one
    from a case name built out of `AVI_Writer`'s compression loop and the other from the
    one-letter prefix of a file name, and a disagreement would mean a row was being graded
    against the wrong arm of `ARM_GAPS`.
    """
    by_file = {}
    for row in REFERENCE:
        by_file.setdefault(row["file"], row)
    assert len({r["file"] for r in RUN}) == 64
    for row in RUN:
        twin = by_file.get(row["file"])
        assert twin is not None, row["file"]
        assert twin["filemd5"] == row["filemd5"], row["file"]
        assert twin["gated"] == row["gated"], row["file"]


def test_the_sixteen_bit_arm_of_run_is_reached_by_exactly_two_specimens():
    """`:336-337`'s `resetMinAndMax`, and the only two movies in this tree still 16-bit.

    `AVI_Writer` writes 8- or 24-bit uncompressed data, so the `w-s16-*` specimens come back
    **8-bit** — the main table records `bits 8` for them, and the one place in this
    repository that a 16-bit AVI exists at all is the `synth` group. Two of those carry 16
    bits per pixel: `'Y16 '` and `'MIL '`.

    They are what makes `:336` more than a transcribed statement. Their display ranges are
    `50..1413` and `0..3077`, each the `findMinAndMax` of its own first frame, where **every
    other driven row in the table reads a flat `0..255`** — `ByteProcessor` and
    `ColorProcessor` have no `findMinAndMax` behind `getMin` at all (`image_plus.
    display_range`). So the two statements are observable on exactly two cases out of 27,
    and a transcription that dropped `:336` would still agree on 25 of them.
    """
    sixteen = sorted({RUN_ROWS[k]["case"] for k in RUN_DRIVEN
                      if RUN_ROWS[k]["bits"] == "16"})
    assert sixteen == ["mil", "y16"]
    ranges = {RUN_ROWS[k]["case"]: (RUN_ROWS[k]["dispMin"], RUN_ROWS[k]["dispMax"])
              for k in RUN_DRIVEN if RUN_ROWS[k]["bits"] == "16"}
    assert ranges == {"y16": ("50", "1413"), "mil": ("0", "3077")}
    flat = {(RUN_ROWS[k]["dispMin"], RUN_ROWS[k]["dispMax"]) for k in RUN_DRIVEN
            if RUN_ROWS[k]["bits"] != "16"}
    assert flat == {("0", "255")}


def test_the_opener_door_never_sets_a_directory_and_never_shows_the_image():
    """The two statements that tell this door from the drag-and-drop one, over all 54 rows.

    `fileDir` is written only by `showDialog:537` and `Opener.java:369` turns the dialog
    off, so `FileInfo.directory` is null on every row ij1 drove. `:343`'s `arg.equals("")`
    is false because the argument is the path, so `imp.show()` is never called — which is
    `openImage`'s whole contract and the reason a scripted measurement can take this table
    with no window. `tests/test_drag_and_drop.py` asserts the opposite of both for the
    other door.
    """
    for key in RUN_DRIVEN:
        row = RUN_ROWS[key]
        assert row["fiDirectory"] == "-", key
        assert row["fiFileName"] == row["file"], key
        assert row["shown"] == "false", key
        assert row["title"] == row["file"], key
        assert row["aborting"] == "false", key


# ---------------------------------------------- `Opener.openImage`'s `case AVI:`, #643
VIRTUAL_DRIVEN = [k for k in RUN_DRIVEN if RUN_ROWS[k]["virtual"] == "true"]


@pytest.mark.parametrize("key", VIRTUAL_DRIVEN)
def test_file_open_on_an_avi_is_the_run_tables_virtual_row(key):
    """`opener.open_image` on a `.avi`, graded against the table the door was built from.

    **The virtual rows and not the other half**, because `Opener.java:368` is
    `setVirtual(true)` unconditionally — `File ▸ Open...` on a movie gives a virtual stack
    whatever the `Use Virtual Stack` checkbox last said, since the checkbox belongs to a
    dialog this door turns off. The `virtual=false` half of the table grades `run` itself
    and is what `test_run_answers_every_ungated_row_as_ij1_did` uses.

    Driven on the **macro** arm (`IJ.set_macro_running(True)`), which is the arm
    `displayDialog(!IJ.macroRunning())` selects for a script and the only one a test with no
    Qt font metrics can take; the click arm is pinned by the test below.
    """
    from pyfiji.ij1 import opener, virtual_stack
    from pyfiji.ij1.ij import IJ

    row = RUN_ROWS[key]
    IJ.set_macro_running(True)
    try:
        imp = opener.open_image(SPECIMENS / row["file"])
    finally:
        IJ.set_macro_running(False)
    assert imp is not None
    assert imp.title == row["title"]
    assert isinstance(imp.planes, virtual_stack.VirtualStack)
    assert imp.stack_size() == int(row["slices"])
    assert imp.bit_depth() == int(row["bits"])
    assert imp.win is None, "openImage returns an image it has not shown"
    fi = imp.original_file_info()
    assert fi.file_name == row["file"] and fi.directory is None


@pytest.mark.parametrize("gated_key", ["g8-png/true", "uyvy/true"])
def test_file_open_on_a_gated_avi_refuses_at_the_arm_and_not_at_the_door(gated_key):
    """`AVI` is in `TRANSCRIBED_TYPES`, so the refusal has to come from inside the reader.

    That is the shape `ZIP`, `JPEG` and `PNG` already have — a conditional member whose
    missing half names itself where it is missing. A door-level refusal would have said
    *"PyFiji has no AVI reader"*, which has been false since #637.
    """
    from pyfiji.ij1 import opener
    from pyfiji.ij1.ij import IJ

    row = RUN_ROWS[gated_key]
    IJ.set_macro_running(True)
    try:
        with pytest.raises(NotTranscribed) as excinfo:
            opener.open_image(SPECIMENS / row["file"])
    finally:
        IJ.set_macro_running(False)
    assert ar.ARM_GAPS[ars.GATED_ARMS[row["gated"]]] in str(excinfo.value)


def test_the_opener_door_asks_for_the_dialog_on_a_click_and_not_in_a_macro(monkeypatch):
    """`Opener.java:369` is `displayDialog(!IJ.macroRunning())`, and the flag is the point.

    `ij.macro_running` is `macroRunning` and **not** `isMacro`: it is a private static
    bracketed around `IJ.run`, `IJ.open`, `IJ.openImage` and `IJ.newImage` and nothing else.
    So a click on `File ▸ Open...` arrives with it false and ij1 puts `AVI_Reader`'s own
    parameters dialog up **on top of the file the user already chose** — which looks like a
    bug and is ij1's behaviour — while a macro's `open("x.avi")` takes the silent arm.

    Reading the two the other way round makes this door open a movie with no dialog on a
    click, and no table of images could tell: `avi-reader-run.tsv` drives the silent arm
    only, because a reference that put a modal window up is the one thing this tree's
    instruments may not do. So the click arm is pinned here, at the setter, by counting the
    `show_dialog` calls rather than by reaching one.
    """
    from pyfiji.ij1 import opener
    from pyfiji.ij1.ij import IJ

    calls = []

    def fake(self):
        calls.append(self.display_dialog)
        return False                       # `:305` — cancelled, so `run` returns at once

    monkeypatch.setattr(ar.AVI_Reader, "show_dialog", fake)
    path = SPECIMENS / "s-pal4.avi"

    assert opener.open_image(path) is None          # a click: dialog asked for, cancelled
    assert calls == [True]

    IJ.set_macro_running(True)
    try:
        assert opener.open_image(path) is not None  # a macro: the dialog is never reached
    finally:
        IJ.set_macro_running(False)
    assert calls == [True]
