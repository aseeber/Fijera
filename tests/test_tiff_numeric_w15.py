"""W15.2 — signed 16-bit, 32-bit integer and 1-bit TIFFs open the way ij1 opens them.

Three sample types tifffile hands back that ij1's readers convert on the way in
(`opener._normalize_samples`):

* `int16`  -> `GRAY16_SIGNED`: `+32768` into a `ShortProcessor`, plus
  `Calibration.setSigned16BitCalibration` (`FileOpener.java:391-394`).
* `int32`/`uint32` -> `GRAY32_INT`: a Java `int`, then `float` — so `0x80000001` reads
  negative even from an unsigned TIFF (`ImageReader.java:240-241`).
* `bool` -> `BITMAP`: `0`/`255` in a `ByteProcessor`, MINISWHITE as an inverting LUT and
  never as inverted pixels (`ImageReader.java:772-794`, `FileOpener.java:508-514`).

Every case runs through all three doors — `open_image(path)`, `open_tiff(path)` and
`open_tiff_stream(stream)` — in both byte orders. The `fiji_live` tests open the same
bytes in the bundled headless `jjs` and compare processor type, raw pixels, calibrated
values, the calibration function and the display range.
"""
from __future__ import annotations

import io
import json
import os
import pathlib
import struct
import subprocess

import numpy as np
import pytest
import tifffile

from pyfiji.ij1 import opener
from pyfiji.ij1.calibration import NONE, STRAIGHT_LINE
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, GRAY32
from pyfiji.ij1.shortfall import NotTranscribed

BYTE_ORDERS = ("<", ">")

I16 = np.array([[-32768, -1, 0], [32767, 5, -7]], dtype=np.int16)
HIGH_BIT = 0x80000001
U32 = np.array([[HIGH_BIT, 0, 1], [0xFFFFFFFF, 0x7FFFFFFF, 123456]], dtype=np.uint32)
I32 = U32.view(np.int32).copy()
# Odd widths, so every row ends with padding bits inside its last byte.
BITS_7x5 = (np.arange(5 * 7).reshape(5, 7) % 3 == 0)
BITS_13x3 = (np.arange(3 * 13).reshape(3, 13) % 2 == 1)


def _stack(plane, n=3):
    """Pages that differ, so a reader that repeats page 1 is caught."""
    if plane.dtype == np.bool_:
        return np.stack([np.roll(plane, k, axis=1) for k in range(n)])
    return np.stack([np.roll(plane, k) for k in range(n)])


#: name -> (array to write, photometric)
CASES = {
    "i16": (I16, "minisblack"),
    "i16_stack": (_stack(I16), "minisblack"),
    "i32": (I32, "minisblack"),
    "i32_stack": (_stack(I32), "minisblack"),
    "u32": (U32, "minisblack"),
    "u32_stack": (_stack(U32), "minisblack"),
    "bits_7x5": (BITS_7x5, "minisblack"),
    "bits_13x3": (BITS_13x3, "minisblack"),
    "bits_7x5_white": (BITS_7x5, "miniswhite"),
    "bits_13x3_stack": (_stack(BITS_13x3), "minisblack"),
}
CASE_IDS = [f"{name}{bo}" for name in CASES for bo in BYTE_ORDERS]


def _tiff_bytes(name, byteorder):
    arr, photometric = CASES[name]
    buf = io.BytesIO()
    # metadata=None: no description, so ij1 walks one IFD per page (`openTiffStack`).
    tifffile.imwrite(buf, arr.astype(arr.dtype.newbyteorder(byteorder)),
                     byteorder=byteorder, photometric=photometric, metadata=None)
    return buf.getvalue()


def _expected(name):
    """What ij1's readers make of `CASES[name]`: (image_type, raw planes, calibrated planes)."""
    arr, _ = CASES[name]
    planes = arr if arr.ndim == 3 else arr[None]
    if arr.dtype == np.int16:
        raw = (planes.astype(np.int32) + 32768).astype(np.uint16)
        return GRAY16, raw, raw.astype(np.float64) - 32768.0
    if arr.dtype in (np.int32, np.uint32):
        raw = planes.view(np.int32).astype(np.float32)
        return GRAY32, raw, raw.astype(np.float64)
    raw = planes.astype(np.uint8) * 255
    return GRAY8, raw, raw.astype(np.float64)


