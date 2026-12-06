"""Batch 36 B36-7 acceptance tests for AVI compressed/YUV/hyperstack codecs and GifWriter."""
from __future__ import annotations

import io
import pathlib
import struct
import sys

import numpy as np
import pytest
from PIL import Image

REPO = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "tools"))

import avi_reader_survey as ars                                      # noqa: E402
from pyfiji.ij1 import avi_reader as ar                              # noqa: E402
from pyfiji.ij1 import byte_processor, gif_writer, image_plus as ip_mod, lut as lut_mod  # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                      # noqa: E402


# ---------------------------------------------------------------- helpers
def _build_synthetic_avi(fourcc: bytes, bit_count: int, width: int, height: int,
                         frame_bytes: bytes, *, bi_height: int | None = None,
                         micro_sec_per_frame: int = 100000) -> bytes:
    """Assemble a minimal single-frame RIFF/AVI file with 'hdrl' + 'movi' + 'idx1'."""
    bh = height if bi_height is None else bi_height
    avih = struct.pack(
        "<14I",
        micro_sec_per_frame, 0, 0, ar.AVIF_HASINDEX,
        1, 0, 1, len(frame_bytes), width, height,
        0, 0, 0, 0,
    )
    strh = struct.pack(
        "<4s4sIHHIIIIII4h",
        b"vids", fourcc, 0, 0, 0, 0, 1, 10, 0, 1, len(frame_bytes), 0, 1,
        0, 0,
    )[:-4] + struct.pack("<4h", 0, 0, width, height)
    strf = struct.pack(
        "<IiiHH4sIiiII",
        40, width, bh, 1, bit_count, fourcc, len(frame_bytes), 0, 0, 0, 0,
    )

    def chunk(cid: bytes, payload: bytes) -> bytes:
        pad = b"\x00" if (len(payload) & 1) else b""
        return cid + struct.pack("<I", len(payload)) + payload + pad

    def list_chunk(lid: bytes, payload: bytes) -> bytes:
        return b"LIST" + struct.pack("<I", 4 + len(payload)) + lid + payload

    strl = list_chunk(b"strl", chunk(b"strh", strh) + chunk(b"strf", strf))
    hdrl = list_chunk(b"hdrl", chunk(b"avih", avih) + strl)
    frame_chunk = chunk(b"00db", frame_bytes)
    movi = list_chunk(b"movi", frame_chunk)
    idx1 = chunk(b"idx1", struct.pack("<4sIII", b"00db", 0x10, 4, len(frame_bytes)))
    body = hdrl + movi + idx1
    return b"RIFF" + struct.pack("<I", 4 + len(body)) + b"AVI " + body


# ---------------------------------------------------------------- 1. VirtualStack.translate + AVI_Reader
def test_avi_reader_inherits_virtual_stack_translate_and_permutes_slices():
    """`AVI_Reader.get_processor` uses `VirtualStack.translate` (`AVI_Reader.java:438`)."""
    assert ar.AVI_Reader.translate is ar.VirtualStack.translate
    assert set(ar.ARM_GAPS) == {"avi2index", "oversized"}

    path = ars.SPECIMENS / "w-g8-none.avi"
    reader = ar.AVI_Reader()
    stack = reader.make_stack(str(path), 1, 0, True, False, False)
    assert stack is reader
    assert stack.get_size() == 3

    orig = [stack.get_processor(i).pixels.copy() for i in (1, 2, 3)]
    reader.set_indexes([2, 0, 1])
    permuted = [stack.get_processor(i).pixels.copy() for i in (1, 2, 3)]
    assert np.array_equal(permuted[0], orig[2])
    assert np.array_equal(permuted[1], orig[0])
    assert np.array_equal(permuted[2], orig[1])

    with pytest.raises(IndexError):
        reader.translate(0)

    # Stale index table after delete_slice is ignored, per VirtualStack.java:337.
    reader.delete_slice(3)
    assert reader.get_size() == 2
    assert [reader.translate(i) for i in (1, 2)] == [1, 2]


