"""TRANSCRIPTION — ij/plugin/StackEditor.java, its two stack-editing rows.

330 lines, **three** menu rows, and ij1's own class comment names all three: *"Implements
the AddSlice, DeleteSlice and 'Stack to Images' commands"* (`:11`).

    Image ▸ Stacks ▸ Add Slice         ij.plugin.StackEditor("add")       IJ_Props.txt:147
    Image ▸ Stacks ▸ Delete Slice      ij.plugin.StackEditor("delete")    IJ_Props.txt:148
    Image ▸ Stacks ▸ Stack to Images   ij.plugin.StackEditor("toimages")  IJ_Props.txt:154

for [#388](https://github.com/aseeber/PyFiji/issues/388). Two rows ran and the third refused
by naming a mechanism two other rows were already waiting on; that mechanism was built at
[#501](https://github.com/aseeber/PyFiji/issues/501) and **the third row still did not run**,
so the same ticket wrote the other seventy lines and all three run now. No Fiji was launched
to answer any of them. Findings: `docs/wayfinder/stack-editor-rows.md` and
`docs/wayfinder/image-window-close-rows.md`.

THE THREE ROWS SPLIT 2/1, AND NOT WHERE THE CLASS DOES
======================================================
`Add Slice` and `Delete Slice` are *stack* edits: they take `imp.getStack()`, move one
slice, and hand it back through `setStack`. `Stack to Images` is a **window-lifecycle**
command wearing the same class — it opens one window per slice and then closes the one it
started from (`:304-306`), and the close is the whole of what it cannot have here:

    ImageWindow win = imp.getWindow();
    if (win!=null)
        win.close();

~~*"the close is the whole of what it cannot have here"*~~ — it was one of two things, and
[#501](https://github.com/aseeber/PyFiji/issues/501) is where the other became visible by
building the first. `ij.gui.ImageWindow.close` was the named mechanism for `File ▸ Close` and
`File ▸ Close All` (`ij1/commands.py`'s `NOT_TRANSCRIBED`,
[#305](https://github.com/aseeber/PyFiji/issues/305)) and this row joined that queue rather
than opening one; when the method landed those two rows ran and this one did not, because the
seventy-one lines above the close were never written either. #501 wrote them —
`convert_stack_to_images` is where the reading of *what a gap sentence does not say* lives.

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

from pyfiji.ij1 import (
    composite_image,
    generic_dialog,
    image_plus,
    image_processor,
    image_stack,
    macro,
)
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
    return [name for name, n in zip(CHOICES, (channels, slices, frames), strict=False) if n > 1]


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
        """convertStackToImages, StackEditor.java:240-310 — one window per slice, then the
        source's taken away. Built at
        [#501](https://github.com/aseeber/PyFiji/issues/501).

        **The sentence this row carried from #388 to #501 named `ij.gui.ImageWindow.close`
        and it was true.** The recorded cell cannot be reproduced without that line —
        `docs/wayfinder/command-effects.tsv:183` is `nimg=2>18` and
        `titles=second|s.tif > second|A1|…|A17`, seventeen windows opened **and the source's
        window gone** — so a version stopping short would match sixteen keys and leave a
        window on the screen. What the sentence did not say is that the other seventy lines
        were not written either: they were *buildable*, which is a different claim, and
        reading a gap sentence for what it does not mention is how a row that shared a
        mechanism with two others came out of the ticket that built it still refusing. So it
        was built the rest of the way in the same commit, and the mechanism this row's
        sentence named is its second-to-last statement.

        THE TITLE IS THIS CLASS'S OWN RULE AND NOT `ImagePlus`'
        ======================================================
        `getTitle(imp, n)` and `getShortTitle(imp)` (`:312-328`) are `_title` and
        `_short_title` below, and they are **not** `ImagePlus.getShortTitle`
        (`ImagePlus.java:1176-1189`), which a reader reaching for a short title would find
        first. That one truncates at a space **or** strips every space depending on where the
        last dot falls; this one truncates at the first space and *then* drops the extension.
        `blobs 2.tif` is `blobs2` under ij1's `ImagePlus` rule and `blobs` under this one, and
        the reference's own specimens never tell them apart — every slice carries a label, so
        `:272` takes the other branch and the counter is never reached at all.

        THE ORDERING AT THE BOTTOM IS LOAD-BEARING AND #501 IS WHAT MADE IT SO
        =====================================================================
        `:309`'s `imp.unlock()` is **below** the close, and a port that unlocked first would
        empty every window it had just opened. `ImageWindow.close` ends in `imp.flush()`
        (`ImageWindow.java:462-463`) and `ImagePlus.flush` returns on its first line when the
        image is **locked** (`ImagePlus.java:2488`) — so the lock taken at `:250` is the guard
        on the flush, exactly as `ImagePlus.hide`'s `lockSilently` is one class over. In ij1
        the flush nulls the stack's slice slots the new images were handed; ADR 0007 gives
        each of them its own array, so here the consequence is smaller and the statement order
        is ij1's regardless.

        **And the source is therefore never flushed at all**, which is the part of that
        ordering nobody had written down: the lock is not released until after the only
        statement that would have flushed it has run, so `convertStackToImages` ends with an
        `ImagePlus` that is off `WindowManager`'s list, holding a *closed* window, and still
        carrying its overlay, its ROI and its pixels. `File ▸ Close` is the contrast — an
        unlocked image reaching the same statement is emptied by it — so one method's lock
        span is the whole difference between two rows that call the same close.

        `Interpreter.removeBatchModeImage` (`:308`) has no counterpart — `ij1/macro.py` is
        deliberately only the options protocol — and `image_plus.close`'s `else` arm already
        improvises `WindowManager.remove_image` for it, so this arm does the same. It matters
        more than it looks: `ImagePlus.show`'s batch arm returns without setting `win`
        (`:496-502`), so under batch mode `:307-308` is the **only** live arm here and the
        close is not on the path at all.

        `imp2.setIJMenuBar(i==size)` (`:286`) is the absence the module docstring declares:
        there is no per-window menu bar here, and ij1's call is the *"only the last one gets
        it"* optimisation that makes seventeen `show()`s cost one menu rebuild.

        `lastImageID` (`:267`, `:299-300`) is a **dead store in ij1** — assigned inside this
        method and never read in it or anywhere else — and it is transcribed as a comment
        rather than as a variable, because a local nothing reads is a local a reader has to
        disprove.

        The overlay split at `:287-298` **mutates the source's ROIs before cloning them**
        (`roi.setPosition(0)` at `:292` is on the original, `:293` clones after), so the
        source overlay is left with its positions zeroed. Unobservable, because the source is
        closed nine lines later — and transcribed in ij1's order anyway, since the clone is
        what the new image gets and the order is what decides whether it carries a position.
        """
        from pyfiji.ij1.hyper_stack_converter import is_composite
        from pyfiji.ij1.window_manager import WindowManager

        if self.n_slices < 2:                                # :241
            IJ.wait(500)                                     # :242
            imp = IJ.get_image()                             # :243
            if imp is None:                                  # `IJ.get_image`'s divergence
                return
            self.n_slices = imp.stack_size()                 # :244
        if self.n_slices < 2:                                # :246
            IJ.error(f'"Convert Stack to Images" requires a stack\n{imp!r}')   # :247
            return                                           # :248
        if not imp.lock():                                   # :250
            return                                           # :251
        stack = image_stack.stack_of(imp)                    # :252
        size = stack.size()                                  # :253
        if size > 30 and not IJ.is_macro():                  # :254
            ok = IJ.show_message_with_cancel(                # :255-257
                "Convert to Images?",
                "Are you sure you want to convert this\nstack to "
                f"{size} separate windows?")
            if not ok:                                       # :258
                imp.unlock()                                 # :259
                return                                       # :260
        cal = imp.calibration                                # :263
        # `:264`'s `imp.isComposite()?(CompositeImage)imp:null` — ADR 0007 has no separate
        # `CompositeImage` object, so the cast is the same image and the flag is the test.
        # `hyper_stack_converter.is_composite` is that method's four conjuncts.
        cimg = imp if is_composite(imp) else None            # :264
        if imp.n_channels != imp.stack_size():               # :265
            cimg = None
        overlay = imp.overlay                                # :266
        # `:267` and `:299-300` — `lastImageID`, ij1's dead store. See the docstring.
        for i in range(1, size + 1):                         # :268
            label = stack.get_short_slice_label(i)           # :269
            if label is not None and ("/" in label or "\\" in label or ":" in label):
                label = None                                 # :270-271
            title = label if label else _title(imp, i)       # :272
            ip = stack.get_processor(i)                      # :273
            if cimg is not None:                             # :274
                lut = composite_image.get_channel_lut(cimg, i)             # :275
                if lut is not None:                          # :276
                    # `:277`'s `ip.setColorModel(lut)` is the processor's own field and not
                    # `image_processor.set_color_model`, which takes an `ImagePlus` because
                    # ADR 0007 gave the palette two stores — there is no image here yet.
                    ip = ip.like(ip.pixels, palette=lut.palette)           # :277
                    ip = image_processor.set_min_and_max(ip, lut.min, lut.max)   # :278
            imp2 = _new_image(title, ip)                     # :281
            imp2.set_calibration(cal)                        # :282
            info = stack.get_slice_label(i)                  # :283
            if info is not None and info != label:           # :284
                imp2.set_property("Info", info)              # :285
            # `:286` — imp2.setIJMenuBar(i==size). See the docstring.
            if overlay is not None:                          # :287
                overlay2 = []                                # :288
                for roi in overlay:                          # :289-290
                    if roi.position == i:                    # :291
                        roi.set_position(0)                  # :292
                        overlay2.append(roi.clone())         # :293
                if overlay2:                                 # :296
                    imp2.set_overlay(overlay2)               # :297
            imp2.show()                                      # :301
        imp.changes = False                                  # :303
        win = imp.get_window()                               # :304
        if win is not None:                                  # :305
            win.close()                                      # :306
        elif macro.is_batch_mode():                          # :307
            WindowManager.remove_image(imp)                  # :308, see the docstring
        imp.unlock()                                         # :309


def _title(imp, n):
    """`StackEditor.getTitle(ImagePlus,int)`, StackEditor.java:312-315.

        String digits = "00000000"+n;
        return getShortTitle(imp)+"-"+digits.substring(digits.length()-4,digits.length());

    A **four-digit** counter built by padding and slicing rather than by formatting, and the
    difference shows past 9999: `"00000000"+10000` sliced to its last four characters is
    `0000`, so the ten-thousandth slice of a stack is named `x-0000` and collides with
    nothing that exists. Transcribed as the slice rather than as `f"{n:04d}"`, which would
    give `10000` and silently diverge — ij1's wrap is the behaviour, not the intent.
    """
    digits = "00000000" + str(n)                             # :313
    return f"{_short_title(imp)}-{digits[len(digits) - 4:]}"  # :314


def _short_title(imp):
    """`StackEditor.getShortTitle(ImagePlus)`, StackEditor.java:319-328 — ij1's own *"Returns
    a shortened version of image name that does not include spaces or a file name
    extension."*

    **Not `ImagePlus.getShortTitle` and the pair is worth telling apart**, because a reader
    looking for a short title finds that one first and it answers differently:

        ImagePlus.getShortTitle (:1176-1189)      StackEditor.getShortTitle (:319-328)
          dot after index 0? drop from the dot      cut at the FIRST space, if any
          else strip EVERY space                    then drop from the LAST dot, if past 0

    `blobs 2.tif` is `blobs2` under the first and `blobs` under the second. Nothing in the
    effect reference distinguishes them: every slice of both specimens carries a label, so
    `:272` never reaches the counter this feeds.

    `index>0` at `:325` and not `index>-1` as at `:322`, so a title that *begins* with a dot
    keeps it — the same one-character asymmetry `ImagePlus.getShortTitle` has at `:1181`.
    """
    title = imp.title                                        # :320
    index = title.find(" ")                                  # :321
    if index > -1:                                           # :322
        title = title[:index]                                # :323
    index = title.rfind(".")                                 # :324
    if index > 0:                                            # :325
        title = title[:index]                                # :326
    return title                                             # :327


def _new_image(title, plane):
    """`new ImagePlus(String, ImageProcessor)` over ADR 0007's `Plane`.

    `montage_maker._new_image`'s three lines, needed here for the same constructor and kept
    local for the same reason: `ImagePlus(String,ImageProcessor)` takes the processor's colour
    model and its display range through `setProcessor` (`ImagePlus.java:2909-2925`), and both
    are fields on the `Plane`, so a slice of an inverting-LUT stack comes out of this loop
    still inverted.
    """
    from pyfiji.ij1.lut import Lut

    luts = None if plane.palette is None else [Lut(plane.palette, plane.dmin, plane.dmax)]
    imp = image_plus.ImagePlus.from_array(title, plane.pixels,
                                          image_type=plane.image_type, luts=luts)
    if luts is None and plane.dmin is not None:
        imp.set_display_range(plane.dmin, plane.dmax)
    return imp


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
#: `MENU_GAPS` until [#501](https://github.com/aseeber/PyFiji/issues/501); all three here now,
#: and the module declares no `MENU_GAPS` at all.
MENU_ROWS = {
    "Add Slice": "add",                                     # IJ_Props.txt:147
    "Delete Slice": "delete",                               # IJ_Props.txt:148
    "Stack to Images": "toimages",                          # IJ_Props.txt:154
}
MENU_COMMAND = StackEditor

#: All three of `MENU_ROWS`' labels run as of
#: [#501](https://github.com/aseeber/PyFiji/issues/501), where two did. A label in
#: `MENU_ROWS` and not here classifies as `an unbuilt arm` and stays in the backlog
#: (`command_survey.classify_row`).
BUILT_LABELS = tuple(MENU_ROWS)

#: ~~`MENU_GAPS`~~ is gone as of [#501](https://github.com/aseeber/PyFiji/issues/501), which
#: is the first time this module has declared no gap at all. `Stack to Images` was the third
#: of four rows waiting on `ij.gui.ImageWindow.close`; that ticket built the method, and
#: building it was **not** what made this row run — the other seventy lines had to be written
#: too, and the ticket wrote them. The reading is in `convert_stack_to_images`.
