"""TRANSCRIPTION — ij/plugin/filter/SaltAndPepper.java, and `Process ▸ Noise ▸ Salt and
Pepper`.

Forty-four lines of ij1, four methods, one number and no dialog of its own — and the
smallest class in this port whose row cannot be reproduced by running it twice
([#432](https://github.com/aseeber/PyFiji/issues/432)).

    setup(arg, imp)   IJ.setupDialog(imp, DOES_8G+DOES_8C+SUPPORTS_MASKING)    :12-14
    run(ip)           add(ip, 0.05)                                            :16-18
    rand(min, max)    min + r.nextInt(max-min)                                 :20-22
    add(ip, percent)  n/2 turns of: one pixel to 255, one to 0                 :24-42

THE GENERATOR WAS ALREADY HERE; THE SEED NEVER WAS
==================================================

`java_random.Random` has been in this tree since
[#93](https://github.com/aseeber/PyFiji/issues/93), because `File ▸ New ▸ Image...`'s `Noise`
fill needed it. What this row needs that #93's did not is **`nextInt(int)`** — the bounded
overload — and that method is the first of `java.util.Random`'s that is not a straight-line
draw. It has two arms and a loop, and *which* arm runs is decided by the **selection's width
and height**:

    int r = next(31);
    int m = bound - 1;
    if ((bound & m) == 0)                 // a power of two
        r = (int)((bound * (long)r) >> 31);
    else
        for (int u = r; u - (r = u % bound) + m < 0; u = next(31))
            ;

So `Salt and Pepper` over a 16-wide selection and over a 24-wide one run **different
algorithms**, one pixel of width apart, and the loop's condition is a signed-32-bit overflow
test that cannot fire in Python at all unless it is written out. `java_random.Random.next_int_bound` is
that transcription and `docs/wayfinder/salt-and-pepper-reference.tsv`'s `nextint` group is
fourteen bounds of evidence for it.

**Neither arm is reachable at its interesting end from a menu click, and one is not reachable
at all.** `nextInt` refuses a bound of zero or less with an `IllegalArgumentException`, and
`add` cannot produce one: a selection wholly off the image becomes `0,0,0,0`
(`ImageProcessor.java:844-882`), which makes `n` zero at `:26` and the loop at `:34` never
enters — so the guard that saves `rand` lives in a different statement, three lines earlier,
and by accident. The reference reaches the refusal through the **public** `rand` door, which
is the only door there is.

THE ROW IS A DRAW, AND THE INSTRUMENT MAY SEED IT WHERE A USER MAY NOT
======================================================================

`docs/wayfinder/cell-reproducibility.tsv:269` recorded this row's `img.px` as **moved** across
two runs of a real Fiji — two different images, and the two digests are draws that no file
here may spell (`tools/sampled_cells.py --check` is the ratchet, and it caught this paragraph
spelling one) — and `sampled-cells.tsv:13` says why no seed can fix it:
*"`SaltAndPepper.r` is a field initialiser"*. `ImageProcessor.setRandomSeed`
arms `ImageProcessor.rnd` (`:117`), a **static** belonging to `noise`; this class constructs
its own `Random` at `:10` and no macro, no dialog and no preference reaches it. `Add Noise`
one row above is seedable through the macro interpreter and this row is not, and the two sit
in the same submenu.

That is a fact about a user's reach, not about an oracle's. `tools/salt_and_pepper_reference.js`
installs a seeded generator in that field by reflection, so every `add` and `row` row of the
reference is graded **pixel for pixel** rather than statistically — and PyFiji's own tests
reach the same field with a plain assignment, which is the whole of the asymmetry: what costs
ij1 a `setAccessible(true)` costs this module an `=`, and **neither is something a click can
do**. The reference's `unseeded` group is the control that keeps the two claims apart.

WHAT `add` DOES THAT ITS FOUR STATEMENTS DO NOT SAY
===================================================

**1. Fewer than 40 pixels and the row does nothing at all.** `n` is `(int)(0.05*w*h)` and the
loop runs `n/2` times in `int`, so `w*h` must reach **40** before a single pixel is written —
a 5×8 selection is the smallest that does anything and a 4×8 one is a click that reports
success and changes nothing. Measured: `under8` and `tiny8` in the reference come back with
`changed=0` and the generator's state untouched.

**2. An odd `n` loses a pixel.** `n/2` is Java integer division, and each turn writes one 255
*and* one 0 — so `n=19` on a 24×16 image is nine turns and **eighteen** writes. The count is
never `n`; it is `2*(n/2)`.

**3. The same pixel can be drawn twice, and the image cannot show it.** Nothing excludes a
coordinate already written, so `salt` and `pepper` in the reference's `value` column are
*upper*-bounded by `n/2` and usually below it. The only witness of a collision is the
generator's state, which is why `rng` is a column: four `next(31)` draws are consumed per
turn whatever the pixels do.

**4. It indexes with the image's width and not the selection's.** `pixels[ry*width+rx]` at
`:37` reads `width = ip.getWidth()` from `:29`, where `rx` and `ry` are already absolute.
A transcription that used `roi.width` agrees on every selection that starts at the origin,
which is why the reference's `inner` rectangle starts at x=5.

**5. The type test is on the array, not on the processor.** `:27` is `(byte[])ip.getPixels()`
and nothing else checks anything, so a 16-bit image reaches this method as a
`ClassCastException` rather than a refusal — and an **8-bit colour** image passes, because its
`ByteProcessor` holds a `byte[]` like any other. That is what `DOES_8C` is doing in the flags
at `:13`: the declaration is what keeps the other three types away from a cast that has no
opinion about colour models. `PlugInFilterRunner`'s type check is the refusal a user meets;
the `type` group of the reference is what the cast does when nothing checks first.

WHAT THE REFERENCE MEASURED
===========================

`docs/wayfinder/salt-and-pepper-reference.tsv` is ij1 1.54p answering for itself under `jjs`
with no Fiji running, built by `tools/salt_and_pepper_reference.js` and diffed cell for cell
by `tools/salt_and_pepper_survey.py --compare`. Findings in
`docs/wayfinder/salt-and-pepper-rows.md`.

**The one thing it cannot reach is the dialog**, and this class does not own it:
`IJ.setupDialog`'s stack arm is a modal `YesNoCancelDialog`, the same box every `DOES_*`
filter reaches with a stack in front of it. ~~*"that `ij.setup_dialog` refuses by name"*~~
— **built by [#620](https://github.com/aseeber/PyFiji/issues/620)**, so the arm now asks
*Process all 17 images?* and takes one of three answers, and
`tests/test_salt_and_pepper.py` drives all three. A single-plane image takes
`IJ.java:1293`'s bare return and never sees it.
"""
from __future__ import annotations

