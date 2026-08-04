"""TRANSCRIPTION — ij/gui/Wand.java, the boundary tracer.

`MaximumFinder.deleteParticle` (`:1101-1114`) is the only caller here, and it uses
**one** of the five `autoOutline` overloads:

    wand.autoOutline(x, y, 255, 255)                     MaximumFinder.java:1102

which is the `int` threshold variant at `:94-96`. That one line fixes every mode flag,
and the fixing is the finding: with `lower == upper == 255` and no tolerance argument,
`mode` is `THRESHOLDED_MODE|LEGACY_MODE`, so

  * `thresholdMode` is **true**, so the thresholds are the arguments and not read from
    the start pixel (`:126-130` is skipped);
  * `legacyMode` is **true**, because it is `(mode & LEGACY_MODE) != 0 && tolerance == 0`
    and the tolerance is 0;
  * therefore `fourConnected = !thresholdMode && !isLine(x, y)` is **false** — the trace
    is **8-connected**, and `isLine` is never called;
  * and `if (legacyMode) return;` at `:153` fires after the *first* `traceEdge`, so the
    whole hole-and-wrong-particle retry loop at `:151-169` runs exactly once.

So what a segmentation actually needs from `Wand` is `traceEdge` plus a dozen lines of
setup, and everything the class is famous for — tolerance, 4-connected mode, the inner
hole retry, `Polygon.contains` — is on paths this caller cannot take. Named below rather
than built, because a mode nothing selects is a branch nothing can test.

THE VERTEX LATTICE, WHICH IS NOT THE PIXEL LATTICE
==================================================

ij1's own diagram at `:181-198`: a vertex `(x, y)` sits between pixels `(x-1, y-1)` and
`(x, y)`. So `xpoints`/`ypoints` are **corner** coordinates running 0..width, and a
region spanning pixels 3..7 traces vertices at 3 and 8. `polygon_filler`'s
`traced_polygon_mask` depends on that: it takes `width = maxX - minX` with no `+1`,
which is only right because these are corners.

The walking directions are mathematical (0=+x, 1=-y, 2=-x, 3=+y) and `direction` is
**not reduced modulo 4** — it accumulates across the loop, and `traceEdge` returns
`direction <= 0`, i.e. "we went clockwise, so the inside pixels are enclosed rather than
this being an inner hole". Reducing it mod 4 for tidiness would invert that answer.

STATE THAT SURVIVES A CALL, AND WHY THE STALE READ CANNOT FIRE
==============================================================

`npoints` is reset by `traceEdge`, but `xpoints` and `ypoints` are **not cleared** — and
`:263` reads `xpoints[0]` after the walk:

    if (xpoints[0]!=x && !allPoints) addPoint(x, y);

On a fresh `Wand` that slot is Java's array default, 0; after a previous trace it holds that
trace's first vertex. `deleteEdgeParticles` reuses **one** `Wand` for every edge particle
(`:1078`), so the stale value is genuinely there — and **the line still never reads it**,
because the walk always adds at least one point before reaching `:263`. The do-while
terminates only on returning to the start vertex with the start direction, which a closed
loop cannot do without turning, and a turn is what `:253` adds a point on. The smallest case,
a single pixel, gives four points. So `xpoints[0]` at `:263` is always the *current* trace's
first vertex.

This paragraph said the opposite first — "so this is reachable" — and correcting it is worth
leaving visible, because the same argument disposes of a second divergence. ij1's
`PolygonRoi(..., TRACED_ROI)` aliases `xpoints` without copying (`PolygonRoi.java:37-46`, the
one type that does not copy) and `finishPolygon` then makes it **relative to the bounds in
place**, so after `deleteParticle` ij1's `xpoints[0]` is a *shifted* value where PyFiji's is
absolute. Unobservable, for the reason above. `polygon_filler.traced_polygon_mask` copies
anyway, since a Python caller has no reason to expect its list to change.

What the arrays' shape *is* load-bearing for is the write: `addPoint` assigns
`xpoints[npoints]`, which needs a preallocated array rather than an appending list, so they
are 1000 long and grow by doubling exactly as ij1's do. `:263` also compares **x only**, not
`(x, y)`, which is transcribed as-is.

The early returns at `:120` and `:140` leave `npoints` at the *previous* call's value,
because `traceEdge` is what zeroes it. Unreachable from `deleteParticle`, which only
calls this on a pixel it has already read as 255 — but it is why `npoints` is not reset
in `auto_outline` itself.

NOT TRANSCRIBED, each named rather than dropped
===============================================

  * **`FOUR_CONNECTED` tracing** (`:239-245`) and the `mode` argument that selects it.
    No caller here passes a mode.
  * **`isLine`** (`:321-341`), the 11x11 occupancy test that makes legacy mode
    8-connected for a thin line. Unreachable: `fourConnected` short-circuits on
    `!thresholdMode` before it is called.
  * **The inner-hole retry** (`:151-169`), including `java.awt.Polygon.contains` and the
    `"Wand Malfunction"` throw. `legacyMode` returns before any of it.
  * **The tolerance arm** (`:126-130`), `exactPixelValue`, and with them the RGB
    branches of `getPixel` (`:314-317`) — one an exact `0xFFFFFF` match and the other
    `ip.getPixelValue`, the weighted grey. The image traced here is always the 8-bit
    watershed output.
  * **`WandToolOptions.setStart`** (`:122`), which parks the click position for the
    wand tool's options dialog. No tool, no dialog.
  * **`setAllPoints`/`allPoints`** (`:344-351`), the static that adds intermediate
    points along straight runs. Transcribed as the constant `False` it is for every
    caller, with both of its uses (`:253`, `:263`) left visible.
  * **`Float.NaN` on a float image** (`:121`), which returns before tracing. The
    watershed output is a `ByteProcessor`.
"""
from __future__ import annotations

