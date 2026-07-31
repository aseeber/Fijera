"""#57's sixteen rows — 11 JPEG, 4 GIF, 1 PNG — each against Fiji's own two cells.

**These are the rows with no ij1 arithmetic to transcribe.** ij1 hands the bytes to the
JDK and keeps what comes back (`Opener.java:700`, `:754`), so the fidelity target is
another implementation's output and [ADR 0015](../docs/adr/0015-evidence-for-another-implementation.md)
is the convention that governs what counts as evidence: a digest match against the effect
reference, a **named library version**, and specimens chosen to discriminate. This file is
the first half; `test_jdk_decoders.py` is the second, and the two share
`tools/jdk_decoders.py`'s tables rather than restating them.

Same bar as #49, #50 and #55, restated rather than assumed: the **whole** observable
string, both cells, in the reference's own key order, with `command_survey.observable`
raising `Unmeasured` for anything it cannot produce. Nothing subset, and nothing compared
against PyFiji's own consistency.

WHAT THIS FILE ASSERTS THAT THE DIGEST TABLE CANNOT
===================================================
`tools/jdk_decoders.py --digests` already compares Pillow's decode against ij1's stored
array for all sixteen, and `test_jdk_decoders.py` runs it. That is a claim about **pixels**.
What it cannot see is everything between the decode and the window: which
`ImageProcessor` ij1 ends up holding, what palette it carries, the `FileInfo` the reader
fills, the title, the display range, the window frame. Those are the other twenty keys of
each cell, and `awt_image` plus `ImagePlus.from_awt_image` is where they are decided.

So a row can pass `--digests` and fail here, and one did while this was being built:
`Boats` and `Gel` come back from Pillow as mode `L` with **no palette**, which digests
identically to the JDK's real 256-entry grey ramp (findings §6) and would have left
`img.lut` reading `none` rather than `256:f3a25aa9`.

THE ROUTE, NOT THE FORMAT
=========================
Fifteen of the sixteen take `Toolkit.createImage` and one takes `ImageIO.read`, and that
split is ij1's dispatch rather than a property of the formats — `openCachedImage` sends a
`.gif` to `openJpegOrGif` because `GIF_Reader` *"does not correctly handle inverting LUTs"*
(`Opener.java:536-537`), and `getFileType`'s `case PNG` goes to `openUsingImageIO`
(`:359-360`). §4 below is the one row on the other route, and the nine committed specimens
in `test_jdk_decoders.py` are where the route's *consequences* are separated from the
format's.
"""
from __future__ import annotations

import pathlib
import struct
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                        # noqa: E402
import jdk_decoders as jd                                          # noqa: E402

from pyfiji.ij1 import awt_image, executer, opener, url_opener   # noqa: E402
from pyfiji.ij1.image_converter import NotTranscribed            # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                # noqa: E402

#: The sixteen, in the order `jdk-decoders.tsv` holds them — which is the probe's own
#: order and therefore not chosen here. Labels alone: the argument, the cells and the
#: tier all come out of the command table or the reference, so a row cannot be described
#: here in a way that disagrees with either.
SIXTEEN = [r["label"] for r in jd.sample_rows()]

ROWS = {r["label"]: r for r in cs.effects()}


@pytest.fixture(autouse=True)
def _clean(sample_row_state):
    """`conftest.sample_row_state`, made automatic for this file — see that fixture."""


@pytest.fixture(scope="session")
def cached_sixteen(cached_sample):
    """All sixteen samples in the build tree, verified once for the session.

    **Fails by name, never skips** — `cached_sample`'s own rule. Session-scoped because
    `NileBend.jpg` alone is 4200x4200 and re-digesting the set per test would dominate.
    """
    return [cached_sample(label) for label in SIXTEEN]


@pytest.fixture
def ran(request, tmp_path, cached_sixteen):
    """`(label, which)` -> that specimen's precondition, then that row."""
    label, which = request.param
    cs.precondition(which, tmp_path / which)
    executer.run(label)
    return label, which


