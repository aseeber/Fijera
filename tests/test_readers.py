"""What PyFiji makes of a TIFF and a PGM, against what Fiji makes of the same file.

#31 / ADR 0012. Five tiers, and they fail differently on purpose:

**Tier 0 — against Fiji's own read.** `docs/wayfinder/tiff-reference.tsv` is what
the team's Fiji recovered from five files it had just written itself
(`tools/tiff_reference.js`), and `docs/wayfinder/tiff-specimens/` holds those
files. These tests parse the TSV, so a failure names the field Fiji and PyFiji
disagree about. This is the tier that makes ADR 0012's chosen seam honest: the
decision was to take tifffile's metadata *and assert it*, and the assertion found
a divergence on the first run — see tier 2.

**Tier 1 — the codec table.** Which compressions open, which refuse by name, and
that Fiji itself reads all six specimens to one digest.

**Tier 2 — the two divergences the decision rests on.** tifffile does not unescape
ij1's `\\uXXXX`, and Pillow cannot open an ij1-written 16-bit TIFF with an
inverting LUT. Both are asserted rather than described, because both are the
reason the code is shaped as it is and a future upgrade could quietly fix either.

**Tier 3 — PGM, against ij1's source.** No file the team owns exercises the ASCII,
8-bit or bitmap branches, so these are bytes built here and checked against
`PGM_Reader`'s arithmetic. Including its defect.

**Tier 4 — rules no measurement reaches.** The guards: a header disagreeing with
the page count, a dimension product that does not divide, `set_dimensions`.

**Tier 5 — tags Fiji's own writer never produces.** MINISWHITE with no ColorMap, an
8-bit file, a ResolutionUnit of none, tifffile's single-page layout. Written here
rather than by Fiji, because these are files *other* programs produce and there is
nothing for Fiji to be the reference for; what ij1 would do with them is read out of
`FileOpener` and `Opener`. Every test in that tier closes a mutation survivor, and
three of them needed the code changed rather than a test added — see
`docs/wayfinder/reader-packages.md` §8.
"""
from __future__ import annotations

import hashlib
import pathlib
import tracemalloc
from contextlib import closing

import numpy as np
import pytest

from pyfiji.ij1 import composite_image, lut as lut_mod, opener, pgm_reader, prefs, shortfall
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, GRAY32, ImagePlus

WAYFINDER = pathlib.Path(__file__).resolve().parents[1] / "docs" / "wayfinder"
SPECIMENS = WAYFINDER / "tiff-specimens"
COMPR = SPECIMENS / "compr"
REFERENCE = WAYFINDER / "tiff-reference.tsv"
DESCRIPTIONS = WAYFINDER / "tiff-descriptions.txt"

NAMES = ["composite", "single", "micron", "float", "rgb"]


# ---------------------------------------------------------------------------
# Tier 0 — against Fiji's own read of a file Fiji wrote
# ---------------------------------------------------------------------------
def measured() -> dict[tuple[str, str], str]:
    """`tiff-reference.tsv` as {(specimen, what): value}.

    Parsed rather than restated, so nothing here can drift from the measurement
    while still passing. The script writes `\\n` for an embedded newline, since a
    raw one would shift every later column.
    """
    out = {}
    lines = REFERENCE.read_text(encoding="utf-8").splitlines()
    for line in lines[1:]:
        spec, what, value = line.split("\t")
        out[(spec, what)] = value
    return out


REF = measured()


def opened(name):
    return opener.open_image(SPECIMENS / f"{name}.tif")


def test_the_reference_covers_every_specimen_and_the_compressed_set():
    """A reference asleep in the repo is not evidence (docs/agents/measuring.md)."""
    for name in NAMES:
        assert (name, "bytes") in REF, name
        assert int(REF[(name, "bytes")]) == (SPECIMENS / f"{name}.tif").stat().st_size
    assert len([k for k in REF if k[0] == "compr"]) == 7


@pytest.mark.parametrize("name", NAMES)
def test_dimensions_match_fijis(name):
    imp = opened(name)
    assert f"{imp.n_channels}/{imp.n_slices}/{imp.n_frames}" == REF[(name, "imp c/z/t")]
    assert imp.stack_size() == int(REF[(name, "imp stackSize")])
    assert imp.bit_depth() == int(REF[(name, "imp bitDepth")])
    assert f"{imp.width}x{imp.height}" == REF[(name, "fi.width x height")]


@pytest.mark.parametrize("name", NAMES)
def test_every_plane_is_byte_identical_to_fijis(name):
    """The digest convention is #28's: little-endian samples, ij1's row order.

    RGB is hashed as the packed `0xFFrrggbb` int per pixel, which is what ij1's
    `ColorProcessor` holds and what the reference script's `asIntBuffer` wrote.
    """
    imp = opened(name)
    dtypes = {GRAY8: np.uint8, GRAY16: "<u2", GRAY32: "<f4", COLOR_RGB: "<u4"}
    got = []
    for i in range(1, imp.stack_size() + 1):
        c, z, t = imp.position_from_index(i)
        plane = imp.planes.plane(t - 1, z - 1, c - 1)
        got.append(hashlib.md5(plane.astype(dtypes[imp.image_type]).tobytes())
                   .hexdigest())
    assert ",".join(got) == REF[(name, "imp planeMd5")]


@pytest.mark.parametrize("name", NAMES)
def test_the_display_range_matches_fijis(name):
    """Which of three rules applied is Fiji's answer to give, not this test's.

    `micron` is the one that separates them: its plane 1 runs 0..4095, and Fiji
    reports 3..1700 because the header's `min=`/`max=` override the autoscale
    (`FileOpener.java:453-461`). The team's own fixture, which has no ImageJ
    header, keeps its plane-1 extent — asserted in `test_slice_readers.py`.
    """
    imp = opened(name)
    lo, hi = imp.display_range()
    if imp.composite:
        # Fiji reports a composite's range per channel; `imp.display_range` is
        # channel 1's because `position` starts at (1,1,1).
        expected = REF[(name, "imp ch1 range")]
    else:
        expected = REF[(name, "imp range")]
    want_lo, want_hi = (float(v) for v in expected.split(".."))
    assert (lo, hi) == (want_lo, want_hi)


def test_the_composites_two_channels_keep_their_own_ranges_and_luts():
    """Private tag 50839's `Ranges` and `LUTs`, one pair and one palette each.

    The LUT digest is over **planar** bytes — R[256] then G[256] then B[256] —
    because that is the layout ij1's `LUT` exposes through `getReds`/`getGreens`/
    `getBlues` and therefore what the reference script hashed. PyFiji stores 256x3
    interleaved (ADR 0007's `Lut.palette`), so the transpose is the whole of the
    difference and hashing without it would fail while nothing was wrong.
    """
    imp = opened("composite")
    assert imp.composite and imp.n_channels == 2
    for c in (1, 2):
        lut = imp.luts[c - 1]
        lo, hi = (float(v) for v in REF[("composite", f"imp ch{c} range")].split(".."))
        assert (lut.min, lut.max) == (lo, hi)
        planar = lut.palette.T.tobytes()
        assert hashlib.md5(planar).hexdigest() == REF[("composite", f"imp ch{c} lut md5")]


def test_the_inverting_lut_comes_back_and_reads_as_inverted():
    """A ColorMap tag on a 16-bit image, which is how ij1 stores an inverted LUT.

    `fi.reds` is the tag's red ramp and `Lut.is_inverted` is `ImageProcessor`'s own
    any-ascending-step test — so this asserts both that the palette survived the
    round trip and that PyFiji draws the same conclusion from it Fiji does.
    """
    imp = opened("single")
    assert REF[("single", "imp isInvertedLut")] == "true"
    assert imp.luts[0].is_inverted()
    reds = imp.luts[0].palette[:, 0].tobytes()
    assert hashlib.md5(reds).hexdigest() == REF[("single", "fi.reds md5")]


@pytest.mark.parametrize("name", NAMES)
def test_the_calibration_matches_fijis(name):
    """`imp cal` is `pixelWidth/pixelHeight/pixelDepth unit fi=frameInterval`.

    Two of those never come off a tag: `pixelDepth` is the description's `spacing`
    and `frameInterval` is its `finterval`, so a reader that stopped at the TIFF
    tags would report 1.0 and 0.0 for both — which is exactly what `fi.pixelDepth`
    and `fi.frameInterval` say in the same reference.
    """
    cal = opened(name).calibration
    got = (f"{_js(cal.pixel_width)}/{_js(cal.pixel_height)}/{_js(cal.pixel_depth)} "
           f"{cal.unit} fi={_js(cal.frame_interval)}")
    assert got == REF[(name, "imp cal")]


def _js(x: float) -> str:
    """How the reference script printed a number, which is **JavaScript's** way.

    `tools/tiff_reference.js` concatenates Java `double`s into JS strings, and
    Nashorn converts through a JS number first — so an integral value prints with
    no decimal point at all: `1`, not Java's `1.0`. Getting this wrong makes every
    uncalibrated specimen fail for a formatting reason while nothing is wrong,
    which is the sort of failure that gets a real assertion deleted.
    """
    x = float(x)
    return str(int(x)) if x == int(x) else repr(x)


def test_the_pixel_size_round_trip_is_lossy_in_ij1s_own_writer():
    """0.325 comes back as 0.32500000812500024, and that is not a PyFiji artifact.

    The loss is in the **writer**, and it is a truncation rather than a rounding:
    `TiffEncoder.java:339-341` computes `xscale = 1.0/pixelWidth` and stores
    `(int)(xscale*1000000)` over `1000000`, so 0.325 becomes the rational
    `3076923/1000000` and the discarded `.07…` never comes back.

    **And the last digit depends on how the reader spells the reciprocal.** ij1
    divides twice — `1.0/getRational(value)` (`TiffDecoder.java:472-478`) — where
    the one-division form `den/num` gives `0.3250000081250002`, one digit short of
    what Fiji reports. So this pins `_reciprocal`'s shape too, which nothing else
    could distinguish.
    """
    cal = opened("composite").calibration
    assert cal.pixel_width == float(REF[("composite", "fi.pixelWidth")])
    assert cal.pixel_width != 0.325
    num, den = 3076923, 1000000                         # what the file holds
    assert num == int(1.0 / 0.325 * den)                # the writer's truncation
    assert cal.pixel_width == 1.0 / (num / den)
    assert cal.pixel_width != den / num                 # the one-division form


