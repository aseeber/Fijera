"""W1: the PNG and GIF shapes `awt_image` refused for want of a specimen, now measured.

`tests/test_jdk_decoders.py` is ADR 0015's standing tripwire for the sixteen menu rows and
the nine representation specimens. This file is the same kind of claim over the **fifteen
7x5 specimens W1 added** — `docs/wayfinder/jdk-specimens/w-*`, written by
`tools/jdk_decoders.py --synthesize` and measured by `tools/jdk_decoders.js -- w1` on
Fiji's bundled headless JDK 8 into `docs/wayfinder/jdk-decoders-w1.tsv`.

It is a separate file rather than a seventh section there for the reason that file's own
docstring gives about its sixth: the subject is different. Those specimens ask whether
Pillow reproduces the JDK; these ask whether **`awt_image`'s own arithmetic** does, because
three of the five new shapes are ones Pillow does not hold in the JDK's representation at
all — a sub-byte grey PNG arrives stretched to 0..255, a short GIF table arrives at its own
size where the JDK was once assumed to pad, and a grey+alpha PNG arrives in a *linear*
colour space that the JDK encodes before compositing.

Five sections:

1. **The specimens are committed and tiny** — ADR 0015's bytes-travel rule, plus the
   ceiling the W1 brief set (`<= 8x8`, under 5 KB in total).
2. **The IHDR each specimen claims** — a `(colour_type, bit_depth, interlace)` triple is
   only evidence for that pair if the file really carries it, and `Image.save(...,
   interlace=True)` writes interlace 0.
3. **Every row's pixel digest**, through `awt_image` and `composite_onto_white`, against
   the digest ij1 stored for it.
4. **Retired refusals** include Adam7, short-GCT GIF and three-band 16-bit RGB.
5. **16-bit alpha** still needs a separate compositing oracle for GA and RGBA.
"""
import pathlib
import struct
import sys
import zlib

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))

import jdk_decoders as jd

from pyfiji.ij1 import awt_image
from pyfiji.ij1.image_plus import GRAY16, ImagePlus
from pyfiji.ij1.shortfall import NotTranscribed

ROWS = jd.w1_rows()
BY_LABEL = {r["label"]: r for r in ROWS}


def spec(name: str) -> pathlib.Path:
    return jd.W1 / name


# ------------------------------------------------------------------ 1. the specimens
def test_every_w1_specimen_is_committed_and_tiny():
    """Fifteen specimens, each under 300 bytes, under 5 KB together.

    The ceiling is not decoration: ADR 0012 refused megabytes of fixture, and the only
    reason these fifteen may travel is that they cost less than a single screenshot.
    """
    assert len(jd.W1_SPECIMENS) == 15
    total = 0
    for name in jd.W1_SPECIMENS:
        raw = spec(name).read_bytes()
        assert raw, f"{name} is committed but empty"
        assert len(raw) < 300, f"{name} is {len(raw)} bytes"
        total += len(raw)
    assert total < 5120, total
    assert total == 2038


def test_regenerating_a_specimen_reproduces_its_committed_bytes():
    """`--synthesize` is deterministic, so the committed bytes can be checked by rebuild.

    Which is what makes these fifteen different from the nine before them: those needed
    Fiji's JRE to regenerate and so could only be trusted, where these can be derived.
    """
    for name, make in jd.W1_SPECIMENS.items():
        assert make() == spec(name).read_bytes(), name


def test_every_specimen_is_seven_by_five():
    from PIL import Image
    for name in jd.W1_SPECIMENS:
        with Image.open(spec(name)) as im:
            assert im.size == (7, 5), (name, im.size)


# --------------------------------------------------------------------- 2. the IHDRs
#: What each PNG specimen's IHDR must say, as the probe read it back off the bytes.
IHDR = {
    "w-g2": (2, 0, 0), "w-g4": (4, 0, 0), "w-p2": (2, 3, 0), "w-p4": (4, 3, 0),
    "w-rgb16": (16, 2, 0), "w-ga8": (8, 4, 0), "w-ga16": (16, 4, 0),
    "w-rgba16": (16, 6, 0),
    "w-il-g8": (8, 0, 1), "w-il-p4": (4, 3, 1), "w-il-rgb8": (8, 2, 1),
}


