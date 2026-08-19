"""TRANSCRIPTION — ij/plugin/filter/ImageMath.java, the class behind all 19 `Process ▸ Math` rows.

One class, one `arg`, nineteen menu rows — `math01` to `math19` in `IJ_Props.txt`. `run(ip)` is
a nineteen-way `if`/`else if` on that string and every arm is one or two calls into
`ImageProcessor`, so *the class is thin and the arms are wherever the arithmetic lives*.
That shape decides how much of it is here.

**Two arms are built: `mul` and `div`, and they are the same call.** #95 asked for
`Process ▸ Math ▸ Multiply...`, whose one smFRETanalyzer call site is `ip.multiply(1.0/255.0)`
in `createOverlapMask`. `div` came with it rather than being taken on: `ImageMath.java:63-67`
is `ip.multiply(1.0/mulValue)` behind one guard, so refusing it would have meant writing a
`NotTranscribed` for arithmetic that is already here — which is the shape
[ADR 0018](../../../docs/adr/0018-refusal-classes.md) calls a lie about a class PyFiji has. The
other seventeen arms refuse **by name**, and each names the `ImageProcessor` method it wants
rather than naming this class.

WHY THE ROWS STILL DO NOT CLICK
==============================

`ImageMath` is an `ExtendedPlugInFilter`, so a click goes through `PlugInFilterRunner`,
built at #106. `showDialog` asks `GUI.newNonBlockingDialog` for a preview checkbox and gets
the plain `GenericDialog` this repo already had, exactly as `GaussianBlur`'s does — the
else-arm [#145](https://github.com/aseeber/PyFiji/issues/145) measured. So **both labels
run**, and what `ip.multiply(v)` answers is arithmetic asserted against 419 measured rows.

~~*"`executer.MECHANISM_GAPS`' one entry for the fourth time ... what the `Multiply...` and
`Divide...` labels answer today is `NeedsMechanism` ... The `GenericDialog` it would be
poured into is not here"*~~ until #153. Three false sentences that #145 made false, in the
file #145 rewrote — its own corrections are at `showDialog`, at `DIALOGS` and at `MENU_ROWS`
below, four hundred lines down. `tools/claim_audit.py` did not find this one: the verb here
is *"goes through"* and its row gate reads *"wants"* and *"needs"*, so what found it was
`docs/wayfinder/image-math.md`'s copy of the same claim, which does say *"needs"*. That is
the residue this file's docstring names, arriving once, in the direction that is useful.

`DIALOGS` below is the dialog's *data* — title, prompt and digit count per arg — because that
much is a table and a table can be asserted.

THE STATIC IT READS BEFORE ANYTHING RUNS
=======================================

Line 27 of the class is `private static String defaultMacro = Prefs.get(MACRO_KEY, ...)` — a
**static field initialiser that consults preferences**. So merely loading `ij.plugin.filter.
ImageMath` reads `ijPrefs`, which is #89's hazard in its sharpest form: a reference that
resolves this class before it records the preference state has already lost the measurement.
`tools/image_math_reference.js` reads the sizes first and records that they were 0 before and
0 after, so `MACRO_KEY`'s value came back as the literal default. PyFiji reads no preference
here because the `macro` arm is not built; `MACRO_KEY` is transcribed as the key it is, so that
whoever builds that arm finds the name rather than inventing one.
"""
from __future__ import annotations

import numpy as np

from pyfiji.ij1 import image_processor
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.plugin_filter import (DOES_ALL, KEEP_PREVIEW, PARALLELIZE_STACKS,
                                      SUPPORTS_MASKING)

#: `ImageMath.java:11` — the preference key the `macro` arm's default comes out of, and the
#: one it writes back to at `:257`. Transcribed as a name because the arm that uses it is not
#: built; see the module docstring for why loading the class at all is a measurement hazard.
MACRO_KEY = "math.macro"

#: `:12` — `DOES_ALL|SUPPORTS_MASKING|KEEP_PREVIEW|PARALLELIZE_STACKS`, 32833823. `setup`
#: returns this unchanged: the one conditional that would have modified it (`PARALLELIZE_IMAGES`
#: for a large single-slice image with no roi) is **commented out** at `:49-50`, and it is
#: transcribed as absent rather than as a branch, because a commented branch is not behaviour.
FLAGS = DOES_ALL | SUPPORTS_MASKING | KEEP_PREVIEW | PARALLELIZE_STACKS