import numpy as np

from pyfiji.ij1 import float_processor, image_processor, java_random, plugin_filter

#: `SaltAndPepper.run:17` — `add(ip, 0.05)`, and the number
#: `docs/wayfinder/sampled-cells.tsv:13` says a discharge of this row must assert.
#:
#: **It is the only number in the class**, it is not a preference, and no dialog offers it —
#: `Add Specified Noise...` one row above is the same submenu's answer to *"let me type the
#: amount"*, and its standard deviation is a static this one has no equivalent of. Named
#: rather than inlined so the assertion `sampled-cells.tsv` asks for has something to name.
PERCENT = 0.05


class SaltAndPepper:
    """`SaltAndPepper implements PlugInFilter`, and it carries **one** field (`:10`).

    `Random r = new Random()` is a *field initialiser*, so the generator exists before
    `setup` runs and belongs to the instance. `PlugInFilterRunner` builds one instance per
    click, so a stack's slices share a stream and two clicks do not — and nothing outside the
    instance can reach it, which is the module docstring's subject.

    There is no `arg` field and no `imp` field. `setup` stores neither of its parameters, so
    this class is the one in the port whose `run` cannot be told which row called it —
    `Shadows` and `Filters` both dispatch on a stored `arg` and this one has a single row to
    be.
    """

    def __init__(self):
        #: `:10`. Unseeded, exactly as `new Random()` is — `java_random.Random()`'s own
        #: docstring is the account of what stands in for ij1's `seedUniquifier ^ nanoTime`.
        self.r = java_random.Random()

    def setup(self, arg: str, imp) -> int:
        """`setup(String, ImagePlus)`, SaltAndPepper.java:12-14 — **one statement.**

            return IJ.setupDialog(imp, DOES_8G+DOES_8C+SUPPORTS_MASKING);

        It refuses nothing, stores nothing and does not look at `arg` — so
        `setup("anything", imp)` and `setup("", imp)` are the same call, which the
        reference's `row` and `setup` groups drive at two spellings rather than assert.

        **`DOES_8G+DOES_8C+SUPPORTS_MASKING` is 67**, where `Filters`' six rows are 93 and
        `Process ▸ Shadows`' nine are 95. Written as ij1's sum rather than as the number,
        because the number is only meaningful beside those two and what it says is that this
        row takes **one** pixel type where they take five and four: an 8-bit `ByteProcessor`,
        with or without a colour model. `add`'s cast at `:27` is why.

        `SUPPORTS_MASKING` means the *runner* restores the outside of a non-rectangular
        selection after this returns (`PlugInFilterRunner.java:271`); nothing here consults a
        mask, and nothing in ij1's version does either.

        **A click with a stack in front then reaches `IJ.setupDialog`'s modal
        `YesNoCancelDialog`**, built since #620: Cancel is `DONE`, Yes adds `DOES_STACKS`,
        No returns these flags unchanged. A single-plane image takes `IJ.java:1293`'s bare
        return and the row runs end to end without it.
        """
        from pyfiji.ij1.ij import setup_dialog

        return setup_dialog(imp, plugin_filter.DOES_8G                 # :13
                            + plugin_filter.DOES_8C
                            + plugin_filter.SUPPORTS_MASKING)

    def run(self, plane, *, roi=None, mask=None, snapshot=None):
        """`run(ImageProcessor)`, SaltAndPepper.java:16-18 — `add(ip, 0.05)` and nothing else.

        `plugin_filter_runner`'s contract: a `Plane` in, a `Plane` out, with the roi, the
        mask and the snapshot as parameters where ij1 keeps them on the processor.

        **`mask` and `snapshot` are accepted and not read.** The mask is the runner's to
        restore (see `setup`), and no statement of this class reads a snapshot — `Shadows`
        needs one for `ip.reset()` and this class has no equivalent.
        """
        return self.add(plane, PERCENT, roi=roi)                       # :17

    def rand(self, min_value: int, max_value: int) -> int:
        """`rand(int,int)`, SaltAndPepper.java:20-22 — `min + r.nextInt(max-min)`.

        **Public, and the only method of the class that is pure arithmetic over the
        generator**, which is what makes it the door the reference grades `nextInt` through.
        The bound it passes is `max-min`, and `add` always hands it a selection's width or
        height — so the bound is a *dimension*, and
        `java_random.Random.next_int_bound`'s power-of-two arm is selected by whether that
        dimension is one.

        `min` and `max` are ij1's parameter names and are spelled with a trailing underscore
        here only because `min` is a Python builtin.

        **Its refusal is unreachable from `add`.** `nextInt` throws when `max-min` is zero or
        negative, and `add` computes `n` from the same rectangle three lines before it starts
        drawing — a zero-width selection gives `n == 0` and no draw at all. The module
        docstring has the whole of that accident.
        """
        return min_value + self.r.next_int_bound(max_value - min_value)   # :21

    def add(self, plane, percent: float, roi=None):
        """`add(ImageProcessor, double)`, SaltAndPepper.java:24-42 — the whole row.

            Rectangle roi = ip.getRoi();
            int n = (int)(percent*roi.width*roi.height);
            byte[] pixels = (byte[])ip.getPixels();
            int rx, ry;
            int width = ip.getWidth();
            int xmin = roi.x;   int xmax = roi.x+roi.width;
            int ymin = roi.y;   int ymax = roi.y+roi.height;
            for (int i=0; i<n/2; i++) {
                rx = rand(xmin, xmax);  ry = rand(ymin, ymax);
                pixels[ry*width+rx] = (byte)255;
                rx = rand(xmin, xmax);  ry = rand(ymin, ymax);
                pixels[ry*width+rx] = (byte)0;
            }

        **Four draws per turn and the order is the answer.** x then y for the 255, x then y
        for the 0 — any other order produces a different image from the same seed, and the
        reference's `rng` column is what catches a transcription that got it right for the
        wrong reason: the end state is a function of the *number* of draws, and the pixels are
        a function of their *order*, so the two columns fail independently.

        **`n` is computed before the cast, and both before the loop.** The statement order is
        kept because it is what makes the `type` group's `ClassCastException` arrive at `:27`
        rather than at `:37` — ij1 has already decided how many turns to take by the time it
        finds out the pixels are the wrong kind.

        `(int)(percent*roi.width*roi.height)` is a **Java** narrowing cast, which saturates
        where Python's `int()` truncates and raises on NaN, so it is `float_processor.java_int`
        — the same door `image_processor._reseed` uses for `(int)seed`. The multiply is
        left-to-right in `double`, which is ij1's own association and is kept: no pair of
        dimensions under 200 makes the two orders disagree, so this is a habit rather than a
        measured divergence, and it is written as the habit.

        `n/2` is Java's truncate-toward-zero division. For a negative `percent` — `add`'s
        public door reaches one and no click does — Java gives `-1` where Python's `//` gives
        `-2`, and both make `range()` empty, so the difference is unobservable **here** and is
        transcribed anyway rather than left as a coincidence for the next caller to inherit.

        **The plane comes back new.** ij1 writes into the array it was handed; `Plane` is
        frozen, so this copies once and returns `plane.like(...)`, which is what every other
        filter in this port does.
        """
        rect = image_processor.set_roi(plane, roi)                     # :25
        x, y, w, h = rect                                              # :30-33
        n = int(float_processor.java_int(percent * w * h))             # :26
        if plane.pixels.dtype != np.uint8:                             # :27
            # `(byte[])ip.getPixels()`. ij1 has no type check here at all — the cast is the
            # check, and it is on the **array**, so `COLOR_256` passes and the other three
            # types throw. ADR 0005: the defect is reproduced at the statement that has it.
            raise TypeError(f"{plane.pixels.dtype} cannot be cast to uint8")
        pixels = np.array(plane.pixels, dtype=np.uint8, copy=True)
        width = plane.width                                            # :29
        xmin, xmax = x, x + w                                          # :30-31
        ymin, ymax = y, y + h                                          # :32-33
        flat = pixels.reshape(-1)
        for _ in range(_java_halve(n)):                                # :34
            rx = self.rand(xmin, xmax)                                 # :35
            ry = self.rand(ymin, ymax)                                 # :36
            flat[ry * width + rx] = 255                                # :37
            rx = self.rand(xmin, xmax)                                 # :38
            ry = self.rand(ymin, ymax)                                 # :39
            flat[ry * width + rx] = 0                                  # :40
        return plane.like(pixels)


