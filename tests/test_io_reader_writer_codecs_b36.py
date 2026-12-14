"""Tests for Batch 36 B36-2: FileInfo strip fields, ImageReader codecs/strips,
FileOpener URL/RandomAccessStream/RGB48/plot, FolderOpener mixed bit-depth,
ImageWriter coverage, ZipOutputStream STORED, and LutLoader URL binary LUT."""
from __future__ import annotations

import io
import struct
import zipfile
import zlib

import numpy as np
import pytest

from pyfiji.ij1 import (
    composite_image,
    file_info as fi_mod,
    file_opener,
    folder_opener as fo_mod,
    image_writer,
    lut_loader,
    plot as plot_mod,
    tiff_encoder,
    zip_output_stream as zos,
)
from pyfiji.ij1.file_info import FileInfo
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY32, ImagePlus
from pyfiji.ij1.image_reader import ImageReader, RandomAccessStream

# ---------------------------------------------------------------------------
# Helpers: TIFF LZW encoder, PackBits encoder, minimal Java ObjectOutputStream
# ---------------------------------------------------------------------------

def _tiff_lzw_encode(data: bytes) -> bytes:
    """Encode `data` using TIFF 6.0 MSB-first LZW (9..12 bits, CLEAR=256, EOI=257)."""
    bits: list[int] = []

    def emit(code: int, width: int) -> None:
        for shift in range(width - 1, -1, -1):
            bits.append((code >> shift) & 1)

    table = {bytes((i,)): i for i in range(256)}
    next_code = 258
    width = 9
    emit(256, width)  # CLEAR_CODE
    omega = b""
    for b in data:
        k = bytes((b,))
        ok = omega + k
        if ok in table:
            omega = ok
        else:
            emit(table[omega], width)
            if next_code < 4096:
                table[ok] = next_code
                next_code += 1
                # Note ImageReader checks nextSymbol == 511/1023/2047 after increment
                if next_code == 511:
                    width = 10
                elif next_code == 1023:
                    width = 11
                elif next_code == 2047:
                    width = 12
                elif next_code == 4094:
                    emit(256, width)
                    table = {bytes((i,)): i for i in range(256)}
                    next_code = 258
                    width = 9
            omega = k
    if omega:
        emit(table[omega], width)
    emit(257, width)  # EOI_CODE
    while len(bits) % 8 != 0:
        bits.append(0)
    out = bytearray()
    for i in range(0, len(bits), 8):
        byte = 0
        for b in bits[i:i + 8]:
            byte = (byte << 1) | b
        out.append(byte)
    return bytes(out)


def _packbits_encode(data: bytes) -> bytes:
    out = bytearray()
    i = 0
    n = len(data)
    while i < n:
        # Check for run of >= 2 identical bytes
        run = 1
        while i + run < n and run < 128 and data[i + run] == data[i]:
            run += 1
        if run >= 2:
            out.append((-(run - 1)) & 0xFF)
            out.append(data[i])
            i += run
        else:
            start = i
            lit = 0
            while i < n and lit < 128:
                if i + 1 < n and data[i] == data[i + 1]:
                    break
                i += 1
                lit += 1
            out.append(lit - 1)
            out.extend(data[start:start + lit])
    return bytes(out)


