"""TRANSCRIPTION — ij/plugin/HyperStackReducer.java, `Image ▸ Hyperstacks ▸ Reduce
Dimensionality...`.

198 lines, one menu row, and a class **four other modules have been waiting on since
[#335](https://github.com/aseeber/PyFiji/issues/335)** without any of them having read it.

    Image ▸ Hyperstacks ▸ Reduce Dimensionality...   ij.plugin.HyperStackReducer
                                                     IJ_Props.txt:188 hyperstacks04

for [#317](https://github.com/aseeber/PyFiji/issues/317). No Fiji was launched. Findings:
`docs/wayfinder/hyperstack-rows.md`.

THE CLASS IS HERE WHOLE AND THE ROW STILL REFUSES, ON THE DIALOG
================================================================
Every statement of `run`, `reduce`, `showDialog`, `dialogItemChanged` and
`getNewDimensions` is below, and the row is a `MENU_GAPS` entry anyway: `showDialog` builds
two messages and up to four checkboxes, **not one of which is a single-column cell**, so both
of `GridBagLayout`'s columns stay 0 px wide while every cell spans two and
`generic_dialog.arrange_grid` raises. Measured under all three measurers — 34 px needed
against 0 given under the zero-width one, from the insets alone — which is the bar
`ij1/profiler.py` set.

It is the **sixth dialog** `arrange_grid` turns away (`arrange_grid`'s own list, now six) and
the **third row** filed in the queue under that name: the other two are
`Process ▸ FFT ▸ FFT Options...` and `Edit ▸ Options ▸ Roi Defaults...`. The gap between six
and three is the rule `ij1/profiler.py:127-135` states — `Plot Profile`,
`Profile Plot Options...` and `File ▸ Page Setup...` each stop on a **widget** this layout
never gets to price, so they are filed under the widget and the layout is their docstring's
finding. This dialog has no unbuilt widget in front of it, so here the layout is the answer.

So the row cannot do its job on **any** image, which `runs` would have claimed. **And the
refusal is not only the row's**: `run:44` is where *every* caller of `run` stops, script
included, so its second half — the two destinations, the composite wrap, the show and the two
arms below that raise by name — is transcribed and unreachable. What a caller **can** reach is
`reduce(imp2)`, which is the method `ChannelSplitter.split` calls and which needs no dialog.
That is the half `tests/test_hyperstack_rows.py` grades against the source, and it is here for
the day `split`'s own remaining absence is paid.

THE CELL IS THREE STATEMENTS AND THE CLASS IS NOT ONE OF THEM
=============================================================
`docs/wayfinder/command-effects.tsv:211` is `THREW` on both specimens, with the same log on
each — `Reducer: HyperStack required` and a `java.lang.RuntimeException: Macro canceled`. That
is `:32-35`, the third and fourth statements of `run`:

    if (!imp.isHyperStack() && imp.getNChannels()==1) {
        IJ.error("Reducer", "HyperStack required");
        return;
    }

Both committed specimens are plain z-stacks — `1,17,1` and `1,16,1` — so `getNDimensions()` is
3 and the channel count is 1, and the row turns them away before it reads a pixel. Every other
statement in this file is graded against ij1's source, because **nothing committed anywhere
measures a single execution of `reduce`**: `docs/wayfinder/macro-fork.tsv:211` files the row
`refused`, and the four other tables that name this class (`cell-reproducibility.tsv:211`,
`write-census.tsv:211`, the two `command-effects` specimens) all record the same error.

**AND `&&` IS NOT `||`.** The guard lets a **single-slice, multi-channel** image through —
`isHyperStack()` is false for `3,1,1` and `getNChannels()` is 3 — which is the one shape that
reaches `showDialog` without being a hyperstack at all. `getNewDimensions()` then prices it at
`3x1x1`, `showDialog` draws one checkbox instead of three, and `reduce` copies three channels
of one plane each. Written down because the row's *name* says hyperstack and its guard does
not.

THE FOUR CALLERS WERE NEVER WAITING ON THIS CLASS
==================================================
`ij1/channel_splitter.py`, `ij1/filters3d.py`, `ij1/binner.py` and `ij1/channel_arranger.py`
each refused an arm naming `ij.plugin.HyperStackReducer`, and
`docs/wayfinder/hyper-stack-maker-rows.md` §8 counted **four callers waiting**. All four reach
it through one function — `ChannelSplitter.split` (`ChannelSplitter.java:78`, `:87`) — and that
function has a statement of its own that this class does not touch: `:89`'s three-argument
`IJ.run(imp, command, options)`, which `ij1/batch_measure.py` already names as a gap.

The other candidate wall came down on the way past. `:80-83`'s null-slot `ImageStack` handed to
`new ImagePlus` is the **identical three lines** as `ImagePlus.createHyperStack`, which `run`
below needed at `:56` — so ADR 0007's answer to it is written once, in
`image_plus.create_hyper_stack`, and covers both.

So the reducer landing closes **none** of the four, and each of their sentences now names the
wall that was actually in front of it. That is this ticket's second finding and it is the
useful one: *a refusal that names the furthest class it can see measures the reader's reach
and not the distance*. `ij1/channel_splitter.py`'s `SPLIT_GREYS_ABSENT` is where it is
recorded from the other end.

WHAT THIS CLASS NEEDED THAT PYFIJI DID NOT HAVE
================================================
* **`ImagePlus.getBytesPerPixel`** (`ImagePlus.java:1401-1407`) — `image_plus.bytes_per_pixel`,
  and it is **not** `bit_depth()/8`: RGB is 24 bits and four bytes.
* **`ImagePlus.createHyperStack`** (`:2668-2687`) — `image_plus.create_hyper_stack`, whose one
  divergence (zeroed planes where ij1 leaves nulls) is stated there and is unobservable on the
  only path that reaches it.

NOT TRANSCRIBED, each named where it is
=======================================
* **`IJ.run(imp2, "Grays", "")`** (`:67`), in `run` — the same three-argument door
  `ChannelSplitter.split` needs.
* **`ImagePlus.setImage(ImagePlus)`** (`:70`), in `run` — it reads `CompositeImage.getLuts()`,
  an accessor no file of this tree holds.

Both are written where the statement is rather than left out, which is
`stack_editor.convert_stack_to_images`' rule, and **neither is reachable today** — `run:44`
stops in front of both. In ij1 neither is on the path a click takes either: both need
`Keep source` **unticked**, and the checkbox opens ticked (`:15`, `:172`).
"""

