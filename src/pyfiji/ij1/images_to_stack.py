"""TRANSCRIPTION — ij/plugin/ImagesToStack.java, `Image > Stacks > Images to Stack`.

**Two image windows are open and the row still refuses, because the guard counts 2-D
images and not windows.** ADR 0014's precondition shows a blank `second` (16x16 8-bit)
and then the specimen, so `WindowManager.getIDList()` is length 2 on both reference
runs — and the specimen is a **stack**, 17 slices on a and 16 on b. `:62`'s
`imp.getStackSize()==1` is therefore true once and false once, `count` reaches 1, and
`:67`'s `count<2` is the arm both cells measured.

The prose `wins=2` in the committed precondition string is those two windows, and reading
it as *two images to stack* is the mistake this row is built to make. The class's own
sentence says which unit it counts: *"At least two open 2D images required."*

THE SENTENCE THE CELL DOES NOT CARRY, WHICH IS THE OTHER HALF OF THE EVIDENCE
============================================================================
`:67-73` builds its message in two pieces:

    if (count<2) {
        String msg = "";                                                     :68
        if (stackCount>1)                                                    :69
            msg = "\\n \\nUse the Image>Stacks>Tools>Concatenate\\ncommand to combine
                   stacks.";                                                 :70
        IJ.error("Images to Stack", "At least two open 2D images required."+msg);  :71
        return;                                                              :72
    }

and the measured log line is the first piece **with nothing after it**. So the cell does
not only say *fewer than two 2-D images*; it says *not more than one stack either*, which
is `stackCount==1`, which is the specimen and nothing else. A precondition that had opened
two stacks would have produced a strictly longer log line from the same refusal — the
absent suffix is the evidence that the second window was flat.

THE CELL
========
`docs/wayfinder/command-effects.tsv:182`, both specimens, 54 ms and 49 ms:

    outcome=THREW   wins=Results>Results|Log
    log=Images to Stack: At least two open 2D images required. \\n
    threw=java.lang.RuntimeException: Macro canceled

Two divergences ride on that line and neither is this class's. Both are already ruled in
`ij1/stack_maker.py`, whose row is the same shape one submenu over: PyFiji's log line is
`<<error>> <text>` where Fiji's is the text alone, and `Macro canceled` is a thrown
`RuntimeException` there and `macro.aborted()` here. The **title** is this class's own —
`IJ.error` is called with two arguments, so `title2` is `"Images to Stack"` and not the
app name `imagej-legacy` patches in, which is why this log line is the one place in the
group where Fiji's own text and ij1's source agree word for word.

**The log is the harness's arm and a click's arm is a dialog.** `IJ.error(String,String)`
logs only under `redirectErrorMessages` (`IJ.java:845-849`) and otherwise calls
`showMessage`, and `tools/command_effects.js:2333` sets that flag per command precisely so
a refusal arrives as text. PyFiji's `IJ.error` logs unconditionally — `ij1/ij.py`'s own
ruling, *"a dialog PyFiji cannot yet draw must not become a silently swallowed error"* —
so the row is `MENU_ROWS` by `gel_analyzer.py`'s rule that the declaration follows the arm
the reference measured.

WHAT THIS PORT REACHES
======================
All of it. `convert`, `find_min_max_size` and `exclude` are built over primitives this
package already had, and the dialog is `GenericDialog`'s built widgets. Three lines are
not transcribed and all three are the macro Recorder — `setSmartRecording` (`:96`) and the
`IJ.recording()`-guarded `recordCall` (`:130-131`) — which `ij1/duplicator.py` already
ruled on: *"the macro Recorder is fog on the map; `IJ.recording()` is false, so every one
is a guarded branch"*.

THE ARM BEHIND THE REFUSAL, WHICH IS NOT THE ONE THE STATICS DESCRIBE
=====================================================================
Had the specimen been flat, the reference would have reached `:87`'s dialog — and the
dismisser's options string would have left all three checkboxes **clear**, `Use titles as
labels` included, although `:20` initialises that static to `true`.
`GenericDialog.getNextBoolean` reads a bare key's *presence* and never a value
(`GenericDialog.java:1348-1350`), so an options string naming no key is the only spelling
of *every box off* and there is no `false` to write. The stack that click built would
therefore have had no slice labels and would have closed both sources.

That is the opposite of what reading `:20-24` suggests, and it is the shape
`stack_inserter.py` recorded from the other side: the always-on dismisser never *sees* a
dialog, so what it leaves behind is the macro fork's answer and not the widget's default.
`tests/test_images_to_stack.py` drives it rather than arguing it.

FIVE STATEMENTS OF THIS CLASS WORTH READING BEFORE ITS ARITHMETIC
=================================================================
* **`boolean scale = false;` (`:50`) is a local nothing reads.** The class decides between
  copying and scaling with `method`, and this flag survives from an older shape of the
  same decision. Named rather than written, for `stack_maker`'s reason: writing a Python
  statement to stand for a Java statement that does nothing would make the port agree with
  a branch ij1 does not have.
* **`Calibration cal = images[i].getCalibration();` (`:282`) is the second one**, one line
  above a statement that calls the same getter again and uses *that* result.
* **The filter's empty result does not return** (`:120-122`). `IJ.error` there is followed
  by no `return`, so the row falls through to `convert(images, 0)`, whose loop does not
  run, whose `stack.size()==0` answers null at `:229-230`, and whose caller then skips
  `show()`. A click that types a title filter matching nothing gets a notice and no window,
  by three separate statements rather than by the one that looks like it.
* **`images` is as long as the window list and keeps its tail.** `:59` sizes it to
  `wList.length` and `:63` fills only the flat images, so entries past `count` are null;
  `find_min_max_size` compacts in place through `:285` and every later reader is bounded by
  the count it returned. After a filter that matches nothing, `images[0]` is therefore
  still the pre-filter first image — which is why `:150`'s `images[0].getOriginalFileInfo()`
  cannot throw on the path `:120` reaches.
* **One `COLOR_256` image forces the whole stack to RGB, whatever the order.** `:261-262`
  assigns `stackType = rgb` unconditionally where every other type only ever raises it
  through `:267`'s `type>stackType`, and `rgb` is 33 — above 32. So an 8-bit indexed image
  beside a 32-bit float gives an RGB stack, and swapping the two gives the same answer by
  the other route.

ONE FIGURE IN ANOTHER MODULE THAT THIS CLASS CORRECTS
=====================================================
`ij1/calibration.py`'s `Calibration.equals` docstring said *"Four callers in ij1"* and
named `ScaleDialog:109`, `ImageProperties:195`, `Calibrator:196` and `FFTMath:154`.
`:283` is a **fifth** — the docstring is corrected in place — and it is the second of the
two that the docstring's own reading
separates: it asks whether two *different* images are calibrated alike, which is
`FFTMath`'s question and not the *"has the user changed anything"* question the other
three ask. `tests/test_images_to_stack.py` re-derives the count from `build/ij1src` rather
than trusting either sentence.
"""
from __future__ import annotations

