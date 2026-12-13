"""AVI_Reader.java:587-596,947-952 on sparse AVI-1 movie and index streams."""

import struct

import pytest

from pyfiji.ij1 import avi_reader as ar


WRAP = 1 << 32
MOVI = 128


class _PositionedStream:
    """Store only the bytes needed by readAVI, failing on any unexpected read."""

    def __init__(self):
        self.data = {}
        self.position = 0

    def put(self, position, data):
        self.data.update(enumerate(data, position))

    def seek(self, position):
        self.position = position

    def get_file_pointer(self):
        return self.position

    def read_byte(self):
        value = self.data[self.position]
        self.position += 1
        return value


def _entry(offset, size=4, tag=b"00db"):
    return struct.pack("<4sIIi", tag, 0x10, offset, size)


def _read_index(monkeypatch, index_pos, entries, *, first_chunk=256, first=1):
    stream = _PositionedStream()
    movie_size = (index_pos - MOVI) % WRAP
    stream.put(MOVI - 8, struct.pack("<4sI4s", b"LIST", movie_size, b"movi"))
    stream.put(first_chunk, b"00db")  # :932-938 probes the first usable entry.
    for probe in range(MOVI + movie_size, index_pos, WRAP):
        stream.put(probe, bytes(4))  # readType returns 0, so :596 retries.
    stream.put(index_pos, struct.pack("<4sI", b"idx1", len(entries)) + entries)
    monkeypatch.setattr(ar, "RandomAccessFile", lambda path: stream)

    # Resume after the header, leaving the LIST walk and idx1 dispatch intact.
    reader = ar.AVI_Reader()
    reader.header_ok = True
    reader.header_position_end = MOVI - 8
    reader.file_size = index_pos + 8 + len(entries)
    reader.dw_flags = ar.AVIF_HASINDEX
    reader.type_0xdb = ar.FOURCC_00db
    reader.type_0xdc = ar.FOURCC_00dc
    reader.dw_micro_sec_per_frame = 40_000
    reader.is_virtual = True
    reader.first_frame = first
    reader.read_avi("sparse.avi")
    return reader


@pytest.mark.parametrize("index_pos", [512, WRAP], ids=["small", "exactly-4-GiB"])
def test_decreasing_offsets_stay_absolute_through_four_gib(monkeypatch, index_pos):
    # At equality the file extends past 4 GiB, but :591 tests the search position.
    reader = _read_index(monkeypatch, index_pos, _entry(256) + _entry(160))
    assert not reader.is_oversized_avi1
    assert reader.frame_infos == [[264, 4, 40_000], [168, 4, 80_000]]


def test_retry_finds_wrapped_index_and_unwraps_movi_relative_offsets(monkeypatch):
    entries = _entry(4) + _entry(WRAP - 32) + _entry(16, size=6, tag=b"00dc")
    reader = _read_index(monkeypatch, WRAP + 512, entries, first_chunk=MOVI + 4)
    assert reader.is_oversized_avi1
    assert reader.frame_infos == [
        [MOVI + 4 + 8, 4, 40_000],
        [MOVI + WRAP - 32 + 8, 4, 80_000],
        [MOVI + WRAP + 16 + 8, 6, 120_000],
    ]


def test_two_wraps_include_skipped_frames_and_preserve_equal_offsets(monkeypatch):
    # :949 needs two additions for frame 4, and :950 precedes the range check.
    entries = b"".join(_entry(pos) for pos in (256, 32, WRAP - 32, 64, 64))
    reader = _read_index(monkeypatch, 2 * WRAP + 512, entries, first=4)
    assert reader.frame_infos == [
        [2 * WRAP + 72, 4, 160_000],
        [2 * WRAP + 72, 4, 200_000],
    ]
    assert reader.frame_number == 6


def test_invalid_entries_and_partial_tail_do_not_advance_rollover(monkeypatch):
    # :920,928 ignore incomplete entries, other streams and nonpositive sizes.
    entries = (
        _entry(256) + _entry(32, tag=b"01db") + _entry(16, size=0)
        + _entry(8, size=-1) + _entry(300) + _entry(24)[:15]
    )
    reader = _read_index(monkeypatch, WRAP + 512, entries)
    assert reader.frame_infos == [[264, 4, 40_000], [308, 4, 80_000]]
    assert reader.frame_number == 3
