"""TRANSCRIPTION — ij/plugin/StackEditor.java, its two stack-editing rows.

330 lines, **three** menu rows, and ij1's own class comment names all three: *"Implements
the AddSlice, DeleteSlice and 'Stack to Images' commands"* (`:11`).

    Image ▸ Stacks ▸ Add Slice         ij.plugin.StackEditor("add")       IJ_Props.txt:147
    Image ▸ Stacks ▸ Delete Slice      ij.plugin.StackEditor("delete")    IJ_Props.txt:148
    Image ▸ Stacks ▸ Stack to Images   ij.plugin.StackEditor("toimages")  IJ_Props.txt:154

for [#388](https://github.com/aseeber/PyFiji/issues/388). Two rows run; the third refuses by
naming a mechanism two other rows were already waiting on. No Fiji was launched to answer
them. Findings: `docs/wayfinder/stack-editor-rows.md`.

THE THREE ROWS SPLIT 2/1, AND NOT WHERE THE CLASS DOES
======================================================
`Add Slice` and `Delete Slice` are *stack* edits: they take `imp.getStack()`, move one
slice, and hand it back through `setStack`. `Stack to Images` is a **window-lifecycle**
command wearing the same class — it opens one window per slice and then closes the one it
started from (`:304-306`), and the close is the whole of what it cannot have here:

    ImageWindow win = imp.getWindow();
    if (win!=null)
        win.close();

`ij.gui.ImageWindow.close` is already the named mechanism for `File ▸ Close` and
`File ▸ Close All` (`ij1/commands.py`'s `NOT_TRANSCRIBED`,
[#305](https://github.com/aseeber/PyFiji/issues/305)), so this row joins a queue of two
rather than opening one. `MENU_GAPS` below is where it says so.

**The recorded cell is what makes the split a measurement rather than a preference.**
`docs/wayfinder/command-effects.tsv:183` is `nimg=2>18` on specimen A: two windows before,
eighteen after — seventeen opened and **one taken away**. Reproducing sixteen of those
seventeen keys while leaving `s.tif` on the screen would be a cell that matched on `titles`
and lied about the desktop, which is the thirty-fifth caution exactly: `command_survey`'s
window stand-in would never see the difference and a user would see nothing else.

WHAT THE TWO RUNNING ROWS NEEDED THAT PYFIJI DID NOT HAVE
=========================================================
Four things, and three of them are one line of ij1 each:

* **`ImageStack.addSlice(String, ImageProcessor, int)`** — the insert overload, whose `n`
  is a **zero-based** array index in a class where every other index is one-based
  (`image_stack.Stack.insert_slice_processor`). That off-by-one *is* the Alt-click
  behaviour: `:42` passes `n-1` under `IJ.altKeyDown()` and inserts in front of the current
  slice instead of after it.
* **`ImagePlus.verifyDimensions`** (`image_stack.verify_dimensions`). `setStack(null,
  stack)` sets no dimensions at all, so the only thing that makes a 17-slice image an
  18-slice image is ij1's repair firing on the next `getNSlices()`. `Add Slice`'s cell is
  `img.dims=1,17,1 > 1,18,1` and there is no `setDimensions` anywhere on the route.
* **`ImagePlus.setStack(ImageStack, int, int, int)`** (`image_stack.set_stack_dimensions`),
  which the two hyperstack arms need because the repair cannot tell which axis grew.
* **`IJ.selectWindow(int)`** (`ij.IJ.select_window`), for `:48` — and its poll loop is an
  `if` here, because `WindowManager.current_image` cannot change under the calling thread.

`ImageStack.getSliceLabel` WAS TRANSCRIBED AS A `throw` AND THE PINNED TREE RETURNS `null`
==========================================================================================
Found from `getShortSliceLabel`, which is unwritable without it: `:282-283` is
`String shortLabel = getSliceLabel(n); if (shortLabel==null) return null;` — one null test
standing for both *out of range* and *unlabelled*. `image_stack.Stack.get_slice_label`
raised instead, and `tests/test_concatenator.py` pinned the raise as *"`:254` guards where
`:264` throws"*. Three methods in that file really do throw `outOfRange` — `:148-149`,
`:164-165`, `:297-299` — and this is not one of them. Corrected here; the finding is that a
bounds check spelled four ways in one class will be read as spelled one way.

WHAT NEITHER RECORDED CELL REACHES, AND WHY IT IS BUILT ANYWAY
=============================================================
**The two hyperstack arms**, `:73-160` and `:162-234`. ADR 0014's specimens are a 64x64x17
8-bit stack and a 96x64x16 16-bit stack, so `imp.isHyperStack()` and `imp.isComposite()` are
false on both and every measured pass takes the plain arm — the `if` at `:31` and the one
at `:54` both answer false.

They are transcribed regardless, and `ij.plugin.Resizer`'s `zScale` is the precedent:
[#377](https://github.com/aseeber/PyFiji/issues/377) drafted a refusal for that arm naming
five absences and **every one of the five was already in the tree**. The same test applied
here finds `generic_dialog.GenericDialog` (`add_choice`, `add_checkbox`),
`ImagePlus.stack_index`, `ImagePlus.set_position`, `composite_image.get_channel_lut` /
`set_channel_lut` / `lut_from_color` and `macro.get_options` / `set_options` all present —
so a refusal would have been a sentence about the wrong tree. **And the arms are reachable
from a built row**: `File ▸ Open Samples ▸ Mitosis (5D stack)` is in
`executer.OPEN_SAMPLES_BUILT`, and a click on `Add Slice` over it lands at `:32`.

What grades them instead is a reading — `tests/test_stack_editor.py` §4 — with the index
arithmetic worked on paper the way #377 worked `DownsizeTable`'s weights. Two places a
careful reader would write something else:

1. **`Add ▸ channel`'s loop counts *down* by `channels` and its floor differs by one**
   (`:120-136`). `minIndex` is 1 for an append and **0** for a prepend, because a prepended
   channel has to land ahead of index 0 and `addSlice(…, 0)` is the only index that does.
2. **`Delete ▸ frame` and `Delete ▸ slice` both walk backwards and subtract `i` from one
   index** (`:197-210`), rather than recomputing `getStackIndex` per channel — so the
   deletions inside one volume run `index, index-1, … index-channels+1`, which is only
   correct because `getStackIndex` puts channels adjacent and contiguous.

NOT TRANSCRIBED
===============
Three things, and none of them is on either running row's route.

**It was four until [#337](https://github.com/aseeber/PyFiji/issues/337)**, which built
`ij.plugin.ImagesToStack` for its own row and left `convertImagesToStack` (`:236-238`) one
statement from transcribable — so it is transcribed, below. The bullet that stood here said
*"what is absent is a class, not an arm, and naming a mechanism for it would put something in
the queue with no row behind it"*; the first half was the reason and the second half is why it
never joined the queue, and both stopped being true on the same commit. `Commands.run`'s `ij`
argument is still the same shape and still takes that answer.

* **`convertStackToImages`** (`:240-310`) — `MENU_GAPS`, above.
* **`imp.repaintWindow()`** at `:154` and `:232`, and `imp.updateAndDraw()` at `:151`
  and `:229`. `repaint_window` is the seam and is called; `updateAndDraw` re-points ij1's
  cached processor at the current slice's pixel array before repainting, which ADR 0007
  makes a no-op because the image's planes **are** the stack. `resizer`'s docstring states
  the same pair for the same reason.
* **`Prefs.setIJMenuBar` and `ImagePlus.setIJMenuBar(boolean)`** (`:286`), which only
  `convertStackToImages` calls and whose whole reach is `ImagePlus.show`'s `IJ.wait(25)`
  (`ImagePlus.java:533-534`) and the AWT menu bar a window installs on macOS. ADR 0001 pins
  the platform to Windows and the row that would call it refuses above.
"""
from __future__ import annotations

