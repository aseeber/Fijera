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

NOT TRANSCRIBED
===============

`particleAnalyzerFill` (`:135-176`) is absent rather than stubbed. Its only caller in the
pinned tree is `ij.plugin.filter.ParticleAnalyzer`, which PyFiji does not have —
`src/pyfiji/ij1/particle_analyzer.py:80` names this class as one of the two things that
row waits on — and its signature takes a second `ImageProcessor` to write a mask into plus
the `Rectangle` that mask is offset by. How a second processor and its bounds arrive is a
question about `ParticleAnalyzer`'s own transcription, and answering it before that
ticket reads its reference would be deciding an interface from the wrong end.
`gaussian_blur.run`'s ruling on ij1's unread `Rectangle roi` is the same one.
"""
from __future__ import annotations

#: `:13` — *"will be increased as needed"*. The stacks double in `_push` when they fill
#: (`:190-198`), so this is a starting size and never a limit; transcribed because the
#: doubling is what `stackSize==maxStackSize` tests against and a Python list would have
#: erased both the field and the branch.
MAX_STACK_SIZE = 500


class FloodFiller:
    """`ij.process.FloodFiller` over a mutable 2-D `uint8` array."""

    def __init__(self, pixels):
        """`FloodFiller(ImageProcessor ip)`, :21-24.

        `isFloat = ip instanceof FloatProcessor` (`:23`) is **absent**: its one reader is
        `inParticle` (`:179-186`), which belongs to `particleAnalyzerFill`, and that method
        is not here. A field nothing reads is a state PyFiji and ij1 would not share —
        `edm.EDM.__init__`'s ruling on `private String command`.
        """
        self.pixels = pixels                  # :22
        self.height, self.width = pixels.shape
        self.max_stack_size = MAX_STACK_SIZE  # :13
        self.xstack = [0] * self.max_stack_size   # :14
        self.ystack = [0] * self.max_stack_size   # :15
        self.stack_size = 0                   # :16

    # ------------------------------------------------------------------ the pixels
    def get_pixel(self, x, y):
        """`ByteProcessor.getPixel(int,int)`, ByteProcessor.java:243-248 — **0 outside**.

        Not an error and not a clamp: a read off the edge answers 0. Both scan-line walks
        below rely on it, and they rely on it in a way that looks like a bug and is not:

            while (ip.getPixel(x1,y)==color && x1>=0) x1--;

        The bounds test is **after** the pixel read and joined by `&&`, so at `x1 == -1`
        the read happens first and answers 0. When the colour being followed *is* 0 — which
        is `Fill Holes` on a white-background image, where `Binary.fill`'s `background` is
        0 — the first conjunct is true and only the second stops the loop. One step further
        left and the walk would run off the array; it does not, because `x1>=0` fails on
        exactly that step.
        """
        if 0 <= x < self.width and 0 <= y < self.height:       # :244
            return int(self.pixels[y, x])                      # :245
        return 0                                               # :247

    def draw_pixel(self, x, y, color):
        """`ByteProcessor.drawPixel(int,int)`, ByteProcessor.java:384-387.

        A **clipped** write where `get_pixel` is a lenient read: ij1 tests against
        `clipXMin`/`clipXMax`/`clipYMin`/`clipYMax`, which `ImageProcessor`'s constructor
        sets to the whole image and only `setClipRect` narrows. Nothing on this path calls
        `setClipRect`, so the clip is the array's own bounds and this is a bounds-checked
        `putPixel` — which matters, because `fill_line` is handed spans whose ends came out
        of the walk above and can be one past the edge.
        """
        if 0 <= x < self.width and 0 <= y < self.height:       # :385
            self.pixels[y, x] = color                          # :386

    def fill_line(self, x1, x2, y, color):
        """`fillLine`, :216-221 — a span, swapped into order first."""
        if x1 > x2:                                            # :217
            x1, x2 = x2, x1
        for x in range(x1, x2 + 1):                            # :218-219
            self.draw_pixel(x, y, color)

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
        seed_color = self.get_pixel(x, y)                      # :31
        self.fill_line(x, x, y, color)                         # :32
        new_color = self.get_pixel(x, y)                       # :33
        self.draw_pixel(x, y, seed_color)                      # :34, putPixel of the old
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
            x1 = x                                             # :43
            x2 = x
            while self.get_pixel(x1, y) == seed_color and x1 >= 0:   # :44
                x1 -= 1
            x1 += 1                                            # :45
            while self.get_pixel(x2, y) == seed_color and x2 < width:  # :46
                x2 += 1
            x2 -= 1                                            # :47
            self.fill_line(x1, x2, y, color)                   # :48
            in_scan_line = False                               # :49
            for i in range(x1, x2 + 1):                        # :50
                if (not in_scan_line and y > 0
                        and self.get_pixel(i, y - 1) == seed_color):   # :51-52
                    self._push(i, y - 1)
                    in_scan_line = True
                elif (in_scan_line and y > 0
                      and self.get_pixel(i, y - 1) != seed_color):     # :53-54
                    in_scan_line = False
            in_scan_line = False                               # :55
            for i in range(x1, x2 + 1):                        # :56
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
        seed_color = self.get_pixel(x, y)                      # :71
        wm1 = width - 1                                        # :72
        hm1 = height - 1                                       # :73
        self.fill_line(x, x, y, color)                         # :74
        new_color = self.get_pixel(x, y)                       # :75
        self.draw_pixel(x, y, seed_color)                      # :76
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