def _row_cases():
    """The 32 `(label, specimen)` pairs, named so a failure reads as one row, one cell."""
    return [pytest.param((label, which), id=f"{label}-{which}")
            for label in SIXTEEN for which in ("a", "b")]


# ---------------------------------------------------------------------------
# 1. The ticket: sixteen rows, thirty-two whole cells
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("ran", _row_cases(), indirect=True)
def test_the_whole_cell_matches_fijis_own(ran):
    """**The ticket.** Every key of every cell, byte for byte, in the reference's order."""
    label, which = ran
    cell = ROWS[label]["after_a" if which == "a" else "after_b"]
    keys = [key for key, _ in cs.cell_keys(cell)]
    assert 21 <= len(keys) <= 23, keys
    assert cs.observable(keys) == cell


@pytest.mark.parametrize("label", SIXTEEN)
def test_every_key_of_every_cell_is_one_the_serialiser_produces(label):
    """The precondition for the test above — that nothing raises `Unmeasured`."""
    for column in ("after_a", "after_b"):
        keys = {key for key, _ in cs.cell_keys(ROWS[label][column])}
        assert keys <= cs.PRODUCED, sorted(keys - cs.PRODUCED)


@pytest.mark.parametrize("label", SIXTEEN)
def test_both_recorded_cells_are_identical_which_is_fijis_property_not_ours(label):
    """The tier, read off the reference and never derived from PyFiji."""
    row = ROWS[label]
    assert row["tier"] == "invariant"
    assert row["after_a"] == row["after_b"]
    assert row["outcome_a"] == row["outcome_b"] == "OK"


# ---------------------------------------------------------------------------
# 2. The registry: nothing left refusing by decoder
# ---------------------------------------------------------------------------

def test_the_sixteen_this_ticket_built_are_all_registered():
    """Criterion 9's own half, with the ticket's figures corrected and then superseded.

    #57 was written when the split was **11 open / 25 refusing** and says so. #52, #54 and
    #55 moved seven rows across before it started, so its arithmetic was stale in both
    terms: the real move was **18 -> 34** and **18 -> 2**.

    **And 34/2 has itself expired** — #60 built the last two, so the totals now live in
    `test_roi_bounds.py` and this test asserts only what #57 owns: that its own sixteen are
    registered and none of them is refusing. A total asserted in two files is a total that
    goes stale in one of them, which is what #57 spent a paragraph warning about.
    """
    assert len(SIXTEEN) == 16
    assert set(SIXTEEN) <= executer.OPEN_SAMPLES_BUILT
    assert not set(SIXTEEN) & set(executer.OPEN_SAMPLES_GAPS)


def test_no_gap_is_held_by_a_decoder_which_is_the_rename_58_made():
    """The rename #58 made, discharged — and now vacuously, which is worth saying.

    `NeedsMechanism` was `NeedsDecoder` until #58, and #57 is why the word had stopped
    being true: the two survivors waited on `TextRoi.updateBounds` re-measuring through
    `g.getFontMetrics`, an AWT surface rather than a reader.

    #60 built those two, so the set is empty and this assertion passes over nothing. Kept
    anyway, because the claim it makes is about the *table* and not about those two rows: a
    future gap whose reason names a decoder would fail here, which is the tripwire #58's
    rename exists to arm. ADR 0014 calls out a vacuous assertion as worth nothing when it
    is about PyFiji's own state — this one is about a rule for future entries, and the
    length is asserted beside it so "empty" cannot pass for "checked".
    """
    assert executer.OPEN_SAMPLES_GAPS == {}
    for reason in executer.OPEN_SAMPLES_GAPS.values():
        assert "decoder" not in reason


@pytest.mark.parametrize("label", SIXTEEN)
def test_each_of_the_sixteen_is_registered_from_the_command_table(label):
    """The argument is read out of the command table, never written down twice."""
    assert label in executer.OPEN_SAMPLES_BUILT
    assert label not in executer.OPEN_SAMPLES_GAPS


