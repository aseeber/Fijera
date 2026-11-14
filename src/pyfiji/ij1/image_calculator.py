"""TRANSCRIPTION — ij/plugin/ImageCalculator.java, `Process ▸ Image Calculator...`.

`Menus.java:206` registers it as `ij.plugin.ImageCalculator` with no argument, so this is
a `PlugIn` and ADR 0008's command protocol fits: **no `PlugInFilterRunner` is needed**,
unlike [Find Maxima](https://github.com/aseeber/PyFiji/issues/85), whose row is still
refused for want of one. It is the first row that computes new pixels **from two images**.

Read `docs/wayfinder/image-calculator.md` before changing anything here. 1040 rows of
ij1 1.54p were measured before a line of this was written, and four behaviours a reading
of the source alone would have got wrong are the reason.

THE CLASS IS A SHELL AND THE ARITHMETIC IS NOT IN IT
====================================================

Everything below is an option string parsed by substring, a create-or-in-place decision,
a type promotion and a size rule. `:260` is `ip1.copyBits(ip2, 0, 0, mode)`, and *that*
is where the work is: four `copyBits` implementations, each converting its source
differently, over four `Blitter`s of fifteen modes. `image_processor`, `type_converter`
and `blitter` are those three layers, and none of them is mentioned in
`ImageCalculator.java`.

FIVE STATICS, AND THEY LEAK BETWEEN CALLS
=========================================

`operator`, `title1`, `title2`, `createWindow` and `floatResult` are `private static`
(`:23-27`) where `processStack` and `macroCall` are instance fields (`:28-29`). So they
are module state here, and three consequences follow:

* **The dialog opens on the last run's answers**, including a run started by a macro.
* **`calculate` writes one of them.** `:148-149` sets `createWindow = true` when a float
  result is forced, which becomes the *checkbox default* the next time the dialog opens —
  a user who asked for a 32-bit in-place result once finds Create-new-window ticked
  afterwards.
* **The scripted entry point is immune**, because `run(String,ImagePlus,ImagePlus)`
  re-derives all three flags from its option string every time (`:105-107`). Which is why
  the reference's 1040 rows do not contaminate each other and why a transcription that
  cached them would still pass.

WHAT IS REFUSED, AND WHY EACH REFUSAL IS NARROW
===============================================

* **`IJ.setupDialog`, reached only from the menu with a stack in front** (`:163`). It is
  the *"Process all N slices?"* box, and it belongs to `PlugInFilter`'s protocol
  ([#106](https://github.com/aseeber/PyFiji/issues/106)), not to this command. So a click
  with a single image works and a click with a stack says which dialog is missing.
* **`duplicateStack`** (`:310-347`), which `doStackOperation` needs when `createWindow` is
  true — reachable only through `"... create stack"`, an option string the reference does
  not sweep, and it drags in `CompositeImage` cloning, hyperstack dimensions and
  `createEmptyStack`. Refused by name with the option string that reaches it.
* **The `Recorder` block** (`:176-189`) and **`Undo.reset()`** in `doStackOperation`
  (`:216`) — see their call sites.
* **The batch-mode window selection** at `:214-215` and `:251-252`, which needs
  `Interpreter.isBatchMode()`; PyFiji has no macro interpreter, so the condition cannot be
  true rather than the branch being skipped. The `if (win!=null)` **half** of both is
  built — see `do_operation`, and note that it is observable rather than bookkeeping.
"""
from __future__ import annotations

from dataclasses import replace

from pyfiji.ij1 import blitter, generic_dialog, image_processor, undo
from pyfiji.ij1.ij import IJ, URL2
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.image_plus import COLOR_256, COLOR_RGB, GRAY8, ImagePlus
from pyfiji.ij1.window_manager import WindowManager

#: ImageCalculator.java:21 — what the dialog's Operation choice lists, in order. The
#: **index** is the operator, and `get_blitter_mode` maps it to a `Blitter` constant that
#: is a different number: Multiply is operator 2 and `Blitter.MULTIPLY` is 5.
OPERATORS = ("Add", "Subtract", "Multiply", "Divide", "AND", "OR", "XOR", "Min", "Max",
             "Average", "Difference", "Copy", "Transparent-zero")

