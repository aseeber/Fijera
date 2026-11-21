"""TRANSCRIPTION — ij/gui/Wand.java, the boundary tracer.

Transcribes all five `autoOutline` overloads (`:77-170`), mode constants (`:19-38`),
`traceEdge` (`:180-266`), `addPoint` (`:269-283`), `inside` (`:286-302`), `getPixel`
(`:305-318`), `isLine` (`:321-341`), and `setAllPoints`/`allPoints` (`:344-351`).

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

What the arrays' shape *is* load-bearing for is the write: `addPoint` assigns
`xpoints[npoints]`, which needs a preallocated array rather than an appending list, so they
are 1000 long and grow by doubling exactly as ij1's do. `:263` also compares **x only**, not
`(x, y)`, which is transcribed as-is.

The early returns at `:120`, `:121`, and `:140` leave `npoints` at the *previous* call's
value, because `traceEdge` is what zeroes it — so `npoints` is not reset in `auto_outline`
itself.

OVERLOAD DISAMBIGUATION IN PYTHON
=================================

Java distinguishes `autoOutline(int, int, double, double)` (thresholded legacy mode,
`:89-96`) from `autoOutline(int, int, double, int)` (tolerance + mode bitmask, `:119-170`)
by static parameter type. In Python both are 4-argument numeric calls and existing callers
(`particle_analyzer`, `maximum_finder`, `image_processor`, `roi`, `selection`) call
`auto_outline(start_x, start_y, lower, upper)` where `upper` may equal `1`, `4`, or `8`.
So `auto_outline(start_x, start_y, lower, upper)` keeps its thresholded meaning verbatim,
2-arg `auto_outline(start_x, start_y)` calls `:105-107`, 5-arg
`auto_outline(start_x, start_y, lower, upper, mode)` calls `:77-81`, and
`auto_outline_mode(start_x, start_y, tolerance=0.0, mode=LEGACY_MODE)` (aliased as
`auto_outline_tolerance`) is the direct entry point for `:119-170`.
"""
from __future__ import annotations

import math

import numpy as np

#: `:19-27` — the mode flags. `THRESHOLDED_MODE` is `:38`, private and "internal use
#: only": it is what the two-threshold overloads OR in.
FOUR_CONNECTED = 4
EIGHT_CONNECTED = 8
LEGACY_MODE = 1
THRESHOLDED_MODE = 256

#: `:48`, `private static boolean allPoints`.
ALL_POINTS = False


def set_all_points(b: bool) -> None:
    """`Wand.setAllPoints(boolean)`, `:344-346`."""
    global ALL_POINTS
    ALL_POINTS = bool(b)                                         # :345


def all_points() -> bool:
    """`Wand.allPoints()`, `:349-351`."""
    return ALL_POINTS                                            # :350


def _f32(value: float) -> float:
    """Narrow a Python float to IEEE-754 float32, matching Java `(float)value`."""
    with np.errstate(over="ignore", invalid="ignore"):
        return float(np.float32(value))


def _polygon_contains(xpoints, ypoints, npoints: int, x: int, y: int) -> bool:
    """`java.awt.Polygon.contains(double, double)` for `Wand.java:157-158`.

    Uses JDK's exact half-open top-left-inclusive crossing rule, which is load-bearing
    because `Wand.java:158` tests integer `(seedX, startY)` against vertex coordinates
    that may pass directly through `(seedX, startY)` along the top or left boundary.
    """
    if npoints <= 2:
        return False
    min_x = max_x = xpoints[0]
    min_y = max_y = ypoints[0]
    for i in range(1, npoints):
        px = xpoints[i]
        py = ypoints[i]
        if px < min_x:
            min_x = px
        elif px > max_x:
            max_x = px
        if py < min_y:
            min_y = py
        elif py > max_y:
            max_y = py
    if x < min_x or x >= max_x or y < min_y or y >= max_y:
        return False

    hits = 0
    last_x = xpoints[npoints - 1]
    last_y = ypoints[npoints - 1]
    for i in range(npoints):
        cur_x = xpoints[i]
        cur_y = ypoints[i]
        if cur_y == last_y:
            last_x, last_y = cur_x, cur_y
            continue
        if cur_x < last_x:
            if x >= last_x:
                last_x, last_y = cur_x, cur_y
                continue
            left_x = cur_x
        else:
            if x >= cur_x:
                last_x, last_y = cur_x, cur_y
                continue
            left_x = last_x
        if cur_y < last_y:
            if y < cur_y or y >= last_y:
                last_x, last_y = cur_x, cur_y
                continue
            if x < left_x:
                hits += 1
                last_x, last_y = cur_x, cur_y
                continue
            test1 = x - cur_x
            test2 = y - cur_y
        else:
            if y < last_y or y >= cur_y:
                last_x, last_y = cur_x, cur_y
                continue
            if x < left_x:
                hits += 1
                last_x, last_y = cur_x, cur_y
                continue
            test1 = x - last_x
            test2 = y - last_y
        if test1 < (test2 / (last_y - cur_y) * (last_x - cur_x)):
            hits += 1
        last_x, last_y = cur_x, cur_y
    return (hits & 1) != 0