# ---------------------------------------------------------------------------
# 3. The three JPEG groups, and the one that would be right by accident
# ---------------------------------------------------------------------------

def test_convert_gray_jpeg_to_8_bits_fires_on_exactly_the_three_rows_measured():
    """Criterion 4. Findings §7.1: three of the eleven, not the seven #53 implied.

    A reader that collapsed *every* grey JPEG would be right on these three and right by a
    different route on the four `Nf1` files, which arrive from AWT already 8-bit indexed —
    so the rule and the coincidence are indistinguishable unless the split is asserted.
    The count comes off the probe's own `ij.grayjpeg` column and the membership is named,
    because "3" alone would pass if the wrong three fired.
    """
    fired = {r["label"] for r in jd.sample_rows() if r["ij.grayjpeg"] == "yes"}
    assert fired == {"Dot Blot", "TEM Filter", "Centipede Drawing (45KB)"}
    assert len(fired) == 3


def test_pyfiji_own_collapse_fires_on_those_three_and_no_others(cached_sixteen):
    """Criterion 4 **about PyFiji**, which is what the criterion actually asks.

    The test above reads the probe's `ij.grayjpeg` column — a property of the reference TSV,
    and one a mutation to `opener.convert_gray_jpeg_to_8_bits` leaves green. Code review
    named that gap: *"a test would fail if it fired on 4 or 2"* is a claim about the reader.

    So this opens all eleven JPEG rows through the reader and sorts them by what **PyFiji**
    ends up holding. The three-way split is the assertion, not the count: a collapse that
    fired on a fourth row would move it out of `colour` and into `collapsed`, and one that
    fired on two would move a row the other way — either fails here, naming the row.

    `nf1` is separated from `collapsed` although both end at 8 bits, because that is
    findings §7.1's whole point: the four arrive from AWT already indexed and the guard
    cannot run, so their `bd=8` is the *decoder's* doing. The discriminator is the palette
    `create_image` hands over, which a collapsed `Nf3` file does not have.
    """
    nf1, collapsed, colour = [], [], []
    for row in jd.sample_rows():
        if row["fmt"] != "JPEG":
            continue
        path = jd.SAMPLES / row["file"]
        awt = awt_image.create_image(path)
        imp = opener.open_jpeg_or_gif(str(path.parent), path.name)
        if awt.palette is not None:                       # indexed on arrival, `Nf1`
            nf1.append(row["label"])
            assert imp.bit_depth() == 8, row["label"]
        elif imp.bit_depth() == 8:                        # `Nf3`, and the guard fired
            collapsed.append(row["label"])
        else:
            colour.append(row["label"])
            assert imp.bit_depth() == 24, row["label"]

    assert sorted(nf1) == ["AuPbSn 40", "Cell Colony", "Line Graph", "Tree Rings"]
    assert sorted(collapsed) == ["Centipede Drawing (45KB)", "Dot Blot", "TEM Filter"]
    assert sorted(colour) == ["Clown", "Embryos", "Leaf", "Nile Bend"]
    # And PyFiji's split is the probe's, which is the join that makes it evidence rather
    # than self-consistency.
    assert set(collapsed) == {r["label"] for r in jd.sample_rows()
                              if r["ij.grayjpeg"] == "yes"}


def test_the_four_nf1_rows_never_reach_the_collapse_because_they_arrive_indexed():
    """The other half of §7.1, and why the guard is `getType()==COLOR_RGB`.

    `sun.awt.image.JPEGImageDecoder` hands AWT an `IndexColorModel` for a one-component
    JPEG, so `LookUpTable.getMapSize()` is 256, `ImagePlus` calls it GRAY8, and
    `convertGrayJpegTo8Bits`'s guard cannot pass. Asserted from the SOF marker rather than
    from the label, so the discriminator is the file's own component count.
    """
    nf1 = {r["label"] for r in jd.sample_rows() if "Nf1" in r["sof"]}
    assert nf1 == {"AuPbSn 40", "Cell Colony", "Line Graph", "Tree Rings"}
    for row in jd.sample_rows():
        if row["label"] in nf1:
            assert row["ij.grayjpeg"] == "no"
            assert row["ij.type"] == "0"           # GRAY8, before any postlude
            assert row["ij.ip"] == "ByteProcessor"


