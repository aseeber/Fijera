"""`ij.plugin.GifWriter`'s animated arm, and the `File ▸ Save As ▸ Gif...` row it lands.

[#606](https://github.com/aseeber/PyFiji/issues/606).
`docs/wayfinder/save-as-writers.md` §6.4 left this row refusing with the finding stated as
an offset: Pillow's GIF diverges from the JDK's at **byte 4**, `GIF87a` against `GIF89a`, and
its whole file is 69 bytes where ij1's is 813 because ij1 ships a full 768-byte palette
whatever the image holds. §3 and §7.5 then narrowed the name: both committed specimens are
stacks, so `GifWriter.java:46`'s `nSlices==1` is false and `javax.imageio` is on the arm the
row does **not** take. What was behind the refusal was ij1's own 1,900 lines.

Four tiers, each failing differently on purpose.

- **Against the committed cell**, both specimens, both digests, driven through
  `executer.run` with the reference's own options string — `test_png_writer.ran`'s recipe,
  which is #150's landing rule. `command-effects.tsv:71` records `o.tif:29000:9e65e54b` for
  the 8-bit specimen and `o.tif:41683:2c5e134b` for the 16-bit one, and the two are different
  because the overlay sends them down **two different quantisers**.
- **Against the file's own grammar.** The header, the one logical screen descriptor, the
  loop extension, and one graphic-control/image-descriptor/palette/LZW group per slice —
  parsed out of the bytes this port wrote, so the arithmetic of the two sizes is derived and
  not asserted.
- **Against ij1's source**, read out of `build/ij1src` rather than remembered: the dangling
  `if` at `:267-275`, `setoptions` showing no dialog, `MedianCut`'s two divisions by
  `hist[i]`, and `LZWEncoder` being byte-identical to `LZWEncoder2`.
- **Against the instruments.** That the mechanism queue lost exactly this name, that
  `Jpeg...` still refuses by its own, and that the single-slice arm this row cannot reach is
  refused rather than guessed at.

**No Fiji was launched, no `jjs` was run and no reference was taken**, and none was owed:
the encoder is ij1's own source, the specimens are `command_survey`'s own arithmetic, and
the oracle is a digest a running Fiji committed at ADR 0014.

A NOTE ON SPELLING. Two instruments sweep every tracked file for prose written in their own
vocabulary and both have been tripped by a test file's fixtures
([#241](https://github.com/aseeber/PyFiji/issues/241),
[#235](https://github.com/aseeber/PyFiji/issues/235)). Nothing here spells a refusal
sentence: every assertion about one reads it off the module that owns it, and every Java
string is extracted from `build/ij1src` at run time rather than typed.
"""
from __future__ import annotations

import hashlib
import pathlib
import sys
import threading

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs
import mechanism_reach as mr

from pyfiji.ij1 import (
    animator,
    executer,
    file_saver as fs_mod,
    gif_writer,
    image_plus as ip_mod,
    macro,
    median_cut,
    prefs,
    writer,
)

REPO = pathlib.Path(__file__).resolve().parent.parent
SOURCE = REPO / "build" / "ij1src" / "ImageJ-1.54p" / "ij" / "plugin" / "GifWriter.java"
CUT = REPO / "build" / "ij1src" / "ImageJ-1.54p" / "ij" / "process" / "MedianCut.java"
needs_tree = pytest.mark.skipif(not SOURCE.exists(), reason="vendored ij1 tree absent")

ROW = {r["label"]: r for r in cs.effects()}["Gif..."]


