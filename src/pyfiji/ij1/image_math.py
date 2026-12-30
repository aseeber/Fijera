"""TRANSCRIPTION — ij/plugin/filter/ImageMath.java, the class behind all 19 `Process ▸ Math` rows.

One class, one `arg`, nineteen menu rows — `math01` to `math19` in `IJ_Props.txt`. `run(ip)` is
a nineteen-way `if`/`else if` on that string and every arm is one or two calls into
`ImageProcessor`, so *the class is thin and the arms are wherever the arithmetic lives*.
That shape decides how much of it is here.

**Sixteen arms are built and three refuse**, which is
[#307](https://github.com/aseeber/PyFiji/issues/307)'s answer to the seventeen #95 left named.
#95 asked for `Process ▸ Math ▸ Multiply...`, whose one smFRETanalyzer call site is
`ip.multiply(1.0/255.0)` in `createOverlapMask`; `div` came with it because
`ImageMath.java:63-67` is `ip.multiply(1.0/mulValue)` behind one guard, so refusing it would
have meant writing a `NotTranscribed` for arithmetic that is already here — the shape
[ADR 0018](../../../docs/adr/0018-refusal-classes.md) calls a lie about a class PyFiji has.

**What #307 found is that the same argument applied to twelve more arms, and the first
sentence of this docstring is why.** If the class is thin and the arms are wherever the
arithmetic lives, then seventeen refusals naming seventeen different `ImageProcessor` methods
were, between them, naming **four**: `ImageProcessor.process`'s 256-entry table and the three
`process` overrides. PyFiji had one arm of each of three of them. So the cost of fourteen rows
was twelve `case` labels in four switch statements, and the seventeen sentences had been
pricing the *menu* rather than the code underneath it.

The three that still refuse each name a different kind of missing thing — a widget, a field
this project put elsewhere, a language — and none of them is arithmetic. See `MENU_GAPS`.

WHY THE ROWS STILL DO NOT CLICK
==============================

`ImageMath` is an `ExtendedPlugInFilter`, so a click goes through `PlugInFilterRunner`,
built at #106. `showDialog` asks `GUI.newNonBlockingDialog` for a preview checkbox and gets
the plain `GenericDialog` this repo already had, exactly as `GaussianBlur`'s does — the
else-arm [#145](https://github.com/aseeber/PyFiji/issues/145) measured. So **all sixteen
labels run**, and what each answers is arithmetic asserted cell for cell against the
reference's own measured rows; `tests/test_image_math.py` is where the count lives.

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

**And the reference can now be re-taken without a human at a keyboard**:
`.venv/Scripts/python.exe tools/image_math_survey.py --measure` runs the `jjs` step its header
used to only document, which is `tools/affine_fit_survey.py:896`'s pattern applied to this
reference. #307 needed it before it could measure anything, so the first thing that ticket did
was re-take the existing 423 rows and check they came back byte-identical.
"""
from __future__ import annotations

import numpy as np

from pyfiji.ij1 import image_plus, image_processor
from pyfiji.ij1.plugin_filter import (
    DOES_ALL,
    DONE,
    KEEP_PREVIEW,
    PARALLELIZE_STACKS,
    SUPPORTS_MASKING,
)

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
#: than copied out of the source — which is #87's caution.
#:
#: **Four of the other six statics are now here for the same reason and by the same rule**
#: ([#307](https://github.com/aseeber/PyFiji/issues/307)): their arms are built, so the `arms`
#: group can drive each of them with the field left alone and record what ij1 does to a ramp.
#: A default nothing measures is what this file declined to hold, and the fix was never a
#: better reading of `:21-26` — it was giving the value a caller.
#:
#: **Both of the two that used to be absent have arrived, and the sentence that said so
#: had been false for twenty-two tickets.** It gave `defaultGammaValue` to a row held up
#: by a slider widget; #556 built the widget and the static came with it.
#: `defaultMacro` is `default_macro()` since
#: [#578](https://github.com/aseeber/PyFiji/issues/578) and is still not a literal, because
#: its initialiser reads a preference — `MACRO_KEY` is the part of it that is a fact, and
#: the module docstring says why merely resolving the class is a measurement hazard.
#:
#: **Nothing could see the first clause go stale, and the reason is this module's own
#: `MENU_GAPS`.** `claim_audit` exempts a claim whose row is in `MECHANISM_GAPS`, and
#: `Macro...` was in it — so every *"waits on"* sentence anywhere in this file was exempt
#: for as long as any one row of the class refused. The sentence fell out on the commit
#: that emptied the table, which is #571's rule (*a refusal is only audited once it stops
#: refusing*) one level up: **a module is only audited once its last row stops refusing.**
DEFAULT_MUL_VALUE = 1.25

#: `:21` — `defaultAddValue`, shared by the `add`, `sub` and `set` arms through `addValue`
#: (`:37`). Measured by the `arms` group's three `default` rows, which leave the field alone.
DEFAULT_ADD_VALUE = 25.0

#: `:23` and `:24` — `defaultMinValue` and `defaultMaxValue`. The pair is the reason
#: *Min...* and *Max...* are not symmetric out of the box: a click-through *Min* raises
#: nothing (every pixel is already >= 0) and a click-through *Max* clips a 16-bit image to
#: 255. Both measured rather than read.
DEFAULT_MIN_VALUE = 0.0
DEFAULT_MAX_VALUE = 255.0

#: `:25` — `defaultAndValue`, and it is a **string** because the three bitwise arms take one:
#: `getBinaryValue` puts it in a text field and `Integer.parseInt(andValue, 2)` reads it back
#: in base 2, so the number this stands for is 240 and the eight characters are what the
#: dialog holds.
DEFAULT_AND_VALUE = "11110000"

#: `:26` — `defaultGammaValue`, and it is the one default in this class that is also a
#: **restore**: `dialogItemChanged:497` puts it back on the instance whenever a previewing
#: dialog's number leaves `0.05 .. 5.0`, and `run:103` puts it back again on the way through.
#: So an out-of-range gamma is not merely refused, it silently resets the field to 0.5 —
#: twice, by two different statements, and neither of them tells the user.
#:
#: 0.5 is also **darker than the identity**, which no other default here is: `Add`'s 25 and
#: `Multiply`'s 1.25 brighten and `Min`/`Max`'s 0 and 255 are the ends of a byte's range,
#: where a click-through `Gamma...` raises every mid-tone. `command-effects.tsv:306` is that
#: click on both specimens and the two `img.px` digests are the measurement.
DEFAULT_GAMMA_VALUE = 0.5

#: `lastMulValue`, `:31` — the first of the `last*` statics to get a built arm, added by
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

#: `lastAddValue`, `lastMinValue`, `lastMaxValue` and `lastAndValue` — `:29`, `:32`, `:33`,
#: `:34`. Four more of the same rule, and the sharing is wider than `mul`/`div`'s: `add`,
#: `sub` and `set` all read and write `lastAddValue`, and all three bitwise arms share
#: `lastAndValue`. So *Set...* opens at whatever *Add...* was last given, on an image that
#: has nothing to do with the one *Add* was run on.
#:
#: **Module-level and not class-level, because ij1's are `static`.** A second `ImageMath`
#: sees the first one's values, which is the behaviour, and `show_dialog` is where the two
#: `interactive` reads that copy them in and out are transcribed.
LAST_ADD_VALUE = DEFAULT_ADD_VALUE
LAST_MIN_VALUE = DEFAULT_MIN_VALUE
LAST_MAX_VALUE = DEFAULT_MAX_VALUE
LAST_AND_VALUE = DEFAULT_AND_VALUE
LAST_GAMMA_VALUE = DEFAULT_GAMMA_VALUE

#: `lastMacro`, `:35` — the seventh and the one that was absent until
#: [#578](https://github.com/aseeber/PyFiji/issues/578). `None` means *not yet read*, which
#: is the deferral `default_macro` exists for; it is seeded on the first `show_dialog` and
#: written back from `macro2` at `:473`.
LAST_MACRO: str | None = None


def default_macro() -> str:
    """`defaultMacro`, `ImageMath.java:27` — **a static field initialiser that reads a
    preference**, deferred to a function for the two reasons the module docstring gives.

        private static String defaultMacro = Prefs.get(MACRO_KEY, "v=v+50*sin(d/10)");

    Deferred and not a module-level constant: `file_saver.get_jpeg_quality` is the same
    arrangement, and here the read is also #89's hazard in its sharpest form — merely
    *importing* this module would touch `ijPrefs`, so a reference that resolved the class
    before recording the preference state would have lost the measurement.

    `prefs.MATH_MACRO` carries the key's leading dot, which is `Prefs.get`'s own and the
    spelling `command-effects.tsv:315`'s `prefs=(+.math.macro=…)` uses.
    """
    from pyfiji.ij1 import prefs

    return prefs.get(prefs.MATH_MACRO)


#: `:235` — `int PCStart = 23`, the program-counter location the per-pixel re-entry starts
#: at, hard-coded against the exact wrapper `apply_macro` builds below.
#:
#: **It is an index into a token stream and not a line number**, and the arithmetic is
#: worth having in one place because nothing in ij1 checks it: `var v,x,y,z,w,h,d,a;` is
#: seventeen tokens (the keyword, eight names, seven commas and the semicolon),
#: `function dummy() {}` is six more, and 17+6 is 23. `docs/wayfinder/macro-reference.tsv`'s
#: `tok` group has a `wrapper` case that is this exact source, so the 23 is graded against
#: ij1's own `code[]` rather than counted here. Change a character of the wrapper and the
#: row runs the wrong statement on every pixel after the first with no error at all.
PC_START = 23

#: `:246-247` — the wrapper, whose two halves do different jobs. The `var` line declares
#: the eight bindings so `setVariable` has slots to write; `function dummy() {}` is there
#: so that `pgm.hasVars && pgm.hasFunctions` is true at `Interpreter.java:90`, which is the
#: only thing that makes the eight **globals** rather than locals — and only globals
#: survive `run(PCStart)`'s `topOfStack = topOfGlobals`.
MACRO_WRAPPER = "var v,x,y,z,w,h,d,a;\nfunction dummy() {}\n{macro};\n"

#: `showDialog`'s two built arms, `:442-445` — `(title, prompt, digits)`.
#:
#: **`digits` is not the number of decimals shown**, it is `getValue`'s third argument, and
#: `getValue` then overrides it: `if (digits>0 || (int)defaultValue!=defaultValue) digits =
#: Math.max(Analyzer.getPrecision(), 1)` (`:149-150`). So the 2 here is never the digit count
#: that reaches a field — it is the flag that makes `Analyzer.getPrecision()` win. Recorded as
#: ij1's literal so the derivation stays visible; the preference half PyFiji does not read.
#:
#: **Only the built args**, for `DEFAULT_MUL_VALUE`'s reason: the two that are left out
#: (`gamma` is a *slider* at `:166-175`, `macro` a string field with a help URL at `:409-422`)
#: belong to refusals, so their titles would be strings no reference checks.
#: `test_show_dialog_refuses_by_name_and_names_one_mechanism` asserts the table is a subset of
#: `BUILT`, which is what keeps that true as arms arrive.
#:
#: **`digits` is 0 for every arm but `mul` and `div`** (`:438-461`), and 0 is not "no
#: decimals": `getValue`'s test is `digits>0 || (int)defaultValue!=defaultValue`, so a 0 with
#: an integral default leaves `digits` at 0 and a 0 with a fractional one still goes to
#: `Analyzer.getPrecision()`. The 2 on `mul`/`div` is the flag that makes the first half true
#: unconditionally. Recorded as ij1's literal so the derivation stays visible.
DIALOGS: dict[str, tuple[str, str, int]] = {
    "add": ("Add", "Value: ", 0),            # :438-439
    "sub": ("Subtract", "Value: ", 0),       # :440-441
    "mul": ("Multiply", "Value: ", 2),       # :442-443
    "div": ("Divide", "Value: ", 2),         # :444-445
    "min": ("Min", "Value: ", 0),            # :452-453
    "max": ("Max", "Value: ", 0),            # :454-455
    "set": ("Set", "Value: ", 0),            # :458-461, and see `show_dialog` for the
                                             # prompt RGB gets instead
}

