"""TRANSCRIPTION — ij/plugin/filter/Translator.java, and `Image ▸ Transform ▸ Translate...`.

Eighty-two lines of ij1, five methods, three statics — and the whole of the row is one call
to `ImageProcessor.translate`, the one geometry door in `ij.process` that no subclass
overrides ([#447](https://github.com/aseeber/PyFiji/issues/447)).

    setup(arg, imp)                       the original overlay, and nothing else          :23-30
    showDialog(imp, command, pfr)         two sliders, and where the row stops            :43-64
    dialogItemChanged(gd, e)              four reads and one veto                         :66-77
    run(ip)                               setInterpolationMethod, translate, overlay      :32-41
    setNPasses(n)                         empty                                           :79-80

THE ROW STOPS AT THE SAME SCROLLBAR `ROTATE... ` STOPS AT, AND IT IS THE THIRD
=============================================================================

`showDialog:49` is `gd.addSlider("X offset:", -100, 100, xOffset, 0.1)` — the first widget
the method adds, exactly as `Rotator.showDialog:149` is. So `Translate...` is a
`NeedsMechanism` row on `GenericDialog.addSlider`, the **fourth** label on that mechanism and
the **second** on the sentence `generic_dialog.GenericDialog.SLIDER_ABSENT`. Those are two
counts and [#431](https://github.com/aseeber/PyFiji/issues/431) reported the smaller as the
larger: `Process ▸ Noise ▸ Remove Outliers...` names `addSlider` in a sentence of its own, so
the queue held three labels when that comment said two. Read the first off
`command_survey --pane mechanism` and the second off `MECHANISM_GAPS`, never off a sentence,
and say which one a number is.

**What that leaves is not nothing**, on `rotator.py`'s argument and with a different door
underneath: `run(ip)` is `ip.setInterpolationMethod(...)`, `ip.translate(xOffset, yOffset)`
and an overlay move, and `ImageProcessor.translate` was absent from this port until this
ticket — as were `getPixelInterpolated`, `Overlay.translate(double,double)` and
`Roi.translate`. `image_processor.translate` is the transcription and
`docs/wayfinder/translator-reference.tsv` is ij1 answering for it under `jjs` with no Fiji
running. The mechanism gates the *dialog*; the pixels are measured either way.

AND THE SECOND SLIDER IS INITIALISED FROM THE WRONG STATIC
==========================================================

    gd.addSlider("X offset:", -100, 100, xOffset, 0.1);      :49
    gd.addSlider("Y offset:", -100, 100, xOffset, 0.1);      :50

`:50`'s default is **`xOffset`**. It is a defect in ij1 1.54p and it is transcribed, because
ADR 0001's target is a running Fiji and not a corrected one. Its consequence is that the
`yOffset` static at `:13` is never a widget's default: `dialogItemChanged:68` is the only
writer and the Y field is the only source, so a user who sets X to 30 and Y to 5 is offered
`30` in *both* fields next time and the remembered Y is gone.

**No reference cell can see it**, and that is the reason it needs stating rather than
measuring: the two statics start equal (`15` at `:12` and `:13`), the harness drives the row
with no `x=`/`y=` key, and `GenericDialog.getNextNumber` therefore returns each field's
default — two fifteens either way. `docs/wayfinder/command-effects.tsv:223` records the
overlay moving `4,4` to `19,19`, which is `+15,+15` and is what both readings predict.
`docs/wayfinder/translator-rows.md` §3 is the argument and `tests/test_translator.py` is the
assertion; the reference's `slider` group measures the two calls' *parameters*, which is
where the shared `xOffset` is visible as a value rather than as a diff.

FOUR THINGS IN EIGHTY-TWO LINES THAT NOTHING READS
==================================================

Each is transcribed rather than dropped, because a reader cannot tell a field this port left
out from a field ij1 never reads:

    pfr           `:16`, written at `:44`      `Rotator` reads its own at `:63`; this does not
    previewing    `:19`, written `:56` and `:62`   read nowhere in the class
    digits        `:45`, a local                computed from both statics, then unused
    origOverlay==null  `:34`'s second disjunct  unreachable — see `run` below

`Rotator`'s `bitDepth` is the same shape one file over, and `tests/test_translator.py`
asserts all four dead rather than leaving them to look like transcription slack.

WHAT THE REFERENCE MEASURED
===========================

`docs/wayfinder/translator-reference.tsv` is ij1 1.54p answering for itself under `jjs` with
no Fiji running, built by `tools/translator_reference.js` and diffed cell for cell by
`tools/translator_survey.py --compare`. Findings in `docs/wayfinder/translator-rows.md`.
"""
from __future__ import annotations