# ---------------------------------------------------------------- 2. Compressed PNG/JPEG/MJPG frames
REFERENCE = ars.read_reference()
RUN_REFERENCE = ars.read_run_reference()
COMPRESSED_REF = [r for r in REFERENCE if r["gated"] == "javax.imageio"]
COMPRESSED_RUN = [r for r in RUN_REFERENCE if r["gated"] == "javax.imageio"]
YUV_REF = [r for r in REFERENCE if r["gated"] == "yuv"]
YUV_RUN = [r for r in RUN_REFERENCE if r["gated"] == "yuv"]


@pytest.mark.parametrize("row", COMPRESSED_REF, ids=[r["case"] for r in COMPRESSED_REF])
def test_compressed_avi_specimens_match_reference_digests(row):
    """All 22 compressed specimens match JDK ImageIO pixel/palette/state columns."""
    cells = ars.drive(ars.SPECIMENS / row["file"], row["options"])
    bad = {c: (row[c], cells[c]) for c in ars.ANSWERS if cells[c] != row[c]}
    assert bad == {}


@pytest.mark.parametrize("row", COMPRESSED_RUN, ids=[f"{r['case']}/{r['virtual']}" for r in COMPRESSED_RUN])
def test_compressed_avi_run_rows_match_reference(row):
    """All 44 compressed `AVI_Reader.run` rows (virtual and in-memory) match reference."""
    cells = ars.drive_run(ars.SPECIMENS / row["file"], row["virtual"] == "true")
    bad = {c: (row[c], cells[c]) for c in ars.RUN_ANSWERS if cells[c] != row[c]}
    assert bad == {}


def test_mjpg_huffman_table_splice_and_compressed_options(tmp_path):
    """`raInputStream` splices 420-byte DHT into DHT-less MJPG frames; convert/flip/resize work."""
    assert len(ar.HUFFMAN_TABLES) == ar.HUFFMAN_LENGTH == 420

    # Create a baseline JPEG and strip its DHT segment (0xFFC4) to simulate MJPG without DHT.
    img = Image.fromarray(np.array([
        [[200, 40, 20], [30, 180, 50], [10, 20, 220], [120, 120, 120]],
        [[40, 200, 60], [210, 10, 90], [80, 90, 100], [250, 240, 10]],
    ], dtype=np.uint8), mode="RGB")
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=95)
    jpeg_bytes = buf.getvalue()

    # Verify a JPEG that already has DHT is returned unchanged.
    assert b"\xff\xc4" in jpeg_bytes
    assert ar._insert_mjpg_huffman_tables(jpeg_bytes) == jpeg_bytes

    # Strip all 0xFFC4 segments to build a DHT-less MJPG stream.
    stripped = bytearray(jpeg_bytes[:2])
    pos = 2
    while pos + 3 < len(jpeg_bytes):
        assert jpeg_bytes[pos] == 0xFF
        marker = jpeg_bytes[pos + 1]
        if marker == 0xDA:
            stripped.extend(jpeg_bytes[pos:])
            break
        seg_len = struct.unpack(">H", jpeg_bytes[pos + 2:pos + 4])[0]
        if marker != 0xC4:
            stripped.extend(jpeg_bytes[pos:pos + 2 + seg_len])
        pos += 2 + seg_len
    mjpg_bytes = bytes(stripped)
    assert b"\xff\xc4" not in mjpg_bytes[:mjpg_bytes.index(b"\xff\xda")]

    spliced = ar._insert_mjpg_huffman_tables(mjpg_bytes)
    assert len(spliced) == len(mjpg_bytes) + 420
    assert b"\xff\xc4" in spliced

    avi_path = tmp_path / "mjpg_no_dht.avi"
    avi_path.write_bytes(_build_synthetic_avi(b"MJPG", 24, 4, 2, mjpg_bytes))

    reader = ar.AVI_Reader()
    stack = reader.make_stack(str(avi_path), 1, 0, False, False, False)
    assert stack is not None and stack.size() == 1
    assert stack.slices[0].dtype == np.uint32

    # convert_to_gray + flip_vertical on compressed frame
    gray_flip = ar.AVI_Reader().make_stack(str(avi_path), 1, 0, False, True, True)
    assert gray_flip.slices[0].dtype == np.uint8
    assert gray_flip.slices[0].shape == (2, 4)

    # Compressed frame dimensions differing from AVI header trigger resize (:1189-1190)
    resized_avi = tmp_path / "png_resize.avi"
    png_buf = io.BytesIO()
    img.save(png_buf, format="PNG")
    resized_avi.write_bytes(_build_synthetic_avi(b"PNG ", 24, 6, 4, png_buf.getvalue()))
    resized = ar.AVI_Reader().make_stack(str(resized_avi), 1, 0, False, False, False)
    assert resized.slices[0].shape == (4, 6)

    # Corrupt compressed frame triggers AviError("can't read frame, ImageIO returns null")
    bad_avi = tmp_path / "bad_png.avi"
    bad_avi.write_bytes(_build_synthetic_avi(b"PNG ", 24, 4, 2, b"not-a-png-stream"))
    bad_reader = ar.AVI_Reader()
    assert bad_reader.make_stack(str(bad_avi), 1, 0, False, False, False) is None
    assert "can't read frame, ImageIO returns null" in bad_reader.get_error_text()