#: `getBinaryValue`'s three arms, `:446-451` — `(title, prompt)`, and no digit count at all
#: because the field is a string field (`:158-165`). The prompt is `"Value (binary): "` on all
#: three, which is the only place ij1 tells the user the base.
BINARY_DIALOGS: dict[str, tuple[str, str]] = {
    "and": ("AND", "Value (binary): "),      # :446-447
    "or": ("OR", "Value (binary): "),        # :448-449
    "xor": ("XOR", "Value (binary): "),      # :450-451
}

#: `showDialog`'s RGB prompt for the `set` arm, `:459-460` — `boolean rgb = imp.getBitDepth()
#: ==24; String prompt = rgb?"Value (0-255): ":"Value: "`. **It is the only per-image text in
#: the whole method**, and it is a claim the arm does not enforce: `ColorProcessor.set(double)`
#: has no clamp, so typing 1000000 into a field labelled `(0-255)` writes 1000000. See
#: `color_processor.set_value`.
SET_RGB_PROMPT = "Value (0-255): "

#: The seventeen arms that refuse, and **what each names is the `ImageProcessor` method it
#: wants** rather than this class. `run` looks the arg up here, so an arg ij1 does not have at
#: all is a different message from one it has and PyFiji does not — which is the distinction
#: `report_shortfall` needs to tell a user whether they are waiting on a ticket.
#:
#: Written as a table and not as seventeen `raise` statements so that
#: `test_every_arm_of_the_menu_row_is_built_or_named` can assert the table covers exactly
#: `IJ_Props.txt`'s nineteen args minus the two built ones — a count no prose can keep true.
NOT_TRANSCRIBED: dict[str, str] = {
    # ~~*"ImageMath's gamma arm (ImageMath.java:97-105) **computes**, but its dialog cannot
    # be built: getGammaValue is gd.addSlider(...) and PyFiji's GenericDialog has no
    # slider"*~~ — [#307](https://github.com/aseeber/PyFiji/issues/307)'s wording, and
    # [#545](https://github.com/aseeber/PyFiji/issues/545) built the slider and found the
    # **first clause false**. The arm does not compute here: `:105` is `ip.gamma(gammaValue)`,
    # which is `ImageProcessor.java:2193`'s `process(GAMMA, value)`, and `GAMMA` is a
    # declared absence in at least two of the four processors —
    # `float_processor.process:433` and `short_processor.process:266` both name it and both
    # say *"have no caller in PyFiji"*, which was true right up until this row needed one.
    #
    # So this row waited 238 tickets on a widget while the arithmetic behind it was absent
    # too, and nothing could see that because the sentence asserted the opposite. **A
    # refusal that says what a row *does* have is a claim like any other and wants the same
    # oracle**; this one had none, and `ImageProcessor.gamma`'s own `NotTranscribed` was
    # three modules away saying the opposite in as many words.
    #
    # **The first draft of the sentence below said the two processor arms were "named
    # absences" and that phrase cost 17 rows**, because it is `silent_arms.INLINE_MARKER`
    # verbatim and this module had never carried one: writing it here put `ij1/image_math.py`
    # into that sweep's corpus, and `ROW_EXPOSURE` rose by `Process ▸ Math`'s whole built set
    # rather than by anything that had changed. #535's *"corpus membership is a grep, so a
    # docstring edit is a scope edit"*, met for the first time from **inside** a refusal
    # string rather than a heading — and the reason the wording is "refuse by name" instead.
    # The phrase is a convention for a module's own absences; these two belong to
    # `float_processor` and `short_processor`, which carry it themselves.
    # **RETIRED ([#556](https://github.com/aseeber/PyFiji/issues/556)).** The sentence read:
    #
    #     ImageProcessor.gamma (ImageProcessor.java:2193), which ImageMath's gamma arm calls
    #     at ImageMath.java:105 and which is process(GAMMA, value) over the four processors
    #     -- FloatProcessor.process's GAMMA arm (:472-477) and ShortProcessor.process's
    #     (:518-523) both refuse by name in ij1/ today. getGammaValue
    #     (ImageMath.java:166-175) is built since #545: its gd.addSlider("Value:", 0.0, 5.0,
    #     value, 0.02) lays out, so the row can be given its number and then has nothing to
    #     do with it
    #
    # Every clause of it was true and the count in it was the thing worth keeping: **four
    # processors, three arithmetics.** `ByteProcessor` and `ColorProcessor` share
    # `ImageProcessor`'s 256-entry table (the `private` method's consequence, which
    # `image_processor.process_table`'s docstring is about), `ShortProcessor` normalises by
    # `getMax()-getMin()`, and `FloatProcessor` is a bare power with a `v1<=0f` guard. So
    # paying this name was *one* `TABLE_OPS` entry, one new table arm and two new switch
    # arms, and the sentence's own "four processors" would have had a reader expecting four.
    # ~~`nan`~~ named `a processor-level threshold` from
    # [#307](https://github.com/aseeber/PyFiji/issues/307) until
    # [#518](https://github.com/aseeber/PyFiji/issues/518), which **built the arm without
    # moving ADR 0007**. The refusal read `setBackgroundToNaN` as asking a `Plane` for a
    # field ADR 0007 put on the `ImagePlus`; what it missed is `:179`'s latch. `lower` and
    # `upper` are instance fields filled **once**, from the *first* processor the runner
    # hands over, which is `imp.getProcessor()` — in ij1 the very object
    # `ImagePlus.setThreshold` wrote to. So ij1 reads the image's threshold too, once, and
    # `image_plus.min_threshold` is that read under ADR 0007's merge.
    #
    # **That makes it the second entry of this table retired by reading a guard rather than
    # by building a mechanism**, and the pair is worth holding together: `gamma` below is
    # still a widget away and `macro` is still a language away, where this one was never
    # anything but a sentence about where a field lives. Three different kinds of missing
    # became two, and the one that went was the one that was not really missing.
    # **RETIRED ([#578](https://github.com/aseeber/PyFiji/issues/578)).** The sentence read:
    #
    #     ImageMath's macro arm (ImageMath.java:136-137) needs applyMacro
    #     (ImageMath.java:230-397), which runs ij.macro.Interpreter over every pixel with
    #     v, x, y, z, w, h, d and a bound per iteration -- the macro language, which
    #     PyFiji does not have
    #
    # Every clause true, and the one worth keeping is the arithmetic the last one hid:
    # *the macro language* priced this row at `ij/macro/`'s 11,587 lines, and what the row
    # actually needs is `Tokenizer`, `Program`, the `Interpreter` core and **sixteen** of
    # `Functions`' four hundred built-ins. The other 384 are refused by their own names in
    # `functions.py`, one message each, so a macro that reaches one says which. A refusal
    # that names a *package* prices the package; this one named a language.
    #
    # **And it was the last of the three.** `nan` went at #518 by reading a guard, `gamma`
    # at #556 by building three arithmetics behind one widget, and this one by building a
    # mechanism — so the three kinds of missing thing the module docstring named in #307
    # are now gone in three different ways, and the one that cost most is the one whose
    # sentence named a thing rather than a method.
}

#: `:416` — `getMacro`'s `addMessage`, the only multi-line one in this class and the
#: only place the eight bindings are named to the user. The trailing newline is ij1's
#: and is load-bearing for the layout: `GenericDialog.add_message` splits on the
#: newline, so the string ends in an empty third line.
MACRO_HELP = ("v=pixel value, x,y&z=pixel coordinates, w=image width,\n"
              "h=image height, a=angle, d=distance from center\n")

#: `IJ.error("Gamma must be between 0.05 and 5.0")` at `:101` and
#: `IJ.showStatus("Gamma must be between 0.05 and 5.0")` at `:498` — **the same eight words
#: through two different channels**, which is why they are one constant here and two literals
#: in ij1. The `IJ.error` overload is the one-argument form, so the message box's title is
#: `IJ.error`'s default *"ImageJ"* and not `"Gamma"`; `ij.py`'s `error` records both arms.
#:
#: There is no third spelling: the dialog itself carries no range hint, so a user who drags
#: the slider past 5.0 sees the status line and a user who types 6 and presses OK sees the
#: box, and nothing on the dialog said 0.05 to 5.0 before either happened. The slider's own
#: span is `0.0 .. 5.0` (`:172`), which **includes** 0.0 and therefore includes 49 scaled
#: positions the guard rejects.
GAMMA_RANGE_MESSAGE = "Gamma must be between 0.05 and 5.0"

#: `GraphicsEnvironment.isHeadless()` at `ImageMath.java:168`, which is the **only** call to
#: it in this class and one of a handful in ij1's tree. It is `False` under ADR 0001's
#: install, because Fiji draws windows; a module constant rather than a function because
#: PyFiji has no `GraphicsEnvironment` to ask and the answer is a property of the target
#: rather than of the run. `_get_gamma_value` is the one reader and it keeps **both** arms.
HEADLESS = False

#: `IJ.error("NaN Backround", ...)`'s title at `:184` — **ij1's own misspelling**, one `g`
#: short of the row's label, and `command-effects.tsv:313` carries it in both specimens'
#: `log=` so it is a measured string rather than a typo to tidy.
NAN_ERROR_TITLE = "NaN Backround"

#: `:184`'s body, before the image's own `\n"title"` is appended. The colon is ij1's and the
#: title that follows it is on a line of its own.
NAN_ERROR_MESSAGE = "Thresholded 32-bit float image required:"

#: The seventeen args `run` answers, and `IJ_Props.txt`'s `math01` to `math19` less the two
#: above. Fourteen of them arrived with
#: [#307](https://github.com/aseeber/PyFiji/issues/307), which is the ticket for the
#: seventeen rows #95 left named; `mul` and `div` are #95's and #145's, and `nan` is
#: [#518](https://github.com/aseeber/PyFiji/issues/518)'s.
BUILT: frozenset[str] = frozenset({
    "mul", "div", "add", "sub", "set", "and", "or", "xor", "min", "max", "gamma",
    "log", "exp", "sqr", "sqrt", "abs", "reciprocal", "nan", "macro"})

#: `showDialog`'s numeric arms and which instance field each fills — `:436-461`. `add`,
#: `sub` and `set` share `addValue`, which is ij1's own arrangement and not a simplification:
#: typing 25 into *Add* and then opening *Subtract* offers 25 back, per JVM and not per image,
#: exactly as `mul` and `div` share `mulValue`.
NUMERIC_FIELDS: dict[str, str] = {
    "add": "add_value", "sub": "add_value", "set": "add_value",
    "mul": "mul_value", "div": "mul_value",
    "min": "min_value", "max": "max_value",
}