from pyfiji.ij1 import generic_dialog, image_processor, overlay as overlay_module
from pyfiji.ij1 import plugin_filter

#: `:12` — `private static double xOffset = 15`. The value a click starts from, and the one
#: `:50` hands the **Y** field as well.
X_OFFSET = 15.0

#: `:13` — `private static double yOffset = 15`. **Never a widget's default**, because `:50`
#: passes `xOffset` where this belongs; `dialog_item_changed` is its only writer and `run` its
#: only reader. Equal to `X_OFFSET` here, which is what hides the defect from every reference
#: cell — see the module docstring.
Y_OFFSET = 15.0

#: `:17` — `private static int interpolationMethod = ImageProcessor.NONE`. **The click's
#: default and the macro's are the same number**, which is the opposite of `Rotator`: there a
#: macro naming no interpolation has ` interpolation=None` appended to its options string and
#: a click starts at `BILINEAR`, while here `showDialog:46-47` overwrites the static itself
#: for every macro and the static is already `NONE`. So this row's two arms agree about the
#: pixels and `Rotator`'s do not.
INTERPOLATION_METHOD = image_processor.NONE

#: `:18` — `private String[] methods = ImageProcessor.getInterpolationMethods()`, an
#: *instance* field initialised from a static method, `Rotator.java:23`'s spelling exactly.
METHODS = image_processor.INTERPOLATION_METHODS

#: `:48` — `new GenericDialog("Translate")`. Not `"Translate..."` and not `"Translator"`: the
#: title drops the ellipsis the menu row carries, which is what a recorder keys off.
DIALOG_TITLE = "Translate"

#: `:49-53`, the four labels in the order `dialogItemChanged` reads them back. The first two
#: are spelled here because the reference grades `slider_parameters` on them — and because
#: `GenericDialog.java:890-891`'s `if (digits==1 && "Angle:".equals(label)) digits = 2` is a
#: comparison against a caller's literal, so a row whose field is *not* called `"Angle:"` is
#: what proves the special case is `Rotator`'s alone.
X_LABEL = "X offset:"
Y_LABEL = "Y offset:"
INTERPOLATION_LABEL = "Interpolation:"
OVERLAY_ONLY_LABEL = "Overlay only"

#: `:49-50` — the three numbers beside the static, the same in both calls. `Rotator`'s span
#: is `-90, 90`; this one is wider and steps the same tenth.
OFFSET_MIN, OFFSET_MAX, OFFSET_STEP = -100, 100, 0.1

#: `:73` — the sentence `IJ.error` shows when the offset will not parse. `Rotator.java:184`'s
#: is *"Angle is invalid."*; this one is singular where the dialog has two fields, because
#: one `invalidNumber` flag answers for both.
INVALID_OFFSET = "Offset is invalid."