def _build_serialized_plot_bytes(*, legacy_type_8: bool = False) -> bytes:
    """Construct a valid Java ObjectOutputStream payload for `Plot(imp, InputStream)`."""
    out = bytearray(struct.pack(">HH", 0xACED, 5))

    def write_utf(s: str) -> None:
        b = s.encode("utf-8")
        out.extend(struct.pack(">H", len(b)))
        out.extend(b)

    # ClassDesc helper (always emits a fresh TC_CLASSDESC or TC_NULL)
    def write_class_desc(name: str, suid: int, flags: int, fields: list[tuple[str, str, str | None]]):
        out.append(0x72)  # TC_CLASSDESC
        write_utf(name)
        out.extend(struct.pack(">qBH", suid, flags, len(fields)))
        for tcode, fname, ftype in fields:
            out.extend(tcode.encode("ascii"))
            write_utf(fname)
            if tcode in ("L", "["):
                out.append(0x74)  # TC_STRING
                write_utf(ftype)
        out.append(0x78)  # TC_ENDBLOCKDATA (classAnnotation)
        out.append(0x70)  # TC_NULL (superClassDesc)

    def write_color(rgb: tuple[int, int, int]) -> None:
        argb = (0xFF << 24) | (rgb[0] << 16) | (rgb[1] << 8) | rgb[2]
        out.append(0x73)  # TC_OBJECT
        write_class_desc("java.awt.Color", 118526816881161077, 0x02, [
            ("F", "falpha", None),
            ("I", "value", None),
            ("[", "frgbvalue", "[F"),
            ("[", "fvalue", "[F"),
            ("L", "cs", "Ljava/awt/color/ColorSpace;"),
        ])
        out.extend(struct.pack(">fI", 0.0, argb))
        out.extend(bytes([0x70, 0x70, 0x70]))  # frgbvalue, fvalue, cs = null

    def write_float_array(vals: list[float] | None) -> None:
        if vals is None:
            out.append(0x70)
            return
        out.append(0x75)  # TC_ARRAY
        write_class_desc("[F", 0, 0x02, [])
        out.extend(struct.pack(">i", len(vals)))
        out.extend(struct.pack(f">{len(vals)}f", *vals))

    def write_double_array(vals: list[float] | None) -> None:
        if vals is None:
            out.append(0x70)
            return
        out.append(0x75)  # TC_ARRAY
        write_class_desc("[D", 0, 0x02, [])
        out.extend(struct.pack(">i", len(vals)))
        out.extend(struct.pack(f">{len(vals)}d", *vals))

    def write_str(s: str | None) -> None:
        if s is None:
            out.append(0x70)
        else:
            out.append(0x74)
            write_utf(s)

    po_fields = [
        ("F", "fontSize", None),
        ("I", "flags", None),
        ("I", "justification", None),
        ("F", "lineWidth", None),
        ("I", "shape", None),
        ("I", "step", None),
        ("I", "type", None),
        ("D", "x", None),
        ("D", "xEnd", None),
        ("D", "y", None),
        ("D", "yEnd", None),
        ("L", "color", "Ljava/awt/Color;"),
        ("L", "color2", "Ljava/awt/Color;"),
        ("L", "fontFamily", "Ljava/lang/String;"),
        ("L", "label", "Ljava/lang/String;"),
        ("L", "macroCode", "Ljava/lang/String;"),
        ("L", "options", "Ljava/lang/String;"),
        ("L", "shapeData", "Ljava/util/ArrayList;"),
        ("L", "shapeType", "Ljava/lang/String;"),
        ("[", "xEValues", "[F"),
        ("[", "xValues", "[F"),
        ("[", "yEValues", "[F"),
        ("[", "yValues", "[F"),
    ]

    def write_plot_object(
        *,
        obj_type: int,
        label: str | None = None,
        x_vals: list[float] | None = None,
        y_vals: list[float] | None = None,
        color: tuple[int, int, int] = (0, 0, 0),
        shape: int = 2,
        line_width: float = 1.0,
        font_family: str | None = None,
        font_size: float = 0.0,
    ) -> None:
        out.append(0x73)  # TC_OBJECT
        write_class_desc("ij.gui.PlotObject", 1, 0x02, po_fields)
        out.extend(struct.pack(
            ">fIIfIIIdddd",
            font_size, 0, 0, line_width, shape, 0, obj_type, 0.0, 0.0, 0.0, 0.0,
        ))
        write_color(color)
        out.append(0x70)  # color2 = null
        write_str(font_family)
        write_str(label)
        write_str(None)   # macroCode
        write_str(None)   # options
        out.append(0x70)  # shapeData
        write_str(None)   # shapeType
        write_float_array(None)
        write_float_array(x_vals)
        write_float_array(None)
        write_float_array(y_vals)

    # Object 1: PlotProperties
    out.append(0x73)  # TC_OBJECT
    write_class_desc("ij.gui.PlotProperties", 1, 0x02, [
        ("Z", "antialiasedText", None),
        ("I", "axisFlags", None),
        ("I", "height", None),
        ("Z", "isFrozen", None),
        ("I", "width", None),
        ("L", "frame", "Lij/gui/PlotObject;"),
        ("L", "legend", "Lij/gui/PlotObject;"),
        ("[", "rangeMinMax", "[D"),
        ("L", "xLabel", "Lij/gui/PlotObject;"),
        ("L", "yLabel", "Lij/gui/PlotObject;"),
    ])
    out.extend(struct.pack(">?II?I", True, plot_mod.DEFAULT_FLAGS, 240, False, 320))
    write_plot_object(
        obj_type=9 if legacy_type_8 else plot_mod.PlotObject.FRAME,
        line_width=1.0001,
        font_family="Arial",
        font_size=12.0,
    )
    out.append(0x70)  # legend = null
    write_double_array([0.0, 3.0, 0.0, 10.0])
    write_plot_object(
        obj_type=8 if legacy_type_8 else plot_mod.PlotObject.AXIS_LABEL,
        label="X Axis",
    )
    write_plot_object(
        obj_type=8 if legacy_type_8 else plot_mod.PlotObject.AXIS_LABEL,
        label="Y Axis",
    )

    # Object 2: Vector<PlotObject>
    out.append(0x73)  # TC_OBJECT
    write_class_desc("java.util.Vector", -2767605614048989439, 0x03, [
        ("I", "capacityIncrement", None),
        ("I", "elementCount", None),
        ("[", "elementData", "[Ljava/lang/Object;"),
    ])
    out.extend(struct.pack(">ii", 0, 1))
    out.append(0x75)  # TC_ARRAY Object[]
    write_class_desc("[Ljava/lang/Object;", 0, 0x02, [])
    out.extend(struct.pack(">i", 1))
    write_plot_object(
        obj_type=0 if legacy_type_8 else plot_mod.PlotObject.XY_DATA,
        x_vals=[0.0, 1.0, 2.0, 3.0],
        y_vals=[1.0, 4.0, 2.0, 9.0],
        color=(0, 0, 255),
    )
    out.append(0x78)  # TC_ENDBLOCKDATA for Vector
    return bytes(out)