#: The three arms whose argument is a **binary string** rather than a number, `:70`, `:77`
#: and `:84`. `getBinaryValue` is a `gd.addStringField`, so what reaches `run` is text and
#: `Integer.parseInt(value, 2)` is what makes it a number — see `run`'s `_parse_binary`.
BITWISE: dict[str, int] = {
    "and": image_processor.AND,                           # :70
    "or": image_processor.OR,                             # :77
    "xor": image_processor.XOR,                           # :84
}

#: The five arms that are one `process` op and nothing else. `sub` is **not** here because
#: `ImageProcessor.subtract(double)` is `add(-value)` (`:2173-2175`) and the negation is the
#: arm's own line; `min` and `max` are not here because each follows its op with a
#: conditional `resetMinAndMax`; `set` is not here because RGB takes an override.
PLAIN_OPS: dict[str, int] = {
    "add": image_processor.ADD,                           # :57-58
    "log": image_processor.LOG,                           # :108-109
    "exp": image_processor.EXP,                           # :110-111
    "sqr": image_processor.SQR,                           # :112-113
    "sqrt": image_processor.SQRT,                         # :114-115
}


def _distance(dx: int, dy: int) -> float:
    """`getD`, ImageMath.java:399-401 — `Math.sqrt(dx*dx + dy*dy)`.

    **`dx` and `dy` are `int`s and the products are computed in `int`**, so the squares
    wrap at 2^31 before the `double` widening. Unreachable for any image this port can
    hold — it would take a half-width past 46,341 — and spelled as ij1 does so the next
    reader does not have to re-derive that.
    """
    import math as _math

    return _math.sqrt(float(dx * dx + dy * dy))


def _angle(y: int, x: int) -> float:
    """`getA`, ImageMath.java:403-407 — `atan2`, folded into 0..2π.

        double angle = Math.atan2(y, x);
        if (angle<0) angle += 2*Math.PI;

    **The arguments are swapped relative to the call site's reading**: `:281` is
    `getA((h-y-1)-h2, x-w2)`, so the *row* goes in first and the method's own parameters
    are named `(y, x)`. The `h-y-1` is a flip, so the angle grows anticlockwise from the
    image's bottom-left rather than clockwise from its top-left.
    """
    import math as _math

    angle = _math.atan2(float(y), float(x))
    if angle < 0:
        angle += 2 * _math.pi
    return angle


def _clamp(value: float, upper: int) -> int:
    """`(int)v` then `if (v2<0) v2=0; if (v2>upper) v2=upper;` — `:284-287`, `:365-368`.

    The cast comes **first**, which is why this takes `java_math.cast_int` rather than
    `int()`: a macro that leaves `v` at NaN writes 0, and one that leaves it at an
    infinity writes the clamp's own end rather than raising.
    """
    from pyfiji.ij1.java_math import cast_int

    v2 = cast_int(value)
    if v2 < 0:
        v2 = 0
    if v2 > upper:
        v2 = upper
    return v2


def _blank_like(pixels):
    """The fresh output buffer `:271`, `:296`, `:352` and `:376` allocate for
    `hasGetPixel` — a Java array, so every element is zero. See `apply_macro`."""
    return np.zeros_like(pixels)


