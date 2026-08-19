"""TRANSCRIPTION — ij/gui/OvalRoi.java's `getMask()`, the rasterised ellipse.

The mask [`plugin_filter_runner.mask_of`](plugin_filter_runner.py) refused by name until
[#121](https://github.com/aseeber/PyFiji/issues/121), which is `SUPPORTS_MASKING` — the
flag `Process ▸ Find Maxima...` and every future `PlugInFilter` reaches through. Its
second consumer is [map #77](https://github.com/aseeber/PyFiji/issues/77)'s port, where
smFRETanalyzer's `createSpotsNeighborhoodMask` fills one oval per spot and a molecule is
kept or dropped on one pixel of it.

WHY THIS IS A MODULE CALLED `oval_mask` AND NOT A CLASS CALLED `OvalRoi`
=======================================================================

`ij1/__init__.py` says one module per ij1 source file, *named after it*, and this one is
named after a **method**. That is deliberate and ADR 0020's #96 addendum picked the name:

  * The class is a `Roi` subclass, and [ADR 0007](../../../docs/adr/0007-image-data-model.md)
    declined the subclass tree — `roi.py` is a value object carrying a `type`, with the
    eleven subclasses named as absent. Inventing a partial `OvalRoi` for one method is the
    shape `polygon_filler.py` declined for `PolygonRoi` one ticket earlier, for the same
    reason.
  * `getMask` is the *only* method of `OvalRoi` anything here reaches. The other
    twenty-odd — `getPolygon`, `getFloatPolygon`, `contains`, `getLength`,
    `getFeretValues`, the drawing — have no caller in PyFiji and are named below rather
    than stubbed.

So `get_mask(width, height)` transcribes `OvalRoi.getMask()`, and the citation resolves to
one place even though the module name does not spell the file. `roi.OVAL` is the type
constant that routes to it.

THE CENTRE IS THE WHOLE RISK, AND IT IS ONE SUBTRACTION IN THE WRONG-LOOKING ORDER
=================================================================================

`OvalRoi.java:403-425` is the method — read against **1.54p**, ADR 0005's spec revision and
the release the team's Fiji wraps, not `ij1/__init__.py`'s older 1.54u pin. The four lines
that decide every boundary pixel are these (`:408-410`, verbatim — ij1 is public domain):

    double a=width/2.0, b=height/2.0;
    double a2=a*a, b2=b*b;
    a -= 0.5; b -= 0.5;

**`a2` is computed before the half is subtracted, and `a` is used after.** So the semi-axis
is `w/2` and the centre is `w/2 - 0.5` — which is `(w-1)/2`, half a pixel left of the box's
geometric middle. The predicate is then `(xx*xx/a2 + yy*yy/b2) <= 1.0` at `xx = x - a`.

Reading `a` for both — the natural reading, and the one
[ADR 0007](../../../docs/adr/0007-image-data-model.md) §6's *"for area ROIs an integer
coordinate is the pixel's top-left corner"* invites — puts the centre at `w/2` and gets
**every one of the 21 square boxes wrong**, by 1 to 29 pixels: 9 on the plugin's own r=3
spot, on each of #79's 199 spots, silently. [#96](https://github.com/aseeber/PyFiji/issues/96)
swept 153 boxes to establish that, and `tests/test_oval_mask_reference.py` asserts both the
right answer and the wrongness of the wrong one against `docs/wayfinder/oval-mask.tsv`.

The same convention appears a second time in the same file, which is corroboration rather
than a second thing to build: `contains(int,int)` (`:355-363`) writes `cx = x + a - 0.5`
with `a = width*0.5` and tests `<= 1.0`. Nothing in PyFiji calls it.

**`<= 1.0` is transcribed as written and the reference cannot check it.** The equality case
needs the ellipse through a pixel *centre*, which along either axis sits at `(d-1)/2 ± d/2` —
a half-integer for every integer box — so `< 1.0` passes all 153 too.
`test_the_strictness_of_the_inequality_is_unobservable_here` pins that rather than implying
the reference settled it.

`fillOval` IS THIS MASK BY MEASUREMENT AND NOT BY CONSTRUCTION
=============================================================

`docs/wayfinder/plugin-mechanisms.md` §1 measured `ByteProcessor.fillOval` pixel for pixel
against this mask and found them identical on every box it probed, which is why there is one
mechanism here and not two. It is worth being exact about what that does and does not mean,
because the code path is **not** this array painted:

    ImageProcessor.java:1338-1343   fillOval -> new OvalRoi(...).getPolygon() -> fillPolygon
    OvalRoi.java:317-319, 324-334   getPolygon() -> getPolygon(true) -> getMask(), then
                                    Wand.autoOutline
    PolygonFiller                   fillPolygon's scan-line fill

So the fill is this mask, traced by `wand.py` and refilled by `polygon_filler.py` — three
mechanisms PyFiji has, and a round trip whose fixed point was *measured* rather than
assumed. A box that broke the round trip would break the fill and not this. `fillOval` also
returns without drawing when `width*height > 4*this.width*this.height` (`:1339-1340`),
a guard that belongs to the drawing method and not to the mask.

Nothing here draws. The return is a mask, as `PolygonFiller.get_mask` returns one, which is
what keeps `Plane` frozen and is the shape ADR 0007 fixed.

NOT TRANSCRIBED, each named rather than dropped
===============================================

  * **`cachedMask`** (`:404-406`, `:423`), and the eight places `Roi` invalidates it. It is
    an instance field on an object PyFiji does not have; a function that returns a fresh
    array cannot serve a stale one, which is the only behaviour the cache has. ij1's own
    guard re-checks `getWidth()`/`getHeight()` against the roi's, so the cache is not even
    observable as staleness there.
  * **`offset+x<pixels.length`** (`:419`) — the second half of the `&&`, and it is dead:
    `offset` is `y*width` for `y < height` and `x < width`, so the largest index is
    `height*width - 1`. Named because a reader checking this loop against ij1 will look for
    it, and because a `ByteProcessor` whose array was short is a state ij1 evidently once
    saw.
  * **Every other method of `OvalRoi`** — `getPolygon` (`:324-334`), `getFloatPolygon`
    (`:336-340`, which goes through `ShapeRoi` and `Ellipse2D` and is a *different*
    approximation from this one), `contains`, `getLength`'s Ramanujan perimeter,
    `getFeretValues`, `draw`, `nudge`, and the handle geometry. No PyFiji caller.
  * **The `Roi` base's rounded-rectangle arm** (`Roi.java:1734-1739`): `getMask()` on a
    plain rectangle is `null`, *unless* `cornerDiameter > 0`, when it is a `ShapeRoi` mask.
    PyFiji's `Roi` has no `corner_diameter` field — #96 decoded all 199 of the plugin's
    overlay blobs and found `roundedRectArcSize` zero on every one — so `mask_of`'s
    rectangular arm answering `None` is complete for the `Roi` this repository has. The
    day that field arrives, this bullet is where the second arm goes.
"""
from __future__ import annotations

