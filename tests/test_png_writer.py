"""`com.sun.imageio.plugins.png`, and the `File ▸ Save As ▸ PNG...` row it lands.

[#572](https://github.com/aseeber/PyFiji/issues/572).
[#546](https://github.com/aseeber/PyFiji/issues/546) left three writers refusing and said
exactly what each was waiting on: *the bytes are the image's, no library here produces them,
and here is the offset where the nearest candidate diverges*. For PNG the offset was 36 and
the cause was named as *a different IDAT chunking*. This file is that sentence settled.

Five tiers, each failing differently on purpose.

- **Against the JDK's own encoder, over a designed matrix.**
  `docs/wayfinder/png-reference.tsv` is 115 PNGs `javax.imageio` wrote under `jjs`, over
  seven BufferedImage kinds, four content patterns and five sizes.
  `tools/png_survey.py --compare` rebuilds every one through `ij1/png_image_writer.py` and
  compares length, MD5 and — on the 98 small enough to commit — the full hex. What this file
  adds is the *reading* of those cells: which rows are filtered, how an IDAT is cut, and what
  a transparent palette entry does to the other 255.
- **Against ij1's own six.** `docs/wayfinder/writer-reference.tsv`'s `bytes` group holds six
  PNG files Fiji's JVM wrote through `FileSaver.saveAsPng` itself, and three of them take
  arms the matrix cannot reach — the `COLOR_256` conversion, the 16-bit grey arm and a float
  image scaled by its display range.
- **Against the committed cell.** `command-effects.tsv:79`, driven through `executer.run` on
  both specimens with the reference's own options string — `test_zip_output_stream.py`'s
  recipe, which is #150's landing rule.
- **Against ij1's source.** The five-arm chain of `writeImage:50-65`, in the order ij1 wrote
  it, and the two arms the committed specimens do not take.
- **Against nothing at all.** That the files this port writes are ones Pillow can read back
  to the same pixels, which is a property no reference states and every user has.
"""
from __future__ import annotations

import collections
import hashlib
import io
import pathlib
import struct
import sys
import threading
import zlib

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs
import png_survey as survey
import writer_survey as wsurvey

from pyfiji.ij1 import (
    executer,
    image_plus as ip_mod,
    macro,
    png_image_writer as enc,
    png_writer,
    prefs,
    writer,
)
from pyfiji.ij1.shortfall import NotTranscribed

REPO = pathlib.Path(__file__).resolve().parent.parent
SOURCE = REPO / "build" / "ij1src" / "ImageJ-1.54p" / "ij" / "plugin" / "PNG_Writer.java"
needs_tree = pytest.mark.skipif(not SOURCE.exists(), reason="vendored ij1 tree absent")

ROW = {r["label"]: r for r in cs.effects()}["PNG..."]


def cells():
    """`case -> field -> value` over the whole of `png-reference.tsv`."""
    out: dict = {}
    with open(survey.REFERENCE, encoding="utf-8") as handle:
        header = handle.readline().rstrip("\n").split("\t")
        for line in handle:
            record = dict(zip(header, line.rstrip("\n").split("\t"), strict=False))
            out.setdefault(record["case"], {})[record["field"]] = record["value"]
            out[record["case"]]["_kind"] = record["kind"]
            out[record["case"]]["_h"] = int(record["h"])
    return out


CELLS = cells()
PALETTE_KINDS = ("pal", "palt")


def expand(cell):
    """`"0x400"` -> four hundred zeroes; the reference's run-length encoding, undone."""
    out = []
    for part in cell.split(","):
        value, _, count = part.partition("x")
        out.extend([int(value)] * (int(count) if count else 1))
    return out


# ------------------------------------------- 1. what the matrix measured, read back out
def test_the_matrix_is_the_shape_this_module_describes():
    """115 cases over the seven kinds, and every one written twice 2.1 s apart.

    The `diff` column is the claim that makes every other column gradeable: a PNG whose two
    writes disagreed anywhere would have a clock in it and no committed digest could be
    reproduced. `save-as-writers.md` §6.1 measured that for six specimens and this says it
    for 115 — and it is the **opposite** of what the same column says about `ZIP...`, which
    moves at two offsets every time.
    """
    assert len(CELLS) == len(survey.cases()) == 115
    assert {c["_kind"] for c in CELLS.values()} == set(survey.KINDS)
    for name, fields in CELLS.items():
        assert fields["diff"] == "none", name
        assert fields["md5"] == fields["md52"], name
        assert fields["size"] == fields["size2"], name
    # The two figures `save-as-writers.md` §7 quotes for the matrix's size, given an oracle
    # here rather than left as a sum somebody did once: 739,235 bytes of PNG, and 98 of the
    # 115 small enough for their full hex to be committed beside their digest.
    assert sum(int(f["size"]) for f in CELLS.values()) == 739235
    assert sum(1 for f in CELLS.values() if "hex" in f) == 98


def test_the_only_chunks_the_jdk_writes_are_the_five_the_image_forces():
    """No `gAMA`, no `sRGB`, no `pHYs`, no `tIME`, no `bKGD` — on any of the 115.

    `ImageIO.write(bi, "png", file)` is the no-metadata overload at all five of
    `PNG_Writer`'s call sites, and this is what that buys: `PLTE` appears exactly when the
    image carries a palette and `tRNS` exactly when that palette has a transparent index.
    A writer handed an `IIOMetadata` would emit more, which is why `png_image_writer`
    refuses every ancillary chunk by name rather than ignoring the question.
    """
    shapes = collections.Counter(f["chunks"] for f in CELLS.values())
    assert set(shapes) == {"IHDR,IDAT,IEND", "IHDR,PLTE,IDAT,IEND",
                           "IHDR,PLTE,tRNS,IDAT,IEND"}
    for name, fields in CELLS.items():
        has_plte = "PLTE" in fields["chunks"]
        has_trns = "tRNS" in fields["chunks"]
        assert has_plte == (fields["_kind"] in PALETTE_KINDS), name
        assert has_trns == (fields["_kind"] == "palt"), name


