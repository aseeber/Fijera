"""TRANSCRIPTION — ij/plugin/filter/Shadows.java, and the nine rows of `Process ▸ Shadows`.

Ninety-nine lines of ij1, eight of whose methods are two statements each — a nine-integer
kernel and `ip.convolve3x3(kernel)` — and `Shadows Demo`, which runs all eight twenty times
([#433](https://github.com/aseeber/PyFiji/issues/433)).

**So the whole ticket is one door, and the door was not built.** `convolve3x3` is abstract
on `ImageProcessor` (`:2259`) with four overrides that agree only about which nine pixels
they read; `image_processor.convolve3x3` is the dispatcher and the four arms are in the
four processor modules. Nine rows, one method, and the reason this class earned a ticket of
its own is that its rows span no submenu boundary at all — they span a *type* boundary,
which the backlog does not model.

THE THREE THINGS THIS CLASS DOES NOT DO, AND ALL THREE ARE WORTH KNOWING
========================================================================

**1. It validates nothing.** `run`'s eight `else if`s (`:42-49`) end without an `else`, so
`Shadows` with a misspelled argument runs, touches nothing and reports success. Measured:
`shadows-reference.tsv`'s `setup/notadirection` rows return 95 like every other argument,
because `setup` (`:13-21`) does not look at `arg` except to compare it with `"demo"`.

**2. Its kernels all sum to 1, so the divide in `convolve3x3` is dead on every row here.**
`scale` is the kernel sum and the byte and short arms compute `(sum + scale/2)/scale`; with
`scale == 1` that is `sum`. The `if (scale==0) scale = 1` guard, the rounding term and
Java's truncate-toward-zero division are therefore **unreachable from this submenu**, and a
transcription graded only against these nine rows would be free to get all three wrong.
`tools/shadows_reference.js`'s `kernels` group exists for exactly that: five kernels no
menu row carries, put through the same public door.

**3. `Shadows Demo`'s `ip.reset()` usually resets nothing.** `update` (`:52-57`) ends in
`ip.reset()`, which is a no-op when the processor has no snapshot
(`ByteProcessor.java:175-178`) — and `PlugInFilterRunner.java:243` takes a snapshot for a
`SUPPORTS_MASKING` filter **only when the selection has a mask**, i.e. only when it is not
a rectangle. `Shadows` asks for no `SNAPSHOT` flag. So the demo over a whole image or a
rectangular selection composes 160 convolutions and ends black; over an oval one it undoes
each direction and ends where it started. Both are measured, in the reference's `demo`
group, and the two digests are nothing alike.

WHAT THE REFERENCE MEASURED AND WHAT IT DID NOT
===============================================

`docs/wayfinder/shadows-reference.tsv` is 289 rows of ij1 1.54p answering for itself under
`jjs` with no Fiji running, built by `tools/shadows_reference.js` and diffed cell for cell
by `tools/shadows_survey.py --compare`. Five groups: the eight directions over twelve
specimens, the same eight over four rectangles, `convolve3x3` with five kernels of its own,
`setup`'s thirty argument-by-image-shape combinations, and the demo loop with and without a
snapshot.

**One arm is not measured and is not transcribable either**: `:36-39`'s
`if (IJ.escapePressed()) { IJ.beep(); break; }`. PyFiji's `IJ.escape_pressed` is false in
every headless run — `rank_filters.run`'s `ip.reset()` arm is the same absence — so the
branch is written out and nothing reaches it. It is a *condition*, not a gap: the day the
UI can set the flag, the loop already stops.

**And `Shadows Demo`'s refusal is measured rather than read.** `setup:16-19` is the only
branch in this class that stops anything, and under `jjs` with no `ImageJ` instance
`IJ.error` is `System.out.println` (`IJ.java:805`, `:816-817`) rather than a dialog — so the
oracle could take the arm and read the message back out of `IJ.getErrorMessage()`. That one
cell is the whole of `Process ▸ Shadows ▸ Shadows Demo`'s invariant-tier evidence, and
`command-effects.a.tsv:281` is the same sentence measured a second way, in a real Fiji,
through the Log.
"""

