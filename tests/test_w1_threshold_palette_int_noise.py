"""Two refusals retired: `ThresholdToSelection` over `COLOR_256`, and `fillNoiseInt`.

Both stood on a claim about ij1 that turned out to be about something *else* than the arm
they guarded:

  * `_values` refused `COLOR_256` beside `COLOR_RGB`, but `setup:420`'s `DOES_8G` **admits**
    an indexed-colour 8-bit image and `ByteProcessor.getf` (`ByteProcessor.java:266-268`) is
    `pixels[i]&0xff` whatever colour model the processor carries. The palette is a display
    table this line never reads, so a `COLOR_256` plane and a `GRAY8` plane with the same
    bytes trace to the same selection — asserted below by tracing both.
  * `createIntImage`'s noise arm refused because `fillNoiseInt` builds `new Random()`
    (`NewImage.java:266`), which no `setRandomSeed` can reach. True, and it is a fact about
    the *seed*: the draw count, the `std` and the `(int)` narrowing are fixed arithmetic. So
    `fill_noise_int` takes a test-only `seed` and is pinned here, draw for draw, against the
    `java.util.Random` gaussians `docs/wayfinder/new-image-reference.tsv`'s `random` group
    measured under the bundled JRE — a Java-measured oracle, used because this desktop has
    no `jjs` on `PATH` and `C:\\Utility\\Fiji.app` is out of bounds for this worktree.
"""
from __future__ import annotations

import pathlib
import struct
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import new_image_survey as ns                                      # noqa: E402

from pyfiji.ij1 import float_processor, image_plus, image_stack     # noqa: E402
from pyfiji.ij1 import new_image, threshold_to_selection            # noqa: E402
from pyfiji.ij1.image_processor import Plane                        # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                     # noqa: E402

REF = ns.read_rows(ns.REFERENCE)

#: `NewImage.java:268`, spelled out rather than imported so that a change to the constant in
#: `new_image` has to come past this line.
STD = (2147483647.0 - -2147483648.0) * 0.12


def _gaussians(seed: int) -> list[float]:
    """The twelve `nextGaussian()` values `java.util.Random(seed)` gives, from the reference.

    Stored as big-endian IEEE-754 bit patterns, so the comparison is exact rather than within
    a tolerance — a tolerance would hide precisely the `StrictMath.log` divergence that
    `strict_math` exists to prevent.
    """
    row = [r for r in REF
           if r["door"] == "java.util.Random" and r["seed"] == str(seed)]
    assert len(row) == 1, seed
    return [struct.unpack(">d", bytes.fromhex(h))[0]
            for h in row[0]["out_md5"].split(",")]


def _specimen(image_type) -> Plane:
    """A 6x6 plane with a solid 3x3 block in it, as `uint8` under whichever type is asked.

    The block is off-centre so that a transposed trace would not agree by symmetry.
    """
    pixels = np.zeros((6, 6), dtype=np.uint8)
    pixels[1:4, 2:5] = 200
    return Plane(pixels, image_type)


def test_a_palette_plane_traces_exactly_what_the_same_bytes_trace_as_grey():
    """`COLOR_256` is a `ByteProcessor`, so `getf` is `&0xff` and `DOES_8G` admits it.

    The two selections are compared by polygon rather than by identity: a `COLOR_256` plane
    that reached a *different* code path and happened to produce a roi would still fail here.
    """
    grey = threshold_to_selection.convert(_specimen(image_plus.GRAY8), 128, 255)
    palette = threshold_to_selection.convert(_specimen(image_plus.COLOR_256), 128, 255)
    assert grey is not None and palette is not None
    assert (palette.x, palette.y, palette.width, palette.height) == (2, 1, 3, 3)
    assert ((palette.x, palette.y, palette.width, palette.height)
            == (grey.x, grey.y, grey.width, grey.height))
    assert palette.type == grey.type
    assert ([list(part) for part in palette.float_polygon()]
            == [list(part) for part in grey.float_polygon()])


def test_only_the_packed_processor_still_refuses_and_it_names_the_flags():
    """`DOES_RGB` is absent from `setup:420`, so `PlugInFilterRunner` never offers RGB.

    The message had to lose its `COLOR_256` half with the arm: a refusal that names a type it
    no longer refuses is a false statement in the one place a reader trusts.
    """
    rgb = Plane(np.zeros((4, 4), dtype=np.uint32), image_plus.COLOR_RGB)
    with pytest.raises(NotTranscribed) as caught:
        threshold_to_selection.convert(rgb, 0, 255)
    assert "COLOR_RGB" in str(caught.value)
    assert "COLOR_256" not in str(caught.value)
    assert "COLOR_256" not in threshold_to_selection._values.__doc__.split(
        "**`COLOR_RGB` still raises**")[1]


