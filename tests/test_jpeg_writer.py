"""`com.sun.imageio.plugins.jpeg`, and the `File ▸ Save As ▸ Jpeg...` row it lands.

[#628](https://github.com/aseeber/PyFiji/issues/628).
[#623](https://github.com/aseeber/PyFiji/issues/623) left this row refusing on
`an ImageIO encoder` and wrote down, carefully and accurately, every setting
`JpegWriter.saveAsJpeg` hands the writer — and said in as many words that **none of it had
been driven**. This file is that sentence driven.

Five tiers, each failing differently on purpose.

- **Against the JDK's own encoder, over a designed matrix.**
  `docs/wayfinder/jpeg-reference.tsv` is 72 JPEGs `javax.imageio` wrote under `jjs` at the
  install's own quality, 32 more over a quality sweep that crosses `JpegWriter.java:80`'s
  fork, and 101 DQT segments. `tools/jpeg_survey.py --compare` rebuilds every one through
  `ij1/jpeg_image_writer.py` and compares length, MD5 and — on the 70 small enough to commit
  — the full hex. What this file adds is the *reading* of those cells.
- **Against the reading that preceded them.** #623's own paragraph named `jcparam.c` as the
  source of the quantisation tables. It is not, and the 101 measured segments are what says
  so; the test that asserts the disagreement is the sharpest thing in this file.
- **Against the committed cell.** `command-effects.tsv:72`, driven through `executer.run` on
  both specimens with the reference's own options string — `test_png_writer.py`'s recipe,
  which is #150's landing rule. Both digests whole: a JPEG carries no clock.
- **Against ij1's source.** The two arms of `:48-52`, the `.temp`-and-rename at `:66-71` and
  `:127-131`, and the conditional `updateImp` at `FileSaver.java:390` that makes one row
  produce two different `after` cells.
- **Against nothing at all.** That the files this port writes are ones Pillow can read back,
  which is a property no reference states and every user has.
"""
from __future__ import annotations

import hashlib
import io
import pathlib
import sys
import threading

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                          # noqa: E402
import jpeg_survey as survey                                         # noqa: E402

from pyfiji.ij1 import (executer, file_saver, jpeg_image_writer as enc, jpeg_writer, macro,
                        writer)                                      # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                      # noqa: E402

REPO = pathlib.Path(__file__).resolve().parent.parent
SOURCE = REPO / "build" / "ij1src" / "ImageJ-1.54p" / "ij" / "plugin" / "JpegWriter.java"
needs_tree = pytest.mark.skipif(not SOURCE.exists(), reason="vendored ij1 tree absent")

ROW = {r["label"]: r for r in cs.effects()}["Jpeg..."]


def cells():
    """`(group, case) -> field -> value` over the whole of `jpeg-reference.tsv`."""
    out: dict = {}
    with io.open(survey.REFERENCE, encoding="utf-8") as handle:
        header = handle.readline().rstrip("\n").split("\t")
        for line in handle:
            record = dict(zip(header, line.rstrip("\n").split("\t")))
            out.setdefault((record["group"], record["case"]), {})[record["field"]] = \
                record["value"]
    return out


CELLS = cells()


@pytest.fixture(autouse=True)
def _clean_statics():
    """`JpegWriter`'s two statics and `FileSaver`'s quality are a JVM's lifetime in ij1."""
    jpeg_writer.reset_statics()
    file_saver.reset_jpeg_quality()
    yield
    jpeg_writer.reset_statics()
    file_saver.reset_jpeg_quality()


# --------------------------------------------- 1. the JDK's encoder, byte for byte
def test_every_designed_case_comes_back_byte_for_byte():
    """The whole of `--compare`, run as a test so the ratchet is the suite and not a flag.

    `png_survey`'s shape: a reference grader needs no `--check` when a test re-derives every
    comparison it makes, and this one does — 72 byte cases, 32 quality cases and 101
    quantisation tables, with no JVM anywhere.
    """
    assert survey.compare() == 0