#: ImageCalculator.java:22 — the substrings `get_operator` scans for, in the same order.
#: **Not the labels lowercased**: four are truncated (`sub`, `mul`, `div`, `ave`), one is
#: shortened past recognition (`diff`) and one names a word the label does not contain
#: (`zero` for `Transparent-zero`). So a caller cannot derive them from `OPERATORS` and
#: they are transcribed as their own tuple.
LC_OPERATORS = ("add", "sub", "mul", "div", "and", "or", "xor", "min", "max", "ave",
                "diff", "copy", "zero")

#: `:290-308`'s `switch`, as a table. Thirteen operators onto thirteen of the fifteen
#: `Blitter` modes — `COPY_INVERTED` and `COPY_TRANSPARENT` are the two left out, and
#: `blitter.MODES_NOT_REACHED` is where that is recorded.
BLITTER_MODES = (blitter.ADD, blitter.SUBTRACT, blitter.MULTIPLY, blitter.DIVIDE,
                 blitter.AND, blitter.OR, blitter.XOR, blitter.MIN, blitter.MAX,
                 blitter.AVERAGE, blitter.DIFFERENCE, blitter.COPY,
                 blitter.COPY_ZERO_TRANSPARENT)

# ---------------------------------------------------------------------------
# ImageCalculator.java:23-27 — the five statics. See the module docstring.
# ---------------------------------------------------------------------------
operator = 0                    # :23
title1 = ""                     # :24
title2 = ""                     # :25
create_window = True            # :26 — **true**, unlike the other four's zero values
float_result = False            # :27


def get_operator(options) -> int:
    """ImageCalculator.getOperator, ImageCalculator.java:128-142.

        options = options.toLowerCase();
        int op = -1;
        if (options.indexOf("xor")!=-1)
            op = 6;
        if (op==-1) {
            for (int i=0; i<lcOperators.length; i++) {
                if (options.indexOf(lcOperators[i])!=-1) {
                    op = i;
                    break;
                }
            }
        }
        return op;

    **`xor` is tested first and out of order, and it has to be**: `XOR` lowercased
    contains `or`, which is `lcOperators[5]`, so the ordinary scan would return OR for
    every XOR. The special case is two lines above a loop that would otherwise be wrong,
    with no comment on either.

    **The scan is a substring test on the whole option string, modifiers included**, so
    it is a scan of user text and not a lookup. Three consequences, all reachable:

    * `"create"` contains none of the thirteen, and neither does `"32-bit"` or
      `"stack"` — checked, because a modifier that matched would silently pick an
      operator. The near miss is `"stack"`, which does not contain `"ack"`.
    * The **first** match in `LC_OPERATORS`' order wins, not the longest or the
      leftmost in the string. `"Add and subtract"` is Add.
    * `-1` means no operator and `run` throws `IllegalArgumentException` on it
      (`:103-104`), where the deprecated `calculate(String,..)` shows an error dialog
      instead (`:118-119`). Same condition, two behaviours.

    The lowercasing is on a **local copy** (`:129`), so the three modifier tests in `run`
    still see the original case — `"Create"` with a capital does not create a window.
    """
    options = options.lower()                                  # :129
    if "xor" in options:                                       # :131-132
        return 6
    for i, token in enumerate(LC_OPERATORS):                   # :134-139
        if token in options:
            return i
    return -1                                                  # :141


def run(img1, img2, operation):
    """`ImageCalculator.run(ImagePlus,ImagePlus,String)`, the static at `:95-98`.

        ImageCalculator ic = new ImageCalculator();
        return ic.run(operation, img1, img2);

    The five call sites in smFRETanalyzer are all this one
    ([#78](https://github.com/aseeber/PyFiji/issues/78)), and so are all 1040 rows of the
    reference. Note the argument order flip between the static and the instance method:
    `(img1, img2, operation)` here and `(operation, img1, img2)` there.
    """
    return ImageCalculator().run_operation(operation, img1, img2)


