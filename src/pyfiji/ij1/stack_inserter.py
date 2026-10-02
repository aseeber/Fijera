"""TRANSCRIPTION — ij/plugin/StackInserter.java, `Image > Stacks > Tools  > Insert...`.

**The class has four refusals and one title, and the reference recorded the title.**
`dlg=MessageDialog[Stack Inserter]` is the whole of this row's cell on both specimens, and
`IJ.showMessage("Stack Inserter", ...)` is written four times in a sixty-one-line `run` —
`:19`, `:23`, `:53` and `:57`. So the observable names the class's refusal *vocabulary* and
not which sentence it spoke, and no reading of the cell alone can say where the row stopped.

WHICH ARM, AND THE THREE FACTS THAT DECIDE IT
=============================================
The specimen decides it, and it is the **last** of the four, not the first:

1. **The precondition opens two image windows, not one.** `command_effects.js:2198-2203`
   shows `new ImagePlus("second", new ByteProcessor(16, 16))` and *then* the specimen, so
   `WindowManager.getIDList()` is length 2 and both of `run`'s early returns — `wList==null`
   at `:18` and `wList.length==1` at `:22` — are false. The prose `wins=2` in the committed
   precondition string (`command_effects.js:2251`) is those two windows.
2. **Both choices default to the same one.** `index1` and `index2` are statics that start at
   zero (`:12-13`), `addChoice` is given `titles[index1]` and `titles[index2]` (`:37-38`),
   and under macro options `getNextChoiceIndex` answers with the default's index — the
   always-on dismisser never sees this dialog at all (`docs/wayfinder/command-effects.md`
   §"Dialogs"). So `index1==index2==0` on every pass.
3. **`second` is registered first, so index 0 is the same window on both specimens.** That
   is what makes the cell *invariant*: the row's answer does not depend on the specimen
   because the specimen is never one of the two things chosen.

`imp1.getType()!=imp2.getType()` (`:52`) is therefore false — it is one image compared with
itself — and `imp1==imp2` (`:56`) is true, so the arm the reference measured is `:57`,
*"The source and destination must be different."*

WHAT THIS PORT REACHES, AND WHERE IT STOPS
==========================================
**All of it, since [#509](https://github.com/aseeber/PyFiji/issues/509).**
`WindowManager.getIDList` and `getImage(int)` are built (`ij1/window_manager.py`),
`GenericDialog`'s `addChoice`, `addNumericField`, `showDialog`, `getNextChoiceIndex` and
`getNextNumber` are all built, `insert` below is built whole — it is `ImageProcessor.insert`
over a stack, which `ij1/image_processor.py` already has — and the notice is `ij.show_message`,
whose `ij==null` arm is ij1's own `System.out.println(msg)` (`IJ.java:816-817`).

**The sentence that queued this row was right about the class and wrong about the method.**
It read `ij.py`'s ruling that `ij.gui.MessageDialog` *"is a raw modal `java.awt.Dialog`"* —
which is still true, and the dialog is still absent — as a ruling about `IJ.showMessage`,
which has an `ij==null` arm the dialog's constructor cannot have. `gel_analyzer`'s half of
the argument is untouched and is still why `IJ.error` is not a substitute: `error` records,
logs and **aborts the running macro**, and `showMessage` does none of those. What changed is
that nothing has to be substituted; a headless PyFiji writes the line a headless ij1 writes.

**`:57` is still the arm both specimens take, and it matters more now, not less.** When the
four arms all raised one sentence, which of them the row reached was a claim nothing could
check. Now each arm prints a *different line*, so `MESSAGES[57]` is an observable and
`tests/test_stacks_tools_rows.py` asserts the row reaches it rather than `MESSAGES[19]`.

THE CELL
========
`docs/wayfinder/command-effects.tsv:199`, both specimens, 149 ms and 158 ms:

    outcome=OK   dlg=MessageDialog[Stack Inserter]

Every other term is `-`. Nothing moved — not the image, not the window list, not the Log —
which is exactly what four `showMessage`-and-`return` arms produce, and that half the cell is
reproduced here key for key.

**The `dlg=` term is the reference's `ij!=null` arm and this port does not take it.** It is
not a state key: `command_effects.js:1799` lists `dlg` among three `EXTRA_KEYS` beside `threw`
and `stopped`, and `dialogsSeen()` (`:2364`) reads the *reference JVM's* window registry. A
headless ij1 would record nothing there either, because `:816` builds no dialog. So this row
reproduces every watched key of its cell and the one term it cannot produce is the term that
says a frame was present — which is the whole of `MESSAGE_TITLE`'s evidentiary value, since
`:817` prints the message without the caption. `docs/wayfinder/the-headless-message-box.md`
§4 reads all four of the mechanism's `dlg=` terms together.
"""
from __future__ import annotations