def test_the_committed_reference_grades_whole_files_and_not_only_digests():
    """A digest says *not this* and nothing else, so `hex` has to be there to read.

    The one thing that would make the tier above vacuous is a reference with no bytes in it.
    70 of the 72 cases are under `HEX_MAX` and carry the file whole; the two that are not are
    named here so that a future `HEX_MAX` that quietly dropped them to zero is red.
    """
    hexed = {case for (group, case), fields in CELLS.items()
             if group == "bytes" and "hex" in fields}
    byte_cases = {case for group, case in CELLS if group == "bytes"}
    assert len(byte_cases) == 72
    assert byte_cases - hexed == {"gray_rand_96x64", "rgb_rand_96x64"}
    sample = CELLS[("bytes", "rgb_bands_16x16")]
    assert len(bytes.fromhex(sample["hex"])) == int(sample["size"]) > 0


def test_no_case_disagrees_with_its_own_second_write():
    """`diff` is `none` on all 72, so a JPEG this writer makes carries no clock.

    That is what makes `command-effects.tsv:72`'s digest reproducible at all, and it is the
    property `ZIP...` has not got — `test_zip_output_stream.py` can match a length and not a
    digest for exactly this reason.
    """
    diffs = {fields["diff"] for (group, _case), fields in CELLS.items() if group == "bytes"}
    assert diffs == {"none"}


