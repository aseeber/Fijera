"""TRANSCRIPTION — ij/plugin/Thresholder.java, the two `Process ▸ Binary` rows and the class
`Image ▸ Lookup Tables ▸ Apply LUT` hands its work to.

**Three menu rows, two menus, one observable.** `Make Binary` (`arg=""`), `Convert to Mask`
(`arg="mask"`) and — through `lut_applier` — `Apply LUT` all end up here, and
[#146](https://github.com/aseeber/PyFiji/issues/146) is where that was found by deriving
`Apply LUT`'s recorded cells and discovering they are this class's.

`docs/wayfinder/command-effects.tsv`'s three rows carry six cells, and their agreement has a
shape worth stating exactly rather than rounding up: **`Make Binary` and `Convert to Mask` are
the same cell as each other on each specimen** — two strings, four cells — and `Apply LUT`
differs from both by the missing `undo` term on both specimens, plus `img.thr` on specimen A
alone. Across specimens nothing agrees, and could not: the pixel digest is the specimen's own.

WHICH ARMS ARE HERE
===================
The reference's two specimens are both **stacks with a threshold already set**, run under
macro options, so exactly one path through this class is measured and it is not the obvious
one:

    run(arg)          -> convert_stack             (both specimens are stacks, so never :45-47)
    convert_stack     -> the dialog, then apply_threshold(imp, one_slice=False)
    apply_threshold   -> the GRAY8 arm                      (specimen A, 8-bit)
                      -> apply_short_or_float_threshold     (specimen B, 16-bit)

Everything else refuses by name: `convert_stack_to_binary` (the `Calculate threshold for each
image` checkbox, which wants `ImageProcessor.setAutoThreshold(int,int)` — the **ISODATA2**
overload at `ImageProcessor.java:682-730`, which `:362-365` picks whenever the method name is
`"Default"`, and which is a different door from the `String` one
[#555](https://github.com/aseeber/PyFiji/issues/555) built for `Image ▸ Adjust ▸ Threshold...`),
`update_color_thresholded_image` (the RGB arm), `auto_threshold`, `create_mask`,
`item_state_changed`/`update_threshold` (the two dialog listeners), the `Create new stack`
branch, and the legacy `Make Binary` dialog that only a *click on a single image* reaches.

THE THREE THINGS A READER WOULD GET WRONG
=========================================

**1. `Prefs.blackBackground` is false for the length of the conversion, on an install where
it is true.** `:100` assigns the field from the dialog's fifth checkbox and `:139` puts the
old value back. Under macro options `getNextBoolean` discards the widget's default and reads
**false** ([#144](https://github.com/aseeber/PyFiji/issues/144)) — so the reference ran with
the field clear whatever `IJ_Prefs.txt` says, `:246`'s `!invertedLut && !Prefs.blackBackground`
is true, and the recorded LUT digest `256:6791bece` is the **inverting** ramp. Get this wrong
and the mask comes out with a grey ramp and nothing says why. `prefs.black_background()` is
the accessor that makes the bracket visible to every reader of the field.

**2. The same digest arrives by two different lines.** Specimen A gets it from
`ip.invertLut()` (`:247`) and specimen B from
`LookUpTable.createGrayscaleColorModel(!Prefs.blackBackground)` (`:319`) — one reverses the
palette in place, the other builds a descending ramp from scratch, and on 256 grey entries
those are the same 768 bytes.

**3. `undo=0` is `Undo.reset()` at `:123`, and it is the whole of what the `undo` key
measures on these rows.** `Make Binary` and `Convert to Mask` are plain `PlugIn`s, so nothing
puts the slot back and their cells read `undo=0`. `Apply LUT` goes through
`PlugInFilterRunner`, which **re-arms** it at `:116-118` — so its cell has no `undo` term at
all, because the slot ends where it started. The same work through two doors leaves the undo
slot differently, and that is a finding rather than noise.

WHAT THE CLICK PATH ADDS, WHICH THE CELLS CANNOT SEE
====================================================
`convert_stack` builds a real modal dialog — *Convert Stack to Binary*, two choices and five
checkboxes — and the reference disposed it under macro options. So **no cell here is evidence
for the click path**, which is [#144](https://github.com/aseeber/PyFiji/issues/144)'s ruling
with a worked specimen; `tests/test_thresholder.py` drives the clicked arm at the fixture
tier and says so. Two further forks live in this file and neither is measured: the statics at
`:57-64`/`:107-113` (a click remembers the dialog's answers, a macro does not) and the
`IJ.log` line at `:248`, which only a click can emit.
"""
from __future__ import annotations

import numpy as np

from pyfiji.ij1 import (auto_thresholder, byte_processor, composite_image,
                        gaussian_blur, ij as ij_module, image_plus,
                        image_processor, image_stack, image_statistics, lut,
                        macro, prefs, recorder, stack_processor,
                        type_converter, undo)
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import (COLOR_256, COLOR_RGB, GRAY8, GRAY16, GRAY32,
                                   NO_THRESHOLD)
from pyfiji.ij1.image_processor import NO_LUT_UPDATE, RED_LUT
from pyfiji.ij1.measurements import AREA, MEAN, MIN_MAX, MODE, STD_DEV
from pyfiji.ij1.shortfall import NotTranscribed

#: `:17-18` — the two choice lists, and the first is `AutoThresholder`'s own. `methods[0]` is
#: `"Default"`, which is what an unanswered dialog selects and what `convert_stack_to_binary`
#: then tests for by string.
METHODS = auto_thresholder.get_methods()
BACKGROUNDS = ("Default", "Dark", "Light")

#: `:32-36` — the five `static` fields a **click** reads at `:57-61` and writes back at
#: `:107-112`, so that the dialog reopens where the user left it. Module-level here for the
#: reason `ADR 0008` gives for `prefs`: a Java static is process state, and a per-instance
#: field would silently make every click a fresh one.
#:
#: **`_static_use_local` is declared `true`** (`:32`) where its instance twin at `:26` is also
#: true and the *macro* arm at `:69` forces false. So the checkbox a click sees is ticked by
#: default and the reference's run never was — one more way the two arms differ before either
#: reaches a pixel.
_static_use_local = True
_static_list_thresholds = False
_static_create_stack = False
_static_method = METHODS[0]
_static_background = BACKGROUNDS[0]