import numpy as np

from pyfiji.ij1 import (image_plus, image_processor, image_stack, macro, rank_filters,
                        window_manager)
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import IJ

#: `:14` — `private static final int rgb = 33`. Not `ImagePlus.COLOR_RGB` (4) and not a bit
#: depth: a sentinel one above 32 so that `:267`'s `type>stackType` can never demote it.
RGB = 33

#: `:15`'s four method constants, and `:16`'s labels for them. The order is the Choice's.
COPY_CENTER, COPY_TOP_LEFT, SCALE_SMALL, SCALE_LARGE = 0, 1, 2, 3
METHODS = ("Copy (center)", "Copy (top-left)", "Scale (smallest)", "Scale (largest)")

#: `IJ.error`'s two arguments at `:71`, and the suffix `:70` adds only when more than one
#: of the open images is a stack. Held apart because the reference's log line is the first
#: without the second, and a single string would make that distinction unassertable.
ERROR_TITLE = "Images to Stack"
NOT_ENOUGH = "At least two open 2D images required."
CONCATENATE_HINT = ("\n \nUse the Image>Stacks>Tools>Concatenate\n"
                    "command to combine stacks.")

#: `:53`'s and `:82`'s messages — the one-argument `IJ.error`, so ij1 supplies the title.
NO_IMAGES = "No images are open."
NOT_SAME_SIZE = "Images are not all the same size"

