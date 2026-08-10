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

`ImageMath` is an `ExtendedPlugInFilter`, so a click goes through `PlugInFilterRunner` —
`executer.MECHANISM_GAPS`' one entry for the fourth time. `showDialog` wants a *non-blocking*
`GenericDialog` with a preview checkbox wired back to that runner, exactly as `GaussianBlur`'s
does, so the two mechanisms are one mechanism twice over rather than two in series. What the
`Multiply...` and `Divide...` labels answer today is `NeedsMechanism`, and what
`ip.multiply(v)` answers is arithmetic asserted against 419 measured rows.

`DIALOGS` below is the dialog's *data* — title, prompt and digit count per arg — because that
much is a table and a table can be asserted. The `GenericDialog` it would be poured into is
not here.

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

    def run(self, plane):
        """`run(ImageProcessor)`, ImageMath.java:54-140 — nineteen arms, two of them built.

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
            return image_processor.multiply(plane, self.mul_value)          # :62
        if self.arg == "div":                                 # :63
            if self.mul_value == 0.0 and self.imp.bit_depth() != 32:        # :64
                return plane                                                # :65
            with np.errstate(divide="ignore"):
                reciprocal = float(np.float64(1.0) / np.float64(self.mul_value))
            return image_processor.multiply(plane, reciprocal)               # :67
        if self.arg in NOT_TRANSCRIBED:
            raise NotTranscribed(NOT_TRANSCRIBED[self.arg])
        # ij1's chain has no `else`: an unknown arg falls off the end of `run` and the
        # processor is returned untouched (`:138-140`). Transcribed as that, and not as an
        # error, because `Executer` reaching this class with an arg outside the table would
        # mean the *command table* was wrong and a silent no-op is what ij1 would do.
        return plane

    def show_dialog(self, imp, command, pfr):
        """`showDialog`, ImageMath.java:424-477 — refused, and the mechanism is one.

        Every arm ends in a `GUI.newNonBlockingDialog` with `addPreviewCheckbox(pfr)` and
        `addDialogListener(this)`, then `IJ.setupDialog(imp, flags)` — so the dialog, the
        preview and the stack question are all `PlugInFilterRunner`'s, which is
        `executer.MECHANISM_GAPS`' single entry. `DIALOGS` above holds what the dialog would
        *say*; this is what would say it.
        """
        raise NotTranscribed(
            "ImageMath.showDialog (:424-477) needs a non-blocking GenericDialog with a "
            "preview checkbox wired to PlugInFilterRunner, plus IJ.setupDialog for the "
            "process-all-slices question and Analyzer.getPrecision for the digit count. "
            "image_math.DIALOGS is the title, prompt and digits per arg")

#: `Process ▸ Math`'s two wired rows, and `executer.MECHANISM_GAPS`' entries for them (#143 moved
#: them here from `executer`). Both wait on `GUI.newNonBlockingDialog`, which `showDialog` builds
#: and refuses at; `DIALOGS` above holds what that dialog would ask.
#:
#: **Two of nineteen, and the narrowing is the point.** `ij.plugin.filter.ImageMath` backs
#: nineteen `Process ▸ Math` rows and seventeen are `NotTranscribed` inside this class, so those
#: seventeen keep answering `NotBuilt` with the class name — which is true of them, because the
#: class is where the work would go and it has not been done. A label earns a mechanism gap when
#: its **own arm** is built and a mechanism is the only thing left, which is `MECHANISM_GAPS`'
#: rule from #95.
#:
#: `Divide...` is here because `ImageMath.java:63-67` is `ip.multiply(1.0/mulValue)` behind one
#: guard: the same arithmetic, so refusing it would have been ADR 0018's lie about a class PyFiji
#: has. #95 asked for one row and two fell out of three lines.
MENU_GAPS = {
    "Multiply...": "a non-blocking GenericDialog",
    "Divide...": "a non-blocking GenericDialog",
}
