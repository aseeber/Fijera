"""ij1's oval mask is the analytic ellipse, and the only thing at stake is the centre.

The reference is `docs/wayfinder/oval-mask.tsv` — 153 boxes measured by
`tools/oval_mask_reference.js`, which calls `ij.gui.OvalRoi.getMask()` under the bundled
JRE's `jjs` with **no Fiji running and no file opened**. Findings in
`docs/wayfinder/plugin-mechanisms.md` ([#96](https://github.com/aseeber/PyFiji/issues/96)).

WHY THIS TEST EXISTED BEFORE THE MODULE IT NOW GUARDS
=====================================================
[#78](https://github.com/aseeber/PyFiji/issues/78) recorded that smFRETanalyzer decides a
molecule's life on one pixel of a `fillOval`, and concluded that ij1's rasterisation and
`skimage.draw.disk` *"will not agree at the boundary"*, so *"this one needs ij1's own
algorithm, not a substitute"*. #96 measured it and that is false: the two agree exactly,
and what does not agree is the **centre convention**.

So the risk #78 named is real and its cause is not what #78 said. That distinction is
worth a test rather than a paragraph, because a paragraph cannot fail — and the wrong
centre is silent, costs 9 pixels on the plugin's own r=3 spot, and would do it 199 times.

**The module landed with [#121](https://github.com/aseeber/PyFiji/issues/121) and these
tests moved onto it**, which is what #96 said would happen: they asserted the *rule*
against ij1's own pixels while `oval_mask` did not exist, and the reference did not move
when it did. The rule is still here, in `ellipse_mask` below, and it now has one job it
did not have before — being the **independent** statement of the predicate that
`oval_mask.get_mask` is checked against, so that a module rewritten to agree with itself
does not agree with this file.

FOUR TIERS, FAILING DIFFERENTLY ON PURPOSE
==========================================
- **The module against the committed reference** — `oval_mask.get_mask` reproduces every
  one of the 153 boxes, plus a test of the reference's own *shape*, because a reference
  that has quietly lost its `oblong` group still reports that every row agrees.
- **The module against the rule** — the two agree at ij1's settings, which is what makes
  the two tiers below evidence about the module and not only about a helper.
- **Against nothing at all** — that the obvious wrong centre is wrong, and wrong
  *everywhere* rather than in a corner case a spot check would miss.
- **The caller's own shape** — the plugin's `fillOval(x-r, y-r, 2r+1, 2r+1)` at the radius
  its parameters produce, since a rule that is right in general and wrong at `2r+1` would
  cost this map its destination and nothing else.

WHAT THIS REFERENCE CANNOT CHECK, FOUND BY MUTATING IT
======================================================
**Whether the predicate is `<= 1` or `< 1` is unobservable on all 153 boxes**, and it is
not luck. The boundary would have to pass exactly through a pixel *centre*, and along
either axis that centre sits at `(d-1)/2 ± d/2` — a half-integer, never an integer — so
the equality case is unreachable for an integer box. A transcription that used the strict
inequality would pass every assertion here and still be a wrong reading of ij1.

That is named rather than fixed, because the fix would be to invent a box ij1 has no
caller for purely so the reference could discriminate. `test_the_strictness_of_the_
inequality_is_unobservable_here` pins the claim instead, so that if a future box *does*
discriminate, the file says so out loud rather than quietly starting to check something.
"""
from __future__ import annotations

import csv
import pathlib

import numpy as np
import pytest

from pyfiji.ij1 import oval_mask

REFERENCE = (pathlib.Path(__file__).resolve().parent.parent
             / "docs" / "wayfinder" / "oval-mask.tsv")


def _rows():
    with REFERENCE.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def _mask_of(row):
    """The reference's packed mask as a boolean array, `mask[y][x]`."""
    return np.array([[c == "1" for c in line] for line in row["mask"].split(",")])


def ellipse_mask(width: int, height: int, centre_offset: float = 0.5,
                 strict: bool = False) -> np.ndarray:
    """`OvalRoi.getMask()`'s pixels, as the predicate rather than as a rasteriser.

    `centre_offset` is the whole of the question this file is about, and it is a
    parameter *only* so that the wrong answer can be asserted to be wrong. ij1's value
    is **0.5**, giving a centre of `(w-1)/2` — half a pixel left of the box's geometric
    middle, which is `w/2`. Both readings are defensible from
    [ADR 0007](../docs/adr/0007-image-data-model.md) §6's *"an integer coordinate is the
    top-left corner of that pixel"*; only one of them is ij1's.

    `strict` is the other parameter that exists only to be asserted about — see the
    module docstring on why this reference cannot tell `<= 1` from `< 1`.
    """
    cx = width / 2.0 - centre_offset
    cy = height / 2.0 - centre_offset
    yy, xx = np.mgrid[0:height, 0:width]
    value = ((yy - cy) ** 2 / (height / 2.0) ** 2
             + (xx - cx) ** 2 / (width / 2.0) ** 2)
    return value < 1.0 if strict else value <= 1.0


# ---------------------------------------------------------------------------
# Against the committed reference
# ---------------------------------------------------------------------------

def test_the_reference_still_carries_both_groups_and_every_box_in_them():
    """A reference that lost its oblong half would still agree cell for cell."""
    rows = _rows()
    assert len(rows) == 153
    square = [r for r in rows if r["group"] == "square"]
    oblong = [r for r in rows if r["group"] == "oblong"]
    assert len(square) == 21, "the diameters 1..21 the plugin's 2r+1 lands in"
    assert len(oblong) == 132, "w != h over 1..12 — the axis the disc rule cannot check"
    assert {(int(r["w"]), int(r["h"])) for r in square} == {(d, d) for d in range(1, 22)}
    assert all(int(r["w"]) != int(r["h"]) for r in oblong)


