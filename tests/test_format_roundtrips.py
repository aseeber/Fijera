"""Roundtrip tests for Batch 5 B5-9 formats: single-slice GIF, GIF/BMP/FITS openers.

Covers workflow steps 9.14 (single-slice GifWriter), 9.15 (GIF open), 9.17 (BMP
write + open), and 9.21 (FITS write + FITS_Reader open).
"""
from __future__ import annotations

import gzip
import pathlib
import struct

import numpy as np
import pytest

from pyfiji.ij1 import (
    calibration as cal_mod,
    file_info as fi_mod,
    file_saver,
    fits_reader,
    gif_writer,
    opener,
)
from pyfiji.ij1.color_processor import pack_rgb
from pyfiji.ij1.image_plus import COLOR_256, COLOR_RGB, GRAY16, GRAY32, GRAY8, ImagePlus
from pyfiji.ij1.lut import Lut
from pyfiji.ij1.roi import Roi


def _ramp_u8(h: int = 48, w: int = 64) -> np.ndarray:
    return (np.arange(h * w) % 256).astype(np.uint8).reshape(h, w)


def _custom_palette() -> np.ndarray:
    idx = np.arange(256, dtype=np.int32)
    pal = np.zeros((256, 3), dtype=np.uint8)
    pal[:, 0] = idx
    pal[:, 1] = (idx * 3) % 256
    pal[:, 2] = 255 - idx
    return pal


def _fits_card(key: str, value: str | int | float | None = None) -> bytes:
    if value is None:
        return key.ljust(80)[:80].encode("ascii")
    if isinstance(value, bool):
        val_str = "                   T" if value else "                   F"
    elif isinstance(value, str):
        val_str = value
    else:
        val_str = str(value).rjust(20)
    card = f"{key:<8}= {val_str}".ljust(80)[:80]
    return card.encode("ascii")


def _build_fits_bytes(cards: list[bytes], payload: bytes) -> bytes:
    header = b"".join(cards)
    rem = len(header) % 2880
    if rem:
        header += b" " * (2880 - rem)
    return header + payload