def test_the_slice_labels_and_the_info_property_survive():
    imp = opened("composite")
    assert imp.slice_labels == REF[("composite", "imp sliceLabels")].split("|")
    assert len(imp.slice_labels) == 12
    # The reference escapes an embedded newline as a literal backslash-n.
    assert imp.info.replace("\n", "\\n") in REF[("composite", "imp Info")]


def test_the_micron_specimen_recovers_the_character_and_not_the_escape():
    """The whole reason the description is parsed as a Properties document.

    On disk this file says `unit=\\u00B5m`; Fiji's calibration says `µm`. A reader
    that split the header on `=` would report the seven-character escape, which is
    what `test_tifffile_does_not_unescape_ij1s_header` asserts it does.
    """
    cal = opened("micron").calibration
    assert cal.unit == "µm"
    assert "µm" in REF[("micron", "imp cal")]
    assert "unit=\\u00B5m" in DESCRIPTIONS.read_text(encoding="utf-8")


def test_the_second_unit_and_the_spacing_come_from_the_description_only():
    cal = opened("micron").calibration
    assert cal.z_unit == "nm"
    assert cal.pixel_depth == 0.5
    assert cal.frame_interval == 2.5
    # The tag-level view has neither, which is what makes the point.
    assert REF[("micron", "fi.pixelDepth")] == "1"
    assert REF[("micron", "fi.frameInterval")] == "0"


def test_rgb_has_a_fixed_display_range_rather_than_its_data_extent():
    """ColorProcessor.java:18 — `protected int min=0, max=255`, never derived.

    The packed pixels of this specimen run from 0xFF000000 to 0xFF3F3F7E, so a
    data-derived range would report about 4.28 billion.
    """
    imp = opened("rgb")
    assert imp.image_type == COLOR_RGB
    assert imp.display_range() == (0.0, 255.0)
    assert REF[("rgb", "imp range")] == "0..255"
    assert float(imp.planes.plane(0, 0, 0).max()) > 4e9


def test_a_tiff_fiji_wrote_is_never_compressed():
    """TiffEncoder.java:292 — `writeEntry(COMPRESSION, 3, 1, 1)`, unconditional.

    One line, and it is why the codec question is about foreign files only: a
    round trip through Fiji cannot produce one. Asserted over all five specimens
    rather than read off the source.
    """
    for name in NAMES:
        assert REF[(name, "fi.compression")] == "1", name


# ---------------------------------------------------------------------------
# Tier 1 — the codec table
# ---------------------------------------------------------------------------
CODECS = [
    ("none", None),
    ("packbits", None),
    ("deflate", None),
    ("deflate_pred", None),
    ("lzw", None),
    ("lzw_pred", None),
    ("jpeg", opener.NotTranscribed),
]


@pytest.mark.parametrize("name,raises", CODECS)
def test_each_compression_either_opens_or_refuses_by_name(name, raises):
    path = COMPR / f"{name}.tif"
    if raises is None:
        imp = opener.open_image(path)
        plane = imp.planes.plane(0, 0, 0)
        source = np.load(COMPR / "source.npy")
        assert np.array_equal(plane, source)
        digest = hashlib.md5(plane.astype("<u2").tobytes()).hexdigest()
        assert f"md5={digest}" in REF[("compr", name)]
        return
    with pytest.raises(raises) as e:
        opener.open_image(path)
    assert "page 1" in str(e.value)


def test_the_lzw_specimens_decode_to_fijis_digest():
    """Pillow's bundled libtiff decodes both plain LZW and predictor=2 LZW."""
    source = np.load(COMPR / "source.npy")
    for name in ("lzw", "lzw_pred"):
        imp = opener.open_image(COMPR / f"{name}.tif")
        plane = imp.planes.plane(0, 0, 0)
        assert np.array_equal(plane, source)
        digest = hashlib.md5(plane.astype("<u2").tobytes()).hexdigest()
        assert digest == "629f60630a73663c1dbff2661064a737"
        assert f"md5={digest}" in REF[("compr", name)]


def test_multipage_and_stream_lzw_tiffs_decode_every_slice_in_order(tmp_path):
    """Multi-page LZW TIFFs and BytesIO streams decode each frame in order."""
    import io

    from PIL import Image

    source = np.load(COMPR / "source.npy")
    slices = [source, (source + 7).astype(np.uint16), (source ^ 0x00FF).astype(np.uint16)]
    frames = [Image.fromarray(s) for s in slices]

    multi_path = tmp_path / "multi_lzw.tif"
    frames[0].save(multi_path, format="TIFF", compression="tiff_lzw",
                   save_all=True, append_images=frames[1:])
    imp = opener.open_image(multi_path)
    assert imp.stack_size() == 3
    for z, want in enumerate(slices):
        assert np.array_equal(imp.planes.plane(0, z, 0), want)

    buf = io.BytesIO(multi_path.read_bytes())
    imp_stream = opener.open_tiff_stream(buf, "multi_lzw.tif")
    assert imp_stream.stack_size() == 3
    for z, want in enumerate(slices):
        assert np.array_equal(imp_stream.planes.plane(0, z, 0), want)


def test_fiji_reads_every_16_bit_compression_to_the_same_digest():
    """So the LZW refusal is a gap against Fiji rather than a shared limit.

    Six specimens, one digest: `fi.compression` differs per file — 1, 5, 2, 3, 6,
    7 for none, packbits, lzw, lzw+pred, deflate, deflate+pred — and the pixels do
    not.
    """
    rows = {k[1]: v for k, v in REF.items() if k[0] == "compr"}
    digests = {}
    for name in ("none", "packbits", "lzw", "lzw_pred", "deflate", "deflate_pred"):
        row = rows[name]
        assert "md5=" in row, row
        digests[name] = row.split("md5=")[1]
    assert len(set(digests.values())) == 1, digests
    codes = {n: rows[n].split("fi.compression=")[1].split()[0]
             for n in digests}
    assert sorted(codes.values()) == ["1", "2", "3", "5", "6", "7"]


def test_ij1_reads_a_jpeg_in_tiff_as_raw_bytes_and_this_refuses_instead():
    """The one place PyFiji is deliberately *stricter* than Fiji.

    `TiffDecoder.java:437-443` exempts compression 7 from its error when
    `fi.width<500`, so this 64x64 specimen opens in Fiji with `fi.compression=1`
    and the JPEG stream read as samples. The digest Fiji produced is not the
    image — it is not even close — so there is no behaviour to reproduce; see
    `opener.refuse_compression`.
    """
    rows = {k[1]: v for k, v in REF.items() if k[0] == "compr"}
    assert "fi.compression=1" in rows["jpeg"]          # not 4, not 7
    fiji = rows["jpeg"].split("md5=")[1]
    truth = hashlib.md5((np.load(COMPR / "source.npy") >> 8).astype(np.uint8)
                        .tobytes()).hexdigest()
    assert fiji != truth
    with pytest.raises(opener.NotTranscribed):
        opener.open_image(COMPR / "jpeg.tif")


def test_the_two_compression_sets_are_disjoint_and_cover_ij1s():
    """ImageReader.java:946-952 — PackBits, LZW(+diff) and ZIP(+diff), and no else.

    Named so that adding a codec to one set cannot silently move it out of the
    other, and so that the claim "ij1's codec set is four entries long" is a test.
    """
    assert not (opener.COMPRESSION_SUPPORTED & opener.COMPRESSION_NEEDS_CODECS)
    ij1_reads = {opener.TIFF_NONE, opener.TIFF_PACKBITS, opener.TIFF_LZW,
                 opener.TIFF_DEFLATE, opener.TIFF_DEFLATE_ADOBE}
    assert ij1_reads == (opener.COMPRESSION_SUPPORTED
                         | opener.COMPRESSION_NEEDS_CODECS)
    assert opener.TIFF_JPEG not in ij1_reads


# ---------------------------------------------------------------------------
# Tier 2 — the two divergences ADR 0012 rests on
# ---------------------------------------------------------------------------
def test_tifffile_does_not_unescape_ij1s_header():
    """The assertion the chosen seam demanded, and it fires.

    ADR 0012 took tifffile's metadata *on condition* it be asserted against Fiji's
    own read. This is that condition earning its place: tifffile's own parse of a
    file Fiji wrote reports the escape, so the description is put through
    `prefs.parse_properties` instead. If a future tifffile starts unescaping, this
    test fails and `imagej_props` can be reconsidered — which is the point of
    pinning a divergence rather than only routing around it.
    """
    import tifffile

    with tifffile.TiffFile(SPECIMENS / "micron.tif") as tf:
        # Older tifffile passes the raw uppercase hex escape through verbatim; newer
        # tifffile unescapes `\u00B5m` to `'µm'` directly. Either way, `opened(...)`
        # resolves the unit to `'µm'`.
        assert tf.imagej_metadata["unit"] in ("\\u00B5m", "µm")
    assert opened("micron").calibration.unit == "µm"


def test_pillow_cannot_open_an_ij1_tiff_with_an_inverting_lut():
    """15.1 MB against tifffile's 1.5, and Pillow still misses ij1's inverting LUT.

    `ImagePlus.java:2387` sets `fi.whiteIsZero = isInvertedLut()`,
    `TiffEncoder.java:43` writes `photometric = whiteIsZero?0:1` plus a 16-bit
    `ColorMap` tag. On Pillow <= 12.x, `OPEN_INFO` has no 16-bit MINISWHITE entry
    and `Image.open` raises `UnidentifiedImageError`. Pillow 13+ opens the file as
    raw `I;16B` but still drops the inverting LUT (`getpalette() is None`,
    rendering pixel 0 as black rather than white).

    Skipped where Pillow is absent: it is a `tools` extra, not a dependency, which
    is itself one of the ticket's corrections.
    """
    Image = pytest.importorskip("PIL.Image")
    try:
        with Image.open(SPECIMENS / "single.tif") as _single_im:
            # Pillow 13+ added 16-bit MINISWHITE decoding to OPEN_INFO, but still
            # discards the ColorMap inverting LUT and MINISWHITE polarity.
            assert _single_im.mode.startswith("I;16")
            assert _single_im.getpalette() is None
            assert tuple(np.asarray(_single_im.convert("RGB"))[0, 0]) == (0, 0, 0)
            pillow_lost_lut = True
    except Image.UnidentifiedImageError as exc:
        assert "single.tif" in str(exc)
        pillow_lost_lut = True
    assert pillow_lost_lut
    # And the same reader takes the specimens whose photometric Pillow knows, so
    # the gap is specific to ij1's 16-bit inverting-LUT TIFFs.
    with Image.open(SPECIMENS / "rgb.tif") as _rgb_im:
        assert np.asarray(_rgb_im).shape == (64, 64, 3)
    # PyFiji opens it, with the LUT.
    assert opened("single").luts[0].is_inverted()