#: `:23-25` — three more statics, and these belong to the **legacy** dialog alone. They are
#: here rather than beside the refusal because `:166-167` shadows two of them with locals of
#: the same name, which is ij1's own bug-shaped detail: `fill1`/`fill2` inside
#: `applyThreshold` are locals initialised to `true`, so the statics the legacy dialog writes
#: at `:183-184` are read by nothing at all. `use_bw` is the one of the three that is really
#: used, at `:179` and `:185`.
_static_fill1 = True
_static_fill2 = True
_static_use_bw = True


def set_method(method: str) -> None:
    """setMethod, `:439-441` — a public static setter, for `ThresholdAdjuster`'s use."""
    global _static_method
    _static_method = method


def set_background(background: str) -> None:
    """setBackground, `:443-445`."""
    global _static_background
    _static_background = background


class Thresholder:
    """`ij.plugin.Thresholder`, `:15-467` — a `PlugIn`, an `ItemListener` and `Measurements`.

    The `Measurements` interface contributes constants and no behaviour. `ItemListener` is the
    dialog's two `Choice` widgets calling back into `item_state_changed`, which is refused —
    see there for what it would need.
    """

    def __init__(self):
        # `:19-38`, in declaration order. The instance fields, as against the statics above.
        self.min_threshold = 0.0                             # :19
        self.max_threshold = 0.0                             # :20
        self.auto_threshold = False                          # :21
        self.show_legacy_dialog = True                       # :22
        self.use_local = True                                # :26
        self.list_thresholds = False                         # :27
        self.create_stack = False                            # :28
        self.convert_to_mask = False                         # :29
        self.method = METHODS[0]                             # :30
        self.background = BACKGROUNDS[0]                     # :31
        self.imp = None                                      # :37
        #: `:38`'s `Vector choices`, the dialog's two `Choice` widgets. Permanently `None`
        #: here: `GenericDialog` publishes no widget list, so `:81`'s `gd.getChoices()` has
        #: nothing to answer and `item_state_changed` — which is what would read this — is
        #: refused. Kept as a field so the citation resolves.
        self.choices = None

    # ---------------------------------------------------------------- the door
    def run(self, arg):
        """run, `:40-51` — the three arguments, and the stack fork.

            convertToMask = arg.equals("mask");
            if (arg.equals("skip") || convertToMask) showLegacyDialog = false;
            ImagePlus imp = IJ.getImage();
            if (imp.getStackSize()==1) { Undo.setup(Undo.TRANSFORM, imp); applyThreshold(imp, false); }
            else convertStack(imp);
            IJ.showProgress(1.0);

        **Three arguments and two of them do the same thing here.** `"mask"` is
        `Convert to Mask` and `"skip"` is what `LutApplier` passes (`LutApplier.java:30`);
        both clear `show_legacy_dialog`, and only `"mask"` also sets `convert_to_mask` — which
        matters for a *single image*, because `apply_threshold`'s `:201-202` sets
        `convert_to_mask` itself on every path where the legacy dialog is skipped. So on a
        stack all three arguments produce one behaviour, which is why the three rows' cells
        agree.

        **The `stackSize()==1` arm is transcribed and no reference cell reaches it** — both
        specimens are stacks. `tests/test_thresholder.py` drives it at the fixture tier, and
        under a *click* it lands in the legacy dialog `apply_threshold` refuses; under
        `"mask"` or `"skip"` it runs.
        """
        self.convert_to_mask = arg == "mask"                 # :41
        if arg == "skip" or self.convert_to_mask:            # :42-43
            self.show_legacy_dialog = False
        imp = IJ.get_image()                                 # :44
        if imp.stack_size() == 1:                            # :45
            undo.Undo.setup(undo.TRANSFORM, imp)             # :46
            self.apply_threshold(imp, False)                 # :47
        else:
            self.convert_stack(imp)                          # :49
        IJ.show_progress(1.0)                                # :50

    # ---------------------------------------------------------------- the stack path
    def convert_stack(self, imp):
        """convertStack, `:53-149` — the dialog, the `blackBackground` bracket, the reset.

        The measured path, and it is worth reading as three phases. Before the dialog the
        instance fields are seeded — from the statics under a click, or forced to
        `use_local=False` under a macro (`:69`). The dialog is then built whole and read back
        field by field, which is where `Prefs.blackBackground` changes (`:100`). After the
        work, `:139` restores it and `:144-148` decides whether the image keeps a threshold.

        **`:144-146` is the line that does *not* fire, and knowing why is the point.**

            else if (thresholdSet) {
                if (imp.getProcessor().getLutUpdateMode()!=ImageProcessor.NO_LUT_UPDATE)
                    imp.getProcessor().resetThreshold();
                imp.updateAndDraw();
            }

        `apply_threshold` has just set `255-255` with `NO_LUT_UPDATE`, so the guard is false
        and the invisible mask threshold survives — which is what makes `img.thr=255-255` the
        recorded value on three of the four `Thresholder` cells. It is `PlugInFilterRunner`,
        not this method, that clears it on the fourth.

        NOT TRANSCRIBED, each named where it sits:

        * `:81-85` — the two `ItemListener` registrations on the choice widgets. They exist to
          re-run `update_threshold` live as a user changes the method, which is the refused
          display layer; a listener that cannot do its work is worse absent than stubbed.
        * ~~`:90-97` — three `setSmartRecording` calls around the two `getNextChoiceIndex`
          reads.~~ Wired.
        * `:103-106` — `imp.getStack().isVirtual()`, which forces `oneSlice=false` and
          `createStack=true`. ADR 0007's `PlaneSource` has a lazy shape and no `isVirtual`
          flag, and no PyFiji reader has needed one.
        """
        self.show_legacy_dialog = False                      # :54
        threshold_set = imp.is_threshold()                   # :55
        self.imp = imp                                       # :56
        if not IJ.is_macro():                                # :57-64
            self.method = _static_method
            self.background = _static_background
            self.use_local = _static_use_local
            self.list_thresholds = _static_list_thresholds
            self.create_stack = _static_create_stack
            if not threshold_set:                            # :63-64
                self.update_threshold(imp)
        else:
            # `:66-68` — a macro that said `slice` meant `only`, renamed so the checkbox's
            # own label matches. Both specimens' options are `path=…`, so the rewrite is
            # transcribed and unexercised.
            macro_options = macro.get_options()              # :66
            if macro_options is not None and "slice " in macro_options:   # :67
                macro.set_options(macro_options.replace("slice ", "only "))  # :68
            # **Unobservable, and #144 is why** — a mutation pass names it: the only reader of
            # this value is `:76`'s checkbox default, and `getNextBoolean` discards a
            # checkbox's default under macro options. `:98` then overwrites the field from the
            # dialog. So `True` here would behave identically, and the branch is macro-only.
            # Transcribed because it is ij1's line; named because no test can reach it.
            self.use_local = False                           # :69
        save_black_background = prefs.black_background()      # :71
        one_slice = False                                    # :72
        gd = GenericDialog("Convert Stack to Binary")         # :73
        gd.add_choice("Method:", METHODS, self.method)         # :74
        gd.add_choice("Background:", BACKGROUNDS, self.background)          # :75
        gd.add_checkbox("Calculate threshold for each image", self.use_local)   # :76
        gd.add_checkbox("Only convert current image", one_slice)             # :77
        gd.add_checkbox("Black background (of binary masks)",
                        prefs.black_background())            # :78
        gd.add_checkbox("List thresholds", self.list_thresholds)             # :79
        gd.add_checkbox("Create new stack", self.create_stack)               # :80
        # `:81-85` — `gd.getChoices()` and the two `addItemListener` calls. PyFiji's
        # `GenericDialog` publishes no widget list at all, so there is nothing to hand a
        # listener even if the listener's work were built; see `item_state_changed`.
        gd.show_dialog()                                     # :86
        if gd.was_canceled:                                  # :87-88
            return
        self.imp = None                                      # :89
        gd.set_smart_recording(self.method == "Default")     # :90
        index = gd.get_next_choice_index()                   # :91
        self.method = METHODS[index]                         # :92
        gd.set_smart_recording(False)                        # :93
        gd.set_smart_recording(self.background == "Default") # :94
        index = gd.get_next_choice_index()                   # :95
        self.background = BACKGROUNDS[index]                 # :96
        gd.set_smart_recording(False)                        # :97
        self.use_local = gd.get_next_boolean()               # :98
        one_slice = gd.get_next_boolean()                    # :99
        prefs.set_black_background(gd.get_next_boolean())     # :100
        self.list_thresholds = gd.get_next_boolean()          # :101
        self.create_stack = gd.get_next_boolean()             # :102
        if not IJ.is_macro():                                # :107-113
            _remember(self.method, self.background, self.use_local,
                      self.list_thresholds, self.create_stack)
        if one_slice:                                        # :114-122
            self.use_local = False                           # :115
            self.list_thresholds = False                     # :116
            self.create_stack = False                        # :117
            if imp.bit_depth() != 8:                         # :118-121
                # The doubled `if (oneSlice && …)` is ij1's; the outer test has already
                # passed, so this is the bit-depth half alone.
                IJ.error("Thresholder", "8-bit stack required to process a single slice.")
                return
        undo.Undo.reset()                                    # :123
        # `:124-126` read the threshold off the processor before anything moves. Both locals
        # are used only by the `createStack` branch below, so they are dead on the measured
        # path — kept because the *reads* are what say the values are pre-work ones.
        min_threshold = imp.min_threshold                    # :125
        max_threshold = imp.max_threshold                    # :126
        current_slice = imp.current_slice                    # :127
        if self.create_stack:                                # :128-134
            imp = imp.duplicate()                            # :129
            imp.set_title(imp.title.replace("DUP_", "MASK_"))   # :130
            if min_threshold != NO_THRESHOLD:                # :131-132
                imp.set_threshold(min_threshold, max_threshold, RED_LUT)
            imp.set_slice(current_slice)                     # :133
        if self.use_local:                                   # :135-136
            self.convert_stack_to_binary(imp)
        else:                                                # :137-138
            self.apply_threshold(imp, one_slice)
        prefs.set_black_background(save_black_background)     # :139
        if self.create_stack:                                # :140-143
            imp.set_slice(1)                                 # :141
            imp.show()                                       # :142
            imp.set_slice(current_slice)                     # :143
        elif threshold_set:                                  # :144-148
            if imp.lut_update_mode != NO_LUT_UPDATE:         # :145-146
                imp.reset_threshold()
            imp.repaint_window()                             # :147, updateAndDraw

    # ---------------------------------------------------------------- the work
    def apply_threshold(self, imp, one_slice):
        """applyThreshold, `:151-259` — the 8-bit arm, and the door to the 16/32-bit one.

        Six statements before any fork and each is observable:

            imp.deleteRoi();                       // :152 — `img.roi=none`
            ImageProcessor ip = imp.getProcessor();
            ip.resetBinaryThreshold();             // :154 — a *previous* mask's threshold
            int type = imp.getType();
            if (type==GRAY16 || type==GRAY32) { applyShortOrFloatThreshold(imp); return; }
            if (!imp.lock()) return;

        `:154`'s comment is ij1's own — *"remove any invisible threshold set by Make Binary or
        Convert to Mask"* — and it does nothing on either specimen, because a real threshold
        has `min != max`. It is the same call `PlugInFilterRunner` makes after the filter
        returns, and there it decides a cell.

        **The `showLegacyDialog` fork is the click/macro fork in its rawest form** (`:168-171`).
        `modernMacro` is *"there are options and they mention neither of the legacy
        checkboxes"*, so any scripted run skips the dialog and any click on a single image
        gets it. `convert_to_mask` is then forced true in the else (`:201-202`), which is why
        `Make Binary` and `Convert to Mask` are one behaviour on a stack.

        The table at `:232-239` is the whole of the arithmetic:

            lut[i] = (i>=minThreshold && i<=maxThreshold) ? (fill1?fcolor:i)
                                                          : (fill2?bcolor:i);

        with `fill1`/`fill2` **locals** initialised true (`:166-167`, shadowing the statics)
        and `fcolor=255, bcolor=0` from `:172`. So on every path that skips the legacy dialog
        the table is `255` inside the threshold and `0` outside it, and the `fill`
        alternatives are unreachable without the dialog.
        """
        imp.delete_roi()                                     # :152
        imp.reset_binary_threshold()                         # :154
        image_type = imp.image_type                          # :155
        if image_type in (GRAY16, GRAY32):                   # :156-159
            self.apply_short_or_float_threshold(imp)
            return
        if not imp.lock():                                   # :160
            return
        save_min_threshold = imp.min_threshold               # :161
        save_max_threshold = imp.max_threshold               # :162
        self.auto_threshold = save_min_threshold == NO_THRESHOLD            # :163
        fill1 = True                                         # :166, shadowing `_static_fill1`
        fill2 = True                                         # :167
        options = macro.get_options()                        # :168
        modern_macro = options is not None and not (         # :169
            "thresholded" in options or "remaining" in options)
        if self.auto_threshold or modern_macro or (          # :170-171
                IJ.macro_running() and options is None):
            self.show_legacy_dialog = False
        fcolor, bcolor = 255, 0                              # :172
        if self.show_legacy_dialog:                          # :174-200
            imp.unlock()
            raise NotTranscribed(
                "Thresholder.applyThreshold's legacy `Make Binary` dialog (:174-200) — "
                "three checkboxes, then Toolbar.getForegroundColor/getBackgroundColor read "
                "back through ip.setColor/drawPixel/getPixel on pixel (0,0), which is how "
                "ij1 resolves a Color to this image's own pixel value. Needs the toolbar's "
                "colour state (the map's toolbar mechanism) and ImageProcessor.drawPixel. "
                "Reached only by a click on a SINGLE image with no macro options: every "
                "stack goes through convertStack, which clears showLegacyDialog at :54, and "
                "`mask`/`skip` clear it at :43.")
        self.convert_to_mask = True                          # :202
        if image_type == COLOR_RGB:                          # :204-213
            imp.unlock()
            raise NotTranscribed(
                "Thresholder.applyThreshold's COLOR_RGB arm (:204-213) — "
                "updateColorThresholdedImage reads the image's `Mask` and `OriginalImage` "
                "properties, which ij1's colour thresholder puts there. See "
                "`update_color_thresholded_image`.")
        # `:214-215`'s `if (type!=GRAY8) convertToByte(imp)` cannot fire: GRAY16 and GRAY32
        # returned at :158, COLOR_RGB refused above, and COLOR_256 is GRAY8's twin here —
        # ij1's `getType()` answers COLOR_256 for an 8-bit image with a colour palette, and
        # `convertToByte` on it is a no-op scale of 0..255. See `convert_to_byte`.
        if image_type not in (GRAY8, image_plus.COLOR_256):
            self.convert_to_byte(imp)
        if self.auto_threshold:                              # :218-219
            imp.unlock()
            self.auto_threshold_of(imp.processor())
        else:                                                # :220-225
            if (IJ.recording() and not recorder.script_mode()  # :221
                    and (not IJ.is_macro() or recorder.record_in_macros)):
                recorder.record("//setThreshold",            # :222
                                int(save_min_threshold),
                                int(save_max_threshold))
            self.min_threshold = save_min_threshold          # :223
            self.max_threshold = save_max_threshold          # :224
        if self.convert_to_mask and imp.is_color_lut():      # :227-228
            imp.color_model = lut.grayscale()                # ip.getDefaultColorModel()
            imp.luts[0] = lut.grayscale()
        # **Also unobservable on every live path, and named for the same reason as `:69`.**
        # `:253-256` below sets `255-255` unconditionally while `fill1`, `fill2` and the colour
        # pair are what the else-arm at `:201-202` makes them, so whatever this clears is
        # written back four lines later. The only way to reach a run where it matters is through
        # the legacy dialog, which is refused. A mutation pass survives here and should.
        imp.reset_threshold()                                # :229
        # `:231`'s `IJ.debugMode` log line is a named absence; `IJ.debugMode` has no writer
        # in PyFiji and ij1's is `Edit ▸ Options ▸ Misc...`.
        table = _mask_table(self.min_threshold, self.max_threshold, fcolor, bcolor)   # :232-239
        if imp.stack_size() > 1 and not one_slice:           # :240-241
            stack_processor.StackProcessor(
                image_stack.stack_of(imp), imp.processor()).apply_table(table)
        else:                                                # :242-243
            plane = imp.plane()
            plane[...] = byte_processor.apply_table(plane, table)
        if self.convert_to_mask and not one_slice:           # :244-252
            inverted_lut = imp.is_inverted_lut()             # :245
            black_background = prefs.black_background()
            if ((inverted_lut and black_background)          # :246
                    or (not inverted_lut and not black_background)):
                inverted = image_processor.invert_lut(imp.luts[0])          # :247
                imp.luts[0] = inverted
                imp.color_model = inverted
                # `:248-249` logs *"Black background not set in Process>Binary>Options;
                # inverting LUT"* under `!IJ.isMacro() && ThresholdAdjuster.isDarkBackground()`
                # — a named absence twice over: there is no Log window and no
                # `ThresholdAdjuster`. It is a **click-only** line, which is one of the two
                # forks #144 is owed here.
        if fill1 and fill2 and (                             # :253-256
                (fcolor == 0 and bcolor == 255) or (fcolor == 255 and bcolor == 0)):
            imp.set_threshold(fcolor, fcolor, NO_LUT_UPDATE)  # :254
        imp.repaint_window()                                 # :257, updateAndRepaintWindow
        imp.unlock()                                         # :258

    def apply_short_or_float_threshold(self, imp):
        """applyShortOrFloatThreshold, `:279-331` — **a new stack of `ByteProcessor`s**.

            for (int i=1; i<=nSlices; i++) {
                ip1 = stack1.getProcessor(i);
                ip2 = new ByteProcessor(width, height);
                for (int j=0; j<size; j++) {
                    value = ip1.getf(j);
                    ip2.set(j, (value>=t1 && value<=t2) ? 255 : 0);
                }
                stack2.addSlice(label, ip2);
            }
            imp.setStack(null, stack2);

        **The comparison is on `float`, both sides.** `ip.getf(j)` widens a 16-bit sample to
        `float` and `t1`/`t2` are `(float)ip.getMinThreshold()`, so a threshold that is not
        exactly representable as a `float32` is rounded *before* the comparison. Both of the
        reference's bounds (`61259`, `62009`) are integers below 2^24 and so exact; the cast
        is reproduced rather than tidied because the row it would move is a 32-bit one.

        `imp.setStack(null, stack2)` is what replaces the 16-bit store with an 8-bit one, and
        it is the line the `img.thr` finding turns on: a `PlugInFilterRunner` holding the
        *old* processor is now holding something detached from the image. See
        `plugin_filter_runner.PlugInFilterRunner._one_slice`.

        All branches of `applyShortOrFloatThreshold` (`:279-331`) are transcribed, including
        `:292-299`'s auto-threshold arm (`t1==NO_THRESHOLD`) and `:321-326`'s composite
        postlude (`setMode(GRAYSCALE)`, `resetDisplayRanges`, `updateAndDraw`).
        """
        if not imp.lock():                                   # :280
            return
        nT, nZ, nC, height, width = imp.planes.shape
        n_slices = imp.stack_size()                          # :286
        t1 = np.float32(imp.min_threshold)                   # :290
        t2 = np.float32(imp.max_threshold)                   # :291
        if t1 == NO_THRESHOLD:                               # :292-299
            ip = imp.processor()
            min_val, max_val = ip.range()                    # :293-294
            ip_byte = image_processor.convert_to_byte(ip, True)      # :295
            self.auto_threshold_of(ip_byte)                  # :296
            t1 = np.float32(min_val + (max_val - min_val) * (self.min_threshold / 255.0))   # :297
            t2 = np.float32(min_val + (max_val - min_val) * (self.max_threshold / 255.0))   # :298
        IJ.show_status("Converting to mask")                 # :302
        out = np.empty((nT, nZ, nC, height, width), np.uint8)
        index = 0
        for t in range(nT):                                  # :303, in stack order
            for z in range(nZ):
                for c in range(nC):
                    index += 1
                    IJ.show_progress_index(index, n_slices)   # :304
                    values = imp.planes.plane(t, z, c).astype(np.float32)    # :309, getf
                    out[t, z, c] = np.where(                 # :310-313
                        (values >= t1) & (values <= t2), 255, 0)
        # `:315`'s `stack2.addSlice(label, ip2)` carries each slice's label across, which
        # `set_stack` preserves by leaving `slice_labels` alone — the labels are the image's
        # here rather than the stack object's (ADR 0007).
        imp.set_stack(None, image_plus.ArrayPlanes(out), GRAY8)             # :317
        # `:318-320` — `stack.setColorModel(createGrayscaleColorModel(!Prefs.blackBackground))`
        # and a second `setStack`. `!blackBackground` is `invert`, so with the field clear this
        # is the **descending** ramp: the same 768 bytes `invert_lut` produces on the 8-bit arm,
        # by a different route. Both stores are written for `is_inverted_lut`'s and the TIFF
        # writer's sake (ADR 0007 §2).
        ramp = lut.inverting() if not prefs.black_background() else lut.grayscale()
        imp.luts[0] = ramp
        imp.color_model = ramp
        # **And that assignment is also what puts the display range back to 0..255**, which is
        # worth a sentence because the obvious thing to write here is a second line doing it
        # explicitly — `image_converter._reset_byte_range` is one, for a path that needs it.
        # This one does not: a fresh `Lut` carries no range, and `ImagePlus.display_range`'s
        # unset fallback for an 8-bit image *is* `ByteProcessor.java:20`'s `int min=0, max=255`
        # field initialiser. So the cells' `img.dmin=0; img.dmax=255` after a 16-bit input at
        # 60000..65535 comes from the same rule ij1 gets it from, spelled once. A mutation pass
        # is what found the explicit version to be dead — two spellings of one rule, and the
        # redundant one was the one that looked load-bearing.
        if imp.composite:                                    # :321-326
            composite_image.set_mode(imp, composite_image.GRAYSCALE)   # :323
            composite_image.reset_display_ranges(imp)        # :324
            imp.update_and_draw()                            # :325
        imp.set_threshold(255, 255, NO_LUT_UPDATE)           # :327
        IJ.show_status("")                                   # :329
        imp.unlock()                                         # :330

    def convert_stack_to_binary(self, imp):
        """convertStackToBinary, `:333-397` — the `Calculate threshold for each image` arm.

        Converts non-8-bit stacks slice by slice with per-slice `resetMinAndMax` and
        `convertToByte(true)`, computes per-slice auto-thresholds (`ISODATA2` when both choices
        are `"Default"`, otherwise `AutoThresholder` with `addOne=False`), applies the 256-entry
        binary table in place, and installs the grayscale/inverted color model.
        """
        n_slices = imp.stack_size()                          # :334
        min_values = [0.0] * n_slices if self.list_thresholds else None   # :335
        max_values = [0.0] * n_slices if self.list_thresholds else None   # :336
        bit_depth = imp.bit_depth()                          # :337
        if bit_depth != 8:                                   # :338-354
            IJ.show_status("Converting to byte")             # :339
            stack1 = image_stack.stack_of(imp)               # :340
            stack2 = image_stack.Stack(imp.width, imp.height, None)   # :341
            for i in range(1, n_slices + 1):                 # :342-352
                IJ.show_progress_index(i, n_slices)          # :343
                label = stack1.get_slice_label(i)            # :344
                ip = image_processor.reset_min_and_max(stack1.get_processor(i))   # :345-346
                if self.list_thresholds:                     # :347-350
                    min_values[i - 1], max_values[i - 1] = ip.range()
                stack2.add_slice_processor(
                    type_converter.convert_to_byte(ip, True), label)   # :351
            image_stack.set_stack(imp, stack2)               # :353
        stack = image_stack.stack_of(imp)                    # :355
        IJ.show_status("Auto-thresholding")                  # :356
        if self.list_thresholds:                             # :357-358
            IJ.log(f"Thresholding method: {self.method}")
        for i in range(1, n_slices + 1):                     # :359-386
            IJ.show_progress_index(i, n_slices)              # :360
            ip = stack.get_processor(i)                      # :361
            if self.method == "Default" and self.background == "Default":   # :362-363
                lower, upper = _isodata2_bounds(ip)
                self.min_threshold, self.max_threshold = _clamp_byte_bounds(lower, upper)
            else:                                            # :364-365
                lower, upper = _named_auto_bounds(
                    ip, self.method, self.background != "Light")
                self.min_threshold, self.max_threshold = _clamp_byte_bounds(lower, upper)
            if self.list_thresholds:                         # :368-377
                t1 = self.min_threshold                      # :369
                t2 = self.max_threshold                      # :370
                if bit_depth != 8:                           # :371-374
                    t1 = min_values[i - 1] + (t1 / 255.0) * (max_values[i - 1] - min_values[i - 1])
                    t2 = min_values[i - 1] + (t2 / 255.0) * (max_values[i - 1] - min_values[i - 1])
                digits = 2 if bit_depth == 32 else 0         # :375
                IJ.log(f"  {i}: {ij_module.d2s(t1, digits)}-{ij_module.d2s(t2, digits)}")   # :376
            table = _mask_table(self.min_threshold, self.max_threshold, 255, 0)   # :378-384
            ip.pixels[...] = byte_processor.apply_table(ip.pixels, table)   # :385
        ramp = lut.inverting() if not prefs.black_background() else lut.grayscale()   # :387
        stack.palette = ramp.palette
        image_stack.set_stack(imp, stack)                    # :388
        imp.luts[0] = ramp
        imp.color_model = ramp
        imp.set_threshold(255, 255, NO_LUT_UPDATE)           # :389
        if imp.composite:                                    # :390-395
            composite_image.set_mode(imp, composite_image.GRAYSCALE)   # :392
            composite_image.reset_display_ranges(imp)        # :393
            imp.update_and_draw()                            # :394
        IJ.show_status("")                                   # :396

    # ---------------------------------------------------------------- the refused arms
    def update_color_thresholded_image(self, imp):
        """updateColorThresholdedImage, `:261-277` — **refused**: the colour thresholder's
        hand-off.

        Reads two image *properties* ij1's `Color Threshold` plugin leaves behind — a `Mask`
        `ByteProcessor` and an `OriginalImage` `ImagePlus` — and swaps the RGB pixels back in
        before treating the mask as the image. PyFiji has the property map
        (`ImagePlus.properties`) and neither producer, so the two `get`s would answer `None`
        and this method would return `null` on every call: ij1's own no-op path, reached for
        the wrong reason. That is the shape ADR 0018 calls a refusal rather than a stub.
        """
        raise NotTranscribed(
            f"Thresholder.updateColorThresholdedImage (:261-277) — wants the `Mask` and "
            f"`OriginalImage` properties ij1's Color Threshold plugin sets; "
            f"{imp.title!r} has neither, and nothing in PyFiji writes them. Its RGB arm "
            f"(applyThreshold :204-213) is refused with it.")

    def convert_to_byte(self, imp):
        """convertToByte, `:399-415` — per-slice `setMinAndMax(0, 255)` and `convertToByte(true)`."""
        current_slice = imp.current_slice                    # :401
        stack1 = image_stack.stack_of(imp)                   # :402
        stack2 = image_stack.Stack(imp.width, imp.height, None, palette=stack1.palette)   # :403
        n_slices = imp.stack_size()                          # :404
        for i in range(1, n_slices + 1):                     # :406-411
            label = stack1.get_slice_label(i)                # :407
            ip = stack1.get_processor(i)                     # :408
            if ip.image_type != COLOR_RGB:                   # :409 (`ColorProcessor` 0..255 is identity)
                ip = image_processor.set_min_and_max(ip, 0, 255)
            stack2.add_slice_processor(
                type_converter.convert_to_byte(ip, True), label)   # :410
        image_stack.set_stack(imp, stack2)                   # :412
        imp.set_slice(current_slice)                         # :413
        imp.set_calibration(imp.calibration)                 # :414

    @staticmethod
    def create_mask(imp):
        """createMask, `:423-430` — rasterises the image's threshold into an 8-bit 0/255 `Plane`."""
        if imp.image_type == COLOR_RGB:                      # :425-426
            raise ValueError("Non-RGB image requires")
        if imp.min_threshold == NO_THRESHOLD:                # :427-428
            raise ValueError("Image must be thresholded")
        plane = imp.processor()                              # :424
        if imp.image_type == GRAY32:                         # :429, FloatProcessor.createMask
            t1 = np.float32(imp.min_threshold)
            t2 = np.float32(imp.max_threshold)
            data = np.asarray(plane.pixels, dtype=np.float32)
        else:                                                # ByteProcessor/ShortProcessor.createMask
            t1 = image_plus.java_int_cast(imp.min_threshold)
            t2 = image_plus.java_int_cast(imp.max_threshold)
            data = np.asarray(plane.pixels)
        mask = np.where((data >= t1) & (data <= t2), np.uint8(255), np.uint8(0))
        return image_processor.Plane(mask, GRAY8)

    def auto_threshold_of(self, ip):
        """autoThreshold, `:432-437` — `setAutoThreshold(ISODATA2, NO_LUT_UPDATE)` on a `Plane`.

        Named `auto_threshold_of` because `auto_threshold` is already the instance *field* at
        `:21`; ij1 can have both and Python cannot.
        """
        if ip.image_type == COLOR_RGB:                       # ImageProcessor.java:685-686
            return
        if ip.image_type not in (GRAY8, COLOR_256):          # ImageProcessor.java:687-696
            ip_reset = image_processor.reset_min_and_max(ip)
            ip_byte = type_converter.convert_to_byte(ip_reset, True)
            lower, upper = _isodata2_bounds(ip_byte)
            lower, upper = _scale_threshold_for_plane(ip_reset, lower, upper)
        else:
            lower, upper = _isodata2_bounds(ip)
            lower, upper = _clamp_byte_bounds(lower, upper)
        self.min_threshold = lower                           # :434
        self.max_threshold = upper                           # :435

    def item_state_changed(self, choice_index, selected_item):
        """itemStateChanged, `:447-456` — **refused**: the dialog's live re-thresholding.

        A `Choice` changed, so re-run `update_threshold` and repaint. `if (imp==null) return`
        at `:448-449` is ij1's own guard against the listener firing after `:89` cleared the
        field, and it is transcribed here so that a reader sees the refusal is about the
        *work*, not about the wiring: `convert_stack` never registers the listener
        (`:81-85`), so nothing can call this today.
        """
        if self.imp is None:                                 # :448-449
            return
        raise NotTranscribed(
            f"Thresholder.itemStateChanged (:447-456) — choice {choice_index} became "
            f"{selected_item!r}, which re-runs updateThreshold on the live image. See "
            f"`update_threshold`; convert_stack does not register the listener.")

    def update_threshold(self, imp):
        """updateThreshold, `:458-465` — `setAutoThreshold(..., RED_LUT)` and `updateAndDraw`."""
        if imp.image_type != COLOR_RGB:
            if self.method == "Default" and self.background == "Default":   # :460-461
                rect, mask = _roi_and_mask(imp)
                if imp.image_type not in (GRAY8, COLOR_256):
                    imp.reset_min_and_max()
                    ip_byte = type_converter.convert_to_byte(imp.processor(), True)
                    lower, upper = _isodata2_bounds(ip_byte, rect=rect, mask=mask)
                else:
                    lower, upper = _isodata2_bounds(imp.processor(), rect=rect, mask=mask)
                imp.scale_and_set_threshold(lower, upper, RED_LUT)
            else:                                            # :462-463
                imp._auto_threshold(
                    self.method, self.background != "Light", RED_LUT,
                    no_reset=False, histogram16=False, add_one=False)
        imp.update_and_draw()                                # :464