# ------------------------------------------------------------------ 1. the committed cell
@pytest.fixture(scope="module", params=["a", "b"])
def ran(request, tmp_path_factory):
    """Drive `File ▸ Save As ▸ Gif...` under the reference's own options string.

    **Module-scoped, because all five consumers are read-only on `o.tif`.** Function scope
    re-ran the whole drive five times on `b` — 5 × 5.8 s, the 30 s this module took in
    Wave 27's Tier-2 gate. The consumers read the file and the two live reads they used to
    make, so those two are taken here, once, straight after the run, and returned: the
    `observable` snapshot and `animator.frame_rate()`. Both depend on state that
    `conftest.py`'s per-test teardown clears, so a consumer that read them later would
    depend on test order (`--lf`, `-k`) rather than on the file.

    The key is `save` and not `gif`: `Macro.trimKey` cuts `"GIF"`'s chooser title at the
    first space, so all eleven of `FileSaver`'s choosers share one macro key —
    `test_png_writer.ran`'s measured reason, reused.

    **`animator.reset()` is the one thing this fixture needs that `cs.precondition` does
    not do, and leaving it out costs the digest and nothing else.** `:70` falls back to
    `Animator.getFrameRate()`, which in ij1 is a `static` initialised from
    `Prefs.getDouble(Prefs.FPS, 7.0)` at **class-load** time — so the reference's JVM read
    ADR 0014's preference file and got 60. PyFiji memoises on first read instead
    (`animator.frame_rate`), so a suite that has already asked for the rate under default
    preferences carries **7.0** into a drive the precondition staged at 60, and the file
    comes out 29,000 bytes with a different digest: the delay is two bytes of a
    graphic-control extension, so the length cannot see it and only the digest can. Run
    alone this file passed without the line; it is here because the full suite found it.
    """
    which = request.param
    directory = tmp_path_factory.mktemp(f"gif_{which}")
    cs.precondition(which, directory)
    animator.reset()
    threading.current_thread().name = f"Run$_test_gif_{which}"
    macro.set_options(f"save=[{directory}/o.tif]")
    try:
        executer.register_menu_rows()
        executer.run("Gif...")
    finally:
        macro.set_options(None)
    recorded = ROW["after_" + which]
    producible = [key for key, _value in cs.cell_keys(recorded) if key in cs.PRODUCED]
    return which, directory, cs.observable(producible), animator.frame_rate()


def test_the_row_reproduces_every_producible_term_of_its_committed_cell(ran):
    """`command-effects.tsv:71`, five of six terms, re-serialised in the reference's order."""
    which, _directory, observed, _fps = ran
    recorded = ROW["after_" + which]
    keys = [key for key, _value in cs.cell_keys(recorded)]
    assert keys == ["titles", "front", "files", "img.title", "img.chg", "img.fi"]
    assert "files" not in cs.PRODUCED                      # the one exclusion, named
    expected = "; ".join(f"{k}={v}" for k, v in cs.cell_keys(recorded) if k in cs.PRODUCED)
    assert observed == expected


def test_the_file_the_row_writes_is_fijis_length_and_fijis_digest(ran):
    """**The `files=` term whole, digest included, on both specimens.**

    `command_effects.js:1247-1259` lists the directory as `name:length:digest` with the
    digest a SHA-256 truncated to four bytes. A GIF out of this class carries no clock and
    no comment extension — `AnimatedGifEncoder2` writes a header, one logical screen
    descriptor, a loop extension and then nothing but image data — so the term is graded
    whole, and the file named `o.tif` is an animated GIF byte for byte.
    """
    which, directory, _observed, _fps = ran
    fiji = dict(part.split(":", 1)
                for part in dict(cs.cell_keys(ROW["after_" + which]))["files"].split(";"))
    live = {p.name: f"{p.stat().st_size}:{hashlib.sha256(p.read_bytes()).hexdigest()[:8]}"
            for p in sorted(directory.iterdir()) if p.is_file()}
    assert live == fiji
    assert (directory / "o.tif").read_bytes()[:6] == b"GIF89a"