from pyfiji.ij1 import (composite_image, generic_dialog, image_processor,
                        image_stack, macro)
from pyfiji.ij1.ij import IJ

#: `Add`'s choice list, `StackEditor.java:78` — **and the order is the dialog's order**,
#: which is not the order the default is picked in. `Delete`'s list is built from this one by
#: `delete_choices` below and is usually shorter.
CHOICES = ("channel", "slice", "frame")


def delete_choices(channels, slices, frames):
    """`Delete`'s choice list, StackEditor.java:169-174 — **the axes that are real**.

        ArrayList list = new ArrayList();
        if (channels>1) list.add("channel");
        if (slices>1) list.add("slice");
        if (frames>1) list.add("frame");
        String[] choices = new String[list.size()];

    So the two dialogs of this class do **not** offer the same thing: `Add` offers all three
    whatever the image is (`:80`), because a degenerate axis is exactly what a caller might
    want to grow, and `Delete` offers only what there is more than one of. A three-channel
    z-stack with one frame gets two entries, and `choices[0]` is then `channel` where a
    single-frame z-stack's is `slice`.

    A function because the list is a local in ij1 and its membership is otherwise observable
    only through a widget — and the widget arm of this dialog cannot lay out (#324's
    `GridBagLayout` column-growth pass), so `tests/test_stack_editor.py` would have had no
    door onto the rule at all.
    """
    return [name for name, n in zip(CHOICES, (channels, slices, frames)) if n > 1]