#: `:22` — `defaultMulValue`, and `:38`'s `private double mulValue = defaultMulValue` is what
#: makes it reachable: an `ImageMath` whose value nobody sets multiplies by this. Shared by the
#: `mul` and `div` arms, so it is one constant for both built rows.
#:
#: **Measured, not read.** #95's reference has a `row` entry that leaves `mulValue` alone and
#: records what ij1 then does to a ramp, so this literal is checked against a running ij1 rather
#: than copied out of the source — which is #87's caution, and the reason the other six
#: `default*` statics are **not** here. `defaultAddValue`, `defaultMinValue`, `defaultMaxValue`,
#: `defaultAndValue` and `defaultGammaValue` belong to arms that refuse, so no reference can
#: check them and a table holding them would be five constants presented as behaviour; the arms
#: name them in `NOT_TRANSCRIBED` below without valuing them. `defaultMacro` is a seventh case
#: again: its initialiser reads a preference, so it is not a literal at all — `MACRO_KEY` is the
#: part of it that is a fact.
#:
#: The `last*` twins at `:29-35` are absent for the same reason. `showDialog` copies them into
#: the instance when there is no macro option (`:427-435`) and copies back on the way out
#: (`:466-474`), so the dialog remembers the last value **per JVM and not per image** — a rule
#: worth knowing and belonging to the method that is refused.
DEFAULT_MUL_VALUE = 1.25

#: `lastMulValue`, `:31` — **the one of the seven `last*` statics with a built arm**, added by
#: #145 when `showDialog` arrived. `showDialog` copies it into the instance at `:430` and back
#: out at `:469`, both under `interactive` (`Macro.getOptions()==null`), so:
#:
#:   * a **macro** invocation neither reads nor writes it, which is why #95's reference — driven
#:     entirely through `IJ.run(label, options)` — measures `DEFAULT_MUL_VALUE`'s 1.25; and
#:   * two **clicks** in a row see the first one's value, per JVM and not per image.
#:
#: `mul` and `div` share it (`:442-445` hand the same field to both), so *Divide* opens at
#: whatever *Multiply* was last set to. That reads as a defect and is ij1's.
LAST_MUL_VALUE = DEFAULT_MUL_VALUE

#: `showDialog`'s two built arms, `:442-445` — `(title, prompt, digits)`.
#:
#: **`digits` is not the number of decimals shown**, it is `getValue`'s third argument, and
#: `getValue` then overrides it: `if (digits>0 || (int)defaultValue!=defaultValue) digits =
#: Math.max(Analyzer.getPrecision(), 1)` (`:149-150`). So the 2 here is never the digit count
#: that reaches a field — it is the flag that makes `Analyzer.getPrecision()` win. Recorded as
#: ij1's literal so the derivation stays visible; the preference half PyFiji does not read.
#:
#: **Only the built args**, for `DEFAULT_MUL_VALUE`'s reason: the five other numeric arms and
#: the two non-numeric ones (`gamma` is a *slider* at `:166-175`, `macro` a string field with a
#: help URL at `:409-422`) belong to refusals, so their titles are strings no reference checks.
#: `test_show_dialog_refuses_by_name_and_names_one_mechanism` asserts the table is a subset of
#: `BUILT`, which is what keeps that true as arms arrive.
DIALOGS: dict[str, tuple[str, str, int]] = {
    "mul": ("Multiply", "Value: ", 2),       # :442-443
    "div": ("Divide", "Value: ", 2),         # :444-445
}

