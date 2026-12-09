"""ADR 0015's tripwire: the three-part claim, asserted with no Fiji and no JVM.

[#53](https://github.com/aseeber/PyFiji/issues/53) measured that Pillow reproduces the
JDK's own JPEG, GIF and PNG output bit for bit, and
[#58](https://github.com/aseeber/PyFiji/issues/58) decided what makes that a *standing*
claim rather than one day's finding. This file is the standing part. Before it existed
the claim had no assertion anywhere: `tools/jdk_decoders.py --digests` was a mode
somebody ran by hand, no test file mentioned it, and a Pillow upgrade that moved a pixel
would have been noticed by nobody.

**Why a whole file rather than rows in `test_readers.py`.** Every other reader here is
evidenced by transcription-plus-digest, and that convention does not reach these sixteen
rows: ij1 has no arithmetic for them, so there is nothing to transcribe and the digest is
carrying the entire claim. ADR 0015 states what replaces it, and the three parts sit in
sections 1-3 below — the specimens, the rows, the version. Keeping them together is what
makes the *shape* of this evidence visible to the next reader; scattered among
transcription tests they would read as ordinary digest assertions.

**Six sections since [#57](https://github.com/aseeber/PyFiji/issues/57)**, which added the
last one and is the reason the first five are not enough on their own: sections 1-5 compare
Pillow's decode against ij1's stored *array*, and a row's cell holds twenty other keys that
the route, the white composite and the palette decide. Section 6 drives the same nine
specimens through PyFiji's own reader — `ij1/awt_image.py` plus
`ImagePlus.from_awt_image` — which is a separate program over one fixture rather than the
same code checked twice.

What each section is for:

1. **The nine representation specimens** — the traps. Committed under
   `docs/wayfinder/jdk-specimens/` (606.2 KiB), because they exist in no other form: no
   URL serves them, no `command-effects.tsv` row records them, and regenerating them
   needs Fiji's bundled JRE. Uncommitted they were assertable on exactly one machine.
2. **The completeness guard** — every representation row in the stress table has its
   specimen committed. Without it, adding a tenth trap to the table and forgetting the
   bytes would *silently* stop asserting it, which is the `--digests` bug ADR 0015 fixes
   restated one level up.
3. **The sixteen menu rows** — the fidelity claim itself, against the digests a running
   Fiji recorded. Bytes come through `cached_sample`'s fetch, which fails by name and
   never skips.
4. **The named library version** — recorded, not asserted. ADR 0015's reasoning: the
   digest comparison already fails on the thing that matters (a moved pixel), so
   asserting the version string as well would only add failures on upgrades that moved
   nothing.
5. **The one documented divergence** — 4:4:0 chroma upsampling, pinned from the
   committed table rather than from bytes, so its *extent* cannot grow unnoticed while
   [#59](https://github.com/aseeber/PyFiji/issues/59) decides what to do about it.
6. **The representation, through PyFiji's seam** (#57) — processor, palette and pixels per
   specimen, the PNG-versus-GIF transparency asymmetry against its opaque controls, and the
   three shapes `awt_image` refuses by name because no specimen measures them.
"""
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))

import jdk_decoders as jd

# **No `importorskip` here, deliberately.** `conftest.py` guards PySide6 that way because
# without Qt the suite cannot run at all; Pillow is different — it is exactly the library
# under test, so a skip would be a green tick over the measurement ADR 0015 exists to keep
# making, and an ImportError here is the correct failure.
#
# **It needs no extra at all since #57**, which made Pillow a baseline dependency: this
# comment said *"still not a baseline dependency: nothing in `src/` imports it, so ADR
# 0012's 15.1 MB arithmetic is untouched"*, and `ij1/awt_image.py` imports it now. The
# arithmetic is not untouched either — it was re-weighed against a measured 0.83 MiB
# alternative, and ADR 0012's Consequences carry the result.
from PIL import Image

# -- 1. the nine representation specimens ---------------------------------------
# Committed, so this section needs nothing: no network, no JVM, no Fiji, no
# `build/`. It is the only part of #53's evidence that was previously unreachable
# without Fiji's bundled JRE, and the reason is that these files were *generated* by
# the probe rather than fetched — §2.2, §6 and §8 of
# `docs/wayfinder/jdk-image-decoders.md` each rest on one of them.

#: **The nine, by their labels — not by `jd.is_committed`, and #59 is why.**
#:
#: Through #58 the two notions were the same set: the nine representation traps were the only
#: committed specimens, so `is_committed` named them by accident of there being nothing else.
#: #59 commits three of the 160 synthetic JPEGs (section 7), and `is_committed` is a *path*
#: test — so it silently grew to twelve, enrolling three 4:4:0 files in a parametrised test
#: whose target column and whose whole argument are about representation.
#:
#: The label rule is the one `test_every_representation_row_in_the_table_has_its_specimen_committed`
#: already used, which is what made the divergence visible: two tests disagreeing about what
#: a "trap" is. Two notions that coincide are one notion until something separates them, and
#: the separation belongs in the name rather than in a reader's head.
TRAPS = [r for r in jd.stress_rows() if not r["label"].startswith(("j-", "s-"))]


def test_the_trap_specimens_are_the_nine_the_findings_doc_names():
    """A count, because a parametrised suite over an empty list passes.

    The nastiest failure this file can have is collecting zero specimens and reporting
    green — `test_cache_samples.py`'s rule, and the exact bug in `--digests` that ADR
    0015 fixes. So the number is asserted before the specimens are.
    """
    assert [r["label"] for r in TRAPS] == [
        "p-gry8", "p-rgb8", "p-argb", "p-gry16", "p-bilevel",
        "i-opaque-png", "i-opaque-gif", "i-trans-png", "i-trans-gif",
    ]


@pytest.mark.parametrize("row", TRAPS, ids=lambda r: r["label"])
def test_pillow_reproduces_the_jdk_array_for_each_representation_trap(row):
    """Pillow's decode == the array ij1 stored, through the route ij1's dispatch picks.

    Not "the pixels look the same": `jd.compare_row` digests the array the way
    `command_effects.js` digests `img.px`, so this is the same eight hex characters a
    running Fiji produces for a real row.
    """
    path = jd.specimen_path(row, stress=True)
    assert path.exists(), (
        f"{row['label']}'s specimen is missing at {path.relative_to(jd.REPO)} — it is "
        f"committed, so this is a checkout problem rather than a build one")
    got = jd.compare_row(row, path)
    assert got["ok"], (f"{row['label']} ({got['mode']}): Pillow gives {got['got']}, "
                       f"the JDK stored {got['target']}")