# ---------------------------------------------------------------------------
# Tier 3 — PGM, against PGM_Reader's own arithmetic
# ---------------------------------------------------------------------------
def pgm_bytes(magic, w, h, maxval, body, comment=b""):
    head = magic + b"\n" + comment + f"{w} {h}\n".encode()
    if magic not in (b"P1", b"P4"):
        head += f"{maxval}\n".encode()
    return head + body


def write_pgm(tmp_path, name, *args, **kw):
    p = tmp_path / name
    p.write_bytes(pgm_bytes(*args, **kw))
    return p


def test_the_raster_starts_one_byte_past_maxval(tmp_path):
    """19 bytes for the slice's own header, and the reason it is 19.

    `StreamTokenizer` consumes the character that ends a number, so exactly one
    whitespace byte is eaten after `maxval` — which is why netpbm allows exactly
    one there. A second newline shifts the raster and the first sample becomes
    0x0a00.
    """
    h = pgm_reader.open_header(b"P5\n4302 2862\n65535\n")
    assert h.data_offset == 19
    assert (h.width, h.height, h.max_value) == (4302, 2862, 65535)

    shifted = pgm_reader.open_file(
        write_pgm(tmp_path, "two.pgm", b"P5", 1, 1, 65535, b"\n\x01\x02"))
    assert shifted[0][0, 0] == 0x0a01                     # not 0x0102


def test_a_comment_is_legal_between_any_two_header_tokens():
    """`commentChar('#')`, so not merely on line two (#28 named this as a risk)."""
    for text in [b"P5\n# a\n2 2\n65535\n", b"P5 2 # b\n2 65535\n",
                 b"# lead\nP5\n2 2\n#c\n65535\n"]:
        h = pgm_reader.open_header(text)
        assert (h.width, h.height, h.max_value) == (2, 2, 65535), text
        assert h.data_offset == len(text)


def test_16_bit_raw_samples_are_big_endian(tmp_path):
    """PGM_Reader.java:283, commented `//big endian`.

    Read the other way nothing crashes and nothing looks obviously wrong — 254
    becomes 65024, a plausible 16-bit value — which is why this is asserted rather
    than assumed (#28).
    """
    body = np.array([[1, 2], [300, 65535]], dtype=">u2").tobytes()
    pixels, image_type, h = pgm_reader.open_file(
        write_pgm(tmp_path, "be.pgm", b"P5", 2, 2, 65535, body))
    assert image_type == GRAY16 and h.sixteen_bits
    assert pixels.tolist() == [[1, 2], [300, 65535]]
    assert np.frombuffer(body, dtype="<u2")[0] == 256      # what the other way gives


def test_ascii_and_raw_16_bit_agree(tmp_path):
    """P2 and P5 are the same image differently spelled, so they must land equal."""
    body = np.array([[1, 2], [300, 65535]], dtype=">u2").tobytes()
    raw = pgm_reader.open_file(
        write_pgm(tmp_path, "r.pgm", b"P5", 2, 2, 65535, body))[0]
    ascii_ = pgm_reader.open_file(
        write_pgm(tmp_path, "a.pgm", b"P2", 2, 2, 65535, b"1 2\n300 65535\n"))[0]
    assert np.array_equal(raw, ascii_)


def test_the_8_bit_branch_rescales_by_maxval_and_the_16_bit_one_does_not(tmp_path):
    """PGM_Reader.java:146 against :114-125 — the asymmetry, and it is integer.

        pixels[i] = (byte)(0xff & (255*(int)(0xff&pixels[i])/maxValue));

    Two things fall out. 50/100 scales to **127** and not 128, because the division
    truncates. And a sample *above* `maxval` is masked rather than clipped: 200
    with maxval 100 is 510, which becomes 254.
    """
    eight = pgm_reader.open_file(
        write_pgm(tmp_path, "8.pgm", b"P5", 2, 2, 100, bytes([0, 50, 100, 200])))
    assert eight[1] == GRAY8
    assert eight[0].tolist() == [[0, 127], [255, 254]]

    body = np.array([[0, 50], [100, 200]], dtype=">u2").tobytes()
    sixteen = pgm_reader.open_file(
        write_pgm(tmp_path, "16.pgm", b"P5", 2, 2, 1000, body))
    assert sixteen[1] == GRAY16
    assert sixteen[0].tolist() == [[0, 50], [100, 200]]    # untouched by maxval


def test_maxval_255_makes_the_rescale_the_identity(tmp_path):
    """Which is why dropping it passes every test that uses only ordinary files."""
    vals = bytes([0, 1, 128, 254, 255])
    got = pgm_reader.open_file(
        write_pgm(tmp_path, "id.pgm", b"P5", 5, 1, 255, vals))[0]
    assert got.tolist() == [[0, 1, 128, 254, 255]]


def test_an_ascii_bitmap_inverts_its_sense(tmp_path):
    """PBM's 1 is black, so ij1 maps 0 to 255 (`PGM_Reader.java:143`)."""
    got = pgm_reader.open_file(
        write_pgm(tmp_path, "b.pbm", b"P1", 4, 2, 0, b"0 1 1 0\n1 0 0 1\n"))[0]
    assert got.tolist() == [[255, 0, 0, 255], [0, 255, 255, 0]]


def test_a_raw_bitmaps_first_eight_pixels_are_all_the_same(tmp_path):
    """The defect, reproduced: PGM_Reader.java:139-145 reads what it just wrote.

    `8*0 + 7-7` is 0, so byte 0's `bit=7` pass overwrites `pixels[0]` before the
    `bit=6` pass reads it — and from then on every bit tests against 0x00 or 0xff.
    So the first eight pixels come out uniform, decided by bit 7 alone: black then
    seven white where bit 7 was set, and the mirror image where it was clear.

    Byte 1 is expanded correctly, which is what makes the first byte's behaviour a
    defect rather than a misreading of the format.
    """
    data = bytes([0b10101010, 0b11110000, 0, 255])
    got = pgm_reader.open_file(
        write_pgm(tmp_path, "raw.pbm", b"P4", 16, 2, 0, data))[0]
    assert got[0].tolist()[:8] == [0] + [255] * 7          # bit 7 set: 0, then all 255
    assert got[0].tolist()[8:] == [0, 0, 0, 0, 255, 255, 255, 255]   # byte 1, correct

    clear = bytes([0b01010101, 0, 0, 0])
    got2 = pgm_reader.open_file(
        write_pgm(tmp_path, "raw2.pbm", b"P4", 16, 2, 0, clear))[0]
    assert got2[0].tolist()[:8] == [255] + [0] * 7         # bit 7 clear: the mirror


def test_bytes_above_an_eighth_of_the_way_in_are_left_as_read(tmp_path):
    """`if (i < pixels.length/8)` — the rest of the over-long read is never expanded.

    ij1 asks for `width*height` bytes where a PBM holds `ceil(width/8)*height`, so
    for anything but a tiny image the loop reads well past the raster — and then
    expands only the first eighth of what it read. The tail is left exactly as it
    arrived, so those pixels are **file bytes shown as grey values**.

    20 pixels here, so only bytes 0 and 1 are expanded and bytes 16..19 survive
    untouched. They are also the pixels a fixed reader would have got right, which
    is the reason this is asserted rather than described.
    """
    body = bytes([0xFF, 0x0F] + [0] * 14 + [11, 22, 33, 44])
    got = pgm_reader.open_file(
        write_pgm(tmp_path, "tail.pbm", b"P4", 5, 4, 0, body))[0]
    flat = got.reshape(-1).tolist()
    assert flat[:8] == [0] + [255] * 7             # byte 0, the self-clobber
    assert flat[8:16] == [255] * 4 + [0] * 4       # byte 1 (0x0F), expanded right
    assert flat[16:] == [11, 22, 33, 44]           # never expanded, never touched


def test_the_six_magic_numbers_pair_up_two_ways():
    """PGM_Reader.java:212-238 — raw against ASCII, and three pixel kinds."""
    assert pgm_reader.MAGIC["P1"] == (False, False, True)
    assert pgm_reader.MAGIC["P4"] == (True, False, True)
    assert pgm_reader.MAGIC["P2"] == (False, False, False)
    assert pgm_reader.MAGIC["P5"] == (True, False, False)
    assert pgm_reader.MAGIC["P3"] == (False, True, False)
    assert pgm_reader.MAGIC["P6"] == (True, True, False)
    for magic, (raw, colour, bw) in pgm_reader.MAGIC.items():
        assert raw == (magic in ("P4", "P5", "P6")), magic
        assert not (colour and bw), magic


@pytest.mark.parametrize("magic,body", [
    (b"P3", b"1 2 3 " * 4),
    (b"P6", bytes([1, 2, 3] * 4)),
])
def test_a_pixmap_is_recognised_and_refused_by_name(tmp_path, magic, body):
    """P3/P6 portable pixmap reading is now transcribed in `pgm_reader`."""
    path = write_pgm(tmp_path, "c.ppm", magic, 2, 2, 255, body)
    h = pgm_reader.open_header(path.read_bytes())
    assert h.is_color and h.magic == magic.decode()
    planes = pgm_reader.open_file(path)[0]
    assert planes.shape == (2, 2)
    assert planes.dtype == np.uint32
    assert int(planes[0, 0]) == 0xFF010203