#: `Integer.MAX_VALUE`, the floor `:254-256` start their three minima at. Spelled here
#: because `image_plus` has no such constant and `sys.maxsize` is the wrong number on a
#: 64-bit build — what is being transcribed is a Java `int`'s ceiling, not Python's.
INTEGER_MAX_VALUE = 2147483647

#: `:17-20`'s four statics, as module globals. They are the dialog's memory: a click writes
#: them back at `:125-128` unless a macro is running, which is `stack_inserter`'s
#: convention for an ij1 static that a dialog fills.
_static_method = COPY_CENTER
_static_bicubic = False
_static_keep = False
_static_titles_as_labels = True


def decode(hex_color, default_color):
    """`Colors.decode(String, Color)`, Colors.java:150-171 — `:111`'s parser.

        if (hexColor==null || hexColor.length()<2)
            return defaultColor;
        Color color = getColor(hexColor, null);  //for named colors
        if (color==null) {
            if (hexColor.startsWith("#")) hexColor = hexColor.substring(1);
            else if (hexColor.startsWith("0x")) hexColor = hexColor.substring(2);
            int len = hexColor.length();
            if (!(len==6 || len==8)) return defaultColor;
            boolean hasAlpha = len==8;
            try {
                int rgba = (int)Long.parseLong(hexColor, 16);
                color = new Color(rgba, hasAlpha);
            } catch (NumberFormatException e) { return defaultColor; }
        }
        return color;

    **The named half is `roi_defaults_dialog.get_color` and is read from there rather than
    respelled.** That function is already the transcription of `Colors.getColor`, whose own
    docstring records why it is a `contains` chain and not a lookup; a second copy here is
    the two-homes shape `CONTEXT.md` argues against. It is asked with `None` as the default
    — `:153`'s second argument — so an unnamed string falls through to the hex arms rather
    than being answered grey.

    **The eight-digit form's alpha has nowhere to go and is dropped, not refused.** A colour
    is an `(r, g, b)` triple in this package (`roi_defaults_dialog.AWT_COLORS`), and this
    row's one consumer is `image_processor.color_value`, which forces `0xFF000000` on the
    RGB arm and reduces the other three to a palette index — so no pixel this row writes
    could carry the alpha even if the triple did. Stated rather than silently narrowed: a
    caller that needs `Color.getAlpha()` needs a wider colour type first.

    **`(int)Long.parseLong(hexColor, 16)` and not `Integer.parseInt`**, so `"ffffffff"`
    parses and wraps to -1 rather than overflowing, which is the whole reason for the cast.
    Python's `int(s, 16)` is unbounded and the mask below is that cast.
    """
    from pyfiji.ij1.roi_defaults_dialog import get_color

    if hex_color is None or len(hex_color) < 2:                  # :151-152
        return default_color
    color = get_color(hex_color, None)                           # :153
    if color is None:                                            # :154
        if hex_color.startswith("#"):                            # :155
            hex_color = hex_color[1:]                            # :156
        elif hex_color.startswith("0x"):                         # :157
            hex_color = hex_color[2:]                            # :158
        length = len(hex_color)                                  # :159
        if not (length == 6 or length == 8):                     # :160
            return default_color                                 # :161
        try:
            rgba = int(hex_color, 16) & 0xFFFFFFFF               # :164
        except ValueError:                                       # :166
            return default_color                                 # :167
        color = ((rgba >> 16) & 0xFF, (rgba >> 8) & 0xFF, rgba & 0xFF)   # :165
    return color                                                 # :170