def test_the_two_route_asymmetries_are_the_specimens_that_show_them():
    """§2.2's finding, asserted as a property of the table rather than of the pixels.

    The same palette with a transparent entry is a `ByteProcessor` in a GIF and a
    `ColorProcessor` in a PNG — not because the decoders differ, but because ij1 sends a
    PNG through `ImageIO` (whose `openUsingImageIO` composites onto white) and a GIF
    through `Toolkit`. Two of the nine exist only to hold that asymmetry, so if a future
    edit collapsed them to one representation the trap would still be *present* and no
    longer *discriminating* — which is the sixteenth caution's shape.
    """
    by = {r["label"]: r for r in TRAPS}
    assert by["i-trans-gif"]["ij.route"] == "toolkit"
    assert by["i-trans-png"]["ij.route"] == "imageio"
    assert by["i-trans-gif"]["ij.ip"] == "ByteProcessor"
    assert by["i-trans-png"]["ijio.ip"] == "ColorProcessor"
    # And the 16-bit PNG is the one place the two JDK decoders genuinely disagree:
    # `sun.awt.image.PNGImageDecoder` cannot hold 16 bits and truncates.
    assert by["p-gry16"]["ij.ip"] == "ByteProcessor"
    assert by["p-gry16"]["ijio.ip"] == "ShortProcessor"
    assert int(by["p-gry16"]["cmp.smpdiff"]) == 63661


# -- 2. the completeness guard --------------------------------------------------


def test_every_representation_row_in_the_table_has_its_specimen_committed():
    """A row added to the table without its bytes must fail, not skip.

    ADR 0015 commits the representation specimens and leaves the 160 synthetic JPEGs
    regenerable, so "is this row's specimen committed?" is a real distinction rather
    than an accident. This asserts the distinction is the one the ADR drew: every row
    that is *not* one of the synthetic JPEG sweeps carries committed bytes.
    """
    for row in jd.stress_rows():
        synthetic_jpeg = row["label"].startswith(("j-", "s-"))
        if synthetic_jpeg:
            continue
        assert jd.is_committed(row), (
            f"{row['label']} is a representation specimen and its bytes are not "
            f"committed — see ADR 0015 on why these nine are and the JPEGs are not")
        assert jd.specimen_path(row, stress=True).exists()


#: The three synthetic JPEGs #59 commits, and the property each one is carried for. Named
#: here so the sweep test below asserts an exact set rather than a count: a fourth arriving
#: without a reason is the drift ADR 0015 draws this line to prevent.
UPSAMPLING = {
    # 4:4:0 where the two upsamplers disagree — the divergence itself, maxd 83.
    "s-zone-440-q75": "diverges under turbo's fancy upsampler",
    # 4:4:0 with no vertical chroma variation, so both filters agree. The inert control:
    # without it "we fixed 4:4:0" could be a decoder that is wrong in a compensating way.
    "s-primaries-440-q75": "4:4:0 that is exact either way",
    # 4:2:0, where replicating is WRONG. The gate's control: it fails if the flag is
    # applied unconditionally, which is the one way to get 4:4:0 right and lose 40 rows.
    "s-zone-420-q75": "4:2:0 that replication would break",
}


def test_the_synthetic_jpeg_sweep_is_committed_only_where_a_property_needs_it():
    """The other half of the same decision, so neither drifts without the other failing.

    160 specimens at 4.99 MiB would have taken a 7.67 MiB tree to ~12.7 MiB — the
    multiple ADR 0012 refused 63.0 MiB and 15.1 MB for. Their value is a one-time
    measurement of *scale* and it is already recorded in
    `jdk-decoders-stress-python.tsv`; the traps' value is per-run discrimination, which
    is why only they are carried.

    **#59 carries three of the 160, at 56.9 KiB, and that is a narrowing of ADR 0015's rule
    rather than an exception to it.** The rule is *"committed when the bytes hold a property
    no other specimen can show"*, and until #59 that was true of exactly the nine
    representation traps. A 4:4:0 file now holds one too: PyFiji decodes it through a
    different upsampler, and a fix asserted only from
    `jdk-decoders-stress-python.tsv` would be asserting a table this ticket wrote rather
    than a decode. The other 157 stay regenerable, because their property is *scale* and
    scale was measured once.
    """
    jpegs = [r for r in jd.stress_rows() if r["label"].startswith(("j-", "s-"))]
    assert len(jpegs) == 160
    committed = {r["label"] for r in jpegs if jd.is_committed(r)}
    assert committed == set(UPSAMPLING), (
        "the committed synthetic JPEGs are exactly the three section 7 needs; a fourth "
        "means either a new property or bytes carried for no reason")
    assert len(jpegs) - len(committed) == 157


# -- 3. the sixteen menu rows ---------------------------------------------------
# The fidelity claim. `cached_sample` fetches from the URL pinned by SHA-256 in
# `open-samples-digests.tsv` and **fails by name, never skips** — so unlike section 1
# this needs the network once on a cold checkout, which ADR 0012's #51 qualification
# already priced.

ROWS = jd.sample_rows()


def test_the_sixteen_rows_are_the_sixteen():
    assert len(ROWS) == 16
    fmts = sorted(r["fmt"] for r in ROWS)
    assert fmts.count("JPEG") == 11
    assert fmts.count("GIF") == 4
    assert fmts.count("PNG") == 1


@pytest.mark.parametrize("row", ROWS, ids=lambda r: r["label"])
def test_pillow_reproduces_the_running_fijis_pixels_for_each_of_the_sixteen(
        row, cached_sample):
    """The digest a *running Fiji* recorded for this menu row, reproduced from Python.

    `cached_sample` is the same fixture the `File ▸ Open Samples` row tests use, so the
    bytes are the ones ij1's own `Cache Sample Images ` fetched and the digest table
    pinned. What makes this evidence rather than a self-consistent loop is
    `jdk_decoders.py --check`: the probe's columns were joined against
    `command-effects.tsv`, written on a different day by a different program driving the
    real menu row.
    """
    path = cached_sample(row["label"])
    got = jd.compare_row(row, path)
    assert got["ok"], (f"{row['label']} ({got['mode']}): Pillow gives {got['got']}, "
                       f"the running Fiji recorded {got['target']}")


# -- 4. the named library version -----------------------------------------------


def test_the_measured_library_versions_are_recorded_beside_the_numbers():
    """Recorded, not asserted — ADR 0015's decision, and this pins the recording.

    The bit-exactness claim is true of **libjpeg-turbo 3.1.4.1** and says nothing about
    3.2, which is the one way this evidence differs from a transcription: a transcription
    of `ZProjector` stays true across every future version of everything. So the version
    has to travel *with* the digests or the claim loses its scope.

    Asserting that the installed version equals the recorded one was the alternative and
    ADR 0015 declines it: the digest tests above already fail on a moved pixel, so a
    version assertion can only add failures for upgrades that moved nothing — and a red
    suite nobody can act on trains people to bump the number without re-measuring.
    """
    assert jd.env_value("Pillow"), "no Pillow version recorded"
    jpeg = [v for k, v in jd.env_pairs() if k == "pilinfo" and "libjpeg" in v]
    assert jpeg, "no libjpeg build recorded beside the digests"
    assert "libjpeg-turbo" in jpeg[0]
    # zlib-ng is the PNG/GIF half of the same scoping. Both formats' claims rest on an
    # inflate implementation, and the recording names which one.
    assert any(k == "pilinfo" and "ZLIB" in v for k, v in jd.env_pairs())