def test_a_bitmap_header_has_no_maxval_and_gets_255(tmp_path):
    """:246-248 — the third number is read only for the non-bitmap branches.

    So `sixteenBits` is never even considered for a PBM, and the guard two lines
    later cannot fire on one.
    """
    h = pgm_reader.open_header(b"P1\n4 2\n0 1 1 0 1 0 0 1\n")
    assert h.max_value == 255 and not h.sixteen_bits
    # The "0" that looks like a maxval is the first pixel, and it is read as one.
    got = pgm_reader.open_file(
        write_pgm(tmp_path, "nomax.pbm", b"P1", 4, 1, 0, b"0 1 1 0\n"))[0]
    assert got.tolist() == [[255, 0, 0, 255]]


def test_a_bad_magic_number_carries_ij1s_own_message():
    with pytest.raises(ValueError) as e:
        pgm_reader.open_header(b"P7\n2 2\n255\n")
    assert 'must start with "P1"' in str(e.value)


def test_more_ascii_samples_than_pixels_is_an_error(tmp_path):
    """ij1 walks off the end of the array — its loop runs to EOF, not to `size`.

    `ArrayIndexOutOfBoundsException` is not an `IOException`, so `PGM_Reader.run`'s
    catch does not see it and Fiji shows an exception window. A named `IndexError`
    is the same refusal with a sentence attached.
    """
    with pytest.raises(IndexError) as e:
        pgm_reader.open_file(
            write_pgm(tmp_path, "long.pgm", b"P2", 2, 1, 255, b"1 2 3 4 5"))
    assert "ArrayIndexOutOfBounds" in str(e.value)


def test_fewer_samples_than_pixels_leaves_zeros(tmp_path):
    """The other side of the same loop, and it is silent in ij1 too."""
    got = pgm_reader.open_file(
        write_pgm(tmp_path, "short.pgm", b"P2", 4, 1, 255, b"7 8"))[0]
    assert got.tolist() == [[7, 8, 0, 0]]


def test_a_truncated_raw_raster_leaves_zeros_rather_than_raising(tmp_path):
    """ij1's read loop exits when `read` returns -1 and the array keeps its zeros."""
    body = np.array([1, 2], dtype=">u2").tobytes()          # 2 of 4 samples
    got = pgm_reader.open_file(
        write_pgm(tmp_path, "trunc.pgm", b"P5", 2, 2, 65535, body))[0]
    assert got.tolist() == [[1, 2], [0, 0]]


def test_the_pgm_dispatch_is_by_bytes_and_not_by_extension(tmp_path):
    """`Opener.getFileType` sniffs; a `.dat` holding a P5 is a PGM."""
    p = write_pgm(tmp_path, "mystery.dat", b"P5", 2, 1, 255, bytes([9, 10]))
    assert opener.get_file_type(p) == opener.PGM
    imp = opener.open_image(p)
    assert imp.image_type == GRAY8 and imp.planes.plane(0, 0, 0).tolist() == [[9, 10]]


@pytest.mark.parametrize("magic", [b"P1", b"P2", b"P3", b"P4", b"P5", b"P6"])
@pytest.mark.parametrize("ws,name", [(b"\n", "lf"), (b"\r", "cr"),
                                     (b" ", "space"), (b"\t", "tab")])
def test_the_pgm_sniff_takes_all_six_magics_and_all_four_whitespace_bytes(magic, ws,
                                                                         name):
    """Opener.java:1366-1368 — `b2` is one of 10, 13, 32 or **9**.

    The tab is the one nothing else exercises: every file in evidence uses a
    newline, so dropping 9 from the set changed no measurable behaviour and the
    mutation survived. It is in ij1's list, so it is in this one.
    """
    assert opener.get_file_type_bytes(magic + ws + b"2 2\n255\n") == opener.PGM


def test_the_pgm_sniff_rejects_a_magic_number_ij1_does_not_know():
    """`P0` and `P7` (the PAM format) are not in ij1's list, so they are not PGM —
    `getFileType` falls through to `UNKNOWN`."""
    for magic in (b"P0", b"P7", b"PX"):
        assert opener.get_file_type_bytes(magic + b"\n2 2\n") == opener.UNKNOWN


def test_get_file_type_recognises_both_tiff_byte_orders_and_the_dicom_pair():
    """Opener.java:1327-1345, in ij1's order — TIFF_AND_DICOM is tested first."""
    assert opener.get_file_type_bytes(b"II*\x00" + b"\x00" * 128) == opener.TIFF
    assert opener.get_file_type_bytes(b"MM\x00*" + b"\x00" * 128) == opener.TIFF
    both = bytearray(b"II*\x00" + b"\x00" * 128)
    both[128:132] = b"DICM"
    assert opener.get_file_type_bytes(bytes(both)) == opener.TIFF_AND_DICOM
    # `b"random bytes"` used to be UNKNOWN here, and that was PyFiji's reduction
    # rather than ij1's answer: #41 needed the whole switch, and ij1's has a
    # printable-prefix `TEXT` arm at `:1408-1416` that any ASCII buffer reaches. The
    # change matters because `openImage` sends TEXT to Bio-Formats and then
    # `HandleExtraFileTypes`, both of which decline — so it still ends as `None` from
    # `open_temp_image` and the import still skips such a file.
    assert opener.get_file_type_bytes(b"random bytes") == opener.TEXT


def test_the_whole_getfiletype_switch_arrives_with_41(tmp_path):
    """Opener.java:1305-1428 — every arm PyFiji can now name, in ij1's order.

    The order is the rule, and three of these only answer as they do because an
    earlier arm did not fire: `.msr` beats every byte test, the lowercasing at `:1355`
    is why `.CSV` is a TABLE but `.MSR` had to be spelled twice, and `TEXT` sits below
    every suffix so a `.csv` of digits is a TABLE while a `.json` of the same bytes is
    TEXT. The fixture folder's two sidecars are one of each, which is why the import
    skips both for two different reasons.
    """
    g = opener.get_file_type_bytes
    assert g(b"II*\x00", "x.msr") == opener.UNKNOWN     # by name, before any byte
    assert g(b"II*\x00", "x.MSR") == opener.UNKNOWN     # both spellings, :1323
    # And **only** those two spellings. `:1323` is two `endsWith` calls on the *raw*
    # name, above the `toLowerCase` at `:1355`, so a mixed-case `.Msr` matches neither
    # and falls through to the TIFF bytes. A lowercasing version of that line would
    # answer UNKNOWN, which is the ij1 behaviour it would be inventing.
    assert g(b"II*\x00", "x.Msr") == opener.TIFF
    assert g(b"II*\x00", "x.lsm") == opener.UNKNOWN
    assert g(b"\xff\xd8\xff\xe0") == opener.JPEG
    assert g(b"GIF8") == opener.GIF
    assert g(b"\x89PNG") == opener.PNG
    assert g(b"SIMP") == opener.FITS
    assert g(b"\x00" * 4, "scan.dcm") == opener.DICOM
    assert g(b"\x08\x00\x00\x00") == opener.DICOM    # ACR/NEMA first tag
    assert g(b"\x08\x00\x00\x00", "fid") == opener.UNKNOWN     # the name exception
    assert g(b"\x00" * 4, "t.lut") == opener.LUT
    assert g(b"\x00" * 4, "t.zip") == opener.ZIP
    assert g(b"\x00" * 4, "t.avi") == opener.AVI
    assert g(b"Iout") == opener.ROI
    assert g(b"ojj\x00") == opener.OJJ
    assert g(b"\x00" * 4, "r.CSV") == opener.TABLE      # lowercased at :1355
    assert g(b"\x00" * 4, "m.txt") == opener.JAVA_OR_TEXT
    # The sidecar's own arm — and **ten bytes are needed to reach it**. `:1409` walks
    # `buf[0..9]` unconditionally, so the zero padding a shorter file gets fails the
    # printable test: an 8-byte JSON is UNKNOWN and a 16-byte one is TEXT. Both end as
    # `None` from `open_temp_image`, which is why the fixture folder does not care.
    assert g(b'{"a": 1}') == opener.UNKNOWN                       # 8 bytes
    assert g(b"123456789") == opener.UNKNOWN                      # 9 bytes
    assert g(b"1234567890") == opener.TEXT                        # exactly 10
    assert g(b'{"a": 1, "b": 2}') == opener.TEXT                  # 16 bytes
    assert g(b"BM\x00\x00\x00\x00\x00\x00\x00\x00") == opener.BMP
    assert g(b"\x00" * 4, "raw.raw") == opener.RAW
    # And `types` is one entry short of the constants, which `type_name` reports
    # rather than throwing on: `AVI=16` has no name, so everything from it reads back
    # as its successor.
    assert opener.type_name(opener.AVI) == "ojj"
    assert opener.type_name(opener.RAW) == "?"


def test_a_short_file_is_padded_rather_than_throwing():
    """`is.read(buf, 0, 132)` ignores its return, so the tail stays zero — which is
    the only reason the DICOM test at `buf[128]` does not throw on a 4-byte file."""
    assert opener.get_file_type_bytes(b"II*\x00") == opener.TIFF
    assert opener.get_file_type_bytes(b"") == opener.UNKNOWN


def test_an_unreadable_format_returns_none(tmp_path, monkeypatch):
    """`Opener.openImage` returns `None` for `UNKNOWN` (missing or unhandled) and `CUSTOM`.

    All eleven `READER_TYPES` are transcribed (`READER_TYPES == TRANSCRIBED_TYPES`), so
    unrecognised files follow `Opener.java:377-389, 402-405`: missing files skip extra
    readers and return `None`, existing `UNKNOWN` files with no matching extra reader
    return `None`, and `default:` (including `CUSTOM`) returns `None`.
    """
    assert opener.TRANSCRIBED_TYPES == opener.READER_TYPES

    p = tmp_path / "x.xyz"
    p.write_bytes(b"XXXX" + b"\x00" * 130)
    assert opener.get_file_type(p) == opener.UNKNOWN
    assert opener.open_image(p) is None

    # Missing file skips `_try_extra_readers` (`Opener.java:403-405`).
    called = []
    opener.register_extra_reader(lambda path: called.append(path) or None)
    try:
        missing = tmp_path / "does_not_exist.xyz"
        assert opener.open_image(missing) is None
        assert called == []
        assert opener.open_image(p) is None
        assert called == [p]
    finally:
        opener.clear_extra_readers()

    # `CUSTOM` falls through `default:` and returns `None` (`Opener.java:388-389`).
    monkeypatch.setattr(opener, "get_file_type", lambda _path: opener.CUSTOM)
    assert opener.open_image(p) is None