def _roi_and_mask(imp):
    """Extract `(rect, mask)` matching `ImagePlus.auto_threshold_from_options`."""
    from pyfiji.ij1 import plugin_filter_runner

    rect = None
    roi2 = imp.roi
    if roi2 is not None and roi2.is_area():
        rect = roi2.bounds_rect()
    mask = plugin_filter_runner.mask_of(imp)
    return rect, mask


def _clamp_byte_bounds(lower: float, upper: float) -> tuple[float, float]:
    """`ByteProcessor.setThreshold`, ByteProcessor.java:480-486 — clamp to 0..255."""
    if lower < 0.0 and lower != NO_THRESHOLD:                # :483
        lower = 0.0
    if upper > 255.0:                                        # :484-485
        upper = 255.0
    return float(lower), float(upper)


def _scale_threshold_for_plane(plane, lower: float, upper: float) -> tuple[float, float]:
    """`ImageProcessor.scaleAndSetThreshold`, ImageProcessor.java:752-774, without mutation."""
    bit_depth = plane.bit_depth                              # :753
    if bit_depth != 8 and lower != NO_THRESHOLD:             # :754
        minimum, maximum = plane.range()                     # :755-756
        if maximum > minimum:                                # :757
            if lower == 0.0:                                 # :758-760
                if bit_depth == 32:
                    lower = min(minimum, -1e30)
            else:                                            # :761-762
                lower = minimum + (lower / 255.0) * (maximum - minimum)
            if upper == 255.0:                               # :763-768
                if bit_depth == 16:
                    upper = 65535.0
                elif bit_depth == 32:
                    upper = max(maximum, 1e30)
            else:                                            # :769-770
                upper = minimum + (upper / 255.0) * (maximum - minimum)
        else:                                                # :771-772
            lower = upper = minimum
    if bit_depth == 16:                                      # ShortProcessor.java:1134-1161
        lower = min(65535.0, max(0.0, float(lower)))
        upper = min(65535.0, max(0.0, float(upper)))
        return float(image_plus.java_round(lower)), float(image_plus.java_round(upper))
    if bit_depth == 32:                                      # FloatProcessor.java:1089-1090
        return float(lower), float(upper)
    return _clamp_byte_bounds(lower, upper)