def test_a_row_ending_on_the_grey_ramp_has_no_img_lut_key_at_all():
    """Criterion 5's second half, and it is the reference that says so, not a rule here.

    The effect reference's after-side is the union of the fields *either* specimen moved,
    and both preconditions leave a grey-ramp image in front — so a row whose palette is
    also the ramp moves nothing and the key is absent. **Nine** of the sixteen are that
    shape, in three different ways — see the assertion below.
    An assertion that the key is *missing* is the only one that can fail if PyFiji ever
    hands back `none` (no colour model) where ij1 hands back the synthesised ramp.
    """
    ramp = [label for label in SIXTEEN
            if "img.lut" not in dict(cs.cell_keys(ROWS[label]["after_a"]))]
    assert len(ramp) == 9
    for label in ramp:
        row = next(r for r in jd.sample_rows() if r["label"] == label)
        assert row["ij.lut"] == "256:f3a25aa9", (label, row["ij.lut"])
    # The nine are **three** different ways of arriving at one digest, which is why the
    # count alone would be a weak assertion: four `Nf1` JPEGs carry a real 256-entry ramp
    # the JDK's decoder built, two GIFs carry a real one Pillow drops (mode `L`), and
    # three collapsed `Nf3` JPEGs carry *none* and synthesise it. The third group is the
    # one where the probe's `ij.lut` and `ijio.lut` disagree — `direct` on the ImageIO
    # side, because that route never runs the collapse.
    collapsed = [r["label"] for r in jd.sample_rows()
                 if r["label"] in ramp and r["ijio.lut"] == "direct"]
    assert collapsed == ["Dot Blot", "TEM Filter", "Centipede Drawing (45KB)"]


# ---------------------------------------------------------------------------
# 4. The one row on the other route
# ---------------------------------------------------------------------------

def test_the_png_row_is_the_only_one_that_takes_the_imageio_route():
    """`getFileType`'s `case PNG` (`Opener.java:359-360`) against the `.gif` special case.

    Fifteen rows reach `Toolkit.createImage` and one reaches `ImageIO.read`. That is not a
    format property — a `.gif` opened through `File ▸ Open...` takes `GIF_Reader` instead
    (`:355-356`), and it is the cached-sample branch that avoids it.
    """
    by_route = {}
    for row in jd.sample_rows():
        by_route.setdefault(row["ij.route"], []).append(row["label"])
    assert by_route["imageio"] == ["Centipede Mivart (43KB)"]
    assert len(by_route["toolkit"]) == 15


def test_gif_reader_is_not_transcribed_and_the_citation_says_why():
    """Criterion 7. `Opener.java:536-537`, with ij1's own comment as the reason.

    Checked as a citation in the code rather than as an absence, because "no file named
    gif_reader.py" would also pass if the four rows were decoded by transcribing it into
    `awt_image` under another name.
    """
    assert not list(pathlib.Path("src/pyfiji/ij1").glob("gif_reader.py"))
    text = pathlib.Path(opener.__file__).read_text(encoding="utf-8")
    assert "536-537" in text
    assert "inverting LUTs" in text


# ---------------------------------------------------------------------------
# 5. The accelerator the third row brings with it
# ---------------------------------------------------------------------------