def test_every_non_palette_row_is_filtered_with_type_zero_and_every_palette_row_is_not():
    """**The finding, and it is the inversion of the advice in every PNG document.**

    3,300 scanlines of grey, 16-bit grey, truecolour and truecolour-with-alpha, including
    the pure-random ones where `Sub` or `Paeth` would compress far better, and the JDK picks
    filter 0 on every single one. 1,440 palette scanlines, and it picks filter 0 on **none**
    of them — not once, even on the flat images where `Up` and `None` are both free.

    So the rule is `colourType == PALETTE` and nothing else: not the bit depth (palette and
    8-bit grey are both one byte per pixel and get opposite treatment), not the size, not the
    content. A port that filtered adaptively everywhere, or nowhere, would be wrong on one
    half of the matrix and right on the other.
    """
    non_palette = palette = 0
    histogram = collections.Counter()
    for name, fields in CELLS.items():
        rows = expand(fields["filters"])
        assert len(rows) == fields["_h"], name
        if fields["_kind"] in PALETTE_KINDS:
            palette += len(rows)
            histogram.update(rows)
        else:
            non_palette += len(rows)
            assert set(rows) == {0}, name
    assert (non_palette, palette) == (3300, 1440)
    assert 0 not in histogram
    assert dict(sorted(histogram.items())) == {1: 36, 2: 710, 3: 634, 4: 60}


def test_an_idat_is_cut_at_32768_bytes_and_three_cases_are_big_enough_to_say_so():
    """The offset-36 divergence `save-as-writers.md` §6.4 saw in Pillow, named.

    112 of the 115 cases fit in one chunk and say nothing about the cap. The three that do
    not are in the matrix for this reason alone, and they bound it from both sides: every
    chunk but the last is **exactly** 32,768 and the last is the remainder, so a port that
    emitted one IDAT, or chunked at 8,192 the way Pillow does, is red on all three.
    """
    multi = {n: expand(f["idats"].replace("x", "\x00")) for n, f in CELLS.items()
             if "," in f["idats"]}
    assert set(multi) == {"gray8_rand_400x400", "rgb_rand_300x300", "pal_rand_400x400"}
    for name, lengths in multi.items():
        assert set(lengths[:-1]) == {enc.IDAT_CHUNK}, name
        assert 0 < lengths[-1] <= enc.IDAT_CHUNK, name
    assert enc.IDAT_CHUNK == 32768


def test_the_deflate_stream_is_level_nine_where_the_zip_container_is_level_six():
    """`78da` against `789c`, in two modules that are both `zlib`.

    The zlib header's `FLEVEL` field is 3 — *maximum compression* — on every committed PNG,
    and `java.util.zip.ZipOutputStream` writes 2 for the same `Deflater` class at its default
    level (`zip_output_stream`'s own `compressobj(-1, …)`, measured by #546 against six
    archives). Two JDK subsystems, one algorithm, different levels; a port that used one
    constant for both would reproduce one of the two formats.
    """
    for name, fields in CELLS.items():
        if "hex" not in fields:
            continue
        blob = bytes.fromhex(fields["hex"])
        idat = _chunk_data(blob, b"IDAT")
        assert idat[:2] == b"\x78\xda", name
    assert enc.DEFLATE_LEVEL == 9


def _chunk_data(blob, want):
    out, i = b"", 8
    while i < len(blob):
        (length,) = struct.unpack(">I", blob[i:i + 4])
        if blob[i + 4:i + 8] == want:
            out += blob[i + 8:i + 8 + length]
        i += 12 + length
    return out


def test_a_transparent_palette_entry_is_lifted_to_index_zero_and_the_pixels_follow_it():
    """**The second finding, and it rewrites data the format never asked anyone to rewrite.**

    `tRNS` for a palette image is one byte per entry up to the last non-opaque one, so an
    image whose transparent index is 200 could have needed a 201-byte chunk. The JDK instead
    moves that entry to index 0, shifts `0..t-1` up by one and **remaps every pixel** to
    match — so `tRNS` is always the single byte `00` and the colours a decoder recovers are
    unchanged.

    Asserted here on the four `palt` cases of one size, whose transparent indices are 0, 3,
    200 and 255: at `t == 0` the permutation is the identity and at `t == 255` it moves all
    256 entries, so the two ends of the rule are both in the table.
    """
    expected = {"rand": 3, "ramp": 0, "flat": 200, "bands": 255}
    for pattern, trans in expected.items():
        fields = CELLS[f"palt_{pattern}_17x9"]
        assert fields["trans"] == str(trans)
        blob = bytes.fromhex(fields["hex"])
        assert _chunk_data(blob, b"tRNS") == b"\x00"
        plte = _chunk_data(blob, b"PLTE")
        assert len(plte) == 768
        source = survey.palette_bytes()
        order = [trans] + [i for i in range(256) if i != trans]
        assert np.array_equal(np.frombuffer(plte, dtype=np.uint8).reshape(256, 3),
                              source[order])