class Translator:
    """`Translator implements ExtendedPlugInFilter, DialogListener` — **nine fields.**

    `flags` (`:11`) is an *instance* field initialised to `DOES_ALL|PARALLELIZE_STACKS` and,
    unlike `Rotator`'s, never `|=`-ed: one declaration, one number, three paths. It is the
    only field of the nine that a caller outside the class reads.

    **`PARALLELIZE_STACKS` is the flag `Rotator` does not have**, and it is what makes the
    shape of `run` below load-bearing rather than incidental: the runner may call it once per
    slice on several threads at once, against one shared `ImagePlus`.
    """

    def __init__(self):
        self.flags = plugin_filter.DOES_ALL | plugin_filter.PARALLELIZE_STACKS   # :11
        self.imp = None                                      # :14
        self.gd = None                                       # :15
        self.pfr = None                                      # :16 — written, never read
        self.previewing = False                              # :19 — written, never read
        self.orig_overlay = None                             # :20
        self.overlay_only = False                            # :21
        self.methods = METHODS                               # :18

    def setup(self, arg: str, imp) -> int:
        """`setup(String, ImagePlus)`, Translator.java:23-30 — **and it cannot refuse.**

            this.imp = imp;
            if (imp!=null) {
                origOverlay = imp.getOverlay();
                Undo.saveOverlay(imp);
            }
            return flags;

        Four statements against `Rotator.setup`'s fifteen, and the difference is the whole
        list of questions this row does not ask: no bit depth, no selection shape, no
        `canEnlarge`, no composite-stack `Undo.TRANSFORM`, and **no `DONE` arm** — there is
        no input for which this method declines to run.

        `Undo.saveOverlay` (`:27`) is the one side effect, and it is here rather than in
        `showDialog` because the *preview* writes the real `ImagePlus`'s overlay: `run:39` is
        an `imp.setOverlay` on every pass, so without this the cancel at `:59` would restore
        a field the preview had already overwritten. `origOverlay` is the other half of that
        arrangement and is read three times in `run`.

        **A null `imp` leaves `origOverlay` null and the flags unchanged**, which is the arm
        `IJ.runPlugIn` takes when it instantiates a filter to ask for its flags.
        """
        from pyfiji.ij1 import undo

        self.imp = imp                                       # :24
        if imp is not None:                                  # :25
            self.orig_overlay = imp.overlay                   # :26
            undo.Undo.save_overlay(imp)                      # :27
        return self.flags                                    # :29

    def show_dialog(self, imp, command: str, pfr):
        """`showDialog(ImagePlus, String, PlugInFilterRunner)`, Translator.java:43-64.

        **The row stops at `:49` and the three statements before it all run.**

            this.pfr = pfr;                                                        :44
            int digits = xOffset==(int)xOffset&&yOffset==(int)yOffset?1:3;          :45
            if (IJ.isMacro()) interpolationMethod = ImageProcessor.NONE;           :46-47
            gd = new GenericDialog("Translate");                                   :48
            gd.addSlider("X offset:", -100, 100, xOffset, 0.1);                    :49  <- raises
            gd.addSlider("Y offset:", -100, 100, xOffset, 0.1);                    :50
            gd.addChoice("Interpolation:", methods, methods[interpolationMethod]); :51
            if (origOverlay!=null) gd.addCheckbox("Overlay only", false);          :52-53
            gd.addPreviewCheckbox(pfr); gd.addDialogListener(this);                :54-55

        `generic_dialog.GenericDialog.SLIDER_ABSENT` is the sentence and the module docstring
        is the argument. Two of the five widgets below the raise are the same `addSlider`, so
        this is the one row in the tree that waits on a mechanism **twice**.

        `digits` AT `:45` IS COMPUTED FROM BOTH STATICS AND USED NOWHERE
        ===============================================================
        It is `1` when both offsets are whole and `3` otherwise — the same predicate
        `ImageProcessor.translate:2403` branches on, arrived at independently, thirteen
        hundred lines away, and then thrown away. What actually decides the fields' decimals
        is `addSlider`'s own `digits(0.1)` (`GenericDialog.java:901-920`), and
        `generic_dialog.slider_digits` is measured against it.

        `IJ.isMacro()` AT `:46-47` IS STRONGER THAN `ROTATOR`'S OPTIONS REWRITING
        ========================================================================
        `Rotator.showDialog:140-147` edits the *options string* a macro handed it, so a macro
        can still ask for `interpolation=Bicubic` and get it. This one overwrites the
        **static** before the choice is built, so `getNextChoiceIndex` reads the items with
        `None` selected and `dialogItemChanged:69` writes `None` back. A macro therefore
        cannot reach either interpolated arm of `ImageProcessor.translate` through this row at
        all — `interpolation=Bicubic` in a macro is accepted, recorded and ignored.

        Note the order: the static is assigned at `:47` and read at `:51` as the choice's
        *selected item*, so the overwrite is what the dialog is built from and not a
        correction after it.

        AND THE CANCEL PATH PUTS THE OVERLAY BACK
        =========================================
        `:58-61` is `imp.setOverlay(origOverlay); return DONE;` — the preview's overlay writes
        are undone here and nowhere else, which is why `setup:27` had to save it.
        """
        self.pfr = pfr                                       # :44
        # `:45`'s `digits` is not computed here: it is a local nothing reads, and
        # `translator_offsets_are_whole` below is the same predicate under the name ij1 gives
        # it thirteen hundred lines away. Writing it as a dead local would have been a
        # statement this port cannot assert against.
        from pyfiji.ij1.ij import IJ

        if IJ.is_macro():                                    # :46
            _set_interpolation_method(image_processor.NONE)   # :47
        self.gd = gd = generic_dialog.GenericDialog(DIALOG_TITLE)             # :48
        gd.add_slider(X_LABEL, OFFSET_MIN, OFFSET_MAX, X_OFFSET, OFFSET_STEP)   # :49 — refusal
        # `:50` — **`X_OFFSET` again, and it is ij1's**: `gd.addSlider("Y offset:", -100, 100,
        # xOffset, 0.1)`. See the module docstring; the statics are equal, so no reference
        # cell separates this from `Y_OFFSET`.
        gd.add_slider(Y_LABEL, OFFSET_MIN, OFFSET_MAX, X_OFFSET, OFFSET_STEP)   # :50
        gd.add_choice(INTERPOLATION_LABEL, self.methods,                      # :51
                      self.methods[INTERPOLATION_METHOD])
        if self.orig_overlay is not None:                    # :52
            # `false` as a literal and not the field, so *Overlay only* is the one control
            # here that does **not** remember its last value.
            gd.add_checkbox(OVERLAY_ONLY_LABEL, False)       # :53
        gd.add_preview_checkbox(pfr)                         # :54
        gd.add_dialog_listener(self)                         # :55
        self.previewing = True                               # :56 — read nowhere
        gd.show_dialog()                                     # :57
        if gd.was_canceled:                                  # :58
            # `imp`, the **parameter**, which shadows the field of the same name — so this is
            # the image the runner handed `showDialog` and not the one `setup` stored. They
            # are the same object through `PlugInFilterRunner`, and writing the shadowed name
            # is what keeps that a fact about the runner rather than an assumption here.
            imp.set_overlay(self.orig_overlay)               # :59
            return plugin_filter.DONE                        # :60
        self.previewing = False                              # :62 — read nowhere
        from pyfiji.ij1.ij import setup_dialog

        return setup_dialog(imp, self.flags)                 # :63

    def dialog_item_changed(self, gd, event) -> bool:
        """`dialogItemChanged(GenericDialog, AWTEvent)`, Translator.java:66-77.

            xOffset = gd.getNextNumber();
            yOffset = gd.getNextNumber();
            interpolationMethod = gd.getNextChoiceIndex();
            if (origOverlay!=null) overlayOnly = gd.getNextBoolean();
            if (gd.invalidNumber()) {
                if (gd.wasOKed()) IJ.error("Offset is invalid.");
                return false;
            }
            return true;

        **The reads come before the check here and after it in `Rotator`.**
        `Rotator.dialogItemChanged:181-186` reads one number, tests `invalidNumber`, and
        returns early — so a bad angle leaves the four statics below it untouched. This one
        reads all four first, so a bad *X* offset still writes `yOffset`, the interpolation
        and `overlayOnly` before vetoing the dialog. A `getNextNumber` that failed to parse
        returns `NaN` (`GenericDialog.java:1610`), so the statics keep a `NaN` across the
        veto and into the next invocation's slider default — which is the one way this row's
        remembered offsets can become something no user typed.

        `gd.invalidNumber()` answers for **both** fields with one flag, which is why the error
        sentence is *"Offset is invalid."* rather than naming a field.

        No `(int)` cast anywhere: both offsets are `double` statics and `translate` takes
        doubles, where `Rotator` narrows its grid count at `:187`.
        """
        _set_x_offset(gd.get_next_number())                  # :67
        _set_y_offset(gd.get_next_number())                  # :68
        _set_interpolation_method(gd.get_next_choice_index())    # :69
        if self.orig_overlay is not None:                    # :70
            self.overlay_only = gd.get_next_boolean()        # :71
        if gd.invalid_number:                                # :72
            if gd.was_oked:                                  # :73
                from pyfiji.ij1.ij import IJ

                IJ.error(INVALID_OFFSET)
            return False                                     # :74
        return True                                          # :76

    def run(self, plane, *, roi=None, mask=None, snapshot=None):
        """`run(ImageProcessor)`, Translator.java:32-41 — **three statements and two guards.**

            ip.setInterpolationMethod(interpolationMethod);
            if (!overlayOnly || origOverlay==null)
                ip.translate(xOffset, yOffset);
            if (origOverlay!=null) {
                Overlay overlay = origOverlay.duplicate();
                overlay.translate(xOffset, yOffset);
                imp.setOverlay(overlay);
            }

        **`origOverlay==null` at `:34` is unreachable.** `overlayOnly` starts `false` (`:21`,
        an instance field with no static behind it) and its only writer is
        `dialogItemChanged:71`, which runs only when `origOverlay!=null` — the same test as
        `:52`'s checkbox. So `overlayOnly` can be true only on an image that *has* an
        overlay, and the second disjunct can only ever be false when the first one already
        is. Transcribed because it is a statement in ij1 and because a reader who deleted it
        would be deleting a guard they had not proved dead.

        **THE OVERLAY HALF IS WRITTEN TO SURVIVE BEING RUN ONCE PER SLICE, AND THAT IS WHAT
        `PARALLELIZE_STACKS` COSTS.** `:37` duplicates `origOverlay` — the overlay as it was
        before the dialog opened — on **every** call, and `:38` moves the duplicate. So `n`
        slices on `n` threads each compute the same `+15,+15` and each write an equal overlay
        to the one shared `ImagePlus`: `n` redundant writes and one correct answer. Had `:37`
        been `imp.getOverlay()` instead, or had `:38` moved `origOverlay` in place, a
        17-slice stack would have shifted its overlay by 255 pixels and the amount would have
        depended on how many threads the runner used. Idempotence by construction, in one
        word of one statement.

        `ip.setInterpolationMethod` is called on every pass including the previews, and
        `image_processor.set_interpolation_method` is the validation that is all that remains
        of it on a `Plane` with no field.

        `plugin_filter_runner`'s contract: a `Plane` in, a `Plane` out, with the roi, the mask
        and the snapshot as parameters where ij1 keeps them on the processor. **`mask` and
        `snapshot` are accepted and not read** — the flags at `:11` name neither
        `SUPPORTS_MASKING` nor a snapshot, so the runner owns both.
        """
        method = image_processor.set_interpolation_method(INTERPOLATION_METHOD)   # :33
        out = plane
        if not self.overlay_only or self.orig_overlay is None:      # :34
            out = image_processor.translate(plane, X_OFFSET, Y_OFFSET, roi, method)   # :35
        if self.orig_overlay is not None:                    # :36
            self.translate_overlay()                         # :37-39
        return out

    def translate_overlay(self):
        """`run:37-39` — `origOverlay.duplicate()`, `.translate(xOffset, yOffset)`, install.

            Overlay overlay = origOverlay.duplicate();
            overlay.translate(xOffset, yOffset);
            imp.setOverlay(overlay);

        **The `translate` here is the `double` overload** (`Overlay.java:196-199`), because
        both arguments are `double` statics — and it is the only call to that overload in
        ij1's whole tree. `ij1/overlay.py` named it absent until
        [#447](https://github.com/aseeber/PyFiji/issues/447); `overlay.translate_double` is
        it, and what had really been missing was `Roi.translate` one class down, whose float
        arm still refuses by name.

        So this method **runs** on an overlay of ordinary selections and raises on a subpixel
        one, which is `Roi.translate`'s line and not this row's. A separate method for
        `rotator.rotate_overlay`'s reason: the row goes through it.
        """
        moved = overlay_module.translate_double(                      # :37-38
            overlay_module.duplicate(self.orig_overlay), X_OFFSET, Y_OFFSET)
        self.imp.set_overlay(moved)                                  # :39

    def set_n_passes(self, n_passes: int) -> None:
        """`setNPasses(int)`, Translator.java:79-80 — **empty in ij1.**

        `ExtendedPlugInFilter` requires it; this class ignores the count because
        `ImageProcessor.translate` reports no progress of its own on any type — the one
        `showProgress` chain in the family is `filterRGB`'s (`ColorProcessor.java:702,
        784-790, 808`), and that one is the `RGB_TRANSLATE` detour's rather than this
        method's. Transcribed as an empty method rather than omitted, because the interface
        is what a runner calls.
        """


