"""TRANSCRIPTION — ij/plugin/ChannelSplitter.java, `Image > Color > Split Channels`.

152 lines, one row, **three arms, and the arm the reference measured is the error.**
`command-effects.tsv:166` records the same thing on both specimens —
`log=Split Channels: Multichannel image required` and
`threw=java.lang.RuntimeException: Macro canceled`, 101 ms and 64 ms — because neither of
ADR 0014's specimens is multichannel or RGB: `a` is `64x64x17:8bit` and `b` is
`96x64x16:16bit`, both plain z-stacks with one channel.

So the cell grades `:30-31` and nothing else, which is
[#335](https://github.com/aseeber/PyFiji/issues/335)'s recurring finding — three of this
submenu's four non-window rows are measured reaching a type guard. `Image > Type`'s ticket
([#365](https://github.com/aseeber/PyFiji/issues/365)) found five of seven the same way,
so the shape is the **specimen set** and not the submenu, and a ticket that priced these
rows by their classes' line counts would have priced them all wrong.

WHAT IS BUILT, AND THE ONE CALL THAT STOPS THE OTHER ARM
=========================================================
Everything except the composite arm:

| `run`'s arm                     | `:15-31`   | what it needs                       |
| ------------------------------- | ---------- | ----------------------------------- |
| `imp.isComposite()`             | `:16-27`   | `split()`, and that needs one call  |
| `getType()==COLOR_RGB`          | `:28-29`   | built, whole                        |
| anything else                   | `:30-31`   | built — the measured cell           |

`split(ImagePlus)` (`:61-96`) forks the same way: its 24-bit arm is three `new ImagePlus`
over `splitRGB` and is built; its hyperstack arm walks the channels through
`HyperStackReducer.reduce` (`:78`, `:87`) and then re-greys each one at `:89` with the
three-argument `IJ.run`, which is the door this tree does not hold. That is one absent
door for one arm, named where the arm is rather than at the row, because the row's own
measured cell never reaches it.

**That sentence named the reducer until
[#317](https://github.com/aseeber/PyFiji/issues/317)**, which transcribed the class and found
that none of its four waiting callers moved — all four arrive here, and what was in front of
them was this function's own `:89`. `SPLIT_GREYS_ABSENT` carries the whole correction.

**`imp.close()` is not what stops it**, and that is worth saying because `Stack to Images`
([#388](https://github.com/aseeber/PyFiji/issues/388)) *was* stopped there. Both live arms
here close their source — `:21` and `:41` — and `ij1/image_plus.close` does the manager
half of `ImageWindow.close`, exactly as `RGBStackMerge.mergeStacks` (`:213`) already
relies on in a row that runs. What made #388's row refuse was that its cell **measured the
source's window going away** (`nimg=2>18`); this row's cell measures an error message, so
the divergence `docs/wayfinder/port-divergences.md` records for `close` is not one this
row's oracle can see. Named here so the next reader does not have to reconstruct why two
rows one submenu apart were answered differently.

THREE THINGS ONLY READING THE SOURCE SAYS
=========================================
1. **`splitRGB(ImageStack, boolean)` consumes its argument when `keepSource` is false, and
   it does it by reading slice 1 every time.** `slice += inc` with `inc = keepSource?1:0`
   (`:131`, `:139`) and `rgb.deleteSlice(1)` (`:142`) are one mechanism: with `keepSource`
   the cursor advances and the source survives; without it the cursor stands still and the
   source is emptied from the front. #88's *"a public static can consume the object you
   handed it"* caution, third instance — `composite_converter` has the other two.
2. **The alpha byte is dropped here and nowhere is it put back.** `cp.getRGB(r,g,b)`
   (`:140`) is three of the four bytes, which `color_processor.get_rgb`'s docstring already
   names this row as a sharer of.
3. **The click can never keep the source.** `keepSource = IJ.altKeyDown()` (`:35`), and
   `IJ.alt_key_down()` is false for every PyFiji gesture there is (`ij.py` says why), so
   the surviving-source arm is unreachable from a menu row and reachable from a Python
   caller. Both are transcribed, which is criterion 5's shape — `Commands.new`'s Alt fork
   is the precedent and the difference is that this one is *built* on both sides.

WHAT IS NOT TRANSCRIBED
=======================
* `IJ.run(imp2, "Grays", "")` (`:89`) — `split`'s hyperstack arm refuses by name, and it is
  the whole of what that arm still lacks. `HyperStackReducer` (`:78`, `:87`) **is** here now
  (`ij1/hyper_stack_reducer.py`, #317) and so is `:80-83`'s empty stack; the arm is not built
  because the four rows behind it are other tickets' and no committed cell reaches it.
* `setIJMenuBar` (`:23`, `:44`, `:50`) — a `boolean` on `ImagePlus` whose whole effect in
  ij1 is an `IJ.wait(25)` inside `show` (`ImagePlus.java:533-534`) and whether the new
  window installs the menu bar (`ImageWindow.java:751`). PyFiji draws one menu bar for the
  application (ADR 0005), so there is no per-window menu to suppress and the arm this
  module takes is the one ij1 takes with the flag false: show the window, wait for nothing.
* `IJ.isMacOSX()`'s two `IJ.wait(500)` (`:47`, `:53`) — false on the target install, so
  the arm taken here is ij1's own on Windows.
* `setOpenAsHyperStack` (`:91`) — inside `split`'s hyperstack arm, below the refusal.
"""
from __future__ import annotations