def _named_auto_bounds(plane, method: str, dark_background: bool) -> tuple[float, float]:
    """`ImageProcessor.setAutoThreshold(String, boolean, int)` on an 8-bit `Plane`,
    ImageProcessor.java:631-676, with `addOne=False`.
    """
    stats = image_statistics.get_statistics(                 # :648
        plane, AREA + MEAN + MODE + STD_DEV + MIN_MAX)
    histogram = [int(v) for v in stats.histogram]            # :651
    threshold = auto_thresholder.get_threshold(              # :654
        method, histogram, subtract_one=False)
    inverted = (plane.palette is not None
                and lut.Lut(plane.palette).is_inverted())
    if dark_background:                                      # :659-663
        if inverted:
            return 0.0, float(threshold)
        return float(threshold), 255.0
    if inverted:                                             # :664-669
        return float(threshold), 255.0
    return 0.0, float(threshold)


def _isodata2_bounds(plane, rect=None, mask=None) -> tuple[float, float]:
    """`ImageProcessor.setAutoThreshold(int, int)` for `ISODATA2`, ImageProcessor.java:682-745."""
    stats = image_statistics.get_statistics(                 # :697
        plane, AREA + MEAN + MODE + STD_DEV + MIN_MAX, None, rect, mask)
    histogram = [int(v) for v in stats.histogram]            # :698
    original_mode_count = histogram[stats.mode]              # :699
    max_count2 = 0                                           # :701
    for i in range(stats.n_bins):                            # :702-705
        if histogram[i] > max_count2 and i != stats.mode:
            max_count2 = histogram[i]
    hmax = stats.max_count                                   # :706
    if hmax > max_count2 * 2 and max_count2 != 0:            # :707-710
        hmax = int(max_count2 * 1.5)
        histogram[stats.mode] = hmax
    threshold = _get_isodata_threshold(histogram)            # :712
    histogram[stats.mode] = original_mode_count              # :713
    hist = np.array(histogram, dtype=np.float32).reshape(1, 256)   # :714-716
    gb = gaussian_blur.GaussianBlur()                        # :718
    gb.show_progress(False)
    gb.blur_1_direction(hist, 2.0, 0.01, True, 0, (0, 0, 256, 1))  # :719
    max_count = np.float32(0.0)                              # :720
    total = np.float32(0.0)
    mode = 0                                                 # :721
    flat = hist[0]
    for i in range(256):                                     # :722-729
        count = flat[i]
        total = np.float32(total + count)
        if count > max_count:
            max_count = count
            mode = i
    avg = float(total) / 256.0                               # :730
    inverted = (plane.palette is not None
                and lut.Lut(plane.palette).is_inverted())
    if avg != 0.0 and float(max_count) / avg > 1.5:          # :732
        if (stats.max - mode) > (mode - stats.min):          # :733
            return float(threshold), 255.0                   # :734
        return 0.0, float(threshold)                         # :736
    if inverted:                                             # :738
        return float(threshold), 255.0                       # :739
    return 0.0, float(threshold)                             # :741