from pyfiji.ij1 import image_processor, image_stack, window_manager
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import IJ

#: `IJ.showMessage`'s title, written four times and never varied — `:19`, `:23`, `:53`,
#: `:57`. It is the class's name with a space, not the menu label, and it is the whole of
#: what the reference's `dlg=` term records.
#:
#: **And it is the one term this port does not emit.** `IJ.java:817` prints the message
#: alone, so on the arm a headless PyFiji takes the caption is passed to `ij.show_message`
#: and dropped. Kept as a constant rather than inlined at the four sites for that reason as
#: much as for the original one: it is now the only place the title is readable at all.
MESSAGE_TITLE = "Stack Inserter"

#: The four messages, in `run`'s order. Kept as a module constant rather than spelled at the
#: four sites because the reference cannot tell them apart and a reader of this module has to
#: be able to — see `MEASURED_ARM`.
MESSAGES = {
    19: "No windows are open.",
    23: "At least two windows must be open.",
    53: "The source and destination must be the same type.",
    57: "The source and destination must be different.",
}

#: The one of the four both reference specimens reach. See the module docstring for the three
#: facts that decide it; `tests/test_stacks_tools_rows.py` re-derives the four sites from the
#: pinned tree rather than trusting `MESSAGES`.
MEASURED_ARM = 57

def _notice(line):
    """One call for all four sites, so the four `IJ.showMessage` statements stay one statement.

    This was `_refuse` until [#509](https://github.com/aseeber/PyFiji/issues/509), and the
    shape survives the change for the reason it was written: what differs between the sites is
    which of `MESSAGES` ij1 shows, and that is data. `NOT_TRANSCRIBED_SENTENCE` went with the
    raise — the one sentence the module used to own is now `ij.MESSAGE_BOX_SENTENCE`, raised at
    the statement that would build the dialog rather than four statements before it.

    **The caller must `return` after this**, as ij1 does at `:20`, `:24`, `:54` and `:58`. A
    raise enforced that by construction and a call does not, which is the one thing the change
    made easier to get wrong — `tests/test_stacks_tools_rows.py` drives all four arms for it.
    """
    IJ.show_message(MESSAGE_TITLE, MESSAGES[line])


