"""TRANSCRIPTION — ij/plugin/StackReducer.java, `Image ▸ Stacks ▸ Tools  ▸ Reduce...`.

`IJ_Props.txt:179` registers it as `tools_09="Reduce...",ij.plugin.StackReducer` with no
argument, so this is a `PlugIn` and ADR 0008's command protocol fits: **no
`PlugInFilterRunner` is needed**. (The double space in the menu path is the install's, not a
typo — `command-inventory.tsv` measured it, and `Combine...` eight rows up carries the same
one.)

Read `docs/wayfinder/stack-reducer-rows.md` before changing anything here. 43 calls of ij1
1.54p were measured before a line of this was written
([#390](https://github.com/aseeber/PyFiji/issues/390)).

THE CLASS REDUCES ALONG TWO AXES AND RESCALES EXACTLY ONE OF THEM
=================================================================

`reduceHyperstack` takes a boolean and honours it everywhere but the calibration. `:78-79`
is the fork:

    int zfactor = reduceSlices?factor:1;
    int tfactor = reduceSlices?1:factor;

and `:99-100` is the only statement in the method that reads a calibration:

    Calibration cal = imp.getCalibration();
    if (cal.scaled()) cal.pixelDepth *= zfactor;

So the Z arm multiplies `pixelDepth` and the T arm multiplies it by **1** — correctly, since
Z was not touched — and nothing anywhere in the class mentions `frameInterval`. Measured, one
boolean apart on one specimen (`docs/wayfinder/stack-reducer-reference.tsv`):

    hcal.z2   2x3x4, pd=2.0 fi=0.5   ->  24 slices to 16   pd=**4.0**  fi=0.5
    hcal.t2   2x3x4, pd=2.0 fi=0.5   ->  24 slices to 12   pd=2.0      fi=**0.5**

The second row dropped every other frame and came back claiming the same half-second between
them.

AND THE TEST THAT DECIDES WHETHER TO RESCALE AT ALL CANNOT SEE THE TIME AXIS
============================================================================

`Calibration.scaled()` is `Calibration.java:92-94`:

    return pixelWidth!=1.0 || pixelHeight!=1.0 || pixelDepth!=1.0 || !unit.equals("pixel");

— three pixel sizes and the **spatial** unit, and `frameInterval` is not among them. A movie
calibrated in time and in nothing else therefore answers `false`, so even the one arm that
does rescale is skipped. Measured, `tcal8` — a six-frame `1x1x6` with `frameInterval=0.5` and
every spatial number at its initialiser:

    tcal8.f2   6 frames to 3   scaled=false   cal unchanged, frameInterval still 0.5

`reduceStack`'s guard is the same call (`:71`), so this holds through both doors.

THE PROGRESS BAR IS GRADED AGAINST THE WRONG STACK, AND ONLY ONE OF THE TWO METHODS HAS ONE
===========================================================================================

`:85` computes the **destination** size and `:90-91` reports the **source** index against it:

    int n = channels*slices2*frames2;           // :85
    int i = imp.getStackIndex(c, z, t);         // :90
    IJ.showProgress(i, n);                      // :91

`ProgressBar.show(int,int)` is `(abs(current)+1)/abs(final)` (`ProgressBar.java:118-126`), so
the fraction overshoots twice over — once for the `+1` on a **one-based** index, and once by
the whole reduction factor. Measured, the last fraction before `:102`'s reset:

    hzt.z1    factor 1   24 -> 24   last fraction **1.0416666666666667**   (25/24)
    hzt.z2    factor 2   24 -> 16   last fraction **1.5625**               (25/16)
    hzt.z3    factor 3   24 -> 8    last fraction **2.625**                (21/8)
    s8.hyper2 factor 2    7 -> 4    last fraction **2.0**                  (8/4)

Even the identity reduction reports 104%. This is the same class
[#408](https://github.com/aseeber/PyFiji/issues/408) found one submenu over —
`XYCoordinates:132`'s `showProgress(z+1, slices)` handing a one-based index to an overload
whose javadoc asks for a zero-based one — and here a second error rides on top of it.

`reduceStack` reports **nothing at all**: `:62`'s `if (virtual) IJ.showProgress(i, n)` is
guarded and `reduceHyperstack`'s `:91` is not, so the same 7-slice stack halved through the
two doors produces an empty progress sequence and a sequence ending at 2.0. Measured:
`s8.f2`'s `progress` cell is `[]` and `s8.hyper2`'s is `[0.5, 1.0, 1.5, 2.0, 1.0]`.

THE ARM THAT DIVIDES BY ZERO AND THE ARM THAT LOOPS FOREVER ARE ONE DIALOG FIELD APART
======================================================================================

`:50` is `factor = (int) gd.getNextNumber()` with no validation of any kind, and a zero — or a
non-number, which `getNextNumber` answers as `Double.NaN` and the cast turns into 0 — reaches
both methods. They do opposite things with it:

* `reduceHyperstack:83` is `slices/zfactor`, so it raises. Measured: `hzt.f0z` and `hzt.f0t`
  both come back `java.lang.ArithmeticException: / by zero` with the image untouched.
* `reduceStack:61` is `for (int i=1; i<=n; i+=factor)`, so it appends slice 1 until the heap
  is gone. **That is transcribed here as a `while` and it hangs exactly as ij1 hangs**, which
  is the point: a `range(1, n + 1, factor)` would raise where ij1 does not, and PyFiji would
  then be the only one of the two that survives a click. It is the one statement in this
  module the reference does not reach, for the reason
  `docs/wayfinder/stack-reducer-rows.md` §5 gives: an oracle cannot bound an unbounded loop
  without throwing its own table away.

WHAT `run` REFUSES, AND THE ONE THING A CLICK LEAVES BEHIND
===========================================================

`:20`'s guard is `size==1 || (imp.getNChannels()==size && imp.isComposite())` — a single image
or a composite that is nothing but channels. Both log `Stack or hyperstack required` and both
were measured (`run.one8`, `run.hcomp`).

`:11`'s `private static int factor = 2` is the dialog's whole memory between clicks and the
only thing a click leaves behind once the image is closed, so it is module state here.
Measured as memory rather than asserted: `memory1` reduces a six-slice stack with
`reduction=3`, `memory2` then runs with **no `reduction=` key at all** — `getNextNumber`
returns the field's own text (`GenericDialog.java:1203-1205`) — and reduces by three.

TWO DECLARED LOCALS NOTHING READS
=================================

`showDialog:43`'s `int n = stack.size()` and `reduceHyperstack:86`'s `int count = 1` are both
written and never read; `count` is read only by `:93`, which is commented out. Transcribed
with their names kept, so a reader looking for the missing use finds the line rather than an
absence — `stack_combiner`'s arrangement for its three.

WHAT PYFIJI CANNOT REACH HERE
=============================

`run:24-29` is the `stack instanceof VirtualStack` arm and `((VirtualStack)stack).reduce(factor)`
under it. The arm is unreachable here and **the reason changed at [#581](https://github.com/aseeber/PyFiji/issues/581)**,
which is worth stating because the conclusion did not. It used to be *"PyFiji has no
`VirtualStack`"*; `ij1/virtual_stack.py` is that class now. What keeps the arm unreachable
is one level down: `run:24` asks `imp.getStack()`, and `image_stack.stack_of` builds a
**resident** `Stack` view over the plane source, whose `is_virtual` is ij1's own base-class
`false` (`image_stack.py:695-708`). The port's *"is this image virtual?"* lives on
`imp.planes` instead, and nothing in this class asks it there.

`VirtualStack.reduce` is also genuinely still absent, and that is a second and independent
reason: `reduce:343-356` permutes `names[]` and `labels[]`, which is the **names half** of
that class and the half `ij1/virtual_stack.py` refuses by name. So the arm is unreachable,
and with it `:62`, `:66-69`, `:82` and `:101` — the same unreachability
`converter.py:333-335` and `duplicator.py:132-134` already state for their own `setTitle`.

**The four guarded statements are written and the block that calls a class is not**, and the
line between the two is whether the name exists. `if virtual:` is a live predicate over a
method that answers `False`, so those arms are transcribed and cost nothing; `:26`'s
`reduce(factor)` is a call to a method no class in this package has, and writing it would put
an `AttributeError` in the tree that reads as a defect rather than as an unreachable
transcription. `:24-29` is therefore a comment at the statement it replaces, and
`tests/test_stack_reducer.py` pins ij1's six lines against the pinned source so the absence is
checked rather than asserted.

**It is also the one branch of the four that leaves the calibration alone.** `run:28` returns
before `reduceStack` is ever called, so a virtual stack reduced in place keeps its
`pixelDepth` where its resident twin gets `pixelDepth *= factor`. Read, not measured, for the
same reason.
"""
from __future__ import annotations