# ---------------------- 2. the reading that preceded the measurement, and where it was wrong
def _ijg_integer_table(base, quality):
    """`jcparam.c`'s `jpeg_add_quant_table` with `jpeg_quality_scaling`, in IJG's integers.

    Spelled here rather than in `src/` on purpose: it is **not** what the JDK runs, and a
    module that carried it would be carrying a second answer to a question that has one.
    """
    quality = max(1, min(100, quality))
    scale = 5000 // quality if quality < 50 else 200 - quality * 2
    return tuple(min(255, max(1, (v * scale + 50) // 100)) for v in base)


def test_the_quantisation_tables_are_the_jdks_float_scaling_and_not_ijgs_integer_one():
    """**The ticket's own plan said to transcribe `jcparam.c`. It would have been wrong.**

    101 qualities x 2 tables x 64 entries is 12,928 measured bytes. The port's rule misses
    none of them; IJG's integer rule — the one `file_saver`'s #623 paragraph names as the
    source — misses 1,032, over 57 of the 202 tables and 35 distinct qualities. **85 is one
    of them**, so the disagreement is not an academic one at the far end of the range: it is
    four bytes of the luminance table in the file `command-effects.tsv:72` grades.
    """
    ijg_misses = 0
    qualities_wrong = set()
    for quality in range(101):
        measured = CELLS[("qtable", f"q{quality}")]["dqt"].split("|")
        for index, base in ((0, enc.K1_LUMINANCE), (1, enc.K2_CHROMINANCE)):
            want = tuple(bytes.fromhex(measured[index])[1:65])
            assert bytes.fromhex(measured[index])[0] == index
            assert enc.quant_table(quality, index) == want
            if _ijg_integer_table(base, quality) != want:
                ijg_misses += sum(1 for a, b in zip(_ijg_integer_table(base, quality), want)
                                  if a != b)
                qualities_wrong.add(quality)
    assert ijg_misses == 1032
    assert len(qualities_wrong) == 35
    assert 85 in qualities_wrong


def test_at_the_installs_own_quality_the_disagreement_is_four_rounding_ties():
    """And each of the four needs float32 to land on the right side of the half.

    `2.0f - 2.0f*0.85f` is a hair below three tenths and `2.0 - 2.0*0.85` in **double** is a
    hair above, so the same expression at double precision answers IJG's wrong number by a
    different route. The three bases are 35, 55 and 95; their exact products are 10.5, 16.5
    and 28.5, which is the only kind of entry a representation error can decide.
    """
    measured = tuple(bytes.fromhex(CELLS[("qtable", "q85")]["dqt"].split("|")[0])[1:65])
    differing = [(base, got, want)
                 for base, got, want in zip(enc.K1_LUMINANCE,
                                            _ijg_integer_table(enc.K1_LUMINANCE, 85),
                                            measured)
                 if got != want]
    assert [(b, g, w) for b, g, w in differing] == [(35, 11, 10), (55, 17, 16),
                                                    (55, 17, 16), (95, 29, 28)]
    assert _ijg_integer_table(enc.K2_CHROMINANCE, 85) == \
        tuple(bytes.fromhex(CELLS[("qtable", "q85")]["dqt"].split("|")[1])[1:65])

    in_double = 2.0 - 2.0 * 0.85
    assert in_double > 0.3 and float(enc.scale_factor(85)) < 0.3
    assert [int(base * in_double + 0.5) for base, _got, _want in differing] == [11, 17,
                                                                                17, 29]


def test_the_scale_is_seeded_from_the_float_quality_and_not_from_the_integer_percent():
    """One line of `scale_factor`, and eight of the 12,928 entries turn on it.

    `JpegWriter.java:76` is `quality/100f`, so the JDK's scaling sees a float. Seeding the
    identical expression from the integer percent instead — `50.0f/quality`, which is the
    spelling a reader coming from IJG would reach for — reproduces all but eight. This test
    is what stops that simplification from being made later by somebody tidying up.
    """
    def from_percent(quality):
        if quality <= 0:
            return np.float32(np.inf)
        if quality < 50:
            return np.float32(50.0) / np.float32(quality)
        return (np.float32(200) - np.float32(2) * np.float32(quality)) / np.float32(100)

    misses = 0
    for quality in range(101):
        measured = CELLS[("qtable", f"q{quality}")]["dqt"].split("|")
        scale = from_percent(quality)
        for index, base in ((0, enc.K1_LUMINANCE), (1, enc.K2_CHROMINANCE)):
            want = tuple(bytes.fromhex(measured[index])[1:65])
            for value, target in zip(base, want):
                scaled = np.float32(value) * scale + np.float32(0.5)
                got = 255 if not np.isfinite(scaled) else int(scaled)
                if min(255, max(1, got)) != target:
                    misses += 1
    assert misses == 8


def test_the_huffman_tables_are_the_standard_ones_and_the_writer_never_optimises():
    """T.81 Annex K.3, identical on every case including the two an optimiser would reshape.

    `flat`'s entropy-coded segment is six bytes and `rand`'s is thousands; an encoder with
    `optimize_coding` on would write different DHTs for them. The reference says it writes the
    same four, which is what lets `jpeg_image_writer` carry them as constants at all.
    """
    emitted = "|".join(bytes([tc_th]).hex() + bytes(bits).hex() + bytes(vals).hex()
                       for tc_th, bits, vals in enc.HUFFMAN_TABLES)
    colour = {fields["dht"] for (group, case), fields in CELLS.items()
              if group == "bytes" and case.startswith("rgb_")}
    grey = {fields["dht"] for (group, case), fields in CELLS.items()
            if group == "bytes" and case.startswith("gray_")}
    assert len(colour) == 1 and len(grey) == 1
    assert colour.pop() == emitted
    assert grey.pop() == "|".join(emitted.split("|")[:2])


def test_the_jfif_header_is_version_one_point_two_where_libjpegs_own_default_is_one_point_one():
    """Three bytes nothing but a measurement settles, and one of them is not libjpeg's.

    `jcmarker.c`'s `emit_jfif_app0` writes `cinfo->JFIF_minor_version`, which
    `jpeg_set_defaults` leaves at **1**. Every file the JDK wrote here says 2. So the JDK sets
    it itself, and a transcription of the IJG default would have been one byte wrong in every
    JPEG this port ever writes.
    """
    app0 = {fields["app0"] for (group, _case), fields in CELLS.items() if group == "bytes"}
    assert app0 == {enc.APP0_JFIF.hex()}
    assert enc.APP0_JFIF[:5] == b"JFIF\x00"
    assert (enc.APP0_JFIF[5], enc.APP0_JFIF[6]) == (1, 2)
    assert enc.APP0_JFIF[7] == 0                                   # density_unit: none
    assert enc.APP0_JFIF[8:12] == bytes((0, 1, 0, 1))              # X_density, Y_density
    assert enc.APP0_JFIF[12:] == bytes((0, 0))                     # no thumbnail


def test_the_marker_sequence_is_one_dqt_per_table_and_never_a_restart_interval():
    """Two DQT markers and four DHT markers, not one of each carrying several tables.

    A decoder cannot tell the two spellings apart and a digest can, which is the whole reason
    this field is committed rather than reasoned about.
    """
    colour = {fields["markers"] for (group, case), fields in CELLS.items()
              if group == "bytes" and case.startswith("rgb_")}
    grey = {fields["markers"] for (group, case), fields in CELLS.items()
            if group == "bytes" and case.startswith("gray_")}
    assert colour == {"SOI,APP0,DQT,DQT,SOF0,DHT,DHT,DHT,DHT,SOS,ECS,EOI"}
    assert grey == {"SOI,APP0,DQT,SOF0,DHT,DHT,SOS,ECS,EOI"}
    assert "DRI" not in "".join(colour | grey)


def test_the_quality_fork_moves_one_byte_of_sof_and_nothing_else():
    """`JpegWriter.java:80`'s `quality>=90` against `:111`'s `samplingmode = 17`.

    The metadata arm at `:85-123` walks a DOM tree and writes two attributes, and what comes
    out differs from the default arm in **the luma sampling byte alone** — same markers, same
    two DQTs, same four DHTs. So the thirty-eight lines ij1 spends there buy one nibble pair,
    and `jpeg_image_writer` can take a `subsampling` argument instead of a metadata tree.
    """
    at85 = CELLS[("quality", "rgb_rand_17x9_q85")]
    at90 = CELLS[("quality", "rgb_rand_17x9_q90")]
    assert at85["sof0"][:14] == at90["sof0"][:14]                  # precision, h, w, ncomp, id
    assert (at85["sof0"][14:16], at90["sof0"][14:16]) == ("22", "11")
    assert at85["sof0"][16:] == at90["sof0"][16:]
    assert at85["markers"] == at90["markers"]
    assert jpeg_writer._sampling(85) == enc.YUV420
    assert jpeg_writer._sampling(90) == enc.YUV444


def test_grey_is_one_component_and_the_metadata_arm_cannot_touch_it():
    """`JpegWriter.java:106` requires three SOF children, and a grey SOF has one.

    So a grey image is written identically at 89 and at 90 but for its tables — the fork is
    structurally unreachable for it, which is a thing the source says and the reference
    confirms by its SOF being `0x11` at every quality including 100.
    """
    for quality in (0, 50, 85, 89, 90, 95, 100):
        sof = CELLS[("quality", f"gray_rand_17x9_q{quality}")]["sof0"]
        assert sof.endswith("01011100"), (quality, sof)            # 1 comp, id 1, 0x11, q0


def test_the_draw_image_blit_is_the_identity_on_every_grey_and_a_luma_on_every_colour():
    """`JpegWriter.java:60` onto the two destinations `:53` can make.

    `TYPE_BYTE_GRAY`'s colour space is `CS_GRAY` and sRGB is not linear, so a reading would
    predict a gamma here. It is not one: the blit is `(77r + 150g + 29b + 128) >> 8`, whose
    weights sum to exactly 256, so every grey is a fixed point. And `:51`'s first conjunct is
    `isDefaultLut()`, so **grey is the only thing that can reach that arm** — the conversion
    is real and it is the identity everywhere the row can get to it.
    """
    blit = CELLS[("blit", "gray")]
    greys = [int(v) for v in blit["greys"].split(",")]
    colours = [int(v) for v in blit["colours"].split(",")]
    assert greys == list(range(256))
    assert CELLS[("blit", "rgb")]["identity"] == "true"

    source = np.array([[(v << 16) | (v << 8) | v for v in range(256)],
                       [(v << 16) | (((v * 97) & 255) << 8) | ((v * 151) & 255)
                        for v in range(256)]], dtype=np.uint32)
    drawn = jpeg_writer._draw_image(source, enc.TYPE_BYTE_GRAY)
    assert list(drawn.pixels[0]) == greys
    assert list(drawn.pixels[1]) == colours


# ----------------------------------------------------------------- 3. the row's cell
@pytest.fixture(params=["a", "b"])
def ran(request, tmp_path):
    """Drive `File ▸ Save As ▸ Jpeg...` under the reference's own options string.

    `test_png_writer.ran`'s recipe, and the key is `save` for the same measured reason:
    `Macro.trimKey` cuts `"Save as JPEG (85)"` at the first space, so all eleven of
    `FileSaver`'s chooser titles share one macro key. **The title is the one of the eleven
    that is not a literal** — `FileSaver.java:376` interpolates the quality — and it makes no
    difference here precisely because of that trim.
    """
    which = request.param
    directory = tmp_path / which
    directory.mkdir()
    cs.precondition(which, directory)
    threading.current_thread().name = f"Run$_test_jpeg_{which}"
    macro.set_options(f"save=[{directory}/o.tif]")
    try:
        executer.register_menu_rows()
        executer.run("Jpeg...")
    finally:
        macro.set_options(None)
    return which, directory


def test_the_row_reproduces_every_producible_term_of_its_committed_cell(ran):
    """`command-effects.tsv:72`, five of six terms, re-serialised in the reference's order."""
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

    A length and a four-byte SHA-256 per file, out of a running Fiji at
    `command_effects.js:1247-1259`, read off the committed row rather than spelled —
    `tools/sampled_cells.py` forbids a file asserting a value that is a *draw* on another
    row, and both of these are. Every stage has to be right at once — the colour conversion,
    the chroma downsampler's alternating bias, the integer DCT, the quantisation rounding,
    the Huffman coder's byte stuffing and the final pad of 1-bits — and a near-miss is
    indistinguishable here from a wrong one.
    """
    which, directory = ran
    fiji = dict(part.split(":", 1)
                for part in dict(cs.cell_keys(ROW["after_" + which]))["files"].split(";"))
    live = {p.name: f"{p.stat().st_size}:{hashlib.sha256(p.read_bytes()).hexdigest()[:8]}"
            for p in sorted(directory.iterdir()) if p.is_file()}
    assert live == fiji
    assert (directory / "o.tif").read_bytes()[:2] == b"\xff\xd8"
    assert (directory / "o.tif").read_bytes()[-2:] == b"\xff\xd9"


def test_the_two_specimens_disagree_about_the_rename_and_the_reason_is_the_bit_depth(ran):
    """One row, one click, two different `after` cells — `FileSaver.java:390`.

    `if (err==null && !(imp.getType()==GRAY16 || imp.getType()==GRAY32)) updateImp(...)`, so
    the 8-bit specimen's window is renamed to `o.tif` and its `changes` flag cleared while
    the 16-bit specimen's is untouched. Nothing about the JPEG says which; it is the one
    conditional `updateImp` of the eleven `Save As` arms, and it is the whole of why this
    row's `obs_b` carries one term where every sibling's carries six.
    """
    which, _directory = ran
    after = dict(cs.cell_keys(ROW["after_" + which]))
    if which == "a":
        assert (after["img.title"], after["img.chg"]) == ("o.tif", "0")
        assert len(list(cs.cell_keys(ROW["obs_a"]))) == 6
    else:
        assert (after["img.title"], after["img.chg"]) == ("s.tif", "1")
        assert [k for k, _ in cs.cell_keys(ROW["obs_b"])] == ["files"]


def test_the_row_overwrites_a_file_that_was_already_there(ran):
    """`:66-71` and `:127-131` — write to `o.tif.temp`, delete, rename.

    The precondition stages `o.tif` as a 224-byte file, so the replacing branch fires on both
    specimens and no `.temp` survives. Neither `png_writer` nor `gif_writer` has a
    counterpart for this pair and no other committed cell exercises it.
    """
    _which, directory = ran
    names = sorted(p.name for p in directory.iterdir() if p.is_file())
    assert names == ["o.tif", "s.tif"]
    assert "224" not in str(( directory / "o.tif").stat().st_size)


# ------------------------------------------------------------- 4. the class, against ij1
def test_the_row_is_built_and_the_writer_chain_has_nothing_left_refusing():
    """`writer.PATH_ARMS` is empty for the first time, and every table derived from it with it.

    The two tables under it are *derived*, so this one assertion covers the sentence, the menu
    gap and the mechanism name at once — which is the arrangement that let eight previous arms
    leave without anybody deleting a paragraph.
    """
    assert writer.PATH_ARMS == {}
    assert writer.NOT_TRANSCRIBED == {}
    assert writer.MENU_GAPS == {}
    assert writer.BUILT_ARMS["jpeg"] == "pyfiji.ij1.jpeg_writer"
    assert "Jpeg..." in writer.MENU_ROWS
    assert "save_as_jpeg" not in file_saver._OTHER_FORMATS


def test_the_static_save_goes_to_the_plugins_own_method_and_not_back_through_filesaver():
    """`JpegWriter.java:41` calls `JpegWriter.saveAsJpeg`, which does **not** rename a window.

    `file_saver.jpeg_writer_save` used to end in `FileSaver(imp).save_as_jpeg(path)`, which
    was indistinguishable from the real thing while both refused and is a different method
    now: `FileSaver.saveAsJpeg:391` calls `updateImp` and this one does not. So an
    `IJ.saveAs(imp, "jpeg", path)` renames nothing, and a window that was called `s.tif`
    before still is.
    """
    seen = []
    original = jpeg_writer.save
    try:
        jpeg_writer.save = lambda imp, path, quality: seen.append((imp, path, quality))
        file_saver.jpeg_writer_save("imp", "p.jpg", 61)
    finally:
        jpeg_writer.save = original
    assert seen == [("imp", "p.jpg", 61)]


@needs_tree
def test_the_type_fork_is_the_four_conjuncts_ij1_wrote_and_both_specimens_fail_two():
    """`:51`, read out of the source rather than restated."""
    text = SOURCE.read_text(encoding="utf-8").splitlines()
    assert "biType = BufferedImage.TYPE_BYTE_GRAY" in text[51]
    guard = text[50]
    for conjunct in ("ip.isDefaultLut()", "!imp.isComposite()", "!overlay",
                     "!ip.isThreshold()"):
        assert conjunct in guard
    # Specimen a fails two of the four independently: it carries an overlay and a threshold.
    assert "ovl=1" in ROW["pre_a"] and "thr=51-199" in ROW["pre_a"]
    assert "ovl=1" in ROW["pre_b"]


def test_the_two_statics_are_the_only_state_and_enhance_quality_overrides_the_derivation():
    """`:22-23`, `:80-82` and `:152-155`.

    Untouched, `disableSubsampling` is `quality>=90`. Once `enhanceQuality` has been called it
    is the flag, in **both** directions — so a quality of 95 can be written with chroma
    subsampling on, which no derivation from the quality could produce.
    """
    assert (jpeg_writer._disable_chroma_subsampling, jpeg_writer._chroma_subsampling_set) == \
        (False, False)
    assert (jpeg_writer._sampling(89), jpeg_writer._sampling(90)) == (enc.YUV420, enc.YUV444)

    jpeg_writer.disable_chroma_subsampling(False)
    assert (jpeg_writer._disable_chroma_subsampling, jpeg_writer._chroma_subsampling_set) == \
        (False, True)
    # At 95 the derivation says YUV444 and the override says otherwise — a combination no
    # reading of `quality>=90` alone could produce.
    assert jpeg_writer._sampling(95) == enc.YUV420

    jpeg_writer.enhance_quality(True)
    assert jpeg_writer._sampling(10) == enc.YUV444


# ------------------------------------------------------------------------ 5. the refusals
def test_a_buffered_image_type_the_class_cannot_produce_refuses_by_name():
    """`:48` and `:52` are the whole fork, so a third type is a guess and says so."""
    with pytest.raises(NotTranscribed) as excinfo:
        enc.BufferedImage(2, np.zeros((4, 4), dtype=np.uint32))
    assert "TYPE_INT_RGB and TYPE_BYTE_GRAY" in str(excinfo.value)


def test_a_sampling_the_writer_was_not_measured_on_refuses_by_name():
    """`JpegWriter.java:80` has two arms and the encoder admits exactly those two."""
    bi = enc.BufferedImage(enc.TYPE_BYTE_GRAY, np.zeros((8, 8), dtype=np.uint8))
    with pytest.raises(NotTranscribed) as excinfo:
        enc.write(bi, 85, subsampling="422")
    assert "JpegWriter.java:80" in str(excinfo.value)


# ------------------------------------------------------- 6. against nothing at all
def test_pillow_reads_back_what_this_port_wrote():
    """A property no reference states and every user has.

    Pillow is not an oracle here and must not become one — it decodes with libjpeg-turbo and
    `docs/adr/0016` records where that differs from the JDK. What it grades is only that the
    file is a *JPEG*: the right size, the right mode, and a decode that does not throw.
    """
    pil = pytest.importorskip("PIL.Image")
    rng = np.random.default_rng(628)
    packed = (rng.integers(0, 1 << 24, size=(23, 31), dtype=np.uint64)
              ).astype(np.uint32)
    blob = enc.write(enc.BufferedImage(enc.TYPE_INT_RGB, packed), 85)
    image = pil.open(io.BytesIO(blob))
    assert (image.size, image.mode, image.format) == ((31, 23), "RGB", "JPEG")
    assert np.asarray(image).shape == (23, 31, 3)