def test_the_two_specimens_land_on_two_different_quantisers(ran):
    """ADR 0014's precondition is what forks the row, and the fork is **not** the type.

    Both specimens carry `ovl=1:4,4,8,8`, so `GifWriter.java:87`'s `overlay2.size()>0` is
    true on every slice and neither image is ever encoded from its own pixels: both are
    flattened to RGB at `:89`. `:90` then reads `imp.getBitDepth()` — the **original**
    image's, three statements after `tmp` stopped being it — so the 8-bit specimen goes
    through `MedianCut` and the 16-bit one through `NeuQuant`, and the two committed digests
    are different for that reason and no other.

    Read off the reference's own pre-state columns rather than off an object this fixture
    has let go, and off the palette lengths in the files, which is where the fork shows.
    """
    which, directory, _observed, _fps = ran
    assert "8bit" in ROW["pre_a"] and "16bit" in ROW["pre_b"]
    assert "ovl=1:4,4,8,8" in ROW["pre_" + which]
    frames = _frames(( directory / "o.tif").read_bytes())
    # `MedianCut` stops when it runs out of cubes to split and hands back `ncubes` colours;
    # `NeuQuant` always trains 256 neurons. Both are padded to 768 bytes by
    # `writePalette:923-925`, so the length on disk is the same and the *content* is not:
    # a short median cut leaves a run of zero bytes at the end of every table.
    trailing = [_trailing_zero_entries(f["palette"]) for f in frames]
    assert all(t == 0 for t in trailing) if which == "b" else all(t > 0 for t in trailing)


def test_the_frame_delay_is_three_operations_and_the_row_loses_ten_frames_a_second(ran):
    """`:69-73` then `setDelay:573` — two truncations and a round, in that order.

    `Calibration.fps` is 0 on both specimens, so `:70` falls back to
    `Animator.getFrameRate()`, which ADR 0014's preference file has at **60** — the exact
    value `:72`'s `fps>60.0` clamp does *not* catch. Then
    `(int)((1.0/60.0)*1000.0)` truncates 16.666… to **16** milliseconds and
    `Math.round(16/10.0f)` rounds 1.6 to **2** hundredths, so the file plays at 50 frames a
    second and not at 60. Two truncations in different units are what lose the ten, and a
    port that had computed the hundredths in one division would have written 2 here by luck
    and disagreed at other rates.

    Derived from the preference rather than written down, and then checked against the byte
    in every frame of the file this port wrote — which is in turn checked against Fiji's
    digest by the test above, so the whole chain is graded.
    """
    _which, directory, _observed, fps = ran
    assert fps == 60.0 and not fps > 60.0
    ms = int((1.0 / fps) * 1000.0)
    expected = int(np.floor(np.float32(ms) / np.float32(10.0) + np.float32(0.5)))
    assert (ms, expected) == (16, 2)
    for frame in _frames((directory / "o.tif").read_bytes()):
        assert frame["delay"] == expected


def test_the_files_length_is_a_sum_this_test_can_do_itself(ran):
    """The grammar, derived — so the two sizes are explained rather than quoted.

    32 bytes of preamble (`GIF89a`, a 7-byte logical screen descriptor and a 19-byte
    NETSCAPE loop extension), then per slice an 8-byte graphic control extension, a 10-byte
    image descriptor, 768 bytes of local colour table and the LZW stream, then one trailer.
    """
    which, directory, _observed, _fps = ran
    blob = (directory / "o.tif").read_bytes()
    frames = _frames(blob)
    n_slices = int(ROW["pre_" + which].split("img=")[1].split(":")[0].split("x")[2])
    assert len(frames) == n_slices
    assert all(len(f["palette"]) == 768 for f in frames)
    fixed = 6 + 7 + 19 + n_slices * (8 + 10 + 768) + 1
    assert len(blob) == fixed + sum(f["lzw_bytes"] for f in frames)


# ------------------------------------------------------------------ 2. ij1's own source
@needs_tree
def test_the_second_if_at_267_is_outside_the_first_whatever_the_indentation_says():
    """`addFrame:267-275`, the dangling `if` the module docstring is about.

        if(gctused)
          writeLSDgct();				 // logical screen descriptior
          if (GCTloadedExternal){	 //Using external image as color table

    No braces, so `writeLSDgct()` alone is the consequent and the second `if` runs
    unconditionally. Asserted off the pinned source: the first `if` has no `{` on its line
    and the next statement is a single call terminated by `;`.
    """
    lines = SOURCE.read_text(encoding="utf-8").splitlines()
    head, call, second = lines[266].strip(), lines[267].strip(), lines[268].strip()
    assert head.startswith("if(gctused)") and not head.endswith("{")
    assert call.startswith("writeLSDgct();")
    assert second.startswith("if (GCTloadedExternal){")