def run(images):
    """`static ImagePlus run(ImagePlus[])`, ImagesToStack.java:39-43 — the other door.

        ImagesToStack itos = new ImagesToStack();
        int count = itos.findMinMaxSize(images, images.length);
        return itos.convert(images, count);

    ij1's javadoc: *"Converts the images in 'images' to a stack, using the default settings
    ("copy center" and "titles as labels")."* It is a **static** overload of the instance
    `run(String)` that the menu row takes, which Python cannot spell as one name, so it is
    a module function and the PlugIn's `run` stays on the class.

    Three things the menu path does that this one does not: it never counts 2-D images, so
    the `count<2` refusal is unreachable here and a one-element array is legal; it never
    shows a dialog, so `filter` stays null and `exclude` is false for every title; and it
    never calls `show()`, so the caller owns the window. `Recorder.recordCall` at `:131`
    records exactly this call for a macro to replay.

    Nothing in PyFiji calls it yet. Transcribed because it is the class's public interface —
    `ij.plugin.Concatenator` and the drag-and-drop opener both reach ij1's — and because
    leaving it out would make `convert`'s `count` parameter look like an internal.
    """
    itos = ImagesToStack()                                       # :40
    count = itos.find_min_max_size(images, len(images))           # :41
    return itos.convert(images, count)                           # :42