def _get_isodata_threshold(histogram: list[int]) -> int:
    """`ImageProcessor.getAutoThreshold(int[])`, ImageProcessor.java:2590-2630."""
    max_value = len(histogram) - 1                           # :2592
    count0 = histogram[0]                                    # :2595
    histogram[0] = 0                                         # :2596
    count_max = histogram[max_value]                         # :2597
    histogram[max_value] = 0                                 # :2598
    min_bin = 0                                              # :2599
    while histogram[min_bin] == 0 and min_bin < max_value:   # :2600-2601
        min_bin += 1
    max_bin = max_value                                      # :2602
    while histogram[max_bin] == 0 and max_bin > 0:           # :2603-2604
        max_bin -= 1
    if min_bin >= max_bin:                                   # :2605-2609
        histogram[0] = count0
        histogram[max_value] = count_max
        return len(histogram) // 2

    moving_index = min_bin                                   # :2611
    while True:                                              # :2613-2625
        sum1 = sum2 = sum3 = sum4 = 0.0                      # :2614
        for i in range(min_bin, moving_index + 1):           # :2615-2618
            sum1 += float(i) * histogram[i]
            sum2 += histogram[i]
        for i in range(moving_index + 1, max_bin + 1):       # :2619-2622
            sum3 += float(i) * histogram[i]
            sum4 += histogram[i]
        result = (sum1 / sum2 + sum3 / sum4) / 2.0           # :2623
        moving_index += 1                                    # :2624
        if not ((moving_index + 1) <= result and moving_index < max_bin - 1):   # :2625
            break

    histogram[0] = count0                                    # :2627
    histogram[max_value] = count_max
    return image_plus.java_round(result)                     # :2628


