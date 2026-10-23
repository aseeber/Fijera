"""TRANSCRIPTION — ij/plugin/filter/ScaleDialog.java, `Analyze ▸ Set Scale...`.

209 lines, one row, and **the measured click is a fixed point**. For
[#301](https://github.com/aseeber/PyFiji/issues/301); findings in
`docs/wayfinder/analyze-rows.md`.

    Analyze ▸ Set Scale...    ij.plugin.filter.ScaleDialog    Menus.java:218

Not an `IJ_Props.txt` row: the `Analyze` menu's own items are hard-coded, one call per row,
in ij1's menu builder (`Menus.java:211-219`) rather than read from the props file, which is
why `MENU_ROWS` below cites a line of `Menus.java` where every other module in this package
cites a props key. All four of #301's rows are that shape.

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

WHERE THE CLICK USED TO STOP, AND WHAT IT COST TO GET PAST IT
=============================================================
`run:71` is `gd.addPanel(makeButtonPanel(gd), GridBagConstraints.EAST, new Insets(5,0,0,0))`
— the *Click to Remove Scale* button, in a `java.awt.Panel` of its own — and from
[#301](https://github.com/aseeber/PyFiji/issues/301) to
[#553](https://github.com/aseeber/PyFiji/issues/553) that statement was this row's whole
`MENU_GAPS` entry, under the mechanism `channel_arranger.PANEL_ABSENT` named for #335 and
`ij1/batch_converter.py` re-used for #340. The four field calls above it were all built
(`:67-70`) and the two below it were too (`:73` `addCheckbox`, `:75` `addMessage`), so the
dialog was one widget short of drawable and the widget was a button.

**`GenericDialog.addPanel` is nine statements and was never what this row was waiting on.**
What was missing is one line of `makeButtonPanel`: `gd.unscaleButton.addActionListener(gd)`
(`:127`). A `java.awt.Panel` is a picture and `ij1/generic_dialog.py` could have placed one
since #37 — a `Cell` with children, a `FlowLayout` and `panel_size`, all of which existed —
but what a caller hands `addPanel` is a picture **plus a method of its own**, and this port
had no way to carry the second. `generic_dialog.Cell.action` is that way, `new_button` is
the constructor that refuses to build a button without one, and the one listener this row
needs is four field writes against `numberField` and `stringField` — every part of which
was already here. #553's finding is that reading: the mechanism named a container and was
gated on a *binding*, and the four labels on it split by whether their binding has a door.
Three of the four do not and they re-file on `ij.io.DirectoryChooser`.

`SetScaleDialog` IS A `GenericDialog` SUBCLASS, AND ONE OF ITS THREE OVERRIDES IS STILL DEAD
============================================================================================
`:134-209` is a private subclass with four fields and three overrides, and `SetScaleDialog`
below is the whole of it.

* `setup` (`:147-150`) pads the initial scale string with nineteen spaces and writes it into
  the message label. **It runs after `pack()`** (`GenericDialog.java:1564`), so in ij1 the
  dialog is sized by the 38-character placeholder `run:75` hands `addMessage`
  (`"Scale: 12345.789 pixels per centimeter"`) and the 36 characters the user actually sees
  are this one's — ij1 sizing a label by its widest future content,
  because `textValueChanged` will rewrite it as the user types and a `Label` does not
  re-layout. `GenericDialog.setup` is the hook and #553 is where it was built; this class is
  its only override in ij1's tree.
* `actionPerformed` (`:182-203`) is the *Click to Remove Scale* button, and it is **live**:
  it writes `0.00`, `1.0` and `pixel` into three fields, the pre-dialog `length` into the
  first, `<no scale>` into the label, and sets `scaleChanged`.
* `textValueChanged` (`:152-180`) is the live *Scale: nnn pixels/unit* readout and is
  **still dead**, for a reason that is not this class's: `generic_dialog.notify_listeners`
  is transcribed and nothing in `ui/` calls it — the finding `ij1/specify_roi.py:46` and
  `ij1/resizer.py:88` already carry — so no PyFiji dialog delivers a text event to anything.
  `scale_string` below is its arithmetic lifted out and graded on its own, which is the only
  way this repository can say anything true about a readout nobody can make change.

THE ROW RUNS AND ITS PICTURE WAITS ON `arrange_grid`'s COLUMN-GROWTH PASS
=========================================================================
**`Set Scale...` is the eighth dialog in this tree to reach that raise and the second on a
label this project calls `runs`**, after `Edit ▸ Selection ▸ Enlarge...`. `run:75`'s message
is a `REMAINDER` cell 38 characters wide and the two columns its four fields make are
narrower than it — 227 px against 280 at seven per character, 362 against 470 at twelve, and
194 against 227 under the live `QFontMetrics` the application installs. Under the
**zero-width** measurer it is the *Global* checkbox instead, 38 px against 49, on
`setInsets(0, 30, 0)`'s left inset. So this dialog refuses under every measurer, which
five of `arrange_grid`'s seven earlier rows also do — and it is the only one of the eight
that overflows on two **different cells** depending on the measuring stick, which is what
makes it the list's own control on whether the two kinds of overflow are one margin.

**That is not a false green and #502 is the ruling**, in the words it was written in:
*"both rows were `MENU_GAPS` entries on a layout pass their measured arm never reaches"*.
Under macro options `GenericDialog.show_dialog` returns at `:1509-1512`, before
`_add_buttons` and before `layout`, so `command-effects.tsv:354`'s cell is reproduced whole
and `IJ.run("Set Scale...", "distance=16 known=4 unit=mm")` writes a real calibration. What
a user who *clicks* the row gets is a `NotTranscribed` naming a pass this queue does not
carry a name for — which is strictly more than they got before #553 (a `NotTranscribed`
naming `addPanel`, on every arm including the macro one) and strictly less than a dialog.
`tests/test_scale_dialog.py` pins all four margins in the direction that fails when somebody
fixes the growth pass.

THE ONE FIELD THE TWO LISTENERS SHARE, AND THE DIVERGENCE IT LEAVES
===================================================================
`scaleChanged` is written by both overrides and read once, at `:98`:
`if (gd.scaleChanged || IJ.macroRunning()) cal.pixelWidth = known/measured;`. With the
button built and the text listener not, PyFiji can now set the flag by **one** of the two
gestures ij1 can. `apply_scale` below therefore still takes the `IJ.macroRunning()` arm
unconditionally, and that is a declared divergence in the user's favour rather than a
transcription gap: a faithful `if self.scale_changed` would mean that typing a known
distance and pressing OK — the thing this dialog is *for* — calibrated nothing, because the
event that would set the flag cannot be delivered. The field is transcribed, the button
writes it, and `apply_scale`'s own docstring is where the arm is argued.

NOT TRANSCRIBED, each named where it is: `gd.setSmartRecording` (`:83`, `:85`), whose flag
has had three readers since [#597](https://github.com/aseeber/PyFiji/issues/597) and whose
absence is why `tests/test_recorder.py` files `Set Scale...` under `DIFFERS` — this port
records `pixel=1` where ij1 leaves it out; the `IJ.recording()` block of `actionPerformed`
(`:195-201`), unbuilt rather than unreachable now that `IJ.recording()` answers an open
Recorder window; and
`ImagePlus.setGlobalCalibration` with the two statements behind the same checkbox —
`GLOBAL_CALIBRATION_ABSENT` below, which is `ij1/image_properties.py`'s absence reached by
the second of the three writers that could set it.
"""
from __future__ import annotations