# ---------------------------------------------------------------- 3. YUV codecs + preserved refusals
@pytest.mark.parametrize("row", YUV_REF, ids=[r["case"] for r in YUV_REF])
def test_yuv_avi_specimens_match_reference_digests(row):
    """All 8 YUV specimens match JDK AVI_Reader across every column."""
    cells = ars.drive(ars.SPECIMENS / row["file"], row["options"])
    bad = {c: (row[c], cells[c]) for c in ars.ANSWERS if cells[c] != row[c]}
    assert bad == {}


@pytest.mark.parametrize("row", YUV_RUN, ids=[f"{r['case']}/{r['virtual']}" for r in YUV_RUN])
def test_yuv_avi_run_rows_match_reference(row):
    """All 16 YUV `AVI_Reader.run` rows match reference."""
    cells = ars.drive_run(ars.SPECIMENS / row["file"], row["virtual"] == "true")
    bad = {c: (row[c], cells[c]) for c in ars.RUN_ANSWERS if cells[c] != row[c]}
    assert bad == {}


def test_remaining_yuv_variants_and_convert_to_gray(tmp_path):
    """Verify YUNV, YUYV, YV12, NV12, NV21, IYUV quirk, and YUV convertToGray."""
    # YUNV / YUYV aliases decode identically to YUY2
    yuy2_bytes = (ars.SPECIMENS / "y-yuy2.avi").read_bytes()
    ref_pixels = ar.AVI_Reader().make_stack(
        str(ars.SPECIMENS / "y-yuy2.avi"), 1, 0, False, False, False).slices[0]
    for alias in (b"YUNV", b"YUYV"):
        p = tmp_path / f"{alias.decode()}.avi"
        p.write_bytes(yuy2_bytes.replace(b"YUY2", alias))
        got = ar.AVI_Reader().make_stack(str(p), 1, 0, False, False, False).slices[0]
        assert np.array_equal(got, ref_pixels)

    # 2x2 planar 4:2:0 comparison across I420 (Y, U, V), YV12 (Y, V, U), NV12 (Y, UV), NV21 (Y, VU)
    y_plane = bytes([16, 100, 180, 235])
    u_plane = bytes([128 - 40])
    v_plane = bytes([128 + 50])
    i420_path = tmp_path / "i420.avi"
    yv12_path = tmp_path / "yv12.avi"
    nv12_path = tmp_path / "nv12.avi"
    nv21_path = tmp_path / "nv21.avi"
    i420_path.write_bytes(_build_synthetic_avi(b"I420", 12, 2, 2, y_plane + u_plane + v_plane))
    yv12_path.write_bytes(_build_synthetic_avi(b"YV12", 12, 2, 2, y_plane + v_plane + u_plane))
    nv12_path.write_bytes(_build_synthetic_avi(b"NV12", 12, 2, 2, y_plane + u_plane + v_plane))
    nv21_path.write_bytes(_build_synthetic_avi(b"NV21", 12, 2, 2, y_plane + v_plane + u_plane))

    base = ar.AVI_Reader().make_stack(str(i420_path), 1, 0, False, False, False).slices[0]
    for p in (yv12_path, nv12_path, nv21_path):
        got = ar.AVI_Reader().make_stack(str(p), 1, 0, False, False, False).slices[0]
        assert np.array_equal(got, base), p.name

    # Bottom-up planar (negative biHeight) and flip_vertical
    yv12_bu = tmp_path / "yv12_bu.avi"
    yv12_bu.write_bytes(_build_synthetic_avi(
        b"YV12", 12, 2, 2, y_plane + v_plane + u_plane, bi_height=-2))
    bu = ar.AVI_Reader().make_stack(str(yv12_bu), 1, 0, False, False, False).slices[0]
    assert np.array_equal(bu, np.flipud(base))

    # convert_to_gray on YUV extracts Y channel directly (AVI_Reader.java:1259-1267)
    for name, expected_rows in (
        ("y-uyvy.avi", [[100, 137, 174, 211], [39, 76, 113, 150]]),
        ("y-yuy2.avi", [[77, 114, 151, 188], [16, 53, 90, 127]]),
        ("y-ayuv.avi", [[39, 76, 113, 150], [100, 137, 174, 211]]),
    ):
        g = ar.AVI_Reader().make_stack(
            str(ars.SPECIMENS / name), 1, 0, False, True, False).slices[0]
        assert g.dtype == np.uint8
        assert g.tolist() == expected_rows

    g_i420 = ar.AVI_Reader().make_stack(str(i420_path), 1, 0, False, True, False).slices[0]
    assert g_i420.dtype == np.uint8
    assert g_i420.ravel().tolist() == list(y_plane)