def _rgb_pixel(interp, rgb: int, has_get_pixel: bool) -> int:
    """`:305-328` — the 24-bit arm's inner body, which runs the macro **three times**.

    Once per channel, each clamped to 0..255 on its own, and the alpha is forced to
    `0xff000000` on the way out. The `hasGetPixel` arm is the exception and runs it
    **once** over the whole packed int, so a macro that mentions `getPixel` sees an RGB
    pixel as a single number in the millions where one that does not sees three bytes.
    Same macro text, two meanings, decided by a word appearing anywhere in it.
    """
    from pyfiji.ij1.java_math import cast_int

    if has_get_pixel:                                         # :307-310
        interp.set_variable("v", float(rgb))
        interp.run(PC_START)
        return cast_int(interp.get_variable("v")) & 0xFFFFFFFF
    channels = []
    for shift in (16, 8, 0):                                  # :312-326, red, green, blue
        interp.set_variable("v", float((rgb >> shift) & 0xFF))
        interp.run(PC_START)
        channels.append(_clamp(interp.get_variable("v"), 255))
    red, green, blue = channels
    return 0xFF000000 | (red << 16) | (green << 8) | blue     # :327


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
        #: `:37-42`, the instance copies of the statics. `:38` is
        #: `private double mulValue = defaultMulValue`, so an `ImageMath` nobody configures
        #: multiplies by 1.25 — which #95's reference measures rather than assumes, and the
        #: four beside it are #307's four `default` rows in the `arms` group.
        #:
        #: `gammaValue` joined at [#556](https://github.com/aseeber/PyFiji/issues/556) and
        #: `macro` at [#578](https://github.com/aseeber/PyFiji/issues/578), which was the
        #: last of the six to arrive and is the only one whose default is not a literal —
        #: `:43` is `private String macro = defaultMacro`, and `defaultMacro` is a
        #: preference read. `default_macro()` is the deferral and says why.
        self.mul_value = DEFAULT_MUL_VALUE
        self.add_value = DEFAULT_ADD_VALUE                # :37
        self.min_value = DEFAULT_MIN_VALUE                # :39
        self.max_value = DEFAULT_MAX_VALUE                # :40
        self.and_value = DEFAULT_AND_VALUE                # :41
        self.gamma_value = DEFAULT_GAMMA_VALUE            # :42
        self.macro = None                                 # :43, lazily `default_macro()`
        #: `:17` — `macro2`, which is **not** `macro`: the listener writes the *entered*
        #: text here and `applyMacro:221-222` copies it over `macro` only when the filter
        #: actually runs. `None` until a dialog has been laid out, and `:221`'s
        #: `if (macro2==null) return` is what makes a programmatic `run(ip)` with no dialog
        #: a silent no-op rather than an error.
        self.macro2 = None
        #: `:16` — `private double lower=-1.0, upper=-1.0`, and **the pair is a latch rather
        #: than a setting**: `setBackgroundToNaN` fills them from the image's threshold the
        #: first time it runs and `:179`'s `lower==-1.0 && upper==-1.0` is false ever after.
        #: That is what makes a 17-slice stack read one threshold and not seventeen, and it
        #: is the whole of why this arm is buildable under ADR 0007 — see
        #: `_set_background_to_nan`. ij1 has no other writer, so `-1.0` is not a sentinel a
        #: dialog can restore.
        self.lower = -1.0                                 # :16
        self.upper = -1.0                                 # :16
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
        from pyfiji.ij1.ij import IJ

        if self.canceled:                                     # :55-56
            return plane

        arg = self.arg
        if arg in PLAIN_OPS:                                  # :57-58, :108-115
            return self._process(plane, PLAIN_OPS[arg], self.add_value, roi)
        if arg == "sub":                                      # :59-60
            # `ImageProcessor.subtract(double)` is `add(-value)` (`:2173-2175`) on every one
            # of the four processors — there is no SUB op code at all. So a subtraction is
            # the ADD table built from a negated argument, and `subtract(-0.0)` and
            # `add(0.0)` are the same table: the negation happens in `double` before any
            # `(int)` cast, which is why it is written here and not inside the arm.
            return self._process(plane, image_processor.ADD, -self.add_value, roi)
        if arg == "mul":                                      # :61-62
            return self._process(plane, image_processor.MULT, self.mul_value, roi)
        if arg == "div":                                      # :63
            if self.mul_value == 0.0 and self.imp.bit_depth() != 32:        # :64
                return plane                                                # :65
            with np.errstate(divide="ignore"):
                reciprocal = float(np.float64(1.0) / np.float64(self.mul_value))
            return self._process(plane, image_processor.MULT, reciprocal, roi)   # :67
        if arg in BITWISE:                                    # :68-88
            parsed = self._parse_binary()
            if parsed is None:
                return plane
            return self._process(plane, BITWISE[arg], parsed, roi)
        if arg == "min":                                      # :89-92
            out = self._process(plane, image_processor.MINIMUM, self.min_value, roi)
            return self._reset_unless_byte(out)
        if arg == "max":                                      # :93-96
            out = self._process(plane, image_processor.MAXIMUM, self.max_value, roi)
            return self._reset_unless_byte(out)
        if arg == "gamma":                                    # :97-105
            # **The guard is not symmetric with the listener's.** `dialogItemChanged:496`
            # resets the field and vetoes only `if (previewing())`; this one puts up an
            # `IJ.error` and sets `canceled` only if *not* previewing and not already
            # cancelled — so a live preview drag past 5.0 silently snaps back to 0.5 with a
            # status line, and an OK-ed one gets a message box. Both arms reset the field.
            #
            # `!canceled` (`:99`) is what stops a 17-slice stack putting up seventeen
            # dialogs: the runner calls `run` once per slice and the first one latches.
            if self.gamma_value < 0.05 or self.gamma_value > 5.0:          # :98
                if not self.previewing() and not self.canceled:            # :99
                    self.canceled = True                                   # :100
                    IJ.error(GAMMA_RANGE_MESSAGE)                          # :101
                self.gamma_value = DEFAULT_GAMMA_VALUE                     # :103
                return plane
            return self._process(plane, image_processor.GAMMA,             # :105
                                 self.gamma_value, roi)
        if arg == "set":                                      # :106-107
            return self._process(plane, image_processor.SET, self.add_value, roi)
        if arg == "reciprocal":                               # :116-127
            if plane.bit_depth != 32:                         # :117
                self.canceled = True                          # :118
                return plane                                  # :119
            return self._reciprocal(plane, roi)
        if arg == "nan":                                      # :128-129
            return self._set_background_to_nan(plane)         # :129
        if arg == "abs":                                      # :130-135
            # **The predicate is `Calibration`'s and not `ShortProcessor`'s**, and the two
            # can disagree — see `image_processor.is_signed_16_bit`, which is the *other*
            # one. `imp.getCalibration()` is what this arm asks, so a 16-bit processor
            # carrying the signed calibration *table* but hung on an uncalibrated image
            # declines here, and one whose image is calibrated does not.
            signed = self.imp is not None and self.imp.calibration.is_signed_16bit()
            if plane.image_type == image_plus.GRAY32 or signed:              # :131
                out = self._process(plane, image_processor.ABS, 0.0, roi)    # :132
                return image_processor.reset_min_and_max(out)                # :133
            self.canceled = True                                             # :135
            return plane
        if arg == "macro":                                    # :136-137
            return self._apply_macro(plane, roi)              # :137
        # ij1's chain has no `else`: an unknown arg falls off the end of `run` and the
        # processor is returned untouched (`:138-140`). Transcribed as that, and not as an
        # error, because `Executer` reaching this class with an arg outside the table would
        # mean the *command table* was wrong and a silent no-op is what ij1 would do.
        return plane

    def _parse_binary(self):
        """`Integer.parseInt(andValue, 2)` and its `catch`, ImageMath.java:69-74.

        The `and` arm's copy; `or` (`:76-81`) and `xor` (`:83-88`) are the same six lines with
        one method name changed, which is why one helper serves all three.

            try { ip.and(Integer.parseInt(andValue,2)); }
            catch (NumberFormatException e) {
                andValue = defaultAndValue;
                IJ.error("Binary number required");
            }

        Three things the shape decides, and the `arms` group's `bad` row measures all three.

        **The `try` wraps the call as well as the parse**, but only the parse can throw the
        exception it catches, so the arm is exactly: parse, and on failure put the field back
        and say so. Returning `None` rather than raising is that structure — ij1 leaves `run`
        with the pixels untouched and *without* setting `canceled`, so a stack's next slice
        tries again and errors again, once per slice.

        **`IJ.error` takes one argument, so it aborts the macro — and the reason is not the
        one this docstring gave for four tickets.** It said `abortMacro` is `title!=null`
        (`IJ.java:843`) and a null title therefore leaves the macro running. That reads the
        two-argument body and stops there: the one-argument form is `IJ.java:823-829` and its
        *last statement* is `Macro.abort()`, unconditionally for any thread that is not
        JavaScript — which its own javadoc says in as many words, *"If a macro or JavaScript
        is running, it is aborted"*. The `abortMacro` flag it does not set is only about the
        two-argument path's own abort three lines earlier, so a bad binary number in a macro
        cancels it after all. The two-argument `IJ.error` three arms away, in
        `setBackgroundToNaN`, gets there by the other route.

        Found by [#351](https://github.com/aseeber/PyFiji/issues/351), whose four rows refuse
        through a one-argument `IJ.error` and whose measured cells all carry
        `threw=java.lang.RuntimeException: Macro canceled` beside the log line — the cell
        contradicted the sentence. Nothing about PyFiji's behaviour moved: `ij.error` aborts
        for a single positional because it lands in `title`, which is the right observable
        reached by a third route again. `docs/wayfinder/edm-rows.md` §6.

        **The base is 2 and `Integer.parseInt` is stricter than a reader expects**: it accepts
        a leading `-`, so `-1` parses to -1 and `and(-1)` is the identity mask, and it rejects
        a leading `+0b`, spaces and any digit above 1. Python's `int(s, 2)` accepts `_`
        separators and a `0b` prefix, which Java's does not, so the parse is written out
        rather than delegated.
        """
        from pyfiji.ij1.ij import IJ

        text = str(self.and_value)
        body = text[1:] if text[:1] in "+-" else text
        if body and all(c in "01" for c in body):
            parsed = int(text, 2)
            # Java's `parseInt` throws for anything outside `int`; the callers below all
            # narrow to `int` anyway, so the bound is checked here where the exception is.
            if -(2 ** 31) <= parsed <= 2 ** 31 - 1:
                return parsed
        self.and_value = DEFAULT_AND_VALUE                    # :72
        IJ.error("Binary number required")                    # :73
        return None

    def _reset_unless_byte(self, plane):
        """`if (!(ip instanceof ByteProcessor)) ip.resetMinAndMax()`, ImageMath.java:91-92.

        The `min` and `max` arms are the only two that touch the display range themselves,
        and the condition is a **class test rather than a bit depth**: `ColorProcessor` is not
        a `ByteProcessor`, so an RGB image is reset even though its range is a pair of field
        initialisers with no scan behind them and the reset cannot move it.

        Transcribed as the test ij1 makes rather than as its effect, because the effect is
        type-dependent and the test is not: on 16-bit the reset replaces the pre-op range
        `process` had just cached with a scan of the *new* pixels, which is the one place a
        `Process ▸ Math` row deliberately undoes `process`'s own side effect.
        """
        if plane.image_type in (image_plus.GRAY8, image_plus.COLOR_256):
            return plane
        # **And at the image too** — see `_reset_image_min_and_max`, which is why this is
        # a method on the instance since #578 rather than the `staticmethod` it was. The
        # `Plane` half is what `run`'s caller gets back; the image half is what
        # `command-effects.tsv`'s `Min...` and `Max...` cells record.
        self._reset_image_min_and_max()
        return image_processor.reset_min_and_max(plane)

    @staticmethod
    def _reciprocal(plane, roi):
        """The `reciprocal` arm, ImageMath.java:116-127 — **not a `process` op at all**.

            if (ip.getBitDepth()!=32) { canceled = true; return; }
            Rectangle roi = ip.getRoi();
            for (int y=roi.y; y<(roi.y+roi.height); y++)
                for (int x=roi.x; x<(roi.x+roi.width); x++) {
                    float value = ip.getf(x,y);
                    ip.setf(x,y,value==0f?Float.NaN:1f/value);
                }

        A `getf`/`setf` loop written out in the plugin, which is why it is the one arm with no
        `ImageProcessor` method behind it and the one whose roi is read from the processor
        rather than walked by `process`. PyFiji's `run` is handed the rectangle by
        `plugin_filter_runner`, so the two agree without a processor-level roi.

        **`1f/0f` is not what happens.** The `value==0f` test comes first and writes
        `Float.NaN`, so a zero pixel becomes NaN rather than `+Infinity` — and `-0.0f == 0f`
        is true in Java, so a negative zero takes the same branch. Every other pixel gets a
        genuine float division, including one that was already NaN (`NaN==0f` is false, and
        `1f/NaN` is NaN, so it stays), and `1f/Infinity` is 0.

        **The refusal sets `canceled` and returns**, so a 17-slice 8-bit stack does nothing on
        the first slice and then nothing on the remaining sixteen for a *different* reason:
        `run`'s first two lines see `canceled` and leave immediately. It never reaches
        `IJ.error`, so a click on an 8-bit image is silent. The guard itself is in `run`,
        beside the other two arms that decline that way.
        """
        x, y, w, h = roi if roi is not None else (0, 0, plane.width, plane.height)
        pixels = plane.pixels.copy()
        window = pixels[y:y + h, x:x + w]
        with np.errstate(divide="ignore", invalid="ignore"):
            # `float_processor.java_float` is not needed: both operands are already
            # `float32`, so numpy's division is the single-rounding one Java's `1f/value` is.
            recip = np.float32(1.0) / window
        pixels[y:y + h, x:x + w] = np.where(window == np.float32(0),
                                            np.float32("nan"), recip)     # :124
        return plane.like(pixels)

    def _set_background_to_nan(self, plane):
        """`setBackgroundToNaN(ImageProcessor)`, ImageMath.java:178-204 — ij1's own
        *"Set non-thresholded pixels in a float image to NaN."*

            if (lower==-1.0 && upper==-1.0) {
                lower = ip.getMinThreshold();
                upper = ip.getMaxThreshold();
                if (lower==ImageProcessor.NO_THRESHOLD || !(ip instanceof FloatProcessor)) {
                    String title = imp!=null?"\\n\\""+imp.getTitle()+"\\"":"";
                    IJ.error("NaN Backround", "Thresholded 32-bit float image required:"+title);
                    canceled = true;
                    return;
                }
            }
            if (!(ip instanceof FloatProcessor)) return;
            ... for every pixel: if (v<lower || v>upper) pixels[...] = Float.NaN;
            ip.resetMinAndMax();

        THE ADR 0007 CONFLICT, AND WHY THIS ARM IS BUILDABLE WITHOUT TOUCHING IT
        =======================================================================
        [#518](https://github.com/aseeber/PyFiji/issues/518) was raised to ask whether
        reading the **image's** threshold here is faithful to ij1's `ip.getMinThreshold()`,
        and to refuse the arm by name if it is not. It is faithful, and the reason is
        `:179`'s latch rather than anything about where the field lives:

        * `lower`/`upper` are **instance** fields that this method fills **once**. A second
          call finds them at something other than `-1.0` and never asks the processor again.
          So across a whole stack ij1 reads exactly one threshold, from the processor the
          runner handed it **first**.
        * That first processor is `imp.getProcessor()` — `ImageMath`'s flags are
          `DOES_ALL|SUPPORTS_MASKING|KEEP_PREVIEW|PARALLELIZE_STACKS` (`:11`) with no
          `DOES_STACKS`, so `PlugInFilterRunner` starts from the current slice's processor,
          which in ij1 *is* the one `ImagePlus.setThreshold` wrote to
          (`ImagePlus.java:508-520`). Every later slice's processor is a fresh
          `ImageStack.getProcessor`, carries no threshold at all, and is never asked.

        So ij1's single read is a read of the image's threshold, and `image_plus`'s
        `min_threshold`/`max_threshold` are that same pair under ADR 0007's merge. This is
        `image_statistics._limit_to_threshold`'s ruling one class along and with the same
        shape: **the plane cannot answer and the method is handed the image**, so there is
        nothing to refuse. `image_statistics.get_statistics` still refuses the `LIMIT` bit,
        because its subject really is a bare `Plane`.

        **What would make it unfaithful is a caller this port does not have**: an
        `ImageMath` whose `imp` is null, or one handed a processor thresholded apart from
        its image. ij1's own `:183` already guards the first (`imp!=null`), and the second
        is what ADR 0007 §4's #154 addendum says cannot exist here. `self.imp is None` below
        therefore reads `NO_THRESHOLD`, which is the answer an unthresholded processor
        gives, and takes ij1's error arm.

        WHAT THE RECORDED CELL IS
        =========================
        `docs/wayfinder/command-effects.tsv:313` is `THREW` on both specimens, with

            log=NaN Backround: Thresholded 32-bit float image required: \\n "s.tif" \\n ;
            threw=java.lang.RuntimeException: Macro canceled

        and the two specimens are an 8-bit and a 16-bit stack. **Both carry a threshold**
        (`thr=51-199` and `thr=61259-62009`), so `lower` is 51 or 61259 and the first
        disjunct of `:182` is false — it is the *second*, `!(ip instanceof FloatProcessor)`,
        that fires. A build that read the threshold wrongly and still errored would pass a
        shallower test; `tests/test_image_math.py` asserts the pair as well as the message.

        **`NaN Backround` is ij1's spelling**, missing an `g`, and it is the dialog title
        rather than the row's label. Kept, because the cell carries it.

        **Every statement of `:178-204` is below**, the `ip.resetMinAndMax()` at `:202`
        included -- it is `image_processor.reset_min_and_max`, the same call the `min`, `max`
        and `abs` arms make. This method therefore carries **no** *not transcribed* heading,
        and that is deliberate rather than an omission: `tools/silent_arms.py` reads such a
        heading as a claim that something is absent, so one written over a method with
        nothing missing would put this module's **nineteen** rows into that tool's blind-spot
        population for the sake of a sentence naming a call that is here. Measured, not
        guessed -- it moved `ROW_EXPOSURE` by 18 before the heading came back out.
        """
        from pyfiji.ij1.ij import IJ

        if self.lower == -1.0 and self.upper == -1.0:         # :179
            # `ip.getMinThreshold()`/`getMaxThreshold()` (`ImageProcessor.java:792-799`),
            # read off the `ImagePlus` under ADR 0007. See the docstring.
            self.lower = (image_plus.NO_THRESHOLD if self.imp is None
                          else self.imp.min_threshold)        # :180
            self.upper = (image_plus.NO_THRESHOLD if self.imp is None
                          else self.imp.max_threshold)        # :181
            if (self.lower == image_plus.NO_THRESHOLD         # :182
                    or plane.image_type != image_plus.GRAY32):
                title = ("" if self.imp is None               # :183
                         else "\n\"" + self.imp.title + "\"")
                IJ.error(NAN_ERROR_TITLE, NAN_ERROR_MESSAGE + title)      # :184
                self.canceled = True                          # :185
                return plane                                  # :186
        if plane.image_type != image_plus.GRAY32:             # :189-190
            return plane
        # `:191-201` — **the whole plane and not the roi**, unlike every other arm of this
        # class: the loop runs `y` over `height` and `x` over `width` with no `ip.getRoi()`
        # in sight, which is why a selection does not bound it. The comparison is `v<lower
        # || v>upper` on a `double` widened from the `float` store, so a pixel already NaN
        # fails both tests and survives -- Java's own NaN comparison rule, and numpy's.
        pixels = plane.pixels.copy()
        with np.errstate(invalid="ignore"):
            outside = (pixels < self.lower) | (pixels > self.upper)       # :197
        pixels[outside] = np.float32("nan")                   # :198
        return image_processor.reset_min_and_max(plane.like(pixels))      # :202

    def _apply_macro(self, plane, roi):
        """`applyMacro(ImageProcessor)`, ImageMath.java:220-228 — the **private** one.

            if (macro2==null) return;
            macro = macro2;
            ip.setSliceNumber(pfr.getSliceNumber());
            boolean showProgress = pfr.getSliceNumber()==1 && !Interpreter.isBatchMode();
            applyMacro(ip, macro, showProgress);
            if (pfr.getSliceNumber()==1) ip.resetMinAndMax();

        Six statements and three of them are about *which slice this is*. `resetMinAndMax`
        on slice 1 only is what `command-effects.tsv:315`'s `img.dmin`/`img.dmax` record —
        specimen b goes from the specimen's 60000..65535 to slice 1's own 61000..62294 —
        and it is the one arm of this class whose display-range effect is per-stack rather
        than per-plane.

        **`macro = macro2` is a write to the field the dialog seeded**, so a second pass
        over a stack re-reads the same text; and the null test is what makes a
        programmatic `run(plane)` with no dialog return the plane untouched.
        """
        from pyfiji.ij1.interpreter import Interpreter

        if self.macro2 is None:                               # :221
            return plane
        self.macro = self.macro2                              # :222
        slice_number = self.pfr.get_slice_number() if self.pfr is not None else 1
        show_progress = slice_number == 1 and not Interpreter.is_batch_mode()   # :224
        out = self.apply_macro(plane, self.macro, show_progress,
                               roi=roi, slice_number=slice_number)              # :225
        if slice_number == 1:                                 # :226
            self._reset_image_min_and_max()                   # :227
        return out

    def _reset_image_min_and_max(self):
        """`ip.resetMinAndMax()` where `ip` is the **image's** processor — the identity
        ij1 has for free and ADR 0007 takes away.

        `PlugInFilterRunner.processOneImage` hands a filter `imp.getProcessor()`, which in
        ij1 is the `ImagePlus`'s own `ip` field, and `getDisplayRangeMin/Max`
        (`ImagePlus.java:3126-3134`) read straight off it. So `ip.resetMinAndMax()` inside
        a filter has already changed the image. Here a `Plane` is a value and the runner
        writes only pixels back, so the reset has to be made at the image.

        **Three committed cells need it and only one of them is this ticket's.**
        `command-effects.tsv`'s `Min...`, `Max...` and `Macro...` each carry
        `img.dmin=61000; img.dmax=62294` on specimen b and `img.thr=none` on both, and
        before #578 this port answered the specimen's own 60000..65535 and left the
        threshold standing. `_reset_unless_byte` had been computing the right numbers
        since #307 and handing them to a `Plane` nobody read the range off.

        **The threshold is why this cannot be the runner's job.** `resetMinAndMax` clears
        it on three processors of four — `ShortProcessor:285` and `FloatProcessor` call
        `resetThreshold()` and `ByteProcessor:476-478` goes through `setMinAndMax(0,255)`,
        whose `:472` assigns `NO_THRESHOLD` — and on an 8-bit image that happens with the
        range not moving at all. A runner comparing the returned plane's range against the
        incoming one sees nothing to do and is wrong on specimen a; see
        `plugin_filter_runner._write_back`, where the attempt is recorded.

        `self.imp` is `setup`'s second argument. It is `None` for a direct `run(plane)`
        with no `setup`, which the survey's own groups do, and then there is no image to
        reset — ij1 cannot reach that state because its `ip` always belongs to something.
        """
        if self.imp is not None:
            self.imp.reset_min_and_max()

    @staticmethod
    def apply_macro(plane, macro, show_progress, *, roi=None, slice_number=1):
        """`applyMacro(ImageProcessor,String,boolean)`, ImageMath.java:230-397 — **public
        and static**, and the only door into the macro language this port has.

        One interpreter is built, run **once** over the whole wrapper to create the eight
        globals, and then re-entered at `PC_START` for every pixel with `v` and up to four
        more bindings rewritten in place. That is the shape worth holding on to: tokenizing
        is done once and the per-pixel cost is a walk of about a dozen tokens.

        `"v=" + macro` WHEN THERE IS NO `=` AT ALL (`:231-232`)
        -------------------------------------------------------
        So `sin(d/10)` is a legal entry and means `v=sin(d/10)`. The test is a bare
        `contains("=")`, so `v==1` — a comparison — is *not* rewritten and is then a legal
        expression statement that assigns nothing.

        `hasX`, `hasA`, `hasD`, `hasGetPixel` (`:237-240`)
        ---------------------------------------------------
        Four `pgm.hasWord` calls against a **separately tokenized** copy of the user's text
        (`:236`), not against the wrapper. Each one turns a per-pixel `setVariable` on, so
        a macro that does not mention `x` costs three fewer stack writes per pixel. The
        fourth does more than that — see below.

        **`hasGetPixel` ZEROES EVERY PIXEL OUTSIDE THE SELECTION.** When the macro mentions
        `getPixel`, `:271` allocates a *fresh* `pixels2` so that reads see the unmodified
        image, the loops write only the roi rectangle into it, and `:290` copies the whole
        `w*h` array back. Every pixel outside the roi is therefore the fresh array's zero.
        That is ij1's behaviour on all four depth arms and it is transcribed rather than
        tidied: a selection plus `getPixel` blanks the rest of the plane.

        `z` IS THE SLICE INDEX MINUS ONE AND IS SET ONCE (`:260`)
        ---------------------------------------------------------
        `w`, `h` and `z` are bound before the loops and never again, so `z` is zero-based
        where every other slice number in ij1 is one-based.

        Returns a new `Plane`, where ij1 mutates `ip`'s array — `run`'s own contract, and
        the reason the two output buffers below are explicit rather than aliased.
        """
        from pyfiji.ij1 import image_plus, prefs
        from pyfiji.ij1.ij import IJ
        from pyfiji.ij1.interpreter import Interpreter
        from pyfiji.ij1.java_math import cast_int
        from pyfiji.ij1.tokenizer import Tokenizer
        from pyfiji.ij1.window_manager import WindowManager

        if "=" not in macro:                                  # :231
            macro = "v=" + macro                              # :232
        temp = WindowManager.temp_current_image               # :233
        # `:234` — `new ImagePlus("", ip)`, which is what `Functions.getImage` finds. It
        # wraps the **unmodified** plane, which is only observable on the `hasGetPixel`
        # arm, where it is the whole point.
        source = image_plus.ImagePlus.from_array("", plane.pixels[None])
        WindowManager.set_temp_current_image(source)
        try:
            pgm = Tokenizer().tokenize(macro)                 # :236
            has_x = pgm.has_word("x")                         # :237
            has_a = pgm.has_word("a")                         # :238
            has_d = pgm.has_word("d")                         # :239
            has_get_pixel = pgm.has_word("getPixel")          # :240
            height, width = plane.pixels.shape[0], plane.pixels.shape[1]
            w2 = width // 2                                   # :243, integer division
            h2 = height // 2                                  # :244
            code = MACRO_WRAPPER.replace("{macro}", macro)    # :245-248
            interp = Interpreter()
            interp.run_with_argument(code, None)              # :251
            if interp.was_error():                            # :253
                return plane                                  # :255
            prefs.set(prefs.MATH_MACRO, macro)                # :257
            interp.set_variable("w", float(width))            # :258
            interp.set_variable("h", float(height))           # :259
            interp.set_variable("z", float(slice_number - 1))  # :260
            x0, y0, rw, rh = image_processor.set_roi(plane, roi)  # :262
            inc = rh // 50                                    # :263
            if inc < 1:                                       # :264
                inc = 1
            signed16 = image_processor.is_signed_16_bit(plane)  # :333
            pixels1 = plane.pixels
            # `:333-347` (signed 16-bit) writes directly through putPixelValue without
            # allocating a blank `pixels2` copy for `hasGetPixel`, so pixels outside the ROI
            # remain intact.
            fresh = (pixels1.copy() if signed16 or not has_get_pixel
                     else _blank_like(pixels1))
            c_table = plane.c_table if signed16 else None
            bit_depth = plane.bit_depth
            # Bit-exact vectorized fast path for pure numeric/branching macros
            # (no getPixel/loops/functions/strings/arrays/side-effects); any other
            # macro falls through to the scalar interpreter loop below.
            if not has_get_pixel and rw > 0 and rh > 0:
                env: dict[str, object] = {
                    "w": float(width),
                    "h": float(height),
                    "z": float(slice_number - 1),
                    "x": 0.0,
                    "d": 0.0,
                    "a": 0.0,
                }
                ys_g = np.arange(y0, y0 + rh, dtype=np.int64)[:, None]
                xs_g = np.arange(x0, x0 + rw, dtype=np.int64)[None, :]
                env["y"] = np.broadcast_to(ys_g, (rh, rw)).astype(np.float64)
                if has_x:
                    env["x"] = np.broadcast_to(xs_g, (rh, rw)).astype(np.float64)
                if has_d:
                    dx_g = xs_g - w2
                    dy_g = ys_g - h2
                    env["d"] = np.sqrt((dx_g * dx_g + dy_g * dy_g).astype(np.float64))
                if has_a:
                    ang_g = np.arctan2(
                        ((height - ys_g - 1) - h2).astype(np.float64),
                        (xs_g - w2).astype(np.float64),
                    )
                    env["a"] = np.where(ang_g < 0.0, ang_g + 2.0 * np.pi, ang_g)
                roi_src = pixels1[y0:y0 + rh, x0:x0 + rw]
                if signed16:
                    env["v"] = c_table[roi_src.astype(np.int64) & 0xFFFF].astype(np.float64)
                elif bit_depth == 24:
                    r_ch = ((roi_src >> 16) & 255).astype(np.float64)
                    g_ch = ((roi_src >> 8) & 255).astype(np.float64)
                    b_ch = (roi_src & 255).astype(np.float64)
                    env["v"] = np.stack([r_ch, g_ch, b_ch], axis=0)
                elif bit_depth == 8:
                    env["v"] = (roi_src.astype(np.int64) & 255).astype(np.float64)
                elif bit_depth == 16:
                    env["v"] = (roi_src.astype(np.int64) & 65535).astype(np.float64)
                else:
                    env["v"] = roi_src.astype(np.float64)
                v_shape = env["v"].shape
                with np.errstate(all="ignore"):
                    vec_v = _try_eval_vectorized_macro(pgm, env)
                if vec_v is not None:
                    with np.errstate(all="ignore"):
                        res_arr = np.broadcast_to(
                            np.asarray(vec_v, dtype=np.float64),
                            v_shape,
                        )
                        if signed16:
                            val_s = res_arr
                            if float(c_table[0]) == -32768.0:
                                val_s = val_s + 32768.0
                            val_s = np.where(val_s > 65535.0, 65535.0,
                                             np.where(val_s < 0.0, 0.0, val_s))
                            fresh[y0:y0 + rh, x0:x0 + rw] = np.where(
                                np.isnan(val_s), 0, np.trunc(val_s + 0.5)
                            ).astype(np.uint16)
                        elif bit_depth == 24:
                            ch_u32 = np.where(
                                np.isnan(res_arr), 0,
                                np.clip(np.trunc(res_arr), 0, 255),
                            ).astype(np.uint32)
                            fresh[y0:y0 + rh, x0:x0 + rw] = (
                                np.uint32(0xFF000000)
                                | (ch_u32[0] << np.uint32(16))
                                | (ch_u32[1] << np.uint32(8))
                                | ch_u32[2]
                            )
                        elif bit_depth == 8:
                            fresh[y0:y0 + rh, x0:x0 + rw] = np.where(
                                np.isnan(res_arr), 0,
                                np.clip(np.trunc(res_arr), 0, 255),
                            ).astype(np.uint8)
                        elif bit_depth == 16:
                            fresh[y0:y0 + rh, x0:x0 + rw] = np.where(
                                np.isnan(res_arr), 0,
                                np.clip(np.trunc(res_arr), 0, 65535),
                            ).astype(np.uint16)
                        else:
                            fresh[y0:y0 + rh, x0:x0 + rw] = res_arr.astype(np.float32)
                    if show_progress:
                        IJ.show_progress(1.0)
                    return plane.like(fresh)
            for y in range(y0, y0 + rh):
                if show_progress and y % inc == 0:            # :273-274
                    IJ.show_progress_index(y - y0, rh)
                interp.set_variable("y", float(y))            # :275
                for x in range(x0, x0 + rw):
                    if signed16:                              # :333-347
                        # ShortProcessor.getPixelValue (:401) -> cTable[raw & 0xffff]
                        v = float(c_table[int(pixels1[y, x]) & 0xFFFF])  # :339
                        interp.set_variable("v", v)           # :340
                        if has_x:
                            interp.set_variable("x", float(x))  # :341
                        if has_a:
                            interp.set_variable("a", _angle((height - y - 1) - h2, x - w2))
                        if has_d:
                            interp.set_variable("d", _distance(x - w2, y - h2))
                        interp.run(PC_START)                  # :344
                        # ShortProcessor.putPixelValue (:374-384)
                        val = interp.get_variable("v")        # :345
                        if float(c_table[0]) == -32768.0:     # ShortProcessor.java:376
                            val += 32768.0                    # ShortProcessor.java:377
                        if val > 65535.0:                     # ShortProcessor.java:378
                            val = 65535.0                     # ShortProcessor.java:379
                        elif val < 0.0:                       # ShortProcessor.java:380
                            val = 0.0                         # ShortProcessor.java:381
                        fresh[y, x] = cast_int(val + 0.5)     # ShortProcessor.java:382
                        continue
                    if has_x:
                        interp.set_variable("x", float(x))    # :280
                    if has_a:
                        interp.set_variable("a", _angle((height - y - 1) - h2, x - w2))
                    if has_d:
                        interp.set_variable("d", _distance(x - w2, y - h2))
                    if bit_depth == 24:                       # :291-331
                        fresh[y, x] = _rgb_pixel(interp, int(pixels1[y, x]),
                                                 has_get_pixel)
                        continue
                    if bit_depth == 8:                        # :267-289
                        v = float(int(pixels1[y, x]) & 255)   # :278
                    elif bit_depth == 16:                     # :348-370
                        v = float(int(pixels1[y, x]) & 65535)  # :359
                    else:                                     # :372-392, 32-bit
                        v = float(pixels1[y, x])              # :383
                    interp.set_variable("v", v)
                    interp.run(PC_START)
                    out = interp.get_variable("v")
                    if bit_depth == 8:
                        fresh[y, x] = _clamp(out, 255)        # :284-287
                    elif bit_depth == 16:
                        fresh[y, x] = _clamp(out, 65535)      # :365-368
                    else:
                        fresh[y, x] = out                     # :389, a float cast
            if show_progress:                                 # :394-395
                IJ.show_progress(1.0)
            return plane.like(fresh)
        finally:
            WindowManager.set_temp_current_image(temp)        # :396

    @staticmethod
    def _process(plane, op, value, roi):
        """One arm's `ImageProcessor` call, **through the processor's roi**.

        `roi is None` is the whole plane, which is both `run`'s direct callers (the survey's
        own groups) and the runner's answer for an image with no area selection
        (`prepareProcessor:212-213` sets a null roi for a line, and `set_roi` returns the
        whole plane for `None`).

        Thirteen of the sixteen built arms come through here and each of them differs from
        its neighbours only in the op code, which is the shape `run`'s nineteen-way `if`
        chain has in ij1 too — every arm is one or two calls into `ImageProcessor`. The roi
        and the display range are `image_processor.process`'s business; this method's whole
        job is that the arm does not have to know which of the four implementations it
        reached. Until #307 it was `_multiply` and it took no op code, because there was one.
        """
        return image_processor.process(plane, op, value, roi)

    def previewing(self):
        """`previewing()`, ImageMath.java:141-143 — `gd!=null && gd.isPreviewActive()`.

        Two readers and they ask it for opposite reasons: `run`'s gamma arm (`:99`) uses it
        to decide whether an out-of-range value deserves a **message box**, and
        `dialogItemChanged` (`:496`) uses it to decide whether to **veto**. So the one
        method is what keeps a preview drag quiet and an OK loud, and it is the only
        predicate in this class that is about the dialog's state rather than its contents.

        It had no caller here until [#556](https://github.com/aseeber/PyFiji/issues/556),
        because `gamma` was the only arm that reads it and `macro` — the other — is still
        a language away. Written now rather than inlined at its two sites for ij1's own
        reason: the `gd is not None` half is the whole of why an arg with no dialog at all
        can reach `run`.
        """
        return self.gd is not None and self.gd.is_preview_active()        # :142

    def _get_gamma_value(self, default_value, imp, pfr):
        """`getGammaValue`, ImageMath.java:166-175 — **the only dialog in this class with a
        branch in it, and PyFiji takes the arm ij1's own install does not.**

            gd = GUI.newNonBlockingDialog("Gamma", imp);
            if (GraphicsEnvironment.isHeadless())
                gd.addNumericField("Value:", defaultValue, 2);
            else
                gd.addSlider("Value:", 0.0, 5.0, defaultValue, 0.02);

        `GraphicsEnvironment.isHeadless()` is **false** under ADR 0001's install — Fiji
        draws windows — so `:172`'s slider is the live arm and `:170`'s numeric field is
        the one a `-Djava.awt.headless=true` JVM would take. Both are transcribed because
        they are two different widgets with two different read-backs, and the headless arm
        is reachable from an API caller here in a way it is not in ij1: PyFiji has no
        `GraphicsEnvironment`, so the fork is a parameter and `headless` defaults to the
        install's answer.

        **`addSlider("Value:", 0.0, 5.0, value, 0.02)` is the four-and-a-step overload**
        (`GenericDialog.java:887`), whose scale is `1/0.02 = 50` — so the scrollbar's range
        is `0 .. 251` and a drag has 251 stops, and `slider_parameters`' *floating point if
        the span is <= 5.0* rule fires on exactly this call. #545 built it and measured the
        panel; this is its fifth live caller and the only one whose row refused on
        something else.

        The dialog's span **includes 0.0 and excludes nothing above 0.05**, where the
        guard `run` and `dialogItemChanged` share rejects `< 0.05`. So the first three of
        the slider's 251 positions are values the filter will not apply — see
        `GAMMA_RANGE_MESSAGE`, which is the only place the user is told.
        """
        from pyfiji.ij1 import gui

        self.gd = gui.new_non_blocking_dialog("Gamma", imp)   # :167
        if HEADLESS:                                          # :168
            self.gd.add_numeric_field("Value:", default_value, 2)         # :169
        else:                                                 # :170
            self.gd.add_slider("Value:", 0.0, 5.0, default_value, 0.02)   # :171
        self.gd.add_preview_checkbox(pfr)                     # :172
        self.gd.add_dialog_listener(self)                     # :173
        self.gd.show_dialog()                                 # :174

    def _get_macro(self, macro, imp, pfr):
        """`getMacro`, ImageMath.java:409-422 — **and the first two lines are a rewrite of
        the caller's own options string.**

            String options = Macro.getOptions();
            if (options!=null && options.startsWith("v="))
                Macro.setOptions("code="+options);

        A macro recorded before the `code=` key existed reads
        `run("Macro...", "v=v+50*sin(d/10)")`, with the expression as a bare value and no
        key at all. Those two lines turn it into `code=v=v+50*sin(d/10)` so that
        `getNextString` can find it — a **backwards-compatibility shim that mutates the
        global options string** for the rest of the command, which no other
        `Process ▸ Math` row does. The test is `startsWith("v=")` and nothing else, so an
        old-style `x=...` macro is not rescued.

        The field is 42 columns, the widest in this class (`getValue`'s is 12 and
        `getBinaryValue`'s the default 8), and the message underneath is the only
        multi-line `addMessage` in `ImageMath`.
        """
        from pyfiji.ij1 import gui, macro as macro_module
        from pyfiji.ij1.ij import URL2

        options = macro_module.get_options()                  # :410
        if options is not None and options.startswith("v="):  # :411
            macro_module.set_options("code=" + options)       # :412
        self.gd = gui.new_non_blocking_dialog("Expression Evaluator", imp)   # :413
        self.gd.add_string_field("Code:", macro, 42)          # :414
        self.gd.set_insets(0, 40, 0)                          # :415
        self.gd.add_message(MACRO_HELP)                       # :416
        self.gd.set_insets(5, 40, 0)                          # :417
        self.gd.add_preview_checkbox(pfr)                     # :418
        self.gd.add_dialog_listener(self)                     # :419
        self.gd.add_help(URL2 + "/docs/menus/process.html#math-macro")       # :420
        self.gd.show_dialog()                                 # :421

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

        global LAST_ADD_VALUE, LAST_AND_VALUE, LAST_GAMMA_VALUE, LAST_MAX_VALUE
        global LAST_MACRO, LAST_MIN_VALUE, LAST_MUL_VALUE

        self.pfr = pfr                                        # :425
        interactive = macro.get_options() is None             # :426

        if interactive:                                       # :427-435
            # Six of the seven. `macro` belongs to the one arm that is still `MENU_GAPS`,
            # so its static is absent for `DEFAULT_MUL_VALUE`'s stated reason rather than
            # skipped here; `gammaValue` joined at #556.
            self.add_value = LAST_ADD_VALUE                   # :428
            self.mul_value = LAST_MUL_VALUE                   # :429
            self.min_value = LAST_MIN_VALUE                   # :430
            self.max_value = LAST_MAX_VALUE                   # :431
            self.and_value = LAST_AND_VALUE                   # :432
            self.gamma_value = LAST_GAMMA_VALUE               # :433
            # `:434` — and the seventh is the one whose static starts out unread. `None`
            # means *nobody has consulted the preference yet*, which is `default_macro`'s
            # deferral; `lastMacro` is seeded from it the first time a dialog is laid out,
            # exactly as ij1's `private static String lastMacro = defaultMacro` (`:35`)
            # does at class-load time.
            if LAST_MACRO is None:
                LAST_MACRO = default_macro()
            self.macro = LAST_MACRO                           # :434
        if self.macro is None:
            self.macro = default_macro()                      # :43
        if self.arg == "macro":                               # :436-437
            self._get_macro(self.macro, imp, pfr)             # :437
        elif self.arg == "gamma":                             # :456-457
            # **Not in `DIALOGS`**, and that is the table's own contract rather than an
            # omission: `DIALOGS` is `getValue`'s `(title, prompt, digits)` and this arm
            # calls a different method with a different widget and no prompt at all. ij1
            # spells it as its own `else if` for the same reason.
            self._get_gamma_value(self.gamma_value, imp, pfr)
        elif self.arg in DIALOGS:                             # :438-461
            title, prompt, digits = DIALOGS[self.arg]
            if self.arg == "set" and imp is not None and imp.bit_depth() == 24:
                # The one per-image line in the method (`:459-460`), and the only prompt in
                # `Process ▸ Math` that names a range. `color_processor.set_value` is where
                # the range is *not* enforced.
                prompt = SET_RGB_PROMPT
            field = getattr(self, NUMERIC_FIELDS[self.arg])
            self._get_value(title, prompt, field, digits, imp, pfr)
        elif self.arg in BINARY_DIALOGS:                      # :446-451
            title, prompt = BINARY_DIALOGS[self.arg]
            self._get_binary_value(title, prompt, self.and_value, imp, pfr)
        # **Six args reach here with `gd` still `None` and that is not a fall-through.**
        # `log`, `exp`, `sqr`, `sqrt`, `abs` and `reciprocal` are in neither dialog table
        # because ij1's chain has no arm for them either: they take no argument, so
        # `showDialog` runs from `:436` to `:463` without opening anything and returns
        # `IJ.setupDialog`. The `gd!=null` half of the next test is what lets that happen.
        if self.gd is not None and self.gd.was_canceled:       # :463
            return DONE                                       # :464
        if interactive:                                       # :466-474
            LAST_ADD_VALUE = self.add_value                   # :467
            LAST_MUL_VALUE = self.mul_value                   # :468
            LAST_MIN_VALUE = self.min_value                   # :469
            LAST_MAX_VALUE = self.max_value                   # :470
            LAST_AND_VALUE = self.and_value                   # :471
            LAST_GAMMA_VALUE = self.gamma_value               # :472
            # **`:473` is `lastMacro = macro2` and not `lastMacro = macro`**, which is the
            # one asymmetry in the write-back: every other `last*` takes the instance
            # field, and this one takes the text the *listener* stored. So a cancelled
            # dialog whose listener never fired writes `None` back over the remembered
            # macro, and the next click opens with `defaultMacro` again.
            LAST_MACRO = self.macro2                          # :473
        return setup_dialog(imp, FLAGS)                       # :475

    def _get_binary_value(self, title, prompt, default_value, imp, pfr):
        """`getBinaryValue`, ImageMath.java:158-165 — `getValue`'s shape with a text field.

            gd = GUI.newNonBlockingDialog(title, imp);
            gd.addStringField(prompt, defaultValue);
            gd.addPreviewCheckbox(pfr);
            gd.addDialogListener(this);
            gd.showDialog();

        Five lines against `getValue`'s eight, and the three that are missing are the whole
        of the `Analyzer.getPrecision()` business — a string field has no digit count. So the
        binary arms are the only `Process ▸ Math` rows whose dialog does not depend on a
        preference, and `AND...`, `OR...` and `XOR...` are identical but for the title.

        `addStringField(label, text)` is the two-argument overload, whose column count is 8
        by default (`GenericDialog.java:399-401`) — narrower than the 12 `getValue` asks for,
        on the field that holds the longer text.
        """
        from pyfiji.ij1 import gui

        self.gd = gui.new_non_blocking_dialog(title, imp)      # :159
        self.gd.add_string_field(prompt, default_value)        # :160
        self.gd.add_preview_checkbox(pfr)                      # :161
        self.gd.add_dialog_listener(self)                      # :162
        self.gd.show_dialog()                                  # :163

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

        if self.arg == "macro":                               # :480-484
            # **The preview box is cleared by the listener, not by the user.** `:482-483`
            # is `if (previewing() && macro2!=null && !str.equals(macro2))
            # gd.getPreviewCheckbox().setState(false)` — so editing the expression while a
            # preview is up turns the preview *off*, and the guard's middle conjunct is
            # what stops the very first keystroke (when `macro2` is still null) doing it.
            # No other arm of this class touches the checkbox.
            string = gd.get_next_string()                     # :481
            if self.previewing() and self.macro2 is not None and string != self.macro2:
                # `setState(false)` on a `java.awt.Checkbox`; this port's preview checkbox
                # carries the flag as an attribute, which `is_preview_active` reads.
                gd.get_preview_checkbox().state = False       # :483
            self.macro2 = string                              # :484
        elif self.arg == "gamma":                             # :495-503
            # **The one arm that can return false, and only while previewing.** A typed
            # 6 with the preview box clear falls through to `:505`, leaves `gammaValue` at
            # 6, and `run:98` is what refuses it — with a message box, because
            # `previewing()` is false there too. With the box ticked the same 6 resets the
            # field to 0.5 here and vetoes, so the preview redraws at 0.5 and OK stays
            # enabled. Two paths, two different images, and the dialog looks identical.
            self.gamma_value = gd.get_next_number()           # :496
            if self.gamma_value < 0.05 or self.gamma_value > 5.0:         # :497
                if self.previewing():                         # :498
                    IJ.show_status(GAMMA_RANGE_MESSAGE)       # :499
                    self.gamma_value = DEFAULT_GAMMA_VALUE    # :500
                    return False                              # :501
        elif self.arg in DIALOGS:                             # :485-494
            # `NUMERIC_FIELDS` is the same table `show_dialog` reads, so the field the
            # listener writes back is by construction the field the dialog was opened on.
            # ij1 spells the pairing twice — once at `:438-461` and once at `:485-494` — and
            # a transcription with two tables would let them drift.
            setattr(self, NUMERIC_FIELDS[self.arg], gd.get_next_number())
        elif self.arg in BITWISE:                             # :489-490
            # **A string, not a number**, so `invalidNumber()` below has nothing to look at:
            # the three bitwise arms can never set `canceled` here, and a value that is not
            # binary is caught by `run`'s `parseInt` instead — one dialog dismissal later.
            self.and_value = gd.get_next_string()
        self.canceled = gd.invalid_number                     # :505
        if gd.was_oked and self.canceled:                     # :506-509
            IJ.error("Value is invalid.")
            return False
        return True                                           # :510