@pytest.mark.parametrize("label", sorted(IHDR))
def test_the_png_specimens_carry_the_header_they_are_evidence_for(label):
    """`_png_header` and the JVM probe read the same three bytes off the same file.

    The brief's second finding is why this is asserted rather than assumed: Pillow's
    `Image.save(..., interlace=True)` writes IHDR interlace byte **0**, so a specimen
    named `-il-` could easily be no evidence for Adam7 at all.
    """
    want = IHDR[label]
    got = awt_image._png_header(spec(label + ".png").read_bytes())
    assert got == want
    depth, colour, interlace = want
    assert BY_LABEL[label]["png.ihdr"] == \
        f"7x5/depth{depth}/colour{colour}/interlace{interlace}"


# ---------------------------------------------------------------- 3. the pixel digests
#: The two 16-bit alpha rows are section 5's.
DECODES = [r["label"] for r in ROWS if r["label"] not in ("w-ga16", "w-rgba16")]


def decoded(row):
    """What PyFiji ends up holding for this row, by the route ij1 picks for its format."""
    path = jd.REPO / row["file"]
    if row["ij.route"] == "toolkit":
        return awt_image.create_image(path)
    awt = awt_image.read(path)
    if awt.has_alpha or awt.custom_8bit:                 # Opener.java:760-768
        return awt_image.composite_onto_white(awt)
    return awt


@pytest.mark.parametrize("label", DECODES)
def test_the_decode_reproduces_the_array_ij1_stored(label):
    """The whole claim, one row at a time: same bytes in, same `img.px` out.

    The digest is ij1's own — `ij.px` for a GIF, which ij1 opens through `Toolkit`, and
    `ijio.px` for a PNG, which it opens through `ImageIO` (`Opener.java:359-360`).
    """
    row = BY_LABEL[label]
    awt = decoded(row)
    target = row["ij.px"] if row["ij.route"] == "toolkit" else row["ijio.px"]
    # jdk_decoders.js:376 digests getPixels(1), the red plane for w-rgb16.
    plane = awt.pixels[..., 0] if label == "w-rgb16" else awt.pixels
    got = jd.ij_px_digest(plane, packed=(plane.ndim == 3))
    assert got == target


@pytest.mark.parametrize("label", DECODES)
def test_the_colour_model_reproduces_the_one_the_jdk_built(label):
    """`LookUpTable`'s size and entries, as `lutStr` digests them.

    A pixel digest alone would pass over a palette of the right length and the wrong
    colours, and three of these five shapes are *entirely* a palette claim.
    """
    row = BY_LABEL[label]
    awt = decoded(row)
    want = row["ij.lut"] if row["ij.route"] == "toolkit" else row["ijio.lut"]
    if awt.palette is None:
        assert want in ("direct", "256:f3a25aa9")
        return
    # `tools/jdk_decoders.js:149-157` digests n reds, then n greens, then n blues.
    assert f"{len(awt.palette)}:{jd.hex8(awt.palette.T.tobytes(order='C'))}" == want


def test_the_tool_arm_agrees_with_this_file():
    """`tools/jdk_decoders.py --w1` is the same claim as a tool, and must be green.

    Two programs over one table, as `--check` is for the sixteen rows.
    """
    assert jd.w1_check() == 0


# ------------------------------------------------------------- 4. retired refusals
def test_rgb16_keeps_three_ushort_bands_and_splits_them_in_rgb_order():
    row = BY_LABEL["w-rgb16"]
    awt = awt_image.read(jd.REPO / row["file"])
    assert awt.bi_type == int(row["io.type"]) == awt_image.TYPE_CUSTOM
    assert awt.data_type == int(row["io.dt"]) == awt_image.DATA_TYPE_USHORT
    assert awt.n_bands == int(row["io.bands"]) == 3
    assert awt.palette is None and not awt.has_alpha and not awt.custom_8bit
    assert awt.pixels.shape == (5, 7, 3) and awt.pixels.dtype == np.uint16

    imp = ImagePlus.from_awt_image("w-rgb16.png", awt)
    assert imp.image_type == int(row["ijio.type"]) == GRAY16
    assert imp.bit_depth() == int(row["ijio.bd"]) == 16
    assert imp.stack_size() == int(row["ijio.n"]) == 3
    assert imp.dimensions() == (7, 5, 1, 3, 1)
    for band, expected in enumerate(np.moveaxis(jd.w1_rgb16_samples(), -1, 0)):
        # The probe hashes only red. Check both bytes of every band against the writer.
        assert np.any((expected & 255) != (expected >> 8))
        np.testing.assert_array_equal(awt.pixels[..., band], expected)
        np.testing.assert_array_equal(imp.planes.plane(0, band, 0), expected, strict=True)


