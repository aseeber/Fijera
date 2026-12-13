"""Synthetic OpenDML indices for AVI_Reader.java:744-749, 845-911."""

import struct

import pytest

from pyfiji.ij1 import avi_reader as ar


def _chunk(tag, data):
    # All chunks in these fixtures have even lengths.
    return tag + struct.pack("<I", len(data)) + data


def _standard(*frames, stream=b"00db", width=2, sizes=None):
    """Index 1-based physical frames relative to the first payload (12 bytes apart)."""
    header = struct.pack("<HBBI4sQI", width, 0, 1, len(frames), stream, 0, 0)
    if sizes is None:
        sizes = [4] * len(frames)
    return header + b"".join(
        struct.pack("<Ii", (frame - 1) * 12, size)
        for frame, size in zip(frames, sizes, strict=True)
    )


def _avi(*indexes, direct=False, super_width=4, super_stream=b"00db"):
    """Four 4x1 Y800 frames, an underreported avih count, and no legacy idx1."""
    avih = struct.pack("<14I", 100_000, 0, 0, ar.AVIF_HASINDEX, 1, 0, 1, 4, 4, 1, 0, 0, 0, 0)
    strh = struct.pack("<4s4s10I4h", b"vids", b"Y800", 0, 0, 0, 1, 10, 0, 4, 4, 0, 0, 0, 0, 4, 1)
    strf = struct.pack("<IiiHH4sIiiII", 40, 4, 1, 1, 8, b"Y800", 4, 0, 0, 0, 0)
    movie = b"".join(_chunk(b"00db", bytes([level]) * 4) for level in (11, 22, 33, 44))
    if direct:
        (main,) = indexes
    else:
        main = struct.pack("<HBBI4s12x", super_width, 0, 0, len(indexes), super_stream)
        main += bytes(16 * len(indexes))  # Reserve space for the ix00 references.

    strl = _chunk(b"LIST", b"strl" + _chunk(b"strh", strh) + _chunk(b"strf", strf)
                  + _chunk(b"indx", main))
    hdrl = _chunk(b"LIST", b"hdrl" + _chunk(b"avih", avih) + strl)
    body = bytearray(b"AVI " + hdrl + _chunk(b"LIST", b"movi" + movie))
    # Absolute offsets include the 8-byte RIFF header. Standard offsets point
    # past a frame header, while super-index offsets include the ix00 header.
    base = 8 + body.index(b"movi") + 4 + 8
    indx = body.index(b"indx") + 8
    if direct:
        struct.pack_into("<Q", body, indx + 12, base)
    else:
        for i, index in enumerate(indexes):
            child = bytearray(_chunk(b"ix00", index))
            struct.pack_into("<Q", child, 8 + 12, base)
            # AVI_Reader.java:870 ignores the unreliable duration.
            struct.pack_into("<QII", body, indx + 24 + 16 * i, 8 + len(body), len(child), 99)
            body.extend(child)
    return _chunk(b"RIFF", body)


def _virtual(tmp_path, data, first=1, last=0):
    path = tmp_path / "indexed.avi"
    path.write_bytes(data)
    reader = ar.AVI_Reader()
    assert reader.make_stack(str(path), first, last, True, False, False) is reader
    assert reader.get_error_text() is None
    return reader


@pytest.mark.parametrize("direct", [True, False], ids=["indx", "indx-ix00"])
def test_index_order_and_random_seeks(tmp_path, direct):
    if direct:
        data = _avi(_standard(3, 1, 4, 2), direct=True)
    else:
        data = _avi(_standard(3, 1), _standard(4, 2))
    stack = _virtual(tmp_path, data)
    assert stack.total_frames_from_index == stack.dw_total_frames == stack.get_size() == 4
    for n, level in [(4, 22), (1, 33), (3, 44), (2, 11), (4, 22)]:
        assert stack.get_processor(n).pixels.tolist() == [[level] * 4]


@pytest.mark.parametrize("direct", [True, False], ids=["within-index", "between-indexes"])
def test_count_pass_corrects_header_before_relative_end_and_range_selection(tmp_path, direct):
    # AVI_Reader.java:569-570 uses the corrected total to resolve last=-1.
    if direct:
        data = _avi(_standard(2, 4, 1, 3), direct=True)
    else:
        data = _avi(_standard(2, 4), _standard(1), _standard(3))
    stack = _virtual(tmp_path, data, first=2, last=-1)
    assert stack.dw_total_frames == 4
    assert stack.get_size() == 2
    assert stack.get_processor(1).pixels.tolist() == [[44] * 4]
    assert stack.get_processor(2).pixels.tolist() == [[11] * 4]
    assert stack.frame_number == 4


def test_in_memory_range_starts_at_indexed_payload(tmp_path):
    # AVI_Reader.java:607-613 seeks once and reads sequentially from there.
    path = tmp_path / "range.avi"
    path.write_bytes(_avi(_standard(1, 3, 4, 2), direct=True))
    reader = ar.AVI_Reader()
    stack = reader.make_stack(str(path), 2, 3, False, False, False)
    assert reader.get_error_text() is None
    assert [pixels.tolist() for pixels in stack.slices] == [[[33] * 4], [[44] * 4]]


@pytest.mark.parametrize("ignored", [
    _standard(1, 3, stream=b"01db"),
    _standard(1, 3, width=4),
], ids=["wrong-stream", "wrong-standard-width"])
def test_invalid_child_skipped_in_both_passes_without_filtering_parent(tmp_path, ignored):
    # AVI_Reader.java:865-889 checks the stream only on standard indices.
    data = _avi(ignored, _standard(4, 2, stream=b"00dc"), super_stream=b"01db")
    stack = _virtual(tmp_path, data)
    assert stack.total_frames_from_index == stack.dw_total_frames == stack.get_size() == 2
    assert stack.get_processor(1).pixels.tolist() == [[44] * 4]
    assert stack.get_processor(2).pixels.tolist() == [[22] * 4]
    assert stack.get_slice_label(1) == "0.10 s"


def test_bad_super_index_width_leaves_header_and_falls_back_to_movi(tmp_path):
    stack = _virtual(tmp_path, _avi(_standard(4, 2), super_width=2))
    assert stack.total_frames_from_index == 0
    assert stack.dw_total_frames == 1
    assert stack.get_size() == 4
    assert stack.get_processor(1).pixels.tolist() == [[11] * 4]


def test_signed_sizes_skip_pixels_but_advance_frame_time(tmp_path):
    data = _avi(_standard(3, 1, 4, 2, sizes=[4, 0, -0x7FFFFFFC, 4]), direct=True)
    stack = _virtual(tmp_path, data)
    assert stack.dw_total_frames == 4
    assert stack.get_size() == 2
    assert stack.get_processor(1).pixels.tolist() == [[33] * 4]
    assert stack.get_processor(2).pixels.tolist() == [[22] * 4]
    assert [stack.get_slice_label(i) for i in (1, 2)] == ["0.10 s", "0.40 s"]


def test_unsigned_offset_added_to_64_bit_base(tmp_path):
    # AVI_Reader.java:896-898. Inspect the virtual table without a multi-GB file.
    data = bytearray(_avi(_standard(1), direct=True))
    indx = data.index(b"indx") + 8
    struct.pack_into("<Q", data, indx + 12, 0x100000010)
    struct.pack_into("<I", data, indx + 24, 0x80000004)
    stack = _virtual(tmp_path, data)
    assert stack.frame_infos == [[0x180000014, 4, 100_000]]
