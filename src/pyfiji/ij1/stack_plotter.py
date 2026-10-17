"""TRANSCRIPTION — ij/plugin/StackPlotter.java, and `Image ▸ Stacks ▸ Tools  ▸ Plot XY
Profile`.

Ninety-three lines of ij1, one method, four `private int`s and no static of its own — and
the row has **three exits, two of which PyFiji reaches and answers in full**. The third
stops at `:65`'s `new ProfilePlot(imp)`, eleven statements in, one statement below a call
that has already moved the user's image.

For [#389](https://github.com/aseeber/PyFiji/issues/389); findings in
`docs/wayfinder/stack-plotter-rows.md`.

    run(arg)                  two guards, a dispatch, a walk, and the refusal    :21-91
    plot_extent(imp)          not ij1's — `:29-50` named so it can be graded      :29-50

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
between them leaves the image on the last position the loop set. PyFiji's exit is `:65` on
the **first** iteration, so a click here leaves the image at `i=0`'s position: slice 1 for a
plain stack, frame 1 for a hyperstack.

That is a divergence from a running Fiji and it is not a bug in the port — it is what
transcribing to the refusal means, and `docs/wayfinder/circular-roi-maker-rows.md` §2 is the
precedent for stating it as a measurement. The reference's `walk` group is the whole
sequence ij1 produces, graded against PyFiji's `set_position` for every index this row uses;
the `run` group's `imp.position` is where the two part.

WHAT IS MEASURED AND WHAT COULD NOT BE
======================================
`docs/wayfinder/stack-plotter-reference.tsv` is ij1 driven under `jjs` with no Fiji running,
including the whole row: `Interpreter.setBatchMode(true)` sends `ImagePlus.show()` down
`ImagePlus.java:496-503` into the batch image table, so `output.show()` builds no window and
the plots can be read back as pixels. Seven groups, and the two below `:65` — `run` and
`ylimits` — are gated in `--compare` because they are the mechanism.

What no instrument here reaches is the *window*: the 1576,153,722,487 geometry
`docs/wayfinder/command-effects.tsv:203` recorded for this row came off a running Fiji and
stays that row's. The image inside it is here.

NOT TRANSCRIBED
===============

`:54` onward — `new ProfilePlot(imp)`, `getPlot()`, `Plot.getSize()`,
`Plot.getProcessor()`, the output `ImageStack` and `output.show()`. One mechanism,
`ij.gui.ProfilePlot`, declared in `command_survey.MECHANISM_NAMES` since
[#290](https://github.com/aseeber/PyFiji/issues/290) and named by `gel_analyzer` and
`profiler` before this row.

`:66`'s `if (pPlot[i] == null) return;` is **not** transcribed and is named here rather than
left silent: `new` cannot return null in Java, so the test is dead on every path, and the
`return` under it would leave `ProfilePlot`'s two statics untouched anyway because `:71-74`
is below it. Python has no expression that could reproduce a branch nothing can take.
"""
from __future__ import annotations

from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed

#: `StackPlotter.run`'s title on both error arms, `:25` and `:31`. Spelled once because the
#: two arms spell it identically and a second copy is how they drift — and because it is
#: **not** the row's label: the menu says `Plot XY Profile` and the dialog says
#: `Stack Plotter`, which is the class's own name and is what a user sees when the row
#: refuses them.
ERROR_TITLE = "Stack Plotter"

#: `:25` and `:31`. Both are `IJ.error(String,String)` with a title, so both abort a macro.
NO_SELECTION = "Line or rectangular selection required"
NOT_A_STACK = "This plugin requires a stack"

#: `:84`, the output image's title — declared although it is below the refusal, for
#: `profile_plot.MIN_WIDTH`'s reason: a later reader finding it absent would have to guess
#: whether that was a reading or an oversight. `docs/wayfinder/command-effects.tsv:203`
#: measured it on a running Fiji as the front window's title after this row completes.
OUTPUT_TITLE = "Profile Plots"