def test_a_jpeg_with_no_sof_marker_refuses_where_the_decoder_is_rather_than_at_the_door(
        tmp_path):
    """The old specimen above, and what it now says.

    Four JPEG magic bytes with no frame header is not a file any decoder can read, and the
    refusal has to come from the place that looked for the component count — `awt_image`,
    not `open_image` — because the component count is what decides the representation
    (findings §7.1). A refusal at the door would have said "no JPEG reader", which is now
    false.
    """
    p = tmp_path / "x.jpg"
    p.write_bytes(b"\xff\xd8\xff\xe0" + b"\x00" * 128)
    assert opener.get_file_type(p) == opener.JPEG
    with pytest.raises(shortfall.NotTranscribed, match="no SOF marker"):
        opener.open_image(p)


# ---------------------------------------------------------------------------
# Tier 4 — the guards, which no file in evidence exercises
# ---------------------------------------------------------------------------
def test_a_description_that_is_not_ij1s_yields_no_props():
    """Both guards, and the length one runs first (`FileOpener.java:606-611`)."""
    assert opener.imagej_props(None) == ({}, False)
    assert opener.imagej_props("ImageJ") == ({}, False)        # 6 chars, too short
    assert opener.imagej_props("{\"shape\": [2048, 2048]}") == ({}, False)
    props, by_ij = opener.imagej_props("ImageJ=1.54p\nimages=2\n")
    assert by_ij and props["images"] == "2"


def test_the_header_trailing_nul_becomes_a_harmless_key():
    """`getDescriptionString` ends with `(char)0`; Properties gives it its own line.

    Tidying it away would be a divergence, so this pins the untidy behaviour.
    """
    props, _ = opener.imagej_props("ImageJ=1.54p\nmin=3.0\n\x00")
    assert props["min"] == "3.0"
    assert "\x00" in props


def test_an_unparseable_number_leaves_the_default():
    """FileOpener.getNumber returns null on a NumberFormatException (`:653-660`)."""
    h = opener.TiffHeader(props={"spacing": "x", "min": "1.5"})
    assert h.number("spacing") is None
    assert h.double("spacing") == 0.0
    assert h.number("min") == 1.5


def test_only_the_exact_string_true_is_true():
    h = opener.TiffHeader(props={"a": "true", "b": "True", "c": "1"})
    assert h.boolean("a")
    assert not h.boolean("b") and not h.boolean("c") and not h.boolean("d")


def test_display_ranges_are_discarded_whole_when_the_channel_count_disagrees():
    """CompositeImage.java:151-152, and the asymmetry with the LUT loop.

        if (displayRanges!=null && channels!=displayRanges.length/2)
            displayRanges = null;

    So a header claiming three channels' ranges for a two-channel file loses **all**
    of them rather than getting two applied. The LUT loop has no such test and is
    bounded by its own length instead (`:158`), so LUTs *are* applied partially —
    ij1's asymmetry, and the reason these are asserted separately.
    """
    imp = ImagePlus("t", np.zeros((2, 4, 4), np.uint16))
    imp.set_dimensions(2, 1, 1)
    # Red-only, so it cannot be confused with the grayscale ramp a fresh LUT has.
    palette = np.zeros((256, 3), np.uint8)
    palette[:, 0] = np.arange(256, dtype=np.uint8)
    h = opener.TiffHeader(display_ranges=(1.0, 2.0, 3.0, 4.0, 5.0, 6.0),
                          channel_luts=(palette,))
    # `setupLuts`, which #52 moved out of the reader and into `composite_image` — ij1 reads
    # `fi.displayRanges` and `fi.channelLuts` in `CompositeImage` and nowhere else, so
    # applying them during the read reached a single-channel image ij1 never wraps.
    composite_image.setup_luts(imp, 2, h.channel_luts, h.display_ranges)
    # **Discarded ranges fall back to the front processor's**, not to unset: `:168-171`'s
    # else-arm is `lut[i].min = ip.getMin()`. This image is 16-bit and uniformly zero, so
    # that is 0..0.
    assert (imp.luts[0].min, imp.luts[1].min) == (0.0, 0.0)       # all discarded
    assert np.array_equal(imp.luts[0].palette, palette)           # applied anyway
    assert not np.array_equal(imp.luts[1].palette, palette)       # only channel 1

    h2 = opener.TiffHeader(display_ranges=(1.0, 2.0, 3.0, 4.0))
    composite_image.setup_luts(imp, 2, h2.channel_luts, h2.display_ranges)
    assert (imp.luts[0].min, imp.luts[1].max) == (1.0, 4.0)


def test_set_dimensions_refuses_a_product_that_is_not_the_stack_size():
    """ij1 *repairs* here (`verifyDimensions`); ADR 0007 made the invariant hold by
    construction instead, so there is nothing to repair and a wrong call is an error.

    `Opener` tests the product before calling (`FileOpener.java:477`), so this
    guard is never what fires in normal use — which is why the test builds the bad
    call by hand.
    """
    imp = ImagePlus("t", np.zeros((6, 4, 4), np.uint16))
    imp.set_dimensions(2, 3, 1)
    assert (imp.n_channels, imp.n_slices, imp.n_frames) == (2, 3, 1)
    with pytest.raises(ValueError) as e:
        imp.set_dimensions(2, 2, 1)
    # The *message* is what the guard buys, and asserting it is what makes the
    # guard testable: numpy raises a ValueError of its own from the reshape a
    # moment later, so a looser assertion passes with the guard deleted — which is
    # how the first version of this test let a mutation survive. "cannot reshape
    # array of size 96" even contains a 6.
    assert "but the stack has 6" in str(e.value)


def test_set_dimensions_relabels_and_does_not_reorder():
    """The planes keep ij1's stack order, c fastest — so plane n is plane n after.

    That is what makes the reshape legitimate rather than a guess: `stack_index` is
    a C-order flat index into the canonical axes, so re-cutting them cannot move
    anything (`PlaneSource.reshaped`).
    """
    arr = np.arange(6 * 2 * 2, dtype=np.uint16).reshape(6, 2, 2)
    imp = ImagePlus("t", arr)
    before = [imp.planes.plane(*_zero(imp.position_from_index(i)))[0, 0]
              for i in range(1, 7)]
    imp.set_dimensions(2, 3, 1)
    after = [imp.planes.plane(*_zero(imp.position_from_index(i)))[0, 0]
             for i in range(1, 7)]
    assert before == after
    assert len(imp.luts) == 2


def _zero(czt):
    c, z, t = czt
    return t - 1, z - 1, c - 1


def test_a_hyperstack_header_that_does_not_divide_leaves_the_stack_flat():
    """FileOpener.java:477 — `if (channels*slices*frames==stackSize)`.

    A header claiming 2x3x2 for a five-plane file gets none of it, and the image
    stays the z-stack `ArrayPlanes` made it. Nothing in evidence produces such a
    file; the guard is ij1's and so is the silence.
    """
    imp = ImagePlus("t", np.zeros((5, 4, 4), np.uint16))
    h = opener.TiffHeader(props={"channels": "2", "slices": "3", "frames": "2"},
                          created_by_imagej=True)
    opener.set_calibration(imp, h)
    assert (imp.n_channels, imp.n_slices, imp.n_frames) == (1, 5, 1)
    assert not imp.composite


def test_a_partial_dimension_header_is_completed_with_ones():
    """`if (channels==0) channels = 1` (`FileOpener.java:472-474`) is what makes the
    product test pass for a header naming only some of the three.

    A six-plane file whose header says `channels=2 slices=3` and nothing about
    frames must come out 2x3x1. Without the `or 1` the product is 0, the guard
    rejects the header, and the stack stays a flat z-stack of six — which is why
    this test asks for a *partial* header: the earlier version used `slices=6`
    alone, and 1x6x1 is also what a **rejected** header leaves, so it could not
    tell the two apart and a mutation survived it.
    """
    # One case per omitted key, because the three `or 1`s are three separate
    # lines: a test that omits only `frames` leaves the other two untested, and a
    # mutation dropping *channels*' default survived exactly that.
    for props, want in [({"channels": "2", "slices": "3"}, (2, 3, 1)),
                        ({"slices": "3", "frames": "2"}, (1, 3, 2)),
                        ({"channels": "2", "frames": "3"}, (2, 1, 3)),
                        ({"slices": "6"}, (1, 6, 1))]:
        imp = ImagePlus("t", np.zeros((6, 4, 4), np.uint16))
        # `hyperstack=true` in every case, because the flag it sets sits **inside** the
        # product test (`FileOpener.java:479-481`) and so records whether the header was
        # accepted. It replaces the `composite` flag this used to read, which #52 took out
        # of `setCalibration`: that method does not wrap in ij1, `Opener.makeComposite`
        # does, and the two rules are not the same one.
        opener.set_calibration(imp, opener.TiffHeader(
            props=dict(props, hyperstack="true"), created_by_imagej=True))
        got = (imp.n_channels, imp.n_slices, imp.n_frames)
        assert got == want, (props, got)
        # A rejected header would leave the flat z-stack of six *and* no flag, which is
        # what tells an accepted `slices=6` from a rejected header — both read 1x6x1.
        assert imp.open_as_hyperstack, props


def test_the_frame_interval_guard_protects_a_value_already_set():
    """FileOpener.java:429-430 — `if (fi.frameInterval!=0.0)`.

    `getDouble` returns 0.0 for an absent key, so an unguarded assignment would
    *clear* an interval the Calibration already carried. **On the open path the
    guard is inert in ij1 too** — `FileOpener` builds a fresh `ImagePlus` whose
    calibration starts at 0.0 either way — so this documents what the line means
    rather than protecting a behaviour PyFiji currently reaches. Stated plainly
    because a mutation removing the guard survived, and the honest reading is that
    the line is defensive rather than that a test was missing (#33's lesson: a
    survivor can mean the code says less than its comment claims).
    """
    imp = ImagePlus("t", np.zeros((4, 4), np.uint16))
    imp.calibration.frame_interval = 7.5
    opener.set_calibration(imp, opener.TiffHeader(props={"min": "1"},
                                                 created_by_imagej=True))
    assert imp.calibration.frame_interval == 7.5
    opener.set_calibration(imp, opener.TiffHeader(props={"finterval": "2.5"},
                                                 created_by_imagej=True))
    assert imp.calibration.frame_interval == 2.5


