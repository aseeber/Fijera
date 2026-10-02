"""TRANSCRIPTION — ij/plugin/StackMaker.java, `Image > Stacks > Tools  > Montage to Stack...`.

**The row's measured answer is a refusal, and it is the one refusal of the two this ticket
covers that this port can speak.** `StackMaker.run`'s second statement is

    if (imp.getStackSize()>1) {                                              :24
        IJ.error("This command requires a montage");                         :25
        return;                                                              :26
    }

and both reference specimens are stacks — 17 slices and 16 — so both cells are that line.
Its sibling in `Image ▸ Stacks ▸ Tools `, `Insert...`, stops at `IJ.showMessage` and is a
`MENU_GAPS` entry for exactly that reason (`ij1/stack_inserter.py`). **The two rows differ
in nothing but which of ij1's two notice calls the author reached for**, and that is the
whole of why one of them runs here: `IJ.error` is a stored message, a Log line and a
`Macro.abort`, and `ij1/ij.py` has all three; ~~*`IJ.showMessage` is a raw modal
`java.awt.Dialog` and `ij.py:909-911` ruled that it has no stand-in*~~.

**CORRECTION, [#509](https://github.com/aseeber/PyFiji/issues/509): the sibling runs too, and
the struck clause was wrong twice over.** `ij.gui.MessageDialog` is a raw modal
`java.awt.Dialog`; `IJ.showMessage` is a *method*, and its `ij==null` arm is
`System.out.println(msg)` (`IJ.java:816-817`) under a javadoc at `:803` saying *Writes to the
Java console if ImageJ is not present*. PyFiji has no `ij.ImageJ`, so the method is
transcribed and `Insert...` runs: every arm of `StackInserter.run` that does not insert ends
in a notice, and a notice is one line on stdout. Reading a ruling about the class as a ruling
about the method is the defect that ticket found in thirteen call sites across seven modules,
and this paragraph was its clearest statement — *the two rows differ in nothing but which
notice call the author reached for* is still exactly right, and what has changed is that the
difference no longer decides which of them runs. The citation had gone stale as well:
`ij.py:909-911` is inside `IJ.wait` (`:897`), not a ruling about any dialog.

THE CELL, AND THE TWO DIVERGENCES THAT ARE ALREADY RULED
========================================================
`docs/wayfinder/command-effects.tsv:202`, both specimens, 47 ms and 54 ms:

    outcome=THREW   wins=Results>Results|Log
    log=(Fiji Is Just) ImageJ: This command requires a montage \n
    threw=java.lang.RuntimeException: Macro canceled

`ij1/edm.py` and `ij1/rgb_stack_converter.py` already carry both divergences and neither is
this class's: PyFiji's log line is `<<error>> <msg>` where Fiji's is
`(Fiji Is Just) ImageJ: <msg>` — the app name is `imagej-legacy`'s patch and is nowhere in
the pinned tree, and the `ImageJ: ` half of it is `IJ.java:842`'s `title2` default for the
one-argument overload — and `Macro canceled` is a thrown `RuntimeException` there and
`macro.aborted()` here.

**The abort happens although no title was given**, which is `ij.py`'s `IJ.error` docstring's
own correction: `IJ.java:823-829` is the one-argument overload and it calls `Macro.abort()`
itself, one frame above the `abortMacro = title!=null` that decides nothing here.

TWO STATEMENTS OF THIS CLASS THAT NOTHING IN 1.54p CAN REACH
============================================================
Both are transcribed and both are named, because a port that quietly dropped either would be
asserting something about ij1 that no test could tell from its absence.

**The macro alias rewrite at `:28-32` writes to a local nothing reads.**

    String options = Macro.getOptions();                                     :28
    if (options!=null) {
        options = options.replace("images_per_row=", "columns=");            :30
        options = options.replace("images_per_column=", "rows=");            :31
    }

`String.replace` returns a new string, the result is assigned back to the local, and the
local is never read again — the dialog below reads the *thread's* options string through
`GenericDialog.showDialog`, not this one. `ij.plugin.SubstackMaker` does the same rewrite
correctly one row away (`SubstackMaker.java:145-147` calls `Macro.setOptions`), which is
what makes this readable as a slip rather than as a style. Its consequence is that
`images_per_row=` and `images_per_column=` are **dead macro keys in 1.54p**:
`run("Montage to Stack...", "images_per_row=4")` gets the dialog's default columns.

**`getProperty("yMontage")` at `:35-37` reads a key nothing in the tree writes.**
`ij.plugin.MontageMaker` puts both counts in the `Info` *string*
(`MontageMaker.java:244`, `imp2.setProperty("Info", "xMontage="+columns+"\\nyMontage="+
rows+"\\n")`), which is where `:33-34`'s `getStringProperty` already finds them; the literal
`"yMontage"` occurs twice in the whole of `ij/`, and both occurrences are the two lines of
this file that *read* it. So the class asks for the row count twice, and the second ask —
the one that would silently override the first — has no answerer. `tests/
test_stacks_tools_rows.py` re-derives that from `build/ij1src` rather than trusting this
paragraph, because a count in prose about ij1 has no oracle unless the count is a grep.

WHAT LANDED WITH THIS MODULE
============================
Two members of other classes, both of them things `makeStack` and `info` need and neither of
them a mechanism:

* **`ImagePlus.getStringProperty`** (`image_plus.py`), whose three sources are a DICOM tag,
  the current slice's label and the `Info` string. **Two of the three cannot be reached from
  here** — `isDicomTag` wants a nine-character key with a comma at index 4 and `xMontage` is
  eight, and the slice-label arm wants `getStackSize()>1`, which is the condition `:24` has
  just returned on. The DICOM arm is refused by name; `ij.util.DicomTools` is a class this
  port has none of and `ij1/folder_opener.py` already refuses another of its members.
* **`StackProcessor.crop`** (`stack_processor.py`), which `makeStack` reaches when a border
  is asked for. Fourteen lines over primitives this port already had.
"""
from __future__ import annotations

