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

The five sections, and what each is for:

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
"""
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))

import jdk_decoders as jd                                       # noqa: E402

# **No `importorskip` here, deliberately.** `conftest.py` guards PySide6 that way because
# without Qt the suite cannot run at all; Pillow is different — it is exactly the library
# under test, so a skip would be a green tick over the measurement ADR 0015 exists to
# keep making. Pillow is therefore in the `dev` extra as well as `tools`, and an
# ImportError here is the correct failure. It is still not a baseline dependency: nothing
# in `src/` imports it, so ADR 0012's 15.1 MB arithmetic is untouched.
from PIL import Image  # noqa: E402,F401


# -- 1. the nine representation specimens ---------------------------------------
# Committed, so this section needs nothing: no network, no JVM, no Fiji, no
# `build/`. It is the only part of #53's evidence that was previously unreachable
# without Fiji's bundled JRE, and the reason is that these files were *generated* by
# the probe rather than fetched — §2.2, §6 and §8 of
# `docs/wayfinder/jdk-image-decoders.md` each rest on one of them.

TRAPS = [r for r in jd.stress_rows() if jd.is_committed(r)]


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


def test_the_synthetic_jpeg_sweep_is_deliberately_not_committed():
    """The other half of the same decision, so neither drifts without the other failing.

    160 specimens at 5.58 MiB would have taken a 7.09 MiB tree to ~12.7 MiB — the
    multiple ADR 0012 refused 63.0 MiB and 15.1 MB for. Their value is a one-time
    measurement of *scale* and it is already recorded in
    `jdk-decoders-stress-python.tsv`; the traps' value is per-run discrimination, which
    is why only they are carried.
    """
    jpegs = [r for r in jd.stress_rows() if r["label"].startswith(("j-", "s-"))]
    assert len(jpegs) == 160
    assert not any(jd.is_committed(r) for r in jpegs)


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

    Asserted from `jdk-decoders-stress-python.tsv` rather than by decoding, because the
    440 specimens are deliberately **not** committed —
    [#59](https://github.com/aseeber/PyFiji/issues/59) decides whether PyFiji declares
    the divergence, refuses a 4:4:0 file by name, or reproduces 6b's replication, and
    that ticket owns the bytes. What this guards is the *count*: a fifteen that became a
    sixteen would mean a second divergence had appeared somewhere else.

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