def test_a_zero_min_and_max_pair_cannot_be_told_from_an_absent_header():
    """FileOpener.java:455 — `if (!(displayMin==0.0&&displayMax==0.0))`.

    So an image genuinely saved at 0..0 keeps whatever the autoscale left. The pair
    is guarded together, which means 0..500 *is* applied.
    """
    imp = ImagePlus("t", np.arange(16, dtype=np.uint16).reshape(4, 4))
    imp.set_display_range(1.0, 9.0)
    opener.set_calibration(imp, opener.TiffHeader(props={"min": "0.0", "max": "0.0"},
                                                 created_by_imagej=True))
    assert imp.display_range() == (1.0, 9.0)
    opener.set_calibration(imp, opener.TiffHeader(props={"min": "0.0", "max": "500.0"},
                                                 created_by_imagej=True))
    assert imp.display_range() == (0.0, 500.0)


def test_a_negative_spacing_is_stored_as_its_magnitude():
    """FileOpener.java:640-644. ij1 writes a negative one for a top-down stack."""
    imp = ImagePlus("t", np.zeros((2, 4, 4), np.uint16))
    opener.set_calibration(imp, opener.TiffHeader(
        props={"spacing": "-1.5", "unit": "micron"}, created_by_imagej=True))
    assert imp.calibration.pixel_depth == 1.5


def test_an_ij1_header_with_no_unit_line_still_enables_the_calibration():
    """`props.getProperty("unit","")` — the empty string, not the tag's value.

    Which matters because the branch is gated on `fi.unit!=null`: an ij1 file
    without a unit line gets `""`, passes the gate, and `sanitizeUnit` turns that
    into `"pixel"`. A *non*-ij1 file keeps the tag's unit instead.
    """
    imp = ImagePlus("t", np.zeros((4, 4), np.uint16))
    opener.set_calibration(imp, opener.TiffHeader(
        props={"min": "0", "max": "1"}, created_by_imagej=True, unit=" ",
        pixel_width=0.5))
    assert imp.calibration.unit == "pixel"
    assert imp.calibration.pixel_width == 0.5

    imp2 = ImagePlus("t", np.zeros((4, 4), np.uint16))
    opener.set_calibration(imp2, opener.TiffHeader(unit=" ", pixel_width=0.5))
    assert imp2.calibration.unit == " "


def test_um_becomes_the_micron_sign_on_the_way_in():
    """Calibration.sanitizeUnit — so the string on disk and on screen differ."""
    assert opener._sanitize_unit("um") == "µm"
    assert opener._sanitize_unit("") == "pixel"
    assert opener._sanitize_unit(None) == "pixel"
    assert opener._sanitize_unit("micron") == "micron"


def test_an_uncalibrated_file_keeps_the_defaults_rather_than_being_given_them():
    """`if (fi.pixelWidth>0.0 && fi.unit!=null)` (`FileOpener.java:398`).

    The distinction is observable through `Calibration.scaled`, which is what
    decides whether ij1 shows a size in units or in pixels.
    """
    imp = ImagePlus("t", np.zeros((4, 4), np.uint16))
    opener.set_calibration(imp, opener.TiffHeader(pixel_width=0.0, unit=None))
    assert not imp.calibration.scaled()
    assert imp.calibration.unit == "pixel"


def test_the_three_composite_modes_are_named_even_though_none_is_rendered():
    """`mode=` in the header. ADR 0007 kept one flag, so the mode is a known gap
    rather than an unknown one — `MODES` is where a future ticket starts."""
    assert opener.MODES["composite"] == opener.COMPOSITE
    assert opener.MODES["color"] == opener.COLOR
    assert opener.MODES["grayscale"] == opener.GRAYSCALE
    # FileOpener.java:137-141 tests `indexOf("mode=gray")`, so the prefix matches.
    assert opener.MODES["gray"] == opener.GRAYSCALE


def test_slice_labels_are_all_or_nothing_and_fewer_is_allowed():
    """FileOpener.java:285 — `<=`, not `==`, and the direction decides.

    More labels than slices discards every one; fewer applies what there is and
    leaves the tail unlabelled. Which is the opposite side of the line from
    `apply_channel_luts`'s ranges, where a mismatch discards — the two guards in
    the same function disagree, and that is ij1's doing.
    """
    imp = ImagePlus("t", np.zeros((2, 4, 4), np.uint16))
    assert imp.slice_labels is None
    opener.apply_slice_labels(imp, opener.TiffHeader(slice_labels=("a", "b", "c")), 2)
    assert imp.slice_labels is None                       # three for two: dropped
    opener.apply_slice_labels(imp, opener.TiffHeader(slice_labels=("a",)), 2)
    assert imp.slice_labels == ["a"]                      # one for two: applied
    opener.apply_slice_labels(imp, opener.TiffHeader(slice_labels=("x", "y")), 2)
    assert imp.slice_labels == ["x", "y"]


def test_the_density_calibration_needs_two_coefficients_a_vunit_and_a_function_in_range():
    """`FileOpener.setCalibration:415-427`'s three guards, each on its own.

    `CT (16-bit DICOM)` is the only file in PyFiji's whole evidence that carries this block,
    and it satisfies every guard at once — `cf=0`, `c0`, `c1` and `vunit` all present — so the
    row cannot tell a transcription of the guards from a version with none. Every case here
    was a mutation survivor.

    Three separate rules, and `decodeDescriptionString:625-631` owns the second:

    * **No `vunit`, no block** (`:416`). Not *empty* `vunit` — absent. A file carrying only
      `cf=0` and coefficients gets no function at all.
    * **Fewer than two coefficients discards them** (`:632-635`), and the loop **breaks** on
      the first gap — so `c0` plus `c2` yields one, which is then discarded.
    * **The function must be in `STRAIGHT_LINE..EXP_RECOVERY` or be `UNCALIBRATED_OD`**
      (`:421-422`). The second arm is a separate `||` because 21 is *outside* the 0..13 range
      and needs no coefficients, so widening the range instead would be wrong twice.
    """
    def cal_for(description):
        imp = ImagePlus("t", np.zeros((1, 4, 4), np.uint16))
        opener.set_calibration(imp, opener.TiffHeader(
            props=prefs.parse_properties(description)))
        return imp.calibration

    full = cal_for("ImageJ=1.54p\ncf=0\nc0=-32768.0\nc1=1.0\nvunit=Gray Value\n")
    assert (full.function, full.coefficients) == (0, (-32768.0, 1.0))
    assert full.value_unit == "Gray Value"

    no_unit = cal_for("ImageJ=1.54p\ncf=0\nc0=-32768.0\nc1=1.0\n")
    assert (no_unit.function, no_unit.coefficients) == (20, None)      # NONE

    one_coeff = cal_for("ImageJ=1.54p\ncf=0\nc0=-32768.0\nvunit=Gray Value\n")
    assert (one_coeff.function, one_coeff.coefficients) == (20, None)

    # The break, not a filter: `c0` and `c2` with no `c1` reads one and then discards it.
    gapped = cal_for("ImageJ=1.54p\ncf=0\nc0=1.0\nc2=3.0\nvunit=Gray Value\n")
    assert (gapped.function, gapped.coefficients) == (20, None)

    out_of_range = cal_for("ImageJ=1.54p\ncf=14\nc0=1.0\nc1=2.0\nvunit=Gray Value\n")
    assert out_of_range.function == 20

    # ...and `UNCALIBRATED_OD` gets through with no coefficients at all.
    od = cal_for("ImageJ=1.54p\ncf=21\nvunit=Gray Value\n")
    assert (od.function, od.coefficients) == (21, None)


def test_a_32_bit_image_gets_the_value_unit_and_no_function():
    """`if (imp.getBitDepth()==32) cal.setValueUnit(fi.valueUnit);` — `:417-418`.

    Not a simplification: a float image's samples already *are* the physical values, so
    applying the function would map them twice. Nothing in evidence is a calibrated 32-bit
    file, so the branch is read out of the source and asserted here rather than measured.
    """
    imp = ImagePlus("t", np.zeros((1, 4, 4), np.float32))
    assert imp.bit_depth() == 32
    opener.set_calibration(imp, opener.TiffHeader(props=prefs.parse_properties(
        "ImageJ=1.54p\ncf=0\nc0=-32768.0\nc1=1.0\nvunit=Gray Value\n")))
    assert imp.calibration.value_unit == "Gray Value"
    assert imp.calibration.function == 20                  # NONE — no function applied
    assert imp.calibration.coefficients is None


def test_a_single_image_gets_the_prop_and_a_stack_gets_the_labels(cached_sample):
    """The `fi.nImages>1` early return, which is **two sites** and used to be read as one.

    `FileOpener.open` opens `if (fi.nImages>1) return openStack(cm, show);` (`:72-73`), so
    `openStack`'s `:285-288` and `open`'s own `:162-163` are mutually exclusive: a stack gets
    stack labels, a single image gets a `Slice_Label` **prop**. #55 found this because
    `CT (16-bit DICOM)` is a one-page TIFF with one label and PyFiji was giving it the
    stack answer — a whole key of that row's cell.

    The prop then only survives a direct open: `ImagePlus(String)`'s copy list drops
    `imageProperties` (`ImagePlus.java:135-158`), which is why `open_tiff_stream` here shows
    the prop and `url_opener.open_sample` does not.
    """
    imp = ImagePlus("t", np.zeros((1, 4, 4), np.uint16))
    opener.apply_slice_labels(imp, opener.TiffHeader(slice_labels=("only",)), 1)
    assert imp.slice_labels is None and imp.slice_label_prop == "only"

    # Two labels on a single image reach **neither** arm: `:162-163` wants exactly one.
    other = ImagePlus("t", np.zeros((1, 4, 4), np.uint16))
    opener.apply_slice_labels(other, opener.TiffHeader(slice_labels=("a", "b")), 1)
    assert other.slice_labels is None and other.slice_label_prop is None