from pyfiji.ij1 import image_processor, image_stack, macro, window_manager
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.stack_processor import StackProcessor

#: `IJ.error`'s whole argument, `:25`. The one-argument overload, so ij1 supplies the title
#: itself and the reference's log line carries Fiji's patched app name in front of it.
ERROR_MESSAGE = "This command requires a montage"

#: `:33-34`'s two keys, and `:35`'s. `MontageMaker.java:244` writes both into `Info`;
#: nothing in the pinned tree writes either as a property of its own.
MONTAGE_KEYS = ("xMontage", "yMontage")

#: `:33-34`'s third argument — the columns and rows a montage with no `Info` is assumed to
#: have. A literal 2 twice, not a preference and not a static.
DEFAULT_MONTAGE = 2


class StackMaker:
    """StackMaker, StackMaker.java:13-80. `PlugIn`.

    ij1's own javadoc (`:8-11`): *"The plugin implements the Image/Stacks/Tools/Montage to
    Stack command. It creates a w*h image stack from an wxh image montage. This is the
    opposite of what the "Make Montage" command does."*

    Its three fields (`:14-16`) are **instance** fields and not statics, unlike
    `ij.plugin.StackInserter`'s next door, so nothing this row does survives the click: a
    new `StackMaker` starts at zero columns, zero rows and zero border every time, and the
    dialog's defaults come from the image rather than from the last answer.
    """

    def __init__(self):
        self.rows = 0                                        # :14
        self.columns = 0                                     # :15
        self.border = 0                                      # :16

    def run(self, arg):
        """run(String), StackMaker.java:18-52 — the refusal both specimens measured.

        The parameter is declared and unused: `IJ_Props.txt`'s `tools_07` is a bare class
        name, so the argument is `""` on every click and there is no branch that reads it.
        """
        imp = window_manager.WindowManager.current_image     # :19
        if imp is None:                                      # :20
            IJ.no_image()                                    # :21
            return                                           # :22
        if imp.stack_size() > 1:                             # :24
            IJ.error(ERROR_MESSAGE)                          # :25
            return                                           # :26
        options = macro.get_options()                        # :28
        if options is not None:                              # :29
            # `:30-31`. Both results are assigned to the local and the local dies here —
            # see the module docstring. Written out rather than skipped, because what is
            # being transcribed is a statement with no effect and dropping it would make
            # this module agree with a `Macro.setOptions` ij1 does not call.
            options = options.replace("images_per_row=", "columns=")     # :30
            options = options.replace("images_per_column=", "rows=")     # :31
        self.columns = self.info("xMontage", imp, DEFAULT_MONTAGE)       # :33
        self.rows = self.info("yMontage", imp, DEFAULT_MONTAGE)          # :34
        montage_height = imp.get_property("yMontage")        # :35
        if montage_height is not None:                       # :36
            self.rows = int(montage_height)                  # :37
        gd = GenericDialog("Stack Maker")                    # :38
        gd.add_numeric_field("Columns: ", self.columns, 0)   # :39
        gd.add_numeric_field("Rows: ", self.rows, 0)         # :40
        gd.add_numeric_field("Border width: ", self.border, 0)   # :41
        gd.show_dialog()                                     # :42
        if gd.was_canceled:                                  # :43
            return                                           # :44
        self.columns = int(gd.get_next_number())             # :45
        self.rows = int(gd.get_next_number())                # :46
        self.border = int(gd.get_next_number())              # :47
        if self.rows == 0 or self.columns == 0:              # :48
            return                                           # :49
        stack = self.make_stack(imp.processor(), self.rows, self.columns, self.border)  # :50
        image_stack.image_of("Stack", stack).show()          # :51

    def info(self, key, imp, value):
        """info(String, ImagePlus, int), StackMaker.java:54-59 — a default with an override.

            String svalue = imp.getStringProperty(key);
            if (svalue!=null)
                value = Integer.parseInt(svalue);
            return value;

        **No `catch`**, so a malformed `Info` value propagates out of the row —
        `Executer.run` swallows it into an *Exception* window (`Executer.java:113-117`),
        which is what the reference records as `THREW`. `int(str)` is the transcription and
        it is wider than `Integer.parseInt` in two ways worth naming rather than narrowing:
        it strips surrounding whitespace, and it accepts an underscore separator. Neither
        can be reached from `MontageMaker.java:244`'s own output, which is the digits of an
        `int` and nothing else.
        """
        svalue = imp.get_string_property(key)                # :55
        if svalue is not None:                               # :56
            value = int(svalue)                              # :57
        return value                                         # :58

    def make_stack(self, ip, rows, columns, border):
        """makeStack(ImageProcessor, int, int, int), StackMaker.java:61-79 — the cut.

            int width = ip.getWidth()/columns;
            int height = ip.getHeight()/rows;
            ImageStack stack = new ImageStack(width, height);
            for (int y=0; y<rows; y++)
                for (int x=0; x<columns; x++) {
                    ip.setRoi(x*width, y*height, width, height);
                    stack.addSlice(null, ip.crop());
                }

        **Integer division twice, and the remainder is dropped from the right and the
        bottom.** A 100-pixel-wide montage of three columns gives three 33-pixel tiles and
        loses the last column of pixels; ij1 neither warns nor rounds.

        **The stack is untyped until its first slice**, which is `new ImageStack(w,h)`'s
        `bitDepth==0` (`ImageStack.java:129-141`) and is `Stack(width, height, None)` here.
        Every tile is a crop of one processor, so the first slice's type is every slice's.

        `ip.setRoi(...)` then `ip.crop()` is two statements in ij1 because the roi is state
        on the processor; ADR 0007's `Plane` is frozen and `image_processor.crop` takes the
        rectangle directly, so `:69` and `:70` become one call with the rectangle `:69`
        computes.

        **`int stackSize = rows*columns;` (`:62`) is a local nothing reads.** Named, not
        written, for the same reason the module docstring names the two dead statements in
        `run`: an unused local has no expression here at all, and writing one would be
        inventing a Python statement to stand for a Java statement that does nothing.

        The border arm (`:72-77`) is reached whenever the dialog's third field is positive.
        `border-border/2` is Java integer division on a positive number, so it is
        `border - border//2` here and a border of 5 crops 5 from the left and top and
        7 from the width — `5 + 5//2` — which is ij1's asymmetry and not a transcription
        slip.
        """
        width = ip.width // columns                          # :63
        height = ip.height // rows                           # :64
        stack = image_stack.Stack(width, height, None)       # :66
        for y in range(rows):                                # :67
            for x in range(columns):                         # :68
                rect = (x * width, y * height, width, height)            # :69
                stack.add_slice_processor(image_processor.crop(ip, rect), None)   # :70
        if border > 0:                                       # :72
            cropwidth = width - border - border // 2         # :73
            cropheight = height - border - border // 2       # :74
            sp = StackProcessor(stack, ip)                   # :75
            stack = sp.crop(border, border, cropwidth, cropheight)   # :76
        return stack                                         # :78


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers. `MENU_ROWS` and not `MENU_GAPS`, by `gel_analyzer.py`'s
#: rule that the declaration follows *the arm the reference measured* — and that arm is
#: `IJ.error`, which is built.
MENU_ROWS = {
    "Montage to Stack...": "",                               # IJ_Props.txt tools_07
}
MENU_COMMAND = StackMaker
