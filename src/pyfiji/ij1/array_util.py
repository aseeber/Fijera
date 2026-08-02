"""TRANSCRIPTION — ij/util/ArrayUtil.java, the six statistics behind every 3D filter.

`StackProcessor.filter3D` gathers one voxel's neighbourhood into an `ArrayUtil` and then
calls **exactly one** of these per voxel (`StackProcessor.java:292-311`). So this file is
the whole arithmetic of `Process ▸ Filters ▸ Mean 3D...` and its four siblings, and
`docs/wayfinder/filters3d-reference.tsv`'s `stats` group measures all six directly rather
than only through a filtered stack.

`size` IS NOT `len(values)`, AND THAT IS THE CLASS'S ONE STRUCTURAL IDEA
=======================================================================

`ArrayUtil` keeps a `size` beside its array and every statistic reads `size` while
ignoring the tail (`:8-10, 54-58`). `getNeighborhood` is what makes them differ: it
allocates `new ArrayUtil(nbval)` for the *whole* kernel and then `setSize(index)` down to
however many voxels were in bounds (`StackProcessor.java:345, 365`). So **every edge voxel
of every stack** — and every voxel of a one-slice stack — arrives here with a tail of
uninitialised zeros that must not be counted.

That is also the answer to the plugin's own FIXME about edge slices, and it is worth
stating as arithmetic rather than as a policy: ij1 does not pad, mirror or extend. It
**shrinks the neighbourhood** and divides by the smaller count. The first and last frames
of a movie are therefore averaged over fewer frames than the middle, and a
`scipy.ndimage.uniform_filter1d` with any `mode=` would be a different filter — `nearest`
repeats the edge frame, `reflect` mirrors it, `constant` pulls toward zero, and none of
them changes the divisor.

`sort()` TAKES A DIFFERENT BRANCH WHEN size < len(values)
=========================================================

`:76-83` copies the head out, sorts the copy, and copies it back — so the tail keeps
whatever was in it. The `tail` and `tail4` rows of the reference are that branch. Nothing
in ij1 observes the difference, because `filter3D` calls one statistic per voxel and
throws the `ArrayUtil` away; it is transcribed because the branch is there and because
`medianSort` is the one statistic that **mutates its input**.

WHAT THE PRECISION REGIME ACTUALLY IS, PER STATISTIC
====================================================

Four different regimes in one 150-line file, and getting any of them "sensibly" wrong
changes pixels:

    getMean       `double total` accumulating **float** samples (`:55-57`). Each sample
                  is exact in float64, so only the running sum rounds — and it rounds in
                  ij1's order, which is the kernel's k/j/i scan order.
    getVariance   `total` the same, but `total2 += values[i]*values[i]` is a **float32**
                  multiply before it reaches the float64 accumulator (`:135`). At 1e7 a
                  float32 square is wrong by about 1e7 while `total*total/size` is exact,
                  so `(total2 - total*total/size)/(size-1)` returns **-1046224** for
                  three voxels whose true variance is 1/3. Measured. A transcription that
                  squared in float64 would be more accurate and wrong.
    medianSort    sorts **float32** in Java's total order and, for an even count, returns
                  `0.5f * (a + b)` — a float32 add and a float32 multiply, widened to
                  double only on the way out (`:69`).
    getMinimum    `double min = values[0]` and then `values[i] < min` (`:104-110`). The
    getMaximum    seed is what makes NaN positional: a NaN at index 0 wins outright
                  because nothing compares `<` to it, and a NaN anywhere else is skipped.
                  Both halves are reference rows (`nanfirst`, `nanmid`).

`isMaximum` is not a statistic but a predicate, and only `MAXLOCAL` reaches it. It walks
while `values[i] <= val` and returns whether it reached the end (`:86-95`), so it is
`all(v <= val)` — and a NaN anywhere makes it false.

ONE HOME PER RULE, AND THE SHAPE THAT BUYS IT
=============================================

`filter3D` needs these six over a whole row band at once and the reference's `stats` group
needs them over one array. Writing both would be two spellings of one rule, which
`CONTEXT.md` names as how they drift — so the functions below take `values` of shape
`(n, *rest)` with `size` broadcastable to `rest`, and `ArrayUtil` is a thin object over
`rest == (1,)`. The accumulation loops are over **n**, which is ij1's own loop; the
vectorisation is over the pixels, which ij1 gets from `filter3D`'s `x`/`y` loops. So per
element the order of operations is ij1's exactly.
"""
from __future__ import annotations