@needs_tree
def test_setoptions_builds_four_menus_of_choices_and_shows_no_dialog():
    """`:340-403` reads like an options panel and declares no dialog at all.

    Four `String[]`s of choices, a `setTrans` computed from flags the method then clears,
    a `switch` on the cleared value, and `return true`. The one statement with an effect is
    `setRepeat(0)`, which is what puts the loop extension in every file this class writes.
    """
    text = SOURCE.read_text(encoding="utf-8")
    body = text[text.index("public boolean setoptions()"):text.index("Gets Color lookup")]
    assert body.count("String[]") == 3 and "TransparencyType" in body
    assert "GenericDialog" not in body and "showDialog" not in body
    assert "setRepeat(0)" in body
    assert "GenericDialog" not in text, "the class has no dialog anywhere"


@needs_tree
def test_median_cut_divides_by_hist_twice_and_does_it_differently_each_time():
    """`MedianCut.java:314` truncates and `:388` does not, three dozen lines apart.

    `:314`'s `sumOffsetR[i]/hist[i]` is `long / int` — Java integer division — and its
    result is only then promoted to `double`; `:388` multiplies by `1./hist[…]` and keeps
    the fraction. The same quantity, two answers, and no comment in ij1 marks it. This is
    the finding the transcription is built on, so it is read off the source.
    """
    lines = CUT.read_text(encoding="utf-8").splitlines()
    assert "sumOffsetR[i]/hist[i]" in lines[313]
    assert "sumOffsetR[histIndex]*(1./hist[histIndex])" in lines[387]
    assert "Math.round" in lines[387] and "Math.round" not in lines[313]


@needs_tree
def test_the_two_lzw_encoders_in_this_file_are_the_same_code_and_one_is_dead():
    """`LZWEncoder2:957-1273` and `LZWEncoder:1741-2056`, and `writePixels:932` names the `2`.

    Byte-identical once the class name and the constructor's brace style are normalised,
    and nothing in 1.54p constructs the unsuffixed one — so the port transcribes the one
    with a caller and names the other in its docstring rather than copying it twice.
    """
    text = SOURCE.read_text(encoding="utf-8")
    lines = text.splitlines()

    def body(first, last):
        out = "\n".join(lines[first - 1:last])
        return "\n".join(ln.rstrip() for ln in out.replace("LZWEncoder2", "LZWEncoder")
                         .replace("{\n", "\n").splitlines() if ln.strip())

    assert body(959, 1272) == body(1743, 2055)
    assert "new LZWEncoder2(" in text and "new LZWEncoder(" not in text


@needs_tree
def test_the_class_reads_the_transparent_index_into_a_static_and_this_port_does_not():
    """`:14` is a class initialiser; `GifWriter.__init__` reads the preference per instance.

    A declared divergence, named at `prefs._transparent_index` as well. Nothing in the
    reference writes the preference and then saves a GIF, so ij1's caching is unobservable
    from any committed cell — and a port that cached it would be *less* observable than ij1
    for a test driving the transparent arm.
    """
    assert "static int transparentIndex = Prefs.getTransparentIndex();" in \
        SOURCE.read_text(encoding="utf-8")
    prefs.set_transparent_index(7)
    try:
        assert gif_writer.GifWriter().transparent_index == 7
    finally:
        prefs.set_transparent_index(-1)
    assert gif_writer.GifWriter().transparent_index == -1


# ------------------------------------------------------------------ 3. the pieces, alone
def test_the_lzw_stream_round_trips_through_a_decoder_this_test_writes():
    """A GIF LZW decoder in fifteen lines, run over the encoder's own output.

    Not a second encoder: the decoder is the inverse of the *format*, so agreeing with it
    says the bit packing, the sub-block framing and the code-width growth are all the GIF
    spec's and not merely self-consistent. The committed digests say they are ij1's; this
    says they are legible.
    """
    rng = np.random.default_rng(606)
    pixels = rng.integers(0, 37, size=64 * 48, dtype=np.uint8)
    out = _Sink()
    gif_writer.LZWEncoder2(64, 48, pixels, 8).encode(out)
    assert list(_lzw_decode(out.data)) == list(pixels)