def test_every_reference_rows_area_matches_the_mask_beside_it():
    """The `area` column is derived, so it is a check on the file rather than on ij1."""
    for row in _rows():
        assert _mask_of(row).sum() == int(row["area"]), row


@pytest.mark.parametrize("group", ["square", "oblong"])
def test_the_module_reproduces_ij1s_mask_on_every_box(group):
    """0 pixels differing, on all 153 — which is what makes it a convention, not an
    algorithm."""
    rows = [r for r in _rows() if r["group"] == group]
    assert rows
    for row in rows:
        w, h = int(row["w"]), int(row["h"])
        differing = int((oval_mask.get_mask(w, h).astype(bool) ^ _mask_of(row)).sum())
        assert differing == 0, f"{group} {w}x{h}: {differing} pixels differ from ij1"


def test_the_module_returns_the_byte_processors_own_two_values_and_shape():
    """`getMask()` hands back a `ByteProcessor`, and the two things a caller reads off it
    are its shape and its non-zero test.

    `plugin_filter_runner`'s two consumers pin both: `_reset_outside_mask` does
    `np.asarray(mask).reshape(h, w) != 0`, and `trace_detail` writes one character per
    element — so a mask of `True`/`False` would compare equal here and print the same
    bits, while a mask of the wrong *shape* would reshape silently. ij1 stores `-1`,
    which is 255 unsigned, and the reference's own `pfr-reference.tsv` rows were recorded
    off that array.
    """
    mask = oval_mask.get_mask(7, 6)
    assert mask.dtype == np.uint8, "a ByteProcessor's pixels, as PolygonFiller returns them"
    assert mask.shape == (6, 7), "(height, width) — ij1 indexes it y*width + x"
    assert set(np.unique(mask)) <= {0, 255}
    assert mask[0, 0] == 0 and mask[3, 3] == 255


def test_the_module_and_the_rule_agree_on_every_box_at_ij1s_settings():
    """The two tiers below assert things about `ellipse_mask`, and this is what makes
    them assertions about the module as well.

    Written as `<=` and `0.5` in two places on purpose: `ellipse_mask` is the predicate
    as this file states it, `oval_mask` is the predicate as ij1 writes it — a subtraction
    off the half-axis rather than a centre — and agreeing across 153 boxes is the claim
    that those are the same arithmetic. If the module is ever rewritten, this is the test
    that notices it no longer matches the rule the docstrings all quote.
    """
    for row in _rows():
        w, h = int(row["w"]), int(row["h"])
        assert np.array_equal(oval_mask.get_mask(w, h).astype(bool), ellipse_mask(w, h)), \
            f"{w}x{h}: the module and this file's statement of the rule have parted"


# ---------------------------------------------------------------------------
# Against nothing at all — the rule a reimplementation gets wrong with the
# reference in front of it
# ---------------------------------------------------------------------------

def test_the_geometric_centre_is_wrong_on_every_square_box_not_just_the_odd_ones():
    """The half-pixel error is not an edge case, and that is why it is worth a test.

    A spot check at one diameter could land on a box where the two agree by luck. They
    never do: every diameter from 1 to 21 disagrees, so any sampling catches it — which
    means the only way to ship this bug is to never compare against ij1 at all.
    """
    square = [r for r in _rows() if r["group"] == "square"]
    wrong = []
    for row in square:
        d = int(row["w"])
        differing = int((ellipse_mask(d, d, centre_offset=0.0) ^ _mask_of(row)).sum())
        if differing:
            wrong.append((d, differing))
    assert len(wrong) == len(square) == 21
    assert min(n for _, n in wrong) >= 1
    assert max(n for _, n in wrong) == 29


def test_the_strictness_of_the_inequality_is_unobservable_here():
    """This reference cannot tell `<= 1` from `< 1`, and it says so rather than implying
    otherwise by passing.

    The equality case needs the boundary through a pixel centre, and along either axis
    that centre is at `(d-1)/2 ± d/2` — a half-integer for every integer box. So the two
    readings agree on all 153, and a transcription picking the wrong one would ship
    green. If a box is ever added that *does* discriminate, this test fails and the
    module docstring's paragraph has to be rewritten — which is the point of pinning it.
    """
    for row in _rows():
        w, h = int(row["w"]), int(row["h"])
        assert np.array_equal(ellipse_mask(w, h), ellipse_mask(w, h, strict=True)), \
            f"{w}x{h} now discriminates <= from <; the docstring's claim has expired"


def test_the_wrong_centre_costs_nine_pixels_on_the_shape_the_plugin_actually_draws():
    """`createSpotsNeighborhoodMask` fills `2r+1` per spot, and #79's run found 199 of
    them — so this is 9 pixels times 199, in a mask whose values decide which molecules
    reach `.traces`."""
    row = next(r for r in _rows() if r["group"] == "square" and int(r["w"]) == 7)
    ij = _mask_of(row)
    assert ij.sum() == 37
    assert int((ellipse_mask(7, 7, centre_offset=0.0) ^ ij).sum()) == 9


# ---------------------------------------------------------------------------
# The caller's own shape
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("r", [1, 2, 3, 4, 5, 6, 7, 8, 9, 10])
def test_the_module_holds_at_every_2r_plus_1_the_plugins_radius_can_produce(r):
    """A rule right in general and wrong at `2r+1` would cost this map its destination
    and nothing else, so the plugin's own family is asserted by name."""
    d = 2 * r + 1
    row = next(rw for rw in _rows() if rw["group"] == "square" and int(rw["w"]) == d)
    assert int((oval_mask.get_mask(d, d).astype(bool) ^ _mask_of(row)).sum()) == 0