def default_choice(first, slices, frames):
    """The default the **two** dialogs pick, StackEditor.java:81-85 and :175-179.

        String choice = choices[0];
        if (frames>1 && slices==1) choice = "frame";
        else if (slices>1) choice = "slice";

    Written twice in ij1, once per dialog, identical but for where `choices[0]` comes from —
    which is `CHOICES[0]` for `Add` and `delete_choices(...)[0]` for `Delete`. One function
    here, with `first` as the difference.

    **The order of the two tests is what a 5-D image turns on.** It has `slices>1` *and*
    `frames>1`, and the first test fails on `slices==1`, so it lands on `slice`. Reversing
    them would default a 5-D image to `frame`, which is the same answer a t-series gets and
    is the reading a skim produces.
    """
    if frames > 1 and slices == 1:                          # :82-83 / :176-177
        return "frame"
    if slices > 1:                                          # :84-85 / :178-179
        return "slice"
    return first                                            # :81 / :175


class StackEditor:
    """TRANSCRIPTION — ij.plugin.StackEditor, less `convertStackToImages`.

    Four fields, all of them read off the image in `run` and none of them updated
    afterwards (`:13-14`) — so `n_slices` is the count *before* the edit and stays that way
    for the whole call. `deleteSlice` is where that matters: `:52` tests `nSlices<2` and
    `:54` tests `nSlices==imp.getNChannels()`, both against the pre-edit count.
    """

    def __init__(self):
        #: `:13`. `IJ.getImage()`'s answer, set by `run` and by nothing else.
        self.imp = None
        #: `:14`, all three read in `run` before any arm is taken.
        self.n_slices = 0
        self.width = 0
        self.height = 0

    def run(self, arg):
        """StackEditor.run, StackEditor.java:16-28 — an `equals` chain with **no else**.

            imp = IJ.getImage();
            nSlices = imp.getStackSize();
            width = imp.getWidth();
            height = imp.getHeight();
            if (arg.equals("add")) addSlice();
            else if (arg.equals("delete")) deleteSlice();
            else if (arg.equals("toimages")) convertStackToImages(imp);

        The four reads happen **before** the dispatch, so all three arguments pay for them
        and a fourth argument would fall through silently. `docs/wayfinder/the-macro-fork.md`
        would file `:22` as a plain *if on the argument* fork; there is no boolean local here
        the way `Resizer:26` has one.

        `imp is None` is `IJ.get_image`'s declared divergence — ij1 would have ended the JVM
        at `IJ.java:1811` and PyFiji returns, so every caller of `get_image` tests for it.
        """
        self.imp = IJ.get_image()                            # :17
        if self.imp is None:                                 # `get_image`'s divergence
            return
        self.n_slices = self.imp.stack_size()                # :18
        self.width = self.imp.width                          # :19
        self.height = self.imp.height                        # :20
        if arg == "add":                                     # :22
            self.add_slice()                                 # :23
        elif arg == "delete":                                # :24
            self.delete_slice()                              # :25
        elif arg == "toimages":                              # :26
            self.convert_stack_to_images(self.imp)           # :27

    # =======================================================================
    # Add Slice
    # =======================================================================

    def add_slice(self):
        """addSlice, StackEditor.java:30-49 — **one blank slice, after the current one**.

            if (imp.isHyperStack() || imp.isComposite()) {
                addHyperstackChannelSliceOrFrame(); return; }      // :31-34
            if (!imp.lock()) return;                               // :35
            int id = 0;
            ImageStack stack = imp.getStack();                     // :37
            if (stack.size()==1) id = imp.getID();                 // :38-39
            ImageProcessor ip = imp.getProcessor();                // :40
            int n = imp.getCurrentSlice();                         // :41
            if (IJ.altKeyDown()) n--;                              // :42
            stack.addSlice(null, ip.createProcessor(width, height), n);   // :43
            imp.setStack(null, stack);                             // :44
            imp.setSlice(n+1);                                     // :45
            imp.unlock();
            imp.changes = true;
            if (id!=0) IJ.selectWindow(id);                        // :48

        **The new slice is `ip.createProcessor(width, height)` and not a copy of anything**
        (`:43`) — zeros, in the front processor's own type, carrying its colour model and,
        for a byte image, its range only if one had been set explicitly. The measured effect
        is that `img.px` moves to a digest with a plane of zeros in it and `img.labels` gains
        a `null` entry; the recorded cell is `docs/wayfinder/command-effects.tsv:177` and it
        is six keys on each specimen.

        **`id` is non-zero only for a single-plane image** (`:38`), because `getStack()` on
        an image that has never held one builds a one-slice stack for it. So `:48` is the
        arm a stack never takes, and its own comment says what it is for: *"prevents macros
        from failing"* — the window a one-slice image becomes a stack in is **replaced** by a
        `StackWindow` at `ImagePlus.java:867-871`, and the id is how the row gets back to it.
        PyFiji has no window replacement (`ImagePlus.set_stack` names it absent), so what
        `select_window` does here is `win.to_front()`; see `IJ.select_window` for why the
        poll after it cannot spin.

        **The slice count is `stack.size()` and not `self.n_slices`** at `:38`, which is the
        one place in this class where the two could disagree — they cannot, because nothing
        between `:18` and here moves a slice, and ij1 reads them from different objects
        anyway.
        """
        imp = self.imp
        if imp.is_hyperstack() or imp.composite:             # :31
            self.add_hyperstack_channel_slice_or_frame()     # :32
            return                                           # :33
        if not imp.lock():                                   # :35
            return
        image_id = 0                                         # :36
        stack = image_stack.stack_of(imp)                    # :37
        if stack.size() == 1:                                # :38
            image_id = imp.id                                # :39
        ip = imp.processor()                                 # :40
        n = imp.current_slice                                # :41
        if IJ.alt_key_down():                                # :42
            n -= 1                                           # :43, insert in front
        stack.insert_slice_processor(                        # :43
            ip.create_processor(self.width, self.height), None, n)
        image_stack.set_stack(imp, stack)                    # :44
        imp.set_slice(n + 1)                                 # :45
        imp.unlock()                                         # :46
        imp.changes = True                                   # :47
        if image_id != 0:                                    # :48
            IJ.select_window(image_id)

    # =======================================================================
    # Delete Slice
    # =======================================================================

    def delete_slice(self):
        """deleteSlice, StackEditor.java:51-71 — **the current slice, and one prop**.

            if (nSlices<2) { IJ.error("\\"Delete Slice\\" requires a stack"); return; }
            if (imp.isHyperStack() || (imp.isComposite() && nSlices==imp.getNChannels())) {
                deleteHyperstackChannelSliceOrFrame(); return; }        // :54-57
            if (!imp.lock()) return;
            ImageStack stack = imp.getStack();
            int n = imp.getCurrentSlice();
            stack.deleteSlice(n);                                       // :61
            if (stack.size()==1) {                                      // :62
                String label = stack.getSliceLabel(1);
                if (label!=null) imp.setProp("Slice_Label", label);     // :64
            }
            imp.setStack(null, stack);                                  // :66
            if (n--<1) n = 1;                                           // :67
            imp.setSlice(n);
            imp.unlock();
            imp.changes = true;

        **The hyperstack test is not `addSlice`'s** (`:54`). Adding routes away for any
        composite; deleting routes away for a composite **only when the stack is all
        channels**, because `deleteHyperstackChannelSliceOrFrame`'s choice list is built from
        the axes that have more than one entry (`:170-172`) and a composite whose z or t axis
        is real is already a hyperstack by the first test. The asymmetry is ij1's.

        **`:62-65` is the one place a slice *label* becomes an image *property*.** A stack
        deleted down to one slice is about to stop being a stack, and `ImagePlus.getStack`'s
        `stack==null` arm reads `getProp("Slice_Label")` first (`ImagePlus.java:1776`) — so
        without this line the last surviving label would be invented away on the next
        `getStack()`. `ImagePlus.slice_label` is the door on that arm here.

        **`if (n--<1) n = 1;` is a post-decrement inside the test** (`:67`) and it is the
        statement to read twice. The comparison uses the **old** `n` and the assignment uses
        the new one, so for the only value that can fail the test — `n == 0`, which
        `getCurrentSlice()` cannot return — `n` would be set to 1; for every reachable value
        the test is false and `n` is left **one less** than the slice that was deleted. At
        slice 1 that is `setSlice(0)`, which `ImagePlus.setSlice`'s range guard makes a
        no-op, and that is why the recorded cell has **no `img.slice` term at all**
        (`docs/wayfinder/command-effects.tsv:178`): five keys, and the slice is not one of
        them.
        """
        imp = self.imp
        if self.n_slices < 2:                                # :52
            IJ.error('"Delete Slice" requires a stack')      # :53
            return                                           # :53
        if imp.is_hyperstack() or (imp.composite             # :54
                                   and self.n_slices == imp.n_channels):
            self.delete_hyperstack_channel_slice_or_frame()  # :55
            return                                           # :56
        if not imp.lock():                                   # :58
            return
        stack = image_stack.stack_of(imp)                    # :59
        n = imp.current_slice                                # :60
        stack.delete_slice(n)                                # :61
        if stack.size() == 1:                                # :62
            label = stack.get_slice_label(1)                 # :63
            if label is not None:                            # :64
                imp.set_prop("Slice_Label", label)           # :64
        image_stack.set_stack(imp, stack)                    # :66
        if n < 1:                                            # :67, the pre-decrement test
            n = 1
        else:
            n -= 1
        imp.set_slice(n)                                     # :68
        imp.unlock()                                         # :69
        imp.changes = True                                   # :70

    # =======================================================================
    # The two hyperstack arms — no cell reaches either. See the module docstring.
    # =======================================================================

    def add_hyperstack_channel_slice_or_frame(self):
        """StackEditor.java:73-160 — **a whole c/z/t plane's worth of blank slices**.

        The dialog is two widgets (`:86-88`): a `Choice` over `channel`/`slice`/`frame` and
        a `Prepend` checkbox. **The default is not the list's first entry** (`:81-85`):

            String choice = choices[0];                        // "channel"
            if (frames>1 && slices==1) choice = "frame";
            else if (slices>1) choice = "slice";

        so a t-series defaults to `frame`, anything with a real z axis to `slice`, and only a
        pure channel stack keeps `channel`. The order of the two tests matters: a 5-D image
        has `slices>1` **and** `frames>1`, and the first test fails on `slices==1`, so it
        lands on `slice`.

        Each of the three arms adds one blank plane per position on the *other* two axes, and
        the blank is `stack.getProcessor(1).duplicate()` filled with 0 (`:103-105`) — slice
        1's palette and range over zeros, which is **not** `addSlice`'s
        `createProcessor(w,h)`. Two methods in one class, two ways of making a blank slice.

        * **`frame`** (`:98-107`): `channels*slices` blanks at one index, appended after the
          current frame's last plane or at 0 for a prepend. The index does not move inside
          the loop, so each insert pushes the previous one along — the block ends up in
          order.
        * **`slice`** (`:108-119`): one blank per channel, per frame, walking the frames
          **backwards** (`:109`) so that an index computed for frame `t` is still valid when
          frame `t+1` has already grown.
        * **`channel`** (`:120-136`): one blank per (z, t), stepping `index` down by
          `channels` until it passes `minIndex`. `minIndex` is **0** for a prepend and 1
          otherwise (`:124-128`), and the difference is the only way a new channel can land
          ahead of channel 1 — `addSlice(…, 0)` is the sole index that writes `stack[0]`.

        **The LUT array grows by hand** (`:139-152`), and only for a composite. `luts2` is
        one longer than `luts`, `LUT.createLutFromColor(Color.white)` goes in at the new
        channel's index, and the old array fills around it — so a prepended channel
        (`c1 = 0`, `:128`) puts white at index 0 and pushes every existing LUT up one.
        `image_stack.set_stack_dimensions` has already re-derived the array at the new
        length, which is what makes `set_channel_lut` accept the extra index.

        **`:155-158`'s double `setPosition` is ij1's own** and is not a typo: after a prepend
        the image is moved to the *last* position and then to `1,1,1`, which is how ij1 forces
        the three sliders to re-read their ranges before landing at the origin.
        """
        imp = self.imp
        channels, slices, frames = imp.n_channels, imp.n_slices, imp.n_frames   # :74-76
        c1, z1, t1 = imp.position                            # :77-79
        choice = default_choice(CHOICES[0], slices, frames)  # :81-85
        gd = generic_dialog.GenericDialog("Add")             # :86
        gd.add_choice("Add", list(CHOICES), choice)          # :87
        gd.add_checkbox("Prepend", False)                    # :88
        gd.show_dialog()                                     # :89
        if gd.was_canceled:                                  # :90
            return                                           # :91
        choice = gd.get_next_choice()                        # :92
        prepend = gd.get_next_boolean()                      # :93
        if not imp.lock():                                   # :94
            return                                           # :95
        stack = image_stack.stack_of(imp)                    # :96
        luts = None                                          # :97
        if choice == "frame":                                # :98, add a time point
            index = imp.stack_index(channels, slices, t1)    # :99
            if prepend:                                      # :100
                index = 0                                    # :101
            for _ in range(channels * slices):               # :102
                stack.insert_slice_processor(_blank(stack), None, index)   # :103-105
            frames += 1                                      # :107
        elif choice == "slice":                              # :108, add a slice to all volumes
            for t in range(frames, 0, -1):                   # :109
                index = imp.stack_index(channels, z1, t)     # :110
                if prepend:                                  # :111
                    index = (t - 1) * channels * slices      # :112
                for _ in range(channels):                    # :113
                    stack.insert_slice_processor(_blank(stack), None, index)   # :114-116
            slices += 1                                      # :119
        elif choice == "channel":                            # :120, add a channel
            if imp.composite:                                # :121
                luts = list(imp.luts)                        # :122, `getLuts()`
            index = imp.stack_index(c1, slices, frames)      # :123
            min_index = 1                                    # :124
            if prepend:                                      # :125
                index = channels * slices * frames - channels    # :126
                min_index = 0                                # :127
                c1 = 0                                       # :128
            while index >= min_index:                        # :130
                stack.insert_slice_processor(_blank(stack), None, index)   # :131-133
                index -= channels                            # :134
            channels += 1                                    # :136
        image_stack.set_stack_dimensions(imp, stack, channels, slices, frames)   # :138
        if luts is not None:                                 # :139
            luts2 = [None] * (len(luts) + 1)                 # :140
            index = 0                                        # :141
            for i in range(len(luts2)):                      # :142
                if i == c1:                                  # :143
                    luts2[i] = composite_image.lut_from_color((255, 255, 255))   # :144
                else:                                        # :145
                    luts2[i] = luts[index]                   # :146
                    index += 1
            for c in range(1, channels + 1):                 # :149
                composite_image.set_channel_lut(imp, luts2[c - 1], c)    # :150
            imp.repaint_window()                             # :151, `updateAndDraw`
        imp.unlock()                                         # :153
        imp.repaint_window()                                 # :154
        if prepend:                                          # :155
            imp.set_position(channels, slices, frames)       # :156
            imp.set_position(1, 1, 1)                        # :157
        imp.changes = True                                   # :159

    def delete_hyperstack_channel_slice_or_frame(self):
        """StackEditor.java:162-234 — the inverse, and **it rewrites the macro options**.

            String options = Macro.getOptions();                        // :180
            if (IJ.isMacro() && options!=null && !options.contains("delete=")) {
                if (options.contains("delete")) Macro.setOptions("delete=frame");
                else Macro.setOptions("delete=slice");                  // :181-186
            }
            if (IJ.isMacro() && options==null
                && (imp.isComposite() && imp.getStackSize()==imp.getNChannels()))
                Macro.setOptions("delete=channel");                     // :187-188

        **A macro-compatibility shim, and it is the only one in this class.** A macro that
        says `run("Delete Slice", "delete")` — the bare word, no `=` — is given
        `delete=frame`, and one that passes any other option string with no `delete` key is
        given `delete=slice`; a composite driven with **no** options at all is given
        `delete=channel`. So the row's answer to an option-less macro depends on the image,
        which is what `:185-186` is: the arm that makes `run("Delete Slice")` delete a
        channel rather than a slice.

        The choice list is built from the axes that are real (`:169-174`), so it is **not**
        `CHOICES`: a 3-channel z-stack with one frame offers two entries, and the default is
        picked by `addHyperstackChannelSliceOrFrame`'s rule applied to the same three counts
        (`:175-179`). `choices[0]` can therefore be `slice` rather than `channel`.

        Each arm deletes `channels` planes per position, and all three subtract `i` from a
        single `getStackIndex` (`:199`, `:206`, `:214`) rather than recomputing it — correct
        only because `getStackIndex` lays channels out adjacent and contiguous
        (`ImagePlus.java:1916-1924`). The frame and slice arms walk **backwards** for the
        same reason the add arms do; the channel arm walks the flat stack down by `channels`
        from the last volume to the first.

        **`:221`'s commented-out `setDimensions` is ij1's own** and the line under it does
        the work — `setStack(stack, channels, slices, frames)`, which assigns the three
        counts and hands the stack over in one call.

        **The LUT array shrinks by sliding** (`:223-228`): `luts[i] = luts[i+1]` from `c1-1`
        up, then the first `channels` of the shortened array are written back. The tail entry
        is left in place and never read, which is ij1's; `set_luts` is not used because the
        loop stops at the new count.
        """
        imp = self.imp
        channels, slices, frames = imp.n_channels, imp.n_slices, imp.n_frames   # :163-165
        c1, z1, t1 = imp.position                            # :166-168
        available = delete_choices(channels, slices, frames)  # :169-174
        choice = default_choice(available[0], slices, frames)    # :175-179
        options = macro.get_options()                        # :180
        if IJ.is_macro() and options is not None and "delete=" not in options:   # :181
            if "delete" in options:                          # :182
                macro.set_options("delete=frame")            # :183
            else:
                macro.set_options("delete=slice")            # :185
        if (IJ.is_macro() and options is None                # :187
                and imp.composite and imp.stack_size() == imp.n_channels):
            macro.set_options("delete=channel")              # :188
        gd = generic_dialog.GenericDialog("Delete")          # :189
        gd.add_choice("Delete current", available, choice)   # :190
        gd.show_dialog()                                     # :191
        if gd.was_canceled:                                  # :192
            return
        choice = gd.get_next_choice()                        # :193
        if not imp.lock():                                   # :194
            return
        stack = image_stack.stack_of(imp)                    # :195
        luts = None                                          # :196
        if choice == "frame":                                # :197, delete a time point
            for z in range(slices, 0, -1):                   # :198
                index = imp.stack_index(channels, z, t1)     # :199
                for i in range(channels):                    # :200
                    stack.delete_slice(index - i)            # :201
            frames -= 1                                      # :203
        elif choice == "slice":                              # :204, delete z1 from all volumes
            for t in range(frames, 0, -1):                   # :205
                index = imp.stack_index(channels, z1, t)     # :206
                for i in range(channels):                    # :207
                    stack.delete_slice(index - i)            # :208
            slices -= 1                                      # :210
        elif choice == "channel":                            # :211, delete channel c1
            if imp.composite:                                # :212
                luts = list(imp.luts)                        # :213
            index = imp.stack_index(c1, slices, frames)      # :214
            while index > 0:                                 # :215
                stack.delete_slice(index)                    # :216
                index -= channels                            # :217
            channels -= 1                                    # :219
        image_stack.set_stack_dimensions(imp, stack, channels, slices, frames)   # :222
        if luts is not None:                                 # :223
            for i in range(c1 - 1, len(luts) - 1):           # :224
                luts[i] = luts[i + 1]                        # :225
            for c in range(1, channels + 1):                 # :227
                composite_image.set_channel_lut(imp, luts[c - 1], c)    # :228
            imp.repaint_window()                             # :229, `updateAndDraw`
        imp.unlock()                                         # :231
        imp.repaint_window()                                 # :232
        imp.changes = True                                   # :233

    # =======================================================================
    # Images to Stack
    # =======================================================================

    def convert_images_to_stack(self):
        """StackEditor.java:236-238 — one statement, and it was an absence until
        [#337](https://github.com/aseeber/PyFiji/issues/337).

            public void convertImagesToStack() {
                (new ImagesToStack()).run("");
            }

        **`run` never calls it** — `:22-27`'s ladder has `add`, `delete` and `toimages` and
        no fourth arm — so this is a public entry point of the class and not a row's route.
        `Image ▸ Stacks ▸ Images to Stack` is `ij.plugin.ImagesToStack` in its own right
        (`IJ_Props.txt:153`), which is why nothing here reaches it and why this module's
        header used to record the whole method as *"what is absent is a class"*. The class
        landed with #337; the statement is one line; so the absence is retired rather than
        re-argued.

        Imported inside the body, which is this package's convention for a module reaching
        sideways at call time rather than at import — `ij1/images_to_stack.py` imports
        `ij1/image_stack.py` and this module does too, and a top-level pair would make the
        two files' import order matter where nothing else does.
        """
        from pyfiji.ij1.images_to_stack import ImagesToStack

        ImagesToStack().run("")                              # :237

    # =======================================================================
    # Stack to Images
    # =======================================================================

    def convert_stack_to_images(self, imp):
        """StackEditor.java:240-310 — **NOT transcribed**, and the mechanism is the close.

        Seventeen `new ImagePlus(title, ip).show()` calls and then, at `:304-306`::

            ImageWindow win = imp.getWindow();
            if (win!=null)
                win.close();

        Everything above that line is buildable today — `getShortSliceLabel`, the
        `label.contains("/")` guard, `getTitle`'s four-digit counter,
        `ImagePlus.setCalibration` (`:282`), the per-slice `Info` property (`:283-285`), the
        overlay split by `roi.getPosition()` (`:287-298`) — and the recorded cell cannot be
        reproduced without the line
        itself: `docs/wayfinder/command-effects.tsv:183` is `nimg=2>18` and
        `titles=second|s.tif > second|A1|…|A17`, which is seventeen windows opened **and the
        source's window gone**. A version that stopped short would match sixteen keys and
        leave a window on the screen that `command_survey`'s stand-in cannot see.

        So it refuses, and it refuses by naming what `File ▸ Close` and `File ▸ Close All`
        already name: `ij.gui.ImageWindow.close`. `MENU_GAPS` below carries the sentence, and
        `executer.NeedsMechanism` is what a click reaches — so a reader is told about the
        mechanism rather than about this class, which they can see is here.

        **`imp.changes = false` at `:303` is one line above the close and is the reason the
        save prompt is not in the queue.** `ImageWindow.close`'s `YesNoCancelDialog`
        (`ImageWindow.java:438`) is reached only when `imp.changes` survives, and this row —
        like `File ▸ Close All` (`Commands.java:124-125`) — clears it first. So of the three
        rows waiting on that method, two need the teardown and never the dialog.

        This method exists rather than being absent because `run`'s `:26-27` calls it: an
        argument that reached no method at all would fall out of the chain silently, and
        `executer.is_built` would still answer `True` for the label. `BUILT_LABELS` names the
        two that run.
        """
        from pyfiji.ij1.shortfall import NotTranscribed

        # `executer.NeedsMechanism.run`'s own wording, so the class door and the row door are
        # one string apart rather than two sentences apart — `gel_analyzer._refuse`'s contract.
        raise NotTranscribed(f"PyFiji has no {MENU_GAPS['Stack to Images']} yet")


