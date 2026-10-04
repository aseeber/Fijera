"""TRANSCRIPTION — ij/plugin/filter/ScaleDialog.java, `Analyze ▸ Set Scale...`.

209 lines, one row, and **the measured click is a fixed point**. For
[#301](https://github.com/aseeber/PyFiji/issues/301); findings in
`docs/wayfinder/analyze-rows.md`.

    Analyze ▸ Set Scale...    ij.plugin.filter.ScaleDialog    Menus.java:218

Not an `IJ_Props.txt` row: the `Analyze` menu's own items are hard-coded, one call per row,
in ij1's menu builder (`Menus.java:211-219`) rather than read from the props file, which is
why `MENU_GAPS` below cites a line of `Menus.java` where every other module in this package
cites a props key. All four of this ticket's rows are that shape.

THE CELL IS EMPTY AND THE ROW IS NOT IDLE
=========================================
`docs/wayfinder/command-effects.tsv:354` records `OK` with `after=-` and `obs=-` on both
specimens, 10 ms and 10 ms. That is `--pane tier`'s `silent` predicate, and on this row it
is the **arithmetic returning what it was given** rather than a click that stopped early.
`apply_scale` below is the whole of it, and the trace on ADR 0014's precondition is:

    roi 32,32,16,16 is a RECTANGLE, so :45 takes max(16.0, 16.0) = 16.0
    the specimens are uncalibrated, so :50's isCalibrated is false and known stays 0.0
    the dialog's defaults are therefore  measured=16.0  known=0.0  aspect=1.0  unit=pixel
    :92's `known<=0.0` fires, so the unscale arm writes 1.0/1.0/1.0 and the unit "pixel"
    :109's `!cal.equals(calOrig)` is false -- every field already held that value
    so there is no setCalibration, no `imp.changes = true`, and no repaint that moves a key

Two of the four terms the dialog seeds are read off the **selection**, which is the part a
reader would not guess from an empty cell: a 16×16 rectangle makes *Distance in pixels* 16
and a 64×64 image with no selection makes it 0. So the row's output is a function of the
selection and its measured output is a fixed point of that function, which are different
claims and only the second is in the cell.

WHERE THE CLICK ACTUALLY STOPS, WHICH IS ELEVEN LINES BEFORE ANY OF THAT
========================================================================
`run:71` is `gd.addPanel(makeButtonPanel(gd), GridBagConstraints.EAST, new Insets(5,0,0,0))`
— the *Click to Remove Scale* button, in a `java.awt.Panel` of its own. That is the
mechanism `channel_arranger.PANEL_ABSENT` named for #335 and `ij1/batch_converter.py`
re-used for #340, and this row is its third. `NOT_TRANSCRIBED_SENTENCE` below is this
module's spelling of it and `MENU_GAPS` is where the row waits.

**The four field calls above it are all built** (`:67-70`: three `addNumericField`s through
the five-argument overload and one `addStringField`), and the two below it are too
(`:73` `addCheckbox`, `:75` `addMessage`). So the dialog is one widget short of drawable
and the widget is a button — the same shape #340 found one menu over, where `Convert...`
stopped on the one call of its dialog that has no counterpart and cleared the four that do.

`SetScaleDialog` IS A `GenericDialog` SUBCLASS AND TWO OF ITS THREE METHODS ARE DEAD HERE
=========================================================================================
`:134-209` is a private subclass with four fields and three overrides. `setup` (`:147-150`)
pads the initial scale string with nineteen spaces and writes it into the message label —
ij1 sizing a label by its widest future content, because `textValueChanged` will rewrite it
as the user types and a `Label` does not re-layout. `textValueChanged` (`:152-180`) is the
live *Scale: nnn pixels/unit* readout, and `actionPerformed` (`:182-203`) is the button.

**Both listeners are unreachable in PyFiji and the reason is not this class's.**
`generic_dialog.notify_listeners` is transcribed and nothing in `ui/` calls it — the finding
`ij1/specify_roi.py:46` and `ij1/resizer.py:88` already carry — so no PyFiji dialog delivers
a text event to anything. `scale_string` below is `textValueChanged`'s arithmetic lifted out
and graded on its own, which is the only way this repository can say anything true about a
readout nobody can make change.

NOT TRANSCRIBED, each named where it is: `makeButtonPanel` (`:123-130`) and everything the
button does (`SetScaleDialog.actionPerformed:182-203`, which rewrites four fields and records
a macro call through `ij.plugin.frame.Recorder`); `gd.setSmartRecording` (`:83`, `:85`), a
`Recorder` flag with no reader in this tree; and `FileOpener.setShowConflictMessage` (`:119`),
reachable only from the *Global* checkbox this row cannot show.
"""
from __future__ import annotations