def test_the_headless_probe_agrees_with_the_running_fijis_effect_reference():
    """**The join that makes any of this evidence rather than a self-consistent loop.**

    Everything else in this file compares Pillow against `jdk-decoders.tsv`, which the JVM
    probe wrote. On its own that is `CONTEXT.md`'s thirty-first caution — the table and the
    subject share an author. What breaks the circle is
    [`command-effects.tsv`](../docs/wayfinder/command-effects.tsv): a **running Fiji** wrote
    it on a different day, from a different program, by driving each of these sixteen menu
    rows for real.

    ADR 0015 and section 1's docstring both rest the independence claim on this join, and
    until now **nothing ran it** — `--check` was a tool mode, so "two programs, two runs, one
    set of numbers" was cited rather than checked. Needs no specimens at all: both tables are
    committed, so this is the cheapest test in the file and the one carrying the most weight.
    """
    assert jd.check(jd.sample_rows()) == 0


def test_the_installed_pillow_is_reported_beside_the_recorded_one():
    """A diagnostic, and it asserts the thing that can actually be wrong.

    When section 1 or 3 goes red the first question is "did Pillow move?", so both versions
    belong in the report. The obvious form of this test — `assert PIL.__version__` — is
    **vacuous**: it is true of every Pillow ever built, and the module-level import already
    guarantees it. What is not vacuous is that the recorded version is a version *at all*,
    since the whole point of recording it is that a reader can compare.
    """
    import PIL

    recorded = jd.env_value("Pillow")
    print(f"installed Pillow {PIL.__version__}, recorded {recorded}")
    assert recorded is not None and recorded[0].isdigit(), (
        f"the recorded Pillow version is {recorded!r}, which nobody can compare against "
        f"the installed {PIL.__version__}")


def test_the_table_says_what_agreed_with_it_and_what_did_not():
    """CONTEXT.md's **thirty-first** caution, whose operative half is saying it in the asset.

    *"Prose in a findings document travels away from the numbers, and the next reader of a
    TSV full of hex digits has no way to know whether anything ever checked them."* So
    `jdk-decoders-python-env.tsv` carries a `WHAT AGREED WITH THIS TABLE` row, as
    `open-samples-digests-env.tsv` does.

    **And it has to record the asymmetry, not just the agreement.** The sixteen menu rows
    were corroborated by a running Fiji; the nine synthetic specimens were not, because they
    were generated by the probe whose output they certify. Sixteen agreements must not be
    left implying twenty-five.
    """
    agreed = jd.env_value("WHAT AGREED WITH THIS TABLE")
    assert agreed, ("no WHAT AGREED WITH THIS TABLE row — see CONTEXT.md's thirty-first "
                    "caution on why the asset and not only the findings doc")
    assert "command-effects.tsv" in agreed
    assert "NO such second source" in agreed, (
        "the row records what agreed but not what did not, which is the half that keeps "
        "sixteen agreements from reading as twenty-five")


# -- 5. the one documented divergence ------------------------------------------


def test_the_only_pixel_divergence_is_the_documented_440_upsampling():
    """§5.2, pinned from the committed table so its extent cannot grow unnoticed.

    libjpeg-turbo's README names exactly two mathematical differences from libjpeg 6b,
    and 4:4:0 upsampling is the one reachable from Python. It is not a ±1 tolerance: up
    to **94** in a channel on 99% of pixels, because 6b replicates the chroma row where
    turbo interpolates it. Both decoders conform; T.81 specifies neither.

    **This still reads 15 after #59, and that is not staleness — it is a different
    subject.** `jdk-decoders-stress-python.tsv` measures **Pillow**, which still
    interpolates the chroma row, and it must keep doing so: those columns are §5.2's
    divergence and the entire justification for ADR 0016. What #59 changed is the decode
    *PyFiji ships* — `awt_image.create_image` routes a 4:4:0 file through an upsampler that
    replicates, and `tools/jdk_decoders.py --digests --stress` reports **169/169** where it
    reported 154. Section 7 asserts that side. Two numbers, two subjects, and a reader who
    finds only one of them should find this paragraph.

    What this guards is the *count*: a fifteen that became a sixteen would mean a second
    divergence had appeared somewhere else in the library.

    **"Pixel" in the name is load-bearing, and the first version of this test got it
    wrong.** It filtered `px.match` and called itself *"the only divergence"*, which is
    false: `p-bilevel`'s `verdict` reads `DIFFERS maxd=0 … + palette`, because ij1 keeps a
    two-entry `IndexColorModel` where Pillow's mode `1` carries none (§8). Its *pixels*
    agree exactly. So there are two divergences of different kinds, and the palette one is
    asserted below rather than being averaged away by a column that cannot see it — which
    is the thirtieth caution, a category the filter drops.
    """
    diverged = [r["label"] for r in jd.stress_python_rows() if r["px.match"] != "yes"]
    assert len(diverged) == 15
    assert all("-440-" in label for label in diverged)
    # The five 4:4:0 specimens that *are* exact are why this is a mechanism and not a
    # number: `primaries` is vertical bands, so there is no vertical chroma variation to
    # interpolate and the two filters cannot disagree. Their absence from the list is the
    # control that makes the other fifteen a finding.
    assert not any("primaries" in label for label in diverged)
    assert len([r for r in jd.stress_rows() if "-440-" in r["label"]]) == 20


def test_the_second_divergence_is_a_lost_palette_and_it_is_not_a_pixel_one():
    """§8's first representation gap, and the specimen that separates it from the row.

    A 1-bit greyscale PNG with no `PLTE` loses its palette through Pillow: ij1 keeps two
    entries — measured `(0,0,0)` and `(255,255,255)`, digest `2:47e37c66` — and mode `1`
    has none. The indices themselves agree exactly, so a reader that synthesises the two
    entries is bit-correct and one that forgets is invisible to `img.px`.

    **The real menu row cannot show this**: `centipede-mivart.png` carries a `PLTE`, so
    Pillow reads it as mode `P` and the palette matches 0/2. `p-bilevel` exists precisely
    to hold the distinction, which is why ADR 0015 commits it — and why the 4:4:0 test
    above must say *pixel* rather than *only*.
    """
    row = next(r for r in jd.stress_python_rows() if r["label"] == "p-bilevel")
    assert row["px.match"] == "yes", "the pixels agree; it is the palette that does not"
    assert "LOST" in row["pal.diff"]
    assert "palette" in row["verdict"]
    # The control, from the other side: the one real PNG row has a PLTE and does not lose it.
    mivart = next(r for r in jd.stress_python_rows() if r["label"] == "i-opaque-png")
    assert "LOST" not in mivart["pal.diff"]