# --------------------------------------------------------------------------
# GIF (steps 9.14 + 9.15)
# --------------------------------------------------------------------------
class TestGifRoundtrip:
    def test_single_slice_gray8_ramp_roundtrip(self, tmp_path: pathlib.Path) -> None:
        arr = _ramp_u8(48, 64)
        imp = ImagePlus.from_array("ramp", arr, image_type=GRAY8)
        out = tmp_path / "ramp.gif"

        file_saver.FileSaver(imp).save_as_gif(str(out))
        reopened = opener.open_image(out)

        assert reopened is not None
        assert reopened.image_type == GRAY8
        assert reopened.bit_depth() == 8
        assert reopened.stack_size() == 1
        assert np.array_equal(reopened.plane(), arr)
        assert reopened.file_info.file_format == opener.FORMAT_GIF_OR_JPG

    def test_single_slice_sparse_indexed_lut_preserves_indices_and_palette(
        self, tmp_path: pathlib.Path
    ) -> None:
        arr = np.array([[0, 10, 200], [5, 42, 255]], dtype=np.uint8)
        pal = _custom_palette()
        imp = ImagePlus.from_array(
            "indexed", arr, image_type=COLOR_256, luts=[Lut(pal)]
        )
        out = tmp_path / "indexed.gif"

        gif_writer.GifWriter().run(imp, str(out))
        reopened = opener.open_image(out)

        assert reopened is not None
        assert reopened.image_type == GRAY8
        assert np.array_equal(reopened.plane(), arr)
        assert np.array_equal(np.asarray(reopened.luts[0].palette, dtype=np.uint8), pal)

    def test_single_slice_rgb_roundtrip(self, tmp_path: pathlib.Path) -> None:
        rgb = np.array(
            [
                [[255, 0, 0], [0, 255, 0], [0, 0, 255]],
                [[255, 255, 0], [0, 255, 255], [120, 60, 30]],
            ],
            dtype=np.uint8,
        )
        packed = pack_rgb(rgb)
        imp = ImagePlus.from_array("rgb", packed, image_type=COLOR_RGB)
        out = tmp_path / "rgb.gif"

        file_saver.FileSaver(imp).save_as_gif(str(out))
        reopened = opener.open_image(out)

        assert reopened is not None
        assert reopened.stack_size() == 1
        # Single-frame quantized GIF opens as indexed GRAY8 with palette LUT.
        pal = np.asarray(reopened.luts[0].palette, dtype=np.uint8)
        reconstructed_rgb = pal[np.asarray(reopened.plane(), dtype=np.uint8)]
        assert np.array_equal(reconstructed_rgb, rgb)

    def test_single_slice_transparent_index_and_overlay(
        self, tmp_path: pathlib.Path
    ) -> None:
        arr = _ramp_u8(16, 16)
        imp = ImagePlus.from_array("trans", arr, image_type=GRAY8)
        gw = gif_writer.GifWriter()
        gw.transparent_index = 7
        out_trans = tmp_path / "trans.gif"
        gw.run(imp, str(out_trans))
        reopened = opener.open_image(out_trans)
        assert reopened is not None
        assert np.array_equal(reopened.plane(), arr)

        imp_ovl = ImagePlus.from_array("ovl", arr.copy(), image_type=GRAY8)
        imp_ovl.set_overlay([Roi(2, 2, 6, 6)])
        out_ovl = tmp_path / "ovl.gif"
        gif_writer.GifWriter().run(imp_ovl, str(out_ovl))
        reopened_ovl = opener.open_image(out_ovl)
        assert reopened_ovl is not None
        assert reopened_ovl.width == 16 and reopened_ovl.height == 16

    def test_multi_slice_gray_and_rgb_gif_stack_roundtrip(
        self, tmp_path: pathlib.Path
    ) -> None:
        s0 = _ramp_u8(12, 16)
        s1 = ((_ramp_u8(12, 16).astype(np.int32) + 37) % 256).astype(np.uint8)
        imp_gray = ImagePlus.from_array("gstack", np.stack([s0, s1]), image_type=GRAY8)
        out_gray = tmp_path / "gstack.gif"
        file_saver.FileSaver(imp_gray).save_as_gif(str(out_gray))
        reopened_gray = opener.open_image(out_gray)
        assert reopened_gray is not None
        assert reopened_gray.image_type == GRAY8
        assert reopened_gray.stack_size() == 2
        assert np.array_equal(reopened_gray.planes.plane(0, 0, 0), s0)
        assert np.array_equal(reopened_gray.planes.plane(0, 1, 0), s1)

        rgb0 = np.full((12, 16, 3), [200, 30, 10], dtype=np.uint8)
        rgb1 = np.full((12, 16, 3), [10, 40, 220], dtype=np.uint8)
        imp_rgb = ImagePlus.from_array(
            "rgbstack", np.stack([pack_rgb(rgb0), pack_rgb(rgb1)]), image_type=COLOR_RGB
        )
        out_rgb = tmp_path / "rgbstack.gif"
        file_saver.FileSaver(imp_rgb).save_as_gif(str(out_rgb))
        reopened_rgb = opener.open_image(out_rgb)
        assert reopened_rgb is not None
        assert reopened_rgb.image_type == COLOR_RGB
        assert reopened_rgb.stack_size() == 2


# --------------------------------------------------------------------------
# BMP (step 9.17)
# --------------------------------------------------------------------------
class TestBmpRoundtrip:
    @pytest.mark.parametrize("shape", [(48, 64), (31, 47)])
    def test_gray8_bmp_roundtrip(
        self, tmp_path: pathlib.Path, shape: tuple[int, int]
    ) -> None:
        arr = _ramp_u8(*shape)
        imp = ImagePlus.from_array("bmp8", arr, image_type=GRAY8)
        out = tmp_path / f"bmp_{shape[1]}.bmp"

        file_saver.FileSaver(imp).save_as_bmp(str(out))
        reopened = opener.open_image(out)

        assert reopened is not None
        assert reopened.image_type == GRAY8
        assert reopened.bit_depth() == 8
        assert np.array_equal(reopened.plane(), arr)
        assert reopened.file_info.file_format == opener.FORMAT_BMP

    def test_indexed_lut_bmp_roundtrip(self, tmp_path: pathlib.Path) -> None:
        arr = _ramp_u8(20, 25)
        pal = _custom_palette()
        imp = ImagePlus.from_array(
            "bmp_lut", arr, image_type=COLOR_256, luts=[Lut(pal)]
        )
        out = tmp_path / "bmp_lut.bmp"

        file_saver.FileSaver(imp).save_as_bmp(str(out))
        reopened = opener.open_image(out)

        assert reopened is not None
        assert reopened.image_type == GRAY8
        assert np.array_equal(reopened.plane(), arr)
        assert np.array_equal(np.asarray(reopened.luts[0].palette, dtype=np.uint8), pal)

    @pytest.mark.parametrize("shape", [(24, 32), (17, 19)])
    def test_rgb24_bmp_roundtrip(
        self, tmp_path: pathlib.Path, shape: tuple[int, int]
    ) -> None:
        h, w = shape
        r = _ramp_u8(h, w)
        g = ((r.astype(np.int32) * 3) % 256).astype(np.uint8)
        b = (255 - r).astype(np.uint8)
        packed = pack_rgb(np.stack([r, g, b], axis=-1))
        imp = ImagePlus.from_array("bmp24", packed, image_type=COLOR_RGB)
        out = tmp_path / f"bmp24_{w}.bmp"

        file_saver.FileSaver(imp).save_as_bmp(str(out))
        reopened = opener.open_image(out)

        assert reopened is not None
        assert reopened.image_type == COLOR_RGB
        assert reopened.bit_depth() == 24
        assert np.array_equal(reopened.plane(), packed)
        assert reopened.file_info.file_format == opener.FORMAT_BMP