def _java_halve(n: int) -> int:
    """`n/2` where `n` is a Java `int` — truncation toward zero, not a floor.

    One function rather than an inline `//`, because the two rules agree on every value this
    row can produce and disagree on the ones `add`'s public door can: `-3/2` is `-1` in Java
    and `-2` in Python. Both make `for (i=0; i<n/2; i++)` an empty loop, so nothing in the
    reference can tell them apart — which is exactly the situation in which an inline `//`
    becomes a wrong rule that nothing will ever fail on. `add`'s docstring says the same
    thing about the statement it stands in for.
    """
    return n // 2 if n >= 0 else -((-n) // 2)


#: The one row, from `IJ_Props.txt:249` — `noise03="Salt and Pepper",ij.plugin.filter.SaltAndPepper`.
#:
#: **The argument is `""` and that is the live path, not a placeholder**: a bare class name in
#: the props file is `run("")` (`executer.MENU_ROWS`' contract), and this class's `setup`
#: ignores the string anyway, so the empty argument is the only one it could be.
#:
#: No `BUILT_LABELS`: the tuple is what tells `command_survey.is_built` which *arms* of a
#: multi-label module answer a click, and a module with one label has nothing to disambiguate
#: — `images_to_stack.py` is the precedent and `tests/test_command_registry.py`'s
#: `_multi_label_modules` is the rule.
MENU_ROWS = {
    "Salt and Pepper": "",                                   # IJ_Props.txt:249 noise03
}
MENU_COMMAND = SaltAndPepper