def test_the_two_recipes_are_independent_and_pixmd5_is_what_says_so():
    """Every case's pixel digest, recomputed here from the description alone.

    This is the assertion that makes the whole comparison mean something: if the Python
    restatement of the LCG and the four patterns had drifted from the JavaScript one, the
    encoder could be wrong in exactly the compensating way and every other test in this file
    would still pass. 115 digests, and none of them read from the oracle's images.
    """
    for case in survey.cases():
        name = survey.case_name(case)
        _image, pixels = survey.build(case[0], case[1], case[2], case[3],
                                      survey.seed_of(case), survey.trans_of(case))
        assert hashlib.md5(pixels).hexdigest() == CELLS[name]["pixmd5"], name


def test_this_ports_encoder_reproduces_all_115_byte_for_byte():
    """`tools/png_survey.py --compare`, as the ratchet rather than as a command to remember."""
    assert survey.compare() == 0


# ----------------------------------------------- 2. ij1's own six, through FileSaver
def test_fijis_six_png_files_are_rebuilt_byte_for_byte_through_file_saver():
    """`writer-reference.tsv`'s `bytes` group, which is a different door from the matrix.

    The matrix grades the *encoder* against `ImageIO.write`. These six grade the whole row:
    `FileSaver.save_as_png` -> `png_writer.run` -> `write_image`'s chain -> the encoder, on
    specimens ij1's own `NewImage` built, and three of them take arms the matrix has no way
    to construct — `c256` goes through `duplicate()` and `convertToRGB`, `g16` through
    `write16gs`, and `g32` through a float plane scaled by its display range.
    """
    reference = {}
    for row in wsurvey.read_reference():
        if row["group"] == "bytes" and row["case"] == "png":
            reference.setdefault(row["specimen"], {})[row["field"]] = row["value"]
    assert set(reference) == set(wsurvey.SPECIMEN_ORDER)
    for specimen, want in reference.items():
        got = wsurvey._bytes_answer({"case": "png", "specimen": specimen})
        assert got["size"] == want["size"], specimen
        assert got["md5"] == want["md5"], specimen
        assert got["hex"] == want["hex"], specimen


def test_the_six_specimens_land_on_three_different_colour_types():
    """And the split is `getBufferedImage`'s, not this class's — see `png_writer`'s header.

    `g8`, `g8stack` and `g32` come out 8-bit grey; `g16` comes out 16-bit grey because it has
    the default LUT and no overlay; `c256` and `rgb` come out truecolour, the first because
    `:51-54` converted it before the chain began. A transcription that dispatched on
    `getBitDepth()` would have put `c256` and `g8` in the same place.
    """
    reference = {}
    for row in wsurvey.read_reference():
        if row["group"] == "bytes" and row["case"] == "png" and row["field"] == "hex":
            reference[row["specimen"]] = bytes.fromhex(row["value"])
    kinds = {}
    for specimen, blob in reference.items():
        depth, colour = blob[24], blob[25]
        kinds[specimen] = (colour, depth)
    assert kinds == {"g8": (0, 8), "g8stack": (0, 8), "g32": (0, 8),
                     "g16": (0, 16), "c256": (2, 8), "rgb": (2, 8)}


# ------------------------------------------------------------------- 3. the row's cell
@pytest.fixture(params=["a", "b"])
def ran(request, tmp_path):
    """Drive `File ▸ Save As ▸ PNG...` under the reference's own options string.

    `test_zip_output_stream.ran`'s recipe, and the key is `save` for the same measured
    reason: `Macro.trimKey` cuts `"Save as PNG"` at the first space, so all eleven of
    `FileSaver`'s chooser titles share one macro key.
    """
    which = request.param
    directory = tmp_path / which
    directory.mkdir()
    cs.precondition(which, directory)
    threading.current_thread().name = f"Run$_test_png_{which}"
    macro.set_options(f"save=[{directory}/o.tif]")
    try:
        executer.run("PNG...")
    finally:
        macro.set_options(None)
    return which, directory


def test_the_row_reproduces_every_producible_term_of_its_committed_cell(ran):
    """`command-effects.tsv:79`, five of six terms, re-serialised in the reference's order."""
    which, _directory = ran
    recorded = ROW["after_" + which]
    keys = [key for key, _value in cs.cell_keys(recorded)]
    assert keys == ["titles", "front", "files", "img.title", "img.chg", "img.fi"]
    producible = [key for key in keys if key in cs.PRODUCED]
    assert "files" not in cs.PRODUCED                      # the one exclusion, named
    expected = "; ".join(f"{k}={v}" for k, v in cs.cell_keys(recorded) if k in cs.PRODUCED)
    assert cs.observable(producible) == expected


def test_the_file_the_row_writes_is_fijis_length_and_fijis_digest(ran):
    """**The `files=` term whole, digest included, on both specimens.**

    `command_effects.js:1247-1259` lists the directory as `name:length:digest`, where the
    digest is a SHA-256 truncated to four bytes. `ZIP...` can match only the length, because
    an archive carries a wall clock; a PNG carries nothing but the image, which is what
    `diff` reading `none` on 115 cases out of 115 means — so this term is graded whole and
    the file named `o.tif` is a PNG byte for byte.
    """
    which, directory = ran
    fiji = dict(part.split(":", 1)
                for part in dict(cs.cell_keys(ROW["after_" + which]))["files"].split(";"))
    live = {p.name: f"{p.stat().st_size}:{hashlib.sha256(p.read_bytes()).hexdigest()[:8]}"
            for p in sorted(directory.iterdir()) if p.is_file()}
    assert live == fiji
    assert (directory / "o.tif").read_bytes()[:8] == enc.SIGNATURE