def test_ctrl_shift_b_reaches_blobs():
    """Criterion 8. `open04="Blobs[B]"` in `IJ_Props.txt`, so `Blobs` carries a shortcut.

    The third accelerator in PyFiji's menu bar to reach a running command rather than a
    refusal. Asserted through the same rows `menus` parses and the same `row_command` the
    menu bar and `url_opener` both go through, so the key and the label cannot drift apart.

    **`^^B` and not `^B` — an uppercase letter means Ctrl+*Shift*+B.** That is
    `Menus.convertShortcutToCode`'s `SHIFT_ENCODED` arm (`:542-545`), and it is the reason
    the bracket is a parse rather than a lookup: `"Blobs[B]"` in `IJ_Props.txt` is a
    capital B, so the accelerator is not the one a reading of the letter alone would give.
    """
    from pyfiji.ij1 import menus

    rows = [i for i in menus.find_menu(url_opener.SUBMENU).items
            if i.label == "Blobs"]
    # A key code and a shift flag, which is `MenuShortcut(66, true)` — the label carries
    # no accelerator of its own since #68, so `^^B` is the *rendering* and 66-plus-shift is
    # the state. `Menus.getShortcuts()` keys the shifted form as code+200.
    assert [(i.label, i.shortcut, i.shift) for i in rows] == [("Blobs", 66, True)]
    assert menus.shortcuts()[66 + 200] == "Blobs"
    assert "Blobs" in executer.OPEN_SAMPLES_BUILT
    # And it is the only accelerator in this submenu, so "the third in the menu bar" is a
    # claim about the whole bar rather than about this submenu's rows.
    accelerated = [i.label for i in menus.find_menu(url_opener.SUBMENU).items
                   if i.shortcut]
    assert accelerated == ["Blobs"]


# ---------------------------------------------------------------------------
# 6. The two conjuncts no measured row can discriminate
# ---------------------------------------------------------------------------
#
# `CONTEXT.md`'s sixteenth caution, found here by mutation: two rules survived being
# broken because every specimen satisfies them for a second reason.
#
# * `convertGrayJpegTo8Bits`'s `getBitDepth()==24` is redundant **at PyFiji's one call
#   site**, because `open_jpeg_or_gif` only calls it when the type is already `COLOR_RGB`.
#   It is not redundant in ij1: the method is `public static` and `URLOpener.java:37-38` is
#   a second caller, on an image that may be anything.
# * `ColorProcessor.isGrayscale` compares `r==g` **and** `r==b`, and all three collapsed
#   rows have all three equal — so dropping either comparison passes on every real file.
#
# Both are asserted directly rather than through a row, which is the caution's own remedy:
# where the fixture cannot discriminate, add the case that can.

def test_the_collapse_declines_an_image_that_is_not_24_bit():
    """`Opener.java:784`'s `getBitDepth()==24`, on the one input that can fail it.

    Redundant at PyFiji's call site and live in ij1, so a mutation that deleted it changed
    nothing any row could see. Driven here with an 8-bit image, which is what
    `URLOpener.java:37-38` would hand it for a zipped-TIFF row.
    """
    from pyfiji.ij1.image_plus import GRAY8, ImagePlus

    grey = ImagePlus.from_array("grey", np.zeros((4, 4), np.uint8))
    opener.convert_gray_jpeg_to_8_bits(grey)          # must be a no-op, not a conversion
    assert grey.image_type == GRAY8
    assert grey.bit_depth() == 8
    # And the same call on a 24-bit grey image *does* convert, so the guard is what
    # declined rather than the arithmetic being absent.
    packed = np.full((4, 4), 0xFF3C3C3C, np.uint32)
    rgb = ImagePlus.from_array("rgb", packed)
    opener.convert_gray_jpeg_to_8_bits(rgb)
    assert rgb.image_type == GRAY8
    assert rgb.plane().tolist() == [[0x3C] * 4] * 4