# ---------------------------------------------------------------------------
# 1. FileInfo strip fields
# ---------------------------------------------------------------------------

def test_file_info_strip_fields_defaults_and_tiff_encoder_compatibility():
    fi = FileInfo()
    assert fi.strip_offsets is None
    assert fi.strip_lengths is None
    assert fi.rows_per_strip == 0

    fi2 = FileInfo(
        width=2,
        height=2,
        file_type=fi_mod.GRAY8,
        pixels=np.array([[1, 2], [3, 4]], dtype=np.uint8),
        strip_offsets=[8],
        strip_lengths=[4],
        rows_per_strip=2,
    )
    buf = io.BytesIO()
    tiff_encoder.TiffEncoder(fi2).write(buf)
    assert len(buf.getvalue()) > 8


# ---------------------------------------------------------------------------
# 2. ImageReader compressed readers, codecs, RandomAccessStream, RGB48, JPEG
# ---------------------------------------------------------------------------

def test_random_access_stream_seeks_across_non_seekable_blocks():
    class NonSeekableStream:
        def __init__(self, data: bytes):
            self._bio = io.BytesIO(data)

        def read(self, n: int = -1) -> bytes:
            return self._bio.read(n)

        def seekable(self) -> bool:
            return False

        def close(self) -> None:
            self._bio.close()

    payload = bytes(i % 251 for i in range(2500))
    with RandomAccessStream(NonSeekableStream(payload)) as ras:
        assert ras.seekable() is True
        assert ras.read(10) == payload[:10]
        assert ras.tell() == 10
        ras.seek(1500)
        assert ras.read(20) == payload[1500:1520]
        ras.seek(5)
        assert ras.read(5) == payload[5:10]
        ras.seek(-10, 2)
        assert ras.read() == payload[-10:]


@pytest.mark.parametrize("comp", [fi_mod.PACK_BITS, fi_mod.ZIP, fi_mod.ZIP_WITH_DIFFERENCING,
                                  fi_mod.LZW, fi_mod.LZW_WITH_DIFFERENCING])