def _remember(method, background, use_local, list_thresholds, create_stack):
    """`:108-112` — the five statics a click writes back, in one place.

    A helper rather than five `global` statements inside `convert_stack`, so the assignment
    block reads as the one thing ij1 does there and the `global` declarations do not compete
    with the transcription for a reader's attention.
    """
    global _static_method, _static_background, _static_use_local
    global _static_list_thresholds, _static_create_stack
    _static_method = method
    _static_background = background
    _static_use_local = use_local
    _static_list_thresholds = list_thresholds
    _static_create_stack = create_stack


def _mask_table(min_threshold, max_threshold, fcolor, bcolor):
    """`:232-239` — the 256-entry table, with `fill1` and `fill2` both true.

        for (int i=0; i<256; i++) {
            if (i>=minThreshold && i<=maxThreshold) lut[i] = fill1?fcolor:(byte)i;
            else                                    lut[i] = fill2?bcolor:(byte)i;
        }

    **The comparison is `int i` against a `double` threshold**, so a fractional bound
    widens rather than truncating: `51.5` excludes 51 and includes 52. Both specimens'
    bounds are whole numbers, and reproducing the widening costs one `float` and keeps the
    rule true for a threshold a dialog set.

    The `fill1`/`fill2` false arms are `(byte)i` — the identity — and are unreachable without
    the legacy dialog, so they are not built: this function takes the two colours and not the
    two flags, which is the honest signature for the one combination that runs.
    """
    values = np.arange(256)
    inside = (values >= float(min_threshold)) & (values <= float(max_threshold))
    return np.where(inside, fcolor, bcolor).astype(np.int32)


#: `Menus.java`'s two `Process ▸ Binary` rows, and the argument each carries in
#: `IJ_Props.txt`. `Apply LUT` is **not** here — it is `lut_applier`'s row, registered by that
#: module, because the label names `ij.plugin.filter.LutApplier` and a module declares the rows
#: its own class answers (`executer.ROW_DECLARATIONS`). That the two files then produce one
#: observable is #146's finding and not a registration.
MENU_ROWS = {
    "Make Binary": "",
    "Convert to Mask": "mask",
}
MENU_COMMAND = Thresholder

#: Both of `MENU_ROWS`, and the declaration is required because there are two
#: (`executer.ROW_DECLARATIONS`' `BUILT_LABELS` paragraph). They run on a stack, which is what both
#: specimens are; a click on a **single** image reaches `apply_threshold`'s legacy dialog and
#: refuses — `Make Binary` only, since `Convert to Mask` clears `show_legacy_dialog` at `:43`.
#: `is_built` is per label and cannot express *"built except on a one-slice image"*, so that
#: asymmetry is `tests/test_thresholder.py`'s to hold rather than this tuple's.
BUILT_LABELS = ("Make Binary", "Convert to Mask")