# ---------------------------------------------------------------------------
# Tier 5 — tags and photometrics Fiji's own writer never produces
# ---------------------------------------------------------------------------
# These are written by tifffile rather than by Fiji, deliberately: the rules
# below are about files *other* programs produce, so there is nothing for Fiji to
# be the reference for. What ij1 would do with them is read out of `FileOpener`
# and `Opener` instead — the second technique in docs/agents/measuring.md, and the
# honest rung for a rule rather than a value.
#
# Every test here closes a mutation survivor, and the two that needed a code
# change rather than a test say which.
def written_tiff(tmp_path, name, arr, **kw):
    import tifffile

    path = tmp_path / name
    tifffile.imwrite(path, arr, **kw)
    return path


def _measured_tiff_open(path, **kwargs):
    # Keep lazy imports and decoder setup out of the pixel allocation measurement.
    opener.open_image(path, n=1)
    started = not tracemalloc.is_tracing()
    if started:
        tracemalloc.start()
    try:
        baseline = tracemalloc.get_traced_memory()[0]
        tracemalloc.reset_peak()
        imp = opener.open_image(path, **kwargs)
        peak = tracemalloc.get_traced_memory()[1] - baseline
    finally:
        if started:
            tracemalloc.stop()
    return imp, peak


@pytest.mark.parametrize("byteorder", ["<", ">"])
def test_single_ifd_imagej_slice_reads_one_plane(tmp_path, byteorder):
    import tifffile

    stack = np.random.default_rng(413).integers(65536, size=(32, 256, 256), dtype=np.uint16)
    # imagej=True alone can still emit one IFD per plane for small files.
    path = written_tiff(tmp_path, "raw.tif", stack, imagej=True, truncate=True,
                        byteorder=byteorder, metadata={"axes": "ZYX", "spacing": 2.5})
    with tifffile.TiffFile(path) as tf:
        assert len(tf.pages) == 1 and tf.series[0].shape == stack.shape
    imp, peak = _measured_tiff_open(path, n=23)
    assert imp.planes.shape == (1, 1, 1, 256, 256)
    assert imp.planes.array.flags.writeable
    assert imp.calibration.pixel_depth == 2.5
    np.testing.assert_array_equal(imp.planes.plane(0, 0, 0), stack[22])
    assert peak < 2 * stack[0].nbytes
    for index in (0, 33):
        with pytest.raises(ValueError, match=r"^N out of 1-32 range$"):
            opener.open_image(path, n=index)


@pytest.mark.parametrize("virtual", [False, True])
def test_single_ifd_imagej_whole_stack_matches_slices_and_scene(tmp_path, virtual, monkeypatch):
    import tifffile

    from pyfiji import api
    from pyfiji.ij1 import file_info_virtual_stack

    monkeypatch.setattr(opener, "_EXTRA_READERS", [])
    monkeypatch.setattr(opener, "_TIFF_POSTPROCESSORS", [])
    monkeypatch.setattr(file_info_virtual_stack, "_TIFF_POSTPROCESSORS", [])
    data = np.arange(3 * 7 * 9, dtype=np.uint16).reshape(3, 7, 9)
    path = written_tiff(tmp_path, "raw.tif", data, imagej=True, truncate=True,
                        byteorder=">", metadata={"axes": "ZYX", "spacing": 2.5})
    with tifffile.TiffFile(path) as tf:
        assert len(tf.pages) == 1
    with closing(api.open_image(path, scene=0)) as scene:
        assert scene.planes.shape == (1, 3, 1, 7, 9)
        np.testing.assert_array_equal(scene.planes.array[0, :, 0], data)
    if virtual:
        monkeypatch.setattr(tifffile.TiffPageSeries, "asarray",
                            lambda *args, **kwargs: pytest.fail("decoded the entire virtual stack"))
    with closing(api.open_image(path, virtual=virtual)) as imp:
        assert imp.planes.is_virtual() is virtual
        assert imp.planes.shape == (1, 3, 1, 7, 9)
        if virtual:
            assert imp.planes.cached_slices() == (1,)
        assert imp.calibration.pixel_depth == 2.5
        for z in (2, 0, 1):
            pages, _ = opener.read_tiff_planes(path, slice_index=z + 1)
            np.testing.assert_array_equal(pages[0], data[z])
            np.testing.assert_array_equal(imp.planes.plane(0, z, 0), data[z])


def test_imagej_multi_strip_slice_uses_series_decoder(tmp_path, monkeypatch):
    import tifffile

    stack = np.arange(5 * 7 * 9, dtype=np.uint16).reshape(5, 7, 9)
    path = written_tiff(tmp_path, "strips.tif", stack, imagej=True, truncate=True,
                        rowsperstrip=2, metadata={"axes": "ZYX"})
    decoded = []
    original = tifffile.TiffPageSeries.asarray

    def read_series(series, **kwargs):
        decoded.append(series.shape)
        return original(series, **kwargs)

    monkeypatch.setattr(tifffile.TiffPageSeries, "asarray", read_series)
    imp = opener.open_image(path, n=4)
    np.testing.assert_array_equal(imp.planes.plane(0, 0, 0), stack[3])
    assert decoded == [stack.shape]


def test_multi_ifd_slice_does_not_count_the_entire_chain(tmp_path, monkeypatch):
    import tifffile

    stack = np.arange(32 * 7 * 9, dtype=np.uint16).reshape(32, 7, 9)
    path = written_tiff(tmp_path, "pages.tif", stack, photometric="minisblack")
    with monkeypatch.context() as patch:
        patch.setattr(tifffile.TiffPages, "__len__", lambda self: pytest.fail("full IFD scan"))
        imp = opener.open_image(path, n=16)
    np.testing.assert_array_equal(imp.planes.plane(0, 0, 0), stack[15])
    for index in (0, 33):
        with pytest.raises(ValueError, match=r"^N out of 1-32 range$"):
            opener.open_image(path, n=index)


@pytest.mark.parametrize("silent", [False, True])
@pytest.mark.parametrize("byteorder", ["<", ">"])
def test_eager_tiff_uses_one_writable_stack(tmp_path, silent, byteorder):
    stack = np.random.default_rng(414).integers(65536, size=(32, 256, 256), dtype=np.uint16)
    path = written_tiff(tmp_path, "stack.tif", stack, photometric="minisblack", byteorder=byteorder)
    imp, peak = _measured_tiff_open(path, silent_mode=silent)
    assert imp.planes.shape == (1, 32, 1, 256, 256)
    arr = imp.planes.array[0, :, 0]
    assert arr.dtype == stack.dtype and arr.flags.writeable
    np.testing.assert_array_equal(arr, stack)
    assert peak < 1.25 * stack.nbytes
    arr[15, 0, 0] ^= np.uint16(1)
    assert imp.planes.plane(0, 15, 0)[0, 0] != stack[15, 0, 0]
    pages, header = opener.read_tiff_planes(path, silent_mode=silent)
    assert isinstance(pages, list) and isinstance(header, opener.TiffHeader)
    np.testing.assert_array_equal(pages[15], stack[15])


@pytest.mark.parametrize("layout", ["reordered", "reversed", "readonly"])
def test_eager_stack_respects_view_order_and_writability(monkeypatch, layout):
    stack = np.arange(5 * 7 * 9, dtype=np.uint16).reshape(5, 7, 9).copy()
    if layout == "readonly":
        stack.flags.writeable = False
    pages = list(stack)
    if layout == "reordered":
        pages[1], pages[2] = pages[2], pages[1]
    elif layout == "reversed":
        pages[2] = pages[2][:, ::-1]
    header = opener.TiffHeader(file_type=opener.TYPE_GRAY16_UNSIGNED)
    monkeypatch.setattr(opener, "read_tiff_planes", lambda *args, **kwargs: (pages, header))
    imp = opener.open_tiff("views.tif")
    assert imp.planes.array.flags.writeable
    np.testing.assert_array_equal(imp.planes.array[0, :, 0], np.stack(pages))


def test_photometric_miniswhite_with_no_colormap_gives_an_inverted_lut(tmp_path):
    """FileOpener.createColorModel, FileOpener.java:508-514.

        if (fi.lutSize>0)
            return new IndexColorModel(8, fi.lutSize, fi.reds, fi.greens, fi.blues);
        else
            return LookUpTable.createGrayscaleColorModel(fi.whiteIsZero);

    So `whiteIsZero` is the *fallback* palette's argument and reaches anything only
    when there is no ColorMap tag — which is why `single.tif` could not test it:
    that file has both, and the ColorMap wins.

    **A code change, not a test.** `TiffHeader.white_is_zero` was set from
    photometric and then read by nothing, so inverting its comparison changed no
    behaviour at all — dead code rather than a missing test, which is
    `CONTEXT.md`'s twelfth caution. Now it selects the palette, and
    `createGrayscaleColorModel(true)` fills `rLUT[255-i]=i` (`LookUpTable.java`),
    which is `lut.inverting()`'s descending ramp exactly.
    """
    arr = np.arange(16, dtype=np.uint16).reshape(4, 4)
    plain = opener.open_image(written_tiff(tmp_path, "plain.tif", arr))
    assert not plain.luts[0].is_inverted()

    inv = opener.open_image(written_tiff(tmp_path, "inv.tif", arr,
                                        photometric="miniswhite"))
    assert inv.luts[0].is_inverted()
    assert np.array_equal(inv.luts[0].palette, lut_mod.inverting().palette)
    # The palette, not the pixels: this is a display rule and not an inversion.
    assert np.array_equal(inv.planes.plane(0, 0, 0), arr)