def test_image_reader_compressed_8bit_strips_all_codecs(comp):
    w, h = 4, 4
    plane = np.arange(w * h, dtype=np.uint8).reshape(h, w)
    # 2 strips of 2 rows each
    strips_raw = [plane[:2].copy(), plane[2:].copy()]
    encoded = []
    for s in strips_raw:
        arr = s.copy()
        if comp in (fi_mod.LZW_WITH_DIFFERENCING, fi_mod.ZIP_WITH_DIFFERENCING):
            diff = arr.copy()
            diff[:, 1:] = (arr[:, 1:].astype(np.int16) - arr[:, :-1].astype(np.int16)) & 0xFF
            raw_bytes = diff.tobytes()
        else:
            raw_bytes = arr.tobytes()
        if comp == fi_mod.PACK_BITS:
            encoded.append(_packbits_encode(raw_bytes))
        elif comp in (fi_mod.ZIP, fi_mod.ZIP_WITH_DIFFERENCING):
            encoded.append(zlib.compress(raw_bytes))
        else:
            encoded.append(_tiff_lzw_encode(raw_bytes))

    # Place strips with a 5-byte gap and header offset 4
    stream_bytes = b"\xAA" * 4 + encoded[0] + b"\xBB" * 5 + encoded[1]
    off0 = 4
    off1 = 4 + len(encoded[0]) + 5
    fi = FileInfo(
        width=w,
        height=h,
        file_type=fi_mod.GRAY8,
        compression=comp,
        offset=off0,
        rows_per_strip=2,
        strip_offsets=[off0, off1],
        strip_lengths=[len(encoded[0]), len(encoded[1])],
    )
    reader = ImageReader(fi)
    out = reader.read_pixels(RandomAccessStream(io.BytesIO(stream_bytes)))
    assert np.array_equal(out.reshape(h, w), plane)


@pytest.mark.parametrize("intel", [False, True])
@pytest.mark.parametrize("signed", [False, True])
@pytest.mark.parametrize("comp", [fi_mod.ZIP, fi_mod.ZIP_WITH_DIFFERENCING, fi_mod.LZW])
def test_image_reader_compressed_16bit_strips(intel, signed, comp):
    w, h = 4, 2
    vals = np.array([[100, 120, 150, 200], [300, 310, 320, 330]], dtype=np.uint16)
    encoded_src = vals.copy()
    if comp == fi_mod.ZIP_WITH_DIFFERENCING:
        encoded_src[:, 1:] = (vals[:, 1:] - vals[:, :-1]).astype(np.uint16)
    dtype = "<u2" if intel else ">u2"
    raw = encoded_src.astype(dtype).tobytes()
    comp_bytes = zlib.compress(raw) if comp in (fi_mod.ZIP, fi_mod.ZIP_WITH_DIFFERENCING) else _tiff_lzw_encode(raw)

    fi = FileInfo(
        width=w,
        height=h,
        file_type=fi_mod.GRAY16_SIGNED if signed else fi_mod.GRAY16_UNSIGNED,
        intel_byte_order=intel,
        compression=comp,
        rows_per_strip=2,
        strip_offsets=[0],
        strip_lengths=[len(comp_bytes)],
    )
    out = ImageReader(fi).read_pixels(io.BytesIO(comp_bytes))
    expected = (vals + np.uint16(32768)) if signed else vals
    assert np.array_equal(out.reshape(h, w), expected)


@pytest.mark.parametrize("comp", [fi_mod.ZIP, fi_mod.ZIP_WITH_DIFFERENCING, fi_mod.LZW])
def test_image_reader_compressed_32bit_float_strips(comp):
    w, h = 4, 2
    vals = np.array([[1.0, 2.5, 4.0, 5.5], [10.0, 12.0, 14.0, 16.0]], dtype=np.float32)
    src = vals.copy()
    if comp == fi_mod.ZIP_WITH_DIFFERENCING:
        src[:, 1:] = vals[:, 1:] - vals[:, :-1]
    raw = src.astype(">f4").tobytes()
    comp_bytes = zlib.compress(raw) if comp in (fi_mod.ZIP, fi_mod.ZIP_WITH_DIFFERENCING) else _tiff_lzw_encode(raw)

    fi = FileInfo(
        width=w,
        height=h,
        file_type=fi_mod.GRAY32_FLOAT,
        intel_byte_order=False,
        compression=comp,
        rows_per_strip=2,
        strip_offsets=[0],
        strip_lengths=[len(comp_bytes)],
    )
    out = ImageReader(fi).read_pixels(io.BytesIO(comp_bytes))
    assert np.allclose(out.reshape(h, w), vals)