class ImagesToStack:
    """ImagesToStack, ImagesToStack.java:13-294. `PlugIn`.

    ij1's own javadoc (`:12`): *"Implements the Image/Stacks/Images to Stack" command."* —
    the stray quote is ij1's.

    Its four remembered settings are statics (`:17-20`) and its fifteen working fields are
    not (`:21-35`), so what survives a click is the method, the two checkboxes and the
    label choice, and everything the sizes decided is computed again next time.
    """

    def __init__(self):
        self.method = COPY_CENTER                                # :21
        self.bicubic = False                                     # :22
        self.keep = False                                        # :23
        self.titles_as_labels = True                             # :24
        self.filter = None                                       # :25
        self.width = 0                                           # :26
        self.height = 0
        self.max_width = 0                                       # :27
        self.max_height = 0
        self.min_width = 0                                       # :28
        self.min_height = 0
        self.min_size = 0                                        # :29
        self.max_size = 0
        self.all_inverted_luts = False                           # :30
        self.cal2 = None                                         # :31
        self.stack_type = 0                                      # :32
        self.images = None                                       # :33
        self.name = "Stack"                                      # :34
        self.fill_color = None                                   # :35

    def run(self, arg):
        """run(String), ImagesToStack.java:45-47 — one statement.

        The parameter is declared and unused: `IJ_Props.txt`'s `stacks07` is a bare class
        name, so the argument is `""` on every click and there is no branch that reads it.
        """
        self.convert_images_to_stack()                           # :46

    def convert_images_to_stack(self):
        """convertImagesToStack(), ImagesToStack.java:49-144 — the refusal both cells took,
        and the ninety lines behind it.

        **Transcribed whole rather than stopped at `:72`.** The reference measured the
        second refusal and nothing after it, but every statement in front of it runs on a
        desktop with two flat images open, and the module docstring's reading of *why* the
        cell has no Concatenate suffix is a claim about `:69` that only a built `:57-66`
        can be asked about.

        `boolean scale = false;` (`:50`) is named in the module docstring and not written.
        """
        global _static_method, _static_bicubic, _static_keep, _static_titles_as_labels

        w_list = window_manager.WindowManager.get_id_list()      # :51
        if w_list is None:                                       # :52
            IJ.error(NO_IMAGES)                                  # :53
            return                                               # :54
        count = 0                                                # :57
        stack_count = 0                                          # :58
        self.images = [None] * len(w_list)                       # :59
        for i in range(len(w_list)):                             # :60
            imp = window_manager.WindowManager.get_image(w_list[i])   # :61
            if imp.stack_size() == 1:                            # :62
                self.images[count] = imp                         # :63
                count += 1
            else:
                stack_count += 1                                 # :65
        if count < 2:                                            # :67
            msg = ""                                             # :68
            if stack_count > 1:                                  # :69
                msg = CONCATENATE_HINT                           # :70
            IJ.error(ERROR_TITLE, NOT_ENOUGH + msg)              # :71
            return                                               # :72
        self.filter = None                                       # :75
        count = self.find_min_max_size(self.images, count)       # :76
        sizes_differ = (self.width != self.min_width
                        or self.height != self.min_height)       # :77
        show_dialog = True                                       # :78
        macro_options = macro.get_options()                      # :79
        if IJ.macro_running() and macro_options is None:         # :80
            if sizes_differ:                                     # :81
                IJ.error(NOT_SAME_SIZE)                          # :82
                return                                           # :83
            show_dialog = False                                  # :85
        if show_dialog:                                          # :87
            gd = GenericDialog("Images to Stack")                # :88
            if sizes_differ:                                     # :89
                msg = ("The " + str(count) + " images differ in size (smallest="
                       + str(self.min_width) + "x" + str(self.min_height)
                       + ",\nlargest=" + str(self.max_width) + "x" + str(self.max_height)
                       + "). They will be converted\nto a stack using the specified "
                       "method.")                                # :90-91
                gd.set_insets(0, 0, 5)                           # :92
                gd.add_message(msg)                              # :93
                gd.add_choice("Method:", list(METHODS), METHODS[_static_method])   # :94
            # `:96`'s `setSmartRecording(true)` is the Recorder's — see the module
            # docstring, and `duplicator.py`'s ruling that a guarded Recorder branch is
            # named rather than stubbed.
            gd.add_string_field("Name:", self.name, 12)          # :97
            gd.add_string_field("Title contains:", "", 12)       # :98
            gd.add_string_field("Fill color:", "", 12)           # :99
            if sizes_differ:                                     # :100
                gd.add_checkbox("Bicubic interpolation", _static_bicubic)      # :101
            gd.add_checkbox("Use titles as labels", _static_titles_as_labels)  # :102
            gd.add_checkbox("Keep source images", _static_keep)  # :103
            gd.show_dialog()                                     # :104
            if gd.was_canceled:                                  # :105
                return
            if sizes_differ:                                     # :106
                self.method = gd.get_next_choice_index()         # :107
            self.name = gd.get_next_string()                     # :108
            self.filter = gd.get_next_string()                   # :109
            fillc = gd.get_next_string()                         # :110
            self.fill_color = decode(fillc, None)                # :111
            if sizes_differ:                                     # :112
                self.bicubic = gd.get_next_boolean()             # :113
            self.titles_as_labels = gd.get_next_boolean()        # :114
            self.keep = gd.get_next_boolean()                    # :115
            if self.filter is not None and (self.filter == "" or self.filter == "*"):
                self.filter = None                               # :116-117
            if self.filter is not None:                          # :118
                count = self.find_min_max_size(self.images, count)   # :119
                if count == 0:                                   # :120
                    # **And no `return`** — see the module docstring. The row goes on to
                    # build an empty stack and `convert` answers null at `:229-230`.
                    IJ.error(ERROR_TITLE, 'None of the images have a title containing "'
                             + self.filter + '"')                # :121
            if not IJ.is_macro():                                # :124
                _static_method = self.method                     # :125
                _static_bicubic = self.bicubic                   # :126
                _static_keep = self.keep                         # :127
                _static_titles_as_labels = self.titles_as_labels  # :128
            # `:130-131` is `if (IJ.recording()) Recorder.recordCall(...)`, the Recorder
            # branch named above.
        else:
            self.keep = False                                    # :133
        if self.method == SCALE_SMALL:                           # :134
            self.width = self.min_width                          # :135
            self.height = self.min_height                        # :136
        elif self.method == SCALE_LARGE:                         # :137
            self.width = self.max_width                          # :138
            self.height = self.max_height                        # :139
        stack = self.convert(self.images, count)                 # :141
        if stack is not None:                                    # :142
            stack.show()                                         # :143

    def convert(self, images, count):
        """convert(ImagePlus[], int), ImagesToStack.java:146-244 — the stack itself.

        The local is called `stack` in `:141`'s caller and is an **`ImagePlus`**; the
        `ImageStack` this method fills is also called `stack`, at `:149`. Two different
        types under one name, one line apart in the two methods, and the caller's is the
        one `show()` is sent to.

        **`keep` decides whether the sources are mutated, and here it decides nothing.**
        `:177-178` and `:210-211` duplicate the processor before inverting it or before
        adding it to the stack, *"so the source is not changed"* — and the alternative in
        ij1 is a genuine in-place `ip.invert()` on an image that is about to be closed
        anyway (`:224-227`). ADR 0007's `Plane` is frozen and every `image_processor`
        function returns a new one, so the two arms produce the same pixels here and the
        `keep` test survives only where it is observable: whether the sources are closed.

        **The display range is computed over the pre-conversion processors** (`:156-157`,
        before `:170-175`'s switch) and applied only to a 16- or 32-bit result
        (`:232-233`). So a stack of 8-bit images promoted to 16-bit keeps the range ij1's
        `ShortProcessor` scans for itself, and the min/max this loop accumulated are
        discarded.
        """
        minimum = image_stack.DOUBLE_MAX                         # :147
        maximum = -image_stack.DOUBLE_MAX                        # :148
        stack = image_stack.Stack(self.width, self.height, None)  # :149
        fi = images[0].original_file_info()                      # :150
        if fi is not None and fi.directory is None:              # :151
            fi = None
        overlay = []                                             # :152
        for i in range(count):                                   # :153
            ip = images[i].processor()                           # :154
            inverted_lut = rank_filters.is_inverted_lut(ip)      # :155
            low, high = ip.range()
            if low < minimum:                                    # :156
                minimum = low
            if high > maximum:                                   # :157
                maximum = high
            label = images[i].title if self.titles_as_labels else None   # :158
            if label is None:                                    # :159
                label = images[i].get_prop("Slice_Label")        # :160
            if label is not None:                                # :161
                info = images[i].get_property("Info")            # :162
                if info is not None:                             # :163
                    label += "\n" + info
            if fi is not None:                                   # :165
                fi2 = images[i].original_file_info()             # :166
                if fi2 is not None and fi.directory != fi2.directory:   # :167
                    fi = None                                    # :168
            if self.stack_type == 16:                            # :171
                ip = image_processor.convert_to_short(ip, False)
            elif self.stack_type == 32:                          # :172
                ip = image_processor.convert_to_float(ip)
            elif self.stack_type == RGB:                         # :173
                ip = image_processor.convert_to_rgb(ip)
            # `default:` at `:174` — 8-bit and COLOR_256 pass through untouched.
            if inverted_lut and not self.all_inverted_luts:      # :176
                # `:177-178`'s `ip = ip.duplicate()` is what a frozen `Plane` makes
                # unnecessary; see the method docstring.
                ip = image_processor.process(ip, image_processor.INVERT, 0.0)   # :179
            if ip.width != self.width or ip.height != self.height:   # :181
                if self.method in (COPY_TOP_LEFT, COPY_CENTER):  # :183
                    # `:185-190`'s four constructors, which are `new <T>Processor(w,h)` and
                    # carry neither a colour model nor a range — not `createProcessor`,
                    # whose byte arm copies both.
                    ip2 = image_processor.Plane(
                        np.zeros((self.height, self.width),
                                 image_plus.DTYPE[_plane_type(self.stack_type)]),
                        _plane_type(self.stack_type))            # :186-189
                    if self.fill_color is not None:              # :191
                        value = image_processor.color_value(ip2, self.fill_color)  # :192
                        ip2 = image_processor.fill(
                            ip2, (0, 0, ip2.width, ip2.height), value)   # :193
                    xoff, yoff = 0, 0                            # :195
                    if self.method == COPY_CENTER:               # :196
                        xoff = (self.width - ip.width) // 2      # :197
                        yoff = (self.height - ip.height) // 2    # :198
                    ip2 = image_processor.insert(ip2, ip, xoff, yoff)   # :200
                    ip = ip2                                     # :201
                elif self.method in (SCALE_SMALL, SCALE_LARGE):  # :203
                    method = image_processor.set_interpolation_method(
                        image_processor.BICUBIC if self.bicubic
                        else image_processor.BILINEAR)           # :204
                    # `:205`'s `resetRoi` has no field to clear — ADR 0007's `Plane`
                    # carries no roi, which is why `resize` takes the rectangle instead.
                    ip = image_processor.resize(ip, self.width, self.height,
                                                method=method)   # :206
            else:
                # `:210-211`'s `keep` duplicate, again a no-op over a frozen `Plane`.
                overlay2 = images[i].overlay                     # :212
                if overlay2 is not None:                         # :213
                    for j in range(len(overlay2)):               # :214
                        roi = overlay2[j]                        # :215
                        roi.set_position(i + 1)                  # :216
                        overlay.append(roi.clone())              # :217
            stack.add_slice_processor(ip, label)                 # :221
            if i == 0 and inverted_lut and not self.all_inverted_luts:   # :222
                stack.palette = None                             # :223
            if not self.keep:                                    # :224
                images[i].changes = False                        # :225
                images[i].close()                                # :226
        if stack.size() == 0:                                    # :229
            return None                                          # :230
        imp = image_stack.image_of(self.name, stack)             # :231
        if self.stack_type == 16 or self.stack_type == 32:       # :232
            imp.set_display_range(minimum, maximum)              # :233
        if self.cal2 is not None:                                # :234
            imp.set_calibration(self.cal2)                       # :235
        if fi is not None:                                       # :236
            # **No clone, and that is ij1's — `fi` is `images[0]`'s own `FileInfo` object**
            # (`:150`), so these two writes go through to the first source image. It is
            # unobservable on the default path because `:224-226` has just closed that
            # image; with `Keep source images` ticked it is a live image whose recorded
            # file name is blanked and whose `nImages` becomes the new stack's depth.
            # `ij1/duplicator.py:1337` is the contrast — `Duplicator.java:2659` really does
            # call `fi.clone()`, and the two sites are one line of ij1 apart in shape.
            fi.file_name = ""                                    # :237
            fi.n_images = imp.stack_size()                       # :238
            # `setFileInfo` also clears `fi.pixels` and fires a SAVED listener for a file
            # info that had been written (`ImagePlus.java:916-925`). The clear is
            # transcribed; the listener is not, because `ImagePlus.notifyListeners` has no
            # registry here and `imageSaved` is written only by `ij.io.FileSaver`.
            fi.pixels = None                                     # ImagePlus.java:918
            imp.file_info = fi                                   # :239
        if len(overlay) > 0:                                     # :241
            imp.set_overlay(overlay)                             # :242
        return imp                                               # :243

    def find_min_max_size(self, images, count):
        """findMinMaxSize(ImagePlus[], int), ImagesToStack.java:246-288 — the sizes, the
        type, and the compaction, in one pass.

        It is called twice from `convertImagesToStack` — at `:76` with no filter and at
        `:119` with one — and the second call re-walks an array the first one already
        compacted, which is why `:285`'s `images[index++] = images[i]` is safe to run over
        its own output.

        **`minSize`/`maxSize` are areas, and `width`/`height` are independent maxima.** So
        `minWidth`/`minHeight` come from the *smallest-area* image as a pair, while
        `width`/`height` are the largest width and the largest height taken separately —
        a 100x1 beside a 1x100 gives a 100x100 target that neither image has, and
        `sizesDiffer` at `:77` is then true because 100 != 1.

        `cal2` is seeded from `images[0]` (`:251`) **before** the loop and therefore
        before `exclude` has dropped anything, so a filter that excludes the first image
        still takes its calibration as the one the others must match.

        `Calibration cal = images[i].getCalibration();` (`:282`) is a local nothing reads —
        `:283` calls the getter again. Named and not written, per the module docstring.
        """
        index = 0                                                # :247
        self.stack_type = 8                                      # :248
        self.width = 0                                           # :249
        self.height = 0                                          # :250
        self.cal2 = images[0].calibration                        # :251
        self.max_width = 0                                       # :252
        self.max_height = 0                                      # :253
        self.min_width = INTEGER_MAX_VALUE            # :254
        self.min_height = INTEGER_MAX_VALUE           # :255
        self.min_size = INTEGER_MAX_VALUE             # :256
        self.all_inverted_luts = True                            # :257
        self.max_size = 0                                        # :258
        for i in range(count):                                   # :259
            if self.exclude(images[i].title):                    # :260
                continue
            if images[i].image_type == image_plus.COLOR_256:     # :261
                self.stack_type = RGB                            # :262
            if not rank_filters.is_inverted_lut(images[i].processor()):   # :263
                self.all_inverted_luts = False                   # :264
            image_type = images[i].bit_depth()                   # :265
            if image_type == 24:                                 # :266
                image_type = RGB
            if image_type > self.stack_type:                     # :267
                self.stack_type = image_type
            w, h = images[i].width, images[i].height             # :268
            if w > self.width:                                   # :269
                self.width = w
            if h > self.height:                                  # :270
                self.height = h
            size = w * h                                         # :271
            if size < self.min_size:                             # :272
                self.min_size = size                             # :273
                self.min_width = w                               # :274
                self.min_height = h                              # :275
            if size > self.max_size:                             # :277
                self.max_size = size                             # :278
                self.max_width = w                               # :279
                self.max_height = h                              # :280
            if not images[i].calibration.equals(self.cal2):      # :283
                self.cal2 = None                                 # :284
            images[index] = images[i]                            # :285
            index += 1
        return index                                             # :287

    def exclude(self, title):
        """exclude(String), ImagesToStack.java:290-292 — `final`, and three terms.

            return filter!=null && title!=null && title.indexOf(filter)==-1;

        A **substring** test and not a glob, although the dialog's field is labelled
        *"Title contains:"* and `:116` reads `"*"` as *no filter at all* — so `*` is the
        one wildcard this row understands and it understands it by deleting it.
        """
        return (self.filter is not None and title is not None       # :291
                and title.find(self.filter) == -1)


def _plane_type(stack_type):
    """`:186-189`'s switch from this class's `stackType` to a processor type.

    ij1 picks a constructor per case and the four cases are 8, 16, 32 and `rgb`; PyFiji
    picks a dtype off `image_plus.DTYPE`, which is keyed by `ImagePlus`'s own type
    constants. `rgb` is 33 and `COLOR_RGB` is 4, so the two vocabularies meet here and
    nowhere else in this file.

    `COLOR_256` never reaches this: `:261-262` has already turned any indexed image's
    stack into `rgb`.
    """
    if stack_type == 16:
        return image_plus.GRAY16
    if stack_type == 32:
        return image_plus.GRAY32
    if stack_type == RGB:
        return image_plus.COLOR_RGB
    return image_plus.GRAY8


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers. `MENU_ROWS` and not `MENU_GAPS`, by `gel_analyzer.py`'s
#: rule that the declaration follows *the arm the reference measured* — and that arm is
#: `IJ.error`, which `ij1/ij.py` builds.
MENU_ROWS = {
    "Images to Stack": "",                                   # IJ_Props.txt stacks07
}
MENU_COMMAND = ImagesToStack
