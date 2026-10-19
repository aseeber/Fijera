"""TRANSCRIPTION — ij/plugin/StackPlotter.java, and `Image ▸ Stacks ▸ Tools  ▸ Plot XY
Profile`.

Ninety-three lines of ij1, one method, four `private int`s and no static of its own — and
the row has **three exits, all three of which PyFiji reaches and answers in full** as of
[#579](https://github.com/aseeber/PyFiji/issues/579). ~~The third stops at `:65`'s `new
ProfilePlot(imp)`.~~

For [#389](https://github.com/aseeber/PyFiji/issues/389) and #579; findings in
`docs/wayfinder/stack-plotter-rows.md`.

    run(arg)                  two guards, a dispatch, a walk, and the plots      :21-91
    plot_extent(imp)          not ij1's — `:29-50` named so it can be graded      :29-50

THE ROW'S PRICE WAS FIVE LINES AND THREE TICKETS HAD NAMED A CLASS
==================================================================
This row's refusal sentence named `ij.gui.ProfilePlot` from #290, `ij.gui.Plot` from #570,
and what it actually wanted was `Plot.getSize` — **`Plot.java:457-461`, five lines of which
four are statements**, plus `getProcessor`, which #570 had already built. Everything else
`:71-91` asks for was in the tree: `ImageStack`, `ImagePlus(String, ImageStack)`,
`ImagePlus.show`, `setSlice`, `setPosition` and `ProfilePlot`'s two statics.

That is the finding, and it is a class rather than an incident. A `MECHANISM_NAMES` entry
records **which** class a row waits on and has no way to record **how much** of it, so a
queued row's price is unknown until the ticket that pays it — and the error is not
symmetric. #578 found a sentence naming the whole of `ij.macro.Interpreter` where the row
wanted about half; this one found a sentence naming the whole of a 4,440-line class where
the row wanted five lines. Both over-state, because a reader pricing a refusal reaches for
the class's own size, which is the only number the sentence gives them.

[#579](https://github.com/aseeber/PyFiji/issues/579)'s own body priced this label at
*"`Plot.getSize` (`:457-468`), the plot's size including margins"* and priced
`Plot Z-axis Profile` as *"probably the cheapest landing row"*. The first is right about
the method and wrong about the span by seven lines of somebody else's javadoc; the second
is the ordering read backwards, because `ZAxisProfiler.java:108`'s one-statement
`setStyle(0, "black, gray, 1, connected")` selects `plot.NOT_TRANSCRIBED["shapes"]` — about
230 statements of marker drawing — where this row's one statement selects four.

**And the correction in the paragraph above is a third bad price, measured by
[#587](https://github.com/aseeber/PyFiji/issues/587) landing that row.** 230 is the size of
`drawShape` and `fillShape` *together*; a `CONNECTED_CIRCLES` marker of size 5 reaches four
`drawLine` calls and a 3x3 block of `drawDot` — about **fifteen**. So one class has now
drawn three estimates out of three tickets and every one of them was wrong: 4,440 for the
whole, 230 for this row, four for that one and five for this one being the only two that
turned out close. What a `MECHANISM_NAMES` entry cannot carry is how much, and a reader who
reaches for the nearest number in the sentence gets an upper bound with no relation to the
answer.

THE TWO EXITS PYFIJI BUILDS ARE THE ONLY TWO THIS ROW HAS THAT ARE NOT A PLOT
============================================================================
`:24-27` and `:30-33` are `IJ.error(String,String)` and a bare `return`, and both are
transcribed whole. That matters more than the line count suggests: **both pass a title**, so
`IJ.java:843`'s `abortMacro` is true and `:852` reaches `Macro.abort()`. A macro that asks
this row for a plot of a single plane does not get a message and carry on — it stops. The
reference measures it as a cell (`guard`/`macro.abort`, `true` on both arms) rather than
asserting it from the source, because `IJ.error`'s abort is a static three files away.

Neither arm writes anything else. `error.message`, `macro.abort` and eight fields that did
not move are the whole of what a click on either arm leaves behind, and the four `private
int`s are still `1` afterwards — `:41-44` and `:50` are below both returns.

`plot_extent` IS A SEAM AND ij1's LINE NUMBERS COME WITH IT
==========================================================
`run:29-50` computes three locals — `dim`, `length`, `plotFrames` — and Java gives a local
no name anything outside the method can read. A reference that could not grade them would
be grading this row's *dispatch* nowhere at all, and the dispatch is where four of its ten
specimens differ from each other. So the five statements moved bodily into one function,
with their citations, and `run` reads all three from one place.

The rule [#367](https://github.com/aseeber/PyFiji/issues/367) left for exactly this move is
that a structural change keeps ij1's names: the four `private int`s below are `channel`,
`slice`, `frame` and `frames`, spelled as ij1 spells them, and `run` is still `run`.
`plot_extent` is a name ij1 has no method for, which is the point — it claims to transcribe
nothing, and `tools/claim_audit.py` reads it as the addition it is.

THE SPECIAL CASE AT `:45-48` IS THE ONLY WAY `plotFrames` GOES FALSE
===================================================================
`:44` is `length = frames = imp.getNFrames()`, and `:45` is `if (dim==4 && length==1)`. So a
four-dimensional image with **one frame** — channels and slices and nothing else — is
replotted over its slices instead, and every other `dim>3` image is plotted over its frames
whether it has more than one or not. Measured over four hyperstack specimens
(`docs/wayfinder/stack-plotter-reference.tsv`, group `extent`): `cz` is 3×4×1 and answers
`plotFrames=false, length=4`; `zt`, `czt` and `deep` all answer `true`.

`dim==5` never reaches the test, so a 2×3×1 image — which is `dim==4` — and a 2×3×4 image
take different arms for a reason that has nothing to do with how many frames the second one
has.

THE ROW WALKS THE USER'S IMAGE AND PUTS IT BACK ONLY IF IT FINISHES
==================================================================
`:57-69` calls `imp.setPosition(...)` once per plot and `:87-88` puts the entry position
back — *below* `output.show()`, with no `try`/`finally` anywhere in the method. Every exit
between them leaves the image on the last position the loop set. ~~PyFiji's exit is `:65` on
the **first** iteration, so a click here leaves the image at `i=0`'s position.~~

**That divergence closed by the row finishing**, which is the only way a port can close one
without taking a decision: nothing about `:87-88` changed, the method still has no `finally`
in it, and ij1's restore still runs below `output.show()`. What moved is that PyFiji now
gets there. The window of exits that leak a position is unchanged and is still the honest
reading of this method — `docs/wayfinder/circular-roi-maker-rows.md` §2 is the precedent for
stating that as a measurement — and `docs/wayfinder/stack-plotter-rows.md` §4 now records a
divergence that *was*, which is the first one this port has retired that way.

WHAT IS MEASURED AND WHAT COULD NOT BE
======================================
`docs/wayfinder/stack-plotter-reference.tsv` is ij1 driven under `jjs` with no Fiji running,
including the whole row: `Interpreter.setBatchMode(true)` sends `ImagePlus.show()` down
`ImagePlus.java:496-503` into the batch image table, so `output.show()` builds no window and
the plots can be read back as pixels. Seven groups, and ~~the two below `:65` — `run` and
`ylimits` — are gated in `--compare`~~ **nothing is gated**: `GATED` is empty and all 671
cells are compared, including `st8`'s seventeen per-slice plot digests.

**The reference was recorded three tickets before anything here could answer it**, which is
what makes this a prediction rather than a fit. #389 measured `run` and `ylimits` because
the drive that produced the graded groups produced them anyway; no line of this module or of
`ij1/plot.py` was written against those 350 cells, and they came out right on the first
comparison.

What no instrument here reaches is the *window*: the 1576,153,722,487 geometry
`docs/wayfinder/command-effects.tsv:203` recorded for this row came off a running Fiji and
stays that row's. The image inside it is here, and `PlotWindow.noTicks` is why the two
disagree on pixels — see `tests/test_stack_plotter.py` §9.

NOT TRANSCRIBED
===============

Nothing in `run`, and the two things `:24` lets past it are **not the same kind of gap**.

`ProfilePlot`'s three **line** arms are absent (`profile_plot.NOT_TRANSCRIBED["line"]`), so
a *line*, *polyline* or *freehand* selection passes `ProfilePlot.java:56`'s test, reaches
`:72-79`'s dispatch and raises by name — inside a row that otherwise completes. That is this
port's gap and both committed specimens avoid it by carrying a rectangle.

A *point* or a *polygon* is a different story and it is **ij1's**: `:56` turns it away with
an `IJ.error` and a bare `return`, leaving `profile` null, so `getPlot:118-119` answers
`null` and `StackPlotter:78`'s `plot.getSize()` throws a `NullPointerException` in ij1
itself. PyFiji raises an `AttributeError` at the same statement. The message says *line or
rectangular* and `:24` tests *not null*; nothing between them narrows it, which §1 of the
rows doc has recorded since #389.

`ij.gui.Plot`'s legends, markers, log axes and bar charts are named in
`plot.NOT_TRANSCRIBED` and none of them is on this row's path.

`:66`'s `if (pPlot[i] == null) return;` is **not** transcribed and is named here rather than
left silent: `new` cannot return null in Java, so the test is dead on every path, and the
`return` under it would leave `ProfilePlot`'s two statics untouched anyway because `:71-74`
is below it. Python has no expression that could reproduce a branch nothing can take.
"""
from __future__ import annotations