@pytest.mark.parametrize("comp", [fi_mod.ZIP, fi_mod.ZIP_WITH_DIFFERENCING, fi_mod.LZW, fi_mod.LZW_WITH_DIFFERENCING])
def test_image_reader_compressed_chunky_rgb_and_planar_rgb(comp):
    w, h = 3, 2
    rgb = np.array([
        [[10, 20, 30], [15, 25, 35], [20, 30, 40]],
        [[50, 60, 70], [55, 65, 75], [60, 70, 80]],
    ], dtype=np.uint8)
    src = rgb.copy()
    if comp in (fi_mod.ZIP_WITH_DIFFERENCING, fi_mod.LZW_WITH_DIFFERENCING):
        src[:, 1:, :] = (rgb[:, 1:, :].astype(np.int16) - rgb[:, :-1, :].astype(np.int16)) & 0xFF
    raw = src.tobytes()
    comp_bytes = zlib.compress(raw) if comp in (fi_mod.ZIP, fi_mod.ZIP_WITH_DIFFERENCING) else _tiff_lzw_encode(raw)
    fi = FileInfo(
        width=w,
        height=h,
        file_type=fi_mod.RGB,
        compression=comp,
        rows_per_strip=2,
        strip_offsets=[0],
        strip_lengths=[len(comp_bytes)],
    )
    out = ImageReader(fi).read_pixels(io.BytesIO(comp_bytes)).reshape(h, w)
    expected = (
        np.uint32(0xFF000000)
        | (rgb[..., 0].astype(np.uint32) << 16)
        | (rgb[..., 1].astype(np.uint32) << 8)
        | rgb[..., 2].astype(np.uint32)
    )
    assert np.array_equal(out, expected)

    # Planar RGB compressed (3 strips, one per channel)
    if comp in (fi_mod.ZIP, fi_mod.LZW):
        c_strips = [
            zlib.compress(rgb[..., c].tobytes()) if comp == fi_mod.ZIP else _tiff_lzw_encode(rgb[..., c].tobytes())
            for c in range(3)
        ]
        blob = b"".join(c_strips)
        offsets = [0, len(c_strips[0]), len(c_strips[0]) + len(c_strips[1])]
        fi_p = FileInfo(
            width=w,
            height=h,
            file_type=fi_mod.RGB_PLANAR,
            compression=comp,
            rows_per_strip=2,
            strip_offsets=offsets,
            strip_lengths=[len(s) for s in c_strips],
        )
        out_p = ImageReader(fi_p).read_pixels(io.BytesIO(blob)).reshape(h, w)
        assert np.array_equal(out_p, expected)


def test_image_reader_read_rgb48_uncompressed_and_compressed():
    w, h = 2, 2
    r = np.array([[100, 200], [300, 400]], dtype=np.uint16)
    g = np.array([[10, 20], [30, 40]], dtype=np.uint16)
    b = np.array([[5, 15], [25, 35]], dtype=np.uint16)
    interleaved = np.stack([r, g, b], axis=-1).astype("<u2").tobytes()
    fi = FileInfo(
        width=w,
        height=h,
        file_type=fi_mod.RGB48,
        intel_byte_order=True,
        strip_offsets=[0],
        strip_lengths=[len(interleaved)],
    )
    reader = ImageReader(fi)
    ch = reader.read_pixels(io.BytesIO(interleaved))
    assert len(ch) == 3
    assert np.array_equal(ch[0].reshape(h, w), r)
    assert np.array_equal(ch[1].reshape(h, w), g)
    assert np.array_equal(ch[2].reshape(h, w), b)
    assert reader.min == 5.0 and reader.max == 400.0

    # Compressed RGB48 (ZIP)
    z = zlib.compress(interleaved)
    fi_z = FileInfo(
        width=w,
        height=h,
        file_type=fi_mod.RGB48,
        intel_byte_order=True,
        compression=fi_mod.ZIP,
        strip_offsets=[0],
        strip_lengths=[len(z)],
    )
    ch_z = ImageReader(fi_z).read_pixels(io.BytesIO(z))
    assert np.array_equal(ch_z[0].reshape(h, w), r)

    # RGB48 with predictor raises OSError
    fi_pred = FileInfo(
        width=w, height=h, file_type=fi_mod.RGB48,
        compression=fi_mod.LZW_WITH_DIFFERENCING,
        strip_offsets=[0], strip_lengths=[1],
    )
    with pytest.raises(OSError, match="predictors"):
        ImageReader(fi_pred).read_compressed_rgb48(io.BytesIO(b"\x00"))


def test_image_reader_read_jpeg_arm():
    from PIL import Image

    arr = np.full((4, 4, 3), [120, 60, 200], dtype=np.uint8)
    buf = io.BytesIO()
    Image.fromarray(arr, mode="RGB").save(buf, format="JPEG", quality=100)
    fi = FileInfo(width=4, height=4, file_type=fi_mod.RGB, compression=fi_mod.JPEG)
    out = ImageReader(fi).read_pixels(io.BytesIO(buf.getvalue()))
    assert out is not None and out.shape == (16,) and out.dtype == np.uint32