# --------------------------------------------------------------------------
# FITS (step 9.21)
# --------------------------------------------------------------------------
class TestFitsRoundtrip:
    def test_gray8_fits_roundtrip(self, tmp_path: pathlib.Path) -> None:
        arr = _ramp_u8(48, 64)
        imp = ImagePlus.from_array("f8", arr, image_type=GRAY8)
        out = tmp_path / "f8.fits"

        file_saver.FileSaver(imp).save_as_fits(str(out))
        reopened = opener.open_image(out)

        assert reopened is not None
        assert reopened.image_type == GRAY8
        assert reopened.bit_depth() == 8
        assert np.array_equal(reopened.plane(), arr)
        assert reopened.file_info.file_format == opener.FORMAT_FITS
        assert reopened.info is not None and "BITPIX" in reopened.info

    def test_gray16_fits_roundtrip_clears_signed_calibration(
        self, tmp_path: pathlib.Path
    ) -> None:
        arr = (np.arange(48 * 64, dtype=np.uint32) * 21).astype(np.uint16).reshape(48, 64)
        imp = ImagePlus.from_array("f16", arr, image_type=GRAY16)
        out = tmp_path / "f16.fits"

        file_saver.FileSaver(imp).save_as_fits(str(out))
        reopened = opener.open_image(out)

        assert reopened is not None
        assert reopened.image_type == GRAY16
        assert reopened.bit_depth() == 16
        assert np.array_equal(reopened.plane(), arr)
        assert reopened.calibration.function == cal_mod.NONE
        assert not reopened.calibration.is_signed_16bit()

    def test_gray32_float_fits_roundtrip(self, tmp_path: pathlib.Path) -> None:
        arr = np.linspace(-125.5, 987.25, 48 * 64, dtype=np.float32).reshape(48, 64)
        imp = ImagePlus.from_array("f32", arr, image_type=GRAY32)
        out = tmp_path / "f32.fits"

        file_saver.FileSaver(imp).save_as_fits(str(out))
        reopened = opener.open_image(out)

        assert reopened is not None
        assert reopened.image_type == GRAY32
        assert reopened.bit_depth() == 32
        assert reopened.plane().dtype == np.float32
        assert np.array_equal(reopened.plane(), arr)

    def test_fits_signed16_without_bzero_keeps_signed_calibration(
        self, tmp_path: pathlib.Path
    ) -> None:
        logical = np.array([[-100, 0], [500, 32767]], dtype=np.int16)
        # Stored bottom-up in FITS.
        payload = np.ascontiguousarray(logical[::-1], dtype=">i2").tobytes()
        cards = [
            _fits_card("SIMPLE", True),
            _fits_card("BITPIX", 16),
            _fits_card("NAXIS", 2),
            _fits_card("NAXIS1", 2),
            _fits_card("NAXIS2", 2),
            _fits_card("END"),
        ]
        out = tmp_path / "signed16.fits"
        out.write_bytes(_build_fits_bytes(cards, payload))

        reopened = opener.open_image(out)
        assert reopened is not None
        assert reopened.image_type == GRAY16
        expected_u16 = (logical.astype(np.int32) + 32768).astype(np.uint16)
        assert np.array_equal(reopened.plane(), expected_u16)
        assert reopened.calibration.is_signed_16bit()

    def test_fits_int32_float64_multislice_and_gzip(
        self, tmp_path: pathlib.Path
    ) -> None:
        # 32-bit int stack (NAXIS3 = 2)
        s0 = np.array([[10, -20], [30, 40]], dtype=np.int32)
        s1 = np.array([[-5, 100], [200, -300]], dtype=np.int32)
        payload32 = (
            np.ascontiguousarray(s0[::-1], dtype=">i4").tobytes()
            + np.ascontiguousarray(s1[::-1], dtype=">i4").tobytes()
        )
        cards32 = [
            _fits_card("SIMPLE", True),
            _fits_card("BITPIX", 32),
            _fits_card("NAXIS", 3),
            _fits_card("NAXIS1", 2),
            _fits_card("NAXIS2", 2),
            _fits_card("NAXIS3", 2),
            _fits_card("CDELT1", 0.5),
            _fits_card("CDELT2", 0.5),
            _fits_card("CDELT3", 2.0),
            _fits_card("CTYPE1", "um"),
            _fits_card("END"),
        ]
        p32 = tmp_path / "stack32.fits"
        p32.write_bytes(_build_fits_bytes(cards32, payload32))
        imp32 = opener.open_image(p32)
        assert imp32 is not None
        assert imp32.image_type == GRAY32
        assert imp32.stack_size() == 2
        assert np.array_equal(imp32.planes.plane(0, 0, 0), s0.astype(np.float32))
        assert np.array_equal(imp32.planes.plane(0, 1, 0), s1.astype(np.float32))
        assert imp32.calibration.pixel_width == 0.5
        assert imp32.calibration.pixel_depth == 2.0

        # 64-bit float gzipped (.fits.gz)
        f64 = np.array([[1.25, -2.5], [3.75, 4.5]], dtype=np.float64)
        cards64 = [
            _fits_card("SIMPLE", True),
            _fits_card("BITPIX", -64),
            _fits_card("NAXIS", 2),
            _fits_card("NAXIS1", 2),
            _fits_card("NAXIS2", 2),
            _fits_card("END"),
        ]
        raw64 = _build_fits_bytes(
            cards64, np.ascontiguousarray(f64[::-1], dtype=">f8").tobytes()
        )
        pgz = tmp_path / "double64.fits.gz"
        with gzip.open(pgz, "wb") as gz:
            gz.write(raw64)

        assert opener.get_file_type(pgz) == opener.FITS
        imp64 = opener.open_image(pgz)
        assert imp64 is not None
        assert imp64.image_type == GRAY32
        assert np.array_equal(imp64.plane(), f64.astype(np.float32))

    def test_fits_flip_flag_and_invalid_header(self, tmp_path: pathlib.Path) -> None:
        arr = np.array([[1, 2], [3, 4]], dtype=np.uint8)
        out = tmp_path / "flip.fits"
        file_saver.FileSaver(
            ImagePlus.from_array("fl", arr, image_type=GRAY8)
        ).save_as_fits(str(out))

        fits_reader.FITS_Reader.set_flip_images(False)
        try:
            unflipped = opener.open_image(out)
            assert unflipped is not None
            assert np.array_equal(unflipped.plane(), arr[::-1])
        finally:
            fits_reader.FITS_Reader.set_flip_images(True)

        bad = tmp_path / "bad.fits"
        bad.write_bytes(b"NOTAFITS" * 20)
        assert fits_reader.run(bad) is None

    def test_opener_transcribed_types_and_open_temp_image(
        self, tmp_path: pathlib.Path
    ) -> None:
        for fmt in (opener.GIF, opener.BMP, opener.FITS):
            assert fmt in opener.TRANSCRIBED_TYPES

        arr = _ramp_u8(10, 12)
        imp = ImagePlus.from_array("tmp", arr, image_type=GRAY8)
        fs = file_saver.FileSaver(imp)
        for ext, save_fn in (
            (".gif", fs.save_as_gif),
            (".bmp", fs.save_as_bmp),
            (".fits", fs.save_as_fits),
        ):
            name = f"sample{ext}"
            save_fn(str(tmp_path / name))
            opened = opener.open_temp_image(str(tmp_path), name)
            assert opened is not None
            assert np.array_equal(opened.plane(), arr)
