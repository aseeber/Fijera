"""A colour image and a 32-bit float image on screen — the canvas's other two types (#63).

`ImagePlus.display_image` had arms for three of ij1's five image types and `ui/canvas.py`
built every `QImage` as `Format_Grayscale8`, so PyFiji could **read** a colour image and
could not **show** one. Both doors failed identically — `--open` and a drop — and the
readers were right the whole time, which is why the gap survived #51, #52 and #55: the
effect reference drives a stand-in show listener rather than a real Qt window.

THE REFERENCE, AND WHY IT IS A PIXEL AND NOT A DIGEST
====================================================
`tools/canvas_pixels_reference.js` drives **ij1's own `Opener`** on the real specimen
files under `jjs` with `ij-1.54p.jar` on the classpath, then calls `ImagePlus.getImage()`
— the exact door `ImageCanvas` goes through — and dumps the resulting `BufferedImage`.
No Fiji is launched, so `~/.imagej/IJ_Prefs.txt` is never at risk; the `env` pane proves
the classes came out of the pinned jar.

The two 64x64 specimens are committed **entire**, one text row per image row, because a
digest says only *different* where a raster says *which pixel*. `Cardio (RGB DICOM)` is
1000x1000 and cannot be, so it carries a digest plus 18 probes chosen at the channel
extremes and the nine geometric points, plus a digest per 64th row — the probes catch a
channel permutation, the bands catch a stride or origin error, and the digest catches
everything.

AND THE ONE TERM #55 SAID A DIGEST COULD NOT WITNESS
====================================================
#55 found that `Cardio`'s display range is invisible in its pixels: with the doubles in
the divisor `ColorProcessor`'s table is the identity for 0..254, so `img.px` agrees
whether or not the window was applied. That trap is answered here in two different ways,
because the two types answer it differently:

* **For RGB there is nothing to witness.** `ColorProcessor.createImage` applies no range
  at all — driven in `canvas-pixels-env.tsv` by writing the private `min`/`max` fields
  and drawing again, which moves nothing. `setMinAndMax` had already rewritten the
  pixels. So a canvas-level range assertion for RGB would assert something ij1 does not
  do.
* **For GRAY32 the counterfactual is computed.** `float.tif`'s pixels run 0..70.875 and
  its **saved** range is 0.5..60.25, so the file's window and the data's extent are
  separable: 464 of 4096 pixels saturate under the first and 2 under the second, and 4047
  of 4096 differ. `test_the_float_range_is_applied_and_could_not_be_the_data_s_extent` is
  where that is asserted rather than hoped.
"""

import csv
import hashlib
import pathlib
import sys

import numpy as np
import pytest
from PySide6.QtGui import QColor, QImage, QPixmap

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))

import canvas_pixels_survey as cps
import command_survey as cs
import samples_survey as ss

from pyfiji.ij1 import (converter, float_processor, image_plus, opener,
                        short_processor)
from pyfiji.ui import canvas as ui_canvas

WAYFINDER = pathlib.Path(__file__).resolve().parent.parent / "docs/wayfinder"
SPECIMENS = WAYFINDER / "tiff-specimens"

#: The label whose sample is a download rather than a committed file.
CARDIO = "Cardio (RGB DICOM)"


def _rows(name):
    """The `probe`/`band` lines of a pane, which `read_pane` drops as non-rasters."""
    out = {"probe": [], "band": []}
    with (WAYFINDER / name).open(encoding="utf-8") as fh:
        for rec in csv.reader(fh, delimiter="\t"):
            if rec and rec[0] in out:
                out[rec[0]].append(rec[1:])
    return out


# ---------------------------------------------------------------------------
# 1. Criterion 1: which method the canvas path reaches, from the reflection probe
# ---------------------------------------------------------------------------