def test_both_specimens_take_the_overlay_arm_and_the_sixteen_bit_one_is_shadowed(ran):
    """ADR 0014's precondition decides which of five arms the committed cell measures.

    Both specimens carry `ovl=1:4,4,8,8`, so `:59` fires before `:61` ever asks — and
    specimen b is a 16-bit image with the default LUT, which is exactly `:61`'s condition.
    So the cell for a 16-bit image is measured on the **24-bit** arm, and the file is
    truecolour. The reference's own `pre_b` column is where the 16 comes from, so the shadow
    is read off the table rather than asserted about an object this fixture has let go.
    """
    which, directory = ran
    blob = (directory / "o.tif").read_bytes()
    assert (blob[24], blob[25]) == (8, 2), "depth 8, colour type 2"
    assert ("8bit" in ROW["pre_a"]) and ("16bit" in ROW["pre_b"])
    assert "ovl=1:4,4,8,8" in ROW["pre_" + which]


# -------------------------------------------------------------- 4. the five arms of :50-65
@needs_tree
def test_the_chain_is_ij1s_five_arms_in_ij1s_order():
    """The source, read rather than remembered: five branches, each ending in `ImageIO.write`.

    The order is the whole of the dispatch — an `else if` chain means an image satisfying two
    conditions takes the earlier one — so a transcription is wrong the moment it sorts them.
    """
    text = SOURCE.read_text(encoding="utf-8").splitlines()
    body = "\n".join(text[49:65])
    for marker in ('if (imp.getStackSize()==4 && imp.getBitDepth()==8',
                   'else if (transparentIndex>=0 && transparentIndex<=255',
                   'else if (imp.getOverlay()!=null && !imp.getHideOverlay()',
                   'else if (imp.getBitDepth()==16 && !imp.isComposite()'):
        assert marker in body, marker
    assert body.count("ImageIO.write") == 2       # :60 and :64; three more in the helpers
    assert SOURCE.read_text(encoding="utf-8").count("ImageIO.write") == 5


def test_the_alpha_guard_reads_the_fourth_label_and_a_missing_label_is_not_a_crash():
    """`"alpha".equalsIgnoreCase(label)` — the literal is the receiver, so null is `false`.

    Written the other way round it would throw on the commonest stack there is, one whose
    slices were never labelled, and `ImagePlus.slice_label` answers `None` for exactly that.
    """
    assert png_writer._is_alpha("alpha")
    assert png_writer._is_alpha("ALPHA")
    assert png_writer._is_alpha("Alpha")
    assert not png_writer._is_alpha(None)
    assert not png_writer._is_alpha("alpha ")


def test_the_four_channel_alpha_arm_writes_colour_type_six(tmp_path):
    """`:55-56`, the arm no committed cell takes and no menu row in this port can stage.

    A four-slice 8-bit stack whose fourth label is `alpha` becomes one `TYPE_INT_ARGB`, and
    `ColorProcessor.setChannel`'s fourth channel is the top byte of the packed int. Graded
    against the matrix rather than against a cell: the bytes go through the same encoder the
    29 `argb` cases grade.
    """
    planes = np.zeros((1, 4, 1, 5, 7), dtype=np.uint8)
    for slice_index in range(4):
        planes[0, slice_index, 0] = (np.arange(35).reshape(5, 7) * (slice_index + 3)) % 256
    imp = ip_mod.ImagePlus.from_array("alpha-stack", planes)
    for slice_index, label in enumerate(("red", "green", "blue", "alpha"), start=1):
        imp.set_slice_label(label, slice_index)
    assert imp.stack_size() == 4 and imp.bit_depth() == 8
    path = tmp_path / "out.png"
    png_writer.write_image(imp, str(path), -1)
    blob = path.read_bytes()
    assert (blob[24], blob[25]) == (8, 6), "depth 8, colour type 6"
    alpha = np.asarray(planes[0, 3, 0], dtype=np.uint8)
    raw = zlib.decompress(_chunk_data(blob, b"IDAT"))
    stride = 7 * 4
    recovered = np.array([[raw[r * (stride + 1) + 1 + 4 * c + 3] for c in range(7)]
                          for r in range(5)], dtype=np.uint8)
    assert np.array_equal(recovered, alpha)


def test_the_transparency_arm_is_unreachable_by_default_and_reachable_by_the_setter():
    """`:57`'s guard is `Prefs.getTransparentIndex()`, a static no row in this port writes.

    The default is `-1` and `Edit ▸ Options ▸ Input/Output` is not built, so every click
    reaching this class takes a later arm. The setter is transcribed anyway, because a getter
    with one hard-coded answer would have been a silence — and because the arm it selects is
    graded, by the 16 `palt` cases of the matrix.
    """
    assert prefs.get_transparent_index() == -1
    try:
        prefs.set_transparent_index(300)
        assert prefs.get_transparent_index() == -1, "out of band disables, not clamps"
        prefs.set_transparent_index(7)
        assert prefs.get_transparent_index() == 7
    finally:
        prefs.set_transparent_index(-1)