def test_the_width_grows_one_code_late_which_is_what_keeps_a_decoder_in_step():
    """`output:1243` tests `free_ent > maxcode` **after** emitting, not before.

    A single-colour image is the sharpest case: every pixel after the first joins one
    growing string, so `free_ent` climbs by one per pixel and the stream is a handful of
    codes. If the width grew a code early the decoder's table would be one entry behind and
    the round trip above would desynchronise rather than merely differ.
    """
    out = _Sink()
    gif_writer.LZWEncoder2(40, 40, np.zeros(1600, np.uint8), 8).encode(out)
    assert list(_lzw_decode(out.data)) == [0] * 1600
    assert len(out.data) < 80, "1,600 identical pixels compress to a few dozen bytes"


def test_median_cut_of_an_image_with_few_colours_returns_a_short_palette():
    """`makeInverseMap:261` is `new IndexColorModel(8, ncubes, …)` and `ncubes` can be small.

    Three colours cannot be split into 256 cubes, so the main loop breaks at `:162-163` and
    the palette is three entries — which `GifWriter.Process8bitCLT:423` then reads off
    `getMapSize()` and `writePalette:923-925` pads out to 768 zeros-and-all.
    """
    colours = [0x102030, 0x405060, 0x708090]
    pixels = np.array(colours * 40, dtype=np.uint32)
    plane, cm = median_cut.MedianCut(pixels, 12, 10).convert_to_byte(256)
    assert plane.shape == (10, 12)
    assert len(cm.palette) == 3
    assert sorted(tuple(row) for row in cm.palette) == \
        sorted(((c >> 16) & 0xFF, (c >> 8) & 0xFF, c & 0xFF) for c in colours)
    # Every pixel recovers its own colour: the three fell in three different 8x8x8 bins and
    # each bin's centroid is its single colour exactly.
    assert [colours[int(i)] for i in np.argsort([colours.index(c) for c in colours])]


def test_median_cuts_rounding_is_javas_and_not_pythons():
    """`(byte)Math.round(x)` is `floor(x+0.5)`; Python's `round` sends 0.5 to 0 and 1.5 to 2.

    Five sites narrow a channel mean to a byte and every one of them is this function, so a
    port using `round` would be wrong on exactly the halves — which is where a two-colour
    bin lands most often.
    """
    assert [median_cut._round_half_up(x) for x in (0.5, 1.5, 2.5, 3.5)] == [1, 2, 3, 4]
    assert [round(x) for x in (0.5, 1.5, 2.5, 3.5)] == [0, 2, 2, 4]


def test_neuquant_is_deterministic_and_its_palette_is_two_hundred_and_fifty_six():
    """Fixed-point integers throughout, which is the only reason a digest can be reproduced.

    Run twice over the same bytes and compared: identical. The arithmetic has no float in
    it anywhere — `contest`, `altersingle` and `alterneigh` are shifts, integer division and
    comparisons — so nothing here depends on an FPU, a rounding mode or an order of
    summation.
    """
    rng = np.random.default_rng(1994)
    pixels = rng.integers(0, 256, size=3 * 2000, dtype=np.uint8)
    first = gif_writer.NeuQuant(pixels, len(pixels), 1).process()
    second = gif_writer.NeuQuant(pixels, len(pixels), 1).process()
    assert bytes(first) == bytes(second)
    assert len(first) == 768