import numpy as np

#: A float32's sign bit, and the only thing the total-order mapping in `_sort_keys` needs
#: to test.
_SIGN = np.uint32(0x80000000)


def _sort_keys(values: np.ndarray, valid: np.ndarray) -> np.ndarray:
    """Sort keys that put `values` in `Arrays.sort(float[])` order, invalid entries last.

    Java sorts float arrays in **total** order rather than in `<` order: `-0.0` before
    `0.0`, and every NaN last whatever its sign or payload.
    `DualPivotQuicksort.sort(float[])` gets there in three steps — count the NaNs and swap
    them to the end, sort the rest, then rewrite the run of zeros as `-0.0`s followed by
    `0.0`s — and the mapping below is the same order in one expression: flip the sign bit
    for a positive float, invert every bit for a negative one.

    **NaN needs its own arm** rather than falling out of that mapping, because a
    *negative* NaN's bits invert to a very small key and would sort **first**, where
    `Float.compare` canonicalises every NaN to `0x7fc00000` and puts them all last.

    Returns `uint64` because the valid band needs all 32 bits and the padding needs a
    value above every one of them.

    **Ties among NaNs are left to the sort's stability**, and that is a residue rather
    than a transcription: Java's NaN pass swaps each NaN with the last non-NaN element, so
    the relative order of two NaNs is whatever the swap loop produced and not their
    original order. It is unobservable unless a single voxel's neighbourhood holds **two**
    NaNs *and* the median index lands among them; no specimen in
    `filters3d-reference.tsv` reaches it, and `docs/wayfinder/filters3d.md` §7 records it
    as unmeasured rather than as agreeing.
    """
    bits = np.ascontiguousarray(values, dtype=np.float32).view(np.uint32)
    key = np.where(bits & _SIGN, ~bits, bits | _SIGN).astype(np.uint64)
    # Every NaN, either sign, to the top of the valid band — `Float.compare`'s
    # canonicalisation of `0x7fc00000`.
    key = np.where((bits & np.uint32(0x7FFFFFFF)) > np.uint32(0x7F800000),
                   np.uint64(0xFFFFFFFF), key)
    return np.where(valid, key, np.uint64(0x100000000))


def _valid(n: int, size: np.ndarray) -> np.ndarray:
    """`i < size` for every `i` in `range(n)`, shaped `(n, *size.shape)`.

    ij1's loops are all `for (int i=0; i<size; i++)`, so the *first* `size` entries are
    the neighbourhood and the rest is the tail `getNeighborhood` never wrote.
    """
    idx = np.arange(n).reshape((n,) + (1,) * size.ndim)
    return idx < size


def get_mean(values: np.ndarray, size: np.ndarray) -> np.ndarray:
    """getMean, ArrayUtil.java:53-58 — `double total` over float samples, `/size`.

    `np.add(..., where=)` rather than adding a masked `0.0`, because `0.0 + -0.0` is
    `0.0` and the `zeros` reference row is exactly a `-0.0` that has to survive being
    the only sample.
    """
    values = np.asarray(values)
    total = np.zeros(values.shape[1:], dtype=np.float64)
    valid = _valid(values.shape[0], np.asarray(size))
    # `invalid="ignore"` because `inf + -inf` is a case with a reference row
    # (`infs32`), not an error: it mints this platform's own NaN, `0xfff8000000000000`.
    with np.errstate(invalid="ignore"):
        for i in range(values.shape[0]):                    # :55-56
            np.add(total, values[i], out=total, where=valid[i])
    with np.errstate(divide="ignore", invalid="ignore"):
        return total / np.asarray(size, dtype=np.float64)   # :57