#: The seventeen arms that refuse, and **what each names is the `ImageProcessor` method it
#: wants** rather than this class. `run` looks the arg up here, so an arg ij1 does not have at
#: all is a different message from one it has and PyFiji does not — which is the distinction
#: `report_shortfall` needs to tell a user whether they are waiting on a ticket.
#:
#: Written as a table and not as seventeen `raise` statements so that
#: `test_every_arm_of_the_menu_row_is_built_or_named` can assert the table covers exactly
#: `IJ_Props.txt`'s nineteen args minus the two built ones — a count no prose can keep true.
NOT_TRANSCRIBED: dict[str, str] = {
    "add": ("ImageMath's add arm (:57-58) needs ImageProcessor.add(double) at :2170 on all "
            "four processors. PyFiji has byte_processor.add and short_processor.add, both "
            "built for NewImage's noise fills; the FloatProcessor arm (:529) and "
            "ColorProcessor's inherited 256-entry table are not built"),
    "sub": ("ImageMath's sub arm (:59-60) needs ImageProcessor.subtract(double) at "
            ":2173-2175, which is add(-value) — so the same four arms as add above"),
    "and": ("ImageMath's and arm (:68-74) needs the AND arm of process at :1053, "
            "Integer.parseInt(value, 2) for the binary string, and IJ.error on a "
            "NumberFormatException. FloatProcessor.and is {} at :532"),
    "or": ("ImageMath's or arm (:75-81) needs the OR arm of process at :1056, as and above; "
           "FloatProcessor.or is {} at :533"),
    "xor": ("ImageMath's xor arm (:82-88) needs the XOR arm of process at :1059, as and "
            "above; FloatProcessor.xor is {} at :534"),
    "min": ("ImageMath's min arm (:89-92) needs the MINIMUM arm of process at :1080-1083 and "
            "resetMinAndMax on everything that is not a ByteProcessor"),
    "max": ("ImageMath's max arm (:93-96) needs the MAXIMUM arm of process at :1086-1089 and "
            "the same conditional resetMinAndMax"),
    "gamma": ("ImageMath's gamma arm (:97-105) needs the GAMMA arm of process, which is a "
              "*different expression* on each of three processors (:1065 over 0..255, "
              ":517-521 over the 16-bit display range, :477-481 over the float value) plus "
              "the 0.05..5.0 guard and its IJ.error"),
    "set": ("ImageMath's set arm (:106-107) needs the SET arm of process at :1041, and "
            "ColorProcessor.set(double) at :317 is its own override rather than the table"),
    "log": ("ImageMath's log arm (:108-109) needs the LOG arm of process — three expressions "
            "again (:1069-1073 with the 255/ln(255) scale, :524-528 with max2/ln(max2), "
            ":484-485 raw)"),
    "exp": ("ImageMath's exp arm (:110-111) needs the EXP arm of process (:1076, :531, :487)"),
    "sqr": ("ImageMath's sqr arm (:112-113) needs the SQR arm of process (:1078-1080, "
            ":533-535, :489-491)"),
    "sqrt": ("ImageMath's sqrt arm (:114-115) needs the SQRT arm of process (:1082, :537, "
             ":492-495)"),
    "reciprocal": ("ImageMath's reciprocal arm (:116-127) is not a process op at all: it is a "
                   "getf/setf loop over ip.getRoi() writing NaN where the pixel was 0, and it "
                   "needs a processor-level roi, which ADR 0007's Plane does not have"),
    "nan": ("ImageMath's nan arm (:128-129) needs setBackgroundToNaN (:178-204), which reads "
            "getMinThreshold/getMaxThreshold off the processor — a threshold Plane does not "
            "carry — and IJ.error on anything that is not a thresholded FloatProcessor"),
    "abs": ("ImageMath's abs arm (:130-135) needs the ABS arm of process (:1076 is absent on "
            "ByteProcessor, :539 and :494 exist) and imp.getCalibration().isSigned16Bit(), "
            "which is the *Calibration* predicate and not ShortProcessor's"),
    "macro": ("ImageMath's macro arm (:136-137) needs applyMacro (:230-397), which runs "
              "ij.macro.Interpreter over every pixel with v, x, y, z, w, h, d and a bound per "
              "iteration — the macro language, which PyFiji does not have"),
}

#: The two args `run` answers, and `IJ_Props.txt`'s `math03` and `math04`.
BUILT: frozenset[str] = frozenset({"mul", "div"})


