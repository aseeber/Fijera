"""TRANSCRIPTION — ij/plugin/StackCombiner.java, `Image ▸ Stacks ▸ Tools  ▸ Combine...`.

`IJ_Props.txt:171` registers it as `tools_01="Combine...",ij.plugin.StackCombiner` with no
argument, so this is a `PlugIn` and ADR 0008's command protocol fits: **no
`PlugInFilterRunner` is needed**. (The double space in the menu path is the install's, not a
typo — `command-inventory.tsv` measured it, and `Concatenate...` two rows down carries the
same one.)

Read `docs/wayfinder/stack-combiner-rows.md` before changing anything here. 68 calls of ij1
1.54p were measured before a line of this was written, and two more pairs were added after
the mutation pass asked for arms one pair could not reach
([#387](https://github.com/aseeber/PyFiji/issues/387)).

THE CLASS DOCUMENTS A BACKGROUND FILL THAT ONE MISMATCH NEVER GETS
==================================================================

`StackCombiner.java:14`, ij1's own class comment:

    Unused areas in the combined stack are filled with the background color.

There are **two** ways to leave an unused area and the fill is guarded on one of them. In
`combineHorizontally` the guard is `:86`:

    if (h1!=h2) { ip3.setColor(background); ip3.fill(); }

and in `combineVertically` it is `:121`'s `if (w1!=w2)` — each testing the dimension
*perpendicular* to the join, which is the one that makes a slice ragged. Neither tests
`d1!=d2`, and a depth mismatch leaves whole **slices** half unused: `:90`'s `if (i<=d1)` and
`:95`'s `if (i<=d2)` simply do not insert once a stack runs out, and what stays is
`ip.createProcessor(w3,h3)`'s zero-filled array.

Measured, one pair apart, at the far corner of the last slice with the background planted
white (`docs/wayfinder/stack-combiner-reference.tsv`):

    a8 / t8     5x4x3 and 5x2x3   heights differ   `3,9,3=255`   the fill fired
    a8 / one8   5x4x3 and 5x4x1   depths differ    `3,9,3=0`     it did not
    a16 / t16   heights differ                     `1,9,3=526`   the display **max**
    a16 / o16   depths differ                      `3,9,0=0`     zero, below the range

So the documented behaviour holds for a ragged slice and fails for a missing one, in both
methods, and the two cells that show it differ in nothing but which dimension was unequal.

**And on a bare JVM the whole thing is invisible — unless the palette is inverted.**
`Toolbar.backgroundColor` is `Prefs.getColor(Prefs.BCOLOR, Color.black)` (`Toolbar.java:103`)
and this machine's `IJ_Prefs.txt` saves `#000000` as well (`prefs.BCOLOR`'s note), so on a
grey ramp the fill writes index 0 into an array `createProcessor` has already zeroed. The
reference therefore sweeps every pair twice — the JVM's black and a planted white — because a
guard whose two arms agree on the default cannot be told from a guard that is not there.

The exception is `inv8/t8`, and it is the pair that makes the default *worth* looking at:
with a descending palette `getBestIndex(black)` is **255**, so the JVM's own background fills
the ragged column with the largest value an 8-bit plane can hold. Measured, the same corner
under the two backgrounds:

    inv8 / t8   background black   `1,9,3=255`
    inv8 / t8   background white   `1,9,3=0`

— exactly the reverse of every other pair in the table, and a click on this desktop takes the
first row.

WHAT THE FILL WRITES IS NOT THE COLOUR
======================================

`ip3.setColor(Color)` is `getBestIndex` on the processor's own palette and then a per-type
rescale (`image_processor.color_value`), so one colour is four different numbers here. White,
as the reference has it:

    8-bit, grey ramp        index 255                          `a8/t8`      `1,9,3=255`
    8-bit, inverting LUT    index **0**, per above             `inv8/t8`    `1,9,3=0`
    16- and 32-bit          `min + (max-min)*255/255`, the     `a16/t16`    `1,9,3=526`
                            **display maximum**                `f32/t32`    `1,9,3=8`
    RGB                     `color.getRGB()`, no index at all  `rgb/trgb`   `1,9,3=16777215`

and the 16-bit display maximum is `stack1`'s **slice 1** range, not the combined data's: the
result's range is captured by `ImageStack.addSlice`'s `if (nSlices==0)` off the first `ip3`
(`ImageStack.java:115-119`), which `ip.createProcessor` carried off `stack1.getProcessor(1)`
at `:80`. Measured: `a16/t16` comes back `dmin=50 dmax=526` — slice 1's extremes — while
slice 3 of the same result holds 1439. A stack whose later slices are brighter than its
first is combined into one whose display window clips them.

BOTH METHODS DESTROY BOTH ARGUMENTS, AND THE SELF-COMBINE GUARD IS ONE LINE
===========================================================================

`:93` and `:97` are `deleteSlice(1)` — the front of each source, once per output slice — so a
caller's stacks come back **empty**. That is #88's caution again and Concatenator's `concat`
does the same thing one submenu row away. Measured: `after1` and `after2` are `0` on every
one of the 60 rows that ran with two distinct stacks — 68 less the four that raised and the
four self-combines, whose `after2` is `same-object`.

`:92`'s `if (stack2!=stack1)` is the whole of the self-combine case, and it is **reference
identity**: handed one stack twice, the method deletes from it once per turn through the loop
rather than twice, so both halves of the output are the same slice and the source empties at
the same rate. The reference's `self:a8` rows drive exactly that, and `after2` there is
`same-object` rather than a count.

`:80` IS THE FIRST STATEMENT AND IT IS NOT GUARDED
==================================================

`ImageProcessor ip = stack1.getProcessor(1)` runs before the loop and before any test of
either size, though `:70` has just read `stack1.getSize()`. An empty first stack therefore
raises `java.lang.IllegalArgumentException: Argument out of range: 1` out of a public method,
with `stack2` untouched — the reference's four `mt8/a8` rows, `after2=3`. PyFiji's
`Stack.get_pixels` raises `IndexError` with ij1's own message text, so the shape of the
failure is the same and only the language's word for it differs.

WHAT `run` DOES THAT THE TWO METHODS DO NOT
===========================================

* **the bit-depth refusal** (`:24-27`) — so a click cannot reach the mixed-depth case the
  public door accepts. The reference's `a8/a16` pair is that door: an 8-bit result whose right
  half is a 16-bit stack squeezed through `TypeConverter`, which no click can produce.
* **`isHyperStack2` (`:37`) is assigned and never read.** `:56`'s test is `isHyperStack1`
  alone, so a plain first image beside a hyperstack loses the second one's shape and nothing
  warns.
* **the sources are closed before `createImagePlus` reads them** (`:50-54`), which is safe
  only because `close()` on a windowless image is a ROI save and a batch-mode removal
  (`ImagePlus.java:473-483`) — it does not clear the type, the calibration or the properties
  that `createImagePlus` then copies.
* **`setTitle` is the last statement but one** (`:65`), so the result carries
  `"Combined Stacks"` however it was built.
"""
from __future__ import annotations