def test_the_canvas_path_reaches_createImage_and_ColorProcessor_has_no_create8BitImage():
    """**The first acceptance criterion, and the ticket's own body had it backwards.**

    #63 asks which of `create8BitImage` / `createImage` the canvas reaches "with the
    other refused by name", and frames it as one choice. It is not one choice, and the
    part that matters is an **absence**: `ColorProcessor` does not declare
    `create8BitImage` at all. The base is a stub returning null
    (`ImageProcessor.java:2808`), overridden by `ByteProcessor`, `ShortProcessor`,
    `FloatProcessor` and `IntProcessor` — and invoked on a `ColorProcessor` by reflection
    it really does return null.

    So the message `display_image` used to raise — *"no create8BitImage transcription for
    image type 4"* — cited a method that does not exist for that type. An absence needs a
    reference that could have shown the presence, which is why the `env` pane lists every
    declared method of all six processors rather than asserting the one that is missing.
    """
    meta, _ = cps.read_pane("canvas-pixels-env.tsv")

    declared = {k.split(".", 1)[1]: v.split()
                for k, v in meta.items() if k.startswith("declares.")}
    assert len(declared) == 6, declared

    # The presence the same asset could have shown, on the four that do declare it.
    for name in ("ByteProcessor", "ShortProcessor", "FloatProcessor", "IntProcessor"):
        assert any(m.startswith("create8BitImage") for m in declared[name]), name
    # And the absence.
    assert not any(m.startswith("create8BitImage")
                   for m in declared["ColorProcessor"]), declared["ColorProcessor"]
    assert declared["ColorProcessor"] == ["createBufferedImage/0", "createImage/0"]
    assert meta["ColorProcessor.create8BitImage()"] == "null"

    # `FloatProcessor` declares BOTH, and the canvas reaches the one-argument private
    # one; the no-arg override is `TypeConverter.java:78,97`'s door.
    assert sorted(declared["FloatProcessor"]) == [
        "create8BitImage/0", "create8BitImage/1", "createBufferedImage/0", "createImage/0"]

    # Which is what `float_processor` refuses by name, in words, so the distinction
    # survives in the code and not only in a TSV.
    assert "TypeConverter" in float_processor.__doc__
    assert "create8BitImage(boolean)" in float_processor.__doc__


def test_the_rgb_canvas_path_applies_no_display_range():
    """**Measured from both sides, because a reading of it is plausible and wrong.**

    A range *stored* on a `ColorProcessor` does not move what `createImage` draws: the
    probe writes the private `min`/`max` fields to 0..64, draws, and gets `0xffaabbcc`
    back unchanged. `setMinAndMax(0, 64)` on the same pixels gives `0xffffffff`, because
    that method rewrites the pixel array itself (`ColorProcessor.java:181-185`).

    Two doors and a control, and the pair **resolves** #55 rather than contradicting it.
    #55 found that `ColorProcessor` alone rewrites its pixels where the other three remap
    a palette or rescale into a buffer, and could say only that it does. This says why it
    must: there is no LUT in this path to remap, so baking the window into the pixels is
    the only place it can go.
    """
    meta, _ = cps.read_pane("canvas-pixels-env.tsv")
    assert meta["rgb.range.by_field"] == meta["rgb.range.untouched"] == "ffaabbcc"
    assert meta["rgb.range.by_setMinAndMax"] == "ffffffff"

    # And the colour model PyFiji names, read off the real object.
    assert meta["rgb.cm.class"].endswith("." + image_plus.DIRECT_COLOR_MODEL)
    assert meta["rgb.cm.masks"] == "ff0000 00ff00 0000ff"
    assert meta["rgb.cm.bits"] == "24"
    # `hasAlpha` false is what makes `Format_RGB32` right and `Format_ARGB32` wrong.
    assert meta["rgb.cm.hasAlpha"] == "false"
    assert ui_canvas.QIMAGE_FORMAT[image_plus.DIRECT_COLOR_MODEL] == QImage.Format_RGB32

    assert meta["float.cm.class"].endswith("." + image_plus.INDEX_COLOR_MODEL)
    assert meta["float.cm.size"] == "256"
    assert meta["float.cm.is_gray_ramp"] == "true"


# ---------------------------------------------------------------------------
# 2. The two whole rasters, pixel for pixel
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("pane,name,image_type,color_model", [
    ("canvas-pixels-rgb.tsv", "rgb.tif", image_plus.COLOR_RGB,
     image_plus.DIRECT_COLOR_MODEL),
    ("canvas-pixels-float.tsv", "float.tif", image_plus.GRAY32,
     image_plus.INDEX_COLOR_MODEL),
])
def test_display_image_matches_ij1s_own_BufferedImage_pixel_for_pixel(
        pane, name, image_type, color_model):
    """4096 pixels each, against what ij1 drew from the same file."""
    meta, want = cps.read_pane(pane)
    imp = opener.open_image(SPECIMENS / name)

    assert imp.image_type == image_type == int(meta["imp.type"])
    assert (imp.width, imp.height) == (int(meta["width"]), int(meta["height"]))
    assert imp.display_range() == (float(meta["ip.min"]), float(meta["ip.max"]))

    pixels, got_model = imp.display_image()
    assert got_model == color_model
    assert meta["cm.class"].endswith("." + color_model)

    got = np.asarray(pixels)
    if color_model == image_plus.DIRECT_COLOR_MODEL:
        assert got.dtype == np.uint32
        # `getRGB` forces the alpha to 0xff whatever the buffer holds, so the raster
        # comparison masks it and the alpha is asserted separately below.
        got = got & 0xFFFFFF
    else:
        assert got.dtype == np.uint8
    assert got.shape == want.shape == (imp.height, imp.width)
    assert np.array_equal(got, want), f"{int((got != want).sum())} of {got.size} differ"