class Wand:
    """`ij.gui.Wand`, over a 2-D numpy array or an `image_processor.Plane`.

    ij1's constructor sorts `ip.getPixels()` into one of four typed fields (`:52-65`)
    and `getPixel` dispatches on which is non-null (`:305-318`). Here `pixels` may arrive
    as either a 2-D numpy array (`uint8`, `uint16`, `float32`, or packed `uint32`/`int32`
    RGB) or an `image_processor.Plane`.
    """

    FOUR_CONNECTED = FOUR_CONNECTED
    EIGHT_CONNECTED = EIGHT_CONNECTED
    LEGACY_MODE = LEGACY_MODE
    THRESHOLDED_MODE = THRESHOLDED_MODE

    set_all_points = staticmethod(set_all_points)
    all_points = staticmethod(all_points)

    def __init__(self, pixels):
        if hasattr(pixels, "pixels"):
            self._plane = pixels
            pixels = pixels.pixels
        else:
            self._plane = None
        self.pixels = pixels                                      # `:54-62`
        self.height, self.width = pixels.shape[:2]                # `:63-64`
        dtype = pixels.dtype
        self._is_byte = dtype == np.uint8                         # `:55-56`
        self._is_short = dtype == np.uint16                       # `:59-60`
        self._is_float = bool(np.issubdtype(dtype, np.floating))  # `:61-62`
        self._is_rgb = dtype in (np.uint32, np.int32)             # `:57-58`
        #: `:29-36`. Public, and callers read all three.
        self.npoints = 0
        self._max_points = 1000                                   # `:30`
        self.xpoints = [0] * self._max_points                     # `:33`
        self.ypoints = [0] * self._max_points                     # `:36`
        self.lower_threshold = 0.0                                # `:45`
        self.upper_threshold = 0.0                                # `:45`
        self.xmin = 0                                             # `:46`
        self._exact_pixel_value = False                           # `:47`

    def auto_outline_thresholded(self, start_x, start_y, lower, upper,
                                 mode=LEGACY_MODE):
        """`autoOutline(int, int, double, double, int)`, `:77-81`."""
        self.lower_threshold = _f32(lower)                        # `:78`
        self.upper_threshold = _f32(upper)                        # `:79`
        self.auto_outline_mode(start_x, start_y, 0.0,
                               mode | THRESHOLDED_MODE)           # `:80`

    def auto_outline(self, start_x, start_y, lower=None, upper=None,
                     mode=None, *, tolerance=None):
        """`autoOutline` dispatcher covering `:77-107` and keyword tolerance/mode.

        - `(start_x, start_y)` -> `autoOutline(int, int)` (`:105-107`)
        - `(start_x, start_y, lower, upper)` -> `autoOutline(int, int, double, double)`
          (`:89-96`, thresholded legacy mode; preserves all existing callers)
        - `(start_x, start_y, lower, upper, mode)` -> `:77-81`
        - `(start_x, start_y, tolerance=..., mode=...)` -> `:119-170`
        """
        if lower is None and upper is None:
            if tolerance is None and mode is None:
                self.auto_outline_mode(start_x, start_y, 0.0, LEGACY_MODE)  # `:106`
            else:
                self.auto_outline_mode(
                    start_x, start_y,
                    0.0 if tolerance is None else tolerance,
                    LEGACY_MODE if mode is None else mode,
                )
            return
        if lower is None or upper is None:
            raise TypeError(
                "auto_outline requires both lower and upper thresholds when either is given"
            )
        if mode is None:
            self.auto_outline_thresholded(
                start_x, start_y, lower, upper,
                THRESHOLDED_MODE | LEGACY_MODE,                   # `:90`, `:95`
            )
        else:
            self.auto_outline_thresholded(start_x, start_y, lower, upper, mode)  # `:77-81`

    def auto_outline_mode(self, start_x, start_y, tolerance=0.0,
                          mode=LEGACY_MODE):
        """`autoOutline(int, int, double, int)`, `:119-170`."""
        from pyfiji.ij1 import wand_tool_options

        start_x = int(start_x)
        start_y = int(start_y)
        if (start_x < 0 or start_x >= self.width                  # `:120`
                or start_y < 0 or start_y >= self.height):
            return
        if self._is_float and math.isnan(self._get_pixel(start_x, start_y)):  # `:121`
            return
        wand_tool_options.set_start(start_x, start_y)             # `:122`
        tolerance = float(tolerance)
        self._exact_pixel_value = (tolerance == 0.0)              # `:123`
        threshold_mode = (mode & THRESHOLDED_MODE) != 0           # `:124`
        legacy_mode = (mode & LEGACY_MODE) != 0 and tolerance == 0.0  # `:125`
        if not threshold_mode:                                    # `:126-130`
            start_value = float(self._get_pixel(start_x, start_y))  # `:127`
            self.lower_threshold = _f32(start_value - tolerance)  # `:128`
            self.upper_threshold = _f32(start_value + tolerance)  # `:129`
        x = start_x                                               # `:131`
        y = start_y                                               # `:132`
        if self._inside(x, y):                                    # `:134-136`
            seed_x = x                                            # `:135`
            while True:
                x += 1
                if not self._inside(x, y):
                    break
        else:                                                     # `:137-143`
            while True:
                x += 1                                            # `:139`
                if x >= self.width:                               # `:140`
                    return                                        # no border found
                if self._inside(x, y):                            # `:141`
                    break
            seed_x = x                                            # `:142`
        if legacy_mode:                                           # `:145-146`
            four_connected = (not threshold_mode) and (not self._is_line(x, y))
        else:                                                     # `:147-148`
            four_connected = (mode & FOUR_CONNECTED) != 0
        # Now we have a border between (x-1, y) and (x, y).
        first = True                                              # `:150`
        while True:                                               # `:151-169`
            inside_selected = self._trace_edge(x, y, four_connected)  # `:152`
            if legacy_mode:                                       # `:153`
                return
            if inside_selected:                                   # `:154-161`
                if first:                                         # `:155`
                    return
                if self.xmin <= seed_x:                           # `:156-160`
                    if _polygon_contains(self.xpoints, self.ypoints,
                                         self.npoints, seed_x, start_y):  # `:157-159`
                        return
            first = False                                         # `:162`
            if not self._inside(x, y):                            # `:164-167`
                while True:
                    x += 1                                        # `:165`
                    if x > self.width:                            # `:166`
                        raise RuntimeError("Wand Malfunction")
                    if self._inside(x, y):                        # `:167`
                        break
            while True:                                           # `:168`
                x += 1
                if not self._inside(x, y):
                    break

    auto_outline_tolerance = auto_outline_mode

    def _trace_edge(self, start_x, start_y, four_connected):
        """`traceEdge`, `:180-266` — walk the boundary with the outside on the left.

        Returns whether the loop went clockwise, so that the enclosed pixels are inside
        ones and not an inner hole.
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
        if x < 0 or x >= self.width or y < 0 or y >= self.height:  # `:287-288`
            return False
        value = self._get_pixel(x, y)                              # `:289`
        return self.lower_threshold <= value <= self.upper_threshold  # `:290`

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

    def _get_pixel(self, x, y):
        """`getPixel(int, int)`, `:305-318` — returns `float('nan')` out of bounds."""
        if x < 0 or x >= self.width or y < 0 or y >= self.height:  # `:306-307`
            return float("nan")
        if self._is_byte:                                          # `:308-309`
            return float(self.pixels[y, x])
        if self._is_short:                                         # `:310-311`
            return float(self.pixels[y, x])
        if self._is_float:                                         # `:312-313`
            return float(self.pixels[y, x])
        if self._is_rgb:                                           # `:314-317`
            if self._exact_pixel_value:                            # `:314-315`
                return float(int(self.pixels[y, x]) & 0xFFFFFF)
            from pyfiji.ij1 import color_processor                 # `:316-317`

            c = int(self.pixels[y, x])
            r = (c & 0xFF0000) >> 16
            g = (c & 0xFF00) >> 8
            b = c & 0xFF
            rw, gw, bw = color_processor.weighting_factors()
            return _f32(r * rw + g * gw + b * bw)
        return float(self.pixels[y, x])

    def _is_line(self, xs, ys):
        """`isLine(int, int)`, `:321-341` — makes legacy mode 8-connected for thin lines."""
        r = 5                                                      # `:322`
        xmin = xs                                                  # `:323`
        xmax = xs + 2 * r                                          # `:324`
        if xmax >= self.width:                                     # `:325`
            xmax = self.width - 1
        ymin = ys - r                                              # `:326`
        if ymin < 0:                                               # `:327`
            ymin = 0
        ymax = ys + r                                              # `:328`
        if ymax >= self.height:                                    # `:329`
            ymax = self.height - 1
        area = 0                                                   # `:330`
        inside_count = 0                                           # `:331`
        for x in range(xmin, xmax + 1):                            # `:332`
            for y in range(ymin, ymax + 1):                        # `:333`
                area += 1                                          # `:334`
                if self._inside(x, y):                             # `:335`
                    inside_count += 1                              # `:336`
        # Java `(double)insideCount / area` yields NaN when `area == 0` (seed hits right
        # image edge), and `NaN < 0.25` is false.
        ratio = inside_count / area if area > 0 else float("nan")
        from pyfiji.ij1 import ij, options

        if options.debug_mode:                                     # `:338-339`
            kind = "line " if ratio < 0.25 else "blob "
            ij.IJ.log(f"{kind}{inside_count} {area} {ij.d2s(ratio)}")
        return ratio < 0.25                                        # `:340`