# ---------------------------------------------------------------------------
# 3. FileOpener: URL stream, RandomAccessStream, RGB48, fi.plot
# ---------------------------------------------------------------------------

def test_file_opener_create_input_stream_url_and_random_access_stream(tmp_path):
    raw_file = tmp_path / "sample.raw"
    raw_file.write_bytes(bytes([10, 20, 30, 40]))
    fi_url = FileInfo(
        url=tmp_path.as_uri() + "/",
        file_name="sample.raw",
        width=2,
        height=2,
        file_type=fi_mod.GRAY8,
    )
    with file_opener.create_input_stream(fi_url) as stream:
        assert stream.read() == bytes([10, 20, 30, 40])

    # Open whole image from file:// URL
    imp = file_opener.FileOpener(fi_url).open(False)
    assert imp is not None
    assert list(imp.plane().reshape(-1)) == [10, 20, 30, 40]

    # Compression >= LZW wraps stream in RandomAccessStream
    fi_lzw = FileInfo(
        directory=str(tmp_path) + "/",
        file_name="sample.raw",
        width=2,
        height=2,
        file_type=fi_mod.GRAY8,
        compression=fi_mod.LZW,
    )
    with file_opener.create_input_stream(fi_lzw) as ras:
        assert isinstance(ras, RandomAccessStream)
        assert ras.seekable()


def test_file_opener_open_rgb48_and_plot_deserialization(tmp_path):
    w, h = 2, 2
    r = np.array([[100, 200], [300, 400]], dtype=np.uint16)
    g = np.array([[50, 150], [250, 350]], dtype=np.uint16)
    b = np.array([[10, 20], [30, 40]], dtype=np.uint16)
    interleaved = np.stack([r, g, b], axis=-1).astype(">u2").tobytes()
    raw_path = tmp_path / "rgb48.raw"
    raw_path.write_bytes(interleaved)

    fi = FileInfo(
        directory=str(tmp_path) + "/",
        file_name="rgb48.raw",
        width=w,
        height=h,
        file_type=fi_mod.RGB48,
        intel_byte_order=False,
        description="ImageJ=1.54p\nmode=color",
        strip_offsets=[0],
        strip_lengths=[len(interleaved)],
    )
    imp = file_opener.FileOpener(fi).open(False)
    assert imp is not None
    assert imp.composite is True
    assert imp.display_mode == composite_image.COLOR
    assert imp.n_channels == 3
    assert imp.slice_labels == ["Red", "Green", "Blue"]
    assert np.array_equal(imp.plane(1, 1, 1), r)
    assert np.array_equal(imp.plane(2, 1, 1), g)
    assert np.array_equal(imp.plane(3, 1, 1), b)
    assert imp.display_range() == (10.0, 400.0)

    # fi.plot deserialization (modern + legacy type=8)
    for legacy in (False, True):
        plot_bytes = _build_serialized_plot_bytes(legacy_type_8=legacy)
        p_path = tmp_path / f"plotted_{legacy}.raw"
        p_path.write_bytes(bytes([0] * 4))
        fi_plot = FileInfo(
            directory=str(tmp_path) + "/",
            file_name=p_path.name,
            width=2,
            height=2,
            file_type=fi_mod.GRAY8,
            plot=plot_bytes,
        )
        imp_plot = file_opener.FileOpener(fi_plot).open(False)
        restored = imp_plot.get_property(plot_mod.PROPERTY_KEY)
        assert isinstance(restored, plot_mod.Plot)
        assert len(restored.all_plot_objects) == 1
        assert restored.all_plot_objects[0].type == plot_mod.PlotObject.XY_DATA
        assert list(restored.all_plot_objects[0].y_values) == [1.0, 4.0, 2.0, 9.0]
        assert restored.pp.x_label.label == "X Axis"
        assert restored.pp.x_label.type == plot_mod.PlotObject.AXIS_LABEL


# ---------------------------------------------------------------------------
# 4. FolderOpener mixed bit-depth conversion
# ---------------------------------------------------------------------------