def get_variance(values: np.ndarray, size: np.ndarray) -> np.ndarray:
    """getVariance, ArrayUtil.java:128-146 — and the float32 square is the finding.

    `total2 += values[i] * values[i]` multiplies two **floats**, so the square is rounded
    to float32 before the float64 accumulator ever sees it (`:135`). At 1e7 that is an
    error of about 1e7 per term against a `total*total/size` computed exactly, and the
    difference of two such numbers is the answer. `wide32`'s variance comes back negative
    because of this line and nothing else.
    """
    values = np.asarray(values)
    size = np.asarray(size)
    total = np.zeros(values.shape[1:], dtype=np.float64)
    total2 = np.zeros(values.shape[1:], dtype=np.float64)
    valid = _valid(values.shape[0], size)
    with np.errstate(over="ignore", invalid="ignore"):
        for i in range(values.shape[0]):                    # :133-136
            np.add(total, values[i], out=total, where=valid[i])
            square = np.float32(values[i]) * np.float32(values[i])   # :135, float32
            np.add(total2, square, out=total2, where=valid[i])
    n = size.astype(np.float64)
    with np.errstate(divide="ignore", invalid="ignore"):
        var = (total2 - (total * total / n)) / (n - 1.0)     # :141
    # :129-131 — `if (size == 1) return 0;`, ahead of the arithmetic. Computed and then
    # overwritten rather than branched around, because `size` is per pixel here.
    return np.where(size == 1, 0.0, var)


def get_minimum(values: np.ndarray, size: np.ndarray) -> np.ndarray:
    """getMinimum, ArrayUtil.java:100-110 — seeded from `values[0]`, so NaN is positional.

    `double min = values[0]` and then `if (values[i] < min)`. A NaN at index 0 is never
    replaced, because nothing compares `<` to it; a NaN anywhere else never replaces
    anything, for the same reason. Both are reference rows.
    """
    return _extremum(values, size, np.less)


def get_maximum(values: np.ndarray, size: np.ndarray) -> np.ndarray:
    """getMaximum, ArrayUtil.java:116-126 — `values[0]` and `>`, the mirror of the above."""
    return _extremum(values, size, np.greater)


def _extremum(values, size, better) -> np.ndarray:
    values = np.asarray(values)
    valid = _valid(values.shape[0], np.asarray(size))
    best = values[0].astype(np.float64)                     # :101 / :117
    for i in range(1, values.shape[0]):                     # :102 / :118
        take = valid[i] & better(values[i], best)           # :103 / :119
        best = np.where(take, values[i], best)
    return best


def is_maximum(values: np.ndarray, size: np.ndarray, value) -> np.ndarray:
    """isMaximum, ArrayUtil.java:86-95 — only `MAXLOCAL` reaches it.

    `while (i<size && values[i]<=val) i++;` then `return i>=size`, which is *"the walk
    never stopped early"* — so it is `all(v <= val)` over the valid entries, and a NaN
    anywhere makes it false because `NaN <= val` is false.
    """
    values = np.asarray(values)
    valid = _valid(values.shape[0], np.asarray(size))
    ok = np.ones(values.shape[1:], dtype=bool)
    for i in range(values.shape[0]):
        ok &= ~valid[i] | (values[i] <= value)
    return ok