class _VecBailout(Exception):
    """Internal control-flow signal when a pixel-math macro cannot be vectorized."""


def _try_eval_vectorized_macro(pgm, env: dict[str, object]):
    """Bit-exact vectorized evaluator over a tokenized `Program` for `apply_macro`.

    Supports `;`-separated numeric/compound assignments, local variables, `{ ... }`
    blocks, `if (cond) stmt [else stmt]` with strict boolean comparisons/`&&`/`||`/`!`,
    IJ1 arithmetic/bitwise precedence, and pure math built-ins. Returns the resulting
    `v` array/scalar, or `None` to fall back to the scalar `Interpreter` loop.
    """
    from pyfiji.ij1 import macro_constants as mc

    code = pgm.code
    table = pgm.table
    pos = 0

    _tok_mask = mc.TOK_MASK
    _tok_shift = mc.TOK_SHIFT
    _lparen = ord("(")
    _rparen = ord(")")
    _lbrace = ord("{")
    _rbrace = ord("}")
    _semi = ord(";")
    _comma = ord(",")
    _assign = ord("=")
    _plus = ord("+")
    _minus = ord("-")
    _star = ord("*")
    _slash = ord("/")
    _percent = ord("%")
    _amp = ord("&")
    _pipe = ord("|")
    _caret = ord("^")
    _bang = ord("!")
    _tilde = ord("~")
    _assign_ops = (_assign, mc.PLUS_EQUAL, mc.MINUS_EQUAL, mc.MUL_EQUAL, mc.DIV_EQUAL)
    _term_ops = (
        _star, _slash, _percent, _amp, _pipe, _caret, mc.SHIFT_LEFT, mc.SHIFT_RIGHT,
    )
    _cmp_ops = (mc.EQ, mc.NEQ, mc.GT, mc.GTE, mc.LT, mc.LTE)
    _fn1 = {
        mc.SIN: np.sin, mc.COS: np.cos, mc.TAN: np.tan,
        mc.ASIN: np.arcsin, mc.ACOS: np.arccos,
        mc.ATAN: np.arctan, mc.SQRT: np.sqrt, mc.EXP: np.exp, mc.LOG: np.log,
        mc.ABS: np.abs,
    }
    _fn2 = {
        mc.ATAN2: np.arctan2, mc.MIN_OF: np.minimum, mc.MAX_OF: np.maximum,
    }
    _ro_globals = frozenset(("w", "h", "z", "y", "x", "d", "a"))

    def peek() -> int:
        return code[pos] & _tok_mask

    def to_f64(val, is_b: bool):
        if not is_b:
            return val
        if isinstance(val, np.ndarray):
            return np.where(val, 1.0, 0.0)
        return 1.0 if val else 0.0

    def cast_i32(val) -> np.ndarray:
        a = np.asarray(val, dtype=np.float64)
        return np.clip(
            np.trunc(np.where(np.isnan(a), 0.0, a)),
            -2147483648.0,
            2147483647.0,
        ).astype(np.int32)

    def parse_factor(cur_env: dict[str, object]):
        nonlocal pos
        raw = code[pos]
        tok = raw & _tok_mask
        addr = raw >> _tok_shift
        if tok == mc.NUMBER:
            pos += 1
            return float(table[addr].value), False
        if tok == mc.WORD:
            name = table[addr].str
            if name not in cur_env:
                raise _VecBailout
            pos += 1
            nxt = peek()
            if nxt in (mc.PLUS_PLUS, mc.MINUS_MINUS, ord("["), ord(".")):
                raise _VecBailout
            return cur_env[name], False
        if tok == mc.PI:
            pos += 1
            return float(np.pi), False
        if tok == mc.NaN:
            pos += 1
            return float("nan"), False
        if tok == mc.TRUE:
            pos += 1
            return True, True
        if tok == mc.FALSE:
            pos += 1
            return False, True
        if tok == _lparen:
            pos += 1
            val, is_b = parse_logical(cur_env)
            if peek() != _rparen:
                raise _VecBailout
            pos += 1
            return val, is_b
        if tok == _minus:
            pos += 1
            val, is_b = parse_factor(cur_env)
            return -to_f64(val, is_b), False
        if tok == _tilde:
            pos += 1
            val, is_b = parse_factor(cur_env)
            return (~cast_i32(to_f64(val, is_b))).astype(np.float64), False
        if tok == _bang:
            pos += 1
            val, is_b = parse_factor(cur_env)
            if not is_b:
                raise _VecBailout
            return (np.logical_not(val) if isinstance(val, np.ndarray) else (not val)), True
        if tok == mc.NUMERIC_FUNCTION:
            ftype = table[addr].type
            pos += 1
            if peek() != _lparen:
                raise _VecBailout
            pos += 1
            if ftype in _fn1 or ftype in (mc.FLOOR, mc.ROUND):
                a1, b1 = parse_logical(cur_env)
                if peek() != _rparen:
                    raise _VecBailout
                pos += 1
                a1f = to_f64(a1, b1)
                if ftype == mc.FLOOR:
                    av = np.asarray(a1f, dtype=np.float64)
                    fv = np.floor(av)
                    return np.where(fv == 0.0, 0.0, fv), False
                if ftype == mc.ROUND:
                    av = np.asarray(a1f, dtype=np.float64)
                    fv = np.floor(av + 0.5)
                    return np.where(fv == 0.0, 0.0, fv), False
                return _fn1[ftype](a1f), False
            if ftype in _fn2 or ftype == mc.POW:
                a1, b1 = parse_logical(cur_env)
                if peek() != _comma:
                    raise _VecBailout
                pos += 1
                a2, b2 = parse_logical(cur_env)
                if peek() != _rparen:
                    raise _VecBailout
                pos += 1
                a1f = to_f64(a1, b1)
                a2f = to_f64(a2, b2)
                if ftype == mc.POW:
                    r_pow = np.power(a1f, a2f)
                    return np.where(
                        np.isneginf(r_pow) & np.isfinite(a1f) & np.isfinite(a2f),
                        np.inf,
                        r_pow,
                    ), False
                return _fn2[ftype](a1f, a2f), False
            raise _VecBailout
        raise _VecBailout

    def parse_term(cur_env: dict[str, object]):
        nonlocal pos
        lv, lb = parse_factor(cur_env)
        while peek() in _term_ops:
            op = peek()
            pos += 1
            rv, rb = parse_factor(cur_env)
            lf = to_f64(lv, lb)
            rf = to_f64(rv, rb)
            lb = False
            if op == _star:
                lv = lf * rf
            elif op == _slash:
                lv = np.true_divide(lf, rf)
            elif op == _percent:
                lv = np.fmod(lf, rf)
            elif op == _amp:
                lv = (cast_i32(lf) & cast_i32(rf)).astype(np.float64)
            elif op == _pipe:
                lv = (cast_i32(lf) | cast_i32(rf)).astype(np.float64)
            elif op == _caret:
                lv = (cast_i32(lf) ^ cast_i32(rf)).astype(np.float64)
            elif op == mc.SHIFT_LEFT:
                sh = (cast_i32(rf) & np.int32(31)).astype(np.uint32)
                lv = (cast_i32(lf).view(np.uint32) << sh).view(np.int32).astype(np.float64)
            else:
                sh = cast_i32(rf) & np.int32(31)
                lv = (cast_i32(lf) >> sh).astype(np.float64)
        return lv, lb

    def parse_expr(cur_env: dict[str, object]):
        nonlocal pos
        lv, lb = parse_term(cur_env)
        while peek() in (_plus, _minus):
            op = peek()
            pos += 1
            rv, rb = parse_term(cur_env)
            lf = to_f64(lv, lb)
            rf = to_f64(rv, rb)
            lb = False
            lv = (lf + rf) if op == _plus else (lf - rf)
        return lv, lb

    def parse_boolean(cur_env: dict[str, object]):
        nonlocal pos
        lv, lb = parse_expr(cur_env)
        op = peek()
        if op in _cmp_ops:
            pos += 1
            rv, rb = parse_expr(cur_env)
            lf = to_f64(lv, lb)
            rf = to_f64(rv, rb)
            if op == mc.EQ:
                return (lf == rf), True
            if op == mc.NEQ:
                return (lf != rf), True
            if op == mc.GT:
                return (lf > rf), True
            if op == mc.GTE:
                return (lf >= rf), True
            if op == mc.LT:
                return (lf < rf), True
            return (lf <= rf), True
        return lv, lb

    def parse_logical(cur_env: dict[str, object]):
        nonlocal pos
        lv, lb = parse_boolean(cur_env)
        op = peek()
        if op in (mc.LOGICAL_AND, mc.LOGICAL_OR):
            if not lb:
                raise _VecBailout
            pos += 1
            rv, rb = parse_logical(cur_env)
            if not rb:
                raise _VecBailout
            if op == mc.LOGICAL_AND:
                return np.logical_and(lv, rv), True
            return np.logical_or(lv, rv), True
        return lv, lb

    def parse_stmt(cur_env: dict[str, object]) -> bool:
        nonlocal pos
        tok = peek()
        if tok == _semi:
            pos += 1
            return True
        if tok == _lbrace:
            pos += 1
            while peek() not in (_rbrace, mc.EOF):
                parse_stmt(cur_env)
            if peek() != _rbrace:
                raise _VecBailout
            pos += 1
            return True
        if tok == mc.IF:
            pos += 1
            if peek() != _lparen:
                raise _VecBailout
            pos += 1
            cond, is_b = parse_logical(cur_env)
            if not is_b or peek() != _rparen:
                raise _VecBailout
            pos += 1
            before = dict(cur_env)
            then_env = dict(before)
            then_term = parse_stmt(then_env)
            else_env = dict(before)
            end_term = then_term
            if peek() == mc.ELSE:
                if not then_term:
                    raise _VecBailout
                pos += 1
                end_term = parse_stmt(else_env)
            # Only merge variables present in both branches (otherwise a branch-only
            # local could trigger Undefined Variable on the untaken side in IJ1).
            if then_env.keys() != else_env.keys():
                raise _VecBailout
            for k in then_env:
                tv = then_env[k]
                ev = else_env[k]
                if tv is not ev:
                    cur_env[k] = np.where(cond, tv, ev)
            return end_term
        if tok == mc.WORD:
            op = code[pos + 1] & _tok_mask
            if op not in _assign_ops:
                raise _VecBailout
            name = table[code[pos] >> _tok_shift].str
            if name in _ro_globals:
                raise _VecBailout
            pos += 2
            rhs, rb = parse_logical(cur_env)
            rhs_f = to_f64(rhs, rb)
            if op == _assign:
                cur_env[name] = rhs_f
            else:
                prev = cur_env.get(name, 0.0)
                if op == mc.PLUS_EQUAL:
                    cur_env[name] = prev + rhs_f
                elif op == mc.MINUS_EQUAL:
                    cur_env[name] = prev - rhs_f
                elif op == mc.MUL_EQUAL:
                    cur_env[name] = prev * rhs_f
                else:
                    cur_env[name] = np.true_divide(prev, rhs_f)
            if peek() == _semi:
                pos += 1
                return True
            if peek() not in (_rbrace, mc.EOF):
                raise _VecBailout
            return False
        raise _VecBailout

    try:
        while peek() != mc.EOF:
            parse_stmt(env)
    except _VecBailout:
        return None
    return env["v"]