import math

from pyfiji.ij1 import generic_dialog
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import URL2, d2s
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

#: ~~`NOT_TRANSCRIBED_SENTENCE`~~ — **struck by
#: [#553](https://github.com/aseeber/PyFiji/issues/553), which built the mechanism.** It read:
#:
#:     "GenericDialog.addPanel, which ScaleDialog.run calls once (:71) to put a
#:      java.awt.Panel holding the Click to Remove Scale button into the Set Scale dialog,
#:      anchored EAST at insets 5,0,0,0 -- the row reaches it as the fifth of its seven
#:      dialog calls, after three addNumericFields and an addStringField that
#:      ij1/generic_dialog.py does build and before the addCheckbox and addMessage it builds
#:      too, so this dialog is one widget short of drawable and the widget is a button"
#:
#: Every clause of that is true and the count in it was exact: five of seven, and the
#: statement really is the only one of the dialog's calls with no counterpart. What it got
#: wrong is the same thing `GenericDialog.SLIDER_ABSENT` got wrong from the other end — it
#: priced the **container** and the thing that was missing was the **binding**. The constant
#: is deleted rather than kept, because `tests/test_command_registry.py`'s dead-vocabulary
#: rule reads live refusal sentences and a constant nothing raises is exactly what it is for
#: (`GenericDialog`'s own note on `SAME_ROW_ABSENT`, #314).