from pyfiji.ij1 import generic_dialog, image_stack
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import java_int_cast
from pyfiji.ij1.window_manager import WindowManager

#: `:11` — `private static int factor = 2`, the one static the class has and the dialog's
#: whole memory between clicks. `showDialog:50` is its only writer, which is why a second
#: `Reduce...` opens with the last run's answer already in the field. Measured `2` on an
#: unloaded JVM (`stack-reducer-env.tsv`'s `factor.static.initial`).
_factor = 2


def reset() -> None:
    """`_factor` back to its field initialiser — for a test that has run the row once.

    Not an ij1 method. ij1's static lives for the life of the JVM and a test process outlives
    a click, so something has to be able to put it back; `stack_combiner.reset` and
    `projector.reset` are the same arrangement for the same reason.
    """
    global _factor
    _factor = 2


class StackReducer:
    """`ij.plugin.StackReducer`, the `PlugIn` behind `Image ▸ Stacks ▸ Tools  ▸ Reduce...`.

    Four fields (`:10-12`), and the second is the static above:

        imp                     what `run` read out of `WindowManager`
        factor                  `static`, so it is module state here rather than an attribute
        hyperstack              `showDialog`'s reading of the image, `run` then forks on it
        reduceSlices            which axis, set by `showDialog` from the image or the checkbox
    """

    def __init__(self):
        self.imp = None                                  # :10
        #: `:12` — both default to Java's `false`, and `reduceSlices` is the one that matters:
        #: `showDialog:41-42` writes it only on one of three shapes, so on the other two it is
        #: the initialiser that decides the axis and not the dialog.
        self.hyperstack = False                          # :12
        self.reduce_slices = False                       # :12

    # -- the menu row --------------------------------------------------------
    def run(self, arg: str) -> None:
        """run(String), StackReducer.java:14-34 — the click.

        The argument is never read: `IJ_Props.txt` registers the row at a bare class name and
        `:14`'s `arg` has no statement below it. Transcribed as a parameter rather than
        dropped, because ADR 0008's protocol is `run(String)` and a row whose signature
        differed would be a different kind of thing.

        The order of the first four statements is what a reading gets wrong. The **refusal
        comes before the dialog** (`:20-21` against `:22`), so a single image never opens
        `Reduce Size` at all — unlike `StackCombiner`, where `showDialog` runs first and the
        bit-depth refusal is a message after both images have been chosen.
        """
        self.imp = WindowManager.current_image           # :15
        if self.imp is None:                             # :16-17
            IJ.no_image()
            return
        stack = image_stack.stack_of(self.imp)           # :18
        size = stack.size()                              # :19
        # `:20` — `imp.isComposite()` is `compositeImage && nChannels>=1 && imageType!=
        # COLOR_RGB && (this instanceof CompositeImage)` (`ImagePlus.java:3107-3109`), which
        # `ImagePlus.composite` stands for whole (`image_stack.set_stack_dimensions`'s note on
        # the conflation). A three-channel stack that is **not** a `CompositeImage` passes
        # this guard and is reduced along its channels; measured as `run.hcomp`'s refusal and
        # its absence is what `hzt16` covers.
        if size == 1 or (self.imp.n_channels == size and self.imp.composite):   # :20-21
            IJ.error("Stack or hyperstack required")
            return
        if not self.show_dialog(stack):                  # :22-23
            return
        # `:24-29` — the `VirtualStack` arm, and the one block of this class that is a
        # comment rather than a statement:
        #
        #     if (!hyperstack && (stack instanceof VirtualStack)) {
        #         int previousSize = stack.size();
        #         ((VirtualStack)stack).reduce(factor);
        #         if (stack.size()<previousSize)
        #             return;
        #     }
        #
        # `Stack.is_virtual()` is ij1's own base-class `false` (`image_stack.py:695-708`) —
        # `stack_of` materialises, so this class never meets a virtual one — and `reduce` is
        # the **names half** of `ij.VirtualStack`, which `ij1/virtual_stack.py` refuses by
        # name as of #581. So it is still a method no class here has, and writing the call
        # would put an `AttributeError` in a branch nothing can take, which reads as a defect
        # rather than as an unreachable transcription. The four
        # `if virtual:` arms below *are* written, because there the name exists and only the
        # answer is constant.
        #
        # It is also the one of the four reduction paths that leaves the calibration alone:
        # `:28` returns before `reduceStack`, so a virtual stack keeps its `pixelDepth` where
        # its resident twin gets `pixelDepth *= factor`.
        if self.hyperstack:                              # :30-31
            self.reduce_hyperstack(self.imp, _factor, self.reduce_slices)
        else:                                            # :32-33
            self.reduce_stack(self.imp, _factor)

    # -- the dialog ----------------------------------------------------------
    def show_dialog(self, stack: image_stack.Stack) -> bool:
        """showDialog, StackReducer.java:36-54 — and it decides the axis three different ways.

            hyperstack = imp.isHyperStack();                        // :37
            boolean showCheckbox = false;                           // :38
            if (hyperstack && imp.getNSlices()>1 && imp.getNFrames()>1)
                showCheckbox = true;                                // :39-40
            else if (hyperstack && imp.getNSlices()>1)
                reduceSlices = true;                                // :41-42

        The three shapes a hyperstack can have, and only one of them is a question:

        * **depth and frames both above one** — the checkbox is offered and its own default is
          `false`, so an untouched dialog reduces in **T**;
        * **depth only** — `:42` writes the field and no checkbox is built, so the key is not
          read and cannot be given;
        * **frames only** — neither arm fires and the field keeps `:12`'s `false`, which is
          the *same* answer as the first shape's default reached by a different route.

        Measured through the row on all three (`run.hzt.t`, `run.hzt.z`, `run.hz`, `run.ht`).

        `:43`'s `int n = stack.size()` is **written and never read**, which is why `stack` is
        a parameter of a method that does not otherwise use it.
        """
        global _factor
        self.hyperstack = self.imp.is_hyperstack()       # :37
        show_checkbox = False                            # :38
        if (self.hyperstack and self.imp.n_slices > 1    # :39-40
                and self.imp.n_frames > 1):
            show_checkbox = True
        elif self.hyperstack and self.imp.n_slices > 1:  # :41-42
            self.reduce_slices = True
        _n = stack.size()                                # :43 — declared, never read
        gd = generic_dialog.GenericDialog("Reduce Size")             # :44
        gd.add_numeric_field("Reduction Factor:", _factor, 0)        # :45
        if show_checkbox:                                # :46-47
            gd.add_checkbox("Reduce in Z-Dimension", False)
        gd.show_dialog()                                 # :48
        if gd.was_canceled:                              # :49
            return False
        # `:50` — `(int)` of a `double`, which is **not** `int()`: `getNextNumber` answers
        # `Double.NaN` for text it cannot parse (`GenericDialog.java:1217-1220`) and the cast
        # is defined to give 0, where Python raises. Nothing validates the result, so a 0 from
        # here is the unbounded loop `reduce_stack` documents.
        _factor = java_int_cast(gd.get_next_number())    # :50
        if show_checkbox:                                # :51-52
            self.reduce_slices = gd.get_next_boolean()
        return True                                      # :53

    # -- the two public doors ------------------------------------------------
    def reduce_stack(self, imp, factor: int) -> None:
        """reduceStack, StackReducer.java:56-72 — every `factor`-th slice, front-anchored.

            ImageStack stack2 = new ImageStack(stack.getWidth(), stack.getHeight());
            for (int i=1; i<=n; i+=factor) {
                if (virtual) IJ.showProgress(i, n);
                stack2.addSlice(stack.getSliceLabel(i), stack.getProcessor(i));
            }
            imp.setStack(null, stack2);

        Three readings, all measured:

        * **the loop is `i<=n` and `i+=factor`**, so it keeps slices 1, 1+f, 1+2f … and a
          factor at or above the size leaves exactly one. `s8.f7` and `s8.f10` on a 7-slice
          stack both come back `size=1`, `probes 1=0`.
        * **the label goes across with the plane** (`:63`), so the result names its sources:
          `s8.f3`'s `labels` is `src-1|src-4|src-7`.
        * **the progress call is guarded on `virtual`** (`:62`) where `reduce_hyperstack`'s is
          not, and PyFiji's `virtual` is always `False` — so this door reports nothing at all
          and ij1's does not either on any resident stack.

        **THE LOOP IS A `while` AND THAT IS DELIBERATE.** `factor` is whatever `:50`'s cast
        produced, zero included, and `for i in range(1, n + 1, factor)` raises `ValueError`
        where Java spins. A port that raised would be *better behaved* than ij1 and therefore
        wrong: the row would refuse in PyFiji and hang in Fiji, and the fidelity target is the
        running Fiji. `docs/wayfinder/stack-reducer-rows.md` §5 is the whole account, and it
        is the one statement here the reference does not reach.
        """
        stack = image_stack.stack_of(imp)                # :57
        virtual = stack.is_virtual()                     # :58
        n = stack.size()                                 # :59
        # `new ImageStack(w, h)` is ij1's two-argument form, whose `bitDepth` is 0 until the
        # first slice lands — `Stack`'s third positional is that, spelled `None`.
        stack2 = image_stack.Stack(stack.width, stack.height, None)  # :60
        i = 1                                            # :61
        while i <= n:                                    # :61
            if virtual:                                  # :62
                IJ.show_progress_index(i, n)
            # ij1's `addSlice(String, ImageProcessor)` takes the label first; `Stack`'s takes
            # the plane first (`image_stack.py:733`). The arguments are the same two.
            stack2.add_slice_processor(stack.get_processor(i),       # :63
                                       stack.get_slice_label(i))
            i += factor                                  # :61
        image_stack.set_stack(imp, stack2)               # :65
        if virtual:                                      # :66-69
            IJ.show_progress(1.0)                        # :67
            imp.set_title(imp.title)                     # :68
        cal = imp.calibration                            # :70
        if cal.scaled():                                 # :71
            cal.pixel_depth *= factor

    def reduce_hyperstack(self, imp, factor: int, reduce_slices: bool) -> None:
        """reduceHyperstack, StackReducer.java:74-103 — one axis of the two, CZT order kept.

            int zfactor = reduceSlices?factor:1;                    // :78
            int tfactor = reduceSlices?1:factor;                    // :79
            int slices2 = slices/zfactor + ((slices%zfactor)!=0?1:0);   // :83
            int frames2 = frames/tfactor + ((frames%tfactor)!=0?1:0);   // :84
            int n = channels*slices2*frames2;                       // :85
            for (int t=1; t<=frames; t+=tfactor)
                for (int z=1; z<=slices; z+=zfactor)
                    for (int c=1; c<=channels; c++) { … }
            imp.setStack(stack2, channels, slices2, frames2);       // :98

        * **`slices2`/`frames2` round *up***, so a factor that does not divide keeps the
          first slice of the short last group: `hzt.t5` is four frames at factor 5 and comes
          back `2,3,1` — one frame, not zero. The same arithmetic is what makes
          `channels*slices2*frames2` equal the number of planes the loop actually appends,
          which is the precondition `setStack(stack, c, z, t)` throws on
          (`ImagePlus.java:894-896`).
        * **channels are never reduced.** The innermost loop steps by one and `channels` goes
          into `setStack` unchanged, so `Reduce...` on a hyperstack cannot thin the C axis at
          all — there is no dialog field for it and no arm that would use one.
        * **`:90` and `:92` compute `imp.getStackIndex(c, z, t)` twice**, one line apart, and
          `:94` uses the first. Transcribed as two calls: the second is what `:92` reads the
          plane with, and collapsing them would be a tidier program than the one being
          measured.
        * **`:86`'s `int count = 1` is written and never read** — `:93`, the only statement
          that mentions it, is commented out in ij1's own source.

        The division at `:83` is Java's integer `/`, which truncates toward zero where
        Python's `//` floors. Every factor a click can produce is non-negative — `:50`'s cast
        of a negative field would loop forever at `:88` long before the sign reached here — so
        the two agree on everything reachable, and a zero raises on both sides: Java
        `ArithmeticException: / by zero`, Python `ZeroDivisionError`. Measured as `hzt.f0z`
        and `hzt.f0t`.
        """
        channels = imp.n_channels                        # :75
        slices = imp.n_slices                            # :76
        frames = imp.n_frames                            # :77
        zfactor = factor if reduce_slices else 1         # :78
        tfactor = 1 if reduce_slices else factor         # :79
        stack = image_stack.stack_of(imp)                # :80
        stack2 = image_stack.Stack(imp.width, imp.height, None)      # :81
        virtual = stack.is_virtual()                     # :82
        slices2 = slices // zfactor + (1 if slices % zfactor != 0 else 0)   # :83
        frames2 = frames // tfactor + (1 if frames % tfactor != 0 else 0)   # :84
        n = channels * slices2 * frames2                 # :85
        _count = 1                                       # :86 — declared, never read
        t = 1
        while t <= frames:                               # :87
            z = 1
            while z <= slices:                           # :88
                for c in range(1, channels + 1):         # :89
                    i = imp.stack_index(c, z, t)         # :90
                    # `:91` — the source index against the destination count, and
                    # `show_progress_index` is `(abs(i)+1)/abs(n)`. The module docstring has
                    # the four measured overshoots; this is the statement they come from.
                    IJ.show_progress_index(i, n)         # :91
                    ip = stack.get_processor(imp.stack_index(c, z, t))      # :92
                    stack2.add_slice_processor(ip, stack.get_slice_label(i))  # :94
                z += zfactor                             # :88
            t += tfactor                                 # :87
        image_stack.set_stack_dimensions(imp, stack2, channels, slices2, frames2)   # :98
        cal = imp.calibration                            # :99
        if cal.scaled():                                 # :100
            cal.pixel_depth *= zfactor
        if virtual:                                      # :101
            imp.set_title(imp.title)
        IJ.show_progress(1.0)                            # :102


#: `IJ_Props.txt:179`'s `tools_09`, and the **ninth row of `Image ▸ Stacks ▸ Tools `** — note
#: the double space, which is the install's own and which `command-inventory.tsv` measured.
#: Another `PlugIn` at a bare class name, so `run("")` is the live path and no
#: `PlugInFilterRunner` is owed.
#:
#: **No `BUILT_LABELS`.** The module declares one label and builds it, and
#: `executer.is_built:1058` answers `True` for a module with no `BUILT_LABELS` at all;
#: `tests/test_command_registry.py:400-433` requires the set only of modules that claim more
#: than one row.
MENU_ROWS = {"Reduce...": ""}                            # tools_09
MENU_COMMAND = StackReducer