def test_the_packed_alpha_byte_is_0xff_and_no_digest_of_the_reference_could_say_so():
    """`FileOpener.java:120`'s `0xFF000000 | r | g | b`, asserted where it is invisible.

    `BufferedImage.getRGB` forces the top byte to 0xff for a `DirectColorModel` whose
    `hasAlpha()` is false, so **no comparison against the reference can witness what the
    reader packed** — a reader that left it at 0 would pass every raster assertion above.
    Qt ignores it too under `Format_RGB32`, which is the whole reason that constant is the
    right one: `Format_ARGB32` would *blend* it and a zero-alpha image would come out
    invisible, from a buffer that is byte-identical either way.
    """
    imp = opener.open_image(SPECIMENS / "rgb.tif")
    pixels, _ = imp.display_image()
    assert sorted(np.unique(np.asarray(pixels) >> 24)) == [0xFF]

    meta, _ = cps.read_pane("canvas-pixels-env.tsv")
    assert meta["rgb.cm.hasAlpha"] == "false"     # why the reference cannot see it


def test_the_float_range_is_applied_and_could_not_be_the_data_s_extent():
    """**#55's trap, answered by computing the counterfactual rather than trusting one.**

    `float.tif` carries a *saved* display range of 0.5..60.25 over pixels that run
    0..70.875, so the file's window and the data's own extent are two different models
    with two different rasters. Recomputing under the data's extent is what turns "the
    range is applied" into an assertion: it differs in 4047 of 4096 pixels and saturates
    2 where ij1's raster saturates 464.

    A digest — of the drawn buffer or of the source pixels — would agree with either
    model on the *pixels* and could not distinguish them at all. That is exactly what
    #55's `img.px` could not do for Cardio, and the reason this ticket asked for a pixel
    reference in the first place.
    """
    meta, want = cps.read_pane("canvas-pixels-float.tsv")
    lo, hi = float(meta["ip.min"]), float(meta["ip.max"])
    dlo, dhi = float(meta["data.min"]), float(meta["data.max"])
    assert (lo, hi) == (0.5, 60.25)
    assert (dlo, dhi) == (0.0, 70.875)
    assert dlo < lo and hi < dhi, "the window has to sit inside the data to be witnessed"

    imp = opener.open_image(SPECIMENS / "float.tif")
    plane = imp.plane()
    assert (float(plane.min()), float(plane.max())) == (dlo, dhi)

    counterfactual = float_processor.to_display(plane, dlo, dhi)
    assert int((want == 255).sum()) == 464
    assert int((counterfactual == 255).sum()) == 2
    assert int((counterfactual != want).sum()) == 4047

    # And the other candidate: the 16-bit formula, which differs from this one only in
    # `256.0/(max-min+1)` against `255.0/(max-min)`. It is a plausible reuse and it is
    # wrong on nearly every pixel, which is why `float_processor` is its own module.
    sixteen = short_processor.to_display(plane.astype(np.int32), lo, hi)
    assert int((sixteen != want).sum()) > want.size // 2


# ---------------------------------------------------------------------------
# 3. Cardio, at a scale the reference cannot carry whole
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def cardio(cached_sample):
    """The zipped RGB DICOM, fetched if absent. Fails by name, never skips."""
    return opener.open_image(cached_sample(CARDIO))


def test_cardio_draws_one_million_pixels_exactly_as_ij1_does(cardio):
    """The digest for coverage, the probes and bands for where.

    The probes are the **signed** channel differences and not six "brightest channel"
    scores, because any permutation of r/g/b moves at least one signed difference where
    six brightest-channel probes collapse onto the same white pixel and prove nothing.
    `measuring.md`'s rule about scanning to the extremes, applied to what the extremes
    have to be extremes *of*.
    """
    meta, _ = cps.read_pane("canvas-pixels-big.tsv")
    extra = _rows("canvas-pixels-big.tsv")

    assert cardio.image_type == image_plus.COLOR_RGB == int(meta["imp.type"])
    assert (cardio.width, cardio.height) == (1000, 1000)
    assert cardio.display_range() == (0.0, 254.0)      # #55's window, and its truncation

    pixels, color_model = cardio.display_image()
    assert color_model == image_plus.DIRECT_COLOR_MODEL
    px = np.asarray(pixels)
    assert cps.raster_digest(px) == meta["raster.sha256"]

    assert len(extra["probe"]) == 18
    seen = set()
    for name, x, y, want in extra["probe"]:
        x, y = int(x), int(y)
        assert int(px[y, x] & 0xFFFFFF) == int(want, 16), (name, x, y)
        seen.add(int(want, 16))
    # The probe set has to be able to discriminate: six distinct non-grey colours means
    # a channel permutation cannot pass all of them.
    non_grey = {c for c in seen
                if len({(c >> 16) & 0xFF, (c >> 8) & 0xFF, c & 0xFF}) > 1}
    assert len(non_grey) >= 5, sorted(hex(c) for c in non_grey)

    assert len(extra["band"]) == 16
    for y, digest in extra["band"]:
        assert cps.raster_digest(px[int(y)]) == digest, y