from pyfiji.ij1 import image_stack, profile_plot
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.profile_plot import ProfilePlot

#: `StackPlotter.run`'s title on both error arms, `:25` and `:31`. Spelled once because the
#: two arms spell it identically and a second copy is how they drift — and because it is
#: **not** the row's label: the menu says `Plot XY Profile` and the dialog says
#: `Stack Plotter`, which is the class's own name and is what a user sees when the row
#: refuses them.
ERROR_TITLE = "Stack Plotter"

#: `:25` and `:31`. Both are `IJ.error(String,String)` with a title, so both abort a macro.
NO_SELECTION = "Line or rectangular selection required"
NOT_A_STACK = "This plugin requires a stack"

#: `:84`, the output image's title — ~~declared although it is below the refusal, for
#: `profile_plot.MIN_WIDTH`'s reason: a later reader finding it absent would have to guess
#: whether that was a reading or an oversight.~~ read by `run` now.
#: `docs/wayfinder/command-effects.tsv:203` measured it on a running Fiji as the front
#: window's title after this row completes, and `tests/test_stack_plotter.py` §9 asserts
#: the constant against that cell rather than against itself.
OUTPUT_TITLE = "Profile Plots"


class StackPlotter:
    """StackPlotter, StackPlotter.java:14-93 — a `PlugIn`, and nothing else.

    Four `private int`s (`:16-19`) and no static: this is one of the few plugin classes in
    ij1 that keeps nothing at all between clicks, so a second click inherits only
    `ProfilePlot`'s two statics, which belong to `Edit ▸ Options ▸ Plots...` and which
    `:71-74` and `:90` borrow for the length of one drive.

    ij1 declares all four initialised to `1` and `run` overwrites three of them on the
    `dim>3` arm only, so a click on a plain stack leaves `channel` and `frame` at their
    declared values and nothing reads them. Transcribed anyway: they are the class's whole
    state, and `docs/wayfinder/stack-plotter-reference.tsv`'s `statics` group measures the
    four together.
    """

    def __init__(self):
        self.channel = 1                                             # :16
        self.slice = 1                                               # :17
        self.frame = 1                                               # :18
        self.frames = 1                                              # :19

    def plot_extent(self, imp):
        """Not ij1's — `run`'s `:29-50`, named so that a reference can grade it.

            int dim = imp.getNDimensions();                                  // :29
            if (dim < 3) {
                IJ.error("Stack Plotter","This plugin requires a stack");    // :31
                return;
            }
            int length = 0;                                                  // :35
            if (dim==3)
                length = imp.getImageStackSize();                            // :37
            boolean plotFrames = true;                                       // :39
            if (dim>3) {
                channel = imp.getChannel();                                  // :41
                slice = imp.getSlice();                                      // :42
                frame = imp.getFrame();                                      // :43
                length = frames = imp.getNFrames();                          // :44
                if (dim==4 && length==1) {                                   // :45
                    plotFrames = false;                                      // :46
                    length = imp.getNSlices();                               // :47
                }
            } else
                slice = imp.getCurrentSlice();                               // :50

        Returns `(dim, length, plot_frames)` and writes the three fields `:41-44` and `:50`
        write. The `dim<3` arm returns `length` of `0`, which `run` tests for rather than
        taking the error branch here — the error and the `return` stay in `run`, because
        that `return` is a return from the *row* and a function that took it would be
        inventing a control flow ij1 has not got.

        **`:44` is a chained assignment and both halves matter.** `frames` is written for
        the `dim==4 && length==1` test below it and never read again; `length` is the loop
        bound. A transcription that dropped `frames` would be right about every observable
        this row produces and wrong about the object it leaves behind, which the `guard` and
        `run` groups both read.

        **`getImageStackSize` and not `getStackSize`** at `:37`, and the two differ by
        `oneSliceStack` (`ImagePlus.java:1238-1256`). PyFiji has no such field — ADR 0007
        leaves the count to the shape — so `image_stack_size` and `stack_size` are one
        answer here, and the reference's `dims` group is what says the difference is
        unreachable from this row rather than merely unbuilt: the one image where ij1's two
        methods disagree needs a cached one-slice stack, and such an image answers `2` to
        `getNDimensions()` and leaves at `:32` before `:37` is read.
        """
        dim = imp.n_dimensions()                                     # :29
        if dim < 3:                                                  # :30
            return dim, 0, True
        length = 0                                                   # :35
        if dim == 3:                                                 # :36
            length = imp.image_stack_size()                          # :37
        plot_frames = True                                           # :39
        if dim > 3:                                                  # :40
            # `getChannel`/`getSlice`/`getFrame` are `position[0]`, `[1]` and `[2]`
            # (`ImagePlus.java:1831-1841`), which is `image_plus.position` whole.
            self.channel, self.slice, self.frame = imp.position      # :41-43
            length = self.frames = imp.n_frames                      # :44
            if dim == 4 and length == 1:                             # :45
                plot_frames = False                                  # :46
                length = imp.n_slices                                # :47
        else:
            self.slice = imp.current_slice                           # :50
        return dim, length, plot_frames

    def run(self, arg):
        """run, StackPlotter.java:21-91 — three exits, and **the third one finishes**.

            ImagePlus imp = IJ.getImage();                                   // :22
            if (imp.getRoi() == null) {                                      // :24
                IJ.error("Stack Plotter", "Line or rectangular selection required");
                return;
            }
            ... plot_extent's five statements ...
            ProfilePlot[] pPlot = new ProfilePlot[length];                   // :54
            double ymin = 0;                                                 // :55
            double ymax = 0;                                                 // :56
            for (int i=0; i<length; i++) {
                if (dim == 3) imp.setPosition(i+1);                          // :58
                if (dim > 3) {
                    if (plotFrames) imp.setPosition(channel,slice,i+1);      // :61
                    else imp.setPosition(channel,i+1,frame);                 // :63
                }
                pPlot[i] =  new ProfilePlot(imp);                            // :65

        **`imp.getRoi()` is the only thing `:24` asks**, and it asks it of a selection of any
        kind: the message says *line or rectangular* and the test says *not null*, so a
        point, a polygon or a freehand selection all pass here and are `ProfilePlot`'s
        problem two dozen statements later. Nothing in this method narrows it.

        ~~**The loop's first statement is a write to the user's image and the second is the
        refusal.**~~ The order is unchanged and the consequence is gone: `:58-63` still runs
        before `:65`, and now `:87-88` runs too, so the image is put back. The divergence
        [#389](https://github.com/aseeber/PyFiji/issues/389) measured was a property of
        **where the port stopped**, not of ij1, and it ends by the row finishing rather than
        by anything in this method changing. `docs/wayfinder/stack-plotter-rows.md` §4 is
        rewritten as the history of a divergence that closed, which is the only kind this
        port can close without a decision.

        ~~`ymin` and `ymax` are **not** transcribed.~~ They are, and they are the one place
        this method has an opinion of its own: `:55-56` declare them `0` and `:67-68` move
        them only by `<` and `>`, so the y-axis of every plot this row draws contains zero
        whether the data does or not. `st16` is the extreme — 60766.5 to 61306.5 of data on
        an axis from 0 to 61306.5, the whole signal in the top 0.9% of the plot — and the
        reference's `ylimits` group is 156 cells of exactly that, now compared rather than
        gated.

        **`:71-74` and `:90` borrow another row's statics and put them back**, which is the
        only save-and-restore pair in the method and the only one that survives every exit
        below it: `ProfilePlot.fixedMin`/`fixedMax` belong to `Edit ▸ Options ▸ Plots...`,
        this row overwrites them so that all `length` plots share one y-axis, and `:90`
        restores whatever the user had set. The reference reads both back as `0.0` on all
        eight specimens, which is what says the restore happens rather than that the pair
        was never written.

        `arg` is ij1's `PlugIn` parameter and this class never reads it; the command table
        sends the empty string (`IJ_Props.txt:178`, `tools_08`).
        """
        imp = IJ.get_image()                                         # :22
        # `IJ.getImage` ends the JVM here when there is no image and no instance; PyFiji
        # returns `None` instead, which is `ij.IJ.get_image`'s declared divergence. Every
        # caller tests for it, and this one has to: `:24` would otherwise read `getRoi` off
        # nothing.
        if imp is None:
            return
        if imp.roi is None:                                          # :24
            IJ.error(ERROR_TITLE, NO_SELECTION)                      # :25
            return                                                   # :26
        dim, length, plot_frames = self.plot_extent(imp)             # :29-50
        if dim < 3:                                                  # :30
            IJ.error(ERROR_TITLE, NOT_A_STACK)                       # :31
            return                                                   # :32
        p_plot = [None] * length                                     # :54
        ymin = 0.0                                                   # :55
        ymax = 0.0                                                   # :56
        for i in range(length):                                      # :57
            if dim == 3:
                imp.set_position(*imp.position_from_index(i + 1))    # :58
            if dim > 3:                                              # :59
                if plot_frames:
                    imp.set_position(self.channel, self.slice, i + 1)   # :61
                else:
                    imp.set_position(self.channel, i + 1, self.frame)  # :63
            p_plot[i] = ProfilePlot(imp)                             # :65
            # `:66`'s `if (pPlot[i] == null) return;` is dead — see the module docstring.
            if p_plot[i].get_min() < ymin:                           # :67
                ymin = p_plot[i].get_min()
            if p_plot[i].get_max() > ymax:                           # :68
                ymax = p_plot[i].get_max()
        pp_min = profile_plot.get_fixed_min()                        # :71
        pp_max = profile_plot.get_fixed_max()                        # :72
        profile_plot.set_min_and_max(ymin, ymax)                     # :74
        # `:77-78` — **one plot built, measured and thrown away.** `getSize` is
        # `getBlankProcessor` and not `draw` (`Plot.java:457-461`), so this costs a canvas
        # and no drawing, and the plot `:81` puts in slice 1 is a *different* object built
        # from the same `ProfilePlot`. A port that reused this one would agree on every
        # pixel and would have drawn the first plot twice.
        plot = p_plot[0].get_plot()                                  # :77
        width, height = plot.get_size()                              # :78
        stack = image_stack.Stack(width, height, None)               # :79
        for i in range(length):                                      # :80
            plot = p_plot[i].get_plot()                              # :81
            # `addSlice(ImageProcessor)` is `addSlice(null, ip)` (`ImageStack.java:98-100`),
            # so **every slice of this stack is unlabelled** — which
            # `command-effects.tsv:203` records as `img.labels`, the digest of `"|null"`
            # repeated once per slice, and `tests/test_stack_plotter.py` §9 reproduces.
            stack.add_slice_processor(plot.get_processor(), None)    # :82
        output = image_stack.image_of(OUTPUT_TITLE, stack)           # :84
        output.show()                                                # :85
        output.set_slice(self.slice)                                 # :86
        if dim == 3:                                                 # :87
            imp.set_position(*imp.position_from_index(self.slice))
        if dim > 3:                                                  # :88
            imp.set_position(self.channel, self.slice, self.frame)
        profile_plot.set_min_and_max(pp_min, pp_max)                 # :90


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: ~~**No `MENU_ROWS` and no `MENU_COMMAND`**~~ — one of each since
#: [#579](https://github.com/aseeber/PyFiji/issues/579), and **no `MENU_GAPS` at all**,
#: which is `executer._register_module`'s invariant that no module declares a label in both
#: read from the side where the dictionary empties. #141's rule is what moved: *a label in
#: `MENU_ROWS` with a reachable `NotTranscribed` is a row whose measured arm runs*, and this
#: row now has no reachable `NotTranscribed` at all — `profile_plot._refuse("line")` is one
#: `ProfilePlot` constructor away and is reached only by a selection `:24` lets through and
#: `:71-78` turns away, which neither committed specimen carries.
#:
#: There is **no `BUILT_LABELS`** because there is one label: that set is
#: `tests/test_command_registry.py`'s rule for a *multi-label* module, and a single-label
#: module declares the row and nothing else (`circular_roi_maker`'s shape).
#:
#: The label has **no trailing space** and its submenu has two: the path is
#: `Image > Stacks > Tools  > Plot XY Profile`, where `Tools ` is the props key's own
#: spelling. `docs/wayfinder/command-inventory.tsv:368` is where both are read off.
MENU_ROWS = {
    # IJ_Props.txt:178, tools_08
    "Plot XY Profile": "",
}

MENU_COMMAND = StackPlotter