def _open_all(name, byteorder, tmp_path):
    data = _tiff_bytes(name, byteorder)
    path = tmp_path / f"{name}{'le' if byteorder == '<' else 'be'}.tif"
    path.write_bytes(data)
    return {
        "open_image": opener.open_image(path),
        "open_tiff": opener.open_tiff(path),
        "open_tiff_stream": opener.open_tiff_stream(io.BytesIO(data), path.name),
    }


def _planes(imp):
    n = imp.stack_size()
    out = []
    for i in range(1, n + 1):
        c, z, t = imp.position_from_index(i)
        out.append(np.asarray(imp.planes.plane(t - 1, z - 1, c - 1)))
    return np.stack(out)


# ---------------------------------------------------------------------------
# The reproduction: before W15.2 all three refused at `_image_type`.
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("dtype", [np.int16, np.int32, np.uint32, np.bool_])
def test_image_type_still_refuses_the_unconverted_dtype(dtype):
    """The single refusal is unchanged; what moved is the conversion in front of it."""
    with pytest.raises(NotTranscribed, match=np.dtype(dtype).name):
        opener._image_type(np.zeros((1, 2, 2), dtype=dtype), "x.tif")


@pytest.mark.parametrize("dtype", [np.float64, np.int64, np.int8, np.uint64])
def test_unconverted_dtypes_are_still_refused_end_to_end(dtype, tmp_path):
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.image_plus import GRAY8

    path = tmp_path / "x.tif"
    if dtype is np.int8:
        # Wave 3B: IJ1 `TiffDecoder` reads 8-bit signed TIFFs (`SampleFormat=2`) as
        # raw unsigned `GRAY8` bytes (`0..255`).
        arr = np.array([[-128, -1, 0], [1, 64, 127]], dtype=np.int8)
        tifffile.imwrite(path, arr, metadata=None)
        imp = opener.open_image(path)
        assert imp is not None
        assert imp.image_type == GRAY8
        np.testing.assert_array_equal(imp.planes.plane(0, 0, 0), arr.view(np.uint8))
    else:
        tifffile.imwrite(path, np.zeros((2, 3), dtype=dtype), metadata=None)
        # 64-bit TIFFs (`BitsPerSample=64`) throw IOException in `TiffDecoder.java:439-440`
        # (`Unsupported BitsPerSample: 64`); `Opener.openTiff` / `openImage` (`Opener.java:940-946`)
        # return None and log via `IJ.error("Opener", ...)`.
        with pytest.raises(OSError, match="Unsupported BitsPerSample: 64"):
            opener.read_tiff_planes(path)
        IJ.get_error_message()
        assert opener.open_image(path) is None
        assert IJ.get_error_message() == f"Unsupported format or file not found:\n{path}"


# ---------------------------------------------------------------------------
# Every door, both byte orders.
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("case", CASE_IDS)
def test_numeric_tiff_opens_as_ij1_does(case, tmp_path):
    name, byteorder = case[:-1], case[-1]
    image_type, raw, calibrated = _expected(name)
    for door, imp in _open_all(name, byteorder, tmp_path).items():
        assert imp.image_type == image_type, door
        got = _planes(imp)
        assert got.dtype == raw.dtype, door
        np.testing.assert_array_equal(got, raw, err_msg=door)
        cal = imp.calibration
        got_cal = np.vectorize(lambda v, cal=cal: float(cal.get_c_value(v)))(got)
        np.testing.assert_array_equal(got_cal, calibrated, err_msg=door)
        # Slice 1's extent, `Opener.java:905-911` / the processor's own min/max.
        lo, hi = imp.display_range()
        assert (lo, hi) == (float(raw[0].min()), float(raw[0].max())), door
        assert imp.stack_size() == raw.shape[0], door


@pytest.mark.parametrize("byteorder", BYTE_ORDERS)
def test_single_ifd_float_slice_is_native_and_writable(byteorder):
    stack = np.arange(5 * 7 * 9, dtype=np.float32).reshape(5, 7, 9) / 13 - 7
    stream = io.BytesIO()
    tifffile.imwrite(stream, stack, imagej=True, truncate=True, byteorder=byteorder,
                     metadata={"axes": "ZYX"})
    stream.seek(0)
    pages, header = opener.read_tiff_planes(stream, slice_index=5)
    assert header.created_by_imagej and len(pages) == 1
    assert pages[0].dtype == np.float32 and pages[0].flags.writeable
    np.testing.assert_array_equal(pages[0], stack[-1])