from pyfiji.ij1 import color_processor, image_stack
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, ImagePlus
from pyfiji.ij1.shortfall import NotTranscribed

#: `split`'s hyperstack arm, named where the arm is. Not a `MENU_GAPS` entry and therefore
#: not a `command_survey.MECHANISM_NAMES` name: the row this module registers does not
#: reach it — its measured cell is the error at `:30-31` and a click on a composite is the
#: only way in — so declaring a mechanism here would put a name in the queue with no row
#: behind it, which is `commands.NOT_TRANSCRIBED`'s reason for leaving `ij` out.
#:
#: **THIS SENTENCE NAMED `ij.plugin.HyperStackReducer` UNTIL
#: [#317](https://github.com/aseeber/PyFiji/issues/317), AND THAT WAS THE READER'S REACH AND
#: NOT THE DISTANCE.** Four modules refused an arm on that class —
#: this one, `filters3d`, `binner` and `channel_arranger`, all four of them reaching it through
#: *this function* — and `docs/wayfinder/hyper-stack-maker-rows.md` §8 counted them as four
#: callers waiting. The class is now transcribed whole in `ij1/hyper_stack_reducer.py` and
#: **not one of the four moved**, because what was in front of them was always here in `split`:
#: one call at `:89`. The general form is worth keeping: *a refusal that names the furthest
#: class it can see measures how far the reader got.* `hyper_stack_reducer`'s docstring states
#: it from the other end.
#:
#: **And `:80-83`'s null-slot stack is no longer one of the two**, which is the other half of
#: the correction. `new ImageStack(w,h,size)` with a real plane pushed into slot 1 and taken
#: straight back out has no shape under ADR 0007's dense volume, and #317 answered it for
#: `ImagePlus.createHyperStack` — the identical three lines — by allocating zeroed planes and
#: recording what that costs: `reduce`'s fork at `HyperStackReducer.java:112-115` takes
#: `insert` instead of `setPixels`, so the channel image copies where ij1 aliases. Same pixels,
#: no shared array, and `ChannelSplitter.run` closes the source two statements later either
#: way. So this arm is one call from working and #317 did not build it: the four rows behind it
#: belong to other tickets and **none of them has a committed cell that reaches `split` at
#: all**, so there would be nothing to grade the build against.
SPLIT_GREYS_ABSENT = (
    "the three-argument IJ.run(ImagePlus, String, String) (IJ.java:317-330), which runs a "
    "command against an image that is not the current one by parking it with "
    "WindowManager.setTempCurrentImage and putting the previous one back. "
    "ChannelSplitter.split:89 uses it to re-grey each channel it cuts out of a composite that "
    "was in GRAYSCALE mode, and HyperStackReducer.run:67 uses it for the same command on a "
    "reduction. The Grays row itself is built (ij1/lut_loader.py), so what is missing is the "
    "door and not the command; ij1/batch_measure.py names the same door for Analyze > Measure. "
    "Everything else this arm needs is here as of #317 -- ij.plugin.HyperStackReducer is "
    "transcribed in ij1/hyper_stack_reducer.py and the null-slot stack at :80-83 is "
    "ImagePlus.createHyperStack's three lines, answered there")


