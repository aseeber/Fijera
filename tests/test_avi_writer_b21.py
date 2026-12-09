"""Tests for Brief B21-2: AVI_Writer JPEG/PNG compression, composite/hyperstack/overlay export, and macro dispatch."""
from __future__ import annotations

import io
import struct

import numpy as np
import pytest
from PIL import Image

from pyfiji.ij1 import avi_reader, avi_writer as aw, composite_image, executer, macro, prefs
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, ImagePlus
from pyfiji.ij1.macro_runner import Macro_Runner
from pyfiji.ij1.roi import Roi
from pyfiji.ij1.window_manager import WindowManager


@pytest.fixture(autouse=True)
def _clean():
    prefs.reset()
    macro.reset()
    WindowManager.reset()
    yield
    prefs.reset()
    macro.reset()
    WindowManager.reset()


def _parse_avi(raw: bytes) -> dict:
    """Parse RIFF/AVI headers, movi chunks, and idx1 entries from raw AVI bytes."""
    assert raw[:4] == b"RIFF"
    riff_size = struct.unpack_from("<I", raw, 4)[0]
    assert riff_size == len(raw) - 8
    assert raw[8:12] == b"AVI "

    # avih payload starts at offset 32 (RIFF+AVI + LIST+hdrl + avih+size)
    avih_tag = raw[24:28]
    assert avih_tag == b"avih"
    micro_sec_per_frame = struct.unpack_from("<I", raw, 32)[0]
    total_frames = struct.unpack_from("<I", raw, 48)[0]
    width = struct.unpack_from("<I", raw, 64)[0]
    height = struct.unpack_from("<I", raw, 68)[0]

    # strh starts at 100, payload at 108 (dwScale at 128, dwRate at 132, dwLength at 140)
    assert raw[100:104] == b"strh"
    dw_scale, dw_rate = struct.unpack_from("<II", raw, 128)
    strh_length = struct.unpack_from("<I", raw, 140)[0]

    # strf starts at 164, BITMAPINFOHEADER payload starts at 172
    assert raw[164:168] == b"strf"
    strf_pos = 164
    bih_offset = strf_pos + 8
    (
        bi_size,
        bi_width,
        bi_height,
        bi_planes,
        bi_bit_count,
        bi_compression,
        bi_size_image,
        _xpels,
        _ypels,
        bi_clr_used,
        _bi_clr_important,
    ) = struct.unpack_from("<IIIHHIIIIII", raw, bih_offset)

    movi_tag = raw.index(b"movi")
    movi_list_size = struct.unpack_from("<I", raw, movi_tag - 4)[0]
    movi_end = movi_tag + movi_list_size

    frames: list[tuple[bytes, bytes, int]] = []
    pos = movi_tag + 4
    while pos < movi_end:
        fourcc = raw[pos:pos + 4]
        length = struct.unpack_from("<I", raw, pos + 4)[0]
        payload = raw[pos + 8:pos + 8 + length]
        frames.append((fourcc, payload, pos - movi_tag))
        pos += 8 + ((length + 1) // 2) * 2

    assert raw[movi_end:movi_end + 4] == b"idx1"
    idx1_size = struct.unpack_from("<I", raw, movi_end + 4)[0]
    idx1_entries = []
    for off in range(movi_end + 8, movi_end + 8 + idx1_size, 16):
        ckid, flags, offset, length = struct.unpack_from("<4sIII", raw, off)
        idx1_entries.append((ckid, flags, offset, length))

    return {
        "micro_sec_per_frame": micro_sec_per_frame,
        "total_frames": total_frames,
        "width": width,
        "height": height,
        "dw_scale": dw_scale,
        "dw_rate": dw_rate,
        "strh_length": strh_length,
        "bi_size": bi_size,
        "bi_width": bi_width,
        "bi_height": bi_height,
        "bi_planes": bi_planes,
        "bi_bit_count": bi_bit_count,
        "bi_compression": bi_compression,
        "bi_size_image": bi_size_image,
        "bi_clr_used": bi_clr_used,
        "movi_offset": movi_tag,
        "frames": frames,
        "idx1": idx1_entries,
    }


def _make_rgb_stack(frames=3, h=16, w=20) -> tuple[ImagePlus, np.ndarray]:
    rgb = np.zeros((frames, h, w, 3), dtype=np.uint8)
    for t in range(frames):
        yy, xx = np.mgrid[0:h, 0:w]
        rgb[t, :, :, 0] = (xx * 10 + t * 30) % 256
        rgb[t, :, :, 1] = (yy * 12 + t * 20) % 256
        rgb[t, :, :, 2] = ((xx + yy) * 6 + t * 40) % 256
    packed = (
        0xFF000000
        | (rgb[..., 0].astype(np.uint32) << 16)
        | (rgb[..., 1].astype(np.uint32) << 8)
        | rgb[..., 2].astype(np.uint32)
    )
    imp = ImagePlus.from_array("rgb_test", packed.reshape(frames, 1, 1, h, w), image_type=COLOR_RGB)
    return imp, rgb


def _make_two_channel_composite(frames=3, h=12, w=16, mode=composite_image.COMPOSITE) -> ImagePlus:
    arr = np.zeros((frames, 1, 2, h, w), dtype=np.uint8)
    for t in range(frames):
        # Channel 1 (red): left half bright; Channel 2 (green): bottom half bright
        arr[t, 0, 0, :, :w // 2] = 160 + t * 25
        arr[t, 0, 1, h // 2:, :] = 140 + t * 25
    imp = ImagePlus.from_array("comp2", arr, image_type=GRAY8)
    imp.set_dimensions(2, 1, frames)
    return composite_image.wrap(imp, mode=mode, channels=2)


# ---------------------------------------------------------------------------
# 1. Headers, FourCC, idx1, and Pixel Round-Trips (Uncompressed / PNG / JPEG)
# ---------------------------------------------------------------------------

def test_uncompressed_png_and_jpeg_headers_fourcc_and_idx1(tmp_path):
    imp, rgb = _make_rgb_stack(frames=3, h=17, w=19)  # odd dimensions exercise padding
    imp.calibration.fps = 12.0

    # Uncompressed
    p_none = tmp_path / "rgb_none.avi"
    aw.AVI_Writer().write_image(imp, str(p_none), aw.NO_COMPRESSION, 90)
    info_none = _parse_avi(p_none.read_bytes())
    assert info_none["bi_compression"] == aw.NO_COMPRESSION
    assert info_none["bi_bit_count"] == 24
    assert info_none["bi_size_image"] == 0
    assert info_none["bi_clr_used"] == 0
    assert info_none["total_frames"] == 3
    assert info_none["dw_rate"] == 12
    assert len(info_none["frames"]) == 3
    assert len(info_none["idx1"]) == 3
    for (fourcc, payload, rel_off), (ckid, flags, idx_off, idx_len) in zip(
        info_none["frames"], info_none["idx1"], strict=False
    ):
        assert fourcc == b"00db"
        assert ckid == b"00db"
        assert flags == 0x10
        assert idx_off == rel_off
        assert idx_len == len(payload)

    # Round-trip uncompressed back via AVI_Reader
    read_back = avi_reader.AVI_Reader().make_stack(str(p_none), 1, 0, False, False, False)
    assert read_back.size() == 3
    for i in range(3):
        px = read_back.get_processor(i + 1).pixels
        expected = (
            0xFF000000
            | (rgb[i, :, :, 0].astype(np.uint32) << 16)
            | (rgb[i, :, :, 1].astype(np.uint32) << 8)
            | rgb[i, :, :, 2].astype(np.uint32)
        )
        assert np.array_equal(px & 0x00FFFFFF, expected & 0x00FFFFFF)

    # PNG compressed
    p_png = tmp_path / "rgb_png.avi"
    aw.AVI_Writer().write_image(imp, str(p_png), aw.PNG_COMPRESSION, 90)
    raw_png = p_png.read_bytes()
    info_png = _parse_avi(raw_png)
    assert info_png["bi_compression"] == aw.PNG_COMPRESSION
    assert info_png["bi_compression"].to_bytes(4, "little") == b"png "
    assert info_png["bi_bit_count"] == 24
    assert info_png["bi_size_image"] == 19 * 17 * 3
    assert info_png["bi_clr_used"] == 0
    assert len(info_png["frames"]) == 3
    for i, ((fourcc, payload, rel_off), (ckid, flags, idx_off, idx_len)) in enumerate(
        zip(info_png["frames"], info_png["idx1"], strict=False)
    ):
        assert fourcc == b"00dc"
        assert ckid == b"00dc"
        assert flags == 0x10
        assert idx_off == rel_off
        assert idx_len == len(payload)
        # Verify idx1 points to exact payload in raw file
        extracted = raw_png[info_png["movi_offset"] + idx_off + 8:info_png["movi_offset"] + idx_off + 8 + idx_len]
        assert extracted == payload
        decoded = Image.open(io.BytesIO(extracted))
        assert decoded.format == "PNG"
        assert decoded.mode == "RGB"
        assert np.array_equal(np.asarray(decoded), rgb[i])

    # JPEG (MJPG) compressed
    p_jpg = tmp_path / "rgb_jpg.avi"
    aw.AVI_Writer().write_image(imp, str(p_jpg), aw.JPEG_COMPRESSION, 95)
    raw_jpg = p_jpg.read_bytes()
    info_jpg = _parse_avi(raw_jpg)
    assert info_jpg["bi_compression"] == aw.JPEG_COMPRESSION
    assert info_jpg["bi_compression"].to_bytes(4, "little") == b"MJPG"
    assert info_jpg["bi_bit_count"] == 24
    assert info_jpg["bi_size_image"] == 19 * 17 * 3
    assert len(info_jpg["frames"]) == 3
    for i, ((fourcc, payload, rel_off), (ckid, flags, idx_off, idx_len)) in enumerate(
        zip(info_jpg["frames"], info_jpg["idx1"], strict=False)
    ):
        assert fourcc == b"00dc"
        assert ckid == b"00dc"
        assert flags == 0x10
        assert idx_off == rel_off
        assert idx_len == len(payload)
        decoded = Image.open(io.BytesIO(payload))
        assert decoded.format == "JPEG"
        assert decoded.mode == "RGB"
        assert decoded.size == (19, 17)
        diff = np.abs(np.asarray(decoded, dtype=np.int16) - rgb[i].astype(np.int16))
        assert diff.mean() < 8.0


def test_png_and_jpeg_grayscale_and_16bit_round_trips(tmp_path):
    # 8-bit grayscale PNG keeps 8-bit bpp=1 and palette table in strf
    g8 = np.stack([np.full((12, 14), i * 50 + 20, dtype=np.uint8) for i in range(3)])
    imp8 = ImagePlus.from_array("g8", g8.reshape(3, 1, 1, 12, 14), image_type=GRAY8)
    p_png8 = tmp_path / "g8_png.avi"
    aw.AVI_Writer().write_image(imp8, str(p_png8), aw.PNG_COMPRESSION, 90)
    info8 = _parse_avi(p_png8.read_bytes())
    assert info8["bi_bit_count"] == 8
    assert info8["bi_clr_used"] == 256
    assert info8["bi_size_image"] == 14 * 12
    for i, (fourcc, payload, _off) in enumerate(info8["frames"]):
        assert fourcc == b"00dc"
        im = Image.open(io.BytesIO(payload))
        assert im.format == "PNG"
        assert im.mode == "L"
        assert np.array_equal(np.asarray(im), g8[i])

    # 8-bit grayscale JPEG promotes bpp=3 and still preserves uniform frame values closely
    p_jpg8 = tmp_path / "g8_jpg.avi"
    aw.AVI_Writer().write_image(imp8, str(p_jpg8), aw.JPEG_COMPRESSION, 95)
    info_j8 = _parse_avi(p_jpg8.read_bytes())
    assert info_j8["bi_bit_count"] == 24
    assert info_j8["bi_clr_used"] == 0
    for i, (fourcc, payload, _off) in enumerate(info_j8["frames"]):
        assert fourcc == b"00dc"
        im = Image.open(io.BytesIO(payload))
        assert im.format == "JPEG"
        arr = np.asarray(im, dtype=np.int16)
        assert np.abs(arr - int(g8[i, 0, 0])).max() <= 3

    # 16-bit PNG scales to 8-bit using stack display range
    s16 = np.stack([
        np.full((8, 10), 0, dtype=np.uint16),
        np.full((8, 10), 4095, dtype=np.uint16),
    ])
    imp16 = ImagePlus.from_array("s16", s16.reshape(2, 1, 1, 8, 10), image_type=GRAY16)
    imp16.set_display_range(0.0, 4095.0)
    p_png16 = tmp_path / "s16_png.avi"
    aw.AVI_Writer().write_image(imp16, str(p_png16), aw.PNG_COMPRESSION, 90)
    info16 = _parse_avi(p_png16.read_bytes())
    assert info16["bi_bit_count"] == 8
    decoded0 = np.asarray(Image.open(io.BytesIO(info16["frames"][0][1])))
    decoded1 = np.asarray(Image.open(io.BytesIO(info16["frames"][1][1])))
    assert np.all(decoded0 == 0)
    assert np.all(decoded1 == 255)


def test_jpeg_quality_clamping_and_effect(tmp_path):
    imp, _ = _make_rgb_stack(frames=1, h=32, w=32)
    writer_lo = aw.AVI_Writer()
    p_lo = tmp_path / "q_lo.avi"
    writer_lo.write_image(imp, str(p_lo), aw.JPEG_COMPRESSION, -10)
    assert writer_lo.jpeg_quality == 0

    writer_hi = aw.AVI_Writer()
    p_hi = tmp_path / "q_hi.avi"
    writer_hi.write_image(imp, str(p_hi), aw.JPEG_COMPRESSION, 150)
    assert writer_hi.jpeg_quality == 100

    len_lo = _parse_avi(p_lo.read_bytes())["frames"][0][1]
    len_hi = _parse_avi(p_hi.read_bytes())["frames"][0][1]
    assert len(len_hi) > len(len_lo)


# ---------------------------------------------------------------------------
# 2. Composite, Hyperstack, and Non-Destructive Overlay Export
# ---------------------------------------------------------------------------

def test_composite_two_channel_export_uncompressed_png_and_jpeg(tmp_path):
    imp = _make_two_channel_composite(frames=3, h=12, w=16, mode=composite_image.COMPOSITE)
    imp.set_position(2, 1, 2)
    orig_position = imp.position

    # Expected per-frame composite RGB via composite_image.get_image_rgb
    expected_frames = []
    for t in range(1, 4):
        imp.set_position(2, 1, t)
        packed = composite_image.get_image_rgb(imp)
        rgb = np.stack([
            ((packed >> 16) & 0xFF).astype(np.uint8),
            ((packed >> 8) & 0xFF).astype(np.uint8),
            (packed & 0xFF).astype(np.uint8),
        ], axis=-1)
        expected_frames.append(rgb)
    imp.set_position(*orig_position)

    # PNG export of 2-channel composite
    p_png = tmp_path / "comp_png.avi"
    aw.AVI_Writer().write_image(imp, str(p_png), aw.PNG_COMPRESSION, 90)
    assert imp.position == orig_position, "original (c, z, t) position must be restored"
    info_png = _parse_avi(p_png.read_bytes())
    assert info_png["total_frames"] == 3
    assert info_png["bi_bit_count"] == 24
    assert info_png["bi_compression"] == aw.PNG_COMPRESSION
    for t, (fourcc, payload, _off) in enumerate(info_png["frames"]):
        assert fourcc == b"00dc"
        decoded = np.asarray(Image.open(io.BytesIO(payload)))
        assert np.array_equal(decoded, expected_frames[t])
        # Verify both channels are blended (overlap quadrant has R > 0 and G > 0)
        assert decoded[8, 2, 0] > 0 and decoded[8, 2, 1] > 0

    # JPEG export of 2-channel composite
    p_jpg = tmp_path / "comp_jpg.avi"
    aw.AVI_Writer().write_image(imp, str(p_jpg), aw.JPEG_COMPRESSION, 95)
    assert imp.position == orig_position
    info_jpg = _parse_avi(p_jpg.read_bytes())
    assert info_jpg["total_frames"] == 3
    for t, (fourcc, payload, _off) in enumerate(info_jpg["frames"]):
        assert fourcc == b"00dc"
        decoded = np.asarray(Image.open(io.BytesIO(payload)), dtype=np.int16)
        assert np.abs(decoded - expected_frames[t].astype(np.int16)).mean() < 10.0

    # Uncompressed export of 2-channel composite
    p_none = tmp_path / "comp_none.avi"
    aw.AVI_Writer().write_image(imp, str(p_none), aw.NO_COMPRESSION, 90)
    assert imp.position == orig_position
    info_none = _parse_avi(p_none.read_bytes())
    assert info_none["total_frames"] == 3
    assert info_none["bi_bit_count"] == 24
    read_back = avi_reader.AVI_Reader().make_stack(str(p_none), 1, 0, False, False, False)
    assert read_back.size() == 3
    for t in range(3):
        px = read_back.get_processor(t + 1).pixels
        rgb_back = np.stack([
            ((px >> 16) & 0xFF).astype(np.uint8),
            ((px >> 8) & 0xFF).astype(np.uint8),
            (px & 0xFF).astype(np.uint8),
        ], axis=-1)
        assert np.array_equal(rgb_back, expected_frames[t])


def test_composite_with_overlay_non_destructive_export(tmp_path):
    imp = _make_two_channel_composite(frames=2, h=16, w=16, mode=composite_image.COMPOSITE)
    raw_before = imp.planes.plane(0, 0, 0).copy()
    roi_all = Roi(2, 2, 6, 6)
    roi_frame2 = Roi(11, 11, 4, 4)
    roi_frame2.set_position(1, 1, 2)
    imp.overlay = [roi_all, roi_frame2]

    p_png = tmp_path / "comp_ovl_png.avi"
    aw.AVI_Writer().write_image(imp, str(p_png), aw.PNG_COMPRESSION, 90)
    info = _parse_avi(p_png.read_bytes())
    assert info["total_frames"] == 2
    assert info["bi_bit_count"] == 24

    frame1 = np.asarray(Image.open(io.BytesIO(info["frames"][0][1])))
    frame2 = np.asarray(Image.open(io.BytesIO(info["frames"][1][1])))

    # Overlay yellow border (255, 255, 0) appears on both frames for roi_all at (2, 2)
    assert tuple(frame1[2, 2]) == (255, 255, 0)
    assert tuple(frame2[2, 2]) == (255, 255, 0)
    # Frame-specific roi_frame2 appears ONLY on frame 2 at (11, 11), not frame 1
    assert tuple(frame1[11, 11]) != (255, 255, 0)
    assert tuple(frame2[11, 11]) == (255, 255, 0)
    # Both channels still rendered underneath (overlap quadrant has R > 0 and G > 0)
    assert frame1[12, 4, 0] > 0 and frame1[12, 4, 1] > 0
    # Non-destructive: source pixels and overlay list remain intact
    assert np.array_equal(imp.planes.plane(0, 0, 0), raw_before)
    assert len(imp.overlay) == 2


def test_plain_stack_with_slice_specific_overlay_non_destructive(tmp_path):
    arr = np.full((3, 1, 1, 14, 14), 40, dtype=np.uint8)
    imp = ImagePlus.from_array("ovl_stack", arr, image_type=GRAY8)
    r1 = Roi(1, 1, 4, 4)
    r1.set_position(2)  # slice 2 only
    imp.overlay = [r1]

    p_png = tmp_path / "stack_ovl_png.avi"
    aw.AVI_Writer().write_image(imp, str(p_png), aw.PNG_COMPRESSION, 90)
    info = _parse_avi(p_png.read_bytes())
    assert info["total_frames"] == 3
    assert info["bi_bit_count"] == 24

    f1 = np.asarray(Image.open(io.BytesIO(info["frames"][0][1])))
    f2 = np.asarray(Image.open(io.BytesIO(info["frames"][1][1])))
    f3 = np.asarray(Image.open(io.BytesIO(info["frames"][2][1])))
    assert tuple(f1[1, 1]) == (40, 40, 40)
    assert tuple(f2[1, 1]) == (255, 255, 0)
    assert tuple(f3[1, 1]) == (40, 40, 40)
    assert np.all(imp.planes.plane(0, 0, 0) == 40)


def test_non_composite_hyperstack_saves_along_longest_axis_and_restores_position(tmp_path):
    # 1 channel, 2 z-slices, 3 t-frames -> is_hyperstack=True, is_composite=False -> z_dim=3, bpp=1
    arr = np.zeros((3, 2, 1, 8, 8), dtype=np.uint8)
    for t in range(3):
        for z in range(2):
            arr[t, z, 0] = (t + 1) * 40 + z * 10
    imp = ImagePlus.from_array("hs_gray", arr, image_type=GRAY8)
    imp.set_dimensions(1, 2, 3)
    imp.set_position(1, 2, 1)  # z=2, t=1
    assert imp.is_hyperstack() and not imp.composite

    p_png = tmp_path / "hs_png.avi"
    aw.AVI_Writer().write_image(imp, str(p_png), aw.PNG_COMPRESSION, 90)
    assert imp.position == (1, 2, 1)
    info = _parse_avi(p_png.read_bytes())
    assert info["total_frames"] == 3
    assert info["bi_bit_count"] == 8
    for t in range(3):
        decoded = np.asarray(Image.open(io.BytesIO(info["frames"][t][1])))
        assert np.all(decoded == (t + 1) * 40 + 10)


# ---------------------------------------------------------------------------
# 3. Macro Dispatch & Executer Integration
# ---------------------------------------------------------------------------

def test_macro_run_avi_png_dispatch_and_executer_built(tmp_path):
    assert aw.BUILT_LABELS == ("AVI... ",)
    assert executer.is_built(aw.AVI_Writer, "AVI... ")

    imp = _make_two_channel_composite(frames=2, h=12, w=12, mode=composite_image.COMPOSITE)
    imp.overlay = [Roi(2, 2, 4, 4)]
    WindowManager.set_current_image(imp)

    out_path = tmp_path / "macro_out.avi"
    script = f'run("AVI... ", "compression=PNG frame=10 save=[{out_path.as_posix()}]");\n'
    Macro_Runner().run_macro(script, "")

    assert out_path.exists()
    info = _parse_avi(out_path.read_bytes())
    assert info["bi_compression"] == aw.PNG_COMPRESSION
    assert info["dw_rate"] == 10
    assert info["micro_sec_per_frame"] == 100_000
    assert info["total_frames"] == 2
    assert info["bi_bit_count"] == 24
    assert imp.calibration.fps == 10.0

    for _fourcc, payload, _off in info["frames"]:
        decoded = np.asarray(Image.open(io.BytesIO(payload)))
        assert decoded.shape == (12, 12, 3)
        assert tuple(decoded[2, 2]) == (255, 255, 0)