#: `Process ▸ Math`'s **sixteen clickable rows** — `IJ_Props.txt`'s `math01` to `math19` less
#: the three in `MENU_GAPS` below. Two of them were `MENU_GAPS` until #145, where both said
#: *"a non-blocking GenericDialog"*; the other fourteen were `NotBuilt` until
#: [#307](https://github.com/aseeber/PyFiji/issues/307).
#:
#: The mechanism was never owed. `GUI.newNonBlockingDialog`'s **else-arm** (`GUI.java:291-292`)
#: returns the plain `GenericDialog` this project has built since #86, and the three conjuncts
#: that pick it start with bit 12 of `options2` — clear in ij1's own `defaultOptions` and clear
#: in the team's `prefs.options2=2`. `gui.new_non_blocking_dialog` is the guard.
#:
#: **What #307 found is that the class is thin and the arms were already nearly here.** The
#: module docstring said so in #95 — *"every arm is one or two calls into `ImageProcessor`, so
#: the class is thin and the arms are wherever the arithmetic lives"* — and the arithmetic
#: turned out to be four `process(op, value)` implementations, three of which PyFiji had
#: transcribed one arm of apiece. So fourteen rows cost four switch statements rather than
#: fourteen transcriptions, and the seventeen refusal sentences #95 wrote each naming a
#: *different* `ImageProcessor` method were, between them, naming the same four methods.
#:
#: `Divide...` is here because `ImageMath.java:63-67` is `ip.multiply(1.0/mulValue)` behind one
#: guard: the same arithmetic, so refusing it would have been ADR 0018's lie about a class PyFiji
#: has. #95 asked for one row and two fell out of three lines; #145 made both of them clickable.
#:
#: What is still refused is `IJ.setupDialog` **with a stack in front** (`ij.setup_dialog`), which
#: `IJ.java:1256`'s `stackSize>1` guard keeps out of a single-plane click entirely.
#:
#: `BUILT_LABELS` below is all seventeen, and it is declared rather than defaulted because
#: [#141](https://github.com/aseeber/PyFiji/issues/141) requires it of every module registered
#: under more than one label.
#:
#: **`NaN Background` is in it and its recorded cell is `THREW`**, which is not a
#: contradiction and is worth being explicit about: `executer.ROW_DECLARATIONS`' rule is that
#: a label belongs here when the click the reference recorded **completes**, and this one
#: completes by taking ij1's own error arm on a non-float image. The exception is ij1's
#: `Macro canceled`, raised by a `canceled` flag three other arms of this class set too.
BUILT_LABELS = ("Add...", "Subtract...", "Multiply...", "Divide...", "AND...", "OR...",
                "XOR...", "Min...", "Max...", "Gamma...", "Set...", "Log", "Exp", "Square",
                "Square Root", "Abs", "Reciprocal", "NaN Background", "Macro...")