# ---------------------------------------------------------------------------
# 6. The nine, through PyFiji's own seam — #57
# ---------------------------------------------------------------------------
#
# Everything above compares Pillow's decode against ij1's stored array. That is the claim
# ADR 0015 governs, and it is **not** the claim `File ▸ Open Samples` needs: between the
# decode and the window sit the route, the white composite, the `BufferedImage` prelude and
# the palette, and none of those is a pixel. `tools/jdk_decoders.py` reaches the right
# digests through `compare_row`; `ij1/awt_image.py` plus `ImagePlus.from_awt_image` has to
# reach the right *representation* as well, and this section is where the nine specimens
# say so about PyFiji rather than about the tool.
#
# The two are deliberately separate programs over one fixture. `compare_row` knows the
# answer and picks a target column; `awt_image` knows nothing about the table and is handed
# a file. If they agreed by sharing code, agreement would mean nothing.

import struct

import command_survey as cs
import numpy as np

from pyfiji.ij1 import awt_image, opener
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, ImagePlus

#: `ij.ip`/`ijio.ip`'s vocabulary against PyFiji's image type. PyFiji has no processor
#: object (ADR 0007), so the Java class name is a *derived* fact here — which is why it is
#: worth asserting: the class is what ij1 dispatches `getBitDepth` on.
PROCESSOR = {GRAY8: "ByteProcessor", GRAY16: "ShortProcessor",
             COLOR_RGB: "ColorProcessor"}


def _open_specimen(row):
    """One specimen through the route ij1 takes for its format, and nothing else.

    Deliberately **not** `opener.open_jpeg_or_gif`/`open_using_image_io`: those add the
    `FileInfo` and the grey collapse, and a specimen has no reference cell for either. What
    is under test is the representation, so the seam under test is the pair
    `awt_image.{create_image,read}` -> `ImagePlus.from_awt_image`, with the one branch
    `openUsingImageIO` owns — the white composite — spelled out so a reader can see it is
    the *gate* rather than the decode that decides these specimens.
    """
    path = jd.specimen_path(row, stress=True)
    if row["ij.route"] == "imageio":
        awt = awt_image.read(path)
        if awt.has_alpha or awt.custom_8bit:                # Opener.java:760-761
            awt = awt_image.composite_onto_white(awt)       # :762-768
    else:
        awt = awt_image.create_image(path)
    return ImagePlus.from_awt_image(pathlib.Path(row["file"]).name, awt), awt


def _px_string(imp):
    """`command_effects.js`'s `img.px`, over an `ImagePlus`.

    A `ColorProcessor`'s `int[]` widens big-endian, so a packed `0xFFrrggbb` serialises as
    `FF RR GG BB`; a `ShortProcessor`'s `short[]` widens the same way. Written out here
    rather than borrowed from `jd.ij_px_digest`, which takes the array *the tool* decoded —
    the difference between checking the decode and checking the reader.
    """
    plane = imp.plane()
    if imp.image_type == COLOR_RGB:
        h, w = plane.shape
        out = np.empty((h, w, 4), dtype=np.uint8)
        for i, shift in enumerate((24, 16, 8, 0)):
            out[..., i] = (plane >> shift) & 0xFF
        return jd.hex8(out.tobytes(order="C"))
    if imp.image_type == GRAY16:
        return jd.hex8(plane.astype(">u2").tobytes(order="C"))
    return jd.hex8(plane.astype(np.uint8).tobytes(order="C"))


@pytest.mark.parametrize("row", TRAPS, ids=[r["label"] for r in TRAPS])
def test_pyfiji_reaches_the_representation_ij1_reached_for_each_trap(row):
    """**Criterion 3.** Processor, palette and pixels, per specimen, through PyFiji's seam.

    Three assertions rather than one, because the three fail for different reasons and a
    combined one would hide which: the processor is the route's doing, the palette is the
    colour model's, and the pixels are the decode's. `p-argb` is the specimen where all
    three are right only if the alpha was composited onto **white** — onto black the pixels
    move on 99.6% of them at `maxd=255` while the processor and palette agree anyway.
    """
    imp, _awt = _open_specimen(row)
    imageio = row["ij.route"] == "imageio"
    assert PROCESSOR[imp.image_type] == (row["ijio.ip"] if imageio else row["ij.ip"])
    assert cs.lut_string(imp) == (row["ijio.lut"] if imageio else row["ij.lut"])
    assert _px_string(imp) == (row["ijio.px"] if imageio else row["ij.px"])


def test_the_same_palette_is_a_color_processor_in_a_png_and_a_byte_processor_in_a_gif():
    """**Criterion 3's second half, and the trap of the whole ticket.**

    `i-trans.png` and `i-trans.gif` carry a transparent palette entry, and ij1 ends up with
    a 24-bit `ColorProcessor` for the PNG and an 8-bit indexed `ByteProcessor` for the GIF.
    **Not a decoder difference**: `openUsingImageIO` tests
    `img.getColorModel().hasAlpha()` (`Opener.java:761`) — true of an *indexed* model with a
    transparent entry — and composites onto white before ij1 sees a pixel, while the GIF
    went through `Toolkit` and never met that gate.

    Asserted against the **controls** rather than in isolation, because "these two differ"
    is also true of two unrelated files. The opaque pair is the same palette, the same
    format pair and the same two routes, and it agrees on all three keys — so what is
    isolated is the transparency and nothing else.
    """
    by_label = {r["label"]: r for r in TRAPS}
    trans_png, _ = _open_specimen(by_label["i-trans-png"])
    trans_gif, _ = _open_specimen(by_label["i-trans-gif"])
    opaque_png, _ = _open_specimen(by_label["i-opaque-png"])
    opaque_gif, _ = _open_specimen(by_label["i-opaque-gif"])

    # The control: same palette, no transparent entry, and the two routes agree entirely.
    assert opaque_png.image_type == opaque_gif.image_type == GRAY8
    assert cs.lut_string(opaque_png) == cs.lut_string(opaque_gif) == "256:c267d12e"
    assert _px_string(opaque_png) == _px_string(opaque_gif)

    # The trap: one transparent entry, and the two routes diverge in representation.
    assert trans_png.image_type == COLOR_RGB
    assert trans_gif.image_type == GRAY8
    assert cs.lut_string(trans_png) == "direct"
    assert cs.lut_string(trans_gif) == "256:c267d12e"
    assert _px_string(trans_png) != _px_string(trans_gif)

    # And it is the *gate* that does it, not the decode: the GIF's own colour model has
    # alpha too, and only the ImageIO route asks.
    assert awt_image.create_image(
        jd.specimen_path(by_label["i-trans-gif"], stress=True)).has_alpha
    assert awt_image.read(
        jd.specimen_path(by_label["i-trans-png"], stress=True)).has_alpha


