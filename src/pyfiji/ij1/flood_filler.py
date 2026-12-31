"""TRANSCRIPTION — ij/process/FloodFiller.java, two of its three fills.

The scan-line flood fill `Process ▸ Binary ▸ Fill Holes` runs on the *background* in
order to find the holes. Findings: `docs/wayfinder/binary-rows.md`
([#412](https://github.com/aseeber/PyFiji/issues/412)).

THE ONLY CALLER HERE FILLS THE BACKGROUND, AND THAT IS THE ALGORITHM
====================================================================

`Binary.java:184-205` — Gabriel Landini's, and the class comment at `:10-11` credits it —
never floods an object. It seeds `fill` from every background pixel on the four borders,
paints what it reaches with the scratch value 127, and then reads the sweep backwards: a
pixel that is 127 was background *reachable from outside*, and a pixel that is not is
either an object or a background region with no path out, which is a hole. So the fill
answers *"which background is connected to the edge"* and `Binary.fill` turns that into
*"which pixels are holes"* by taking the complement. `binary.Binary.fill` is that sweep.

**4-connected, which decides what counts as a hole.** `fill` walks left/right along a
scan line and pushes seeds only on the rows immediately above and below (`:50-62`);
`fill8` (`:68-131`) additionally pushes the four diagonal neighbours of the span's ends
(`:85-110`). A background region joined to the outside by a single diagonal step is
therefore *sealed* for `Fill Holes` and *open* for a caller that used `fill8`. Nothing in
ij1 calls `fill8` on a binary image, so the two never disagree in practice — but the
difference is one method call wide and it is the whole meaning of the row.

THE DRAW VALUE IS A PARAMETER HERE AND A FIELD THERE
====================================================

ij1 reads the fill colour off the processor: `ip.setColor(127)` sets `fgColor`, and
`drawPixel` (`ByteProcessor.java:384-387`) writes it. ADR 0007 gives PyFiji's `Plane` no
`fgColor`, so the value is `fill`'s third argument — which is `image_processor.fill`'s own
arrangement one class down, and for the same reason. The constructor therefore takes only
the pixels, and a caller must pass the colour where ij1 would have set it before calling;
`Binary.fill` does exactly that, in the same statement order.

**And the pixels are mutated in place, where every other module here returns a new
`Plane`.** That is not a style lapse: `fill` *reads back what it wrote* three statements
after writing it (`:32-35`, the no-op probe below), and the scan-line walk reads pixels
the same walk has already painted. A transcription that returned a new array per write
would not be this algorithm. The caller owns the array and `Binary.fill` hands it one it
has already taken responsibility for.

THE THIRD FILL ARRIVED WITH ITS CALLER, AND THE INTERFACE QUESTION ANSWERED ITSELF
==================================================================================

~~*"`particleAnalyzerFill` (`:135-176`) is absent rather than stubbed … answering it
before that ticket reads its reference would be deciding an interface from the wrong
end."*~~ [#564](https://github.com/aseeber/PyFiji/issues/564) is that ticket, and the
deferral paid: the two arguments that could not be designed in the abstract — *"a second
`ImageProcessor` to write a mask into plus the `Rectangle` that mask is offset by"* — turn
out to be, on this port, a 2-D `uint8` array and the `(x, y, w, h)` tuple
`polygon_filler.traced_polygon_mask` already returns, because ADR 0007 gives
`ParticleAnalyzer` no processor to hang either on. **The colour is a parameter here for the
third time** (`fill`'s reason above), and that is the one place a reader must look: ij1
reaches it through `ipf.setValue(fillColor)` on a processor this class is holding, three
statements away in `ParticleAnalyzer.analyze:616-618`.

**`isFloat` exists now, and it is the field this module said it had no reader for.**
`inParticle` (`:179-186`) is the reader and it is the whole of the difference: a float
image is compared through `getPixelValue` and every other through `getPixel`, which on a
`ShortProcessor` is the raw unsigned sample. So the levels a particle is cut at are raw on
three of the four types and calibrated on none.
"""
from __future__ import annotations

import os
import struct

import numpy as np

from pyfiji.ij1 import java_math

try:
    import fijera_accel as _fijera_accel
except ImportError:
    _fijera_accel = None

_CANONICAL_NAN_BITS = 0x7FC00000