import math

from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import d2s
from pyfiji.ij1.image_plus import java_double_string
from pyfiji.ij1.plugin_filter import DOES_ALL, NO_CHANGES
from pyfiji.ij1.roi import LINE, RECTANGLE
from pyfiji.ij1.shortfall import NotTranscribed

#: `IJ.angstromSymbol`, `IJ.java:58` — `'Å'`, LATIN CAPITAL LETTER A WITH RING ABOVE.
#: A field of `ij.IJ` and not of this class, kept here because `apply_scale:87` is the only
#: reader in the tree and `ij1/ij.py` has no reason to carry it for one row.
ANGSTROM_SYMBOL = "Å"

#: `SetScaleDialog.NO_SCALE`, `:135`. A label and not a sentinel: `scale_string` returns it
#: whenever the two numbers cannot make a ratio, and `run:36` seeds the same text before any
#: of them is read.
NO_SCALE = "<no scale>"

#: The mechanism this row waits on. One sentence, for `tests/test_command_registry.py`'s
#: disjointness rule — the reading about the widgets either side of it is in this module's
#: docstring, never inside the refusal.
NOT_TRANSCRIBED_SENTENCE = (
    "GenericDialog.addPanel, which ScaleDialog.run calls once (:71) to put a "
    "java.awt.Panel holding the Click to Remove Scale button into the Set Scale dialog, "
    "anchored EAST at insets 5,0,0,0 -- the row reaches it as the fifth of its seven "
    "dialog calls, after three addNumericFields and an addStringField that "
    "ij1/generic_dialog.py does build and before the addCheckbox and addMessage it builds "
    "too, so this dialog is one widget short of drawable and the widget is a button")


#: `seed_from_roi`'s line arm, `:40-42`. **Not a `MENU_GAPS` entry and therefore not a
#: `command_survey.MECHANISM_NAMES` name**: no click of this row reaches it — ADR 0014's
#: precondition is a rectangle and the dialog above refuses before any selection type
#: matters — and a second name in the queue with no row behind it is dead vocabulary.
#: `batch_converter.CONVERSION_ABSENT`'s rule.
RAW_LENGTH_ABSENT = (
    "ij.gui.Line.getRawLength (Line.java:439-441), the uncalibrated hypotenuse of the two "
    "endpoints. ADR 0007 keeps the selection's shape as a type field on one Roi class, so "
    "there is no Line subclass to hold x1,y1,x2,y2 and no method to measure between them -- "
    "ij1/roi.py counts a LINE selection as two coordinates (:684) and stores neither. "
    "Only a line selection reaches it")