class ImageMath:
    """`ij.plugin.filter.ImageMath` — `setup`, `run(ip)`'s `mul` and `div` arms, and the rest
    named.

    Stateful because ij1's is: `arg` decides which arm runs and `mulValue` is what it
    multiplies by, and both are private instance fields that `setup` and `showDialog` set. A
    caller here does what `PlugInFilterRunner` would: `setup(arg, imp)`, then set the value,
    then `run(plane)`.
    """

    def __init__(self):
        #: `:13` — set by `setup` and read by every arm of `run`.
        self.arg = ""
        #: `:14` — the image, not the processor. Only the `div` arm reads it, for
        #: `getBitDepth()`, and it reads it on exactly one of the two zero paths.
        self.imp = None
        #: `:15` — read **first** by `run` (`:55-56`) and set by `dialogItemChanged` from
        #: `gd.invalidNumber()`, by the gamma arm's own guard, and by the `abs` and
        #: `reciprocal` arms when the image is the wrong type. So it is not only "the user
        #: pressed cancel": three arms set it themselves as a way of declining.
        self.canceled = False
        #: `:38-43`, the instance copies of the statics, and the only one with a built arm.
        #: `:38` is `private double mulValue = defaultMulValue`, so an `ImageMath` nobody
        #: configures multiplies by 1.25 — which #95's reference measures rather than assumes.
        self.mul_value = DEFAULT_MUL_VALUE
        #: `:20` and `:21` — the dialog and the runner, both set by `showDialog` and read by
        #: `previewing()` and `dialogItemChanged`. `None` until then, which is the state
        #: `:462`'s `gd!=null` test is about: an arg in neither table leaves it null and
        #: `showDialog` returns `IJ.setupDialog` rather than `DONE`.
        self.gd = None
        self.pfr = None

    def setup(self, arg: str, imp) -> int:
        """`setup`, ImageMath.java:45-52 — three assignments and a constant.

            this.arg = arg;  this.imp = imp;
            IJ.register(ImageMath.class);
            return flags;

        `IJ.register` adds the class to `IJ`'s list of classes not to garbage-collect, so that
        its statics — the seven `last*` values above — survive between invocations
        (`IJ.java:1101-1106`). PyFiji's module-level state survives for the life of the process
        regardless, so there is nothing for it to do and it is named here rather than stubbed.

        The `PARALLELIZE_IMAGES` conditional at `:49-50` is commented out in 1.54p; see
        `FLAGS`.
        """
        self.arg = arg                                        # :46
        self.imp = imp                                        # :47
        return FLAGS                                          # :51

    def run(self, plane, *, roi=None, mask=None, snapshot=None):
        """`run(ImageProcessor)`, ImageMath.java:54-140 — nineteen arms, two of them built.

        **The keyword contract is `plugin_filter_runner`'s**, added by #145 when the row
        became clickable: ij1's processor carries its own roi, mask and snapshot, and
        PyFiji's frozen `Plane` carries none of them, so the runner hands them in. `mask`
        and `snapshot` are unread here and that is ij1's own arrangement rather than a
        shortfall — `SUPPORTS_MASKING` is in `FLAGS`, so the **runner** puts the pixels
        outside an irregular shape back (`processOneImage:271-275`), and no arm of this
        class asks for a snapshot.

        **`roi` is read, and it is the difference between this row's recorded cell and the
        whole-plane arithmetic #95 asserted.** ij1's `process(op, value)` walks
        `roiX/roiY/roiWidth/roiHeight`, and ADR 0014's precondition sets `roi=32,32,16,16`,
        so `img.px=9f5dbc3b` is a multiply over 256 of 4096 pixels per slice. The slicing
        is `tools/image_math_survey.py`'s `roi` group verbatim, including the part a first
        attempt gets wrong: **the display range is the whole plane's, not the slice's**,
        because ij1 reads `getMin()`/`getMax()` before the switch. `image_processor.multiply`
        has no roi parameter on purpose and its docstring says why that is exact for MULT
        and would not be for `INVERT`/`GAMMA`/`LOG`/`EXP`.

        `canceled` is read before the dispatch and returns the plane untouched, which is not
        only the cancel button: the `gamma`, `abs` and `reciprocal` arms each set it as their
        way of declining an image they cannot handle, so a *second* pass over a stack does
        nothing once the first has refused.

        The `div` guard is the only place this class looks at the image:

            if (mulValue==0.0 && imp.getBitDepth()!=32) return;
            else ip.multiply(1.0/mulValue);

        Two things follow, and both are measured in #95's `row` group. `imp` is dereferenced
        **only** when `mulValue` is 0, because `&&` short-circuits — so a `div` by any non-zero
        value works with `imp` unset. And dividing a 32-bit image by zero is not refused: it
        falls through to `ip.multiply(1.0/0.0)`, i.e. multiplication by `+Infinity`, which the
        float arm passes straight into the pixels.

        **`1.0/mulValue` is written with numpy and not with Python's `/`**, because Java's
        floating-point division by zero is `±Infinity` (JLS §15.17.2) where Python's raises
        `ZeroDivisionError`. That is not a hypothetical: the guard above lets `mulValue == 0`
        through on exactly the 32-bit path, so the only way to reach `:67` with a zero divisor
        is the way ij1 intends, and a `ZeroDivisionError` there would be Python's answer rather
        than ij1's. #95's `row f32 div val=0` reference row is that pixel-for-pixel, and it is
        the row that caught this — along with `ImagePlus.bit_depth` being a *method*, which the
        guard was comparing to 32 unqualified.

        Returns a new `Plane` where ij1 mutates `ip`'s array, because `Plane` is frozen and
        because `image_processor.multiply` has a display range to carry.
        """
        if self.canceled:                                     # :55-56
            return plane
        if self.arg == "mul":                                 # :57
            return self._multiply(plane, self.mul_value, roi)               # :62
        if self.arg == "div":                                 # :63
            if self.mul_value == 0.0 and self.imp.bit_depth() != 32:        # :64
                return plane                                                # :65
            with np.errstate(divide="ignore"):
                reciprocal = float(np.float64(1.0) / np.float64(self.mul_value))
            return self._multiply(plane, reciprocal, roi)                   # :67
        if self.arg in NOT_TRANSCRIBED:
            raise NotTranscribed(NOT_TRANSCRIBED[self.arg])
        # ij1's chain has no `else`: an unknown arg falls off the end of `run` and the
        # processor is returned untouched (`:138-140`). Transcribed as that, and not as an
        # error, because `Executer` reaching this class with an arg outside the table would
        # mean the *command table* was wrong and a silent no-op is what ij1 would do.
        return plane

    @staticmethod
    def _multiply(plane, value, roi):
        """`ip.multiply(value)` **through the processor's roi** — `process`' loop bounds.

        `roi is None` is the whole plane, which is both `run`'s direct callers (#95's own
        survey groups) and the runner's answer for an image with no area selection
        (`prepareProcessor:212-213` sets a null roi for a line, and `set_roi` returns the
        whole plane for `None`).

        The two `multiply` calls are not a duplicate: the first computes the roi's new
        pixels and the second is called **for its display range only**, over the untouched
        plane, because ij1 read `getMin()`/`getMax()` before the switch. Splitting them is
        `tools/image_math_survey.py`'s `roi` group and its comment.
        """
        if roi is None:
            return image_processor.multiply(plane, value)
        x, y, w, h = roi
        done = image_processor.multiply(plane.like(plane.pixels[y:y + h, x:x + w]), value)
        pixels = plane.pixels.copy()
        pixels[y:y + h, x:x + w] = done.pixels
        return image_processor.multiply(plane, value).like(pixels)

    def _get_value(self, title, prompt, default_value, digits, imp, pfr):
        """`getValue`, ImageMath.java:146-157 — and **the digits argument is a flag**.

            int places = Analyzer.getPrecision();
            if (places>7) places=7;
            if (digits>0 || (int)defaultValue!=defaultValue)
                digits = Math.max(places, 1);
            gd = GUI.newNonBlockingDialog(title, imp);
            gd.addNumericField(prompt, defaultValue, digits, 12, null);

        `DIALOGS`' 2 for `mul`/`div` never reaches a field: it only makes the
        `digits>0` test true, and then `Analyzer.getPrecision()` decides. PyFiji has no
        `Analyzer`, so `prefs.PRECISION` is read directly — the same standing-in
        `results_table._init` does for the same static initialiser, and named there.

        The **12** is the column count and it is the one `addNumericField` overload with
        an explicit one; on Windows `GenericDialog` then subtracts two (`:184`), which
        `add_numeric_field`'s docstring pins.

        `gd` is stored on the instance, not returned, because `previewing()` (`:141-143`)
        and `dialogItemChanged` both read it and ij1 keeps it as a field.
        """
        from pyfiji.ij1 import gui, prefs

        places = prefs.get(prefs.PRECISION)                   # :147
        if places > 7:                                        # :148
            places = 7
        if digits > 0 or int(default_value) != default_value:  # :149-150
            digits = max(places, 1)
        self.gd = gui.new_non_blocking_dialog(title, imp)      # :151
        self.gd.add_numeric_field(prompt, default_value, digits, 12, None)   # :152
        self.gd.add_preview_checkbox(pfr)                     # :153
        self.gd.add_dialog_listener(self)                     # :154
        self.gd.show_dialog()                                 # :155

    def show_dialog(self, imp, command, pfr):
        """`showDialog`, ImageMath.java:424-477 — **the two built arms, built by #145**.

        This refused until #145 and named *"a non-blocking GenericDialog"*.
        `GUI.newNonBlockingDialog`'s **else-arm** returns the plain `GenericDialog` PyFiji
        has, and `Prefs.nonBlockingFilterDialogs` is clear on this install and by ij1's own
        default — see `gui.new_non_blocking_dialog`, which holds the guard's three
        conjuncts and the six differences between the arms.

        Three things about the method's shape, in the order they bite:

          * **`interactive` is `Macro.getOptions()==null`, and it is read twice** (`:426`,
            `:466`): once to load the seven `last*` statics into the instance and once to
            write them back. So a *macro* invocation neither reads nor updates the
            remembered value, which is why `DEFAULT_MUL_VALUE`'s 1.25 is what #95's
            reference measured.
          * **The eleven-way `if`/`else if` chain on `arg`** (`:436-465`) is transcribed as
            a two-entry lookup plus the refusal table, because seventeen of the nineteen
            arms end in a `getValue`/`getBinaryValue`/`getGammaValue`/`getMacro` this class
            does not build. An arg outside both tables falls through with `gd` still
            `None`, which is ij1's own behaviour and reaches `:462`'s null test.
          * **`gd!=null && gd.wasCanceled()`** (`:462`) — the null half is what makes the
            fall-through above return `IJ.setupDialog` rather than `DONE`.

        `lastMacro = macro2` at `:472` is ij1's one asymmetry in the write-back — the
        *rewritten* macro text goes back, not the entered one — and it belongs to the
        `macro` arm, which is refused.

        The return is `IJ.setupDialog(imp, flags)` (`:475`), so a click with a stack in
        front refuses by name at the *Process all N images?* box and a single image runs;
        see `ij.setup_dialog`.
        """
        from pyfiji.ij1 import macro
        from pyfiji.ij1.ij import setup_dialog

        global LAST_MUL_VALUE

        self.pfr = pfr                                        # :425
        interactive = macro.get_options() is None             # :426

        if interactive:                                       # :427-435
            # Only `mul_value` of the seven; the other six belong to refused arms and are
            # absent for `DEFAULT_MUL_VALUE`'s stated reason.
            self.mul_value = LAST_MUL_VALUE
        if self.arg in DIALOGS:                               # :442-445
            title, prompt, digits = DIALOGS[self.arg]
            self._get_value(title, prompt, self.mul_value, digits, imp, pfr)
        elif self.arg in NOT_TRANSCRIBED:
            raise NotTranscribed(
                f"{NOT_TRANSCRIBED[self.arg]}. Its dialog would be "
                f"ImageMath.showDialog's {self.arg!r} arm, which is built for mul and div "
                f"only — see image_math.DIALOGS")
        if self.gd is not None and self.gd.was_canceled:       # :462-463
            return plugin_filter.DONE
        if interactive:                                       # :465-474
            LAST_MUL_VALUE = self.mul_value
        return setup_dialog(imp, FLAGS)                       # :475

    def set_n_passes(self, n_passes):
        """`setNPasses`, ImageMath.java:512-513 — **empty in ij1, and load-bearing anyway**.

            public void setNPasses(int nPasses) {
            }

        Transcribed as `pass` rather than omitted, and #145 is where the difference showed:
        `plugin_filter_runner._is_extended` tests for `show_dialog` **and** `set_n_passes`,
        because Python cannot see `implements ExtendedPlugInFilter` and a filter with one of
        the two methods is not one. Without this the runner skipped `showDialog` entirely and
        ran `run(ip)` straight off `setup`'s flags — no dialog, no `IJ.setupDialog`, and a
        17-slice stack quietly filtered on one plane with the right answer for the wrong
        reason. An empty method is what ij1 has; a missing one changes the interface.
        """

    def dialog_item_changed(self, gd, event):
        """`dialogItemChanged`, ImageMath.java:479-510 — **and the veto is conditional**.

        `mul` and `div` share one line (`:487-488`), which is the same sharing
        `LAST_MUL_VALUE` documents: *Divide* opens at whatever *Multiply* was last set to.

        The tail is the part worth transcribing exactly, because it is not the shape
        `GaussianBlur`'s listener has:

            canceled = gd.invalidNumber();
            if (gd.wasOKed() && canceled) { IJ.error("Value is invalid."); return false; }
            return true;

        So an invalid number **does not disable OK** — the listener returns true and lets it
        stay enabled, and the refusal happens only on the way out, once. And it sets
        `canceled`, which `run` reads first (`:55-56`) and which is therefore how an invalid
        value reaches the pixels: not as a veto, but as a filter that returns the plane
        untouched. `GaussianBlur.dialog_item_changed` returns false immediately instead, so
        the two built filters take opposite sides of `notify_listeners`' veto and both are
        transcribed as they are.

        There is no range test at all here, so a zero multiplier is accepted and `run`'s
        `div` guard is what deals with it — including the 32-bit arm that lets it through
        to `multiply(1.0/0.0)`.
        """
        from pyfiji.ij1.ij import IJ

        if self.arg in DIALOGS:                               # :487-488
            self.mul_value = gd.get_next_number()
        self.canceled = gd.invalid_number                     # :505
        if gd.was_oked and self.canceled:                     # :506-509
            IJ.error("Value is invalid.")
            return False
        return True                                           # :510