def translator_offsets_are_whole() -> bool:
    """`showDialog:45`'s `xOffset==(int)xOffset&&yOffset==(int)yOffset`, as a predicate.

    ij1 assigns this to a local called `digits` — `?1:3` — and reads it nowhere. Named here
    so that the *dead* statement is a thing a test can point at, and so the module says out
    loud that it is the same predicate as
    `image_processor.translate_integer_offsets`: one is `Translator`'s discarded local and
    the other is `ImageProcessor.translate:2403`'s live branch, arrived at independently
    thirteen hundred lines apart and agreeing on every input.

    `tests/test_translator.py::test_the_dead_digits_local_is_the_live_branch_predicate`
    sweeps the two together, which is the only reason keeping this is worth more than
    deleting it.
    """
    return image_processor.translate_integer_offsets(X_OFFSET, Y_OFFSET)


def _set_x_offset(value: float) -> None:
    """`xOffset = ...` — the static assignment, as a function, so `dialog_item_changed`'s
    three writes are three statements here as they are three statements at `:67-69`."""
    global X_OFFSET
    X_OFFSET = value


def _set_y_offset(value: float) -> None:
    global Y_OFFSET
    Y_OFFSET = value


def _set_interpolation_method(value: int) -> None:
    global INTERPOLATION_METHOD
    INTERPOLATION_METHOD = value