def get_decimal_places(n: float) -> int:
    """`Tools.getDecimalPlaces(double)`, ij/util/Tools.java — how wide a field prints.

        if ((int)n==n || Double.isNaN(n)) return 0;
        String s = ""+n;
        if (s.contains("E")) return -2;
        while (s.endsWith("0")) s = s.substring(0,s.length()-1);
        int index = s.indexOf(".");
        if (index==-1) return 0;
        int digits = s.length() - index - 1;
        if (digits>4) digits=4;

    `ij.util.Tools`' and not this class's, and here because this class is its only caller
    in the tree — `ij1/channel_arranger.py`'s `pattern_string` is the precedent for putting
    a one-method utility where the row that reaches it lives.

    **`""+n` is `java.lang.Double.toString` and Python's `repr` is not it**, which is the
    whole reason this cannot be `len(str(n).split(".")[1])`. `image_plus.java_double_string`
    is the function that already owns that difference: Java switches to exponent form below
    `1e-3` where Python switches below `1e-4`, so `5e-4` is `"0.0005"` to Python and
    `"5.0E-4"` to Java — and the `E` test on the next line turns exactly that case into
    **-2**, a negative digit count that `IJ.d2s` reads as *use scientific notation*.

    The measured arm never leaves the first line: `measured` is `16.0` on both specimens
    and `(int)n==n`, so `run:64` gets 0 and *Distance in pixels* opens as `16`. The rest is
    transcribed because `:58` reaches it on any calibrated image, where `dscale` is a ratio.

    **`(int)n` on a `double` outside `int`'s range is Java's saturating cast**, not
    Python's. Not guarded here: `Math.abs(n)` above 2^31 has no fractional part any double
    can represent, so `int(n) == n` and Python's exact comparison answers `True` where
    Java's saturated one answers `False` only for the infinities — and an infinite
    `pixelWidth` is not a state `Calibration` can hold.
    """
    if math.isnan(n):                                             # Tools: isNaN first
        return 0
    if math.isinf(n):
        # The one input where Python's exact `int(n) == n` would raise rather than answer.
        # `Double.toString(Infinity)` is `"Infinity"`, which has no `.`, so ij1 answers 0.
        return 0
    if int(n) == n:
        return 0
    s = java_double_string(n)
    if "E" in s:
        return -2
    while s.endswith("0"):
        s = s[:-1]
    index = s.find(".")
    if index == -1:
        return 0
    digits = len(s) - index - 1
    if digits > 4:
        digits = 4
    return digits


def scale_string(measured: float, known: float, unit: str) -> str:
    """`SetScaleDialog.textValueChanged`'s readout, `:164-179`, as a function.

        boolean noUnit = unit.startsWith("pixel")||unit.startsWith("Pixel")||unit.equals("");
        boolean noScale = measured<=0||known<=0||noUnit;
        if (noScale) theScale = NO_SCALE;
        else {
            double scale = measured/known;
            int digits = Tools.getDecimalPlaces(scale);
            theScale = IJ.d2s(scale,digits)+(scale==1.0?" pixel/":" pixels/")+unit;
        }

    Lifted out of the listener because the listener cannot run here — see the module
    docstring — and because `run:60` computes the *same string* by a different route
    (`IJ.d2s(dscale,digits)+" pixels/"+unit`, with no singular arm), so having the two side
    by side is what makes the divergence visible rather than a typo.

    **The singular arm is the divergence and it is ij1's**: a scale of exactly 1.0 reads
    *1 pixel/mm* from the listener and *1 pixels/mm* from `run`. Both spellings are in the
    shipped source; neither is reachable from a click on an uncalibrated image, because
    `run`'s route needs `isCalibrated` and the listener's needs a text event.

    The three-way `noUnit` test is `startsWith` and not equality, so `"pixels"` and
    `"Pixelated"` are both *no unit*. Transcribed as written: `run:92` runs the same test a
    fourth time on the way out, and the two have to agree about a unit the user typed.
    """
    no_unit = unit.startswith("pixel") or unit.startswith("Pixel") or unit == ""  # :166
    if measured <= 0 or known <= 0 or no_unit:                    # :171-173
        return NO_SCALE
    scale = measured / known                                      # :175
    digits = get_decimal_places(scale)                            # :176
    return (d2s(scale, digits)                                    # :177
            + (" pixel/" if scale == 1.0 else " pixels/") + unit)