#: `Process ▸ Math`'s two **clickable** rows, `IJ_Props.txt`'s `math03` and `math04` — and
#: `MENU_GAPS` until #145, where both said *"a non-blocking GenericDialog"*.
#:
#: The mechanism was never owed. `GUI.newNonBlockingDialog`'s **else-arm** (`GUI.java:291-292`)
#: returns the plain `GenericDialog` this project has built since #86, and the three conjuncts
#: that pick it start with bit 12 of `options2` — clear in ij1's own `defaultOptions` and clear
#: in the team's `prefs.options2=2`. `gui.new_non_blocking_dialog` is the guard.
#:
#: **Two of nineteen, and the narrowing is still the point.** `ij.plugin.filter.ImageMath` backs
#: nineteen `Process ▸ Math` rows; the other seventeen are `NotTranscribed` inside this class and
#: keep answering `NotBuilt` with the class name, which is true of them — the class is where the
#: work would go and it has not been done. `showDialog` raises for them one step earlier than
#: `run` does, naming the same `NOT_TRANSCRIBED` sentence plus the dialog arm, so a click on
#: `Add...` says what it wants before it says the dialog does not exist.
#:
#: `Divide...` is here because `ImageMath.java:63-67` is `ip.multiply(1.0/mulValue)` behind one
#: guard: the same arithmetic, so refusing it would have been ADR 0018's lie about a class PyFiji
#: has. #95 asked for one row and two fell out of three lines; #145 made both of them clickable.
#:
#: What is still refused is `IJ.setupDialog` **with a stack in front** (`ij.setup_dialog`), which
#: `IJ.java:1256`'s `stackSize>1` guard keeps out of a single-plane click entirely.
#:
#: `BUILT_LABELS` below is both of them, and it is declared rather than defaulted because
#: [#141](https://github.com/aseeber/PyFiji/issues/141) requires it of every module registered
#: under more than one label — the seventeen `Process ▸ Math` rows this class does *not* claim are
#: registered by `executer.register_menu_rows` under `NotBuilt`, so they are outside `MENU_ROWS`
#: and outside this tuple for the same reason.
BUILT_LABELS = ("Multiply...", "Divide...")

MENU_ROWS = {
    "Multiply...": "mul",                     # IJ_Props.txt math03
    "Divide...": "div",                       # IJ_Props.txt math04
}
MENU_COMMAND = ImageMath