@pytest.mark.parametrize("silent", [False, True])
@pytest.mark.parametrize("dtype", [np.int8, np.int16, np.float32])
def test_eager_normalization_preserves_samples_and_calibration(tmp_path, dtype, silent):
    stack = (np.arange(5 * 7 * 9).reshape(5, 7, 9) - 128).astype(dtype)
    path = tmp_path / "signed.tif"
    tifffile.imwrite(path, stack, photometric="minisblack", byteorder=">")
    imp = opener.open_image(path, silent_mode=silent)
    if dtype == np.int16:
        expected = (stack.astype(np.int32) + 32768).astype(np.uint16)
        assert tuple(imp.calibration.coefficients) == (-32768.0, 1.0)
    else:
        expected = stack.view(np.uint8) if dtype == np.int8 else stack
        assert imp.calibration.function == NONE
    assert imp.planes.array.dtype == expected.dtype and imp.planes.array.flags.writeable
    np.testing.assert_array_equal(_planes(imp), expected)


@pytest.mark.parametrize("planar", ["contig", "separate"])
def test_eager_rgb_stack_preserves_channel_and_page_order(tmp_path, planar):
    rgb = np.arange(5 * 7 * 9 * 3, dtype=np.uint8).reshape(5, 7, 9, 3)
    path = tmp_path / "rgb.tif"
    data = np.moveaxis(rgb, -1, 1) if planar == "separate" else rgb
    tifffile.imwrite(path, data, photometric="rgb", planarconfig=planar)
    imp = opener.open_image(path, silent_mode=True)
    assert imp.image_type == COLOR_RGB and imp.planes.array.flags.writeable
    red, green, blue = np.moveaxis(rgb.astype(np.uint32), -1, 0)
    np.testing.assert_array_equal(_planes(imp), 0xFF000000 | (red << 16) | (green << 8) | blue)


@pytest.mark.parametrize("byteorder", BYTE_ORDERS)
def test_eager_rgb48_still_splits_channels(tmp_path, byteorder):
    rgb = np.arange(5 * 7 * 9 * 3, dtype=np.uint16).reshape(5, 7, 9, 3)
    path = tmp_path / "rgb48.tif"
    tifffile.imwrite(path, rgb, photometric="rgb", byteorder=byteorder)
    imp = opener.open_image(path, silent_mode=True)
    assert imp.image_type == GRAY16 and imp.composite and imp.planes.array.flags.writeable
    np.testing.assert_array_equal(imp.planes.array, np.moveaxis(rgb, -1, 1)[None])


@pytest.mark.parametrize("byteorder", BYTE_ORDERS)
def test_signed_16bit_calibration_is_ij1s(byteorder, tmp_path):
    for door, imp in _open_all("i16", byteorder, tmp_path).items():
        cal = imp.calibration
        assert cal.function == STRAIGHT_LINE, door
        assert tuple(cal.coefficients) == (-32768.0, 1.0), door
        assert cal.calibrated(), door
        # `scaled()` is the *spatial* question, and tifffile's ResolutionUnit=1 answers
        # it (unit " "); the oracle test compares it against Fiji rather than here.
        # The four extrema, through the calibration back to what the file holds.
        assert [cal.get_c_value(v) for v in (0, 32767, 32768, 65535)] == \
            [-32768.0, -1.0, 0.0, 32767.0], door


@pytest.mark.parametrize("name", ["i32", "u32", "bits_7x5"])
def test_other_types_get_no_density_calibration(name, tmp_path):
    for door, imp in _open_all(name, "<", tmp_path).items():
        assert imp.calibration.function == NONE, door


@pytest.mark.parametrize("dtype", [np.int32, np.uint32])
def test_high_bit_reads_negative_from_either_32bit_integer_type(dtype, tmp_path):
    """TiffDecoder has no GRAY32_UNSIGNED arm, so `readInt()`'s sign wins for both."""
    path = tmp_path / "hb.tif"
    tifffile.imwrite(path, np.array([[HIGH_BIT]], dtype=np.uint32).view(dtype),
                     metadata=None)
    imp = opener.open_image(path)
    assert imp.file_info.file_type == opener.TYPE_GRAY32_INT
    assert float(imp.planes.plane(0, 0, 0)[0, 0]) == float(np.float32(-2147483647))


def test_miniswhite_bitmap_gets_an_inverting_lut_not_inverted_pixels(tmp_path):
    for door, imp in _open_all("bits_7x5_white", "<", tmp_path).items():
        assert imp.is_inverted_lut(), door
        np.testing.assert_array_equal(imp.planes.plane(0, 0, 0),
                                      BITS_7x5.astype(np.uint8) * 255, err_msg=door)
        assert imp.file_info.file_type == opener.TYPE_BITMAP, door
    for door, imp in _open_all("bits_7x5", "<", tmp_path).items():
        assert not imp.is_inverted_lut(), door