#: **No `MENU_ROWS` and no `MENU_COMMAND`**, which is `ij1/rotator.py`'s shape and
#: `executer._register_module`'s invariant requires it: *"no module declares a label in
#: both"*. A module whose row waits on a mechanism registers the gap and nothing else, and
#: `register_menu_rows` answers the label with `NeedsMechanism` off `MECHANISM_GAPS` before it
#: reaches the `NotBuilt` branch.
#:
#: The value is `generic_dialog.GenericDialog.SLIDER_ABSENT` itself rather than a copy of its
#: words — `rotator.py`'s borrowing, for its reason: the widget belongs to the dialog class,
#: so the sentence lives there and the row and the refusal cannot drift apart. Two labels on
#: one sentence is one *source*, which is why the mechanism queue's row count moves here and
#: its citation count does not — and why `tests/test_translator.py` asserts the two labels
#: that share this object as a **set** rather than counting to an ordinal.
#:
#: **THE TRAILING SPACE IS ON THE OTHER ROW OF THE PAIR THIS TIME, AND IT IS THE INVERSE OF
#: `ROTATE`.** `IJ_Props.txt:198` is `transform07="Translate...",ij.plugin.filter.Translator`
#: with **no** trailing space, and `:86` is `selection17="Translate... ",ij.plugin.Selection
#: ("translate")` **with** one — where `:197`/`:85` put the space on the *Transform* row and
#: leave the *Selection* row bare. So the two pairs of homonyms in this submenu disambiguate
#: in opposite directions, and a transcription that copied `rotator.py`'s key would have
#: claimed `Edit ▸ Selection ▸ Translate... ` instead and collided with nothing, silently.
#: `docs/wayfinder/imagej1-ui-inventory.md`'s must-preserve list is where the convention
#: lives, and `tests/test_translator.py` asserts both spellings against the props file.
MENU_GAPS = {
    "Translate...": generic_dialog.GenericDialog.SLIDER_ABSENT,   # IJ_Props.txt:198
}