def test_the_shown_fiji_and_the_windowless_probe_recorded_the_same_raster(cardio):
    """**Two doors, and for RGB the agreement *is* the finding.**

    `img.px` in `command-effects.tsv` was recorded inside a running Fiji that had opened
    this sample into a window; `raster.sha256` came from `jjs` with no window in the JVM
    at all. Equal — and equal because `ColorProcessor.createImage` draws the pixel array
    itself, so there is no stage between the reader and the screen for the two doors to
    disagree in.

    On the GRAY32 row they would differ by construction: there the drawn buffer is 8-bit
    where the pixels are floats. So this is not a general "the doors agree" check; it is
    the RGB arm's emptiness, measured a third way.
    """
    meta, _ = cps.read_pane("canvas-pixels-big.tsv")
    row = [r for r in cs.effects() if r["label"] == CARDIO]
    assert len(row) == 1
    cell = dict(p.split("=", 1) for p in row[0]["after_a"].split("; ") if "=" in p)

    assert cell["img.lut"] == "direct"            # the DirectColorModel, from the cell
    assert meta["raster.sha256"].startswith(cell["img.px"])
    assert cs.stack_digest(cardio) == cell["img.px"]

    # The GRAY32 half of the same claim: there the two are different quantities.
    imp = opener.open_image(SPECIMENS / "float.tif")
    drawn, _ = imp.display_image()
    assert cps.raster_digest(np.asarray(drawn)) != meta["raster.sha256"]
    assert drawn.dtype == np.uint8 and imp.plane().dtype == np.float32


# ---------------------------------------------------------------------------
# 4. The arithmetic where no specimen reaches
# ---------------------------------------------------------------------------

def test_every_contrived_float_value_draws_what_ij1_draws():
    """175 rows: 25 values at 7 ranges, through the real `FloatProcessor`.

    `float.tif` alone cannot separate this formula from `ShortProcessor`'s convincingly,
    has no NaN, no infinity, and no degenerate range. Each of those is a branch with no
    guard in front of it, so what ij1 does there is a measurement and not a reading:

      * **NaN draws 0**, at all seven ranges, because `value < 0.0` is false for a NaN
        and Java's `(int)` of one is 0.
      * **The collapsed range `(5, 5)`** divides by zero, so `scale` is an infinity;
        `0.0 * Infinity` is NaN, and a pixel *at* the range draws 0 while one above it
        draws 255.
      * **The inverted range `(10, 5)`** has no guard where `ByteProcessor.java:434-435`
        does, so `ivalue` goes negative and `(byte)ivalue` **wraps**: 255.0 draws 50 and
        256.0 draws 255.
    """
    rows = cps.read_table("canvas-pixels-sweep.tsv")
    assert len(rows) == 175
    for r in rows:
        got = int(float_processor.to_display(
            np.array([float(r["value"])], np.float32),
            float(r["ip_min"]), float(r["ip_max"]))[0])
        assert got == int(r["drawn"]), (r["ask_min"], r["ask_max"], r["value"])

    # Each of the three arms named above, spelled out so a reader of the test knows what
    # the 175 rows are covering and a mutant that breaks one is legible.
    def drawn(v, lo, hi):
        return int(float_processor.to_display(np.array([v], np.float32), lo, hi)[0])

    assert drawn(float("nan"), 0.0, 255.0) == 0
    assert drawn(float("inf"), 0.0, 255.0) == 255
    assert drawn(float("-inf"), 0.0, 255.0) == 0
    assert drawn(3.125, 5.0, 5.0) == 0 and drawn(10.0, 5.0, 5.0) == 255
    assert drawn(255.0, 10.0, 5.0) == 50 and drawn(256.0, 10.0, 5.0) == 255
    assert drawn(1.0e30, 10.0, 5.0) == 0        # `(int)` saturates to INT_MIN, low byte 0