def test_signed_16bit_vunit_in_the_description_still_overrides(tmp_path):
    """The signed arm runs first, so a description's own function wins (`:391` then `:415`)."""
    path = tmp_path / "cal.tif"
    desc = "ImageJ=1.54p\nvunit=HU\ncf=0\nc0=-1000.0\nc1=2.0\n"
    tifffile.imwrite(path, I16, description=desc, metadata=None)
    imp = opener.open_image(path)
    cal = imp.calibration
    assert cal.function == STRAIGHT_LINE
    assert tuple(cal.coefficients) == (-1000.0, 2.0)
    assert cal.value_unit == "HU"


def test_virtual_open_of_signed_16bit_is_not_offset_twice(tmp_path):
    """`open_virtual_tiff` hands `set_calibration` a GRAY32 image of the *unshifted* int16
    values, so the signed arm must not fire there (`Calibration.setImage`'s bitDepth==16)."""
    from pyfiji import api

    path = tmp_path / "v16.tif"
    plane = np.array([[-100, 0], [5, 32767]], dtype=np.int16)
    tifffile.imwrite(path, np.stack([plane, plane]), metadata=None)
    imp = api.open_image(path, virtual=True)
    try:
        assert imp.image_type == GRAY32
        raw = float(np.asarray(imp.planes.plane(0, 0, 0))[0, 0])
        value = float(imp.calibration.get_c_value(raw))
        assert value != -32868.0
        assert value == -100.0
        assert imp.calibration.function == NONE
    finally:
        imp.close()


@pytest.mark.parametrize("dtype, values, want", [
    (">i2", [-32768, -1, 0, 32767], np.array([0, 32767, 32768, 65535], dtype=np.uint16)),
    (">u4", [HIGH_BIT, 0, 1, 0x7FFFFFFF],
     np.array([-2147483647, 0, 1, 2147483647], dtype=np.int32).astype(np.float32)),
])
def test_normalize_samples_handles_non_native_byte_order(dtype, values, want):
    """A big-endian dtype compares unequal to its native twin; it must still convert."""
    arr = np.array(values, dtype=np.int64).astype(np.dtype(dtype)).reshape(2, 2)
    got = opener._normalize_samples(arr)
    assert got.dtype == want.dtype
    assert got.dtype.byteorder in ("=", "|")
    np.testing.assert_array_equal(got, want.reshape(2, 2))


def _set_compression(data: bytes, code: int) -> bytes:
    """Rewrite tag 259 of a little-endian classic TIFF's first IFD in place."""
    buf = bytearray(data)
    assert buf[:4] == b"II*\x00"
    ifd = struct.unpack_from("<I", buf, 4)[0]
    for k in range(struct.unpack_from("<H", buf, ifd)[0]):
        entry = ifd + 2 + 12 * k
        if struct.unpack_from("<H", buf, entry)[0] == 259:
            struct.pack_into("<H", buf, entry + 8, code)
            return bytes(buf)
    raise AssertionError("no Compression tag")


@pytest.mark.parametrize("name", ["i16", "i32", "bits_7x5"])
def test_compression_7_is_still_refused(name, tmp_path):
    data = _set_compression(_tiff_bytes(name, "<"), 7)
    path = tmp_path / "jpeg.tif"
    path.write_bytes(data)
    with pytest.raises(NotTranscribed, match="TIFF compression 7"):
        opener.open_image(path)
    with pytest.raises(NotTranscribed, match="TIFF compression 7"):
        opener.open_tiff_stream(io.BytesIO(data), path.name)


# ---------------------------------------------------------------------------
# The oracle: the same bytes through ij1 in the bundled headless jjs.
# ---------------------------------------------------------------------------

FIJI_DIR = pathlib.Path(os.environ.get("PYFIJI_FIJI_DIR", r"C:\Utility\Fiji.app"))