def test_folder_opener_mixed_bit_depth_and_target_type_conversion(tmp_path, monkeypatch):
    p8 = ImagePlus.from_array("a.tif", np.array([[10, 20], [30, 40]], dtype=np.uint8))
    p16 = ImagePlus.from_array("b.tif", np.array([[0, 65535], [32768, 16384]], dtype=np.uint16))
    p16.set_display_range(0, 65535)

    fo = fo_mod.FolderOpener()
    fo.directory = str(tmp_path) + "/"
    fo.directory_set = True
    fo.n_files = 2
    monkeypatch.setattr(fo_mod, "_listing", lambda _d: ["a.tif", "b.tif"])
    monkeypatch.setattr(fo, "_open", lambda name: p8 if name == "a.tif" else p16)
    out = fo.run(str(tmp_path))
    assert out is not None
    assert out.image_type == GRAY8
    assert out.stack_size() == 2
    assert np.array_equal(out.plane(1, 1, 1), p8.plane())
    assert out.plane(1, 2, 1).dtype == np.uint8
    assert int(out.plane(1, 2, 1)[0, 1]) == 255

    # Explicit target Type: RGB on 8-bit source
    fo_rgb = fo_mod.FolderOpener()
    fo_rgb.directory = str(tmp_path) + "/"
    fo_rgb.directory_set = True
    fo_rgb.bit_depth = 24
    fo_rgb.n_files = 1
    monkeypatch.setattr(fo_mod, "_listing", lambda _d: ["a.tif"])
    monkeypatch.setattr(fo_rgb, "_open", lambda _n: p8)
    out_rgb = fo_rgb.run(str(tmp_path))
    assert out_rgb.image_type == COLOR_RGB
    assert int(out_rgb.plane()[0, 0]) == 0xFF0A0A0A

    # DICOM 16-bit -> 32-bit promotion
    d1 = ImagePlus.from_array("d1.dcm", np.array([[32768, 32778]], dtype=np.uint16))
    d1.info = "0002,0000 7FE0,0010 Pixel Data"
    d2 = ImagePlus.from_array("d2.dcm", np.array([[100.5, -5.0]], dtype=np.float32))
    d2.info = "0002,0000 7FE0,0010 Pixel Data"
    fo_dcm = fo_mod.FolderOpener()
    fo_dcm.directory = str(tmp_path) + "/"
    fo_dcm.directory_set = True
    fo_dcm.sort_file_names = False
    fo_dcm.n_files = 2
    monkeypatch.setattr(fo_mod, "_listing", lambda _d: ["d1.dcm", "d2.dcm"])
    monkeypatch.setattr(fo_dcm, "_open", lambda n: d1 if n == "d1.dcm" else d2)
    out_dcm = fo_dcm.run(str(tmp_path))
    assert out_dcm.image_type == GRAY32
    assert np.allclose(out_dcm.plane(1, 1, 1), [[0.0, 10.0]])
    assert np.allclose(out_dcm.plane(1, 2, 1), [[100.5, -5.0]])


# ---------------------------------------------------------------------------
# 5. ImageWriter verification (all 7 ij1 switch arms + default refusal)
# ---------------------------------------------------------------------------

def test_image_writer_matches_ij1_switch_arms():
    # All 7 ImageWriter.java:279-318 arms write expected raw byte lengths
    planes_by_type = [
        (fi_mod.GRAY8, np.ones((2, 2), dtype=np.uint8), 4),
        (fi_mod.COLOR8, np.ones((2, 2), dtype=np.uint8), 4),
        (fi_mod.GRAY16_SIGNED, np.ones((2, 2), dtype=np.uint16), 8),
        (fi_mod.GRAY16_UNSIGNED, np.ones((2, 2), dtype=np.uint16), 8),
        (fi_mod.GRAY32_FLOAT, np.ones((2, 2), dtype=np.float32), 16),
        (fi_mod.RGB, np.full((2, 2), 0xFF010203, dtype=np.uint32), 12),
        (fi_mod.RGB48, [np.ones((2, 2), dtype=np.uint16)] * 3, 24),
    ]
    for ftype, px, expected_len in planes_by_type:
        fi = FileInfo(width=2, height=2, file_type=ftype, pixels=px)
        buf = io.BytesIO()
        image_writer.write(buf, fi)
        assert len(buf.getvalue()) == expected_len


# ---------------------------------------------------------------------------
# 6. ZipOutputStream STORED method
# ---------------------------------------------------------------------------