def _blank(stack):
    """`stack.getProcessor(1).duplicate(); ip.setColor(0); ip.fill();`, :103-105 and two more.

    Slice 1's processor, zeroed — so the blank keeps that slice's colour model and display
    range where `addSlice`'s `createProcessor(width, height)` applies the per-type rules of
    `ImageProcessor.createProcessor`. Two ways of making an empty slice in one class, and
    the difference is observable for a 16-bit or 32-bit stack, whose `createProcessor`
    carries `getMin()`/`getMax()` unconditionally while a duplicate carries whatever was
    already set.

    A module function rather than a method, because both hyperstack arms build it inline
    three times between them — `:103-105`, `:114-116` and `:131-133` — and ij1's own three
    copies are identical.

    **`duplicate()` is not spelled out because `fill` already is one.** `image_processor.fill`
    returns `plane.like(pixels.copy())` — a new plane over copied pixels with the metadata
    carried — which is exactly what `duplicate(); setColor(0); fill()` leaves behind. Writing
    the copy twice would leave one of them dead, and `Stack.get_processor` hands back a
    `Plane` over the slice's **own** array, so a fill that wrote in place would zero the
    stack instead of adding to it.
    """
    return image_processor.fill(stack.get_processor(1), None, 0.0)   # :103-105


#: The three rows, all of them props entries — `Image ▸ Stacks` is built from `IJ_Props.txt`
#: and none of the three is one of `Menus.java`'s imperative rows. Two here and one in
#: `MENU_GAPS`, because no module may declare a label in both (`executer._register_module`).
MENU_ROWS = {
    "Add Slice": "add",                                     # IJ_Props.txt:147
    "Delete Slice": "delete",                               # IJ_Props.txt:148
}
MENU_COMMAND = StackEditor

#: Both of `MENU_ROWS`' labels run. A label in `MENU_ROWS` and not here classifies as
#: `an unbuilt arm` and stays in the backlog (`command_survey.classify_row`).
BUILT_LABELS = tuple(MENU_ROWS)

#: `Stack to Images`, and it is the **third** row waiting on `ij.gui.ImageWindow.close` —
#: `ij1/commands.py`'s `close` and `close-all` are the other two, and all three were named
#: from different files without knowing about each other. See `convert_stack_to_images`.
MENU_GAPS = {
    "Stack to Images": (
        "ij.gui.ImageWindow.close, which takes an image window off the screen "
        "(ImageWindow.java:415-466). StackEditor.convertStackToImages opens one window per "
        "slice and then closes the source's at :304-306, and its recorded cell is "
        "nimg=2>18 — seventeen opened and one taken away — so a transcription that stopped "
        "at the last show() would leave a window on the screen and still match sixteen of "
        "the cell's seventeen keys. File > Close and File > Close All name the same method; "
        "this row clears imp.changes first (:303), so like Close All it needs the teardown "
        "and never the YesNoCancelDialog save prompt at ImageWindow.java:438"),
}