MENU_ROWS = {
    "Add...": "add",                          # IJ_Props.txt math01
    "Subtract...": "sub",                     # math02
    "Multiply...": "mul",                     # math03
    "Divide...": "div",                       # math04
    "AND...": "and",                          # math05
    "OR...": "or",                            # math06
    "XOR...": "xor",                          # math07
    "Min...": "min",                          # math08
    "Max...": "max",                          # math09
    "Gamma...": "gamma",                      # math10
    "Set...": "set",                          # math11
    "Log": "log",                             # math12
    "Exp": "exp",                             # math13
    "Square": "sqr",                          # math14
    "Square Root": "sqrt",                    # math15
    "Abs": "abs",                             # math18
    "Reciprocal": "reciprocal",               # math16
    "NaN Background": "nan",                  # math17
    "Macro...": "macro",                      # math19
}

#: The **one** row that stays in the backlog, naming the mechanism it waits on rather than
#: this class — `command_survey` buckets it `NeedsMechanism`, which
#: `.claude/ralph/destination_check.py` counts as discharged and the mechanism queue counts as
#: work. It does not leave `BACKLOG`: what moves is the promise the sentence makes.
#:
#: ~~**They are three different kinds of missing**~~ — ~~**two**, and losing the third is the
#: finding ([#518](https://github.com/aseeber/PyFiji/issues/518))~~ — **one**, and the three
#: went in three different ways, which is this comment's whole value now:
#:
#:   * `NaN Background` was said to be missing a **field** and was missing nothing: #518 read
#:     `:179`'s latch and the sentence was a reading of one statement taken without the `if`
#:     above it.
#:   * `Gamma...` was said to be missing an **input widget** and was missing *two* things:
#:     #545 built `gd.addSlider` and the row did not move, because `:105`'s `ip.gamma` was a
#:     declared absence in two of the four processors and an absent table arm in the other
#:     two. [#556](https://github.com/aseeber/PyFiji/issues/556) built that.
#:   * `Macro...` is missing a **language**, and is the only one of the three whose gap the
#:     class's own size predicts.
#:
#: So of the three sentences this dict held, one named something that was already there, one
#: named half of what was missing, and one was exact — and the one that was exact is the one
#: nobody has had to re-read.
#:
#: `NaN Background` was the third and was said to be missing a **field** — *"ij1 keeps the
#: threshold on the `ImageProcessor` and ADR 0007 put it on the `ImagePlus`, so
#: `ip.getMinThreshold()` has nowhere to read from"*. It had somewhere to read from all
#: along: `setBackgroundToNaN` fills `lower`/`upper` once, from the first processor it is
#: handed, and that processor is the image's. The sentence was a reading of one statement
#: taken without the `if` above it, which is #502's rule arriving on a *refusal* that had
#: stood since #307.
#: **Empty since [#578](https://github.com/aseeber/PyFiji/issues/578)**, and kept as a
#: declared empty dict rather than deleted: `executer._register_module` reads this name on
#: every module it walks, and a module that drops it is indistinguishable from one that
#: never had a gap. All nineteen `Process ▸ Math` rows run.
MENU_GAPS: dict[str, str] = {}

MENU_COMMAND = ImageMath