def test_zip_output_stream_stored_entry_header_and_zipfile_readback():
    payload1 = b"Hello ImageJ STORED entry!"
    payload2 = b"Second deflated entry " * 10
    buf = io.BytesIO()
    stream = zos.ZipOutputStream(buf)

    e1 = zos.ZipEntry("stored.txt")
    e1.method = zos.STORED
    e1.size = len(payload1)
    e1.crc = zlib.crc32(payload1) & 0xFFFFFFFF
    stream.put_next_entry(e1)
    stream.write(payload1)
    stream.close_entry()

    e2 = zos.ZipEntry("deflated.txt")
    stream.put_next_entry(e2)
    stream.write(payload2)
    stream.finish()

    raw = buf.getvalue()
    # Local header of first entry: signature, version=10, flag=EFS(0x800), method=0, time, crc, csize, size
    sig, ver, flag, method, _dos, crc, csize, size, nlen, elen = struct.unpack(
        "<IHHHIIIIHH", raw[:30]
    )
    assert sig == zos.LOCSIG
    assert ver == zos.VERSION_STORED == 10
    assert flag == zos.EFS
    assert not (flag & zos.HAS_DATA_DESCRIPTOR)
    assert method == zos.STORED
    assert crc == e1.crc
    assert csize == len(payload1)
    assert size == len(payload1)
    assert nlen == len(b"stored.txt") and elen == 0

    with zipfile.ZipFile(io.BytesIO(raw)) as zf:
        assert zf.testzip() is None
        assert zf.getinfo("stored.txt").compress_type == zipfile.ZIP_STORED
        assert zf.getinfo("deflated.txt").compress_type == zipfile.ZIP_DEFLATED
        assert zf.read("stored.txt") == payload1
        assert zf.read("deflated.txt") == payload2

    # Missing size/crc on STORED raises ValueError
    bad = zos.ZipEntry("bad.txt")
    bad.method = zos.STORED
    with pytest.raises(ValueError, match="missing size"):
        zos.ZipOutputStream(io.BytesIO()).put_next_entry(bad)

    # Past 4 GiB a data-descriptor entry is written, not refused: JDK 8u322 widens the
    # descriptor to two 8-byte sizes (measured; tests/test_zip_output_stream.py holds the hex)
    big = io.BytesIO()
    over = zos.ZipOutputStream(big)
    over.put_next_entry(zos.ZipEntry("big.tif"))
    over._uncompressed = zos.ZIP64_MAGICVAL + 1
    over.close_entry()
    sig, _crc, _csize, size = struct.unpack("<IIQQ", big.getvalue()[-24:])
    assert (sig, size) == (zos.EXTSIG, zos.ZIP64_MAGICVAL + 1)

    # An invalid method is the JDK's IllegalArgumentException, not a refusal
    with pytest.raises(ValueError, match="invalid compression method"):
        zos.ZipEntry("bad.tif").set_method(3)


# ---------------------------------------------------------------------------
# 7. LutLoader URL binary LUT stream
# ---------------------------------------------------------------------------

def test_lut_loader_open_binary_lut_from_url(tmp_path):
    # Raw 768-byte LUT over file:// URL
    reds = bytes(range(256))
    greens = bytes(reversed(range(256)))
    blues = bytes([42] * 256)
    raw_lut = tmp_path / "raw.lut"
    raw_lut.write_bytes(reds + greens + blues)

    loaded = lut_loader.open_lut(raw_lut.as_uri())
    assert loaded is not None
    assert list(loaded.palette[:, 0]) == list(reds)
    assert list(loaded.palette[:, 1]) == list(greens)
    assert list(loaded.palette[:, 2]) == list(blues)

    # NIH Image LUT ('ICOL' header + 16 colors interpolated to 256) over URL
    nih_lut = tmp_path / "nih.lut"
    n_colors = 16
    header = struct.pack(">IhhhhqqI", lut_loader.NIH_MAGIC, 1, n_colors, 0, 15, 0, 0, 0)
    ramp = bytes(i * 16 for i in range(n_colors))
    nih_lut.write_bytes(header + ramp + bytes(n_colors) + bytes(n_colors))

    fi = FileInfo(url=nih_lut.as_uri(), file_name="", lut_size=256)
    fi.palette = np.zeros((256, 3), dtype=np.uint8)
    loader = lut_loader.LutLoader()
    assert loader._open_binary_lut(fi, True, False) == 256
    assert fi.palette[0, 0] == 0 and fi.palette[255, 0] == 240
