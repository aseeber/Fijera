"""`Stack.set_voxel`'s scalar fast path against `coerce`, bit for bit.

Offline: no Fiji, no Qt. `coerce` is the array spelling of `ImageStack.java:426-455`;
`set_voxel` writes one scalar through plain Python arithmetic, and the two must never
disagree on a single bit.
"""
from __future__ import annotations

import math

import numpy as np
import pytest

from pyfiji.ij1 import image_stack

EDGES = [
    float("nan"), float("inf"), float("-inf"), 0.0, -0.0, -0.5, 0.5,
    0.5 - 2 ** -54, 0.49999999999999994, 127.5, 254.5, 255.0, 255.5, 65535.0,
    65535.5, 65534.5, -1.0, -0.1, 0.1, 1.5, 2.5, 256.0, 1000.7,
    -2.0 ** 31, -2.0 ** 31 - 1, 2.0 ** 31 - 1, 2.0 ** 31, 2.0 ** 31 - 0.5,
    -2.0 ** 31 + 0.5, 4294967295.0, 1e20, -1e20, 1e30, -1e30, 1e40, -1e40,
    3.4028234663852886e38, 3.4028235677973366e38, 1.5e-45, 1e-50,
]


def _write(bits: int, value) -> np.ndarray:
    stack = image_stack.create(2, 2, 1, bits)
    stack.set_voxel(1, 1, 0, value)
    return stack.slices[0]


def _expected(bits: int, value) -> np.ndarray:
    plane = image_stack.create(2, 2, 1, bits).slices[0].copy()
    with np.errstate(all="ignore"):
        plane[1, 1] = image_stack.coerce(value, bits)
    return plane


def _same_bits(a: np.ndarray, b: np.ndarray) -> None:
    assert a.dtype == b.dtype
    assert a.tobytes() == b.tobytes()


@pytest.mark.parametrize("bits", [8, 16, 24, 32])
@pytest.mark.parametrize("value", EDGES, ids=repr)
def test_set_voxel_matches_coerce_on_edges(bits, value):
    with np.errstate(all="ignore"):
        got = _write(bits, value)
    _same_bits(got, _expected(bits, value))


@pytest.mark.parametrize("bits", [8, 16, 24, 32])
@pytest.mark.parametrize("make", [np.float32, np.float64, np.int64, np.int32,
                                  np.uint8, int, bool])
def test_set_voxel_matches_coerce_on_scalar_types(bits, make):
    for raw in (0, 1, 7, 100, 255):
        value = make(raw)
        _same_bits(_write(bits, value), _expected(bits, value))


@pytest.mark.parametrize("bits", [8, 16, 24, 32])
def test_set_voxel_matches_coerce_on_random_values(bits):
    rng = np.random.default_rng(62)
    values = np.concatenate([
        rng.uniform(-300.0, 70000.0, 400),
        rng.normal(0.0, 1e10, 200),
        rng.integers(-300, 70000, 200) + 0.5,
    ])
    for value in values:
        with np.errstate(all="ignore"):
            _same_bits(_write(bits, float(value)), _expected(bits, float(value)))


def test_eight_bit_rounding_is_add_half_and_truncate():
    assert _write(8, 254.5)[1, 1] == 255
    assert _write(8, 127.5)[1, 1] == 128
    assert _write(8, 255.5)[1, 1] == 255
    assert _write(8, 0.49999999999999994)[1, 1] == 1  # 0.5 - 1 ULP + 0.5 == 1.0
    assert _write(8, -0.5)[1, 1] == 0
    assert _write(8, -0.0)[1, 1] == 0
    assert _write(8, float("nan"))[1, 1] == 0


def test_sixteen_bit_clamps_at_its_own_ceiling():
    assert _write(16, 255.5)[1, 1] == 256
    assert _write(16, 65535.5)[1, 1] == 65535
    assert _write(16, float("inf"))[1, 1] == 65535
    assert _write(16, float("-inf"))[1, 1] == 0
    assert _write(16, float("nan"))[1, 1] == 0


def test_rgb_is_a_truncating_saturating_int_cast():
    assert _write(24, float("nan"))[1, 1] == 0
    assert _write(24, float("inf"))[1, 1] == 0x7FFFFFFF
    assert _write(24, float("-inf"))[1, 1] == 0x80000000
    assert _write(24, 2.0 ** 31)[1, 1] == 0x7FFFFFFF
    assert _write(24, -2.0 ** 31 - 1)[1, 1] == 0x80000000
    assert _write(24, -1.9)[1, 1] == 0xFFFFFFFF
    assert _write(24, 1.9)[1, 1] == 1


def test_float_keeps_nan_payload_and_infinities_and_negatives():
    plane = _write(32, float("nan"))
    expected = _expected(32, float("nan"))
    assert plane.view(np.uint32)[1, 1] == expected.view(np.uint32)[1, 1]
    assert math.isnan(float(plane[1, 1]))
    assert _write(32, float("inf"))[1, 1] == np.inf
    assert _write(32, -3.25)[1, 1] == np.float32(-3.25)
    assert _write(32, -0.0).view(np.uint32)[1, 1] == 0x80000000
    with np.errstate(all="ignore"):
        assert _write(32, 1e40)[1, 1] == np.inf


@pytest.mark.parametrize("bits", [8, 16, 24, 32])
def test_coerce_keeps_its_dtype_for_a_scalar(bits):
    out = image_stack.coerce(3.0, bits)
    assert out.dtype == image_stack.DTYPE[bits]


@pytest.mark.parametrize("bits", [8, 16, 24, 32])
def test_out_of_bounds_write_is_dropped(bits):
    stack = image_stack.create(2, 2, 1, bits)
    before = stack.slices[0].tobytes()
    for x, y, z in ((2, 0, 0), (0, 2, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1)):
        stack.set_voxel(x, y, z, 9.0)
    assert stack.slices[0].tobytes() == before