def seed_from_roi(roi):
    """`run:38-48` — what the selection puts in *Distance in pixels*.

        Roi roi = imp.getRoi();
        if (roi!=null) {
            if (roi instanceof Line) {
                measured = ((Line)roi).getRawLength();
                length = IJ.d2s(measured, 2);
            } else if (roi.getType()==Roi.RECTANGLE) {
                Rectangle2D r = roi.getFloatBounds();
                measured = Math.max(r.getWidth(),r.getHeight());
                length = IJ.d2s(measured, 2);
            }
        }

    Returns `(measured, length)`. `length` is not a second reading of `measured`: it is the
    string the *Click to Remove Scale* button writes back into the field (`:185`), and it is
    formatted to two decimals where the field itself is formatted to `get_decimal_places`'s
    answer — so on a 16-pixel rectangle the field opens `16` and the button would restore
    `16.00`. A divergence with no click behind it here, because the button is the widget
    this row refuses on.

    **The `Line` arm is `getRawLength`, not `getLength`** (`:41`) — uncalibrated, where
    every other length in this class is the calibrated one. It has to be: the number is
    about to be divided by a *known* distance to produce the calibration itself, so a
    calibrated input would fold the old scale into the new one.

    **Neither arm is total and the third case is the row's default**: a polygon, an oval or
    a freehand selection matches neither test, so `measured` stays 0.0 and the dialog opens
    exactly as it would with no selection at all. ADR 0014's precondition is a rectangle, so
    the cell exercises the second arm.
    """
    measured = 0.0                                                # :25
    length = "0.00"                                               # :34
    if roi is not None:                                           # :39
        if roi.type == LINE:                                      # :40
            raise NotTranscribed(f"PyFiji has no {RAW_LENGTH_ABSENT}")   # :41
        if roi.type == RECTANGLE:                                 # :43
            _x, _y, width, height = roi.float_bounds()            # :44
            measured = max(width, height)                         # :45
            length = d2s(measured, 2)                             # :46
    return measured, length


def apply_scale(cal, measured: float, known: float, aspect_ratio: float, unit: str) -> bool:
    """`run:87-108` — the dialog's five answers written into a `Calibration`.

        if (unit.equals("A")) unit = ""+IJ.angstromSymbol;
        if (measured==known && unit.equals("unit")) unit = "pixel";
        if (measured<=0.0 || known<=0.0 || unit.startsWith("pixel") || ... ) {
            cal.pixelWidth = 1.0; cal.pixelHeight = 1.0; cal.pixelDepth = 1.0;
            cal.setUnit("pixel");
        } else {
            ... cal.pixelWidth = known/measured; ...
        }

    Mutates `cal` and returns whether the *scaled* arm was taken, so a caller can tell
    *removed the scale* from *set one* without re-running the test. ij1 has no such return
    and does not need one: `:109` compares the whole `Calibration` against a copy taken at
    `:32`, which is the test this function's caller still owes.

    **`gd.scaleChanged` is missing from `:98` and the omission is deliberate**, not an
    oversight to be corrected later. ij1's else-arm is
    `if (gd.scaleChanged || IJ.macroRunning()) cal.pixelWidth = known/measured;` — the flag
    is set by the subclass's own text listener (`:154-155`) when either of the first two
    fields is edited, so on a dialog nobody typed into, ij1 keeps the **old** pixel width
    and applies only the aspect ratio and the unit. PyFiji cannot deliver that event
    (module docstring), so this function takes the arm a macro takes: `IJ.macroRunning()` is
    the other disjunct and the reference's own arm is `IJ.run`. Naming it here rather than
    transcribing a flag that can never be true is `straightener.py:30-37`'s reading of an
    `instanceof` whose class has no door.

    **`pixelDepth` is guarded and the other two are not** (`:100-101`): a stack that has
    been given a real slice spacing keeps it, and one still at ij1's default 1.0 gets the
    new pixel width. So the same dialog answers make an isotropic voxel of one image and
    leave another anisotropic, off a field this dialog never shows.

    `unit.equals("A")` at `:87` is the Ångström shorthand; `IJ.angstromSymbol` is `'\\u00c5'`.
    """
    if unit == "A":                                               # :87
        unit = ANGSTROM_SYMBOL                                    # :88
    if measured == known and unit == "unit":                      # :90
        unit = "pixel"                                            # :91
    if (measured <= 0.0 or known <= 0.0 or unit.startswith("pixel")
            or unit.startswith("Pixel") or unit == ""):           # :92
        cal.pixel_width = 1.0                                     # :93
        cal.pixel_height = 1.0                                    # :94
        cal.pixel_depth = 1.0                                     # :95
        cal.set_unit("pixel")                                     # :96
        return False
    cal.pixel_width = known / measured                            # :99
    if cal.pixel_depth == 1.0:                                    # :100
        cal.pixel_depth = cal.pixel_width                         # :101
    if aspect_ratio != 0.0:                                       # :103
        cal.pixel_height = cal.pixel_width * aspect_ratio         # :104
    else:
        cal.pixel_height = cal.pixel_width                        # :106
    cal.set_unit(unit)                                            # :107
    return True