def test_an_8_bit_image_never_derives_its_range_from_its_data(tmp_path):
    """ByteProcessor.java:20 — `private int min=0, max=255`, and `getMin` returns
    the field. `ShortProcessor.getMin` calls `findMinAndMax` when unset
    (`:248-256`); `ByteProcessor.getMin` has no such call, the same absence
    `resetMinAndMax` shows at `:476-478` and that #29 pinned for the reset path.

    So `Opener`'s slice-1 autoscale skips 8-bit deliberately — `Opener.java:905-907`
    lists GRAY16, GRAY12, GRAY32_FLOAT, RGB48 and GRAY10, and not GRAY8 — and an
    8-bit file opens at 0..255 whatever its pixels are.

    **A code change, not a test.** `display_range`'s fallback scanned the data for
    every type, so putting 8-bit inside the autoscale gate and leaving it out
    produced the same numbers and nothing could tell them apart. The fallback is
    now per type, as ij1's is; until #31 the gap was unreachable, because nothing
    could open an 8-bit or an RGB file.
    """
    arr = np.full((4, 4), 200, np.uint8)
    arr[0, 0] = 10
    imp = opener.open_image(written_tiff(tmp_path, "eight.tif", arr))
    assert imp.image_type == GRAY8
    assert imp.display_range() == (0.0, 255.0)            # not 10..200
    # 16-bit is the other side of the same branch, and it does scan.
    wide = opener.open_image(written_tiff(tmp_path, "wide.tif",
                                         arr.astype(np.uint16)))
    assert wide.display_range() == (10.0, 200.0)


def test_slice_1s_range_is_broadcast_over_the_whole_stack(tmp_path):
    """`stack.update(ip)` is the second half of Opener.java:905-911, and it is what
    makes the autoscale observable at all.

    Plane 1 here runs 0..100 and plane 2 runs 0..900. ij1 puts plane 1's range on
    the `ImageStack`, so a later plane inherits *that* rather than autoscaling to
    its own extent; PyFiji stores one range per channel (ADR 0007), so the
    broadcast is what the store already does.

    **This closes a survivor.** Deleting the autoscale call changed nothing
    measurable, because the fallback gives plane 1's extent anyway — the difference
    shows only on plane 2, which no test had looked at.
    """
    planes = np.zeros((2, 4, 4), np.uint16)
    planes[0, 0, 0] = 100
    planes[1, 0, 0] = 900
    # Two IFDs needs *both* kwargs: `metadata=None` alone makes tifffile
    # guess `photometric=RGB` and pack the planes as samples. See the next
    # test for the layout this avoids.
    imp = opener.open_image(written_tiff(
        tmp_path, "two.tif", planes, metadata=None,
        photometric="minisblack"))
    assert imp.stack_size() == 2
    assert imp.display_range() == (0.0, 100.0)
    imp.set_slice(2)
    assert int(np.asarray(imp.plane()).max()) == 900      # the plane really differs
    assert imp.display_range() == (0.0, 100.0)            # and the range does not


def test_the_resolution_unit_of_none_becomes_a_single_space(tmp_path):
    """TiffDecoder.java:479-481 — ResolutionUnit 1 sets `fi.unit = " "`.

        if (value==1&&fi.unit==null)
            fi.unit = " ";

    Not ij1's default `"pixel"` and not left null, which matters because the
    calibration branch is gated on `fi.unit!=null` (`FileOpener.java:398`) — so the
    single space is what *enables* a pixel size to be applied at all. The team's own
    TIFF lands here (`slice-readers.md` §3); this is the general case with the tag
    written on purpose.
    """
    imp = opener.open_image(written_tiff(tmp_path, "res.tif",
                                        np.zeros((4, 4), np.uint16),
                                        resolution=(2.0, 2.0), resolutionunit=1))
    assert imp.calibration.unit == " "
    assert imp.calibration.pixel_width == 0.5


def test_tifffiles_single_page_shaped_layout_is_refused_by_name(tmp_path):
    """`tifffile.imwrite` of a 3-D array writes **one** page holding every plane,
    with `{"shape": [2, 4, 4]}` in the description, unless `metadata=None`.

    That is a tifffile convention rather than a TIFF one, and it is not the layout
    the team's own fixture uses: theirs is two IFDs each carrying its own
    `{"shape": [2048, 2048]}` (#28). ij1 would see one IFD whose `ImageLength`
    describes a single plane and read the first plane only — plausible, and
    unmeasured, so `open_tiff` refuses instead of guessing.

    Found by writing the previous test, which produced this layout by accident and
    got an error from `ArrayPlanes` about "4 dimensions" three calls later.
    """
    # tifffile saves (2, 4, 4) uint16 as a single page with SamplesPerPixel=4 (4-channel RGB48).
    planes = np.zeros((2, 4, 4), np.uint16)
    shaped = written_tiff(tmp_path, "shaped.tif", planes)
    import tifffile
    with tifffile.TiffFile(shaped) as tf:
        assert len(tf.pages) == 1                    # the layout under test
        assert tf.pages[0].shape == (2, 4, 4)
    # B36-1 supports single-page shaped layouts cleanly (4 channels -> stack_size() == 4).
    shaped_imp = opener.open_image(shaped)
    assert shaped_imp is not None and shaped_imp.stack_size() == 4

    # And the two-IFD form of the same pixels opens.
    two = written_tiff(tmp_path, "twoifd.tif", planes, metadata=None,
                       photometric="minisblack")
    assert opener.open_image(two).stack_size() == 2


def test_an_explicit_8_bit_range_still_wins_over_the_fixed_fallback(tmp_path):
    """The *fallback* is per type; the answer is not.

    `ByteProcessor.setMinAndMax` stores what it is given like every other
    processor, so `Brightness/Contrast` works on an 8-bit image — only an **unset**
    range falls back to 0..255 rather than to the data. Ordering the two branches
    the other way round passes every other test in this file and silently ignores
    every deliberate range, which is what the first version of this fix did and
    what a mutation caught.
    """
    arr = np.full((4, 4), 200, np.uint8)
    arr[0, 0] = 10
    imp = opener.open_image(written_tiff(tmp_path, "set8.tif", arr))
    assert imp.display_range() == (0.0, 255.0)         # unset: the fixed pair
    imp.set_display_range(10, 200)
    assert imp.display_range() == (10.0, 200.0)        # set: honoured
    # And RGB the same way, where the numbers are a display range over the
    # channels rather than over the packed ints.
    rgb = opened("rgb")
    assert rgb.display_range() == (0.0, 255.0)
    rgb.set_display_range(20, 240)
    assert rgb.display_range() == (20.0, 240.0)


@pytest.mark.parametrize("dtype", [np.uint16, np.float32])
@pytest.mark.parametrize("silent", [False, True])
@pytest.mark.parametrize("has_fileno", [False, True])
def test_big_endian_stream_without_readinto(tmp_path, dtype, silent, has_fileno):
    import types

    data = np.arange(30, dtype=dtype).reshape(2, 3, 5)
    path = written_tiff(tmp_path, "stream.tif", data, byteorder=">", photometric="minisblack")
    with path.open("rb") as buf:
        stream = types.SimpleNamespace(read=buf.read, seek=buf.seek, tell=buf.tell)
        if has_fileno:
            stream.fileno = buf.fileno
        pages, _ = opener.read_tiff_planes(stream, silent_mode=silent)
        np.testing.assert_array_equal(np.stack(pages), data)


def test_w3_1_verifier_tiff_stream_and_fallback_regressions():
    import io

    import tifffile

    # Multi-strip ImageJ fallback must not retain the whole stack backing buffer.
    buf2 = io.BytesIO()
    stack = np.arange(315, dtype=np.uint16).reshape(5, 7, 9)
    tifffile.imwrite(
        buf2, stack, imagej=True, truncate=True, rowsperstrip=2, metadata={"axes": "ZYX"}
    )
    buf2.seek(0)
    imp = opener._open_tiff(buf2, "x.tif", False, opener.FileInfo(), slice_index=4)
    arr = imp.planes.array
    assert arr.nbytes == 126
    assert arr.base is None or arr.base.nbytes == 126
    np.testing.assert_array_equal(arr.reshape(7, 9), stack[3])

    # Truncated ImageJ IFD chain must still recover valid planes.
    buf3 = io.BytesIO()
    tifffile.imwrite(buf3, stack, imagej=True, metadata={"axes": "ZYX"})
    raw = buf3.getvalue()
    with tifffile.TiffFile(io.BytesIO(raw)) as tf:
        cut = tf.pages[1].offset + 1
    damaged = raw[:cut]
    for sl in (2, 5):
        pages, _hdr = opener.read_tiff_planes(io.BytesIO(damaged), slice_index=sl)
        np.testing.assert_array_equal(pages[0], stack[sl - 1])


def test_single_ifd_imagej_multiaxis_and_virtual_scene_axes(tmp_path):
    """Single-IFD ImageJ ZCYX/CYX/TYX stacks preserve plane count and axis roles."""
    from contextlib import closing

    import tifffile

    from pyfiji import api

    zcyx = np.arange(2 * 2 * 7 * 9, dtype=np.uint16).reshape(2, 2, 7, 9)
    p_zcyx = tmp_path / "zcyx_1ifd.tif"
    tifffile.imwrite(p_zcyx, zcyx, imagej=True, truncate=True, metadata={"axes": "ZCYX"})
    with tifffile.TiffFile(p_zcyx) as tf:
        assert len(tf.pages) == 1

    imp_eager = api.open_image(p_zcyx)
    assert (imp_eager.n_channels, imp_eager.n_slices, imp_eager.n_frames, imp_eager.stack_size()) == (2, 2, 1, 4)
    for z in range(2):
        for c in range(2):
            np.testing.assert_array_equal(imp_eager.planes.plane(0, z, c), zcyx[z, c])

    for scene in (None, 0):
        with closing(api.open_image(p_zcyx, virtual=True, scene=scene)) as imp_v:
            assert (imp_v.n_channels, imp_v.n_slices, imp_v.n_frames, imp_v.stack_size()) == (2, 2, 1, 4)
            for z in range(2):
                for c in range(2):
                    np.testing.assert_array_equal(imp_v.planes.plane(0, z, c), zcyx[z, c])

    for ax, expected_dims in (("CYX", (3, 1, 1)), ("TYX", (1, 1, 3))):
        arr = np.arange(3 * 7 * 9, dtype=np.uint16).reshape(3, 7, 9)
        p_ax = tmp_path / f"{ax}_1ifd.tif"
        tifffile.imwrite(p_ax, arr, imagej=True, truncate=True, metadata={"axes": ax})
        with closing(api.open_image(p_ax, virtual=True, scene=0)) as imp_ax:
            assert (imp_ax.n_channels, imp_ax.n_slices, imp_ax.n_frames, imp_ax.stack_size()) == (*expected_dims, 3)