from __future__ import annotations

from pyfiji.ij1 import (composite_image, generic_dialog, image_processor, image_stack,
                        overlay as overlay_module)
from pyfiji.ij1.hyper_stack_converter import is_composite
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed

#: What the row refuses with, and what `MENU_GAPS` hands `executer.NeedsMechanism`. The
#: measurement behind it is `tests/test_hyperstack_rows.py`, which drives `show_dialog` under
#: all three measurers — the bar `ij1/profiler.py` set for the same wall.
#:
#: **The sentence names the layout pass and nothing else**, because
#: `tests/test_command_registry.py`'s `test_the_patterns_are_disjoint_over_every_live_refusal`
#: requires exactly one `command_survey.MECHANISM_NAMES` entry to match a live refusal.
#: `ij1/profiler.py:127-135` states that rule; the difference here is that this dialog has no
#: unbuilt *widget* in front of the layout, so the layout is what the row waits on rather than
#: the finding standing behind a widget's name.
DIALOG_ABSENT = (
    "GridBagLayout's column-growth pass, which the Reduce dialog needs and which "
    "generic_dialog.arrange_grid refuses under every measurer: the dialog at "
    "HyperStackReducer.java:159-179 adds two messages and up to four boxes to tick and not "
    "one single-column cell, "
    "so both columns stay 0px wide while every cell spans 2 -- 34px needed against 0 given "
    "under a zero-width measurer, from the insets alone. Every widget it asks for is built; "
    "what is missing is the growth pass that would widen a column to fit a spanning cell. "
    "The class itself is transcribed whole in this module, guard included -- and nothing "
    "reaches run's second half, because showDialog:44 is where every caller of run stops. "
    "What a script can reach is reduce(imp2), the method the channel splitter calls, which "
    "needs no dialog at all")