import numpy as np


def get_mask(width: int, height: int) -> np.ndarray:
    """`OvalRoi.getMask()`, `:403-425` — a `(height, width)` uint8 array of 0 and 255.

    `width` and `height` are the roi's bounding box, *not* a radius, and that is what the
    oblong half of the reference establishes: the rule is an ellipse rather than a disc, so
    a caller with a radius passes `2r+1` twice rather than `r` once.

    **A `Roi` cannot present a zero-sized box** — every `Roi` constructor clamps
    `width`/`height` up to 1 (`Roi.java:147-148`) and the double constructor ceils before
    clamping (`:184`) — so a zero here comes from a direct caller rather than from a
    selection. numpy's empty array is the honest answer for that and ij1's
    `new ByteProcessor(0,0)` is the same empty; neither is reachable through a selection.

    ij1 stores `-1` into a `byte[]`, which is 255 read unsigned, and `getMask()`'s consumers
    test it against zero (`plugin_filter_runner._reset_outside_mask`) or for truth
    (`trace_detail`). Kept as 255 rather than 1 so a mask printed by either agrees with the
    bits `pfr-reference.tsv` recorded off ij1's own array.

    **The two `for` loops are vectorised, where `polygon_filler.py` next door transcribes
    its loops statement for statement, and the difference is not laziness.** That class is
    a *state machine* — an edge table walked row by row, whose order and whose `aedge`
    permutation are the thing being reproduced. This is a pure per-pixel predicate with no
    carried state, so `np.mgrid` evaluates the same expression at the same coordinates and
    nothing about the loops is observable. What **is** observable is the order of `:408-410`,
    and those three lines are kept as three lines for exactly that reason.
    """
    a = width / 2.0                                     # `:408`
    b = height / 2.0
    a2 = a * a                                          # `:409` — before the half comes off
    b2 = b * b
    a -= 0.5                                            # `:410`, and the whole risk
    b -= 0.5
    yy, xx = np.mgrid[0:height, 0:width]                # `:414-416`'s two loops
    xx = xx - a                                         # `:417-418`
    yy = yy - b
    inside = (xx * xx / a2 + yy * yy / b2) <= 1.0       # `:419`
    return np.where(inside, np.uint8(255), np.uint8(0))  # `:420`, ij1's `-1`