def test_the_sixteen_bit_png_keeps_its_second_byte_because_ij1_takes_the_imageio_route():
    """§2.2's one genuine decoder difference, from PyFiji's side.

    `sun.awt.image.PNGImageDecoder` cannot represent 16 bits and truncates — 63,661 of
    65,536 samples differ — and ij1 takes `ImageIO` for a PNG, so it keeps them. A PyFiji
    that reached for `create_image` *"because that is what ij1 uses"* would lose a byte per
    sample silently, which is why this asserts the **wrong** answer as well: the Toolkit
    route's digest on the same file is `p-gry8`'s, and the table records it.
    """
    row = next(r for r in TRAPS if r["label"] == "p-gry16")
    imp, awt = _open_specimen(row)
    assert imp.image_type == GRAY16
    assert awt.bi_type == awt_image.TYPE_USHORT_GRAY
    assert _px_string(imp) == row["ijio.px"] == "78523d0e"
    assert (row["ij.px"], row["ij.ip"]) == ("cb33e48e", "ByteProcessor")


def test_the_bilevel_pngs_two_entries_are_synthesised_because_pillow_carries_none():
    """§8's first representation gap. Pillow's mode `1` has no palette; ij1 keeps two.

    The real row cannot show this — `centipede-mivart.png` carries a `PLTE` and so arrives
    as mode `P` with both entries intact — so the synthesis is asserted against the
    synthetic specimen, and the real row through the real reader is the control that it
    does *not* need one.
    """
    row = next(r for r in TRAPS if r["label"] == "p-bilevel")
    imp, _awt = _open_specimen(row)
    assert cs.lut_string(imp) == "2:47e37c66"
    assert imp.color_model.palette.tolist() == [[0, 0, 0], [255, 255, 255]]
    # And the indices need no remap: Pillow's `1` is 0/255 with 0 = black, matching index
    # 0 = black, so the digest is ij1's.
    assert _px_string(imp) == row["ijio.px"]
    real = opener.open_using_image_io(jd.SAMPLES / "centipede-mivart.png")
    assert cs.lut_string(real) == "2:47e37c66"
    assert real.original_file_info().file_format == opener.FORMAT_IMAGEIO


def test_a_grey_ramp_is_reached_three_ways_and_all_three_digest_the_same():
    """§6's finding, as the three cases rather than the one digest.

    `256:f3a25aa9` arrives from a `ComponentColorModel` with **no palette at all** (`p-gry8`
    through `ImageIO`, where ij1's `ByteProcessor` synthesises the ramp), from a **real**
    256-entry ramp `Toolkit` built for a `Nf1` JPEG, and from **Pillow dropping** a GIF's
    ramp palette. Two absences and one presence, one digest — so a comparator that only
    checked the digest could not say which case it was looking at, and
    `awt_image.grey_ramp_palette` exists to make the three converge deliberately.
    """
    imp, awt = _open_specimen(next(r for r in TRAPS if r["label"] == "p-gry8"))
    assert awt.palette is None                       # a ComponentColorModel, mapSize 0
    assert cs.lut_string(imp) == "256:f3a25aa9"
    # The JPEG case, on a real row: AWT hands over a real 256-entry ramp.
    jpeg = awt_image.create_image(jd.SAMPLES / "AuPbSn40.jpg")
    assert jpeg.palette.tolist() == awt_image.grey_ramp_palette().tolist()
    # The GIF case: Pillow returns mode `L` and no palette, and the shim puts the ramp back
    # because the probe *measured* the JDK's entries as `r=g=b=i` (`tk.ramp=yes`).
    gif = awt_image.create_image(jd.SAMPLES / "boats.gif")
    assert gif.palette.tolist() == awt_image.grey_ramp_palette().tolist()
    assert next(r for r in jd.sample_rows() if r["label"] == "Boats")["tk.ramp"] == "yes"


def test_the_bufferedimage_type_is_the_one_imageio_materialised():
    """`awt_image._PNG_BI_TYPE`'s whole mapping, against the `io.type` column.

    Seven `(colour type, bit depth)` pairs, and the mapping is **measured rather than read**
    — every entry is one of the PNG specimens' own recorded `io.type`. It matters because
    `ImagePlus.setImage` dispatches on this value by number (`:625-644`): get
    `TYPE_USHORT_GRAY` wrong and a 16-bit PNG silently becomes 8-bit.

    `n_bands` and `data_type` come with it because they are the prelude's other two terms —
    the multi-band arm reads the first and `custom8Bit` the second.
    """
    seen = {}
    for row in TRAPS:
        if row["fmt"] != "PNG":
            continue
        # Read from a fresh decode rather than from `_open_specimen`, whose output for
        # `p-argb` and `i-trans-png` is the *composite's* and so a different type.
        fresh = awt_image.read(jd.specimen_path(row, stress=True))
        assert str(fresh.bi_type) == row["io.type"], row["label"]
        assert str(fresh.n_bands) == row["io.bands"], row["label"]
        assert str(fresh.data_type) == row["io.dt"], row["label"]
        assert not fresh.custom_8bit, row["label"]
        seen[row["label"]] = fresh.bi_type
    assert seen == {"p-gry8": awt_image.TYPE_BYTE_GRAY,
                    "p-rgb8": awt_image.TYPE_3BYTE_BGR,
                    "p-argb": awt_image.TYPE_4BYTE_ABGR,
                    "p-gry16": awt_image.TYPE_USHORT_GRAY,
                    "p-bilevel": awt_image.TYPE_BYTE_BINARY,
                    "i-opaque-png": awt_image.TYPE_BYTE_INDEXED,
                    "i-trans-png": awt_image.TYPE_BYTE_INDEXED}