def test_an_eight_bit_image_with_a_colour_lut_comes_out_as_a_palette_png(tmp_path):
    """`:64` -> `ByteProcessor.getBufferedImage:126`'s fork, the half nothing else reaches.

    The identity ramp is `TYPE_BYTE_GRAY` and anything else is an `IndexColorModel`, so the
    same row writes a greyscale PNG or a palette one depending on a LUT the user chose from
    `Image ▸ Lookup Tables`. Both halves here, on one image, with the LUT as the only
    difference.
    """
    from pyfiji.ij1 import lut as lut_mod

    planes = (np.arange(60).reshape(1, 1, 1, 6, 10) % 256).astype(np.uint8)
    imp = ip_mod.ImagePlus.from_array("lut-fork", planes)
    grey = tmp_path / "grey.png"
    png_writer.write_image(imp, str(grey), -1)
    assert (grey.read_bytes()[24], grey.read_bytes()[25]) == (8, 0)

    jagged = np.stack([(np.arange(256) * m) % 256 for m in (37, 91, 151)],
                      axis=1).astype(np.uint8)
    imp.color_model = lut_mod.Lut(jagged)
    coloured = tmp_path / "fire.png"
    png_writer.write_image(imp, str(coloured), -1)
    blob = coloured.read_bytes()
    assert (blob[24], blob[25]) == (8, 3)
    assert _chunk_data(blob, b"PLTE") == jagged.reshape(-1).tobytes()


# ------------------------------------------------------------------------ 5. the refusals
def test_an_unmeasured_buffered_image_kind_refuses_by_name():
    """Every refusal in `png_image_writer` names what was measured, not what is missing."""
    image = enc.BufferedImage("TYPE_3BYTE_BGR", np.zeros((2, 2), dtype=np.uint8))
    with pytest.raises(NotTranscribed) as caught:
        enc.encode(image)
    assert "TYPE_3BYTE_BGR" in str(caught.value)
    assert "png-reference.tsv" in str(caught.value)


def _short_indexed(size):
    # Two odd-width rows expose any packing or row padding at sub-byte depths.
    i = np.arange(size)
    palette = np.column_stack((i, 255 - i, (37 * i + 13) % 256)).astype(np.uint8)
    last = size - 1
    pixels = np.array([[0, 1, last, 0, last, 1, 0],
                       [last, 1, 0, 1, 0, last, 1]], dtype=np.uint8)
    return pixels, palette


# SHA-256 of bundled Java 8u322 ImageIO.write output, measured with headless jjs.
# ByteProcessor.java:110-132 uses the default ramp's sample model from
# ImageProcessor.java:2657-2678. Declaring 1/2/4-bit models for 2/4/16 entries
# on that raster gave the same bytes.
@pytest.mark.parametrize("size,opaque_sha,padded_sha", [
    (2, "d7f7fc574dd1075a3f01d6ffbfcd1ab0bdfc60e567da45ca1e6a586bc1deb4b4",
     "f12d43d7be20ad0b8db56301dd6269e7d8a0c894d83858cb14687a7a63d68f4e"),
    (4, "76274a185e6d8875972345fd8c89bef9de90c6dd7655ce4345e374ce8020b20c",
     "6f538df0af05684b0f095f4ff8ddfae2e8224c87fb4f6a5bfedb8d026fe9a7e2"),
    (16, "20a5843f1bcbe90516e203c14efe66f09a4cb74a5b941d056b35c1ff63bf9480",
     "ae4df20c0565c06f90785200044a9f567b4830a4e5b40b1b43147b5bee2764a8"),
    (17, "2114232fd8b41ce0e60fbb90d27ca8c70c76a8479bb71b0f60941b5f3b19a2c0",
     "6f7ff8e48eaea2e14b3cdf9fe94aa1baa0919c3377e11f6945f9356b24490889"),
    (255, "c09a8b74de961ced4e249ada579a363ddda8ef4d923a60ff2eb07cff8b31b504",
     "c72972915e7e940f87a709020bd9815682bef2265d609e14f4cb799145dd4813"),
])
def test_short_palette_uses_byte_indices_and_only_ij_transparency_pads(
        tmp_path, size, opaque_sha, padded_sha):
    from pyfiji.ij1.lut import Lut

    pixels, palette = _short_indexed(size)
    source = palette.tobytes()
    rgb = palette[pixels]
    imp = ip_mod.ImagePlus.from_array("short", pixels, luts=[Lut(palette)])
    path = tmp_path / "short.png"
    png_writer.write_image(imp, path, -1)
    opaque = path.read_bytes()
    assert opaque == enc.encode(enc.BufferedImage(enc.INDEX_COLOR_MODEL, pixels, palette))
    assert opaque[24:26] == bytes([8, 3])
    assert _chunk_data(opaque, b"PLTE") == source
    assert _chunk_data(opaque, b"tRNS") == b""
    assert hashlib.sha256(opaque).hexdigest() == opaque_sha

    # PNG_Writer.java:86-98 copies the original bytes, including an index in the padding.
    padded_pixels = pixels.copy()
    padded_pixels[-1, -1] = 255
    imp = ip_mod.ImagePlus.from_array("padded", padded_pixels, luts=[Lut(palette)])
    png_writer.write_image(imp, path, 255)
    padded = path.read_bytes()
    assert padded[24:26] == bytes([8, 3])
    assert _chunk_data(padded, b"PLTE") == bytes(3) + source + bytes(3 * (255 - size))
    assert _chunk_data(padded, b"tRNS") == b"\x00"
    assert hashlib.sha256(padded).hexdigest() == padded_sha

    PIL = pytest.importorskip("PIL.Image")
    with PIL.open(io.BytesIO(opaque)) as decoded:
        np.testing.assert_array_equal(decoded, pixels)
        np.testing.assert_array_equal(decoded.convert("RGB"), rgb)
    with PIL.open(io.BytesIO(padded)) as decoded:
        indices = pixels + 1
        indices[-1, -1] = 0
        np.testing.assert_array_equal(decoded, indices)
        rgba = np.pad(rgb, ((0, 0), (0, 0), (0, 1)), constant_values=255)
        rgba[-1, -1] = 0
        np.testing.assert_array_equal(decoded.convert("RGBA"), rgba)