#: `:15`'s `static boolean keep = true` — the class's **only** static, written by
#: `dialogItemChanged` at `:186` and read by `showDialog` at `:172` and by `run` at `:47`,
#: `:49`, `:69` and `:77`. Held in a dict for `new_image.STATICS`' reason: a JVM-lifetime
#: static has no reset and a suite that could not clear it would have every case depending on
#: the order the cases ran in.
STATICS = {"keep": True}


def reset_statics() -> None:
    """Not ij1's — see `STATICS`. `hyper_stack_maker.reset_statics` is the same shape."""
    STATICS["keep"] = True


class HyperStackReducer:
    """HyperStackReducer, HyperStackReducer.java:10-198. A `PlugIn` **and** a `DialogListener`,
    which is what makes the dialog live: the MB figure under the checkboxes is re-priced on
    every tick.

    **Two constructors and they leave the object in different states** (`:17-27`). The default
    one sets nothing, so `run` is what fills the six fields; the `ImagePlus` one fills them and
    is the door `ChannelSplitter.split` uses (`ChannelSplitter.java:78`) — that caller never
    calls `run`, so the `imp` field and the `channels1`/`channels2` pairs are the whole of the
    contract between them.
    """

    def __init__(self, imp=None):
        """Both constructors, HyperStackReducer.java:17-27, as one optional argument.

            public HyperStackReducer() {
            }

            public HyperStackReducer(ImagePlus imp) {
                this.imp = imp;
                this.channels1 = this.channels2 = imp.getNChannels();
                this.slices1 = this.slices2 = imp.getNSlices();
                this.frames1 = this.frames2 = imp.getNFrames();
            }

        Python has no overloading and the two bodies are a prefix of each other, so the fork is
        `imp is None` rather than two classes. The six fields are declared in both arms because
        ij1 declares them at `:11-14` whichever constructor ran — `null` and `0` there, `None`
        and `0` here — and `reduce` reads three of them before it writes any.
        """
        #: `:11-14`. `imageSize` is megabytes per plane and is read only by
        #: `get_new_dimensions`; the `1`/`2` pairs are *before* and *after*, and only
        #: `dialogItemChanged` ever separates them.
        self.imp = imp
        self.channels1 = self.channels2 = 0
        self.slices1 = self.slices2 = 0
        self.frames1 = self.frames2 = 0
        self.image_size = 0.0
        if imp is not None:                                   # :22-27
            self.channels1 = self.channels2 = imp.n_channels  # :24
            self.slices1 = self.slices2 = imp.n_slices        # :25
            self.frames1 = self.frames2 = imp.n_frames        # :26

    def run(self, arg):
        """run(String), HyperStackReducer.java:29-81 — **the guard, the dialog, and two arms
        that build the destination differently**.

            imp = IJ.getImage();
            if (!imp.isHyperStack() && imp.getNChannels()==1) {
                IJ.error("Reducer", "HyperStack required");
                return;
            }
            ...
            imageSize = width*height*imp.getBytesPerPixel()/(1024.0*1024.0);
            int z0 = imp.getSlice();
            int t0 = imp.getFrame();
            if (!showDialog()) return;
            String title2 = keep?WindowManager.getUniqueName(imp.getTitle()):imp.getTitle();
            if (keep) {
                imp2 = IJ.createImage(title2, imp.getBitDepth()+"-bit", width, height,
                                      channels2*slices2*frames2);
                ...
            } else
                imp2 = imp.createHyperStack(title2, channels2, slices2, frames2,
                                            imp.getBitDepth());

        **The two arms differ by more than the title.** `keep` builds through `IJ.createImage`,
        which allocates black planes and needs three statements afterwards to set the
        dimensions, the calibration and the hyperstack flag; `!keep` builds through
        `ImagePlus.createHyperStack`, which does all three itself and leaves the planes null.
        The observable consequence is inside `reduce` — see `image_plus.create_hyper_stack`,
        where the fork the two arms select is the whole of the divergence ADR 0007 forces.

        **`arg` is never read.** The props entry is a bare class name (`IJ_Props.txt:188`), so
        the argument is `""` and there is nothing to dispatch on.

        **`z0`/`t0` are read before the dialog and used after the show** (`:42-43`, `:74-75`),
        which is what puts the reduced image on the *source's* slice: reduce a hyperstack while
        looking at z=7 and the result opens at z=7, not at 1. `reduce` has already left `imp2`
        at `1,1,1` (`:129`), so this is a second, later position write and not a leftover.

        **The `IJ.createImage` arm can return `null` and the guard is transcribed** (`:51`):
        that door checks available memory (`NewImage.CHECK_AVAILABLE_MEMORY`), so a reduction
        that does not fit is a silent return rather than an error — the only path out of this
        method that says nothing at all.
        """
        from pyfiji.ij1.window_manager import WindowManager

        self.imp = IJ.get_image()                             # :31
        if self.imp is None:                                  # `get_image`'s divergence
            return
        imp = self.imp
        if not imp.is_hyperstack() and imp.n_channels == 1:   # :32
            IJ.error("Reducer", "HyperStack required")        # :33
            return                                            # :34
        width = imp.width                                     # :36
        height = imp.height                                   # :37
        self.image_size = width * height * imp.bytes_per_pixel() / (1024.0 * 1024.0)  # :38
        self.channels1 = self.channels2 = imp.n_channels      # :39
        self.slices1 = self.slices2 = imp.n_slices            # :40
        self.frames1 = self.frames2 = imp.n_frames            # :41
        z0 = imp.position[1]                                  # :42, `imp.getSlice()`
        t0 = imp.position[2]                                  # :43, `imp.getFrame()`
        if not self.show_dialog():                            # :44
            return                                            # :45
        keep = STATICS["keep"]
        title2 = (WindowManager.get_unique_name(imp.title) if keep else imp.title)   # :47
        if keep:                                              # :49
            imp2 = IJ.create_image(title2, f"{imp.bit_depth()}-bit", width, height,
                                   self.channels2 * self.slices2 * self.frames2)     # :50
            if imp2 is None:                                  # :51
                return
            imp2.set_dimensions(self.channels2, self.slices2, self.frames2)          # :52
            imp2.set_calibration(imp.calibration)             # :53
            imp2.open_as_hyperstack = True                    # :54
        else:                                                 # :55
            imp2 = imp.create_hyper_stack(title2, self.channels2, self.slices2,
                                          self.frames2, imp.bit_depth())             # :56
        imp2.set_property("Info", imp.get_property("Info"))   # :57
        imp2.set_properties(imp.properties_as_array())        # :58
        self.reduce(imp2)                                     # :59
        if (self.channels2 > 1 and self.channels2 == imp.n_channels
                and is_composite(imp)):                      # :60
            mode = imp.display_mode                           # :61, `getMode()`
            imp2 = composite_image.wrap(imp2, mode)           # :62
            composite_image.copy_luts(imp2, imp)              # :63
        else:                                                 # :64
            lo, hi = imp.display_range()                      # :65
            imp2.set_display_range(lo, hi)                    # :65
            if is_composite(imp) and imp.display_mode == composite_image.GRAYSCALE:  # :66
                # `:67` — `IJ.run(imp2, "Grays", "")`.
                raise NotTranscribed(
                    "the three-argument IJ.run(ImagePlus, String, String) (IJ.java:317-330), "
                    "which runs a command against an image that is not the current one by "
                    "parking it with WindowManager.setTempCurrentImage and putting the "
                    "previous one back. HyperStackReducer.run:67 uses it to re-grey a "
                    "reduction of a composite that was in GRAYSCALE mode, and "
                    "ChannelSplitter.split:89 uses it for the same command on each channel it "
                    "cuts out. The Grays row itself is built (ij1/lut_loader.py), so what is "
                    "missing is the door and not the command; ij1/batch_measure.py names the "
                    "same door for Analyze > Measure")
        if imp.get_window() is None and not keep:             # :69
            # `:70` — `imp.setImage(imp2)`.
            raise NotTranscribed(
                "ImagePlus.setImage(ImagePlus) (ImagePlus.java:704-733), which replaces one "
                "image's pixels, dimensions, LUTs and display mode with another's in place. "
                "It reads CompositeImage.getLuts() at :717, an accessor no file of this tree "
                "holds -- composite_image.set_luts is the writer and the reader was never "
                "wanted. HyperStackReducer.run:69-71 takes this arm only for a source that "
                "has no window and a Keep source checkbox that is clear, so no click reaches "
                "it; Filters3D.filterHyperstack:136 is the other caller")
        imp2.show()                                           # :73
        if z0 > 1 or t0 > 1:                                  # :74
            imp2.set_position(1, z0, t0)                      # :75
        if not keep:                                          # :77
            imp.changes = False                               # :78
            imp.close()                                       # :79
        return imp2

    def reduce(self, imp2):
        """reduce(ImagePlus), HyperStackReducer.java:83-133 — **the copy, and the axis a `1`
        stands for**.

            this.channels2 = imp2.getNChannels(); ... // re-read off the destination
            int c1 = imp.getChannel(); int z1 = imp.getSlice(); int t1 = imp.getFrame();
            for (int c=1; c<=channels; c++) {
                if (channels==1) c = c1;
                LUT lut = imp.isComposite()?((CompositeImage)imp).getChannelLut()
                                           :imp.getProcessor().getLut();
                imp.setPositionWithoutUpdate(c, 1, 1);
                ImageProcessor ip = imp.getProcessor();
                double min = ip.getMin(); double max = ip.getMax();
                for (int z=1; z<=slices; z++) {
                    if (slices==1) z = z1;
                    for (int t=1; t<=frames; t++) {
                        if (frames==1) t = t1;
                        int n1 = imp.getStackIndex(c, z, t);
                        ...
                    }
                }
            }

        **`if (channels==1) c = c1;` inside the loop is the whole algorithm.** A destination
        with one channel does not mean *channel 1* — it means *the channel the source is
        showing*, and the same line appears for z and for t. So `Reduce Dimensionality...` with
        `Channels` unticked keeps the current channel and drops the rest, which is why `run`
        reads the position at `:42-43` and why this method restores it at `:127`. The
        assignment also **ends the loop** — `c` becomes `c1` and the `c<=channels` test fails
        on the next round for any `c1>=1` — so the single-channel case is one iteration at the
        current position rather than one at position 1.

        **The LUT is read before the position moves** (`:99` then `:100`), so a composite's
        per-channel LUT is the one for the channel the source was *already* on, not for `c`.
        `CompositeImage.getChannelLut()` with no argument is the current channel's
        (`composite_image.get_channel_lut`), and ij1 re-reads it on every pass through a loop
        that has just moved the position — so every channel of the destination is given the
        source's *first* channel's table. Transcribed as written; it is ij1's bug and it is
        load-bearing for anyone comparing pixels.

        **The two ways a plane arrives** (`:112-115`) are the fork
        `image_plus.create_hyper_stack` is about: `setPixels` when the destination slot is
        null and `insert` when it is not. PyFiji's slots are never null, so the `insert` arm is
        the live one here — the arm ij1 itself takes on `run`'s `keep` path, which is the one a
        click selects.

        **`imp2.resetStack()` at `:128` is ADR 0007's seam and ij1 says so**: its comment is
        */\\* Hack needed to make the HyperStackReducer work. \\*/* (`ImagePlus.java:1926`), and
        what it does is re-point the image's cached front processor at `stack.getProcessor(1)`
        while keeping the colour model and the range. PyFiji's `ImagePlus` has no cached
        processor to re-point — it has a plane source, and the writes above went into a `Stack`
        the adapter handed out — so the statement that makes them visible is
        `image_stack.set_stack`. One line for one line, and the reason they correspond is that
        ij1's hack exists for precisely the aliasing ADR 0007 removed.

        **The overlay is reduced along the same axes** (`:130-132`), through `_reduce_overlay`.
        `getHideOverlay()` is tested, so a hidden overlay is not carried at all.
        """
        self.channels2 = imp2.n_channels                      # :84
        self.slices2 = imp2.n_slices                          # :85
        self.frames2 = imp2.n_frames                          # :86
        channels = imp2.n_channels                            # :87
        slices = imp2.n_slices                                # :88
        frames = imp2.n_frames                                # :89
        imp = self.imp
        c1, z1, t1 = imp.position                             # :90-92
        stack = image_stack.stack_of(imp)                     # :95
        stack2 = image_stack.stack_of(imp2)                   # :96
        c = 1
        while c <= channels:                                  # :97
            if channels == 1:                                 # :98
                c = c1
            # `:99` — and the read is **before** `setPositionWithoutUpdate`, so this is the
            # channel the source is on rather than `c`. See the docstring.
            lut = (composite_image.get_channel_lut(imp) if is_composite(imp)
                   else imp.color_model)
            # `:100`, `setPositionWithoutUpdate(c, 1, 1)`. `noUpdateMode` in ij1 selects the
            # arm that does **not** ask the `StackWindow` to redraw (`ImagePlus.java:1862-1873`);
            # `ImagePlus.set_position` is already that arm — it writes both stores and repaints
            # nothing, and its own docstring says so — so the flag has no counterpart and needs
            # none.
            imp.set_position(c, 1, 1)                         # :100
            ip = imp.processor()                              # :101
            minimum, maximum = ip.range()                     # :102-103
            z = 1
            while z <= slices:                                # :104
                if slices == 1:                               # :105
                    z = z1
                t = 1
                while t <= frames:                            # :106
                    if frames == 1:                           # :107
                        t = t1
                    n1 = imp.stack_index(c, z, t)             # :108
                    ip = stack.get_processor(n1)              # :109
                    label = stack.get_slice_label(n1)         # :110
                    n2 = imp2.stack_index(c, z, t)            # :111
                    if stack2.get_pixels(n2) is not None:     # :112
                        stack2.set_pixels(
                            image_processor.insert(stack2.get_processor(n2), ip, 0, 0).pixels,
                            n2)                               # :113
                    else:                                     # :114
                        stack2.set_pixels(ip.pixels, n2)      # :115
                    stack2.set_slice_label(label, n2)         # :116
                    t += 1
                z += 1
            if lut is not None:                               # :119
                if imp2.composite:                            # :120
                    composite_image.set_current_channel_lut(imp2, lut.palette)   # :121
                else:                                         # :122
                    imp2.color_model = lut                    # :123
            imp2.set_display_range(minimum, maximum)          # :125
            c += 1
        imp.set_position(c1, z1, t1)                          # :127
        image_stack.set_stack(imp2, stack2)                   # :128, `imp2.resetStack()`
        imp2.set_position(1, 1, 1)                            # :129
        source_overlay = imp.overlay                          # :130
        if source_overlay is not None and not imp.get_hide_overlay():   # :131
            imp2.set_overlay(self._reduce_overlay(source_overlay))      # :132

    def _reduce_overlay(self, ov):
        """The private `reduce(Overlay)`, HyperStackReducer.java:135-157 — **seven arms and no
        default**.

            Overlay overlay2 = overlay.duplicate();
            if (channels2==1 && slices2==slices1 && frames2==frames1)
                overlay2.crop(c1, c1, 1, slices1, 1, frames1);
            else if ...
            return overlay2;

        Marcel Boeglin's 2013 addition, and the ladder enumerates every way the three
        checkboxes can come back **except all three ticked** — which is the case that needs no
        crop, and which falls off the bottom returning the duplicate whole. So an overlay
        survives a reduction that reduces nothing, uncropped, and that is a fall-through rather
        than an eighth arm.

        Each arm pins the axes that shrank to the source's current position and leaves the ones
        that did not at their full range, which is `reduce`'s `if (slices==1) z = z1` written a
        second time in a second vocabulary. `overlay.crop_czt` is
        `Overlay.crop(int,int,int,int,int,int)` and takes the six bounds in the same order.

        A method on the class rather than a module function, because all three of `c1`, `z1`
        and `t1` are read off `self.imp` and both `1` and `2` field triples are read off
        `self` — ij1's is `private` for the same reason.
        """
        imp = self.imp
        c1, z1, t1 = imp.position                             # :138-140
        overlay2 = overlay_module.duplicate(ov)               # :141
        c2, s2, f2 = self.channels2, self.slices2, self.frames2
        c_all, s_all, f_all = self.channels1, self.slices1, self.frames1
        if c2 == 1 and s2 == s_all and f2 == f_all:                          # :142
            return overlay_module.crop_czt(overlay2, c1, c1, 1, s_all, 1, f_all)      # :143
        if c2 == c_all and s2 == 1 and f2 == f_all:                          # :144
            return overlay_module.crop_czt(overlay2, 1, c_all, z1, z1, 1, f_all)      # :145
        if c2 == c_all and s2 == s_all and f2 == 1:                          # :146
            return overlay_module.crop_czt(overlay2, 1, c_all, 1, s_all, t1, t1)      # :147
        if c2 == c_all and s2 == 1 and f2 == 1:                              # :148
            return overlay_module.crop_czt(overlay2, 1, c_all, z1, z1, t1, t1)        # :149
        if c2 == 1 and s2 == s_all and f2 == 1:                              # :150
            return overlay_module.crop_czt(overlay2, c1, c1, 1, s_all, t1, t1)        # :151
        if c2 == 1 and s2 == 1 and f2 == f_all:                              # :152
            return overlay_module.crop_czt(overlay2, c1, c1, z1, z1, 1, f_all)        # :153
        if c2 == 1 and s2 == 1 and f2 == 1:                                  # :154
            return overlay_module.crop_czt(overlay2, c1, c1, z1, z1, t1, t1)          # :155
        return overlay2                                                      # :156

    def show_dialog(self):
        """showDialog, HyperStackReducer.java:159-179 — **a widget per axis, and only for an
        axis that is longer than one**.

            GenericDialog gd = new GenericDialog("Reduce");
            gd.setInsets(10, 20, 5);
            gd.addMessage("Create image with:");
            gd.setInsets(0, 35, 0);
            if (channels1!=1) gd.addCheckbox("Channels ("+channels1+")", true);
            ...
            gd.addMessage(getNewDimensions()+"      ");
            gd.setInsets(15, 20, 0);
            gd.addCheckbox("Keep source", keep);
            gd.addDialogListener(this);
            gd.showDialog();

        **Three of the four checkboxes are conditional and the fourth is not**, so the number
        of widgets is a function of the image: a `3,10,1` hyperstack gets two axis boxes and
        `Keep source`, a `1,10,5` gets two others. `dialogItemChanged` below reads them back in
        the same conditional order, which is what keeps `getNextBoolean`'s positional cursor
        aligned — a dialog whose widget *count* varies is the shape `GenericDialog`'s cursor is
        least forgiving of.

        **The three axis boxes open ticked with a literal `true`**, not with a remembered
        value; only `Keep source` carries the static (`:172`). So a reduction never remembers
        which axes it dropped last time, and always remembers whether it kept the source.

        **`addDialogListener` is the live MB label.** `gd.getMessage()` is the *last* message
        widget added (`:170`'s dimensions line), and `dialogItemChanged` rewrites its text on
        every tick — so the `2x10x1 (7MB)` under the boxes is recomputed rather than drawn
        once. `ij1/generic_dialog.py` has both halves: `add_dialog_listener` and `get_message`.

        The four trailing spaces on `:170` are ij1's own padding for a label that is about to
        get longer, and they are transcribed because the widget's width is measured from the
        string it was built with.
        """
        gd = generic_dialog.GenericDialog("Reduce")            # :160
        gd.set_insets(10, 20, 5)                               # :161
        gd.add_message("Create image with:")                   # :162
        gd.set_insets(0, 35, 0)                                # :163
        if self.channels1 != 1:                                # :164
            gd.add_checkbox(f"Channels ({self.channels1})", True)
        gd.set_insets(0, 35, 0)                                # :165
        if self.slices1 != 1:                                  # :166
            gd.add_checkbox(f"Slices ({self.slices1})", True)
        gd.set_insets(0, 35, 0)                                # :167
        if self.frames1 != 1:                                  # :168
            gd.add_checkbox(f"Frames ({self.frames1})", True)
        gd.set_insets(5, 20, 0)                                # :169
        gd.add_message(self.get_new_dimensions() + "      ")   # :170
        gd.set_insets(15, 20, 0)                               # :171
        gd.add_checkbox("Keep source", STATICS["keep"])        # :172
        gd.add_dialog_listener(self)                           # :173
        gd.show_dialog()                                       # :174
        if gd.was_canceled:                                    # :175
            return False                                       # :176
        return True                                            # :178

    def dialog_item_changed(self, gd, e):
        """dialogItemChanged, HyperStackReducer.java:181-190 — **the reader, and it is the only
        one**.

            if (IJ.isMacOSX()) IJ.wait(100);
            if (channels1!=1) channels2 = gd.getNextBoolean()?channels1:1;
            if (slices1!=1) slices2 = gd.getNextBoolean()?slices1:1;
            if (frames1!=1) frames2 = gd.getNextBoolean()?frames1:1;
            keep = gd.getNextBoolean();
            if (imp!=null && imp.getWindow()!=null)
                ((Label)gd.getMessage()).setText(getNewDimensions());
            return true;

        **`showDialog` never reads the checkboxes.** It returns `!wasCanceled()` and nothing
        else, so every value `run` acts on arrives through this listener — which
        `GenericDialog.showDialog` calls once before it returns (`GenericDialog.java:1577-1580`,
        and `ij1/generic_dialog.py:1798` is that call). A dialog with no listener would leave
        `channels2`/`slices2`/`frames2` at the source's counts and `keep` at whatever the static
        held, which is a *different* reduction and not a failed one.

        **The label is rewritten only for an image with a window** (`:187`). `ChannelSplitter`
        builds this class with an `ImagePlus` and never shows a dialog, so the guard is for the
        case where `imp` is set and `gd.getMessage()` is not a live widget; PyFiji's
        `get_message` answers `None` for a dialog that was never shown, and the guard is
        transcribed as ij1 spells it rather than as that.

        **`IJ.isMacOSX()`'s 100 ms wait** (`:182`) is false on the target install
        (`docs/agents/measuring.md` names the platform), so the arm taken here is ij1's own on
        Windows. Named rather than transcribed, because `IJ.wait` on the arm that never runs
        would be a sleep no reader could reach.

        Returns `True` unconditionally, which for a `DialogListener` means *the values are
        valid* — so this dialog's OK button is never disabled.
        """
        if self.channels1 != 1:                                # :183
            self.channels2 = self.channels1 if gd.get_next_boolean() else 1
        if self.slices1 != 1:                                  # :184
            self.slices2 = self.slices1 if gd.get_next_boolean() else 1
        if self.frames1 != 1:                                  # :185
            self.frames2 = self.frames1 if gd.get_next_boolean() else 1
        STATICS["keep"] = gd.get_next_boolean()                # :186
        if self.imp is not None and self.imp.get_window() is not None:      # :187
            message = gd.get_message()                         # :188
            if message is not None:
                message.text = self.get_new_dimensions()
        return True                                            # :189

    def get_new_dimensions(self):
        """getNewDimensions, HyperStackReducer.java:192-196 — the `cxzxt (nMB)` label.

            String s = channels2+"x"+slices2+"x"+frames2;
            s += " ("+(int)Math.round(imageSize*channels2*slices2*frames2)+"MB)";

        `imageSize` is **one plane** in megabytes (`run:38`), so the figure is the destination's
        whole size and is recomputed from the three current answers on every tick.

        **`Math.round` on a `double` and then `(int)`** — `java_round_to_int` is the pair, and
        it is not Python's `round`: Java rounds half **up** where Python rounds half to even,
        so a 0.5 MB reduction reads `1MB` in ij1 and would have read `0MB` here. The difference
        is reachable — a 512x512 8-bit single plane is exactly 0.25 MB, and two of them 0.5.
        """
        from pyfiji.ij1.image_plus import java_round_to_int

        s = f"{self.channels2}x{self.slices2}x{self.frames2}"          # :193
        n = java_round_to_int(self.image_size * self.channels2
                              * self.slices2 * self.frames2)           # :194
        return f"{s} ({n}MB)"                                          # :195


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one row, and it is a `MENU_GAPS` entry rather than a `MENU_ROWS` one — see
#: `DIALOG_ABSENT` and the module docstring. No `MENU_COMMAND`, because this module registers
#: no label a click runs; `ij1/roi_defaults_dialog.py` is the standing shape for a module whose
#: only declaration is this table.
MENU_GAPS = {
    "Reduce Dimensionality...": DIALOG_ABSENT,          # IJ_Props.txt:188 hyperstacks04
}