def test_preserved_avi2index_oversized_and_error_refusals():
    """`avi2index` and `oversized` remain honestly refused; error behavior is intact."""
    with pytest.raises(NotTranscribed) as exc1:
        ar.AVI_Reader().read_avi2_index(0)
    assert ar.ARM_GAPS["avi2index"] in str(exc1.value)

    assert "four gigabytes" in ar.ARM_GAPS["oversized"]
    assert "StackTraceElements" in ar.JAVA_FRAMES_ABSENT


# ---------------------------------------------------------------- 4. GifWriter retired refusals
def test_gif_writer_has_no_not_transcribed():
    """All three refusing defs in `gif_writer.py` are retired."""
    src = (REPO / "src" / "pyfiji" / "ij1" / "gif_writer.py").read_text(encoding="utf-8")
    assert "NotTranscribed" not in src


def test_gif_writer_transparent_index_and_find_closest():
    """`TransparentIndex` (:317-336) and `findClosest` (:798-815) match GifWriter.java."""
    ge = gif_writer.AnimatedGifEncoder2()
    assert ge.find_closest(None, 0, 0, 0) == -1

    # Early return when autotransparent or not gct_set_transparent
    ge.transparent_index(None)

    ge.gct_set_transparent = True
    with pytest.raises(ValueError, match="Color Table not loaded"):
        ge.transparent_index(None)

    ct = bytearray([0, 0, 0, 100, 150, 200, 250, 10, 10])
    # Mode 1: index only (neither overideColor nor overideIndex)
    ge.gct_cindex = 2
    ge.transparent_index(ct)
    assert ge.transparent is True and ge.trans_index == 2
    assert ct == bytearray([0, 0, 0, 100, 150, 200, 250, 10, 10])

    # Mode 2: GCToverideColor — replace color at given index
    ge.gct_overide_color = True
    ge.gct_cindex = 1
    ge.gct_red, ge.gct_grn, ge.gct_bl = 11, 22, 33
    ge.transparent_index(ct)
    assert ge.trans_index == 1
    assert list(ct[3:6]) == [11, 22, 33]

    # Mode 3: GCToverideIndex — findClosest then override color at closest index
    ge.gct_overide_color = False
    ge.gct_overide_index = True
    ge.gct_red, ge.gct_grn, ge.gct_bl = 240, 12, 15
    assert ge.find_closest(ct, 240, 12, 15) == 2
    ge.transparent_index(ct)
    assert ge.gct_cindex == 2 and ge.trans_index == 2
    assert list(ct[6:9]) == [240, 12, 15]

    # Out-of-bounds index
    ge.gct_overide_index = False
    ge.gct_overide_color = True
    ge.gct_cindex = 5
    with pytest.raises(ValueError, match="too large"):
        ge.transparent_index(ct)