def test_java_int_is_the_Java_cast_and_not_numpys():
    """**The three arms of JLS §5.1.3, asserted on the function rather than through it.**

    `to_display` ends in `& 0xFF`, and `INT_MIN` is `-2**31` whose low byte is **0** — so
    through that one caller the NaN arm is *inert*: `np.trunc(nan).astype(int32)` gives
    `INT_MIN` and `INT_MIN & 0xFF` is the same 0 the correct answer gives. A mutation
    found that, and the honest fix is to test the contract this function advertises
    instead of loosening the claim: it says it is Java's cast, the next caller will not
    end in a byte mask, and a float `Z Project` is where that arrives.
    """
    got = float_processor.java_int(
        np.array([float("nan"), float("inf"), float("-inf"),
                  -12494.5, 12494.5, -0.9, 0.9, 1e30, -1e30]))
    assert list(got) == [
        0,                                  # NaN -> 0, not INT_MIN
        float_processor.INT_MAX,            # saturates, does not wrap
        float_processor.INT_MIN,
        -12494, 12494,                      # truncation is toward ZERO, not toward -inf
        0, 0,
        float_processor.INT_MAX, float_processor.INT_MIN,
    ]
    assert (float_processor.INT_MIN, float_processor.INT_MAX) == (-2 ** 31, 2 ** 31 - 1)
    # The inertness itself, stated so it cannot be rediscovered as a surprise.
    assert float_processor.INT_MIN & 0xFF == 0


def test_the_two_float_entry_points_model_a_float_array_and_not_a_double_one():
    """ij1's `pixels` is a `float[]`, so both entry points narrow whatever they are handed.

    Unreachable from any real plane — `image_plus.DTYPE[GRAY32]` is `np.float32`, so every
    caller in the tree is already 32-bit and two mutations widening the coercion survived
    the whole suite. Driven directly rather than deleted, because it is the one line that
    says GRAY32 is 32 bits, and the arithmetic downstream widens to `double` from *there*:
    a model that kept a `double` plane would compute a range and a scale ij1 cannot.

    `1e300` is the discriminating input: float32's largest finite value is about 3.4e38, so
    Java's `(float)` gives `Infinity` — and an infinite `max` makes `scale` zero, which
    draws the whole image 0 rather than saturating it. That is what `with_infinity` in
    `canvas-pixels-nan.tsv` measures on a value ij1 could hold.
    """
    big = np.array([1.0, 1e300], np.float64)     # a dtype no GRAY32 plane has
    assert float_processor.find_min_and_max(big) == (1.0, float("inf"))
    assert list(float_processor.to_display(big, 1.0, float("inf"))) == [0, 0]

    # **`to_display` needs a different input to show it, and finding that took a
    # mutation.** An infinity does not separate the two spellings — `1e300` and `inf`
    # both end up saturating or scaling to zero — so the discriminating value is one
    # that float32 rounds *across* the `+0.5` boundary. `100.49999999` is 1e-8 below a
    # value float32 can hold exactly, so narrowing snaps it up to `100.5` and the sum
    # reaches 101; kept at 64-bit precision the sum is `100.99999999` and truncates to
    # 100. ij1 cannot hold the un-narrowed value at all, which is the point: the
    # narrowing is what makes this function agree with ij1 on inputs ij1's `float[]`
    # could never have carried.
    across = np.array([100.49999999], np.float64)
    assert float(np.float32(across[0])) == 100.5
    assert list(float_processor.to_display(across, 0.0, 255.0)) == [101]

    # The same shape ij1 was measured on, where the infinity is in the pixels already.
    infinite = [r for r in cps.read_table("canvas-pixels-nan.tsv")
                if r["case"] == "with_infinity"]
    assert len(infinite) == 1
    assert infinite[0]["found_max"] == "Infinity"
    assert infinite[0]["drawn"] == "0,0,0,0"

    # And the widening downstream is real: `value` is a Java `double`, so the subtraction
    # and the scaling are done at 64-bit precision over 32-bit samples.
    tiny = np.array([16777216.0, 16777217.0], np.float32)
    assert tiny[0] == tiny[1], "float32 cannot separate these, which is the point"
    assert list(float_processor.to_display(tiny, 0.0, 16777216.0)) == [255, 255]


def test_an_unset_range_on_a_float_image_skips_NaN_through_display_range():
    """The NaN skip **through `ImagePlus`**, which is the arm a real image reaches.

    Every float specimen in the tree carries a *saved* display range, so
    `display_range`'s derived branch is unexercised by any file — and a mutation putting
    it back to `plane.min()/max()` survived the whole suite. A `Z Project` AVG over a
    float stack, or any division, is where a NaN arrives with no range set; the image is
    built here rather than found because no file in evidence has one.

    The consequence of getting it wrong is not subtle: numpy's range is NaN, so the scale
    is NaN and **every** pixel draws 0. The whole window comes up black from one bad
    sample.
    """
    plane = np.array([[1.0, np.nan], [3.0, 4.0]], np.float32)
    imp = image_plus.ImagePlus.from_array("nan", plane,
                                          image_type=image_plus.GRAY32)
    assert not imp.lut.is_set, "the derived branch is the one under test"
    assert imp.display_range() == (1.0, 4.0)
    assert np.isnan(plane.min())               # what numpy would have answered

    drawn, model = imp.display_image()
    assert model == image_plus.INDEX_COLOR_MODEL
    assert drawn.tolist() == [[0, 0], [170, 255]]
    # And the failure the skip prevents, spelled out.
    assert np.all(float_processor.to_display(plane, *(float(plane.min()),
                                                     float(plane.max()))) == 0)