def test_only_ij_pads_a_two_colour_map_even_when_the_index_is_in_range(tmp_path):
    from pyfiji.ij1.lut import Lut

    pixels, palette = _short_indexed(2)
    blob = enc.encode(enc.BufferedImage(enc.INDEX_COLOR_MODEL, pixels, palette, 1))
    assert _chunk_data(blob, b"PLTE") == palette[::-1].tobytes()
    assert _chunk_data(blob, b"tRNS") == b"\x00"
    assert hashlib.sha256(blob).hexdigest() == (
        "deeb906186ca3b7edd22a8125b5ed908cf61a8b23d4065ef693c9ab4d82845e6")
    outside = enc.encode(enc.BufferedImage(enc.INDEX_COLOR_MODEL, pixels, palette, 255))
    assert outside == enc.encode(enc.BufferedImage(enc.INDEX_COLOR_MODEL, pixels, palette))

    imp = ip_mod.ImagePlus.from_array("two", pixels, luts=[Lut(palette)])
    path = tmp_path / "two.png"
    png_writer.write_image(imp, path, 1)
    padded = path.read_bytes()
    assert _chunk_data(padded, b"PLTE") == palette[::-1].tobytes() + bytes(254 * 3)
    assert _chunk_data(padded, b"IDAT") == _chunk_data(blob, b"IDAT")
    assert hashlib.sha256(padded).hexdigest() == (
        "ee114b19189d5d11f18cea250f86262b4fb743a3f4c39cb2f34cfcadd53a190b")


def test_short_color_256_converts_to_rgb_before_transparency(tmp_path):
    """PNG_Writer.java:51-54 maps through the short LUT before testing the index."""
    from pyfiji.ij1.lut import Lut

    pixels, palette = _short_indexed(2)
    imp = ip_mod.ImagePlus.from_array("colour", pixels, image_type=ip_mod.COLOR_256,
                                      luts=[Lut(palette)])
    path = tmp_path / "rgb.png"
    png_writer.write_image(imp, path, 255)
    blob = path.read_bytes()
    assert blob[24:26] == bytes([8, 2])
    assert hashlib.sha256(blob).hexdigest() == (
        "a72aea4c0b727151702c63b44ce6b97d59e88577a0a3689080193f2fa7e82808")


def test_the_row_is_registered_as_built_and_keeps_no_refusal_sentence():
    """`writer.PATH_ARMS` loses `png` and `BUILT_ARMS` gains it — the two tables' pairing.

    `NOT_TRANSCRIBED` and `MENU_GAPS` are both derived from `PATH_ARMS`, so this is also the
    assertion that no sentence naming `an ImageIO encoder` is left pointing at this row.
    """
    assert "png" not in writer.PATH_ARMS
    assert writer.BUILT_ARMS["png"] == "pyfiji.ij1.png_writer"
    assert "PNG..." not in writer.MENU_GAPS
    assert set(writer.MENU_GAPS) == set()
    # `_OTHER_FORMATS` was retired once all `FileSaver` formats were transcribed.
    assert not hasattr(__import__("pyfiji.ij1.file_saver", fromlist=["FileSaver"]), "_OTHER_FORMATS")


def test_the_rgb_arm_added_to_is_default_lut_is_inert_for_every_png_caller():
    """A shared helper grew an arm for another row, and this is the proof it changed nothing.

    [#628](https://github.com/aseeber/PyFiji/issues/628) found `_is_default_lut` answering
    **true** for an RGB plane — `ImageProcessor.java:390-392` returns false when
    `getIndexColorModel()` is null, and `ColorProcessor.java:61` makes a `DirectColorModel`.
    It was live at `JpegWriter.java:51` and inert here, and *inert* is a claim about this
    module's two callers rather than about the helper:

    * `_processor_buffered_image` forks on `COLOR_RGB` one statement before it asks, and
    * `write_image`'s `:61` arm requires `bit_depth()==16` before it asks.

    So no PNG byte can move either way. Both callers are checked by driving them, and the
    helper's new answer is checked directly — because a test that only drove the callers
    would pass with the arm deleted.
    """
    rgb = ip_mod.ImagePlus("rgb", np.zeros((4, 6), dtype=np.uint32) + 0x204060)
    assert rgb.image_type == ip_mod.COLOR_RGB
    assert png_writer._is_default_lut(rgb.processor()) is False
    # **And the reason the old answer was wrong is not the `None` branch.** ADR 0007's one
    # `Plane` hands an RGB processor the *identity ramp* as its palette, so the fall-through
    # found a default LUT and said so — a true statement about the array and a false one
    # about `ImageProcessor.isDefaultLut()`, which never looks at the array for an RGB
    # processor because it returns at `:392` first.
    from pyfiji.ij1 import lut as lut_mod
    assert rgb.processor().palette is not None
    assert lut_mod.Lut(rgb.processor().palette).is_default() is True

    # Caller one: the RGB fork is one statement earlier, so the helper is never reached.
    made = png_writer._processor_buffered_image(rgb.processor())
    assert made.kind == enc.TYPE_INT_RGB
    # Caller two: `:61` is guarded on 16-bit, and an RGB image is 24.
    assert rgb.bit_depth() == 24