def test_gif_writer_process_8bit_clt_display_window_and_autotransparent():
    """`Process8bitCLT` remaps palette for non-0..255 display window and handles autotransparent."""
    pixels = np.array([[[[[0, 50, 128, 255]]]]], dtype=np.uint8)
    imp = ip_mod.ImagePlus("clt", pixels, ip_mod.GRAY8)
    imp.set_display_range(50.0, 200.0)

    ge = gif_writer.AnimatedGifEncoder2()
    ge.process_8bit_clt(imp)
    # Raw pixel indices preserved; palette remapped via byte_processor.ramp(50, 200)
    assert ge.indexed_pixels.tolist() == [0, 50, 128, 255]
    expected_ramp = byte_processor.ramp(50.0, 200.0)
    expected_tab = bytearray(256 * 3)
    for i in range(256):
        v = int(expected_ramp[i])
        expected_tab[i * 3:i * 3 + 3] = bytes((v, v, v))
    assert ge.color_tab == expected_tab

    # autotransparent reads transparent_pixel when present
    ge2 = gif_writer.AnimatedGifEncoder2()
    ge2.autotransparent = True
    lut_with_tp = lut_mod.Lut(np.zeros((4, 3), dtype=np.uint8))
    lut_with_tp.transparent_pixel = 2
    imp.luts = [lut_with_tp]
    imp.color_model = lut_with_tp
    ge2.process_8bit_clt(imp)
    assert ge2.transparent is True and ge2.trans_index == 2

    # transparent_pixel == -1 disables transparency and resets trans_index to 0
    lut_with_tp.transparent_pixel = -1
    ge2.trans_index = 9
    ge2.process_8bit_clt(imp)
    assert ge2.transparent is False and ge2.trans_index == 0


def test_gif_writer_analyze_pixels_gct_seed_and_linear_search(tmp_path):
    """`analyzePixels` seeds GCT via NeuQuant and maps frames via linear RGB search."""
    # Create an RGB image (>= 100 pixels so NeuQuant delta >= 1) with distinct colors
    arr = np.zeros((1, 1, 1, 16, 16), dtype=np.uint32)
    arr[0, 0, 0, 0:4, :] = 0xFFFF0000
    arr[0, 0, 0, 4:8, :] = 0xFF00FF00
    arr[0, 0, 0, 8:12, :] = 0xFF0000FF
    arr[0, 0, 0, 12:16, :] = 0xFFFFFFFF
    imp = ip_mod.ImagePlus("rgb", arr, ip_mod.COLOR_RGB)

    # Seed GCT with GCTextracted=True (returns early with indexed_pixels=None)
    ge = gif_writer.AnimatedGifEncoder2()
    ge.packrgb(imp)
    ge.overide_quality(256)
    ge.gctused = True
    ge.gct_extracted = True
    ge.analyze_pixels()
    assert ge.gct is not None and len(ge.gct) == 768
    assert ge.indexed_pixels is None

    # Now map the pixels against the seeded GCT using the linear nearest-colour search
    ge.gct_extracted = False
    ge.packrgb(imp)
    ge.analyze_pixels()
    assert ge.indexed_pixels is not None and len(ge.indexed_pixels) == 256
    assert ge.pixels is None and ge.color_depth == 8 and ge.lct_size == 7

    # Cross-check every pixel against find_closest on the same RGB GCT
    ge.packrgb(imp)
    raw = ge.pixels
    for j in range(256):
        b, g, r = int(raw[j * 3]), int(raw[j * 3 + 1]), int(raw[j * 3 + 2])
        assert int(ge.indexed_pixels[j]) == ge.find_closest(ge.gct, r, g, b)

    # Full write with gctused=True produces a valid GIF89a with global colour table
    out = tmp_path / "gct.gif"
    ge_out = gif_writer.AnimatedGifEncoder2()
    ge_out.set_repeat(0)
    ge_out.start(str(out))
    ge_out.gctused = True
    assert ge_out.add_frame(imp) is True
    assert ge_out.finish() is True
    blob = out.read_bytes()
    assert blob[:6] == b"GIF89a" and blob[-1] == 0x3B
    assert blob[10] & 0x80  # global colour table flag set in LSD