def test_the_shapes_no_specimen_measures_refuse_by_name(tmp_path):
    """`awt_image`'s remaining refusals, each on a file built to reach it.

    ADR 0012's rule is that a transcription with no specimen is a guess wearing a citation,
    and it holds a fortiori for a *reproduction* of another implementation. None of them
    touches a `File ▸ Open Samples` row, so each costs nothing and avoids a wrong
    answer — and each is reached here by a hand-built header rather than by a fixture,
    because a fixture for a case nobody measured would be inventing the measurement.

    **It was three and interlacing left** (batch 2026-12-09, W1-W3): the Adam7 path is
    measured in `jdk-decoders-w1.tsv` now, so what stands in its place below is a positive
    control. 16-bit truecolour still refuses, and the shape of *that* message changed
    without the verdict changing — it is measured-but-unreproduced rather than unknown.
    """
    from pyfiji.ij1.shortfall import NotTranscribed

    # A four-component (CMYK) JPEG. `Nf` is byte 9 of the SOF segment (T.81 Table B.2),
    # and ij1's own error message names exactly this case at `Opener.java:705`.
    cmyk = tmp_path / "cmyk.jpg"
    # `\xff\xd8` then straight into the marker, whose own `\xff` completes the three-byte
    # magic `getFileType` tests (`Opener.java:1348-1349`). A literal `\xff\xd8\xff` prefix
    # *plus* the marker leaves a stray `\xff` and the walk finds no frame at all — which is
    # the other refusal, and getting it here first is how this test found the difference.
    cmyk.write_bytes(b"\xff\xd8" + b"\xff\xc0"
                     + struct.pack(">HBHHB", 11, 8, 4, 4, 4) + b"\x00" * 3)
    with pytest.raises(NotTranscribed, match="CMYK"):
        awt_image.create_image(cmyk)

    # An interlaced PNG used to be the second refusal — all seven PNG specimens were
    # `interlace=0` and `PNGImageReader`'s Adam7 path was the largest untouched corner of
    # the PNG claim (findings §12). Batch 2026-12-09 (W1-W3) measured it into
    # `jdk-decoders-w1.tsv`, so an Adam7 file now opens and this is a positive control
    # standing where the refusal stood: the specimen that proves the refusal left.
    head = b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\x0dIHDR"
    lace = tmp_path / "lace.png"
    Image.new("RGB", (8, 8), (10, 20, 30)).save(lace, interlace=True)
    laced = awt_image.read(lace)
    assert laced.bi_type == awt_image.TYPE_3BYTE_BGR
    assert np.asarray(laced.pixels).shape == (8, 8, 3)
    assert tuple(np.asarray(laced.pixels)[0, 0]) == (10, 20, 30)

    # A colour-type/bit-depth pair no specimen covers — 16-bit truecolour. What `ImageIO`
    # materialises it as is unmeasured here, and guessing `TYPE_USHORT_565_RGB` would be a
    # guess that reached pixels.
    deep = tmp_path / "deep.png"
    deep.write_bytes(head + struct.pack(">IIBBBBB", 8, 8, 16, 2, 0, 0, 0))
    with pytest.raises(NotTranscribed, match="colour type 2 at 16 bits"):
        awt_image.read(deep)

    # And the fourth, which is a routing refusal rather than a coverage one: `create_image`
    # is `Toolkit`'s and reaches four live decoders, but ij1 sends a PNG down `read`, so
    # asking this one for a PNG is a caller's mistake and says so.
    with pytest.raises(NotTranscribed, match="that is ij1's route for it"):
        awt_image.create_image(lace)


def test_a_gif_with_a_short_colour_table_opens_with_the_table_it_was_given(tmp_path):
    """The refusal that was easiest to get wrong by guessing, and the measurement that ended it.

    All six `Open Samples` GIF specimens carry a full 256-entry GCT and all six record
    `tk.map=256`, so whether `GifImageDecoder` pads a short table or builds a short model
    was **unmeasured** and the arm refused rather than guess — padding with zeros would
    have been a guess that reached `img.lut`, a digest over the whole table, and so would
    have failed on the padding alone. Batch 2026-12-09 (W1-W3) measured short tables into
    `jdk-decoders-w1.tsv`: the model is built **at the table's own length**, not padded.
    """
    # A 1x1 GIF with a four-entry global colour table, written by Pillow so the file is
    # real rather than hand-assembled — the point is the table's length, not the bytes.
    small = tmp_path / "small.gif"
    im = Image.new("P", (1, 1))
    im.putpalette([0, 0, 0, 255, 0, 0, 0, 255, 0, 0, 0, 255])
    im.save(small)
    short = awt_image.create_image(small)
    assert short.palette is not None
    assert len(short.palette) == 4, "the model is the table's length, not 256"
    assert np.asarray(short.pixels).shape == (1, 1)
    # The measured six all still have the full table, which is what kept the old refusal
    # narrow and is now the control the short specimen is read against.
    for row in jd.stress_rows() + jd.sample_rows():
        if row["fmt"] == "GIF":
            assert row["tk.map"] == "256", row["label"]


# ---------------------------------------------------------------------------
# 7. 4:4:0 chroma upsampling — #59's decision, and its gate
# ---------------------------------------------------------------------------
#
# Section 5 pins the divergence *as Pillow has it*, from the committed verdict table, and
# that stays true: Pillow still interpolates the chroma row where libjpeg 6b replicates it.
# What changed is that PyFiji no longer decodes a 4:4:0 file with Pillow.
#
# **The finding that decided the ticket is that the "documented incompatibility" is a flag.**
# libjpeg 6b has no h1v2 fancy upsampler at all, so a 4:4:0 file falls to plain replication;
# libjpeg-turbo added one and gates it on `do_fancy_upsampling`. Turning that off therefore
# *is* 6b for this case — measured exactly, on all twenty specimens
# (`docs/wayfinder/jpeg-upsampling.tsv`), which turned #53 §11.C's "expensive" third option
# into a one-flag one.
#
# The flag is unreachable from Pillow and from imagecodecs, both measured rather than read,
# so `simplejpeg` ships for this one case — ADR 0016.
#
# Every test here asserts the **gate** alongside the fix, because the single way to get 4:4:0
# right and be badly wrong is to disable fancy upsampling for every JPEG: that reproduces 6b
# on the twenty and breaks forty.

UPSAMPLING_ROWS = [r for r in jd.stress_rows() if r["label"] in UPSAMPLING]


def test_the_three_upsampling_specimens_are_present_and_are_the_three():
    """A count first, for `test_cache_samples.py`'s reason: an empty parametrise passes."""
    assert {r["label"] for r in UPSAMPLING_ROWS} == set(UPSAMPLING)
    for row in UPSAMPLING_ROWS:
        path = jd.specimen_path(row, stress=True)
        assert path.exists(), (
            f"{row['label']}'s bytes are committed, so this is a checkout problem — {path}")


@pytest.mark.parametrize("row", UPSAMPLING_ROWS, ids=[r["label"] for r in UPSAMPLING_ROWS])
def test_pyfiji_reproduces_the_jdk_exactly_on_each_upsampling_specimen(row):
    """The fix and its two controls in one assertion, per specimen.

    `ij.px` is the digest a JVM probe recorded for the array **ij1 stored** after
    `Toolkit.createImage` — the same eight hex characters `command_effects.js` writes for a
    real menu row. So this is not "our replication looks like replication": it is PyFiji's
    reader against libjpeg 6b's actual output, through `awt_image.create_image`.

    All three specimens go through the identical call. That is the point — the routing is
    read off each file's own SOF marker, so the 4:2:0 control passing is the gate working
    rather than the gate being absent.
    """
    imp, _awt = _open_specimen(row)
    assert PROCESSOR[imp.image_type] == row["ij.ip"]
    assert _px_string(imp) == row["ij.px"], (
        f"{row['label']} ({UPSAMPLING[row['label']]}): PyFiji decoded a different array "
        f"than the JDK's libjpeg 6b stored")