#: `run:75`'s message, `"Scale: "+"12345.789 pixels per centimeter"` — **two literals ij1
#: concatenates at compile time**, written here as the one string they make. It is a width
#: reservation and not a reading: no scale this dialog can compute prints it, and
#: `SetScaleDialog.setup` replaces the whole label the moment `pack()` has used it. So this
#: constant is what decides the Set Scale dialog's width, and the four fields above it are
#: not — which is why this dialog is the eighth to reach `arrange_grid`'s column-growth
#: raise, on a 38-character `REMAINDER` cell over two columns the fields make narrower.
#: `tests/test_scale_dialog.py` pins the margin under all four measurers this tree has.
SCALE_PLACEHOLDER = "Scale: 12345.789 pixels per centimeter"

#: `SetScaleDialog.unscaleButton`'s label, `:126`. A **sentence** rather than a word: the
#: button says what clicking it does, which is why it is 136 px wide and why the panel it
#: sits in is what sets this dialog's minimum width above its own fields.
UNSCALE_LABEL = "Click to Remove Scale"

#: What the *Global* checkbox's three statements wait on. **Not a `MENU_GAPS` entry and
#: therefore not a `command_survey.MECHANISM_NAMES` name**: the committed cell's click does
#: not reach it — both of ADR 0014's specimens are uncalibrated, so `global1` is false, the
#: box opens clear and `getNextBoolean` answers false — and a second name in the queue with
#: no row behind it is dead vocabulary. `RAW_LENGTH_ABSENT`'s rule, one constant down.
#:
#: **It is reachable by a gesture as of [#553](https://github.com/aseeber/PyFiji/issues/553)
#: and that is the honest difference from the three other absences this module names**: a
#: user who ticks *Global* and presses OK gets this raise where ij1 would have set a static.
#: `ij1/image_properties.py` has had exactly that shape since
#: [#525](https://github.com/aseeber/PyFiji/issues/525) — same checkbox, same three
#: statements, same raise on the true arm — and this row is the second of the three writers
#: ij1 has. `run`'s own docstring carries the call graph that makes the absence a fact rather
#: than a gap.
GLOBAL_CALIBRATION_ABSENT = (
    "ImagePlus.setGlobalCalibration (ImagePlus.java:2753-2760), the static that makes one "
    "calibration answer for every open image (:113). ADR 0007 section 7 moved it to "
    "application state and nothing built the accessor, so ImagePlus.getGlobalCalibration is "
    "permanently null here and :29's global1 is the constant False. The two statements "
    "behind the same checkbox go with it: WindowManager.repaintImageWindows (:115), which "
    "this package has no repaint of any kind for, and FileOpener.setShowConflictMessage "
    "(:119) -- which ij1/file_opener.py does have, and which is therefore the one of the "
    "three that is declined for its neighbours rather than for itself")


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

    ~~*"a flag that can never be true"*~~ — **half of that went false at
    [#553](https://github.com/aseeber/PyFiji/issues/553)** and the ruling it supports did
    not move. `SetScaleDialog.action_performed` sets `scale_changed`, so one of ij1's two
    writers now exists here and the other still does not. Transcribing the test would
    therefore reproduce ij1 for a user who pressed *Click to Remove Scale* and diverge for
    every user who typed, and it would diverge in the direction that silently calibrates
    nothing — the gesture this dialog exists for. So the unconditional arm stays, the flag
    is transcribed on the subclass where ij1 keeps it, and **the divergence is declared
    rather than paid**: what would pay it is a text-event delivery in `ui/`, which is one
    absence over three modules and not this row's.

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


class SetScaleDialog(GenericDialog):
    """SetScaleDialog, ScaleDialog.java:134-209 — the package-private subclass, **built.**

    Four fields and three overrides, and the three are in three different states here:
    `setup` and `action_performed` run, `text_value_changed` cannot be delivered. The module
    docstring is where that is read as one thing; what is below is each method.

    ij1 gives this class `super(title)` and keeps the other two constructor arguments for
    itself, so `initial_scale` and `length` are state of the subclass and not of the dialog.
    Both are computed before any widget exists — `run:36` and `run:34`/`:42`/`:46` — which is
    what lets `setup` write a label the dialog has already been packed around and what lets
    the button restore a number the user may have typed over.
    """

    def __init__(self, title, scale, length, measure=None):
        """SetScaleDialog(String,String,String), ScaleDialog.java:141-145."""
        super().__init__(title, measure)                           # :142
        self.initial_scale = scale                                 # :143
        self.length = length                                       # :144
        #: `unscaleButton` (`:137`). The `Cell` `ScaleDialog.make_button_panel` builds,
        #: assigned **into this object by the caller** exactly as ij1's `:126` does — the
        #: panel builder is a method of `ScaleDialog` and the button is a field of this
        #: class, which is ij1's own split and is why `actionPerformed` can compare against
        #: it. `None` until the panel is built, and nothing here reads it: the binding is
        #: `Cell.action` rather than a source comparison, so this field exists to say that
        #: ij1 keeps one rather than to be tested against.
        self.unscale_button = None                                 # :137
        #: `scaleChanged` (`:139`) — written here by `action_performed` and in ij1 by
        #: `textValueChanged:154-155` as well, read once at `run:98`. See `apply_scale`
        #: for the arm this port takes instead and why.
        self.scale_changed = False                                 # :139

    def setup(self):
        """setup(), ScaleDialog.java:147-150 — ij1's **only** override of the hook.

            initialScale += "                   ";
            setScale(initialScale);

        Nineteen spaces, counted off the shipped source rather than described. They are a
        width reservation and nothing else: `GenericDialog.showDialog:1564` calls this after
        `pack()`, so the dialog is already as wide as `run:75`'s placeholder message and the
        text written here only has to fit inside it. `textValueChanged` then rewrites the
        same `Label` as the user types, and an AWT `Label` inside a packed non-resizable
        `Dialog` keeps its bounds — so the padding is what stops a longer readout being
        clipped, on a component nothing will re-measure.

        **It mutates `initial_scale`**, which matters for exactly one reason: a dialog shown
        twice would pad twice. ij1 has the same bug and no way to reach it — `showDialog` is
        called once per `ScaleDialog.run` and `run` builds a new subclass each time.
        """
        self.initial_scale += " " * 19                             # :148
        self.set_scale(self.initial_scale)                         # :149

    def set_scale(self, the_scale):
        """setScale(String), ScaleDialog.java:205-207.

            ((Label)theLabel).setText("Scale: "+theScale);

        `theLabel` is `GenericDialog`'s own field — the component the **last** `addMessage`
        made (`:66`, `GenericDialog.java:1651`) — and the cast at `:206` is ij1 asserting
        that this dialog's last message is a one-line `Label` rather than a
        `MultiLineLabel`. It holds because `run:75` passes a string with no newline in it.
        """
        self.the_label.text = "Scale: " + the_scale                # :206

    def action_performed(self):
        """actionPerformed(ActionEvent), ScaleDialog.java:182-203 — the Unscale button.

            super.actionPerformed(e);
            if (e.getSource()==unscaleButton) {
                ((TextField)numberField.elementAt(0)).setText(length);
                ((TextField)numberField.elementAt(1)).setText("0.00");
                ((TextField)numberField.elementAt(2)).setText("1.0");
                ((TextField)stringField.elementAt(0)).setText("pixel");
                setScale(NO_SCALE);
                scaleChanged = true;
                ...

        **`super.actionPerformed(e)` and the `if` are one dispatch in ij1 and two things
        here.** That call is `GenericDialog.actionPerformed:1702-1723`, whose three arms
        compare the source against `okay`, `cancel` and `help`; `ui/generic_dialog.py` makes
        that comparison itself when it wires each button, so by the time this method runs the
        source is known to be the fourth button and the `if` has already been answered by the
        binding. `generic_dialog.new_button`'s docstring is where that substitution is
        argued; the effect of `super` on this path is `notifyListeners(e)`, which no PyFiji
        dialog delivers.

        **The three literals are not the dialog's defaults and one of them is not even this
        dialog's.** `0.00` and `1.0` are written as the strings ij1 writes — not `d2s` of
        anything, so the aspect ratio field comes back `1.0` where `run:69` seeded it `1.0`
        through a one-digit `IJ.d2s` and the two agree by coincidence rather than by rule.
        `length` is the **pre-dialog** reading of the selection, formatted to two decimals at
        `run:46`, where the field itself was seeded at `get_decimal_places(measured)` places:
        so on a 16-pixel rectangle the field opens `16` and this button puts `16.00` in it.
        That divergence is ij1's and has been recorded in `seed_from_roi` since #301 as a
        thing no click could reach; it is reachable now and
        `tests/test_scale_dialog.py` asserts it.

        `:191`'s `IJ.isMacOSX() && false` is a hide-and-show that cannot run — ij1's own
        `&& false` — and `:195-201`'s `IJ.recording()` block is unbuilt here, reachable since
        #597 with a Recorder open. Both are comments rather than code, for
        `CONTEXT.md`'s twelfth caution: a line credited with a mechanism it does not
        implement is worse than an absent one.
        """
        self.number_field[0].text = self.length                    # :185
        self.number_field[1].text = "0.00"                         # :186
        self.number_field[2].text = "1.0"                          # :187
        self.string_field[0].text = "pixel"                        # :188
        self.set_scale(NO_SCALE)                                   # :189
        self.scale_changed = True                                  # :190
        # `:191-194` — `if (IJ.isMacOSX() && false)`, which ij1 cannot enter.
        # `:195-201` — the `IJ.recording()` block: `Recorder.disableCommandRecording`
        # and then one of `recordCall("imp.removeScale();")` / `record("Image.removeScale")`.
        # Both calls exist in `ij1/recorder.py` since #597 and nothing here makes them.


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
        #: The dialog `run` built, kept so a test can read the widgets back without
        #: re-driving the row. ~~*"What `run` had computed when it reached `:71` … so that
        #: the five values the refused dialog would have been seeded with are inspectable
        #: rather than discarded"*~~ — that was a tuple standing in for a dialog object
        #: that could not be built, and
        #: [#553](https://github.com/aseeber/PyFiji/issues/553) replaced it with the dialog.
        #: ij1 keeps no such field; `run` is one method and its local is `gd`.
        self.gd = None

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

    def make_button_panel(self, gd):
        """makeButtonPanel(SetScaleDialog), ScaleDialog.java:122-130 — **built since #553.**

            Panel panel = new Panel();
            panel.setLayout(new FlowLayout(FlowLayout.CENTER, 0, 0));
            gd.unscaleButton = new Button("Click to Remove Scale");
            gd.unscaleButton.addActionListener(gd);
            panel.add(gd.unscaleButton);
            return panel;

        Five statements, and `:127` is the one the whole mechanism turned out to be about.
        A method of `ScaleDialog` taking the dialog as its argument, which is ij1's own
        shape and is why the button ends up a field of `SetScaleDialog` and a child of a
        panel `ScaleDialog` owns.

        **`FlowLayout(CENTER, 0, 0)` and not `(CENTER, 5, 0)`**, which is the odd one out
        among the eight of ij1's nine `Button` panels that set a layout at all — the other
        seven gap by five — and it matters
        to a number: `panel_size` puts the hgap at both ends as well as between, so a zero
        gap makes this panel exactly as wide as its one button where a gap of five would
        have made it ten wider.
        """
        return generic_dialog.new_panel([self._unscale_cell(gd)],      # :124-125, :128-129
                                        align=generic_dialog.CENTER, hgap=0, vgap=0)

    @staticmethod
    def _unscale_cell(gd):
        """`:126-127` — the button and the listener, which ij1 writes as two statements.

        Separate from `make_button_panel` only so that the assignment into the dialog
        (`gd.unscaleButton = …`, `:126`) and the binding (`:127`) stay one expression:
        `generic_dialog.new_button` will not build a button without an action, so the two
        ij1 statements cannot come apart here even by accident.
        """
        gd.unscale_button = generic_dialog.new_button(                 # :126-127
            UNSCALE_LABEL, gd.action_performed)
        return gd.unscale_button

    def run(self, plane=None, *, roi=None, mask=None, snapshot=None):
        """ScaleDialog.run, ScaleDialog.java:24-120 — **the row, whole since #553.**

        **The signature is `PlugInFilterRunner._call`'s and it was `run(self, ip)` until
        [#525](https://github.com/aseeber/PyFiji/issues/525)**, which is the second half of
        the defect that ticket fixed one method up. With `setup` returning `0` the runner
        refused this row at its type gate and the call was never made; with the flag word
        right the call *is* made, and `run(self, ip)` would have turned it into
        `ScaleDialog.run() got an unexpected keyword argument 'roi'` — a `TypeError` that
        `Executer.run`'s `catch (Throwable)` files as a log line. #518 found that shape on
        `ij.plugin.filter.Analyzer` after landing the row; here both halves were fixed on
        one commit, and `tests/test_analyze_rows.py` is what measures that rather than
        assuming it.

        **`:60` was `IJ.d2s` and `IJ` is not imported in this module**, which is the one
        live defect #553 found in code #301 had already written. The statement is inside
        `if (isCalibrated)` and ADR 0014's two specimens are both uncalibrated, so no test
        and no measured click had ever executed it; with the row refusing eleven lines
        later nothing else could. It is `d2s`, the module-level import, and the arm is
        exercised by `tests/test_scale_dialog.py` on a calibrated image — which is the
        general shape worth keeping: **a refusal below an untaken branch hides a NameError
        in it, because neither the suite nor the reference ever reaches the line.**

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
        # :29 — see the docstring. The constant, with the call graph behind it. It had a
        # `noqa: F841` until #553 and does not need one now: `:73` reads it, which is the
        # *Global* checkbox's initial state and the one use ij1 has for it before `:114`.
        global1 = False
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
            scale = d2s(dscale, digits) + " pixels/" + unit       # :60
            aspect_ratio = cal.pixel_height / cal.pixel_width     # :61
        digits = get_decimal_places(measured)                     # :64
        as_digits = 1 if aspect_ratio == 1.0 else 3               # :65
        self.gd = gd = SetScaleDialog("Set Scale", scale, length)  # :66
        gd.add_numeric_field("Distance in pixels:", measured, digits, 8, None)   # :67
        gd.add_numeric_field("Known distance:", known, 2, 8, None)               # :68
        gd.add_numeric_field("Pixel aspect ratio:", aspect_ratio, as_digits, 8, None)  # :69
        gd.add_string_field("Unit of length:", unit)              # :70
        gd.add_panel(self.make_button_panel(gd),                  # :71
                     generic_dialog.EAST, (5, 0, 0, 0))
        gd.set_insets(0, 30, 0)                                   # :72
        gd.add_checkbox("Global", global1)                        # :73
        gd.set_insets(10, 0, 0)                                   # :74
        gd.add_message(SCALE_PLACEHOLDER)                         # :75
        gd.add_help(URL2 + "/docs/menus/analyze.html#scale")      # :76
        gd.show_dialog()                                          # :77
        if gd.was_canceled:                                       # :78
            return                                                # :79
        measured = gd.get_next_number()                           # :80
        known = gd.get_next_number()                              # :81
        # `:82-83` and `:85` — `gd.setSmartRecording(true/false)` around the third field,
        # a `ij.plugin.frame.Recorder` flag with no reader in this tree. Named in the
        # module docstring; `generic_dialog.set_default_string` is where a store would go.
        aspect_ratio = gd.get_next_number()                       # :84
        unit = gd.get_next_string()                               # :86
        # `:87-88`'s Ångström substitution is `apply_scale`'s first statement rather than
        # this method's, because ij1 writes the same two lines in both places and only one
        # of them can be the transcription. The second copy is `:90`'s, which is the one
        # `apply_scale` carries; this one is left to it so that a single function answers
        # for the whole of `:87-107`.
        global2 = gd.get_next_boolean()                           # :89
        apply_scale(cal, measured, known, aspect_ratio, unit)     # :90-108
        if not cal.equals(cal_orig):                              # :109
            self.imp.set_calibration(cal)                         # :110
            self.imp.changes = True                               # :111
        if global2:                                               # :113
            raise NotTranscribed(f"PyFiji has no {GLOBAL_CALIBRATION_ABSENT} yet")
        # `:113`'s `imp.setGlobalCalibration(global2?cal:null)` on the false arm is
        # `setGlobalCalibration(null)`, which is faithfully nothing in a runtime that has
        # no global calibration to clear. `ij1/image_properties.py:730` is the same pair of
        # lines on the other row that could write one.
        #
        # `:114`'s `global2 || global2!=global1` is therefore `False || False!=False`: both
        # disjuncts are false, so this row always takes the `else` and repaints its own
        # window. `WindowManager.repaintImageWindows` (`:115`) is named above with the
        # static it goes with rather than here, because the two cannot come apart.
        self.imp.repaint_window()                                 # :117
        # `:118-119` — `FileOpener.setShowConflictMessage(true)`, guarded by
        # `global2 && global2!=global1`, which is false for the same reason.


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one row, and it **runs** as of [#553](https://github.com/aseeber/PyFiji/issues/553).
#:
#: ~~*"**No `MENU_ROWS` and no `MENU_COMMAND`**: `_register_module` reads that as a module
#: which registers a refusal and no command, and `register_menu_rows` puts the label under
#: `NeedsMechanism` carrying this sentence. The class above is transcribed anyway, for
#: `roi_enlarger.py`'s reason — the arithmetic a refused click never reaches is still the
#: thing a later ticket has to get right, and here it is what makes *the cell is empty*
#: readable as *the row is a fixed point*."*~~ — and the bet that comment made came in:
#: `apply_scale`, `seed_from_roi`, `get_decimal_places` and `scale_string` were written
#: against a dialog nobody could open and not one of them needed changing when the dialog
#: opened. What #553 added to this file is a subclass, a panel and the twenty statements
#: below the `showDialog` that used to be a raise.
#:
#: **No `BUILT_LABELS`** — `executer.is_built`'s `built is None` fallthrough, for a module
#: that registers one label.
MENU_ROWS = {
    "Set Scale...": "",                            # Menus.java:218
}

MENU_COMMAND = ScaleDialog