def split_rgb_stack(rgb, keep_source: bool):
    """splitRGB, ChannelSplitter.java:122-149 — **the static, and it can empty its
    argument**.

        int slice = 1;
        int inc = keepSource?1:0;
        for (int i=1; i<=n; i++) {
            cp = (ColorProcessor)rgb.getProcessor(slice);
            slice += inc;
            cp.getRGB(r,g,b);
            if (!keepSource) rgb.deleteSlice(1);
            channels[0].addSlice(null,r); ...
        }

    Returns the three 8-bit stacks in red, green, blue order. `n` is read **once**, before
    the loop (`:132`), which is what makes the consuming arm terminate at all: the source
    shrinks under the cursor and the count does not.

    `IJ.showStatus(i+"/"+n)` (`:134`) and `IJ.showProgress((double)i/n)` (`:146`) are
    transcribed — both are channels PyFiji has, and the status text is `i/n` with no space
    and no label, which is not the shape `IJ.show_progress_index` writes.
    """
    w, h = rgb.width, rgb.height                                   # :123-124
    channels = [image_stack.Stack(w, h, GRAY8) for _ in range(3)]  # :125-127
    slice_n = 1                                                    # :130
    inc = 1 if keep_source else 0                                  # :131
    n = rgb.size()                                                 # :132
    for i in range(1, n + 1):                                      # :133
        IJ.show_status(f"{i}/{n}")                                 # :134
        cp = rgb.get_processor(slice_n)                            # :138
        slice_n += inc                                             # :139
        r, g, b = color_processor.get_rgb(cp)                      # :140
        if not keep_source:                                        # :141
            rgb.delete_slice(1)                                    # :142
        channels[0].add_slice(r)                                   # :143
        channels[1].add_slice(g)                                   # :144
        channels[2].add_slice(b)                                   # :145
        IJ.show_progress(i / n)                                    # :146
    return channels                                                # :148


def get_channel(imp, c: int):
    """getChannel, ChannelSplitter.java:100-118 — one channel, as an `ImageStack`.

    Two guards and two loops, and the guards say different things: an RGB image is
    channels 1..3 by `splitRGB` (`:101-105`) and everything else is 1..`getNChannels()`
    walked by `getStackIndex` (`:107-116`). `IllegalArgumentException` is ij1's own for
    both, which is a `ValueError` here — the exception `ADR 0018` leaves alone, because it
    reports a caller's mistake rather than an absence.

    The t-then-z nesting (`:111-112`) is ij1's and it is **not** the stack's own order: a
    hyperstack is c-fastest then z then t, so this walk emits z-major within each frame,
    which is the order `new ImagePlus(...)` then reads as a plain z-stack.
    """
    if imp.bit_depth() == 24:                                      # :101
        if c < 1 or c > 3:                                         # :102-103
            raise ValueError("Channel must be 1,2 or 3")
        return split_rgb_stack(image_stack.stack_of(imp), True)[c - 1]   # :104-105
    if c < 1 or c > imp.n_channels:                                # :107-108
        raise ValueError(
            f"Channel less than 1 or greater than {imp.n_channels}")
    stack1 = image_stack.stack_of(imp)                             # :109
    stack2 = image_stack.Stack(imp.width, imp.height, None)        # :110
    for t in range(1, imp.n_frames + 1):                           # :111
        for z in range(1, imp.n_slices + 1):                       # :112
            n = imp.stack_index(c, z, t)                           # :113
            stack2.add_slice_processor(stack1.get_processor(n))    # :114
    return stack2                                                  # :117