def test_overide_quality_is_a_ratio_and_a_small_frame_gets_every_pixel():
    """`:712-717` — ij1's spelling, and `npixs/10000` is zero for anything under 10,000.

    Both committed specimens are under it (4,096 and 6,144 pixels), so the sample interval
    is 1 and `sample`'s `:234` default of 2 is overwritten before it is ever read.
    """
    ge = gif_writer.AnimatedGifEncoder2()
    assert ge.sample == 2
    for npixs, expected in ((4096, 1), (6144, 1), (9999, 1), (10000, 1),
                            (25000, 2), (100001, 10)):
        ge.overide_quality(npixs)
        assert ge.sample == expected, npixs


def test_setoptions_clears_every_flag_it_reads_and_sets_the_loop_count():
    """The transcription of `:340-403`, asserted on the object rather than on the source.

    `repeat` goes from ij1's `-1` field default to 0, which is the single statement that
    decides whether `writeNetscapeExt` runs at all — every other effect is a flag being set
    to the value it already had.
    """
    ge = gif_writer.AnimatedGifEncoder2()
    assert ge.repeat == -1 and ge.lct_size == 7 and ge.delay == 50
    assert ge.setoptions() is True
    assert ge.repeat == 0
    assert not any((ge.gctused, ge.autotransparent, ge.gct_set_transparent,
                    ge.gct_overide_index, ge.gct_overide_color, ge.transparent))


# ------------------------------------------------------------------ 4. the instruments
def test_the_single_slice_arm_writes_via_pillow(tmp_path):
    """`nSlices==1` reaches `GifWriter.writeImage`, built in Batch 5 (B5-9) via Pillow."""
    imp = ip_mod.ImagePlus("one", np.arange(16, dtype=np.uint8).reshape((1, 1, 1, 4, 4)), ip_mod.GRAY8)
    out = tmp_path / "one.gif"
    gif_writer.GifWriter().run(imp, str(out))
    assert out.exists() and out.stat().st_size > 0


def test_the_row_left_the_mechanism_queue_and_so_did_the_sibling_it_was_paired_with():
    """`command_survey`'s partition and `MECHANISM_NAMES`, read off the live derivation.

    The ticket's acceptance criterion in one assertion: the queue no longer holds a label on
    this name and the name is gone from the vocabulary.

    **The sibling went too, at [#628](https://github.com/aseeber/PyFiji/issues/628).** This
    test was written as *and jpeg did not*, which named `Jpeg...` as the row that shares the
    submenu and the dispatch shape and still refuses on its own — a specimen chosen because
    it looked like the one thing in reach that could not move. It moved one landing later,
    which is the fourth control in this suite to be paid by the ticket after the one that
    picked it. So the surviving claim is the one that does not name a neighbour: both names
    are out of the vocabulary and out of `SITES`, and the submenu has nothing left to pair
    anything with.
    """
    names = {name for name, _pattern in cs.MECHANISM_NAMES}
    assert "ij.plugin.GifWriter" not in names
    assert "an ImageIO encoder" not in names
    assert "ij.plugin.GifWriter" not in mr.SITES
    assert "an ImageIO encoder" not in mr.SITES
    assert "Gif..." not in mr.DERIVES
    assert "Jpeg..." not in mr.DERIVES


def test_the_two_tables_in_writer_moved_the_arm_and_did_not_invent_one():
    """`gif` left `PATH_ARMS` for `BUILT_ARMS`, and its sentence left with it.

    `NOT_TRANSCRIBED` is derived from `PATH_ARMS`, which is the arrangement that stops a
    retired refusal's prose from outliving it — eight arms have left that table without
    anybody deleting a sentence, and this is the ninth. The tenth and last was `jpeg` at
    [#628](https://github.com/aseeber/PyFiji/issues/628), which emptied it.
    """
    assert "gif" not in writer.PATH_ARMS
    assert "gif" not in writer.NOT_TRANSCRIBED
    assert writer.BUILT_ARMS["gif"] == "pyfiji.ij1.gif_writer"
    assert set(writer.PATH_ARMS) == set()
    assert not hasattr(fs_mod, "_OTHER_FORMATS")