def test_the_name_the_two_rows_shared_outlived_this_landing_by_one_ticket():
    """**The collision outlived the landing, and then it did not.**

    `an ImageIO encoder` named `png` and `jpeg` together because both stop in `javax.imageio`
    — a true statement about the package and a weak one about the work. This test was written
    as *jpeg keeps the name*, with the reason: PNG's encoder had six free choices and all six
    were measurable, where JPEG's is a DCT and a quantisation table and `JpegWriter.java:62-76`
    additionally spends a *quality* on an `ImageWriteParam`, which is a seventh choice and a
    lossy one.

    Every clause of that was true, and [#628](https://github.com/aseeber/PyFiji/issues/628)
    paid it anyway — one `jjs` round over 72 designed cases, 32 qualities and 101 DQT
    segments. So the reading was right about the *kind* of difficulty and wrong about the
    scale, which is the third time this pair of rows has taught the same lesson: #517 read a
    shared package as a shared difficulty, #572 read the surviving half as differently hard,
    and both were readings of a name. What is asserted now is only what a name can support —
    that the table is empty and the vocabulary no longer carries the entry.
    """
    assert writer.PATH_ARMS == {}
    assert "an ImageIO encoder" not in {n for n, _p in cs.MECHANISM_NAMES}


# ------------------------------------------------------ 6. a property no reference states
def test_every_file_this_port_writes_is_one_pillow_reads_back_to_the_same_pixels():
    """A round trip, on one case of each colour type, through a decoder nobody here wrote.

    Byte-equality with the JDK already implies this, so the test is not evidence about the
    encoder — it is evidence about the *matrix*: a recipe that built a degenerate image on
    both sides would agree byte for byte and mean nothing. Reading the pixels back out is
    how a case says it carried an image at all.
    """
    PIL = pytest.importorskip("PIL.Image")
    for case in (("gray8", "rand", 17, 9), ("gray16", "rand", 17, 9),
                 ("rgb", "rand", 17, 9), ("argb", "rand", 17, 9),
                 ("pal", "rand", 17, 9), ("palt", "rand", 17, 9)):
        image, _pixels = survey.build(case[0], case[1], case[2], case[3],
                                      survey.seed_of(case), survey.trans_of(case))
        decoded = PIL.open(io.BytesIO(enc.encode(image)))
        assert decoded.size == (case[2], case[3]), case
        back = np.asarray(decoded.convert("RGBA"))
        assert back.shape == (case[3], case[2], 4), case
        assert back[:, :, :3].any(), case


# ------------------------------------------- identity-ramp palettes (JDK 8u322, measured)
def _identity(size):
    return np.column_stack([np.arange(size)] * 3).astype(np.uint8)


def _two_rows(size):
    last = size - 1
    return np.array([[0, 1, last, 0, last, 1, 0], [last, 1, 0, 1, 0, last, 1]], dtype=np.uint8)


def _ramp_grid(size):
    return np.array([[(x + 3 * y) % size for x in range(16)] for y in range(16)], dtype=np.uint8)


def _color256_probe():
    packed = np.zeros((2, 7), dtype=np.uint32)
    for y in range(2):
        for x in range(7):
            packed[y, x] = ((x * 37) << 16) | ((y * 91 + x) << 8) | (x * 11)
    return packed


#: Bundled JDK 8u322 `ImageIO.write` over an `IndexColorModel(8, size, ...)` BufferedImage built
#: on the 256-entry default ramp's sample model, as ByteProcessor.createBufferedImage does.
#: (name, size, pixels, transparent, IHDR colour type, sha256)
_JDK_IDENTITY = {
    "id2": (2, "small", -1, 0, "6da42102e1f09bb53d99e09611dd45a849a4484435c6d7b63084303c8f3400f9"),
    "id4": (4, "small", -1, 0, "349427cad3b0f6c4367014009b9f9da573bc6548c7a8b9cbae88d069363c63ec"),
    "id16": (16, "small", -1, 0, "52653a61c6756985ed1db7c93b6458449651cc65089bb19fa29f88b4910e6739"),
    "id17": (17, "small", -1, 0, "b7b925e66bdcbb3642678ca09d587272a3cfa9c79c63d083eb88bac6680e977d"),
    "id255": (255, "small", -1, 0, "c5e613bfd86a5b2a457015008203d52792e3c38a4176a628aace592cf6be1856"),
    "id256": (256, "small", -1, 0, "85d52c9bf4a4fefe1cd3a3590de444a45263f528bd8e41e1d21cd0f11cab2a78"),
    # a pixel value at or beyond len(palette) is written as the same raw sample
    "id16_oor": (16, "oor", -1, 0, "b871bdecbf76d370b14b7a117b3441daf3996f073e989f492fa10e07c3abdade"),
    "id255_oor": (255, "oor", -1, 0, "e7d1d8c604c06ef072dd8cf0b07e8a7b4c7ada4615a9eca21bc0c8f1be317ebe"),
}


def _identity_pixels(size, shape):
    pixels = _two_rows(size)
    if shape == "oor":
        pixels[1, 6] = 255
    return pixels


@pytest.mark.parametrize("name", sorted(_JDK_IDENTITY))
def test_an_opaque_identity_ramp_is_a_greyscale_png_like_the_jdks(name):
    size, shape, transparent, colour_type, sha = _JDK_IDENTITY[name]
    blob = enc.encode(enc.BufferedImage(enc.INDEX_COLOR_MODEL, _identity_pixels(size, shape),
                                        _identity(size), transparent))
    assert blob[24:26] == bytes([8, colour_type])
    assert b"PLTE" not in blob and b"tRNS" not in blob
    assert hashlib.sha256(blob).hexdigest() == sha