@pytest.mark.parametrize("row", UPSAMPLING_ROWS, ids=[r["label"] for r in UPSAMPLING_ROWS])
def test_the_tool_reaches_the_same_array_as_the_reader_on_each_upsampling_specimen(row):
    """The **tool's** side of the fix, which is what `--digests --stress` reports as 169/169.

    `tools/jdk_decoders.py` has its own decode path — `compare_row` — and ADR 0015 exists
    because that path had no tripwire at all: `--digests` was a mode somebody ran by hand.
    Section 3 asserts it for the sixteen rows; this asserts it for the three specimens whose
    decoder the tool now chooses rather than assumes.

    **A mutation sweep is why this test exists.** Reverting `compare_row` to raw
    `pillow_decode` — undoing #59 on the tool side while leaving `src/` correct — *survived*
    the first sweep, because nothing in the suite exercised the tool over a 4:4:0 file. The
    154/169 would have come back and only a person running the command by hand would have
    seen it, which is the exact failure ADR 0015 was written about.
    """
    got = jd.compare_row(row, jd.specimen_path(row, stress=True))
    assert got["ok"], (
        f"{row['label']}: the tool decoded {got['got']} where ij1 stored {got['target']} — "
        f"`--digests --stress` would report {'154' if '-440-' in row['label'] else 'fewer'}"
        f"/169 again")


def test_the_replicating_decoder_is_chosen_by_the_sof_and_only_for_h1v2():
    """The rule, at the seam, against every sampling in evidence.

    Transcribed from the *mechanism* rather than from the string `1x2`: libjpeg selects an
    upsampler per component from its **upsampling group** — `max_h/Hi` by `max_v/Vi` — and
    the h1v2 group is the one 6b has no fancy filter for. So the test drives the sampling
    factors, not the file names.

    The last case is the one a `"1x2" in sof` shortcut gets wrong: a **one-component** JPEG
    whose single component reads `1x2`. Its own factors are the maximum, so its group is
    (1,1), nothing is upsampled and no divergence exists — but the substring is there. Four
    of the eleven menu rows are one-component, so the shortcut would have re-routed real
    rows onto a second decoder for no reason.
    """
    # 4:4:0 — luma 1x2, chroma 1x1, so chroma's group is (1, 2). The one affected case.
    assert awt_image.needs_replicated_upsampling([(1, 2), (1, 1), (1, 1)])
    # 4:2:0 (2x2) and 4:2:2 (2x1): groups (2, 2) and (2, 1). 6b has fancy filters for both
    # and uses them by default, so replicating here is the wrong answer — measured, and
    # `s-zone-420-q75` is the specimen that fails if this line flips.
    assert not awt_image.needs_replicated_upsampling([(2, 2), (1, 1), (1, 1)])
    assert not awt_image.needs_replicated_upsampling([(2, 1), (1, 1), (1, 1)])
    # 4:4:4: no upsampling at all, group (1, 1). The flag is inert, measured both ways.
    assert not awt_image.needs_replicated_upsampling([(1, 1), (1, 1), (1, 1)])
    # One component reading 1x2 — the substring trap. Its group is (1, 1), not (1, 2).
    assert not awt_image.needs_replicated_upsampling([(1, 2)])
    # And no components at all. Unreachable from `create_image`, which refuses any `Nf`
    # that is not 1 or 3 before it asks — but this is a public function, and the guard is
    # what stops `max()` raising on an empty sequence for a direct caller. Asserted rather
    # than trusted: a mutation sweep flipped it to `True` and nothing failed.
    assert not awt_image.needs_replicated_upsampling([])


def test_a_frame_mixing_h1v2_with_another_upsampled_group_refuses_by_name():
    """The one case where **no** value of the flag is right, so neither is chosen.

    `do_fancy_upsampling` is a single decompression parameter and T.81 lets each component
    carry its own `Hi`/`Vi`. `2x2,1x1,2x1` is legal and mixes the groups: `max` is 2x2, so
    `Cb` (`1x1`) lands in h2v2 and `Cr` (`2x1`) lands in **h1v2**. libjpeg 6b would replicate
    one and interpolate the other, and one flag cannot say both — True would be the
    40-specimen error on `Cb`, False the 20-specimen error on `Cr`.

    No specimen in evidence is such a frame: every sampling measured has uniform chroma. So
    this is ADR 0012's rule rather than caution — a transcription with no specimen is a guess
    wearing a citation — and a **mutation sweep is what put it under test**, having deleted
    the refusal and survived.
    """
    from pyfiji.ij1.shortfall import NotTranscribed

    with pytest.raises(NotTranscribed, match="mixes the h1v2 upsampling group"):
        awt_image.needs_replicated_upsampling([(2, 2), (1, 1), (2, 1)])
    # The control: the same frame without the h1v2 component is an ordinary 4:2:0 and
    # answers False rather than refusing, so the refusal is narrow and not a catch-all.
    assert not awt_image.needs_replicated_upsampling([(2, 2), (1, 1), (1, 1)])

    # A sampling factor of zero is a malformed frame, not a subsampling — T.81 Table B.2
    # gives Hi and Vi the range 1-4. Named, because the alternative is `ZeroDivisionError`
    # raised from inside a predicate, which tells a reader nothing about the file.
    with pytest.raises(NotTranscribed, match="sampling factor of zero"):
        awt_image.needs_replicated_upsampling([(1, 0), (1, 1), (1, 1)])


def test_the_sampling_factors_come_from_the_file_and_agree_with_the_probes_sof_column():
    """`jpeg_sampling` against `jpegSOF`, which measured the same bytes from the JVM side.

    `tools/jdk_decoders.js:310-341` walked these files under `jjs` and wrote the `sof`
    column; this reads them in Python. Two programs over one file, so agreement is evidence
    rather than a tautology — and the `sof` column is where §5.2's "none of the eleven rows
    is 4:4:0" claim comes from, so a Python parser that disagreed would undermine that too.
    """
    for row in jd.stress_rows() + jd.sample_rows():
        if row["fmt"] != "JPEG" or not jd.specimen_path(
                row, stress=row in jd.stress_rows()).exists():
            continue
        path = jd.specimen_path(row, stress=row in jd.stress_rows())
        got = awt_image.jpeg_sampling(path.read_bytes())
        # The JS wrote "SOF0/baseline/P8/Nf3/1x2,1x1,1x1"; the factors are the last field.
        expected = row["sof"].rsplit("/", 1)[1]
        assert ",".join(f"{h}x{v}" for h, v in got) == expected, row["label"]