#: `:19-27` — the mode flags. `THRESHOLDED_MODE` is `:38`, private and "internal use
#: only": it is what the two-threshold overloads OR in.
FOUR_CONNECTED = 4
EIGHT_CONNECTED = 8
LEGACY_MODE = 1
THRESHOLDED_MODE = 256

#: `:48`, `private static boolean allPoints`. False unless a caller of
#: `Wand.setAllPoints` has set it, and PyFiji has none — see the module docstring for
#: both places it is read.
ALL_POINTS = False


class Wand:
    """`Wand`, over a 2-D uint8 array rather than an `ImageProcessor`.

    ij1's constructor sorts `ip.getPixels()` into one of four typed fields and
    `getPixel` then dispatches on which is non-null (`:52-65`, `:305-318`). Here the
    pixels arrive as a numpy array and `_get_pixel` reads it directly; the four-way
    dispatch is the RGB absence named in the module docstring.
    """

    def __init__(self, pixels):
        self.pixels = pixels
        self.height, self.width = pixels.shape
        #: `:29-36`. Public, and the caller reads all three.
        self.npoints = 0
        self._max_points = 1000                                  # `:30`
        self.xpoints = [0] * self._max_points                    # `:33`
        self.ypoints = [0] * self._max_points                    # `:36`
        self.lower_threshold = 0.0
        self.upper_threshold = 0.0
        self.xmin = 0                                            # `:46`

    def auto_outline(self, start_x, start_y, lower, upper):
        """`autoOutline(int, int, int, int)`, `:94-96` — through `:77-81` and `:119-170`.

        The three overloads collapse into one method here because the flags they set are
        constants for this caller: `:95` passes `THRESHOLDED_MODE|LEGACY_MODE`, `:80`
        passes `0.0` for the tolerance and ORs `THRESHOLDED_MODE` in again, and `:123-125`
        then reads out `exactPixelValue=true`, `thresholdMode=true`, `legacyMode=true`.
        Spelling all three overloads out would add two indirections and no branch.
        """
        self.lower_threshold = float(lower)                      # `:78`
        self.upper_threshold = float(upper)                       # `:79`
        if (start_x < 0 or start_x >= self.width                  # `:120`
                or start_y < 0 or start_y >= self.height):
            return
        # `:121`'s NaN guard and `:122`'s WandToolOptions.setStart are named absences.
        x = start_x                                              # `:131`
        y = start_y                                              # `:132`
        if self._inside(x, y):                                   # `:134-136`
            # `seedX = x` at `:135` is read only by the retry loop legacy mode skips.
            while True:
                x += 1
                if not self._inside(x, y):
                    break
        else:                                                    # `:137-143`
            while True:
                x += 1
                if x >= self.width:
                    return                                       # no border found
                if self._inside(x, y):
                    break
        # `fourConnected` is false here for the reason the module docstring gives, so
        # `:144-148` collapses and `isLine` is unreachable.
        self._trace_edge(x, y, False)                             # `:152`
        return                                                   # `:153`, legacy mode

    def _trace_edge(self, start_x, start_y, four_connected):
        """`traceEdge`, `:180-266` — walk the boundary with the outside on the left.

        Returns whether the loop went clockwise, so that the enclosed pixels are inside
        ones and not an inner hole. Unread by this caller (legacy mode discards it), and
        returned anyway because it is the method's answer and dropping it would make the
        `direction <= 0` accumulation look like dead arithmetic.
        """
        self.npoints = 0                                         # `:225`
        self.xmin = self.width                                   # `:226`
        if self._inside(start_x, start_y):                       # `:228-229`
            start_direction = 1                                  # inside left, outside right
        else:
            start_direction = 3                                  # `:231`
            start_y += 1                                         # `:232`
        x = start_x
        y = start_y
        direction = start_direction
        while True:                                              # `:237`, a do-while
            if four_connected:                                   # `:239-245`
                new_direction = direction
                while True:
                    if not self._inside_dir(x, y, new_direction):
                        break
                    new_direction += 1
                    if not new_direction < direction + 2:
                        break
                new_direction -= 1
            else:                                                # `:246-252`, 8-connected
                new_direction = direction + 1
                while True:
                    if self._inside_dir(x, y, new_direction):
                        break
                    new_direction -= 1
                    if not new_direction >= direction:
                        break
            if ALL_POINTS or new_direction != direction:          # `:253-254`
                self._add_point(x, y)
            step = new_direction & 3                             # `:255`
            if step == 0:
                x += 1
            elif step == 1:
                y -= 1
            elif step == 2:
                x -= 1
            else:
                y += 1
            direction = new_direction                            # `:261`
            if not (x != start_x or y != start_y                  # `:262`
                    or (direction & 3) != start_direction):
                break
        if self.xpoints[0] != x and not ALL_POINTS:               # `:263-264`
            self._add_point(x, y)
        return direction <= 0                                    # `:265`

    def _add_point(self, x, y):
        """`addPoint`, `:269-283`. The doubling is kept so `xpoints` stays as long as
        ij1's — see the module docstring on why its *previous* contents are readable."""
        if self.npoints == self._max_points:                      # `:270-278`
            self.xpoints = self.xpoints + [0] * self._max_points
            self.ypoints = self.ypoints + [0] * self._max_points
            self._max_points *= 2
        self.xpoints[self.npoints] = x
        self.ypoints[self.npoints] = y
        self.npoints += 1
        if self.xmin > x:                                         # `:282`
            self.xmin = x

    def _inside(self, x, y):
        """`inside(x, y)`, `:286-291` — out of bounds is outside, and the test is
        inclusive at both ends."""
        if x < 0 or x >= self.width or y < 0 or y >= self.height:
            return False
        value = float(self.pixels[y, x])                          # `:309`, `&0xff`
        return self.lower_threshold <= value <= self.upper_threshold

    def _inside_dir(self, x, y, direction):
        """`inside(x, y, direction)`, `:294-302` — which pixel a vertex direction names.

        `direction & 3` in Java and in Python agree on negatives (`-1 & 3 == 3`), which
        matters because `direction` is a running total and goes negative on a clockwise
        loop.
        """
        d = direction & 3
        if d == 0:
            return self._inside(x, y)
        if d == 1:
            return self._inside(x, y - 1)
        if d == 2:
            return self._inside(x - 1, y - 1)
        return self._inside(x - 1, y)