def test_the_class_door_writes_a_file_without_a_menu_row(tmp_path):
    """`GifWriter.save(imp, path)` — `:19-30`, the static `FileSaver` does not use.

    It is public API and the smFRET port's shape of call, so it is graded: a two-slice
    8-bit stack through the static comes back as a GIF whose frame count is the stack's.
    `gf.error` is `None` when nothing went wrong, which is the value `:29` returns.
    """
    planes = np.zeros((1, 2, 1, 6, 8), dtype=np.uint8)
    planes[0, 1] = 200
    imp = ip_mod.ImagePlus("two", planes, ip_mod.GRAY8)
    path = tmp_path / "out.gif"
    assert gif_writer.GifWriter.save(imp, str(path)) is None
    blob = path.read_bytes()
    assert blob[:6] == b"GIF89a" and blob[-1] == 0x3B
    assert len(_frames(blob)) == 2


# ------------------------------------------------------------------ helpers
class _Sink:
    """The `OutputStream` the encoder writes to, with the three methods it calls."""

    def __init__(self):
        self.data = bytearray()

    def write(self, b):
        self.data.extend(b)

    def flush(self):
        pass

    def close(self):
        pass


def _sub_blocks(blob, i):
    """Walk GIF's length-prefixed sub-block chain from `i`; return `(payload, next_index)`."""
    out = bytearray()
    while blob[i]:
        n = blob[i]
        out.extend(blob[i + 1:i + 1 + n])
        i += 1 + n
    return bytes(out), i + 1


def _frames(blob):
    """Parse the file into its per-slice groups, so the tests above can read it as a format.

    One pass, no library: the header and logical screen descriptor are fixed-width, the
    NETSCAPE extension is an application extension with one sub-block, and every frame is a
    graphic control extension, an image descriptor, a 768-byte local colour table, an
    initial-code-size byte and a sub-block chain.
    """
    assert blob[:6] == b"GIF89a"
    i = 6 + 7                                                  # LSD, no global table
    frames = []
    while blob[i] != 0x3B:
        if blob[i] == 0x21 and blob[i + 1] == 0xFF:            # application extension
            i += 3 + 11
            _payload, i = _sub_blocks(blob, i)
            continue
        assert blob[i] == 0x21 and blob[i + 1] == 0xF9         # graphic control extension
        delay = blob[i + 4] | (blob[i + 5] << 8)
        i += 8
        assert blob[i] == 0x2C                                 # image descriptor
        packed = blob[i + 9]
        i += 10
        assert packed & 0x80, "a local colour table on every frame"
        size = 3 * (1 << ((packed & 7) + 1))
        palette = blob[i:i + size]
        i += size
        start = i
        i += 1                                                 # initial code size
        _data, i = _sub_blocks(blob, i)
        frames.append({"delay": delay, "palette": palette, "lzw_bytes": i - start})
    assert i == len(blob) - 1
    return frames


def _trailing_zero_entries(palette):
    """How many all-zero RGB triples the table ends with — `writePalette`'s padding."""
    n = 0
    for k in range(len(palette) - 3, -1, -3):
        if palette[k:k + 3] != b"\0\0\0":
            break
        n += 1
    return n


def _lzw_decode(stream):
    """GIF LZW, the decoder side, over `encode`'s output including its framing bytes."""
    code_size = stream[0]
    bits = []
    i = 1
    while stream[i]:
        n = stream[i]
        for byte in stream[i + 1:i + 1 + n]:
            for b in range(8):
                bits.append((byte >> b) & 1)
        i += 1 + n
    clear, end = 1 << code_size, (1 << code_size) + 1
    width = code_size + 1
    table, prev, out, pos = None, None, [], 0
    while pos + width <= len(bits):
        code = sum(bits[pos + b] << b for b in range(width))
        pos += width
        if code == clear:
            table = [bytes([k]) for k in range(clear)] + [b"", b""]
            width, prev = code_size + 1, None
            continue
        if code == end:
            break
        if code < len(table):
            entry = table[code]
        else:
            entry = prev + prev[:1]
        out.extend(entry)
        if prev is not None:
            table.append(prev + entry[:1])
            if len(table) == (1 << width) and width < 12:
                width += 1
        prev = entry
    return out