def split(imp):
    """split, ChannelSplitter.java:61-96 — **one static, two arms, and only one is here.**

    The 24-bit arm (`:62-69`) is three `new ImagePlus` over `splitRGB(stack, true)`, titled
    `red`, `green` and `blue` — bare words, not the `title+" (red)"` the *row* writes, so
    the two doors into this class name their outputs differently and only the row's names
    carry the source's title.

    The hyperstack arm (`:70-95`) builds one `HyperStackReducer` over the source and calls
    `reduce` once per channel into an empty stack it has just sized. **It refused whole until
    [#374](https://github.com/aseeber/PyFiji/issues/374) and the refusal was wider than the
    absence**: only `:88-89` is missing, and `:88` is a *guard* — `imp.isComposite() &&
    getMode()==IJ.GRAYSCALE`. An ordinary multi-channel hyperstack is not composite, so ij1
    never reaches the call at all, and a raise at the top of the arm answered `NotTranscribed`
    for images whose split needs nothing PyFiji has not got. `SPLIT_GREYS_ABSENT` is still the
    sentence and it is now raised where ij1 makes the call.

    **What made it buildable was a cell, not a mechanism.** The note on `SPLIT_GREYS_ABSENT`
    says #317 left this arm alone because *"none of [the rows behind it] has a committed cell
    that reaches `split` at all, so there would be nothing to grade the build against"*.
    `docs/wayfinder/montage-reference.tsv`'s `hyper` group is that cell: `MontageMaker.
    makeHyperstackMontage:250` is `ChannelSplitter.split(imp)` and the montage of a `2 x 3 x 1`
    image is graded pixel for pixel against ij1's.

    `keepSource` is **true** at `:63`, so this door never empties the stack it was handed,
    where the row's own RGB arm does. One class, two callers, opposite answers about
    whether your image survives.
    """
    # Inside the call for the reason `image_processor.copy_bits` gives: `hyper_stack_reducer`
    # imports `image_plus`, which imports this module's `color_processor`, and Java's own
    # mutually-referencing classes are what force the shape.
    from pyfiji.ij1 import hyper_stack_reducer
    from pyfiji.ij1.composite_image import GRAYSCALE

    if imp.image_type == COLOR_RGB:                                # :62
        stacks = split_rgb_stack(image_stack.stack_of(imp), True)  # :63
        return [image_stack.image_of("red", stacks[0]),            # :65
                image_stack.image_of("green", stacks[1]),          # :66
                image_stack.image_of("blue", stacks[2])]           # :67-68
    width, height = imp.width, imp.height                          # :70-71
    channels = imp.n_channels                                    # :72
    slices, frames = imp.n_slices, imp.n_frames                # :73-74
    # `:75`'s `int bitDepth = imp.getBitDepth()` is assigned and never read — the stack takes
    # its depth from the pixel array `:81` pushes into slot 1. PyFiji's `image_stack.create`
    # wants that depth as an argument, so the dead local is the live one here.
    size = slices * frames                                         # :76
    images = []                                                    # :77
    reducer = hyper_stack_reducer.HyperStackReducer(imp)           # :78
    for c in range(1, channels + 1):                               # :79
        # `:80-83`, the null-slot stack and the two `setPixels` calls that put one real plane
        # into slot 1 and take it straight back out. `image_stack.create` is those four lines
        # under ADR 0007's dense volume, and `ImagePlus.create_hyper_stack` is where the cost
        # of the difference is written down — `reduce` copies where ij1 aliases.
        stack2 = image_stack.create(width, height, size, imp.bit_depth())
        imp2 = image_stack.image_of(f"C{c}-{imp.title}", stack2)    # :82
        imp.set_position(c, 1, 1)                                  # :84
        imp2.set_dimensions(1, slices, frames)                     # :85
        imp2.set_calibration(imp.calibration)                      # :86
        reducer.reduce(imp2)                                       # :87
        if imp.composite and imp.display_mode == GRAYSCALE:        # :88
            raise NotTranscribed(f"PyFiji has no {SPLIT_GREYS_ABSENT} yet")   # :89
        if imp2.n_dimensions() > 3:                                # :90-91
            imp2.open_as_hyperstack = True
        images.append(imp2)                                        # :92
    return images                                                  # :94-95