def test_findMinAndMax_skips_NaN_where_numpy_would_propagate_it():
    """The one place `plane.min()` gives a different answer, at four NaN positions.

    One NaN anywhere makes numpy's range NaN, the scale NaN and **every** drawn pixel 0 —
    so a float image with a single bad sample would come up black. ij1 walks forward to
    the first non-NaN, seeds both from it, and every later comparison against a NaN is
    false (`FloatProcessor.java:92-115`).

    An **all**-NaN plane really does leave both at NaN in ij1 too, and draws 0 rather than
    raising. Returned as NaN rather than as an error, because a raise there would be
    PyFiji's rule and not ij1's.
    """
    rows = cps.read_table("canvas-pixels-nan.tsv")
    assert len(rows) == 8
    nan_cases = [r for r in rows if "NaN" in r["pixels"]]
    assert len(nan_cases) == 4

    for r in rows:
        vals = np.array([float(v) for v in r["pixels"].split(",")], np.float32)
        lo, hi = float_processor.find_min_and_max(vals)
        for got, want in zip((lo, hi), (float(r["found_min"]), float(r["found_max"]))):
            assert (np.isnan(got) and np.isnan(want)) or got == want, r["case"]
        drawn = list(map(int, float_processor.to_display(vals, lo, hi)))
        assert drawn == [int(v) for v in r["drawn"].split(",")], r["case"]

    # The divergence, spelled out: what numpy answers and what ij1 answers.
    one_bad = np.array([1.0, np.nan, 3.0, 4.0], np.float32)
    assert np.isnan(one_bad.min())
    assert float_processor.find_min_and_max(one_bad) == (1.0, 4.0)
    assert list(float_processor.to_display(one_bad, *float_processor
                                          .find_min_and_max(one_bad))) == [0, 0, 170, 255]
    assert np.all(float_processor.to_display(one_bad, one_bad.min(), one_bad.max()) == 0)


def test_a_32_bit_images_display_range_quantises_to_float32():
    """The fourth quantisation rule, beside two roundings and a truncation.

    `FloatProcessor.setMinAndMax` is `min = (float)minimum` (`:128-129`), so this is a
    *precision* rule rather than a rounding one — and the only one where an in-range
    argument comes back as an **infinity**. `1.0E40` overflows float32; `16777217` loses
    its last bit to the 24-bit mantissa.
    """
    rows = cps.read_table("canvas-pixels-cast.tsv")
    imp = image_plus.ImagePlus.from_array(
        "cast", np.zeros((2, 2), np.float32), image_type=image_plus.GRAY32)
    moved = 0
    for r in rows:
        ask = (float(r["ask_min"]), float(r["ask_max"]))
        want = (float(r["stored_min"]), float(r["stored_max"]))
        imp.set_display_range(*ask)
        assert imp.display_range() == want, ask
        moved += want != ask
    assert moved == 5, "five of the six ranges move under the cast"

    imp.set_display_range(-1.0e40, 1.0e40)
    assert imp.display_range() == (float("-inf"), float("inf"))
    imp.set_display_range(16777217.0, 16777219.0)
    assert imp.display_range() == (16777216.0, 16777220.0)

    # The three other rules are unchanged, which is what makes this a fourth set and not
    # a replacement: `_store_range` is the one place any of them lives.
    assert image_plus.FLOAT32_RANGE_TYPES == frozenset({image_plus.GRAY32})
    assert image_plus.GRAY32 not in image_plus.INTEGER_RANGE_TYPES
    assert image_plus.GRAY32 not in image_plus.TRUNCATED_RANGE_TYPES


# ---------------------------------------------------------------------------
# 5. Through Qt: the widget, not just the transcription
# ---------------------------------------------------------------------------

def _canvas_for(app, path):
    from pyfiji.ui.main_window import MainWindow
    imp = opener.open_image(path)
    win = MainWindow()
    return win.open_image(imp, show=False), imp