def test_rgb16_adam7_reassembles_the_same_samples(tmp_path):
    path = tmp_path / "interlaced.png"
    path.write_bytes(jd._w1_png(2, 16, 1))
    np.testing.assert_array_equal(awt_image.read(path).pixels,
                                  awt_image.read(spec("w-rgb16.png")).pixels)


def test_rgb16_filters_operate_on_bytes_six_apart_across_idat_chunks(tmp_path):
    from pyfiji.ij1.png_image_writer import _paeth

    # One row per filter (None, Sub, Up, Average, Paeth). Differences wrap at 256.
    raw = spec("w-rgb16.png").read_bytes()
    expected = jd.w1_rgb16_samples()
    cur = expected.astype(">u2").view(np.uint8).astype(int)
    left = np.zeros_like(cur)
    left[:, 1:] = cur[:, :-1]
    up = np.zeros_like(cur)
    up[1:] = cur[:-1]
    predictors = (0, left[1], up[2], (left[3] + up[3]) // 2, _paeth(left[4], up[4], left[3]))
    data = zlib.compress(b"".join(bytes([i]) + (cur[i] - p).astype(np.uint8).tobytes()
                                  for i, p in enumerate(predictors)))
    path = tmp_path / "filtered.png"
    path.write_bytes(raw[:33] + jd._chunk(b"IDAT", data[:5]) + jd._chunk(b"IDAT", data[5:])
                     + jd._chunk(b"IEND", b""))
    np.testing.assert_array_equal(awt_image.read(path).pixels, expected, strict=True)


@pytest.mark.parametrize("data", [bytes(214), bytes(216), b"\x05" + bytes(214)])
def test_rgb16_rejects_wrong_scanline_length_or_filter(tmp_path, data):
    # The 7x5 specimen needs exactly 5 * (1 + 7 * 6) bytes after inflation.
    header = spec("w-rgb16.png").read_bytes()[:33]
    path = tmp_path / "invalid.png"
    path.write_bytes(header + jd._chunk(b"IDAT", zlib.compress(data)) + jd._chunk(b"IEND", b""))
    with pytest.raises(OSError, match="invalid RGB16 PNG"):
        awt_image.read(path)


def _oracle_unfilter_rgb16(kind: int, row: bytearray, above: bytearray) -> None:
    """The scalar RFC 2083 §6 loop `awt_image` used before the wavefront, kept verbatim.

    An independent reference: one byte at a time, six bytes per pixel, nothing shared
    with the vectorised code it judges.
    """
    if kind == 0:
        return
    if kind == 1:
        pixels = np.frombuffer(row, np.uint8).reshape(-1, 6)
        np.add.accumulate(pixels, axis=0, dtype=np.uint8, out=pixels)
    elif kind == 2:
        current = np.frombuffer(row, np.uint8)
        current += np.frombuffer(above, np.uint8)
    elif kind in (3, 4):
        for i in range(len(row)):
            a = row[i - 6] if i >= 6 else 0
            b = above[i]
            if kind == 3:
                prediction = (a + b) // 2
            else:
                c = above[i - 6] if i >= 6 else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                prediction = a if pa <= pb and pa <= pc else b if pb <= pc else c
            row[i] = (row[i] + prediction) & 255
    else:
        raise OSError(f"invalid RGB16 PNG filter {kind}")


ADAM7 = ((0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4),
         (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2))


def _oracle_decode(data: bytes, width: int, height: int, interlace: int) -> np.ndarray:
    """The old `_decode_rgb16` pass loop over an inflated stream, driving the oracle."""
    pixels = np.empty((height, width, 3), dtype=np.uint16)
    pos = 0
    for x, y, dx, dy in (ADAM7 if interlace else ((0, 0, 1, 1),)):
        if x >= width or y >= height:
            continue
        stride = 6 * len(range(x, width, dx))
        above = bytearray(stride)
        for line in range(y, height, dy):
            row = bytearray(data[pos + 1:pos + 1 + stride])
            _oracle_unfilter_rgb16(data[pos], row, above)
            pixels[line, x::dx] = np.frombuffer(row, ">u2").reshape(-1, 3)
            above = row
            pos += 1 + stride
    assert pos == len(data)
    return pixels


def _random_rgb16_stream(rng, width: int, height: int, interlace: int, kinds=(0, 1, 2, 3, 4)):
    """Random filtered bytes behind a random per-row filter type, for every pass row.

    Any byte string is a valid filtered scanline, so this needs no encoder: both decoders
    must agree on what it unfilters to.
    """
    out = bytearray()
    for x, y, dx, dy in (ADAM7 if interlace else ((0, 0, 1, 1),)):
        if x >= width or y >= height:
            continue
        stride = 6 * len(range(x, width, dx))
        for _ in range(y, height, dy):
            out.append(int(rng.choice(kinds)))
            out += rng.integers(0, 256, stride, dtype=np.uint8).tobytes()
    return bytes(out)


def _rgb16_png(width: int, height: int, interlace: int, *idat: bytes, between=b"") -> bytes:
    """A (2, 16) PNG whose IDAT payloads are `idat`, with `between` after the first one."""
    ihdr = struct.pack(">IIBBBBB", width, height, 16, 2, 0, 0, interlace)
    chunks = [jd._chunk(b"IDAT", part) for part in idat]
    return (b"\x89PNG\r\n\x1a\n" + jd._chunk(b"IHDR", ihdr) + chunks[0] + between
            + b"".join(chunks[1:]) + jd._chunk(b"IEND", b""))


@pytest.mark.parametrize("width,height,interlace", [
    (13, 11, 0),            # mixed filters, sequential
    (13, 11, 1),            # mixed filters, Adam7
    (3, 2, 1),              # Adam7 with empty passes
    (17, 1, 0), (17, 1, 1),  # a single row: one pixel per anti-diagonal
    (1, 17, 0), (1, 17, 1),  # a single column
    (1, 1, 0),
])
def test_rgb16_wavefront_unfilter_is_byte_exact_against_the_scalar_oracle(
        tmp_path, width, height, interlace):
    rng = np.random.default_rng(1306 + width * 31 + height * 7 + interlace)
    data = _random_rgb16_stream(rng, width, height, interlace)
    path = tmp_path / "mixed.png"
    compressed = zlib.compress(data)
    path.write_bytes(_rgb16_png(width, height, interlace, compressed))
    np.testing.assert_array_equal(awt_image.read(path).pixels,
                                  _oracle_decode(data, width, height, interlace), strict=True)


@pytest.mark.parametrize("kinds", [
    [0] * 9, [1] * 9, [2] * 9, [3] * 9, [4] * 9,        # each uniform wavefront branch
    [0, 1, 2, 2, 1, 0, 2, 1, 0],                          # never reaches the wavefront
    [2, 1, 0, 3, 0, 1, 2, 4, 2],                          # row-at-a-time, then wavefront
    [4, 3, 2, 1, 0, 4, 4, 3, 1],                          # mixed from the first row
])
def test_rgb16_pass_unfilter_matches_the_oracle_row_by_row(kinds):
    rng = np.random.default_rng(sum(k << i for i, k in enumerate(kinds)))
    height, width = len(kinds), 12
    filtered = rng.integers(0, 256, (height, width, 6), dtype=np.uint8)
    got = awt_image._unfilter_rgb16(np.array(kinds, dtype=np.uint8), filtered.copy())
    above = bytearray(6 * width)
    for r, kind in enumerate(kinds):
        row = bytearray(filtered[r].tobytes())
        _oracle_unfilter_rgb16(kind, row, above)
        assert got[r].tobytes() == bytes(row), (r, kind)
        above = row


def test_rgb16_rejects_idat_chunks_that_are_not_consecutive(tmp_path):
    data = zlib.compress(_random_rgb16_stream(np.random.default_rng(5), 7, 5, 0))
    path = tmp_path / "split.png"
    path.write_bytes(_rgb16_png(7, 5, 0, data[:5], data[5:],
                                between=jd._chunk(b"tEXt", b"k\0v")))
    with pytest.raises(OSError, match="not consecutive"):
        awt_image.read(path)


def test_rgb16_accepts_an_ancillary_chunk_after_the_last_idat(tmp_path):
    """PNG §5.6 orders IDAT runs, not what follows them: tEXt after IDAT is legal."""
    stream = _random_rgb16_stream(np.random.default_rng(6), 7, 5, 0)
    path = tmp_path / "trailing.png"
    path.write_bytes(_rgb16_png(7, 5, 0, zlib.compress(stream),
                                between=jd._chunk(b"tEXt", b"k\0v")))
    np.testing.assert_array_equal(awt_image.read(path).pixels, _oracle_decode(stream, 7, 5, 0))


def test_rgb16_rejects_a_stream_with_no_idat(tmp_path):
    path = tmp_path / "empty.png"
    path.write_bytes(spec("w-rgb16.png").read_bytes()[:33] + jd._chunk(b"IEND", b""))
    with pytest.raises(OSError, match="no IDAT"):
        awt_image.read(path)
    with pytest.raises(OSError, match="no IDAT"):
        awt_image._decode_rgb16(path.read_bytes(), 7, 5, 0)


def _bad_crc(tag: bytes, payload: bytes) -> bytes:
    chunk = bytearray(jd._chunk(tag, payload))
    chunk[-1] ^= 1
    return bytes(chunk)


#: A zero-length chunk whose type is not four letters, which PngImagePlugin's chunk reader
#: rejects with `SyntaxError("broken PNG file (chunk ...)")`.
_UNREADABLE_CHUNK = struct.pack(">I", 0) + b"\x01\x02\x03\x04" + struct.pack(">I", 0)


def test_rgb16_verify_syntax_error_surfaces_as_oserror(tmp_path):
    """Pillow's `verify` raises `SyntaxError` on a bad CRC; `read` raises `OSError`."""
    data = zlib.compress(_random_rgb16_stream(np.random.default_rng(7), 7, 5, 0))
    path = tmp_path / "badcrc.png"
    path.write_bytes(spec("w-rgb16.png").read_bytes()[:33] + _bad_crc(b"IDAT", data)
                     + jd._chunk(b"IEND", b""))
    with pytest.raises(OSError, match="invalid PNG: broken PNG file") as exc:
        awt_image.read(path)
    assert isinstance(exc.value.__cause__, SyntaxError)


def test_eight_bit_load_syntax_error_surfaces_as_oserror(tmp_path):
    """The same normalisation on the `load` path every other PNG shape takes."""
    raw = spec("w-il-g8.png").read_bytes()
    pos, idat = 8, None
    while idat is None:
        length, tag = struct.unpack_from(">I4s", raw, pos)
        if tag == b"IDAT":
            idat = raw[pos + 8:pos + 8 + length]
        pos += 12 + length
    path = tmp_path / "unreadable.png"
    path.write_bytes(raw[:33] + jd._chunk(b"IDAT", idat[:4]) + _UNREADABLE_CHUNK
                     + jd._chunk(b"IDAT", idat[4:]) + jd._chunk(b"IEND", b""))
    with pytest.raises(OSError, match="invalid PNG: broken PNG file") as exc:
        awt_image.read(path)
    assert isinstance(exc.value.__cause__, SyntaxError)


def test_an_interlaced_png_opens_and_adam7_is_transport_only():
    """`w-il-p4` and `w-p4` hold the same raster and end on the same digest.

    The refusal that stood at `awt_image.py` said Adam7 was *"unmeasured here"*. It is
    measured now, on three colour types, and what it measures is that the interlace byte
    changes nothing below it: `io.type`, `io.map` and the pixel digest all agree with the
    sequential twin.
    """
    il, seq = awt_image.read(spec("w-il-p4.png")), awt_image.read(spec("w-p4.png"))
    assert np.array_equal(il.pixels, seq.pixels)
    assert np.array_equal(il.palette, seq.palette)
    assert BY_LABEL["w-il-p4"]["ijio.px"] == BY_LABEL["w-p4"]["ijio.px"] == "a2599876"
    assert awt_image.read(spec("w-il-rgb8.png")).bi_type == awt_image.TYPE_3BYTE_BGR
    assert awt_image.read(spec("w-il-g8.png")).bi_type == awt_image.TYPE_BYTE_GRAY


@pytest.mark.parametrize("name,size,transparent", [
    ("w-gct2.gif", 2, -1), ("w-gct2t.gif", 2, 1),
    ("w-gct16.gif", 16, -1), ("w-gct16t.gif", 16, 3),
])
def test_a_short_gif_colour_table_keeps_its_own_size(name, size, transparent):
    """`GifImageDecoder` builds a model of exactly the table's size — it does not pad.

    Padding with zeros to 256 was the guess the module docstring named and declined to
    make. `tk.map` says 2 and 16, so the guess would have been wrong on both, and the
    transparent index is the GCE's own.
    """
    awt = awt_image.create_image(spec(name))
    assert awt.palette.shape == (size, 3)
    assert awt.transparent == transparent
    assert awt.has_alpha is (transparent != -1)
    row = BY_LABEL[name[:-4]]
    assert row["tk.map"] == str(size)
    assert row["tk.transparent"] == str(transparent)


@pytest.mark.parametrize("label,depth,entries", [("w-g2", 2, 4), ("w-g4", 4, 16)])
def test_a_sub_byte_grey_png_arrives_as_indices_into_a_synthesised_ramp(label, depth,
                                                                       entries):
    """Pillow stretches the samples; `ImageIO` keeps the index and builds the ramp.

    The trap this file exists for: handing Pillow's stretched 102 to a sixteen-entry
    palette would index past its end, and 102 is index 6.
    """
    awt = awt_image.read(spec(label + ".png"))
    assert awt.bi_type == awt_image.TYPE_BYTE_BINARY
    assert awt.palette.shape == (entries, 3)
    assert int(awt.pixels.max()) < entries
    ramp = awt_image.sub_byte_grey_palette(depth)
    assert np.array_equal(awt.palette, ramp)
    assert ramp[0].tolist() == [0, 0, 0] and ramp[-1].tolist() == [255, 255, 255]
    assert BY_LABEL[label]["io.map"] == str(entries)


def test_bilevel_palette_is_the_one_bit_case_of_the_ramp():
    assert np.array_equal(awt_image.bilevel_palette(),
                          awt_image.sub_byte_grey_palette(1))


def test_a_grey_alpha_png_is_encoded_before_it_is_composited():
    """`CS_GRAY` is linear, so the JDK gammas the sample on its way to sRGB.

    Measured on `w-ga8`: sample 108 under alpha 104 lands on 222, where a straight copy
    of the raster gives 195 — 27 of 255 on a shape a tolerance would have waved through.
    """
    awt = awt_image.read(spec("w-ga8.png"))
    assert awt.bi_type == awt_image.TYPE_CUSTOM
    assert awt.n_bands == 2 and awt.has_alpha and awt.custom_8bit
    out = awt_image.composite_onto_white(awt)
    assert out.bi_type == awt_image.TYPE_INT_ARGB
    assert out.pixels[0, 1].tolist() == [222, 222, 222]
    assert jd.ij_px_digest(out.pixels, packed=True) == "dfb175db"
    # The straight copy, kept measurable rather than merely described.
    naive = np.repeat(awt.pixels[..., :1], 3, axis=2)
    assert naive[0, 1].tolist() == [108, 108, 108]


def test_the_srgb_transfer_is_an_eight_bit_identity_at_its_two_ends():
    srgb = awt_image.linear_grey_to_srgb(np.array([0, 255], dtype=np.uint8))
    assert srgb.tolist() == [0, 255]


# ----------------------------------------------------------- 5. what still refuses
@pytest.mark.parametrize("label", ["w-ga16", "w-rgba16"])
def test_a_sixteen_bit_alpha_png_refuses_because_of_the_measurement(label):
    """Measured and still refused, which is a different state from unmeasured.

    `io.dt=1` says the JDK keeps ushort samples; Pillow has no 16-bit colour mode and
    hands back eight-bit RGB/RGBA. Admitting these would lose the low byte of every
    sample before compositing.
    """
    row = BY_LABEL[label]
    assert row["io.dt"] == "1" and row["io.type"] == "0"
    with pytest.raises(NotTranscribed) as exc:
        awt_image.read(spec(label + ".png"))
    assert "measured" in str(exc.value)
    assert "16 bits per sample" in str(exc.value)


def test_the_refused_pairs_are_named_apart_from_the_unmeasured_ones():
    """Two tables, two sentences: a pair absent from both is simply unmeasured."""
    assert set(awt_image._PNG_MEASURED_LOSS) == {(4, 16), (6, 16)}
    assert not set(awt_image._PNG_MEASURED_LOSS) & set(awt_image._PNG_BI_TYPE)
    assert (2, 7) not in awt_image._PNG_BI_TYPE


def test_a_colour_table_of_an_impossible_size_still_refuses():
    """The three-bit field cannot express 5, so a 5-entry table is Pillow's arithmetic."""
    class FakeIm:
        def getpalette(self):
            return [0] * 15
    with pytest.raises(NotTranscribed, match="three bits"):
        awt_image._gif_palette_of(FakeIm())