class ScaleDialog:
    """ScaleDialog, ScaleDialog.java:14-132 — a `PlugInFilter` with no processor in it.

    `setup` returns `DOES_ALL+NO_CHANGES` and `run(ImageProcessor)` never touches the
    argument: every statement is about the `Calibration`, which hangs off the `ImagePlus`.
    The `PlugInFilter` interface is the door and the processor is a parameter this class
    ignores, which is worth saying because it is what makes the row's cell a calibration
    reading rather than a pixel one.
    """

    def __init__(self):
        self.imp = None
        #: What `run` had computed when it reached `:71`. Not ij1's — this class keeps no
        #: state between statements — and here so that the five values the refused dialog
        #: would have been seeded with are inspectable rather than discarded.
        self.pending = None

    def setup(self, arg, imp):
        """ScaleDialog.setup, ScaleDialog.java:18-22.

            this.imp = imp;
            IJ.register(ScaleDialog.class);
            return DOES_ALL+NO_CHANGES;

        `IJ.register` pins the class against the plugin class loader's garbage collection so
        that its statics survive; this class has none, which makes the call a habit rather
        than a requirement here. `ij1/ij.py` has no `register` and needs none — ADR 0019's
        provenance model keeps one module object per ij1 class for the process's life.

        **This line said `return 0` from #302 to
        [#525](https://github.com/aseeber/PyFiji/issues/525)**, with `:21` as its comment and
        the Java three lines above it in this very docstring — a transcription of a statement
        the method does not contain, carrying the citation of the one it does. It cost the
        row more than a number: `0` clears `NO_IMAGE_REQUIRED`, so
        `PlugInFilterRunner.check_image_plus:252` asks for a type bit, finds none set, and
        calls `wrong_type` — and `wrong_type` builds its message out of the same flags, so
        the box names **no** accepted type at all. The row therefore stopped at the runner
        and never reached the `addPanel` its `MENU_GAPS` entry names. See
        `tests/test_plugin_filter_flags.py` for the derivation that would have caught it.
        """
        self.imp = imp                                            # :19
        # `:20` — `IJ.register`, a class-loader pin with nothing to pin on this class.
        return DOES_ALL + NO_CHANGES                              # :21

    def run(self, plane=None, *, roi=None, mask=None, snapshot=None):
        """ScaleDialog.run, ScaleDialog.java:24-120 — **the row, and it stops at `:71`.**

        **The signature is `PlugInFilterRunner._call`'s and it was `run(self, ip)` until
        [#525](https://github.com/aseeber/PyFiji/issues/525)**, which is the second half of
        the defect that ticket fixed one method up. With `setup` returning `0` the runner
        refused this row at its type gate and the call was never made; with the flag word
        right the call *is* made, and `run(self, ip)` would have turned it into
        `ScaleDialog.run() got an unexpected keyword argument 'roi'` — a `TypeError` that
        `Executer.run`'s `catch (Throwable)` files as a log line. #518 found that shape on
        `ij.plugin.filter.Analyzer` after landing the row; here both halves are fixed on the
        same commit, so the row stops where its `MENU_GAPS` entry says it does and
        `tests/test_analyze_rows.py` is what measures that rather than assuming it.

        None of the four parameters is read: `NO_CHANGES` is set and this class writes a
        calibration, never a pixel.

        `:29`'s `boolean global1 = imp.getGlobalCalibration()!=null;` is transcribed as the
        constant `False`, which is `straightener.py:30-37`'s reading of a test whose subject
        has no door. ADR 0007 §7 moved ij1's `static globalCalibration` to application state
        and nothing built the accessor, and the reason that is a fact rather than a gap is
        the call graph: ij1 has exactly **three** writers that can make it non-null —
        `ScaleDialog:113`, `Calibrator:199` and `ImageProperties:197` — and they are this
        row, `Analyze ▸ Calibrate...` (which refuses too, one widget later) and
        `Image ▸ Properties...`. Every other site in ij1 (`FileOpener:500`, `Analyzer:486`,
        `Slicer:103`) clears it or restores what it just cleared. So no PyFiji gesture can
        produce a non-null global calibration, and the two rows that *read* one are two of
        the three that could have set it.

        **This sentence said `Image ▸ Properties...` "has no module in this package at all"
        until [#319](https://github.com/aseeber/PyFiji/issues/319), and that half went
        false while the reading it supports stayed true.** `ij1/image_properties.py` exists
        now and its `GLOBAL_CALIBRATION_ABSENT` points back here rather than re-deriving the
        call graph; what makes the conclusion survive is that the new module refuses too —
        one widget *earlier* than this one. The third writer being built would have ended
        the argument, and a reader who found the module and not this correction would have
        had no way to tell which.

        `imp.getCalibration()` is `self.imp.calibration` for the same reason: ij1's accessor
        (`ImagePlus.java:2736-2745`) returns a copy of the global one when there is one and
        the image's own otherwise, and only the second arm is reachable here.
        """
        # :29 — see the docstring. The constant, with the call graph behind it.
        global1 = False                                           # noqa: F841
        cal = self.imp.calibration                                # :31
        cal_orig = cal.copy()                                     # :32
        is_calibrated = cal.scaled()                              # :33
        scale = NO_SCALE                                          # :36
        measured, length = seed_from_roi(self.imp.roi)            # :38-48
        known = 0.0                                               # :26
        aspect_ratio = 1.0                                        # :27
        unit = "pixel"                                            # :28
        digits = 2                                                # :37
        if is_calibrated:                                         # :50
            if measured != 0.0:                                   # :51
                known = measured * cal.pixel_width                # :52
            else:
                measured = 1.0 / cal.pixel_width                  # :54
                known = 1.0                                       # :55
            dscale = measured / known                             # :57
            digits = get_decimal_places(dscale)                   # :58
            unit = cal.get_unit()                                 # :59
            scale = IJ.d2s(dscale, digits) + " pixels/" + unit    # :60
            aspect_ratio = cal.pixel_height / cal.pixel_width     # :61
        digits = get_decimal_places(measured)                     # :64
        as_digits = 1 if aspect_ratio == 1.0 else 3               # :65
        gd = GenericDialog("Set Scale")                           # :66
        gd.add_numeric_field("Distance in pixels:", measured, digits, 8, None)   # :67
        gd.add_numeric_field("Known distance:", known, 2, 8, None)               # :68
        gd.add_numeric_field("Pixel aspect ratio:", aspect_ratio, as_digits, 8, None)  # :69
        gd.add_string_field("Unit of length:", unit)              # :70
        # `:66` is `new SetScaleDialog(title, scale, length)` in ij1, whose two extra
        # arguments are the padded label text and the button's restore string. Built as a
        # plain `GenericDialog` because both are read only by the two listeners this dialog
        # cannot fire; `scale`, `length`, `global1` and `cal_orig` are computed above so the
        # refusal below happens with the state ij1 would have, and `cal_orig` is what
        # `:109`'s equality test would compare against.
        self.pending = (scale, length, global1, cal_orig)
        # **The raise is here and not behind a `_refuse` helper**, which
        # `ij1/batch_converter.py` has and which this module carried for one draft.
        # `tools/mechanism_reach.py`'s `sealed` walk asks whether PyFiji has built a
        # method, and a `def` whose body has no `raise NotTranscribed` in it reads as
        # built — so the helper made this row look like one that reaches `addPanel` and
        # then does not, and the tool's `second-reading:` clause said so on the first run.
        # One indirection, one false green, caught by the instrument that exists for it.
        raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED_SENTENCE} yet")     # :71


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: **No `MENU_ROWS` and no `MENU_COMMAND`**: `_register_module` reads that as a module which
#: registers a refusal and no command, and `register_menu_rows` puts the label under
#: `NeedsMechanism` carrying this sentence. The class above is transcribed anyway, for
#: `roi_enlarger.py`'s reason — the arithmetic a refused click never reaches is still the
#: thing a later ticket has to get right, and here it is what makes *the cell is empty*
#: readable as *the row is a fixed point*.
MENU_GAPS = {
    "Set Scale...": NOT_TRANSCRIBED_SENTENCE,      # Menus.java:218
}