class ImageCalculator:
    """ImageCalculator, ImageCalculator.java:19-349. `run(arg)` is the menu entry point."""

    def __init__(self):
        self.process_stack = False          # :28, an *instance* field
        self.macro_call = False             # :29, likewise

    # -- the menu entry point ----------------------------------------------
    def run(self, arg):
        """ImageCalculator.run(String), ImageCalculator.java:31-78 — the dialog.

        `IJ.register` (`:37`) is ij1 keeping the class from being garbage collected so its
        statics survive; PyFiji's statics are module state and a module is never collected,
        so the call has nothing to do here and the module docstring says so instead.

        **The two image choices are built from `WindowManager.getIDList` and read back as
        *indices*** (`:32-45`, `:66-75`), which matters because two open images can share a
        title: the dialog resolves by position and not by name. `title1`/`title2` are
        stored for the *next* dialog's default and are the only use of either.

        The commented-out `addStringField("Result:", "Result", 10)` at `:59` and its
        `getNextString` at `:70` are ij1's own dead code, and they are why the read-back
        order below has a gap in it that a reader might otherwise take for a mistake.
        """
        global title1, title2, operator, create_window, float_result

        id_list = WindowManager.get_id_list()                  # :32
        if id_list is None:                                    # :33-36
            IJ.no_image()
            return None
        w_list = [WindowManager.get_image(image_id)            # :38-45
                  for image_id in id_list]
        titles = [imp.title if imp is not None else "" for imp in w_list]
        gd = generic_dialog.GenericDialog("Image Calculator")   # :46
        gd.add_choice("Image1:", titles,                        # :48-52
                      titles[0] if title1 == "" else title1)
        gd.add_choice("Operation:", list(OPERATORS), OPERATORS[operator])      # :53
        gd.add_choice("Image2:", titles,                        # :54-58
                      titles[0] if title2 == "" else title2)
        gd.add_checkbox("Create new window", create_window)     # :60
        gd.add_checkbox("32-bit (float) result", float_result)  # :61
        gd.add_help(URL2 + "/docs/menus/process.html#calculator")              # :62
        gd.show_dialog()                                        # :63
        if gd.was_canceled:                                     # :64-65
            return None
        index1 = gd.get_next_choice_index()                     # :66
        title1 = titles[index1]                                 # :67
        operator = gd.get_next_choice_index()                   # :68
        index2 = gd.get_next_choice_index()                     # :69
        create_window = gd.get_next_boolean()                   # :71
        float_result = gd.get_next_boolean()                    # :72
        title2 = titles[index2]                                 # :73
        img1 = w_list[index1]                                   # :74
        img2 = w_list[index2]                                   # :75
        img3 = self.calculate(img1, img2, False)                # :76
        if img3 is not None:                                    # :77
            img3.show()
        return img3

    # -- the scripted entry point ------------------------------------------
    def run_operation(self, operation, img1, img2):
        """`run(String,ImagePlus,ImagePlus)`, ImageCalculator.java:100-109.

            createWindow = operation.indexOf("create")!=-1;
            floatResult= operation.indexOf("32")!=-1 || operation.indexOf("float")!=-1;
            processStack = operation.indexOf("stack")!=-1;

        Three substring tests on the **original-case** string, so `"Create"` does not
        create. And `floatResult` tests **`"32"`**, not `"32-bit"` — so `"add 320"` asks
        for a float result, and any option string containing those two digits anywhere
        does.

        `if (img1==null || img2==null || operation==null) return null` (`:101`) is a
        silent null rather than a raise, where an unrecognised *operator* one line later
        throws. Two kinds of bad argument, two kinds of answer.
        """
        global operator, create_window, float_result

        if img1 is None or img2 is None or operation is None:   # :101
            return None
        operator = get_operator(operation)                     # :102
        if operator == -1:                                     # :103-104
            raise ValueError("No valid operator")
        create_window = "create" in operation                   # :105
        float_result = "32" in operation or "float" in operation  # :106
        self.process_stack = "stack" in operation                # :107
        return self.calculate(img1, img2, True)                 # :108

    # -- the fork -----------------------------------------------------------
    def calculate(self, img1, img2, api_call):
        """ImageCalculator.calculate, ImageCalculator.java:144-191.

        **Three things decide the output type and the option string is only one**
        (`docs/wayfinder/image-calculator.md` §4):

            if (img1.getCalibration().isSigned16Bit() || img2.getCalibration().isSigned16Bit())
                floatResult = true;
            if (floatResult && !(img1.getBitDepth()==32&&img2.getBitDepth()==32))
                createWindow = true;

        Measured consequences, every one of them in the reference:

        * **`32-bit` without `create` still returns a new image**, because the second
          clause promotes it whenever the inputs are not *both* already 32-bit. So the
          four modifier combinations are three behaviours and "in place" is available only
          when `32-bit` is absent.
        * **A signed 16-bit calibration forces 32-bit for every option string**, the bare
          one included — all five of the `signed16 / b16` rows come back `bits=32`. A
          transcription that read the type off the options is wrong on any image
          `Image ▸ Properties` has marked signed.
        * **`stack` on single-plane images is inert**: `processStack && (size1>1||size2>1)`
          is false, so it falls through to `doOperation` and stays in place.

        **`:157-158` is why the return value alone cannot tell "operated in place" from
        "did nothing".** `doOperation` returns null on the in-place path, and then

            if (img3==null && !macroCall && (img1.getWindow()==null))
                img3 = img1;

        hands back `img1` *itself* — but only for an image with no window, and only when
        the call did not come through the deprecated macro entry point. 351 of the first
        910 rows take it, which is why the reference records `after1_md5` beside `out_md5`.
        """
        global create_window, float_result

        img3 = None
        if (img1.calibration.is_signed_16bit()                  # :146-147
                or img2.calibration.is_signed_16bit()):
            float_result = True
        if float_result and not (img1.bit_depth() == 32          # :148-149
                                 and img2.bit_depth() == 32):
            create_window = True
        size1 = img1.stack_size()                               # :150
        size2 = img2.stack_size()                               # :151
        if api_call:                                            # :152
            if self.process_stack and (size1 > 1 or size2 > 1):  # :153
                img3 = self.do_stack_operation(img1, img2)      # :154
            else:
                img3 = self.do_operation(img1, img2)            # :156
            if img3 is None and not self.macro_call and img1.win is None:   # :157-158
                img3 = img1
            return img3
        if size1 > 1:                                           # :162
            raise NotTranscribed(
                "IJ.setupDialog(img1, PlugInFilter.NO_CHANGES) "
                "(ImageCalculator.java:163) — the *Process all N slices?* box, which "
                "belongs to PlugInFilter's protocol (#106) and not to this command. A "
                "click with a single image in front works; this is the stack arm. "
                "ImageCalculator.run(img1, img2, \"... stack\") reaches "
                "doStackOperation without it.")
        img3 = self.do_operation(img1, img2)                    # :175
        # `:176-189` is the `Recorder` block: it rebuilds the option string from the three
        # flags and records either four `recordCall` lines or one `imageCalculator` macro
        # call, then `Recorder.setCommand(null)` so `run(...)` is not recorded on top of
        # it. PyFiji has no macro recorder, and the block has no effect on the result.
        return img3                                             # :190

    # -- the two operations -------------------------------------------------
    def do_operation(self, img1, img2):
        """ImageCalculator.doOperation, ImageCalculator.java:238-276 — the single-plane path.

        The order is the transcription, and three steps in it are easy to reorder wrongly:

        * **`rgb` is about `ip2` and nothing else** (`:256`), so `floatResult` converts the
          *source* when the source is not RGB (`:257-258`) and converts the **result** when
          it is (`:266-267`). That is why `a8 / rgb` with `32-bit` gives a 32-bit answer and
          `rgb / a8` with `32-bit` gives a 24-bit one: in the second, `ip2` is the byte
          image, so `rgb` is false, `ip2` becomes float, and a `ColorProcessor`
          destination converts it straight back to RGB.
        * **`:266-267`'s in-place arm is unreachable and provably so.** `floatResult &&
          rgb` means `img2` is 24-bit, so `:148-149`'s test cannot be satisfied and
          `createWindow` was forced true — which is fortunate, because ij1 would rebind
          `ip1` to a *new* processor and then `updateAndDraw` the old one, losing the
          conversion. Transcribed as ij1's line rather than as the create-only case it
          amounts to.
        * **`resetMinAndMax` is skipped for a `ByteProcessor` alone** (`:268-269`) — not
          for RGB, which does get it. `image_plus.reset_min_and_max` is the processor's
          method and not `ImagePlus.resetDisplayRange`; see its docstring for what that
          buys.

        `cal2` is read at `:244` and never used — ij1's own dead local, and the only thing
        `cal1` does is get copied onto the result (`:272`), where the copy matters:
        `setCalibration` clones (`ImagePlus.java:1730-1737`), so a shared object would let
        `Image ▸ Properties...` on the result move the input's pixel size too.
        """
        img3 = None
        mode = self.get_blitter_mode()                          # :240
        ip1 = img1.processor()                                  # :241
        ip2 = img2.processor()                                  # :242
        cal1 = img1.calibration                                 # :243
        if create_window:
            ip1 = self.create_new_image(ip1, ip2)               # :246
        else:
            # `:248-250` — **an in-place calculation brings `img1`'s window to the front**,
            # and that is observable rather than bookkeeping: the row acts on two images the
            # user chose from a list, so afterwards the front one is the *destination*
            # whatever it was before. Two lines, and they were nearly dismissed along with
            # the `else if` beneath them — which genuinely does need an interpreter.
            win = img1.win                                      # :248
            if win is not None:                                 # :249-250
                WindowManager.set_current_image(img1)
            # `:251-252` is that `else if`: under `Interpreter.isBatchMode()` ij1 selects
            # `img1` by **id** instead, through `IJ.selectWindow`. PyFiji has no macro
            # interpreter, so the condition cannot be true rather than the branch being
            # skipped.
            #
            # `ip1.snapshot()` (`:253`) is the pixel copy `Undo.FILTER` restores from and
            # **it has no home here**: `ij1/undo.py` records `FILTER`'s tag and stores no
            # buffer for it (ADR 0010 built `TYPE_CONVERSION`'s store and named the other
            # seven as absences), so `Edit ▸ Undo` after this finds a slot it has no branch
            # for and empties it. ij1's line is still called, because the slot's *tag* is
            # what a later ticket needs to find in order to fill it in.
            undo.Undo.setup(undo.FILTER, img1)                  # :253-254
        rgb = ip2.image_type == COLOR_RGB                       # :256
        if float_result and not rgb:                            # :257-258
            ip2 = image_processor.convert_to_float(ip2)
        ip1 = image_processor.copy_bits(ip1, ip2, 0, 0, mode)   # :260
        if float_result and rgb:                                # :266-267
            ip1 = image_processor.convert_to_float(ip1)
        reset = ip1.image_type not in (GRAY8, COLOR_256)        # :268-269
        if create_window:                                       # :270-272
            img3 = ImagePlus.from_array("Result of " + img1.title, ip1.pixels,
                                        image_type=ip1.image_type)
            img3.calibration = replace(cal1)                    # :272
            self._apply_range(img3, ip1, reset)
        else:
            self._apply_range(img1, ip1, reset)
            img1.repaint_window()                               # :274 updateAndDraw
        return img3                                             # :275

    def do_stack_operation(self, img1, img2):
        """ImageCalculator.doStackOperation, ImageCalculator.java:194-236.

        **The slice-count rule is an error and not a clamp** (`:198-201`): two stacks must
        have the same depth *or* image2 must be single. A 3-slice against a 5-slice shows a
        dialog and returns null, where a 3-slice against a single image blits that one
        plane into all three.

        `StackProcessor.copyBits` is the loop (`StackProcessor.java:194-206`), and it is a
        plain `for` over the slices calling each destination processor's own `copyBits` —
        so **every finding about the coercion applies per slice**, with the source's
        display range re-read from a different processor each time when the source is a
        stack.

        `img1.setStack(null, stack1)` at `:229` is ij1 reattaching the stack it has just
        mutated in place; PyFiji's planes were mutated through their views, so there is
        nothing to reattach.

        `:230-232` is a **second** `resetMinAndMax`, gated on `getType()!=GRAY8` rather
        than on the processor's class — so it treats `COLOR_256` differently from
        `doOperation`'s test, which lumps the two together. Reproduced as ij1 spells it.

        `Undo.reset()` at `:216` is absent: ADR 0010 gives PyFiji one undo slot for the
        whole application and `Undo.reset` clears it, which would be correct — but nothing
        on this path has *set* it, because the `createWindow` arm above is the only one
        that would and it is refused. Named rather than called, so the day
        `duplicate_stack` arrives the omission is visible.
        """
        size1 = img1.stack_size()                               # :196
        size2 = img2.stack_size()                               # :197
        if size1 > 1 and size2 > 1 and size1 != size2:          # :198-201
            IJ.error("Image Calculator",
                     "'Image1' and 'image2' must be stacks with the same\n"
                     "number of slices, or 'image2' must be a single image.")
            return None
        if create_window:                                       # :202-209
            raise NotTranscribed(
                "ImageCalculator.duplicateStack (ImageCalculator.java:310-347), which "
                "doStackOperation needs when createWindow is true — reachable through "
                "ImageCalculator.run(img1, img2, \"add create stack\") and through no "
                "menu path. It crops every slice, optionally converts each to float "
                "through the calibration table, rebuilds the dimensions, and re-wraps a "
                "CompositeImage with copyLuts; docs/wayfinder/image-calculator.md records "
                "that the 1040-row reference sweeps no option string that reaches it.")
        mode = self.get_blitter_mode()                           # :210
        win = img1.win                                           # :211
        if win is not None:                                      # :212-213
            WindowManager.set_current_image(img1)
        # `:214-215` is the batch-mode arm and `:216` is `Undo.reset()` — see the docstring.
        #
        # Note which image is selected here: `doStackOperation` reassigns `img1` to the
        # duplicate when `createWindow` is true (`:203-208`), so ij1 would front the *copy*.
        # That arm is refused above, so the only reachable reading is the original.
        #
        # `StackProcessor.copyBits(..)`, StackProcessor.java:194-206: `inc = nSlices/20`
        # floored to at least 1, a plain loop over the slices calling **each destination
        # processor's own** `copyBits`, a progress report every `inc` slices, and 1.0 on
        # the way out. The throttle is ij1's and it is reported rather than drawn — see
        # `ij.IJ.show_progress` on why the 90 ms rule lives downstream — so a 3-slice
        # stack reports at slices 1, 2, 3 and then 1.0, and a 100-slice one at every 5th.
        inc = max(size1 // 20, 1)                                # StackProcessor.java:195-196
        for n in range(1, size1 + 1):                            # :198
            c, z, t = img1.position_from_index(n)
            dst = img1.processor(c, z, t)
            if size2 == 1:                                       # :220-221 (ImageCalculator)
                src = img2.processor()
            else:                                                # :222-223
                c2, z2, t2 = img2.position_from_index(n)
                src = img2.processor(c2, z2, t2)
            # The return value is dropped, and that is `:230-232`'s doing rather than an
            # oversight: every slice's pixels were written in place, and the only thing a
            # returned `Plane` carries besides them is the range `setPixels` stored — which
            # this method either overwrites with `resetMinAndMax` or, for GRAY8, does not
            # write at all. Keeping the last slice's would be PyFiji's rule and not ij1's.
            image_processor.copy_bits(dst, src, 0, 0, mode)       # :202
            if n % inc == 0:                                     # :203
                IJ.show_progress(n / size1)
        IJ.show_progress(1.0)                                    # :205
        # **`getType()!=GRAY8` and not the processor's class**, so this test treats
        # `COLOR_256` differently from `doOperation:268-269`, which lumps the two together.
        # ij1's, and the GRAY8 arm does nothing at all rather than storing 0..255.
        if img1.image_type != GRAY8:                             # :230-232
            img1.reset_min_and_max()
        img1.repaint_window()                                    # :234 updateAndDraw
        return None                                              # :235 — img3 is null

    # -- the size rule ------------------------------------------------------
    def create_new_image(self, ip1, ip2):
        """ImageCalculator.createNewImage, ImageCalculator.java:278-288.

            int width = Math.min(ip1.getWidth(), ip2.getWidth());
            int height = Math.min(ip1.getHeight(), ip2.getHeight());
            ImageProcessor ip3 = ip1.createProcessor(width, height);
            if (floatResult && !(ip1 instanceof ColorProcessor)) {
                ip1 = ip1.convertToFloat();
                ip3 = ip3.convertToFloat();
            }
            ip3.insert(ip1, 0, 0);
            return ip3;

        **`min(width) x min(height)`, taken per axis and from both images.** Measured
        5x4 from an 8x6 and a 5x4 in *both* orders, which is what a result the size of
        either input alone would not have shown.

        **`ip3.insert(ip1, 0, 0)` is a blit and therefore a coercion.** It is
        `copyBits(.., COPY)` (`ImageProcessor.java:1703-1705`), so inserting `ip1` into a
        processor of `ip1`'s own type is an identity conversion and the line costs
        nothing — but the float arm above has already replaced both, so what is inserted
        is a *converted* `ip1` into a *converted* `ip3`, and the calibration table went
        with it.

        **The `ColorProcessor` exclusion is why an RGB `img1` never becomes float here**
        even under `32-bit`; `doOperation:266-267` is where that case is handled instead,
        and only when `ip2` is the RGB one.
        """
        width = min(ip1.width, ip2.width)                        # :279
        height = min(ip1.height, ip2.height)                     # :280
        ip3 = ip1.create_processor(width, height)                # :281
        if float_result and ip1.image_type != COLOR_RGB:         # :282
            ip1 = image_processor.convert_to_float(ip1)          # :283
            ip3 = image_processor.convert_to_float(ip3)          # :284
        return image_processor.insert(ip3, ip1, 0, 0)            # :286-287

    def get_blitter_mode(self) -> int:
        """`getBlitterMode`, ImageCalculator.java:290-308 — a 13-way `switch`.

        `int mode=0` is the initialiser (`:291`), so an operator outside 0..12 would give
        `Blitter.COPY` rather than an error. Unreachable: `get_operator` returns -1 or an
        index into a 13-element tuple, and -1 throws one line later.
        """
        return BLITTER_MODES[operator]

    # -- the range, which is one line of ij1 and two of bookkeeping ---------
    @staticmethod
    def _apply_range(imp, plane, reset):
        """Put the processor's display range back on the image it belongs to.

        Not a method of ij1's: there the processor *is* the range's home, so
        `resetMinAndMax` and `setPixels`' `setMinAndMax` need no write-back. PyFiji keeps
        the range on the `ImagePlus` (ADR 0007), so `:268-269`'s reset and the range
        `byte_processor.copy_bits`' `temporaryFloat` arm stores have to be carried across
        — and doing it in one named place is what keeps `do_operation` reading like `:238-276`.
        """
        if reset:                                                # :268-269
            imp.reset_min_and_max()
        elif plane.dmin is not None and plane.dmax is not None:
            imp.set_display_range(plane.dmin, plane.dmax)

#: `Menus.java:206`, and **the first row that computes new pixels from two images** (#86). A
#: `PlugIn` with `run(String arg)`, so ADR 0008's protocol fits and no `PlugInFilterRunner` is
#: needed. The props value is a bare class name, so `run("")` is the live path.
#:
#: A click with a **stack** in front raises by name: `calculate`'s menu arm asks `IJ.setupDialog`
#: for the *Process all N slices?* box, which belongs to `PlugInFilter`. Every other click, and
#: every `ImageCalculator.run(a, b, options)` call, is asserted against 1040 measured rows.
MENU_ROWS = {"Image Calculator...": ""}                   # Menus.java:206
MENU_COMMAND = ImageCalculator