def _float_to_int_bits(value: float) -> int:
    """`Float.floatToIntBits`, canonicalizing NaN to `0x7FC00000`."""
    f = np.float32(value)
    if np.isnan(f):
        return _CANONICAL_NAN_BITS
    return struct.unpack("<i", struct.pack("<f", float(f)))[0]


def _int_bits_to_float(bits: int) -> float:
    """`Float.intBitsToFloat` as a Python `float`."""
    return struct.unpack("<f", struct.pack("<i", java_math.int32(bits)))[0]

#: `:13` — *"will be increased as needed"*. The stacks double in `_push` when they fill
#: (`:190-198`), so this is a starting size and never a limit; transcribed because the
#: doubling is what `stackSize==maxStackSize` tests against and a Python list would have
#: erased both the field and the branch.
MAX_STACK_SIZE = 500


class FloodFiller:
    """`ij.process.FloodFiller` over a mutable 2-D array.

    ~~*"over a mutable 2-D `uint8` array"*~~ — `uint16` and `float32` arrive with
    `particle_analyzer_fill`, whose `inParticle` is the one read in the class that asks
    what type it is holding.
    """

    def __init__(self, pixels):
        """`FloodFiller(ImageProcessor ip)`, :21-24.

        ~~*"`isFloat = ip instanceof FloatProcessor` (`:23`) is **absent**: its one reader
        is `inParticle`, which belongs to `particleAnalyzerFill`, and that method is not
        here."*~~ Both arrived with
        [#564](https://github.com/aseeber/PyFiji/issues/564), so the field is read off the
        array's dtype rather than off a processor's class — which is the same question
        `float32` answers and the only one `instanceof` was asking.

        `bit_depth` is not an ij1 field at all. `particleAnalyzerFill:140` asks
        `ip.getBitDepth()==8` for its whole-image shortcut and a `Plane` is not in scope
        here, so the dtype answers that too.
        """
        self.pixels = pixels                  # :22
        self.height, self.width = pixels.shape
        #: `:23`, from the dtype — see the constructor's docstring.
        self.is_float = pixels.dtype.kind == "f"
        #: `ip.getBitDepth()`, for `particle_analyzer_fill`'s `:140` shortcut alone.
        self.bit_depth = 8 if pixels.dtype == np.uint8 else pixels.dtype.itemsize * 8
        self.max_stack_size = MAX_STACK_SIZE  # :13
        self.xstack = [0] * self.max_stack_size   # :14
        self.ystack = [0] * self.max_stack_size   # :15
        self.stack_size = 0                   # :16

    # ------------------------------------------------------------------ the pixels
    def get_pixel(self, x, y):
        """`ByteProcessor.getPixel(int,int)`, ByteProcessor.java:243-248, and
        `FloatProcessor.getPixel(int,int)`, FloatProcessor.java:302-307 — **0 outside**.

        Not an error and not a clamp: a read off the edge answers 0. Both scan-line walks
        below rely on it, and they rely on it in a way that looks like a bug and is not:

            while (ip.getPixel(x1,y)==color && x1>=0) x1--;

        The bounds test is **after** the pixel read and joined by `&&`, so at `x1 == -1`
        the read happens first and answers 0. When the colour being followed *is* 0 — which
        is `Fill Holes` on a white-background image, where `Binary.fill`'s `background` is
        0 — the first conjunct is true and only the second stops the loop. One step further
        left and the walk would run off the array; it does not, because `x1>=0` fails on
        exactly that step.

        For `float32` (`is_float`), returns `Float.floatToIntBits` (canonicalizing NaN to
        `0x7FC00000`), matching `FloatProcessor.getPixel(int,int)`.
        """
        if 0 <= x < self.width and 0 <= y < self.height:       # :244
            if self.is_float:                                  # FloatProcessor.java:304
                return _float_to_int_bits(self.pixels[y, x])
            return int(self.pixels[y, x])                      # :245
        return 0                                               # :247

    def put_pixel(self, x, y, value):
        """`ImageProcessor.putPixel(int,int,int)` — restore bit-encoded sample or integer."""
        if 0 <= x < self.width and 0 <= y < self.height:
            if self.is_float:                                  # FloatProcessor.java:383-386
                self.pixels[y, x] = _int_bits_to_float(value)
            else:
                self.pixels[y, x] = value

    def draw_pixel(self, x, y, color):
        """`ByteProcessor.drawPixel(int,int)`, ByteProcessor.java:384-387, and
        `FloatProcessor.drawPixel(int,int)`, FloatProcessor.java:403-406.

        A **clipped** write where `get_pixel` is a lenient read: ij1 tests against
        `clipXMin`/`clipXMax`/`clipYMin`/`clipYMax`, which `ImageProcessor`'s constructor
        sets to the whole image and only `setClipRect` narrows. Nothing on this path calls
        `setClipRect`, so the clip is the array's own bounds and this is a bounds-checked
        `putPixel` — which matters, because `fill_line` is handed spans whose ends came out
        of the walk above and can be one past the edge.
        """
        if 0 <= x < self.width and 0 <= y < self.height:       # :385
            if self.is_float:                                  # FloatProcessor.java:405
                self.pixels[y, x] = np.float32(color)
            else:
                self.pixels[y, x] = color                      # :386

    def fill_line(self, x1, x2, y, color):
        """`fillLine`, :216-221 — a span, swapped into order first."""
        if x1 > x2:                                            # :217
            x1, x2 = x2, x1
        if not 0 <= y < self.height:                           # :218-219
            return
        lo = 0 if x1 < 0 else x1
        hi = self.width - 1 if x2 >= self.width else x2
        if lo <= hi:
            self.pixels[y, lo:hi + 1] = np.float32(color) if self.is_float else color

    # ------------------------------------------------------------------ the stacks
    def _push(self, x, y):
        """`push`, :188-201 — and the doubling is transcribed rather than inferred.

        ij1 grows **when `stackSize` reaches `maxStackSize` after the increment**
        (`:190`), i.e. one slot before the write at `:199-200` would be out of range, so
        the array is never full at rest. A Python list with `append` would be correct and
        would erase the test; the arrays are kept so that the branch exists.
        """
        self.stack_size += 1                                   # :189
        if self.stack_size == self.max_stack_size:             # :190
            self.xstack = self.xstack + [0] * self.max_stack_size   # :191-195
            self.ystack = self.ystack + [0] * self.max_stack_size
            self.max_stack_size *= 2                           # :197
        self.xstack[self.stack_size - 1] = x                   # :199
        self.ystack[self.stack_size - 1] = y                   # :200

    def _popx(self):
        """`popx`, :203-209 — **-1 when empty, and it does not pop.**

        The pair is asymmetric on purpose: `popx` peeks and answers the sentinel on an
        empty stack, `popy` is what decrements. So `fill`'s loop reads x, tests it against
        -1 to decide whether to return, and only then reads y — a `popx` that also
        decremented would underflow the moment the stack emptied.
        """
        if self.stack_size == 0:                               # :204-205
            return -1
        return self.xstack[self.stack_size - 1]                # :207

    def _popy(self):
        """`popy`, :210-214 — this is the one that shortens the stack."""
        value = self.ystack[self.stack_size - 1]               # :211
        self.stack_size -= 1                                   # :212
        return value                                           # :213

    # ------------------------------------------------------------------ the fills
    def fill(self, x, y, color):
        """`fill(int,int)`, :28-64 — 4-connected, and the one `Binary.fill` calls.

        **The first four statements are a probe and they are easy to read as a mistake**
        (`:31-35`): the seed pixel is painted, read back, and then *put back the way it
        was*, purely to discover whether painting it would change anything. If it would
        not — the seed already holds the fill colour — the whole fill is a no-op and the
        method returns `False` without pushing a single seed. That is what keeps
        `Binary.fill`'s border loops cheap: the left column is walked top to bottom and
        every background pixel on it seeds a fill, but the second and later seeds of one
        connected region have already been painted 127 and cost one probe each.

        It is also why the method has a return value at all. `Binary.fill` ignores it
        (`:190-195`), so this is the only place in PyFiji's path that reads it, and a
        caller that wanted *"did anything happen"* has it.

        **The span walk overshoots by one at both ends and then steps back** (`:44-47`):
        `x1` is decremented until the colour fails *or* the bounds test does, then
        incremented once; `x2` is incremented until the colour fails or `x2 < width` does,
        then decremented once. `get_pixel`'s docstring has the half of that which is not
        obvious.

        **`inScanLine` is per direction and is reset between them** (`:49`, `:55`). Each
        run of same-coloured pixels on the row above contributes exactly one seed — the
        leftmost of the run — and the flag is what suppresses the rest. Forgetting to reset
        it before the second loop would drop the first seed below the span whenever the
        span above ended inside a run, which is a fill that silently stops at a horizontal
        boundary.
        """
        width, height = self.width, self.height                # :29-30
        if not (0 <= x < width and 0 <= y < height):
            return False
        if self.is_float:
            color = float(color)  # Match the native double argument even for signaling NaNs.
        if (
            _fijera_accel is not None
            and os.environ.get("FIJERA_NO_ACCEL") != "1"
            and self.pixels.flags.c_contiguous
            and (
                self.pixels.dtype == np.float32
                or (self.pixels.dtype == np.uint8 and 0 <= color <= 255)
                or (self.pixels.dtype == np.uint16 and 0 <= color <= 65535)
                or (self.pixels.dtype == np.uint32 and 0 <= color <= 0xFFFFFFFF)
                or (self.pixels.dtype == np.int32 and -0x80000000 <= color <= 0x7FFFFFFF)
            )
        ):
            changed = bool(
                _fijera_accel.flood_fill_4(self.pixels, int(x), int(y), float(color))
            )
            if changed:
                self.stack_size = 0
            return changed
        seed_color = self.get_pixel(x, y)                      # :31
        self.fill_line(x, x, y, color)                         # :32
        new_color = self.get_pixel(x, y)                       # :33
        self.put_pixel(x, y, seed_color)                       # :34, putPixel of the old
        if seed_color == new_color:                            # :35
            return False
        self.stack_size = 0                                    # :36
        self._push(x, y)                                       # :37
        while True:                                            # :38
            x = self._popx()                                   # :39
            if x == -1:                                        # :40
                return True
            y = self._popy()                                   # :41
            if self.get_pixel(x, y) != seed_color:             # :42
                continue
            if not self.is_float:
                row = self.pixels[y]
                bad_left = np.flatnonzero(row[:x] != seed_color)
                x1 = int(bad_left[-1]) + 1 if bad_left.size else 0
                bad_right = np.flatnonzero(row[x + 1:] != seed_color)
                x2 = (x + int(bad_right[0])) if bad_right.size else (width - 1)
                self.fill_line(x1, x2, y, color)               # :48
                if y > 0:                                      # :49-54
                    sub = self.pixels[y - 1, x1:x2 + 1] == seed_color
                    if sub.any():
                        if sub[0]:
                            self._push(x1, y - 1)
                        if sub.size > 1:
                            for idx in (np.flatnonzero(~sub[:-1] & sub[1:]) + 1).tolist():
                                self._push(x1 + idx, y - 1)
                if y < height - 1:                             # :55-60
                    sub = self.pixels[y + 1, x1:x2 + 1] == seed_color
                    if sub.any():
                        if sub[0]:
                            self._push(x1, y + 1)
                        if sub.size > 1:
                            for idx in (np.flatnonzero(~sub[:-1] & sub[1:]) + 1).tolist():
                                self._push(x1 + idx, y + 1)
            else:
                x1 = x                                         # :43
                x2 = x
                while self.get_pixel(x1, y) == seed_color and x1 >= 0:   # :44
                    x1 -= 1
                x1 += 1                                        # :45
                while self.get_pixel(x2, y) == seed_color and x2 < width:  # :46
                    x2 += 1
                x2 -= 1                                        # :47
                self.fill_line(x1, x2, y, color)               # :48
                in_scan_line = False                           # :49
                for i in range(x1, x2 + 1):                    # :50
                    if (not in_scan_line and y > 0
                            and self.get_pixel(i, y - 1) == seed_color):   # :51-52
                        self._push(i, y - 1)
                        in_scan_line = True
                    elif (in_scan_line and y > 0
                          and self.get_pixel(i, y - 1) != seed_color):     # :53-54
                        in_scan_line = False
                in_scan_line = False                           # :55
                for i in range(x1, x2 + 1):                    # :56
                    if (not in_scan_line and y < height - 1
                            and self.get_pixel(i, y + 1) == seed_color):   # :57-58
                        self._push(i, y + 1)
                        in_scan_line = True
                    elif (in_scan_line and y < height - 1
                          and self.get_pixel(i, y + 1) != seed_color):     # :59-60
                        in_scan_line = False

    def fill8(self, x, y, color):
        """`fill8(int,int)`, :68-131 — 8-connected, and **no PyFiji row reaches it**.

        Transcribed rather than named absent, because the two methods differ by two
        paragraphs and the difference is the only thing that decides whether a diagonal
        pinch-point seals a region. A reader comparing them can see that here; a reader
        handed one method and a sentence about the other cannot. `edm.EDM.show_dialog`'s
        `outStack` branch is the same arrangement — transcribed and unasserted.

        Three divergences from `fill` above, all of them in this class's own text:

        * **the span walk is conditional** (`:84-90`): if the popped pixel is not the seed
          colour, `fill` *skips the seed entirely* (`:42`) and this one falls through to
          the diagonal pushes with `x1 == x2 == x`. So a seed whose pixel has already been
          painted still contributes four diagonal candidates here and none there.
        * **the four diagonals** (`:91-111`), pushed before the run scan and guarded on the
          span end being strictly inside the image.
        * `wm1`/`hm1` (`:71-72`) are `width-1`/`height-1` hoisted out of the loop; `fill`
          writes `height-1` inline and has no `wm1` because it never looks sideways.

        ij1's own callers: the macro function `floodFill(x,y,"8-connected")`
        (`Functions.java`) and `ij.plugin.frame.Recorder`'s replay of it. PyFiji has no
        macro interpreter (ADR 0008), so neither exists here.
        """
        width, height = self.width, self.height                # :69-70
        if not (0 <= x < width and 0 <= y < height):
            return False
        if self.is_float:
            color = float(color)
        if (
            _fijera_accel is not None
            and os.environ.get("FIJERA_NO_ACCEL") != "1"
            and self.pixels.flags.c_contiguous
            and (
                self.pixels.dtype == np.float32
                or (self.pixels.dtype == np.uint8 and 0 <= color <= 255)
                or (self.pixels.dtype == np.uint16 and 0 <= color <= 65535)
                or (self.pixels.dtype == np.uint32 and 0 <= color <= 0xFFFFFFFF)
                or (self.pixels.dtype == np.int32 and -0x80000000 <= color <= 0x7FFFFFFF)
            )
        ):
            changed = bool(
                _fijera_accel.flood_fill_8(self.pixels, int(x), int(y), float(color))
            )
            if changed:
                self.stack_size = 0
            return changed
        seed_color = self.get_pixel(x, y)                      # :71
        wm1 = width - 1                                        # :72
        hm1 = height - 1                                       # :73
        self.fill_line(x, x, y, color)                         # :74
        new_color = self.get_pixel(x, y)                       # :75
        self.put_pixel(x, y, seed_color)                       # :76
        if seed_color == new_color:                            # :77
            return False
        self.stack_size = 0                                    # :78
        self._push(x, y)                                       # :79
        while True:                                            # :80
            x = self._popx()                                   # :81
            if x == -1:                                        # :82
                return True
            y = self._popy()                                   # :83
            x1 = x                                             # :84
            x2 = x
            if self.get_pixel(x1, y) == seed_color:            # :85
                while self.get_pixel(x1, y) == seed_color and x1 >= 0:   # :86
                    x1 -= 1
                x1 += 1                                        # :87
                while self.get_pixel(x2, y) == seed_color and x2 < width:  # :88
                    x2 += 1
                x2 -= 1                                        # :89
                self.fill_line(x1, x2, y, color)               # :90
            if y > 0:                                          # :91
                if x1 > 0 and self.get_pixel(x1 - 1, y - 1) == seed_color:   # :92-95
                    self._push(x1 - 1, y - 1)
                if x2 < wm1 and self.get_pixel(x2 + 1, y - 1) == seed_color:  # :97-100
                    self._push(x2 + 1, y - 1)
            if y < hm1:                                        # :103
                if x1 > 0 and self.get_pixel(x1 - 1, y + 1) == seed_color:   # :104-107
                    self._push(x1 - 1, y + 1)
                if x2 < wm1 and self.get_pixel(x2 + 1, y + 1) == seed_color:  # :109-112
                    self._push(x2 + 1, y + 1)
            in_scan_line = False                               # :115
            for i in range(x1, x2 + 1):                        # :116
                if (not in_scan_line and y > 0
                        and self.get_pixel(i, y - 1) == seed_color):   # :117-118
                    self._push(i, y - 1)
                    in_scan_line = True
                elif (in_scan_line and y > 0
                      and self.get_pixel(i, y - 1) != seed_color):     # :119-120
                    in_scan_line = False
            in_scan_line = False                               # :123
            for i in range(x1, x2 + 1):                        # :124
                if (not in_scan_line and y < hm1
                        and self.get_pixel(i, y + 1) == seed_color):   # :125-126
                    self._push(i, y + 1)
                    in_scan_line = True
                elif (in_scan_line and y < hm1
                      and self.get_pixel(i, y + 1) != seed_color):     # :127-128
                    in_scan_line = False

    # ------------------------------------------------- the one ParticleAnalyzer calls
    def _in_particle(self, x, y, level1, level2):
        """`inParticle`, :179-186 — the threshold test, and it is **inclusive both ends**.

            if (isFloat) return ip.getPixelValue(x,y)>=level1 && ip.getPixelValue(x,y)<=level2;
            else { int v = ip.getPixel(x,y); return v>=level1 && v<=level2; }

        `wand.Wand._inside` asks the same question of the same pixels and
        `ParticleAnalyzer.analyzeParticle` depends on the two agreeing: the wand traces the
        outline and this fills it, so a disagreement of one comparison would leave a rim
        unfilled and the scan would re-enter the particle it had just measured. Written as
        ij1 writes it rather than delegated to the wand for that reason — the agreement is
        a property of two transcriptions and not of one shared helper.

        **Out of bounds is 0 on both arms**, which is `get_pixel`'s docstring and is also
        `FloatProcessor.getPixelValue`'s. The span walks below overshoot by one at each end
        and rely on it exactly as `fill`'s do.
        """
        if self.is_float:                                      # :180
            inside = 0 <= x < self.width and 0 <= y < self.height
            value = float(self.pixels[y, x]) if inside else 0.0
            return level1 <= value <= level2                   # :181
        return level1 <= self.get_pixel(x, y) <= level2        # :183-184

    def particle_analyzer_fill(self, x, y, level1, level2, mask, bounds, color):
        """`particleAnalyzerFill`, :136-177 — **two fills from one walk, at two origins.**

            mask.setColor(0); mask.fill(); mask.setColor(255);
            ... fillLine(mask, x1-bounds.x, x2-bounds.x, y-bounds.y);
                fillLine(ip, x1, x2, y);

        Every span found is written twice: into the caller's `mask` in the bounding box's
        coordinates, and into this class's own pixels in the image's. The first is the
        answer — *which pixels of this particle's box are the particle* — and the second is
        the bookkeeping that keeps the walk from re-entering it.

        **The mask it is handed comes in holding the wand's outline and goes out holding
        the flood**, which is the point of the method and is why `:144-145` clears it
        first: `ParticleAnalyzer.analyzeParticle:887-888` sets the polygon mask and then
        calls this, so a traced region with an interior hole arrives as a filled polygon
        and leaves with the hole cut back out. `INCLUDE_HOLES` is the checkbox that skips
        the call, so the option reads backwards in the source — `floodFill` is true when
        *Include holes* is **clear** (`ParticleAnalyzer.java:478`).

        **`:140`'s shortcut is the whole-image case and it is not an optimisation.** With a
        seed at the origin, an 8-bit image and a 0-255 threshold every pixel is in the
        particle, so the walk would visit the lot; ij1 calls `ip.fill()` instead and
        returns **without touching the mask at all**, so the caller keeps the polygon mask
        it set. `ParticleAnalyzer.analyze:634` is the other half of that pair — it sets
        `done` on the same four conditions so the scan stops after one particle. `ip.fill()`
        is over the processor's own roi and `ipf` is a fresh `duplicate()`, whose roi is the
        whole image.

        `color` is a parameter rather than `ip`'s `fgColor`, for `fill`'s reason.
        """
        width, height = self.width, self.height                # :137-138
        level1, level2 = float(level1), float(level2)
        if self.is_float:
            color = float(color)
        bx, by = bounds[0], bounds[1]
        if (
            _fijera_accel is not None
            and os.environ.get("FIJERA_NO_ACCEL") != "1"
            and self.pixels.flags.c_contiguous
            and mask.flags.c_contiguous
            and mask.dtype == np.uint8
            and (
                self.pixels.dtype == np.float32
                or (self.pixels.dtype == np.uint8 and 0 <= color <= 255)
                or (self.pixels.dtype == np.uint16 and 0 <= color <= 65535)
                or (self.pixels.dtype == np.uint32 and 0 <= color <= 0xFFFFFFFF)
                or (self.pixels.dtype == np.int32 and -0x80000000 <= color <= 0x7FFFFFFF)
            )
        ):
            _fijera_accel.flood_fill_particle(
                self.pixels, int(x), int(y), level1, level2,
                mask, int(bx), int(by), float(color),
            )
            self.stack_size = 0
            return
        if (x == 0 and y == 0 and level1 == 0.0 and level2 == 255.0   # :140
                and self.bit_depth == 8):
            self.pixels[:, :] = color                          # :141
            return                                             # :142
        mask[:, :] = 0                                         # :144-145
        # `:146`'s `mask.setColor(255)` is the colour `_fill_mask_line` writes.
        self.stack_size = 0                                    # :147
        self._push(x, y)                                       # :148
        pixels = self.pixels
        is_float = self.is_float
        fill_val = np.float32(color) if is_float else color
        mask_h, mask_w = mask.shape
        bw = bounds[2] if len(bounds) >= 3 else mask_w
        base_lo = max(0, bx - 1)
        base_hi = min(width, bx + bw + 1)
        ext_step = max(bw, 64)
        push = self._push
        while True:                                            # :149
            x = self._popx()                                   # :150
            if x == -1:                                        # :151
                return
            y = self._popy()                                   # :152
            if not (0 <= x < width and 0 <= y < height):       # :153
                continue
            if not (level1 <= float(pixels[y, x]) <= level2):  # :153
                continue

            # Guarded scanline window `[max(0, bx-1) : min(w, bx+bw+1)]`, widened to
            # contain `x` and extended outward whenever a run reaches either boundary
            # (handles 8-connected bounds-escaping fills bit-for-bit).
            win_lo = base_lo if x > base_lo else max(0, x - 1)
            win_hi = base_hi if x + 1 < base_hi else min(width, x + 2)
            sub = pixels[y, win_lo:win_hi]
            if win_hi - win_lo <= 64:
                vals = sub.tolist()
                rx = x - win_lo
                i = rx - 1
                while i >= 0 and level1 <= vals[i] <= level2:
                    i -= 1
                if i >= 0:
                    x1 = win_lo + i + 1
                elif win_lo == 0:
                    x1 = 0
                else:
                    lo_end = win_lo
                    while lo_end > 0:
                        lo_start = max(0, lo_end - ext_step)
                        ext = pixels[y, lo_start:lo_end]
                        ext_cmp = ext.astype(np.float64, copy=False) if is_float else ext
                        ext_bad = np.flatnonzero(~((ext_cmp >= level1) & (ext_cmp <= level2)))
                        if ext_bad.size:
                            x1 = lo_start + int(ext_bad[-1]) + 1
                            break
                        lo_end = lo_start
                    else:
                        x1 = 0
                n_vals = len(vals)
                j = rx + 1
                while j < n_vals and level1 <= vals[j] <= level2:
                    j += 1
                if j < n_vals:
                    x2 = win_lo + j - 1
                elif win_hi == width:
                    x2 = width - 1
                else:
                    hi_start = win_hi
                    while hi_start < width:
                        hi_end = min(width, hi_start + ext_step)
                        ext = pixels[y, hi_start:hi_end]
                        ext_cmp = ext.astype(np.float64, copy=False) if is_float else ext
                        ext_bad = np.flatnonzero(~((ext_cmp >= level1) & (ext_cmp <= level2)))
                        if ext_bad.size:
                            x2 = hi_start + int(ext_bad[0]) - 1
                            break
                        hi_start = hi_end
                    else:
                        x2 = width - 1
            else:
                sub_cmp = sub.astype(np.float64, copy=False) if is_float else sub
                sub_in = (sub_cmp >= level1) & (sub_cmp <= level2)
                rx = x - win_lo
                bad_left = np.flatnonzero(~sub_in[:rx])        # :155-156
                if bad_left.size:
                    x1 = win_lo + int(bad_left[-1]) + 1
                elif win_lo == 0:
                    x1 = 0
                else:
                    lo_end = win_lo
                    while lo_end > 0:
                        lo_start = max(0, lo_end - ext_step)
                        ext = pixels[y, lo_start:lo_end]
                        ext_cmp = ext.astype(np.float64, copy=False) if is_float else ext
                        ext_bad = np.flatnonzero(~((ext_cmp >= level1) & (ext_cmp <= level2)))
                        if ext_bad.size:
                            x1 = lo_start + int(ext_bad[-1]) + 1
                            break
                        lo_end = lo_start
                    else:
                        x1 = 0
                bad_right = np.flatnonzero(~sub_in[rx + 1:])   # :157-158
                if bad_right.size:
                    x2 = x + int(bad_right[0])
                elif win_hi == width:
                    x2 = width - 1
                else:
                    hi_start = win_hi
                    while hi_start < width:
                        hi_end = min(width, hi_start + ext_step)
                        ext = pixels[y, hi_start:hi_end]
                        ext_cmp = ext.astype(np.float64, copy=False) if is_float else ext
                        ext_bad = np.flatnonzero(~((ext_cmp >= level1) & (ext_cmp <= level2)))
                        if ext_bad.size:
                            x2 = hi_start + int(ext_bad[0]) - 1
                            break
                        hi_start = hi_end
                    else:
                        x2 = width - 1

            my = y - by
            if 0 <= my < mask_h:                               # :159
                mlo = x1 - bx
                if mlo < 0:
                    mlo = 0
                mhi = x2 - bx
                if mhi >= mask_w:
                    mhi = mask_w - 1
                if mlo <= mhi:
                    mask[my, mlo:mhi + 1] = 255
            pixels[y, x1:x2 + 1] = fill_val                    # :160
            if x1 > 0:                                         # :162
                x1 -= 1
            if x2 < width - 1:
                x2 += 1
            span_len = x2 - x1 + 1
            if y > 0:                                          # :163-167
                ny = y - 1
                if span_len <= 64:
                    in_run = False
                    for idx, v in enumerate(pixels[ny, x1:x2 + 1].tolist()):
                        if level1 <= v <= level2:
                            if not in_run:
                                push(x1 + idx, ny)
                                in_run = True
                        elif in_run:
                            in_run = False
                else:
                    above = pixels[ny, x1:x2 + 1]
                    above_cmp = above.astype(np.float64, copy=False) if is_float else above
                    sub_n = (above_cmp >= level1) & (above_cmp <= level2)
                    if sub_n.any():
                        if sub_n[0]:
                            push(x1, ny)
                        if sub_n.size > 1:
                            for idx in (np.flatnonzero(~sub_n[:-1] & sub_n[1:]) + 1).tolist():
                                push(x1 + idx, ny)
            if y < height - 1:                                 # :170-174
                ny = y + 1
                if span_len <= 64:
                    in_run = False
                    for idx, v in enumerate(pixels[ny, x1:x2 + 1].tolist()):
                        if level1 <= v <= level2:
                            if not in_run:
                                push(x1 + idx, ny)
                                in_run = True
                        elif in_run:
                            in_run = False
                else:
                    below = pixels[ny, x1:x2 + 1]
                    below_cmp = below.astype(np.float64, copy=False) if is_float else below
                    sub_n = (below_cmp >= level1) & (below_cmp <= level2)
                    if sub_n.any():
                        if sub_n[0]:
                            push(x1, ny)
                        if sub_n.size > 1:
                            for idx in (np.flatnonzero(~sub_n[:-1] & sub_n[1:]) + 1).tolist():
                                push(x1 + idx, ny)


def _fill_mask_line(mask, x1, x2, y):
    """`fillLine(ImageProcessor,int,int,int)`, :216-221, aimed at the **caller's** mask.

    A free function rather than a method because the array is not this filler's: the mask
    belongs to `ParticleAnalyzer`, lives in the particle's bounding box and has a different
    shape from `self.pixels`. ij1 can write `fillLine(mask, ...)` because its `fillLine`
    takes the processor as an argument; the method above is bound to one array, and the two
    call sites in `particle_analyzer_fill` are the reason this split exists at all.

    **Clipped, because `drawPixel` is** (`ByteProcessor.java:384-387`, and `draw_pixel`'s
    docstring here). The spans arrive in image coordinates shifted by the box's origin, and
    a 4-connected flood can reach past the box an 8-connected outline drew — so a span
    really does run off the mask. It is discarded rather than wrapped, which is what a
    negative index into a numpy array would have done instead.
    """
    if x1 > x2:                                                # :217
        x1, x2 = x2, x1
    height, width = mask.shape
    if not 0 <= y < height:
        return
    lo = max(x1, 0)
    hi = min(x2, width - 1)
    if lo <= hi:
        mask[y, lo:hi + 1] = 255                               # :218-219