def test_is_grayscale_needs_all_three_channels_and_not_two():
    """`ColorProcessor.java:1391-1401`'s `if (r!=g || r!=b) return false`, both disjuncts.

    Every collapsed row has `r == g == b`, so `r == g` alone and `r == b` alone both pass on
    all of them — the mutation that found this gap deleted one comparison and no row noticed.
    Three synthetic pixels separate them: equal, `r == g` only, and `r == b` only.
    """
    from pyfiji.ij1 import color_processor

    assert color_processor.is_grayscale(np.full((2, 2), 0xFF404040, np.uint32))
    assert not color_processor.is_grayscale(np.full((2, 2), 0xFF404041, np.uint32))  # b off
    assert not color_processor.is_grayscale(np.full((2, 2), 0xFF404140, np.uint32))  # g off
    # A single differing pixel anywhere declines the whole image — a full scan, no sampling.
    mostly = np.full((8, 8), 0xFF202020, np.uint32)
    assert color_processor.is_grayscale(mostly)
    mostly[7, 7] = 0xFF202021
    assert not color_processor.is_grayscale(mostly)


def _jpeg(*segments, scan=b""):
    """A JPEG header from `(marker, payload)` pairs, then `SOS` and some scan bytes.

    Enough of a file for the two header readers and not a decodable image, which is the
    point: `_refuse_exif_rotation` and `_sof_components` read the header and never the scan,
    so a specimen that exercises them must not need a decoder.
    """
    out = b"\xff\xd8"
    for marker, payload in segments:
        out += bytes((0xFF, marker)) + struct.pack(">H", len(payload) + 2) + payload
    return out + b"\xff\xda" + struct.pack(">H", 8) + b"\x01\x01\x00\x00\x00" + scan


JFIF = (0xE0, b"JFIF\x00\x01\x02\x00\x00\x01\x00\x01\x00\x00")
SOF3 = (0xC0, struct.pack(">BHHB", 8, 4, 4, 3) + b"\x01\x11\x00\x02\x11\x01\x03\x11\x01")
EXIF = (0xE1, b"Exif\x00\x00" + b"MM\x00*\x00\x00\x00\x08" + b"\x00\x00")


def test_an_exif_segment_is_found_wherever_it_sits_and_not_only_at_offset_six():
    """The refusal `openJpegOrGif` needs, and the bug code review found in its first form.

    `_refuse_exif_rotation` tested `raw[6:10] == b"Exif"`, which is true only when `APP1` is
    the **first** segment. Every one of the eleven measured JPEGs is `APP0`/JFIF-first, so
    that guard was inert for the wrong reason — a JFIF-then-Exif file carrying an
    `Orientation` tag would have opened **un-rotated**, which is the one outcome the guard
    exists to prevent. Both orders are asserted here; only the second passed before.
    """
    with pytest.raises(NotTranscribed, match="Exif"):
        opener._refuse_exif_rotation(_jpeg(EXIF, SOF3))          # APP1 first, as before
    with pytest.raises(NotTranscribed, match="Exif"):
        opener._refuse_exif_rotation(_jpeg(JFIF, EXIF, SOF3))    # JFIF first, as real files are
    # And a file with no Exif at all passes, so the refusal is not simply always on.
    opener._refuse_exif_rotation(_jpeg(JFIF, SOF3))


def test_the_segment_walk_stops_at_sos_so_scan_bytes_cannot_fake_a_marker():
    """`jpeg_segments` returns at `SOS` (`0xDA`), and this is why it has to.

    Entropy-coded scan data is full of `0xFF` bytes, and a JPEG stuffs a `0x00` after each
    real one — but `FF E1` can still appear inside a restart interval or a `0xFF`-prefixed
    byte pair that the stuffing rules permit in a stream this reader never parses. A walk
    that ran on past `SOS` would find *"Exif"* in the compressed data of an ordinary
    photograph and refuse a file Fiji opens, which is a worse failure than the one the
    refusal prevents.
    """
    faked = _jpeg(JFIF, SOF3, scan=b"\xff\xe1\x00\x08Exif\x00\x00" * 4)
    opener._refuse_exif_rotation(faked)                 # must NOT raise
    # The header is still read correctly, so the stop is not simply refusing to look.
    assert awt_image._sof_components(faked) == 3
    assert [m for m, _p in awt_image.jpeg_segments(faked)] == [0xE0, 0xC0]