import numpy as np

from pyfiji.ij1 import image_processor, plugin_filter

#: `Shadows.java:61`, `:66`, `:71`, `:76`, `:81`, `:86`, `:91`, `:96` — the eight kernels,
#: in `p1 p2 p3 / p4 p5 p6 / p7 p8 p9` order, keyed by the `IJ_Props.txt` argument that
#: reaches each (`shadows01`-`shadows08`, `:256-263`).
#:
#: They are a table here where ij1 spells each one inside its own method, and the reason is
#: that the eight methods are otherwise *identical* — two statements, one of which is the
#: same call — so writing them out eight times would hide the only thing that differs.
#: `north` and the seven below it are still eight functions, because eight is what the
#: menu shows and what `run` dispatches to.
#:
#: **Every one of them sums to 1.** The module docstring says what that costs.
KERNELS = {
    "north": (1, 2, 1, 0, 1, 0, -1, -2, -1),                 # :61
    "south": (-1, -2, -1, 0, 1, 0, 1, 2, 1),                 # :66
    "east": (-1, 0, 1, -2, 1, 2, -1, 0, 1),                  # :71
    "west": (1, 0, -1, 2, 1, -2, 1, 0, -1),                  # :76
    "northwest": (2, 1, 0, 1, 1, -1, 0, -1, -2),             # :81
    "southeast": (-2, -1, 0, -1, 1, 1, 0, 1, 2),             # :86
    "northeast": (0, 1, 2, -1, 1, 1, -2, -1, 0),             # :91
    "southwest": (0, -1, -2, 1, 1, -1, 2, 1, 0),             # :96
}

#: `:25` — `int iterations = 20`, a local of the `demo` arm and the only number in the
#: class. Named here because `run` reads it twice, as the bound and as the status line's
#: denominator, and ij1 writes it once.
DEMO_ITERATIONS = 20

#: The order `Shadows Demo` walks them in (`:28-35`), which is **clockwise from north** and
#: is not the order the menu lists (`IJ_Props.txt` interleaves, `north northeast east …`)
#: nor the order the class declares the methods (`north south east west …`). Three orders
#: for eight directions, and this is the one that decides the demo's pixels.
DEMO_ORDER = ("north", "northeast", "east", "southeast",
              "south", "southwest", "west", "northwest")


def _shadow(plane, direction: str, roi=None):
    """The body all eight of `:60-98` share: a kernel, and `ip.convolve3x3(kernel)`."""
    return image_processor.convolve3x3(plane, KERNELS[direction], roi=roi)


def north(plane, roi=None):
    """`north(ImageProcessor)`, Shadows.java:60-63."""
    return _shadow(plane, "north", roi)


def south(plane, roi=None):
    """`south(ImageProcessor)`, Shadows.java:65-68."""
    return _shadow(plane, "south", roi)


def east(plane, roi=None):
    """`east(ImageProcessor)`, Shadows.java:70-73."""
    return _shadow(plane, "east", roi)


def west(plane, roi=None):
    """`west(ImageProcessor)`, Shadows.java:75-78."""
    return _shadow(plane, "west", roi)


def northwest(plane, roi=None):
    """`northwest(ImageProcessor)`, Shadows.java:80-83."""
    return _shadow(plane, "northwest", roi)


def southeast(plane, roi=None):
    """`southeast(ImageProcessor)`, Shadows.java:85-88."""
    return _shadow(plane, "southeast", roi)


def northeast(plane, roi=None):
    """`northeast(ImageProcessor)`, Shadows.java:90-93."""
    return _shadow(plane, "northeast", roi)


def southwest(plane, roi=None):
    """`southwest(ImageProcessor)`, Shadows.java:95-98."""
    return _shadow(plane, "southwest", roi)


#: The eight, by the argument that selects them. `run`'s `:42-49` is this dict and an
#: absent key is its missing `else`.
DIRECTIONS = {
    "north": north, "northeast": northeast, "east": east, "southeast": southeast,
    "south": south, "southwest": southwest, "west": west, "northwest": northwest,
}