class ChannelSplitter:
    """ChannelSplitter, ChannelSplitter.java:11-151. A `PlugIn`: `run(arg)` and two
    statics.
    """

    def run(self, arg):
        """ChannelSplitter.run, ChannelSplitter.java:13-32 — the three-arm ladder.

        The composite arm's shape is worth reading even though `split` refuses under it:
        it records the z and t **before** splitting (`:16-17`), closes the source with
        `changes=false` and `setIgnoreFlush(true)` (`:19-21`), then shows each channel and
        restores that position on it (`:22-27`). So a composite's channels come up at the
        slice the composite was on, and the source is gone before the first of them
        appears.

        `setIgnoreFlush` (`:20`) is the one call of the three PyFiji has no field for: ij1
        uses it to stop `close()` releasing pixel arrays the new images are now sharing,
        and ADR 0007 gives every plane its own array off a numpy view, so there is no flush
        to suppress. Named here rather than in the list below because the arm it guards
        refuses above it.
        """
        imp = IJ.get_image()                                       # :14
        if imp.composite:                                          # :15
            return split(imp)                                      # :18
        if imp.image_type == COLOR_RGB:                            # :28
            return self.split_rgb(imp)                             # :29
        IJ.error("Split Channels", "Multichannel image required")  # :31
        return None

    def split_rgb(self, imp):
        """splitRGB, ChannelSplitter.java:34-58 — the row's own RGB arm, whole.

        `title+" (red)"`, `" (green)"`, `" (blue)"`, each carrying the source's
        calibration and each re-set to the slice the source was on. The source is unlocked,
        marked unchanged and closed first (`:41`) unless Alt was held.

        **Only the blue image gets the menu bar** (`:44`, `:50`, and no call at `:56`),
        which is ij1 saying *"this is the last one"* three lines apart rather than in a
        loop. PyFiji has no per-window menu bar to set, so all three are shown the same
        way and the module docstring records which arm that is.
        """
        keep_source = IJ.alt_key_down()                            # :35
        title = imp.title                                          # :36
        cal = imp.calibration                                      # :37
        pos = imp.current_slice                                    # :38
        channels = split_rgb_stack(image_stack.stack_of(imp), keep_source)   # :39
        if not keep_source:                                        # :40
            imp.unlock()                                           # :41
            imp.changes = False
            imp.close()
        out = []
        for name, stack in zip(("red", "green", "blue"), channels):   # :42-57
            imp2 = image_stack.image_of(f"{title} ({name})", stack)
            imp2.set_calibration(cal)
            imp2.show()
            imp2.set_slice(pos)
            out.append(imp2)
        return out


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers. `IJ_Props.txt` `color01="Split Channels"`, and the
#: label is also the third item of `Image > Color > Channels Tool...`'s *More »* popup
#: (`channels.MORE_ITEMS`) — a second door that opens no second row, because that popup is
#: inside a window `ij1/channels.py` refuses.
#:
#: **No `BUILT_LABELS`**, which `executer.is_built`'s `label not in rows` fallthrough makes
#: the right declaration for a one-label module: the click `command-effects.tsv:166`
#: recorded is the error at `:30-31` and it completes here, which is
#: `gel_analyzer.BUILT_LABELS`' rule for what makes a label built.
MENU_ROWS = {"Split Channels": ""}                    # IJ_Props.txt color01
MENU_COMMAND = ChannelSplitter