def median_sort(values: np.ndarray, size: np.ndarray) -> np.ndarray:
    """medianSort, ArrayUtil.java:64-72 — sorts in place, then the middle or the pair.

    Two things a reading gets wrong. The sort is Java's **total** order, so `-0.0` comes
    before `0.0` and every NaN goes last (`_sort_keys`). And the even case is
    `0.5f * (values[size/2 - 1] + values[size/2])` — a float32 add and a float32
    multiply, widened to double only on the way out — so it is not the float64 mean of
    the middle pair.

    **In place, like ij1's**, which matters only for a caller that reads the array
    afterwards. `filter3D` calls one statistic per voxel and drops the `ArrayUtil`, so
    nothing in ij1 does; the mutation is here because `sort()` has a branch on
    `size < values.length` and a transcription that returned a sorted copy would hide it.
    """
    values = np.asarray(values)
    size = np.asarray(size)
    valid = _valid(values.shape[0], size)
    order = np.argsort(_sort_keys(values, valid), axis=0, kind="stable")
    ranked = np.take_along_axis(values, order, axis=0)
    # `sort()` writes the sorted head back over the first `size` entries and leaves the
    # tail (`:76-83`). The padding sorted last, so `ranked` already has that shape — copy
    # it back only where it is the head.
    np.copyto(values, ranked, where=valid)

    half = size // 2
    lower = np.maximum(half - 1, 0)
    hi = np.take_along_axis(values, np.broadcast_to(half, values.shape[1:])[None],
                            axis=0)[0]
    lo = np.take_along_axis(values, np.broadcast_to(lower, values.shape[1:])[None],
                            axis=0)[0]
    even = np.float32(0.5) * (np.float32(lo) + np.float32(hi))      # :71, all float32
    return np.where(size % 2 == 1, hi.astype(np.float64),
                    even.astype(np.float64))                        # :68-71


class ArrayUtil:
    """One neighbourhood, the way ij1 hands it to a statistic.

    A thin object over the functions above with `rest == (1,)`, so that the reference's
    `stats` group and `filter3D` cannot disagree about what a mean is. `getNeighborhood`
    is what constructs one in ij1; PyFiji's `stack_processor` builds a whole row band at
    once and calls the functions directly, so this class exists for the reference, for
    the tests, and for anything that wants one array's answer.
    """

    def __init__(self, data):
        """`ArrayUtil(float[] data)`, ArrayUtil.java:28-32 — `size = data.length`.

        The other constructor, `ArrayUtil(int size)` (`:19-23`), allocates zeros; that is
        the one `getNeighborhood` uses, and `Stack`-side code reaches the same state by
        passing a zero array.
        """
        self.values = np.ascontiguousarray(data, dtype=np.float32)
        self.size = int(self.values.size)
        self.sorted = False

    def set_size(self, size: int) -> None:
        """setSize, ArrayUtil.java:9-11 — no bound check, exactly as ij1 has none."""
        self.size = int(size)

    def put_value(self, pos: int, value) -> bool:
        """putValue, ArrayUtil.java:41-49 — **returns false** past `size` rather than
        raising, and `getNeighborhood` never checks the answer."""
        if pos < self.size:
            self.values[pos] = np.float32(value)
            self.sorted = False
            return True
        return False

    def _col(self):
        """This array as an `(n, 1)` **view** and its size as a one-element array.

        A view rather than a copy, so that `median_sort`'s in-place write lands on
        `self.values` the way `sort()`'s does on ij1's.
        """
        return self.values.reshape(-1, 1), np.array([self.size])

    def get_mean(self) -> float:
        return float(get_mean(*self._col())[0])

    def get_variance(self) -> float:
        return float(get_variance(*self._col())[0])

    def get_minimum(self) -> float:
        return float(get_minimum(*self._col())[0])

    def get_maximum(self) -> float:
        return float(get_maximum(*self._col())[0])

    def is_maximum(self, value) -> bool:
        return bool(is_maximum(*self._col(), value)[0])

    def median_sort(self) -> float:
        answer = float(median_sort(*self._col())[0])
        self.sorted = True                              # :71
        return answer