class Shadows:
    """`Shadows implements PlugInFilter`, and it carries two fields (`:10-11`).

    `arg` is written by `setup` and read by `run`, which is the only state in the class —
    the eight direction methods read neither field, which is why they are module functions
    above. `imp` is written by `setup` and read only by `update` (`:53`), for a redraw.
    """

    def __init__(self):
        self.arg = ""                                        # :10
        self.imp = None                                      # :11

    def setup(self, arg: str, imp) -> int:
        """`setup(String, ImagePlus)`, Shadows.java:13-21 — **one guard, and it is a
        conjunction.**

            this.arg = arg;
            this.imp = imp;
            if (imp!=null && imp.getStackSize()>1 && arg.equals("demo")) {
                IJ.error("Shadows Demo does not work with stacks.");
                return DONE;
            }
            return IJ.setupDialog(imp, DOES_ALL+SUPPORTS_MASKING);

        Three terms, all of which must hold, so eight of the nine rows cannot reach the
        refusal however deep the stack in front of them is and `Shadows Demo` cannot reach
        it on a single image. `shadows-reference.tsv`'s `setup` group is all thirty
        combinations of nine arguments (plus a misspelling) against no image, one plane and
        seventeen, and **exactly one of the thirty** returns anything but 95.

        **`IJ.error` here is the one-argument overload**, so it aborts through the wrapper
        at `IJ.java:823-829` rather than through `abortMacro`. `ij.IJ.error`'s docstring is
        the whole account of which of PyFiji's two shapes that is; a single positional lands
        in `title` and aborts, which is what ij1 does.

        The return is `DOES_ALL + SUPPORTS_MASKING` — 95 — and neither half is decoration.
        `DOES_ALL` is why there are four `convolve3x3` overrides to reproduce, and
        `SUPPORTS_MASKING` is why `PlugInFilterRunner.java:243` snapshots for a
        non-rectangular selection and not otherwise, which is what decides the demo's
        answer.

        **A click with a stack in front then reaches `IJ.setupDialog`'s modal
        `YesNoCancelDialog`** -- the same box `Gaussian Blur...`, `Multiply...` and every
        other `DOES_ALL` filter reaches. ~~*"which `ij.setup_dialog` refuses by name"*~~:
        **built by [#620](https://github.com/aseeber/PyFiji/issues/620)**, so the arm asks
        *Process all N images?* and answers `DONE`, `flags|DOES_STACKS` or `flags`. A
        single-plane image takes `IJ.java:1293`'s bare return and never sees it.
        """
        from pyfiji.ij1.ij import IJ, setup_dialog

        self.arg = arg                                       # :14
        self.imp = imp                                       # :15
        if imp is not None and imp.stack_size() > 1 and arg == "demo":   # :16
            IJ.error("Shadows Demo does not work with stacks.")          # :17
            return plugin_filter.DONE                        # :18
        return setup_dialog(imp, plugin_filter.DOES_ALL                  # :20
                            + plugin_filter.SUPPORTS_MASKING)

    def run(self, plane, *, roi=None, mask=None, snapshot=None):
        """`run(ImageProcessor)`, Shadows.java:23-50 — eight one-line arms and a loop.

        `plugin_filter_runner`'s contract: a `Plane` in, a `Plane` out, with the roi, the
        mask and the snapshot as parameters where ij1 keeps them on the processor.

        **`mask` is accepted and not read, and that is ij1's shape rather than an
        oversight.** `SUPPORTS_MASKING` means the *runner* restores the outside of a
        non-rectangular selection after the filter returns (`PlugInFilterRunner.java:271`),
        not that the filter consults the mask; `convolve3x3` never sees one in ij1 either.
        It is in the signature because the runner passes it to every filter it drives.

        An argument that names no direction returns the plane unchanged — `:42-49` has no
        `else`, and the module docstring says what that means for a misspelled macro.
        """
        if self.arg == "demo":                               # :24
            return self._demo(plane, roi=roi, snapshot=snapshot)
        direction = DIRECTIONS.get(self.arg)                 # :42-49
        if direction is None:
            return plane
        return direction(plane, roi=roi)

    def _demo(self, plane, *, roi=None, snapshot=None):
        """`run`'s `demo` arm, Shadows.java:24-41 — twenty turns of the compass.

            IJ.resetEscape();
            for (int i=0; i<iterations; i++) {
                north(ip); update(imp,ip,i,iterations);
                northeast(ip); update(imp,ip,i,iterations);
                ... eight of them ...
                if (IJ.escapePressed()) { IJ.beep(); break; };
            }

        **`update` is called after each direction and it is the whole of the animation**
        (`:52-57`): a redraw, a status line, a 50 ms wait and `ip.reset()`. That is 160
        redraws and eight seconds of `Thread.sleep` per run, which this transcription does
        rather than shortens — `ij.IJ.wait` records as well as sleeps, so a test can read
        the pacing back, and a loop that ran instantly would be a different measurement.

        The `;` after the escape block's closing brace (`:39`) is an empty statement ij1
        left behind. Named because it is the sort of thing a reader stops on.
        """
        from pyfiji.ij1.ij import IJ

        IJ.reset_escape()                                    # :26
        for i in range(DEMO_ITERATIONS):                     # :27
            for direction in DEMO_ORDER:                     # :28-35
                plane = DIRECTIONS[direction](plane, roi=roi)
                plane = self._update(plane, i, snapshot)
            if IJ.escape_pressed():                          # :36
                IJ.beep()                                    # :37
                break                                        # :38
        return plane

    def _update(self, plane, i: int, snapshot):
        """`update(ImagePlus, ImageProcessor, int, int)`, Shadows.java:52-57 — **private,
        static, and the only place the demo differs from eight ordinary rows.**

            imp.updateAndDraw();
            IJ.showStatus(i+"/"+iterations);
            IJ.wait(50);
            ip.reset();

        `updateAndDraw` with no window returns at its first line (`ImagePlus.java:311-313`),
        so PyFiji's equivalent is the redraw notification its own `ImagePlus` already has
        and nothing is drawn here in a headless run either.

        **`ip.reset()` is a no-op without a snapshot** (`ByteProcessor.java:175-178`, and
        the same three lines on the other three subclasses), and the runner only hands this
        filter one for a non-rectangular selection. `snapshot=None` is therefore the
        ordinary case and the loop composes; the module docstring has the consequence.
        """
        from pyfiji.ij1.ij import IJ

        if self.imp is not None:
            self.imp.update_and_draw()                       # :53
        IJ.show_status(f"{i}/{DEMO_ITERATIONS}")             # :54
        IJ.wait(50)                                          # :55
        if snapshot is None:                                 # ByteProcessor.java:176
            return plane
        return plane.like(np.asarray(snapshot).reshape(plane.pixels.shape).copy())  # :177


#: The nine rows, from `IJ_Props.txt:256-265`: `shadows01`-`shadows08` for the eight
#: directions and `shadows10` for the demo. `shadows09` is the separator.
MENU_ROWS = {
    "North": "north",                                        # IJ_Props.txt:256 shadows01
    "Northeast": "northeast",                                # :257 shadows02
    "East": "east",                                          # :258 shadows03
    "Southeast": "southeast",                                # :259 shadows04
    "South": "south",                                        # :260 shadows05
    "Southwest": "southwest",                                # :261 shadows06
    "West": "west",                                          # :262 shadows07
    "Northwest": "northwest",                                # :263 shadows08
    "Shadows Demo": "demo",                                  # :265 shadows10
}
MENU_COMMAND = Shadows

#: Every row in `MENU_ROWS`, because every one of them is built. A label in `MENU_ROWS` and
#: not here classifies as `an unbuilt arm` and stays in the backlog
#: (`command_survey.classify_row`), which is what this tuple is for.
BUILT_LABELS = tuple(MENU_ROWS)