def test_fill_noise_int_is_the_java_stream_times_the_std_truncated():
    """`:266-270`, pinned draw for draw against the measured `java.util.Random` gaussians.

    Four seeds rather than one, because a single seed cannot show the sign: `(int)` truncates
    **toward zero**, so a negative draw rounds up where `floor` would round down, and only a
    row carrying both signs separates the two.
    """
    for seed in (0, 1, 1234, 123456789):
        expected = [int(np.trunc(g * STD)) for g in _gaussians(seed)]
        got = new_image.fill_noise_int(4, 3, seed=seed)
        assert got.dtype == np.int32
        assert got.shape == (3, 4)
        assert got.ravel().tolist() == expected, seed
        assert min(expected) < 0 < max(expected), seed


def test_the_std_is_the_whole_signed_span_and_not_the_distance_between_the_ends():
    """`((double)MAX - (double)MIN)*0.12` is `4294967295.0*0.12` (`:268`).

    Both ends are widened **before** the subtraction, so the span is `2**32-1` and not
    `2**32`, and an int subtraction would have overflowed to `-1`. One part in four billion
    separates the two spellings, which is below a float's nose and above a double's.
    """
    assert STD == 4294967295.0 * 0.12
    assert STD != 4294967296.0 * 0.12
    assert new_image.fill_noise_int(1, 1, seed=1234).ravel()[0] == int(
        np.trunc(_gaussians(1234)[0] * STD))


def test_the_cast_saturates_and_maps_nan_rather_than_wrapping():
    """`(int)` on a `double` is JLS 5.1.3, which `astype(np.int32)` is not.

    A gaussian past ±4.1665 overflows `int` — about one pixel in thirty thousand, so a 1024²
    noise plane sees it some thirty times and a 4x3 test never does. The arm is
    `float_processor.java_int`'s and it is asserted on the exact products this caller forms.
    """
    extreme = np.array([5.0 * STD, -5.0 * STD, float("nan"), -0.9 * STD], dtype=np.float64)
    assert float_processor.java_int(extreme).tolist() == [
        2147483647, -2147483648, 0, int(np.trunc(-0.9 * STD))]


def test_create_int_image_fills_noise_and_keeps_the_signed_int_flag():
    """`:236-238` — the fill writes the plane and `new Random()` makes two calls disagree.

    `uint32` is the storage and the values are read back through a `view(np.int32)`, which is
    what `IntProcessor` means here: the same four bytes, signed.
    """
    imp = new_image.create_int_image("n", 40, 30, 1, new_image.FILL_NOISE)
    signed = np.asarray(imp.processor().pixels).view(np.int32)
    assert signed.shape == (30, 40)
    assert imp.signed_int is True
    assert signed.min() < 0 < signed.max()
    # Unseeded, so two calls differ — the `UNSEEDABLE` note in the reference's `signed` group
    # is this, and it stays true now that the arithmetic is built.
    again = np.asarray(
        new_image.create_int_image("n", 40, 30, 1, new_image.FILL_NOISE)
        .processor().pixels).view(np.int32)
    assert not np.array_equal(signed, again)


def test_the_stack_noise_arm_draws_a_fresh_plane_for_every_slice():
    """`createStack:101-102`'s `IntProcessor` half, reached through `create_image`.

    Slice 1 comes from `createIntImage`'s own plane and slices 2+ from `_noise_for`, so a
    stack whose later slices were all zero — the shape of a half-wired arm — fails here.
    """
    imp = new_image.create_image("n", 20, 10, 3, 24,
                                 new_image.FILL_NOISE | new_image.SIGNED_INT)
    stack = image_stack.stack_of(imp)
    assert stack.size() == 3
    assert stack.signed_int is True
    planes = [np.asarray(stack.get_pixels(i)).view(np.int32) for i in (1, 2, 3)]
    for plane in planes:
        assert plane.shape == (10, 20)
        assert plane.min() < 0 < plane.max()
    assert not np.array_equal(planes[0], planes[1])
    assert not np.array_equal(planes[1], planes[2])


def test_neither_module_still_carries_the_retired_refusal():
    """The messages are gone from the source, not merely unreachable.

    A `NotTranscribed` left in a branch nothing calls reads as coverage to the next tool that
    counts refusing defs, so both strings are asserted absent at the file level.
    """
    root = pathlib.Path(__file__).resolve().parent.parent / "src" / "pyfiji" / "ij1"
    ni = (root / "new_image.py").read_text(encoding="utf-8")
    assert "fillNoiseInt (:265-271) builds its own" not in ni
    assert "createStack's IntProcessor noise arm" not in ni
    tts = (root / "threshold_to_selection.py").read_text(encoding="utf-8")
    assert "packed or palette processor" not in tts