from pyfiji.ij1 import (
    composite_image,
    duplicator,
    generic_dialog,
    image_processor,
    image_stack,
    lut,
    rgb_stack_converter,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.window_manager import WindowManager

#: `:19` — `static boolean vertical`, the one static the class has and the dialog's whole
#: memory between clicks. `showDialog:163` is its only writer, which is why a second
#: `Combine...` opens with the last run's answer already ticked. Measured `false` on an
#: unloaded JVM (`stack-combiner-env.tsv`'s `vertical.static`).
_vertical = False


def reset() -> None:
    """`_vertical` back to its field initialiser — for a test that has ticked the box.

    Not an ij1 method. ij1's static lives for the life of the JVM and a test process outlives
    a click, so something has to be able to put it back; `projector.reset` is the same
    arrangement for the same reason.
    """
    global _vertical
    _vertical = False


class StackCombiner:
    """`ij.plugin.StackCombiner`, the `PlugIn` behind `Image ▸ Stacks ▸ Tools  ▸ Combine...`.

    Three instance fields (`:17-19`), and the third is the static above:

        imp1, imp2      what `showDialog` selected, and what `run` then closes
        vertical        `static`, so it is module state here rather than an attribute
    """

    def __init__(self):
        self.imp1 = None                                 # :17
        self.imp2 = None                                 # :18

    # -- the menu row --------------------------------------------------------
    def run(self, arg: str) -> None:
        """run(String), StackCombiner.java:21-67 — the click.

        The argument is never read: `IJ_Props.txt` registers the row at a bare class name and
        `:21`'s `arg` has no statement below it. Transcribed as a parameter rather than
        dropped, because ADR 0008's protocol is `run(String)` and a row whose signature
        differed would be a different kind of thing.

        The order of the first four statements is what a reading gets wrong. `showDialog`
        runs **first** (`:22`), so both images are already chosen before the bit depths are
        compared and the dialog is not re-offered when they disagree — `error()` is a message
        and a return, and the click is over.
        """
        if not self.show_dialog():                       # :22-23
            return
        if self.imp1.bit_depth() != self.imp2.bit_depth():            # :24-27
            self.error()
            return
        # `:28-29` — `setDisplayMode(IJ.COLOR)` is `if (this instanceof CompositeImage)`
        # and nothing else (`ImagePlus.java:348-353`), so it is a no-op on every image but a
        # composite. The `updateAndDraw()` beside it is a repaint with no window to repaint.
        _set_display_mode(self.imp1, composite_image.COLOR)           # :28
        _set_display_mode(self.imp2, composite_image.COLOR)           # :29
        if lut.luts_differ(self.imp1, self.imp2):        # :30-33
            rgb_stack_converter.convert_to_rgb(self.imp1)             # :31
            rgb_stack_converter.convert_to_rgb(self.imp2)             # :32
        dim1 = self.imp1.dimensions                      # :34
        dim2 = self.imp2.dimensions                      # :35
        is_hyper_stack1 = self.imp1.is_hyperstack() or self.imp1.composite         # :36
        # `:37`'s `isHyperStack2` is **assigned and never read** — `:56` tests the first
        # image alone. Transcribed as ij1 wrote it, with the name kept so a reader looking
        # for the missing test finds the line rather than an absence.
        _is_hyper_stack2 = self.imp2.is_hyperstack() or self.imp2.composite        # :37
        if self.imp1.is_hyperstack() or self.imp2.is_hyperstack():    # :38
            if (dim1[2] != dim2[2] or dim1[3] != dim2[3]              # :39-42
                    or dim1[4] != dim2[4]):
                IJ.error("StackCombiner",
                         "Hyperstacks must have identical CZT dimensions")
                return
        luts = None                                      # :44
        if self.imp1.composite:                          # :45-46
            # `CompositeImage.getLuts` clones each channel's LUT (`:575-587`), so what is
            # held here survives the `close()` at `:51`.
            luts = [table.copy() for table in self.imp1.luts]
        stack1 = image_stack.stack_of(self.imp1)         # :47
        stack2 = image_stack.stack_of(self.imp2)         # :48
        stack3 = (self.combine_vertically(stack1, stack2) if _vertical
                  else self.combine_horizontally(stack1, stack2))     # :49
        self.imp1.changes = False                        # :50
        self.imp1.close()                                # :51
        self.imp2.changes = False                        # :52
        self.imp2.close()                                # :53
        # `:54-55` and `:65` — `createImagePlus()`, `setStack(stack3)` and the title, which
        # `duplicator.create_image_plus` is the one transcription of. ij1 sets the title last;
        # nothing between reads it.
        imp3 = duplicator.create_image_plus(self.imp1, "Combined Stacks", stack3)
        if is_hyper_stack1:                              # :56-57
            imp3.set_dimensions(dim1[2], dim1[3], dim1[4])
        if self.imp1.composite:                          # :58-64
            # `new CompositeImage(imp3, imp1.getCompositeMode())` — and `getCompositeMode`
            # is `((CompositeImage)this).getMode()` for a composite and **-1** otherwise
            # (`ImagePlus.java:3113-3118`), which this arm cannot reach.
            imp3 = composite_image.wrap(imp3, self.imp1.display_mode)  # :59
            imp3.set_dimensions(dim1[2], dim1[3], dim1[4])             # :60
            if luts is not None:                         # :61-62
                composite_image.set_luts(imp3, luts)
            composite_image.reset_display_ranges(imp3)   # :63
        imp3.show()                                      # :66

    # -- the two public doors ------------------------------------------------
    def combine_horizontally(self, stack1: image_stack.Stack,
                             stack2: image_stack.Stack) -> image_stack.Stack:
        """combineHorizontally, StackCombiner.java:69-102 — side by side, and destructive.

            int d3 = Math.max(d1, d2);
            int w3 = w1 + w2;
            int h3 = Math.max(h1, h2);
            ImageStack stack3 = new ImageStack(w3, h3, stack1.getColorModel());
            ImageProcessor ip = stack1.getProcessor(1);
            Color background = Toolbar.getBackgroundColor();
            for (int i=1; i<=d3; i++) {
                ip3 = ip.createProcessor(w3, h3);
                if (h1!=h2) { ip3.setColor(background); ip3.fill(); }
                if (i<=d1) { ip3.insert(stack1.getProcessor(1),0,0);
                             if (stack2!=stack1) stack1.deleteSlice(1); }
                if (i<=d2) { ip3.insert(stack2.getProcessor(1),w1,0);
                             stack2.deleteSlice(1); }
                stack3.addSlice(null, ip3);
            }

        Five things the reference settles, and the first is the module docstring's finding:

        * **`:86`'s guard is `h1!=h2` and there is no `d1!=d2` beside it**, so the half of a
          slice whose stack ran out keeps `createProcessor`'s zeros while a ragged slice gets
          the background.
        * **`ip` is read once, before the loop** (`:80`), and it is the only thing that
          decides the output's type, palette and display range — `createProcessor` carries
          all three (`ByteProcessor.java:136-143` and its three siblings). So `stack2`
          contributes pixels and nothing else, and a 16-bit `stack2` beside an 8-bit
          `stack1` is converted by `insert` rather than refused.
        * **`stack1.getProcessor(1)` inside the loop** (`:91`), not `getProcessor(i)`: the
          delete on the next line is what advances it, which is `Concatenator.concat`'s
          bookkeeping and `RGBStackMerge.mergeStacks`' before it.
        * **`stack2!=stack1` is reference identity** (`:92`) and is the self-combine case.
        * **the label is `null`** (`:99`), always, whatever the sources carried. Measured:
          `labels` is `null|null|null` on every row.

        `new ImageStack(w3, h3, stack1.getColorModel())`'s third argument is **dead** for the
        same reason it is dead in `Concatenator.createHypervol`: `addSlice(String,
        ImageProcessor)`'s `if (nSlices==0) cm = ip.getColorModel()` (`ImageStack.java:116`)
        overwrites it on the first slice, and here the two are the same palette anyway
        because `ip3` came from `stack1`'s own processor.

        **The mutation pass proved it rather than arguing it**: dropping `palette=` from both
        `Stack(...)` calls leaves all 844 reference cells agreeing, including every `cm` cell
        and the `inv8` rows that carry a real palette. Passed through as ij1 passes it, with
        the reach named rather than asserted — `CONTEXT.md`'s thirty-ninth caution, and
        `Concatenator.concatenate_hyperstacks`' `keep` test is the other instance of it.

        Returns a `Stack` and mutates both arguments, which is ij1's contract exactly.
        """
        d1 = stack1.size()                               # :70
        d2 = stack2.size()                               # :71
        d3 = max(d1, d2)                                 # :72
        w1 = stack1.width                                # :73
        h1 = stack1.height                               # :74
        w2 = stack2.width                                # :75
        h2 = stack2.height                               # :76
        w3 = w1 + w2                                     # :77
        h3 = max(h1, h2)                                 # :78
        stack3 = image_stack.Stack(w3, h3, None, palette=stack1.palette)     # :79
        ip = stack1.get_processor(1)                     # :80
        background = _background_color()                 # :82
        for i in range(1, d3 + 1):                       # :83
            IJ.show_progress(i / d3)                     # :84
            ip3 = ip.create_processor(w3, h3)            # :85
            if h1 != h2:                                 # :86
                ip3 = _fill(ip3, background)             # :87-88
            if i <= d1:                                  # :90
                ip3 = image_processor.insert(ip3, stack1.get_processor(1), 0, 0)   # :91
                if stack2 is not stack1:                 # :92-93
                    stack1.delete_slice(1)
            if i <= d2:                                  # :95
                ip3 = image_processor.insert(ip3, stack2.get_processor(1), w1, 0)  # :96
                stack2.delete_slice(1)                   # :97
            stack3.add_slice_processor(ip3, None)        # :99
        return stack3                                    # :101

    def combine_vertically(self, stack1: image_stack.Stack,
                           stack2: image_stack.Stack) -> image_stack.Stack:
        """combineVertically, StackCombiner.java:104-137 — the same method turned ninety
        degrees, and ij1 keeps it as a second copy.

        Four lines differ from `combineHorizontally` and they are exactly the four the
        rotation asks for:

            :112-113   `w3 = Math.max(w1, w2)` and `h3 = h1 + h2`
            :121       the guard is `w1!=w2`
            :131       `stack2` goes in at `(0, h1)`

        Everything else — the captured `ip`, the two deletes, the identity test, the null
        label — is the same text twice. Kept as two methods rather than one with an axis
        argument, because ij1 has two and because `:116`'s `ip1, ip2` are declared and unused
        in **both** copies (`:81` and `:116`), which is the kind of thing a shared helper
        would quietly tidy away.

        The `d1!=d2` case is unguarded here as well, and it is the *bottom* half of the
        output that keeps the zeros when `stack2` runs out first.
        """
        d1 = stack1.size()                               # :105
        d2 = stack2.size()                               # :106
        d3 = max(d1, d2)                                 # :107
        w1 = stack1.width                                # :108
        h1 = stack1.height                               # :109
        w2 = stack2.width                                # :110
        h2 = stack2.height                               # :111
        w3 = max(w1, w2)                                 # :112
        h3 = h1 + h2                                     # :113
        stack3 = image_stack.Stack(w3, h3, None, palette=stack1.palette)     # :114
        ip = stack1.get_processor(1)                     # :115
        background = _background_color()                 # :117
        for i in range(1, d3 + 1):                       # :118
            IJ.show_progress(i / d3)                     # :119
            ip3 = ip.create_processor(w3, h3)            # :120
            if w1 != w2:                                 # :121
                ip3 = _fill(ip3, background)             # :122-123
            if i <= d1:                                  # :125
                ip3 = image_processor.insert(ip3, stack1.get_processor(1), 0, 0)   # :126
                if stack2 is not stack1:                 # :127-128
                    stack1.delete_slice(1)
            if i <= d2:                                  # :130
                ip3 = image_processor.insert(ip3, stack2.get_processor(1), 0, h1)  # :131
                stack2.delete_slice(1)                   # :132
            stack3.add_slice_processor(ip3, None)        # :134
        return stack3                                    # :136

    # -- the dialog ----------------------------------------------------------
    def show_dialog(self) -> bool:
        """showDialog, StackCombiner.java:139-165 — two Choices, one Checkbox, no listener.

            int[] wList = WindowManager.getIDList();
            if (wList==null || wList.length<2) { error(); return false; }
            String[] titles = new String[wList.length];
            for (int i=0; i<wList.length; i++) {
                ImagePlus imp = WindowManager.getImage(wList[i]);
                titles[i] = imp!=null?imp.getTitle():"";
            }
            GenericDialog gd = new GenericDialog("Combiner");
            gd.addChoice("Stack1:", titles, titles[0]);
            gd.addChoice("Stack2:", titles, titles[1]);
            gd.addCheckbox("Combine vertically", false);
            ...
            imp1 = WindowManager.getImage(wList[index1]);
            imp2 = WindowManager.getImage(wList[index2]);
            vertical = gd.getNextBoolean();

        Four things worth keeping straight:

        * **the dialog's title is `Combiner`** and the error's is `StackCombiner` — two names
          for one class, one line apart.
        * **the checkbox opens on a literal `false`** (`:153`) where the static it writes
          (`:163`) remembers the last answer. So `Combine vertically` is *not* sticky in the
          dialog even though the class remembers it: tick it, run it again, and the box is
          clear while `vertical` is still true — and `run:49` reads the static, not the box,
          only after `showDialog` has overwritten it. The state is therefore reachable only
          by a caller that sets the static without opening the dialog.
        * **`int[] index = new int[3]` at `:158` is dead**, three lines above two locals
          called `index1` and `index2` that are not it.
        * **the two Choices may select the same image**, and nothing here or in `run` checks:
          `Concatenator.showDialog` has exactly that guard at `:412-415` and this one does
          not, so `Stack1 == Stack2` reaches `combineHorizontally` with one object twice —
          which is the `stack2!=stack1` arm, and the reason it exists.

        **`wList==null` cannot happen here**: ij1's `getIDList` returns null for no windows
        and PyFiji's `WindowManager.images` is an empty list, so the two-window test carries
        both arms. `gd.addHelp` (`:154`) is a URL for a button PyFiji's dialog does not build.
        """
        w_list = WindowManager.images                    # :140
        if len(w_list) < 2:                              # :141-144
            self.error()
            return False
        titles = [imp.title for imp in w_list]           # :145-149
        gd = generic_dialog.GenericDialog("Combiner")    # :150
        gd.add_choice("Stack1:", titles, titles[0])      # :151
        gd.add_choice("Stack2:", titles, titles[1])      # :152
        gd.add_checkbox("Combine vertically", False)     # :153
        gd.show_dialog()                                 # :155
        if gd.was_canceled:                              # :156-157
            return False
        index1 = gd.get_next_choice_index()              # :159
        index2 = gd.get_next_choice_index()              # :160
        self.imp1 = w_list[index1]                       # :161
        self.imp2 = w_list[index2]                       # :162
        global _vertical
        _vertical = gd.get_next_boolean()                # :163
        return True                                      # :164

    def error(self) -> None:
        """error(), StackCombiner.java:168-171 — one message, two callers, two meanings.

            IJ.error("StackCombiner", "This command requires two stacks\\n"
                +"that are the same data type.");

        `showDialog:142` raises it for **fewer than two open windows** and `run:25` for **two
        images of different bit depths**, and the sentence covers neither exactly: neither
        caller checks that either image is a stack, and `run`'s test is `getBitDepth()`
        rather than `getType()`, so an 8-bit image and an 8-bit indexed one pass it.
        """
        IJ.error("StackCombiner", "This command requires two stacks\n"
                 "that are the same data type.")


def _set_display_mode(imp, mode: int) -> None:
    """`ImagePlus.setDisplayMode(int)`, ImagePlus.java:348-353 — **a composite-only door**.

        if (this instanceof CompositeImage) {
            ((CompositeImage)this).setMode(mode);
            updateAndDraw();
        }

    A module function rather than a method on `ImagePlus`, because the two lines it holds are
    the `instanceof` and a repaint: `composite_image.set_mode` is the transcription of what it
    delegates to, and PyFiji's composite is an `ImagePlus` with `composite` set rather than a
    subclass — so the guard has to be written somewhere and this is its only caller in the
    tree.

    `updateAndDraw()` is a canvas repaint with no canvas here.
    """
    if imp.composite:                                    # :349
        composite_image.set_mode(imp, mode)              # :350


def _background_color():
    """`Toolbar.getBackgroundColor()` (`Toolbar.java:957-959`), imported **inside** the call.

    **A module-level `from pyfiji.ij1 import toolbar` would break preference ordering for the
    whole application.** `ij1/toolbar.py` reads `prefs.get(prefs.BCOLOR)` and four other keys
    at import time, and `Executer`'s walk imports every module that declares a row — so one
    name at the top of this file would serve those keys from their defaults before
    `prefs.load()` could run, and `prefs.PrefsLoadedTooLate` would fire in a test file that
    does not mention this module at all. Every other reader of `toolbar` in the tree defers
    the same way: `image_processor.global_background_value:2840`,
    `global_foreground_value:2994`, `rotator.py:417` and `drag_and_drop.py:251`.

    ij1's static initialiser has the same timing problem and ij1 lives with it, because
    `Prefs.load` runs before any class that reads one — which is the ordering PyFiji is
    reproducing rather than the import graph.
    """
    from pyfiji.ij1 import toolbar

    return toolbar.BACKGROUND_COLOR


def _fill(plane, color):
    """`ip3.setColor(background); ip3.fill();` — `:87-88` and `:122-123`, as two calls.

    ij1 keeps the resolved value on the processor as `fgColor` and `fill()` reads it later; a
    frozen `Plane` has no such field (ADR 0007), so `color_value` returns what `setColor`
    would have stored and `fill` takes it as an argument. That is
    `images_to_stack.py:462-464`'s idiom and `montage_maker.py:436`'s.

    The rectangle is the whole plane because `fill()` fills the **roi**
    (`ImageProcessor.java:1718-1720`) and `createProcessor` has just handed back a processor
    whose roi is its bounds.
    """
    value = image_processor.color_value(plane, color)              # `setColor(Color)`
    return image_processor.fill(plane, (0, 0, plane.width, plane.height), value)


#: `IJ_Props.txt:171`'s `tools_01`, and the **first row of `Image ▸ Stacks ▸ Tools `** — note
#: the double space, which is the install's own and which `command-inventory.tsv` measured.
#: Another `PlugIn` at a bare class name, so `run("")` is the live path and no
#: `PlugInFilterRunner` is owed.
#:
#: **Nothing here raises by name.** Every statement of `StackCombiner` has a transcription:
#: the two combine methods are measured against 60 ij1 calls, `showDialog` is PyFiji's
#: `GenericDialog` with the item-listener wiring ij1 does not have, and the one thing `run`
#: reaches that this tree refuses — `RGBStackConverter.convertToRGB` on an image that already
#: has a window — is `rgb_stack_converter`'s own `NotTranscribed` and is unreachable from a
#: headless click.
MENU_ROWS = {"Combine...": ""}                           # tools_01
MENU_COMMAND = StackCombiner