_ORACLE_JS = r"""
var Opener = Java.type("ij.io.Opener");
var args = arguments;
var out = {};
for (var a = 0; a < args.length; a++) {
    var path = args[a];
    var imp = new Opener().openImage(path);
    if (imp == null) { out[path] = null; continue; }
    var cal = imp.getCalibration();
    var stack = imp.getStack();
    var raw = [], calv = [];
    for (var s = 1; s <= stack.getSize(); s++) {
        var ip = stack.getProcessor(s);
        var r = [], c = [];
        for (var i = 0; i < ip.getPixelCount(); i++) {
            var v = ip.getf(i);
            r.push(v);
            c.push(cal.getCValue(v));
        }
        raw.push(r); calv.push(c);
    }
    var coeffs = cal.getCoefficients();
    out[path] = {
        type: imp.getType(), bitDepth: imp.getBitDepth(), size: stack.getSize(),
        width: imp.getWidth(), height: imp.getHeight(),
        raw: raw, cal: calv,
        fn: cal.getFunction(),
        coeffs: coeffs == null ? null : Java.from(coeffs),
        scaled: cal.scaled(), calibrated: cal.calibrated(),
        min: imp.getDisplayRangeMin(), max: imp.getDisplayRangeMax(),
        inverted: imp.isInvertedLut()
    };
}
print("===ORACLE===" + JSON.stringify(out));
"""


def _bundled_jjs():
    for pat in ("java/*/*/jre/bin/jjs*", "java/*/*/bin/jjs*", "java/*/jre/bin/jjs*"):
        for p in sorted(FIJI_DIR.glob(pat)):
            if p.is_file() and p.stem == "jjs":
                return p
    return None


@pytest.fixture(scope="module")
def oracle(tmp_path_factory):
    jjs = _bundled_jjs() if FIJI_DIR.is_dir() else None
    jars = sorted((FIJI_DIR / "jars").glob("ij-1.*.jar")) if FIJI_DIR.is_dir() else []
    if jjs is None or not jars:
        pytest.skip(f"no Fiji install with a bundled jjs and ij jar at {FIJI_DIR}")
    root = tmp_path_factory.mktemp("w15_oracle")
    home, cwd, files = root / "home", root / "cwd", root / "files"
    for d in (home, cwd, files):
        d.mkdir()
    paths = {}
    for case in CASE_IDS:
        name, byteorder = case[:-1], case[-1]
        p = files / f"{name}{'le' if byteorder == '<' else 'be'}.tif"
        p.write_bytes(_tiff_bytes(name, byteorder))
        paths[case] = p
    script = cwd / "oracle.js"
    script.write_text(_ORACLE_JS, encoding="utf-8")
    cmd = [str(jjs), "-J-Djava.awt.headless=true", f"-J-Duser.home={home}",
           "-J-Dfile.encoding=UTF-8", "-cp", str(jars[-1]), str(script), "--",
           *[str(p) for p in paths.values()]]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=300, cwd=cwd)
    line = next((ln for ln in proc.stdout.splitlines() if ln.startswith("===ORACLE===")),
                None)
    assert line is not None, f"jjs failed (rc={proc.returncode}): {proc.stderr[-2000:]}"
    results = json.loads(line[len("===ORACLE==="):])
    return {case: (paths[case], results[str(p)]) for case, p in paths.items()}


_IJ_TYPE = {GRAY8: 0, GRAY16: 1, GRAY32: 2}


@pytest.mark.fiji_live
@pytest.mark.parametrize("case", CASE_IDS)
def test_matches_headless_fiji(case, oracle):
    path, ref = oracle[case]
    assert ref is not None, f"Fiji could not open {path}"
    data = path.read_bytes()
    doors = {
        "open_image": opener.open_image(path),
        "open_tiff": opener.open_tiff(path),
        "open_tiff_stream": opener.open_tiff_stream(io.BytesIO(data), path.name),
    }
    for door, imp in doors.items():
        assert _IJ_TYPE[imp.image_type] == ref["type"], door
        assert imp.bit_depth() == ref["bitDepth"], door
        assert imp.stack_size() == ref["size"], door
        got = _planes(imp)
        np.testing.assert_array_equal(
            got.reshape(ref["size"], -1).astype(np.float64), np.array(ref["raw"]),
            err_msg=f"{door}: raw pixels")
        cal = imp.calibration
        got_cal = np.vectorize(lambda v, cal=cal: float(cal.get_c_value(v)))(got)
        np.testing.assert_array_equal(
            got_cal.reshape(ref["size"], -1), np.array(ref["cal"]),
            err_msg=f"{door}: calibrated values")
        assert cal.function == ref["fn"], door
        want_coeffs = None if ref["coeffs"] is None else tuple(ref["coeffs"])
        got_coeffs = None if cal.coefficients is None else tuple(cal.coefficients)
        assert got_coeffs == want_coeffs, door
        assert cal.scaled() == ref["scaled"], door
        assert cal.calibrated() == ref["calibrated"], door
        assert imp.display_range() == (ref["min"], ref["max"]), door
        assert imp.is_inverted_lut() == ref["inverted"], door