def test_no_open_samples_row_is_440_so_this_decision_is_what_fails_if_one_becomes_one():
    """**Criterion 6**, from each file's own SOF marker as the probe recorded it.

    The eleven JPEG rows are four one-component, five 4:2:0 and two 4:4:4. None is 4:4:0,
    which is why #53 §11.C separated this ticket from the build: folding it in would have
    made a green suite depend on a file none of the rows contains.

    Asserted so that the day a row *does* arrive 4:4:0 — a re-encoded sample upstream, a
    thirty-seventh row — **this line fails by name** rather than a digest failing with no
    explanation. The distinction is the whole reason the criterion exists: a digest
    mismatch on `Clown` sends a reader to the decoder, and this sends them here.
    """
    jpegs = [r for r in jd.sample_rows() if r["fmt"] == "JPEG"]
    assert len(jpegs) == 11
    samplings = [r["sof"].rsplit("/", 1)[1] for r in jpegs]
    assert samplings.count("1x1") == 4                       # Nf1, no chroma at all
    assert samplings.count("2x2,1x1,1x1") == 5               # 4:2:0
    assert samplings.count("1x1,1x1,1x1") == 2               # 4:4:4
    assert not any(awt_image.needs_replicated_upsampling(awt_image.jpeg_sampling(
        (jd.SAMPLES / r["file"]).read_bytes())) for r in jpegs
        if (jd.SAMPLES / r["file"]).exists()), (
        "an Open Samples row is now 4:4:0 — ADR 0016's routing covers it, and this "
        "assertion is here so that the fact is noticed rather than absorbed")


def test_the_upsampling_table_records_both_arms_and_the_control_that_names_the_mechanism():
    """The committed measurement, asserted as a shape rather than re-run.

    `docs/wayfinder/jpeg-upsampling.tsv` is 80 rows — 4 patterns x 4 samplings x 5
    qualities — with a verdict per arm. What makes it evidence for a *mechanism* is the
    pair of columns: replicating is exact on every 4:4:0 file and wrong on every 4:2:0 and
    4:2:2 one. One column alone would leave "we found a flag that helps here" indistinguishable
    from "we found a flag that helps everywhere", and the second is false.
    """
    rows = jd.upsampling_rows()
    assert len(rows) == 80
    by = {}
    for r in rows:
        by.setdefault(r["sampling"], []).append(r)
    assert sorted(by) == ["420", "422", "440", "444"]
    for sampling, group in by.items():
        assert len(group) == 20
        fancy = sum(1 for r in group if r["fancy.verdict"] == "exact")
        repl = sum(1 for r in group if r["replicate.verdict"] == "exact")
        if sampling == "440":
            # Five of twenty agree under either filter: `primaries` is vertical bands, so
            # there is no vertical chroma variation and the two cannot disagree.
            assert (fancy, repl) == (5, 20), sampling
        elif sampling == "444":
            assert (fancy, repl) == (20, 20), sampling      # nothing to upsample
        else:
            assert (fancy, repl) == (20, 0), sampling       # the gate's whole justification


def test_the_committed_tables_two_arms_agree_with_a_fresh_decode_of_the_three_specimens():
    """Re-derive both arms for the three committed rows, so the table is not self-certifying.

    The test above asserts the table's *shape*; this asserts that its numbers are what the
    two upsamplers actually produce, for the three specimens whose bytes travel. Without it
    the 80 rows are a table checkable only on a machine holding 254 MB of gitignored dumps —
    which is the `--digests` shape ADR 0015 was written about, one artifact along.

    **A mutation sweep is what asked for this**, and it is honest about what it does not
    reach: mutating the *generator* so it records one arm twice still survives, because no
    test runs the generator (its inputs are gitignored). What this closes is the artifact —
    a committed table whose columns disagree with the decoders now fails here rather than on
    somebody's next regeneration. The generator itself stays in the same class as this
    repository's `*_reference.js` probes: exercised by running it, not by the suite.
    """
    import simplejpeg

    by_case = {r["case"]: r for r in jd.upsampling_rows()}
    for row in UPSAMPLING_ROWS:
        table_row = by_case[row["label"]]
        raw = jd.specimen_path(row, stress=True).read_bytes()
        jdk_digest = table_row["jdk.px"]
        for arm, fast in (("fancy", False), ("replicate", True)):
            got = simplejpeg.decode_jpeg(raw, colorspace="RGB", fastupsample=fast)
            exact = jd.ij_px_digest(got, packed=True) == jdk_digest
            assert exact == (table_row[f"{arm}.verdict"] == "exact"), (
                f"{row['label']} {arm}: the committed table says "
                f"{table_row[f'{arm}.verdict']!r} and a fresh decode disagrees")


# ---------------------------------------------------------------------------
# #214: the `--check` seam, one planted fault per tag
#
# `check_clauses` grades a clause by whether its `bad.append(...)` RUNS while this module
# runs. The real pair needs a `--probe` run against an install and a committed
# `command-effects.tsv`, so `rows` and `targets` are both arguments or neither clause
# could be planted here at all.
# ---------------------------------------------------------------------------

def _probe_row(label="Smooth", bd="8", px="0", lut="direct", grayjpeg="no"):
    return {"label": label, "ij.bd": bd, "ij.px": px, "ij.lut": lut,
            "ij.grayjpeg": grayjpeg, "ij.bdafter": "24", "ij.pxafter": "99"}


def _target(bd="8", px="0", lut="-"):
    return {"img.bd": bd, "img.px": px, "img.lut": lut}


def test_findings_is_silent_when_the_probe_and_the_reference_agree():
    rows = [_probe_row()]
    assert jd.findings(rows, {"Smooth": _target()}) == []


def test_findings_names_a_probe_row_the_effect_reference_does_not_hold():
    bad = jd.findings([_probe_row(label="Nowhere")], {})
    assert [b.split(":")[0] for b in bad] == ["absent"]
    assert "Nowhere" in bad[0] and "command-effects.tsv" in bad[0]


def test_findings_names_a_row_whose_bit_depth_disagrees():
    bad = jd.findings([_probe_row(bd="8")], {"Smooth": _target(bd="16")})
    assert [b.split(":")[0] for b in bad] == ["disagrees"]
    assert "bd 8" in bad[0] and "bd 16" in bad[0]


def test_an_absent_lut_in_the_reference_is_not_a_disagreement():
    """CONTEXT.md's after-side-of-the-union rule: `img.lut` is printed only when it moved."""
    assert jd.findings([_probe_row(lut="fire")], {"Smooth": _target(lut="-")}) == []
    assert jd.findings([_probe_row(lut="fire")], {"Smooth": _target(lut="grays")})


def test_a_fired_grayjpeg_row_is_judged_on_its_after_columns():
    """`convertGrayJpegTo8Bits` fired, so `ij.bdafter`/`ij.pxafter` are the comparable pair."""
    rows = [_probe_row(grayjpeg="yes")]
    assert jd.findings(rows, {"Smooth": _target(bd="24", px="99")}) == []