#: The mechanism this row waits on. `ij.gui.ProfilePlot` leads the sentence because that is
#: what `command_survey.MECHANISM_NAMES` matches on, and this is the **third** class to name
#: it — `gel_analyzer` (#290) and `profiler` (#325) are the first two, so this row costs the
#: mechanism vocabulary nothing.
#:
#: The label and sentence counts are `tests/test_stack_plotter.py`'s to state and not this
#: comment's: #431 got that pair wrong by treating the smaller as the larger, and #447's
#: correction was that a count of labels on a mechanism is read off
#: `command_survey --pane mechanism`, never off a comment.
#:
#: ~~The clause about the constructor is what makes the sentence this row's rather than a
#: copy: `Profiler` asks for one profile of one plane, and this row asks for `length` of
#: them in a loop whose first iteration is already past a `setPosition`.~~
#:
#: **[#570](https://github.com/aseeber/PyFiji/issues/570) built the constructor and the
#: sentence moved past the loop**, which is the shape a paid mechanism leaves behind: the
#: clause that made this row's refusal *its own* was about the loop, and the loop now runs
#: to its end on both specimens. What stops the row is the statement after it, and it is a
#: different class. The `setPosition` clause is kept because it is still true and is still
#: the thing a reader of this row needs to know — the image has been moved before anything
#: raises — but it is now the second clause rather than the first.
NOT_TRANSCRIBED_SENTENCE = (
    "ij.gui.Plot, which StackPlotter.run:77 asks getSize() of so that it can open "
    "the output stack the length plots are drawn into (:78-85). getSize:457-468 is "
    "the plot's own size including its margins, which is not get_drawing_frame's "
    "rectangle, and PyFiji has no transcription of it. The per-position profile this "
    "row builds at :65 landed with #570, so the loop at :57-69 now runs whole and the "
    "row has still moved the user's image with imp.setPosition at :58-63 before "
    "anything raises")


def _refuse():
    """One raiser, so the class door and the row door say the same sentence.

    `profiler._refuse`'s contract, repeated for its reason: `MENU_GAPS` hands its value to
    `NeedsMechanism`, which wraps it in *"PyFiji has no ... yet"*, and a second spelling
    inside the method body is how the two drift.
    """
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED_SENTENCE} yet")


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
        """run, StackPlotter.java:21-91 — three exits, and the third is the mechanism.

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

        **The loop's first statement is a write to the user's image and the second is the
        refusal.** `:58-63` and then `:65`, in that order, which is why a PyFiji click on
        this row leaves the image at `i=0`'s position rather than where it found it: ij1's
        restore is `:87-88`, below `output.show()`, and there is no `finally` in the method
        to reach it from here. The module docstring has the account and
        `docs/wayfinder/stack-plotter-rows.md` §4 has the measurement.

        `ymin` and `ymax` are **not** transcribed, and their absence is the one thing in this
        method that a later reader could mistake for an oversight: `:55-56` declare them
        `0` and `:67-68` move them only by `<` and `>`, so the y-axis of every plot this row
        draws contains zero whether the data does or not. They are `ProfilePlot`'s numbers —
        the accumulator reads `pPlot[i].getMin()` — so they arrive with the mechanism, and
        the reference's `ylimits` group is the measurement waiting for it.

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
        # `:54-56` are `new ProfilePlot[length]` and the two accumulators, and all three are
        # the mechanism's — see the docstring on `ymin`.
        for i in range(length):                                      # :57
            if dim == 3:
                imp.set_position(*imp.position_from_index(i + 1))    # :58
            if dim > 3:                                              # :59
                if plot_frames:
                    imp.set_position(self.channel, self.slice, i + 1)   # :61
                else:
                    imp.set_position(self.channel, i + 1, self.frame)  # :63
            _refuse()                                                # :65


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: **No `MENU_ROWS` and no `MENU_COMMAND`**, which is `executer._register_module`'s
#: invariant that no module declares a label in both — and #141's rule for why the split
#: matters: a label in `MENU_ROWS` with a reachable `NotTranscribed` is a row whose measured
#: arm runs, and this row has no arm that completes. `gel_analyzer` and `profiler` are the
#: precedents, and both name this same mechanism.
#:
#: `register_menu_rows` answers off `MECHANISM_GAPS` with `NeedsMechanism`
#: (`executer.py:1631`) before it reaches the `NotBuilt` branch at `:1629`.
#:
#: The label has **no trailing space** and its submenu has two: the path is
#: `Image > Stacks > Tools  > Plot XY Profile`, where `Tools ` is the props key's own
#: spelling. `docs/wayfinder/command-inventory.tsv:368` is where both are read off.
MENU_GAPS = {
    # IJ_Props.txt:178, tools_08
    "Plot XY Profile": NOT_TRANSCRIBED_SENTENCE,
}