@pytest.mark.parametrize("pane,name,fmt", [
    ("canvas-pixels-rgb.tsv", "rgb.tif", QImage.Format_RGB32),
    ("canvas-pixels-float.tsv", "float.tif", QImage.Format_Grayscale8),
])
def test_the_qt_canvas_draws_ij1s_raster_through_the_widget(
        app, real_fonts, pane, name, fmt):
    """**The pixels as Qt holds them**, which is a different claim from the array.

    Everything above compares `display_image`'s buffer. This goes one step further and
    reads back through `QImage.pixel()`, so the format constant, the stride and the
    endianness are all in the comparison — the three things a correct buffer can still be
    drawn wrongly through. A stride error on a 64-wide image is invisible in the array and
    shears the picture.
    """
    meta, want = cps.read_pane(pane)
    win, imp = _canvas_for(app, SPECIMENS / name)
    qimg = win.canvas._qimg

    assert qimg.format() == fmt
    assert (qimg.width(), qimg.height()) == (imp.width, imp.height)
    # `pixel()` returns 0xffRRGGBB for both formats: Qt expands a grey index into the
    # three equal channels, which is what the `IndexColorModel` grey ramp does too.
    got = np.array([[qimg.pixel(x, y) & 0xFFFFFF for x in range(qimg.width())]
                    for y in range(qimg.height())], np.uint32)
    if fmt == QImage.Format_Grayscale8:
        want = (want.astype(np.uint32) * 0x010101)
    assert np.array_equal(got, want), f"{int((got != want).sum())} of {got.size} differ"


@pytest.mark.parametrize("pane,name", [
    ("canvas-pixels-rgb.tsv", "rgb.tif"),
    ("canvas-pixels-float.tsv", "float.tif"),
])
def test_painting_the_real_canvas_puts_ij1s_raster_on_a_surface(
        app, real_fonts, pane, name):
    """**`paintEvent`, actually run**, which is what the thirty-fifth caution demands.

    Every other assertion in this file — including the one above — reads a buffer or a
    `QImage`, and every window in it is built `show=False`. That is the exact shape the
    new caution names: a substituted layer leaves the assertions complete about
    everything they cover and silent about the layer nobody ran. A canvas whose
    `paintEvent` raised, or whose `drawImage` source rectangle were wrong, would pass all
    of them.

    `QWidget.render` runs the real `paintEvent` against an off-screen `QPixmap`, so the
    paint path executes with nothing on anyone's screen — and the result is what the
    widget would have put on the surface, including `self.src`, the magnification and the
    zoom-indicator branch. At 1.0 with no ROI it should be ij1's raster exactly.
    """
    meta, want = cps.read_pane(pane)
    win, imp = _canvas_for(app, SPECIMENS / name)
    canvas = win.canvas
    canvas.fit(imp.width, imp.height)

    pixmap = QPixmap(imp.width, imp.height)
    pixmap.fill(QColor(255, 0, 255))         # magenta, so an unpainted pixel is obvious
    canvas.render(pixmap)                    # <- the real paintEvent
    painted = pixmap.toImage()

    assert (painted.width(), painted.height()) == (imp.width, imp.height)
    got = np.array([[painted.pixel(x, y) & 0xFFFFFF for x in range(imp.width)]
                    for y in range(imp.height)], np.uint32)
    if meta["cm.class"].endswith("IndexColorModel"):
        want = want.astype(np.uint32) * 0x010101
    assert not np.any(got == 0xFF00FF), "the pre-fill survived: paintEvent covered nothing"
    assert np.array_equal(got, want), f"{int((got != want).sum())} of {got.size} differ"


def test_the_qimage_format_is_a_two_row_table_over_ij1s_own_colour_models(
        app, real_fonts):
    """One row per `ColorModel` ij1 hands over, and every built type lands on one.

    The point of the table rather than a branch: the four built types produce exactly two
    formats, because ij1 produces exactly two colour models. RGB is four bytes per pixel
    where the other three are one, so this is the line of code that made a colour image
    drawable at all.
    """
    assert set(ui_canvas.QIMAGE_FORMAT) == {image_plus.INDEX_COLOR_MODEL,
                                            image_plus.DIRECT_COLOR_MODEL}
    cases = {
        "rgb.tif": (image_plus.COLOR_RGB, QImage.Format_RGB32, 4),
        "float.tif": (image_plus.GRAY32, QImage.Format_Grayscale8, 1),
        "single.tif": (image_plus.GRAY16, QImage.Format_Grayscale8, 1),
    }
    for name, (image_type, fmt, itemsize) in cases.items():
        win, imp = _canvas_for(app, SPECIMENS / name)
        assert imp.image_type == image_type
        assert win.canvas._qimg.format() == fmt
        assert win.canvas._disp.itemsize == itemsize
        assert win.canvas._qimg.bytesPerLine() == imp.width * itemsize