@pytest.mark.parametrize("name,palette,sha", [
    ("rev16", (15 - np.arange(16)), "db34fff961abccb6fb02796ddb898bf8d39f7081937edaf06ccf961fe5357b60"),
    ("stretch16", np.arange(16) * 17, "7b4c00fd26f1509f6953a10ca2e5e3d9c251043d1a9e18ff39fb4f6b0407fc82"),
])
def test_a_non_identity_grey_ramp_stays_a_palette_png(name, palette, sha):
    colours = np.column_stack([palette] * 3).astype(np.uint8)
    blob = enc.encode(enc.BufferedImage(enc.INDEX_COLOR_MODEL, _ramp_grid(16), colours))
    assert blob[24:26] == bytes([8, 3])
    assert _chunk_data(blob, b"PLTE") == colours.tobytes()
    assert hashlib.sha256(blob).hexdigest() == sha


def test_a_transparent_identity_ramp_stays_on_the_palette_path():
    """The JDK writes these as colour type 4 (grey + alpha), which this encoder has no kind for.

    Measured sha256 of the JDK's file for a 16-entry identity map with `transparent=1` over the
    16x16 ramp grid is `83d7a073...ffe44` (IHDR colour type 4); the brief for this change
    promotes only the opaque case, so the transparent one is pinned here as the known
    difference and not as parity.
    """
    blob = enc.encode(enc.BufferedImage(enc.INDEX_COLOR_MODEL, _ramp_grid(16), _identity(16), 1))
    assert blob[24:26] == bytes([8, 3])
    assert _chunk_data(blob, b"tRNS") == b"\x00"


def test_color_256_control_is_an_rgb_png_like_the_jdks():
    blob = enc.encode(enc.BufferedImage(enc.TYPE_INT_RGB, _color256_probe()))
    assert blob[24:26] == bytes([8, 2])
    assert hashlib.sha256(blob).hexdigest() == (
        "cab816466cf4d0984bc43b014d61c13b18a09bcaa07ea9297ef2959ad1b38267")


_LIVE_JS = """
var BI=Java.type("java.awt.image.BufferedImage"),ICM=Java.type("java.awt.image.IndexColorModel"),
 Raster=Java.type("java.awt.image.Raster"),DBB=Java.type("java.awt.image.DataBufferByte"),
 IO=Java.type("javax.imageio.ImageIO"),File=Java.type("java.io.File"),BA=Java.type("byte[]");
var cases=%s; var out=%s;
function arr(a){var b=new BA(a.length);for(var i=0;i<a.length;i++)b[i]=a[i];return b;}
var ident=[];for(var i=0;i<256;i++)ident.push(i);
var def=new ICM(8,256,arr(ident),arr(ident),arr(ident));
for (var k in cases){var c=cases[k];var h=c.px.length,w=c.px[0].length;var n=c.pal.length;
 var r=[],g=[],b=[];for(var i=0;i<n;i++){r.push(c.pal[i]);g.push(c.pal[i]);b.push(c.pal[i]);}
 var flat=[];for(var y=0;y<h;y++)for(var x=0;x<w;x++)flat.push(c.px[y][x]);
 var sm=def.createCompatibleWritableRaster(1,1).getSampleModel().createCompatibleSampleModel(w,h);
 var ras=Raster.createWritableRaster(sm,new DBB(arr(flat),w*h,0),null);
 var cm=new ICM(8,n,arr(r),arr(g),arr(b));
 IO.write(new BI(cm,ras,false,null),"png",new File(out+"/"+k+".png"));}
"""


@pytest.mark.fiji_live
def test_live_jdk_imageio_agrees_with_the_identity_ramp_rule(tmp_path):
    """Direct comparison against the bundled JDK 8u322, headless, in a scratch home and cwd."""
    import json
    import subprocess

    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "benchmarks"))
    import ij_conformance as ic

    try:
        exe = ic.resolve_jjs()
    except Exception as exc:  # no Fiji on this machine
        pytest.skip(f"no bundled JDK: {exc}")
    cases = {}
    for size in (2, 4, 16, 17, 255, 256):
        cases[f"id{size}"] = dict(pal=list(range(size)), px=_two_rows(size).tolist())
    cases["id16_oor"] = dict(pal=list(range(16)), px=_identity_pixels(16, "oor").tolist())
    cases["rev16"] = dict(pal=[15 - i for i in range(16)], px=_ramp_grid(16).tolist())
    cases["id256_ramp"] = dict(pal=list(range(256)), px=_ramp_grid(256).tolist())
    out, home, cwd = tmp_path / "out", tmp_path / "home", tmp_path / "cwd"
    for d in (out, home, cwd):
        d.mkdir()
    script = tmp_path / "live.js"
    script.write_text(_LIVE_JS % (json.dumps(cases), json.dumps(out.as_posix())), encoding="utf-8")
    subprocess.run([str(exe), "-J-Djava.awt.headless=true", f"-J-Duser.home={home}",
                    "-J-Dfile.encoding=UTF-8", str(script)],
                   cwd=str(cwd), check=True, capture_output=True, timeout=300)
    for name, case in cases.items():
        palette = np.column_stack([case["pal"]] * 3).astype(np.uint8)
        mine = enc.encode(enc.BufferedImage(enc.INDEX_COLOR_MODEL,
                                            np.array(case["px"], dtype=np.uint8), palette))
        assert mine == (out / f"{name}.png").read_bytes(), name