class StackInserter:
    """StackInserter, StackInserter.java:10-78. `PlugIn`.

    ij1's own javadoc (`:8-9`): *"This plugin, which implements the Image/Stacks/Tools/Insert
    command, inserts an image or stack into another image or stack."*
    """

    def __init__(self):
        #: `:12-14` — `private static int index1, index2, x, y`. **Statics in ij1**, so the
        #: two choices and the two numbers survive a cancel and are the defaults the next
        #: click sees. Held per instance here and mirrored into the module globals below by
        #: `run`, which is `substack_maker`'s convention for an ij1 static that a dialog
        #: writes: the field is the live value and the global is the memory.
        self.index1 = _static_index1
        self.index2 = _static_index2
        self.x = _static_x
        self.y = _static_y

    def run(self, arg):
        """run(String), StackInserter.java:16-61 — four refusals and one insert.

        The parameter is declared and unused: `IJ_Props.txt`'s `tools_04` is a bare class
        name, so the argument is `""` on every click and there is no branch that reads it.

        **Transcribed down to `:57` rather than stopped at `:18`**, because every statement
        before it is built here and the module docstring's reading depends on their all
        running: the row reaches its dialog, fills two choices, reads them back, and discovers
        that the two are the same image. A transcription that refused at the top would have
        made that reading unassertable — and since #509 the arm is a notice rather than a
        refusal, so the four `return`s below are ij1's own `:20`, `:24`, `:54` and `:58`.
        """
        global _static_index1, _static_index2, _static_x, _static_y

        w_list = window_manager.WindowManager.get_id_list()   # :17
        if w_list is None:                                   # :18
            _notice(19)
            return                                           # :20
        if len(w_list) == 1:                                 # :22
            _notice(23)
            return                                           # :24
        titles = []                                          # :26
        for image_id in w_list:                              # :27
            imp = window_manager.WindowManager.get_image(image_id)   # :28
            titles.append("" if imp is None else imp.title)  # :29-32
        if self.index1 >= len(titles):                       # :34
            self.index1 = 0
        if self.index2 >= len(titles):                       # :35
            self.index2 = 0
        gd = GenericDialog("Stack Inserter")                 # :36
        gd.add_choice("Source: ", titles, titles[self.index1])        # :37
        gd.add_choice("Destination: ", titles, titles[self.index2])   # :38
        gd.add_numeric_field("X Location: ", 0, 0)           # :39
        gd.add_numeric_field("Y Location: ", 0, 0)           # :40
        gd.show_dialog()                                     # :41
        if gd.was_canceled:                                  # :42
            return                                           # :43
        self.index1 = gd.get_next_choice_index()             # :44
        self.index2 = gd.get_next_choice_index()             # :45
        self.x = int(gd.get_next_number())                   # :46
        self.y = int(gd.get_next_number())                   # :47
        _static_index1, _static_index2 = self.index1, self.index2
        _static_x, _static_y = self.x, self.y
        # `:48-49`'s `title1`/`title2` are two locals nothing reads — the class takes its
        # images from `wList`, not from the titles it showed. Named rather than written,
        # because a transcription of a dead local is a statement about ij1 that no test can
        # tell from its absence.
        imp1 = window_manager.WindowManager.get_image(w_list[self.index1])   # :50
        imp2 = window_manager.WindowManager.get_image(w_list[self.index2])   # :51
        if imp1.image_type != imp2.image_type:               # :52
            _notice(53)
            return                                           # :54
        if imp1 is imp2:                                     # :56
            _notice(57)
            return                                           # :58
        self.insert(imp1, imp2, self.x, self.y)              # :60

    def insert(self, imp1, imp2, x, y):
        """insert(ImagePlus, ImagePlus, int, int), StackInserter.java:63-76 — **built**.

            for (int i=1; i<=size2; i++) {
                ip1 = stack1.getProcessor(i<=size1?i:size1);
                ip2 = stack2.getProcessor(i);
                ip2.insert(ip1, x, y);
                stack2.setPixels(ip2.getPixels(), i);
            }
            imp2.setStack(null, stack2);

        **The destination's depth is what the loop counts, and the source repeats its last
        slice.** `i<=size1?i:size1` (`:70`) is the whole of the size mismatch policy: a
        one-slice source is pasted into every slice of a fifty-slice destination, and a
        source deeper than the destination has its tail ignored.

        `ip2.insert(ip1, x, y)` is `copyBits(ip1, x, y, COPY)` (`ImageProcessor.java:1703-
        1705`), which `image_processor.insert` is; it returns a new `Plane` here where ij1
        mutates in place, so `:72` and `:73` become one assignment and one store rather than
        a mutation and a read-back. Nothing observes the difference — ij1's own next line
        puts the pixels back into the stack, which is what a value object makes explicit.

        **`setStack(null, stack2)` with the stack it already had** (`:75`) is not a no-op:
        `ImagePlus.setStack` re-reads the slice count, resets the threshold and re-packs the
        window, which is how a paste into slices the viewer is not looking at becomes
        visible. `image_stack.set_stack` is the adapter — ij1's `ImageStack` on one side and
        ADR 0007's plane source on the other — and it is the call `:75` maps to, because the
        `Stack` this method wrote into is a **view** over the image's planes only until
        `set_pixels` replaces a slice with a new array (`image_stack.stack_of`).
        """
        stack1 = image_stack.stack_of(imp1)                  # :64
        stack2 = image_stack.stack_of(imp2)                  # :65
        size1 = stack1.size()                                # :66
        size2 = stack2.size()                                # :67
        for i in range(1, size2 + 1):                        # :69
            ip1 = stack1.get_processor(i if i <= size1 else size1)   # :70
            ip2 = stack2.get_processor(i)                    # :71
            ip2 = image_processor.insert(ip2, ip1, x, y)     # :72
            stack2.set_pixels(ip2.pixels, i)                 # :73
        image_stack.set_stack(imp2, stack2)                  # :75


#: `:12-14`'s three statics, as module globals. `index1` and `index2` are the two choices and
#: `x`/`y` the two numbers; ij1 declares `x` and `y` static and then writes them only from the
#: dialog, so they are memory in exactly the same sense the choices are.
_static_index1 = 0
_static_index2 = 0
_static_x = 0
_static_y = 0


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers. `MENU_ROWS` and not `MENU_GAPS` as of
#: [#509](https://github.com/aseeber/PyFiji/issues/509), under the same rule that put it in
#: the other table — the declaration follows *the arm the reference measured*, and that arm is
#: now a statement this port executes rather than one it raises on.
#:
#: There is no `BUILT_LABELS` here because the module declares one label, which is
#: `executer.ROW_DECLARATIONS`' rule: the tuple is required of a module registering more than
#: one.
MENU_ROWS = {
    "Insert...": "",                                         # IJ_Props.txt tools_04
}

MENU_COMMAND = StackInserter