def test_converting_an_rgb_image_to_8_bit_moves_the_format_and_not_just_the_bytes(
        app, real_fonts):
    """`Image ▸ Type ▸ 8-bit` takes the buffer from 4 bytes per pixel to 1.

    Which is why `_rebuild` builds a fresh `QImage` from the colour model every time
    instead of reconfiguring one in place: a canvas that kept the format across a
    conversion would read a 1-byte buffer as 4-byte pixels and draw a quarter-width
    picture out of garbage. The one place a *type* change reaches the widget, and #29's
    `refresh_pixels` is the seam it comes through.
    """
    win, imp = _canvas_for(app, SPECIMENS / "rgb.tif")
    assert win.canvas._qimg.format() == QImage.Format_RGB32

    conv = converter.Converter()
    conv.imp = imp                               # `Converter.run` reads the current image
    conv.convert("8-bit")
    win.canvas.refresh_pixels()

    assert imp.image_type == image_plus.GRAY8
    assert win.canvas._qimg.format() == QImage.Format_Grayscale8
    assert win.canvas._disp.itemsize == 1
    assert win.canvas._qimg.bytesPerLine() == imp.width


# ---------------------------------------------------------------------------
# 6. Both doors
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("name", ["rgb.tif", "float.tif"])
def test_the_open_door_puts_a_real_window_on_both_types(
        app, real_fonts, name):
    """`python -m pyfiji --open <file>`'s own two lines, for the two new types.

    The window is asserted and not merely the absence of an exception: the failure this
    replaces was a `NotImplementedError` out of `MainWindow.open_image`, so a test that
    only opened the *image* would have passed throughout.
    """
    win, imp = _canvas_for(app, SPECIMENS / name)
    assert win is not None
    assert win.canvas.iw == imp.width and win.canvas.ih == imp.height
    assert win.canvas._qimg.format() in set(ui_canvas.QIMAGE_FORMAT.values())
    # The window sized itself around the canvas, which is what "on screen" means here.
    assert win.size().width() >= imp.width


def test_the_open_door_puts_cardio_itself_on_screen(app, real_fonts, cached_sample):
    """**The named specimen through the named door**, which the parametrisation above is
    not: it uses `rgb.tif`, and criterion 3 says *"`Cardio (RGB DICOM)` opens into a real
    Qt window through both doors"*. The drop door is covered in
    `test_drag_and_drop.py`; this is `--open`, on the file the criterion names, at
    1000x1000 rather than 64x64.
    """
    from pyfiji.ui.main_window import MainWindow

    meta, _ = cps.read_pane("canvas-pixels-big.tsv")
    imp = opener.open_image(cached_sample(CARDIO))
    win = MainWindow().open_image(imp, show=False)

    assert win is not None
    assert (win.canvas.iw, win.canvas.ih) == (1000, 1000)
    assert win.canvas._qimg.format() == QImage.Format_RGB32
    assert cps.raster_digest(win.canvas._disp) == meta["raster.sha256"]
    # A 1000 px image on a 1440 px screen zooms out, so the window is smaller than the
    # image and the magnification is what carries it — `ImageWindow`'s own rule, and the
    # reason this cannot assert `size().width() >= imp.width` the way the 64 px ones do.
    assert 0 < win.canvas.mag <= 1.0


def test_the_float_specimens_display_range_was_recorded_by_a_running_fiji_too(
        app, real_fonts):
    """**A second door for the one number the GRAY32 raster depends on.**

    The RGB side has two independent doors on the raster itself (§3). The float side
    cannot: the drawn buffer is 8-bit where the pixels are floats, so no effect-reference
    cell is the same quantity. What it *can* have a second door on is the **display
    range**, which is the only input the arithmetic takes beyond the pixels — and
    `tiff-reference.tsv` has it, written by `tools/tiff_reference.js` inside a **running
    Fiji** a ticket earlier and for an unrelated purpose:

        float   imp range   0.5..60.25

    So the range is not read off the same probe that computed the bytes. What stays
    single-door is the 4096 drawn bytes themselves, and `canvas-pixels.md` §9 says so.
    """
    rows = {}
    with (WAYFINDER / "tiff-reference.tsv").open(encoding="utf-8") as fh:
        for rec in csv.reader(fh, delimiter="\t"):
            if len(rec) == 3 and rec[0] == "float":
                rows[rec[1]] = rec[2]
    assert rows["imp range"] == "0.5..60.25"
    assert rows["fi.width x height"] == "64x64"
    # `fi.displayRanges` is null: the range comes from the ImageJ info header's
    # `min=`/`max=` lines, not from tag 50838, so the two doors read different bytes.
    assert rows["fi.displayRanges"] == "(null)"

    meta, _ = cps.read_pane("canvas-pixels-float.tsv")
    assert (float(meta["ip.min"]), float(meta["ip.max"])) == (0.5, 60.25)
    imp = opener.open_image(SPECIMENS / "float.tif")
    assert imp.display_range() == (0.5, 60.25)
