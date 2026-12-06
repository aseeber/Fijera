"""TRANSCRIPTION — ij/plugin/filter/ImageProperties.java, `Image ▸ Properties... [P]`.

358 lines, one row, and **it is `ij.plugin.filter.ScaleDialog` one widget earlier**. For
[#319](https://github.com/aseeber/PyFiji/issues/319); findings in
`docs/wayfinder/image-rows.md`.

    Image ▸ Properties...    ij.plugin.filter.ImageProperties    Menus.java:174

Not an `IJ_Props.txt` row: the `Image` menu's own items are hard-coded, one call per row, in
ij1's menu builder (`Menus.java:167-186`), so `MENU_GAPS` below cites a line of `Menus.java`
where most of this package cites a props key. `ij1/scale_dialog.py` is the same shape, and it
is this ticket's neighbour one menu over.

**No Fiji was launched, no `jjs` was run and no reference was taken**: every figure here comes
off `docs/wayfinder/command-effects.tsv`, the pinned 1.54p tree under `build/ij1src/`, and
this package's own source.

WHERE THE CLICK USED TO STOP, AND WHAT THE SEVENTH CALL COST
============================================================
`showDialog` makes nineteen calls on its `GenericDialog`, and from
[#319](https://github.com/aseeber/PyFiji/issues/319) to
[#525](https://github.com/aseeber/PyFiji/issues/525) the first six landed and the seventh
refused:

    :66-68   addNumericField("Channels (c):" / "Slices (z):" / "Frames (t):", n, 0)
    :69      setInsets(0, 5, 0)
    :70      addMessage("Note: c*z*t must equal N", null, Color.darkGray)
    :71      setInsets(15, 0, 0)
    :75      addNumericField("Pixel_width:", cal.pixelWidth, digits, 9, null)
    :76      addToSameRow()                                            <-- the wall, until #525

**All nineteen land now**, and the other twelve were calls this package already had — which
is what that arrangement was for: the row named the widget's own sentence rather than a copy,
so when the widget landed there was one place to look and nothing to reconcile.

**This dialog is the one that made `generic_dialog.arrange_grid` count its columns.** Three
of its rows are *label, field, label, field* — each of pixel width, height and depth with its
unit box beside it — so it is the first dialog in this tree that needs **four** columns, and
the first whose button row takes `GenericDialog.java:1551`'s `REMAINDER` arm.

**The message at `:70` is one line, which is why it is not `ij.gui.MultiLineLabel`.**
`addMessage` builds a `MultiLineLabel` only for text containing a newline
(`GenericDialog.java:794-795`), and #356's `Compiler...` refuses there on a four-line `info`.
`"Note: c*z*t must equal "+stackSize` has no newline, so this dialog walks past the mechanism
its neighbour stops on and stops on the next one.

THE PAIR WITH `ScaleDialog`, WHICH IS THE READING RATHER THAN A COINCIDENCE
==========================================================================
Both classes are `ij.plugin.filter`, both write an `ij.measure.Calibration` out of a
`GenericDialog`, both end with the same four statements — `setGlobalCalibration`, a repaint
fork, `FileOpener.setShowConflictMessage`, a `Recorder` block — and until #525 neither could
draw:

    ScaleDialog       7 dialog calls, stops on the 5th   addPanel        (a component)
    ImageProperties  19 dialog calls, stops on the 7th   addToSameRow    (a flag)

(#553 struck the first row of that table: `ScaleDialog` stops on none of the seven now.)

So the two are not one mechanism appearing twice, and **#525 is what cashed that reading**:
one of the two rows runs and the other does not. ~~*"`addPanel` is a component `arrange_grid`
has no cell kind for, and its contents are widgets `BatchConverter` and `ScaleDialog`
construct themselves"*~~ — half right, and
[#553](https://github.com/aseeber/PyFiji/issues/553) is where the other half came due:
`arrange_grid` had a cell kind for a `Panel` all along, and what the two callers construct
themselves is not the widgets but the **listeners on them**. `addToSameRow` was two booleans
this class's own layout engine could branch on. A reading that filed both under *"the dialog
is unbuilt"* would have priced them alike and been wrong by one ticket; the table above
priced them apart for a reason that was wrong by two, and the row still ran first. The pair
is complete now — both rows run, 28 tickets apart, on two mechanisms neither of which was
what its name said.

WHAT THE MEASURED CELL PROVES, AND WHAT IT DOES NOT
===================================================
`docs/wayfinder/command-effects.tsv:165` records `OK` with `after=-` and `obs=-` on both
specimens, 11 ms and 8 ms. That is `--pane tier`'s `silent` predicate and, as on
`Set Scale...`, it is **the arithmetic returning what it was given** rather than a click that
stopped early. `apply_properties` below is the whole of it and `tests/test_image_rows.py`
drives it on both specimens' preconditions to show the fixed point.

The trace on ADR 0014's precondition (`img=64x64x17:8bit`, uncalibrated) is:

    c*z*t = 1*17*1 = 17 = getImageStackSize(), so :126 sets the dimensions it already has
    xunit2/yunit2/zunit2 come back "pixel", "-", "-" -- the two SAMEs change nothing
    pixelWidth/Height/Depth come back 1.0/1.0/1.0, so :166-168 rewrites the same numbers
    "0 sec" splits to ("0","sec"), so frameInterval stays 0.0 and :177's fps arm is skipped
    "0,0,0" splits to three zeros, so the three origins stay 0.0
    both checkboxes read false, so setInvertY(false) and global2=false
    :195's `!cal.equals(calOrig)` is false, so there is no setCalibration
    :197 is setGlobalCalibration(null) and :201 is imp.repaintWindow()

**Both of this dialog's checkboxes are `the-macro-fork.md` §3's blind spot, and on these two
specimens both arms agree.** `getNextBoolean` under macro options throws the widget's state
away and answers `isMatch(options, key+" ")`, which is false for every key of
`path=<tmp>/o.tif`; the seeds are `cal.getInvertY()` and `imp.getGlobalCalibration()!=null`,
and on an uncalibrated specimen in a runtime with no global calibration both of those are
false too. So the cell is worth its full weight here — which is a claim about *these*
specimens and not about the row.

FIVE LOCALS ARE COMPUTED AND NEVER READ, AND THREE OF THEM READ THE WRONG FIELDS
===============================================================================
There is a sixth, one screen up: `PIXEL` (`:17`) is a declared unit index no arm of
`getUnitIndex` can return — see `UNITS_PER_CM`'s note.

`project` (`:60-64`) reads the `CompositeProjection` property and normalises it to one of
`Min`, `Max`, `Sum` across five statements — and nothing below reads it. `reset` (`:139`) is
declared `false`, never assigned and never tested; the branch it was named for is at `:159`
and asks the fields directly. And `textValueChanged`'s first three statements (`:298-300`)
parse three numeric fields into `channels`, `depth` and `frames`, none of which is read —
and all three indices are off by one against their names: `elementAt(2)` is *Frames (t):*,
`elementAt(3)` is *Pixel_width:* and `elementAt(4)` is *Pixel_height:*, because `showDialog`
itself takes the width/height/depth trio from `3`, `4` and `5` (`:101-103`).

`composite_projection` below transcribes the first, because the normalisation is five
statements of real string handling with two findings in it and a reader finding it absent
could not tell a reading from an oversight — `thread_lister.WINDOW_TITLE`'s rule. The other
four are recorded here and nowhere else: a dead local has no behaviour to transcribe.

NOT TRANSCRIBED, each named where it is
=======================================
* ~~`gd.setSmartRecording` (`:171`, `:183`, `:185`) and the `IJ.recording()` block (`:205-221`)~~ — wired in `show_dialog`.
* `ImagePlus.setGlobalCalibration` (`:197`), `WindowManager.repaintImageWindows` (`:199`) and
  `FileOpener.setShowConflictMessage` (`:203`) — all three are wired behind the *Global*
  checkbox.
* `textValueChanged`'s **delivery** — `generic_dialog.notify_listeners` is transcribed and
  nothing in `ui/` calls it (`ij1/specify_roi.py:46`, `ij1/resizer.py:88`,
  `ij1/scale_dialog.py`), so no PyFiji dialog delivers a text event to anything.
  `duplicate_pixel_width` and `rescale_on_unit_change` below are that method's arithmetic
  lifted out and graded on their own, which is `scale_dialog.scale_string`'s treatment of the
  same problem.
"""
from __future__ import annotations

import math

from pyfiji.ij1 import file_opener, generic_dialog, image_plus
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import IJ, d2s
from pyfiji.ij1.plugin_filter import DOES_ALL, NO_CHANGES
from pyfiji.ij1.window_manager import WindowManager

#: `ImageProperties.SAME`, `:14` — what the Y and Z unit fields show when they match X.
#: A **display** token and not a value: `:151` and `:154` compare the answer against it and
#: leave the unit alone when it comes back, so a user who types `-` into the Y field gets the
#: X unit rather than a unit called `-`.
SAME = "-"

#: `IJ.micronSymbol`, `IJ.java:57` — `'µ'`, MICRO SIGN U+00B5. A field of `ij.IJ` and not of
#: this class, kept here for `scale_dialog.ANGSTROM_SYMBOL`'s reason: `get_unit_index` and
#: `apply_properties` are its only readers in the tree and `ij1/ij.py` has no cause to carry
#: it for one row. **Not U+03BC GREEK SMALL LETTER MU** — `calibration.sanitize_unit` writes
#: this same code point for `"um"`, and the two would compare unequal.
MICRON_SYMBOL = "µ"

#: `ImageProperties`' eleven unit indices, `:16-17`. Positional constants rather than an enum
#: because `get_units_per_cm` switches on them and `OTHER_UNIT` is the `default` arm.
#:
#: **`PIXEL` is declared and unreachable**, which makes it the sixth dead thing in this class
#: (the module docstring counts the other five). `getUnitIndex`'s ladder has ten arms and none
#: of them returns it: an unscaled image's unit is `"pixel"`, which matches nothing above
#: `OTHER_UNIT` and comes back as 10. So the one unit every uncalibrated image in ImageJ has
#: is the one this table cannot name, and `get_units_per_cm` answers 0.0 for it by the
#: `default` arm rather than by its own case. Kept because ij1 declares it and a reader
#: finding it absent would have to guess whether that was a reading or an oversight.
NANOMETER = 0
MICROMETER = 1
MILLIMETER = 2
CENTIMETER = 3
METER = 4
KILOMETER = 5
INCH = 6
FOOT = 7
MILE = 8
PIXEL = 9
OTHER_UNIT = 10

#: `getUnitsPerCm`'s switch, `:279-292`, as a table. **Three of the nine are rounded decimals
#: rather than exact conversions** — an inch is 0.3937 per cm where 1/2.54 is 0.39370078…, a
#: foot 0.0328083 where 1/30.48 is 0.032808398…, and a mile 0.000006213 where the exact value
#: is 0.0000062137119…. So an inch-to-micron rescale in this dialog is right to five figures
#: and no more, and that is ij1's arithmetic rather than a transcription loss.
#:
#: `PIXEL` and `OTHER_UNIT` are absent on purpose: both fall to the `default` arm's 0.0, which
#: `get_new_scale` reads as *no conversion is possible* rather than as a scale of zero.
UNITS_PER_CM = {
    NANOMETER: 10000000.0,          # :281
    MICROMETER: 10000.0,            # :282
    MILLIMETER: 10.0,               # :283
    CENTIMETER: 1.0,                # :284
    METER: 0.01,                    # :285
    KILOMETER: 0.00001,             # :286
    INCH: 0.3937,                   # :287
    FOOT: 0.0328083,                # :288
    MILE: 0.000006213,              # :289
}

#: `textValueChanged`'s sentinel, `:298-315` — `Tools.parseDouble(text, -99)`. A **value** and
#: not `NaN`, which is the finding: a width field holding the literal `-99` parses fine and is
#: then read as unparseable at `:322`, so typing it switches the duplication off.
UNPARSEABLE = -99.0


# --------------------------------------------------------------------------- ij.util.Tools

def split(s, delimiters):
    """`Tools.split(String, String)`, ij/util/Tools.java:250-263 — a `StringTokenizer`.

        StringTokenizer t = new StringTokenizer(str, delim);

    `ij.util.Tools` has no module in this package, and creating one to hold three lines would
    put a file in the registration walk for every row (`ij1/duplicator.py:195-199`), so each
    caller gets its own copy. This is the third.

    **A `StringTokenizer` yields no empty tokens**, which is not what `str.split` does and is
    load-bearing twice here. `"0,,5"` is two tokens and not three, so `apply_properties` reads
    the `5` as the *Y* origin; and `" 0 , 0 "` is two tokens with no padding, so a user's
    spaces never reach the parser. Every character of `delimiters` is a delimiter in its own
    right — `" -"` splits on either — which is what lets `validate_interval` insert a space
    and have `"0sec"` and `"0 sec"` take the same path afterwards.

    The `delim.equals("\\n")` arm (`:251-252`) routes to `split_lines`, which handles
    `\\r`, `\\n`, and `\\r\\n` via Java `BufferedReader.readLine()` semantics.
    """
    if delimiters == "\n":                                            # :251-252
        return split_lines(s)
    out = []
    token = ""
    for ch in s:                                                      # :253
        if ch in delimiters:
            if token:
                out.append(token)
            token = ""
        else:
            token += ch
    if token:
        out.append(token)
    return tuple(out)


def split_lines(s):
    """`Tools.splitLines(String)`, ij/util/Tools.java:265-280 (`BufferedReader.readLine`)."""
    lines = []
    i = 0
    n = len(s)
    while i < n:
        start = i
        while i < n and s[i] not in ("\r", "\n"):
            i += 1
        lines.append(s[start:i])
        if i < n:
            if s[i] == "\r" and i + 1 < n and s[i + 1] == "\n":
                i += 2
            else:
                i += 1
    return tuple(lines)


def parse_double(s, default_value=math.nan):
    """`Tools.parseDouble(String[, double])`, ij/util/Tools.java — both overloads.

        try {return Double.parseDouble(s);}
        catch(NumberFormatException e) {return defaultValue;}

    **Not `prefs.parse_double`**, which is `Double.valueOf` and throws: every caller here tests
    the answer and substitutes, so a throwing parser would turn a typo in the *Origin* field
    into a lost click. `ij1/distribution.py` and `ij1/duplicator.py` carry the same private
    copy for the same reason; this one takes the default because `textValueChanged` uses the
    two-argument overload and `apply_properties` uses the one-argument one.
    """
    try:
        return float(s)
    except (TypeError, ValueError):
        return default_value


# --------------------------------------------------------- the unit-conversion arithmetic

def get_unit_index(unit):
    """getUnitIndex, ImageProperties.java:255-277 — a unit string to one of eleven indices.

        unit = unit.toLowerCase(Locale.US);
        if (unit.equals("cm")||unit.startsWith("cent")) return CENTIMETER;
        ...
        else return OTHER_UNIT;

    **The ladder is ordered and the order is load-bearing in one place.** `"m"` reaches the
    `METER` arm at `:267`, but `"mm"` and `"mile"` are tested above it (`:259`, `:273`), and
    the spelling accepted there is `startsWith("meter")` — so `"metre"` is `OTHER_UNIT` while
    `"meters"` is `METER`, an asymmetry rather than a reading.

    **`"u"` is a prefix test and catches more than microns.** `:263` accepts anything starting
    with the micro sign, with `"u"`, or with `"micro"`, so `"um"`, `"µm"`, `"micron"` and
    `"units"` all answer `MICROMETER`. A calibration whose unit is `"units"` therefore
    rescales as if it were microns when the unit field is retyped — ij1's, and the one case
    where this table is wrong about a real image.

    `toLowerCase(Locale.US)` is `str.lower()` here. The locale argument exists in ij1 because
    Turkish lower-cases `I` to a dotless `ı` and would break `"INCH"`; `str.lower` has no
    locale to get wrong.
    """
    unit = unit.lower()                                               # :256
    if unit == "cm" or unit.startswith("cent"):                       # :257-258
        return CENTIMETER
    if unit == "mm" or unit.startswith("milli"):                      # :259-260
        return MILLIMETER
    if unit.startswith("inch"):                                       # :261-262
        return INCH
    if (unit.startswith(MICRON_SYMBOL) or unit.startswith("u")        # :263-264
            or unit.startswith("micro")):
        return MICROMETER
    if unit == "nm" or unit.startswith("nano"):                       # :265-266
        return NANOMETER
    if unit == "m" or unit.startswith("meter"):                       # :267-268
        return METER
    if unit == "km" or unit.startswith("kilo"):                       # :269-270
        return KILOMETER
    if unit in ("ft", "foot", "feet"):                                # :271-272
        return FOOT
    if unit == "mi" or unit.startswith("mile"):                       # :273-274
        return MILE
    return OTHER_UNIT                                                 # :275-276


def get_units_per_cm(unit_index):
    """getUnitsPerCm, ImageProperties.java:279-292 — `UNITS_PER_CM` with a 0.0 default.

    `PIXEL` and `OTHER_UNIT` both fall to `default: return 0.0`, and so does any index the
    table does not carry. `get_new_scale` tests that zero twice, so *no conversion exists* is
    expressed as a number rather than as a branch — which is why the table above is two names
    short of the eleven rather than carrying them as zeros.
    """
    return UNITS_PER_CM.get(unit_index, 0.0)                          # :290


def get_new_scale(new_unit, old_scale, old_unit_index, old_units_per_cm):
    """getNewScale, ImageProperties.java:241-253 — pixels per unit, converted.

        if (oldUnitsPerCm==0.0) return 0.0;
        double newScale = 0.0;
        int newUnitIndex = getUnitIndex(newUnit);
        if (newUnitIndex!=oldUnitIndex) {
            double newUnitsPerCm = getUnitsPerCm(newUnitIndex);
            if (oldUnitsPerCm!=0.0 && newUnitsPerCm!=0.0)
                newScale = oldScale * (oldUnitsPerCm/newUnitsPerCm);
        }
        return newScale;

    **Zero is the answer three different ways and the caller cannot tell them apart.** The old
    unit has no conversion (`:243`); the new unit is the *same* unit, so nothing needs
    converting (`:246`); or the new unit has no conversion (`:248`). `textValueChanged` tests
    `newXScale!=0.0` once (`:340`) and leaves the three fields alone for all three — so
    retyping `µm` over `µm` and retyping `pixel` over `µm` do the same nothing.

    `oldUnitsPerCm!=0.0` at `:248` is the guard at `:243` asked a second time inside the
    branch, where it can never be false. Transcribed as written rather than folded away: a
    fold would make ij1's two guards one, and a later reader could not see that there are two.

    The two `old*` arguments are fields in ij1 (`:18-19`), set in `showDialog` from the
    calibration's own unit and re-set at `:351-352` every time a conversion succeeds. Passed
    in here so that the function is a function — `scale_dialog.scale_string`'s reason.
    """
    if old_units_per_cm == 0.0:                                       # :243
        return 0.0
    new_scale = 0.0                                                   # :244
    new_unit_index = get_unit_index(new_unit)                         # :245
    if new_unit_index != old_unit_index:                              # :246
        new_units_per_cm = get_units_per_cm(new_unit_index)           # :247
        if old_units_per_cm != 0.0 and new_units_per_cm != 0.0:       # :248
            new_scale = old_scale * (old_units_per_cm / new_units_per_cm)   # :249
    return new_scale                                                  # :252


def rescale_on_unit_change(new_unit, pixel_width, pixel_height, pixel_depth,
                           old_unit_index, old_units_per_cm):
    """`textValueChanged`'s unit arm, ImageProperties.java:331-355 — the three field texts.

        double oldXScale = newPixelWidth!=0?1.0/newPixelWidth:0;
        ... double newXScale = getNewScale(newUnit, oldXScale);
        if (newXScale!=0.0) {
            double w = 1.0/newXScale; ... int digits = w<1.0||h<1.0||d<1.0?7:4;
            pixelWidthField.setText(IJ.d2s(1/newXScale,digits)); ...
        }

    Returns `(width_text, height_text, depth_text, unit_index, units_per_cm)` when the
    conversion runs, and `None` when it does not — which is the only way to say *"the three
    fields keep the text they had"* without holding the fields. Nothing in this package's live
    path calls it: `show_dialog` refuses at `:76`, and no PyFiji dialog delivers a text event
    to anything. That is `thread_lister.running_threads`' position exactly.

    **The round trip through the reciprocal is ij1's, and it is lossy.** The scale is
    `1/pixelWidth`, converted, then inverted again at `:341-343`; `w = 1.0/newXScale` and
    `1/newXScale` at `:345` are the same expression written twice, so `w` is a local computed
    only to choose the digit count. A 3.0 µm width in mm is `1/((1/3)*10)` and prints as
    `0.3000000` at seven digits.

    **A zero pixel dimension is a scale of 0 and not a division by zero** (`:334-336`), and
    that zero then makes `getNewScale` return 0 for *all three* fields through `newXScale`
    alone — so one empty width field freezes the height and the depth too.

    `digits` is recomputed here from the **converted** sizes (`:344`) where `showDialog`'s
    comes from the original ones (`:56`): same rule, different inputs, so a 1000 µm width
    shown at four digits becomes 0.1 cm and is shown at seven.
    """
    old_x_scale = 1.0 / pixel_width if pixel_width != 0 else 0        # :334
    old_y_scale = 1.0 / pixel_height if pixel_height != 0 else 0      # :335
    old_z_scale = 1.0 / pixel_depth if pixel_depth != 0 else 0        # :336
    new_x_scale = get_new_scale(new_unit, old_x_scale,                # :337
                                old_unit_index, old_units_per_cm)
    new_y_scale = get_new_scale(new_unit, old_y_scale,                # :338
                                old_unit_index, old_units_per_cm)
    new_z_scale = get_new_scale(new_unit, old_z_scale,                # :339
                                old_unit_index, old_units_per_cm)
    if new_x_scale == 0.0:                                            # :340
        return None
    w = 1.0 / new_x_scale                                             # :341
    h = 1.0 / new_y_scale                                             # :342
    d = 1.0 / new_z_scale                                             # :343
    digits = 7 if (w < 1.0 or h < 1.0 or d < 1.0) else 4              # :344
    index = get_unit_index(new_unit)                                  # :351
    return (d2s(w, digits), d2s(h, digits), d2s(d, digits),           # :345-347
            index, get_units_per_cm(index))                           # :352


def duplicate_pixel_width(source, width_text, height_text, depth_text,
                          text_changed_count, cal_pixel_height, cal_pixel_depth,
                          duplicating=True):
    """`textValueChanged`'s *follow the width* rule, ImageProperties.java:302-330.

    Returns `(duplicating, width_text, height_text, depth_text)` — the flag as it stands after
    this event, and the three texts the dialog would then show. ij1 keeps the flag in a field
    (`:21`, seeded `true`) and writes the fields in place; both come back here for
    `rescale_on_unit_change`'s reason.

    **Typing in *Pixel_width* also types in the other two, until it doesn't.** Three things
    switch it off, in ij1's order, and they switch it off permanently:

    * editing *Pixel_height* to text that differs from the width's (`:310-311`);
    * editing *Voxel_depth* to text that differs from the width's (`:317-318`);
    * **the first event of any kind on an image whose height or depth is not 1.0**
      (`:320-321`) — so a calibrated 3D image never duplicates, and an uncalibrated one always
      does until the user disagrees with it.

    The third is the one a reader would not guess. `textChangedCount` counts *every* text
    event, including one on the *Channels* field, so the very first keystroke anywhere in this
    dialog decides the rule for the rest of it.

    **The comparison is on the field text and not on the number** (`:310`, `:317`), so a
    height typed as `1.0` against a width of `1` turns duplication off while the two values
    agree.

    `source` is which field the event came from, as one of `"width"`, `"height"`, `"depth"` or
    `None` — ij1 compares `e.getSource()` against three `TextField` references and falls
    through for everything else.
    """
    if source == "height" and height_text != width_text:              # :307-311
        duplicating = False
    if source == "depth" and depth_text != width_text:                # :313-318
        duplicating = False
    if text_changed_count == 1 and (cal_pixel_height != 1.0           # :320-321
                                    or cal_pixel_depth != 1.0):
        duplicating = False
    if (source == "width"                                             # :322
            and parse_double(width_text, UNPARSEABLE) != UNPARSEABLE
            and duplicating):
        return (duplicating, width_text, width_text, width_text)      # :323-326
    return (duplicating, width_text, height_text, depth_text)


# ----------------------------------------------------------------- what the dialog shows

def digits_for(cal):
    """`:56` — `cal.pixelWidth<1.0||cal.pixelHeight<1.0||cal.pixelDepth<1.0 ? 7 : 4`.

    **Any one dimension below 1 sets the width of all three fields**, which is how a 0.25 µm
    voxel depth makes an unremarkable 1.0 pixel width print as `1.0000000`. The threshold is
    strict, so exactly 1.0 is four digits.
    """
    return 7 if (cal.pixel_width < 1.0 or cal.pixel_height < 1.0      # :56
                 or cal.pixel_depth < 1.0) else 4


def unit_fields(cal):
    """`:57-59`, `:77-83` — what the three unit boxes show: `(xunit, yunit, zunit)`.

    The Y and Z boxes show `SAME` when they match X, which is the display token
    `apply_properties` compares the answers back against. So the dialog cannot tell *"the Y
    unit equals the X unit"* from *"the user left it alone"* — and does not need to: both mean
    leave it.

    Reads `getXUnit`/`getYUnit`/`getZUnit`, so a null `yunit` has already fallen back to the
    default unit before the comparison (`Calibration.java:149-156`). An image with no Y unit
    of its own therefore shows `-`, not a blank.
    """
    xunit = cal.get_x_unit()                                          # :57
    yunit = cal.get_y_unit()                                          # :58
    zunit = cal.get_z_unit()                                          # :59
    return (xunit,                                                    # :77
            SAME if yunit == xunit else yunit,                        # :80
            SAME if zunit == xunit else zunit)                        # :83


def interval_string(cal):
    """`:86` — `IJ.d2s(interval, (int)interval==interval?0:2) + " " + cal.getTimeUnit()`.

    Two decimals for a fractional interval and none for a whole one, so `0.0` shows as
    `"0 sec"` and `0.04` as `"0.04 sec"`. **The number and the unit share one text field**,
    which is why `apply_properties` has to split it back apart and why `validate_interval`
    exists at all.
    """
    interval = cal.frame_interval                                     # :85
    return d2s(interval, 0 if int(interval) == interval else 2) + " " + cal.get_time_unit()


def origin_string(cal, n_slices):
    """`:88-95` — `"x,y"`, or `"x,y,z"` when the image has more than one slice.

    Each coordinate is `IJ.d2s(v, 0)` when it is whole and `IJ.d2s(v, 2)` otherwise, tested
    per coordinate — so an origin of `(0, 1.5)` shows as `"0,1.50"`, with the two halves
    formatted differently. The Z term is appended with its comma already attached (`:93`),
    which is why a single-slice image shows two numbers rather than three with a trailing
    comma.

    **The test for the Z term is `imp.getNSlices()>1` and not the stack size** (`:91`), so a
    17-frame time series with one slice shows two coordinates and a 17-slice stack shows
    three.
    """
    xo = d2s(cal.x_origin, 0 if cal.x_origin == int(cal.x_origin) else 2)    # :88
    yo = d2s(cal.y_origin, 0 if cal.y_origin == int(cal.y_origin) else 2)    # :89
    zo = ""                                                           # :90
    if n_slices > 1:                                                  # :91
        zo = "," + d2s(cal.z_origin,                                  # :92-93
                       0 if cal.z_origin == int(cal.z_origin) else 2)
    return xo + "," + yo + zo                                         # :95


def composite_projection(imp):
    """`:60-64` — the `CompositeProjection` property, normalised to `Min`, `Max` or `Sum`.

    **A dead local.** Five statements compute it and nothing in the class reads it; see the
    module docstring. Transcribed because the normalisation is real string handling with two
    findings in it, and a reader finding it absent could not tell a reading from an oversight
    (`thread_lister.WINDOW_TITLE`'s rule).

    The two findings: the tests are `contains` and not `equals`, so a property of
    `"Max Intensity"` answers `Max`; and **the three tests chain on the local they have just
    overwritten**, so the second one reads `"Min"` rather than the property. A value holding
    both words — ij1 stores one, but nothing enforces it — therefore answers **`Min`**, and
    the `Max` arm can only fire on a value the `Min` arm did not. Reading the four statements
    as four independent tests gets that exactly backwards.

    Everything else, `null` and `""` included, is `Sum`.
    """
    project = imp.get_prop("CompositeProjection")                     # :60
    if project is None:                                               # :61
        project = ""
    if "Min" in project or "min" in project:                          # :62
        project = "Min"
    if "Max" in project or "max" in project:                          # :63
        project = "Max"
    if project not in ("Min", "Max"):                                 # :64
        project = "Sum"
    return project


def validate_interval(interval):
    """validateInterval, ImageProperties.java:225-239 — a space between number and unit.

        if (interval.indexOf(" ")!=-1) return interval;
        int firstLetter = -1;
        for (...) if (Character.isLetter(c)) { firstLetter = i; break; }
        if (firstLetter>0 && firstLetter<interval.length()-1)
            interval = interval.substring(0,firstLetter)+" "+interval.substring(firstLetter, ...);

    So `"0.04sec"` becomes `"0.04 sec"` and `"0.04 sec"` is returned untouched.

    **The two bounds on `firstLetter` are what the method is for, and both are exclusions.**
    `firstLetter>0` refuses a string that is *all* unit — `"sec"` stays `"sec"`, and the split
    that follows then reads `sec` as the number and leaves no unit. `firstLetter<length-1`
    refuses a trailing single letter: `"0.04s"` stays `"0.04s"` and splits to one token. So
    the repair runs only for a number followed by two or more letters, and the two strings it
    declines are the two a user is most likely to get wrong.

    `Character.isLetter` is `str.isalpha` on a single character, and **both count the micro
    sign as a letter** — U+00B5 is category `Ll` to Java and to Python alike. So `"0.04µsec"`
    finds its first letter at the `µ` and is repaired to `"0.04 µsec"`, which is the one input
    where reaching for the obvious ASCII reading would have given the wrong answer in both
    languages at once.
    """
    if " " in interval:                                               # :226-227
        return interval
    first_letter = -1                                                 # :228
    for i, c in enumerate(interval):                                  # :229-235
        if c.isalpha():
            first_letter = i
            break
    if 0 < first_letter < len(interval) - 1:                          # :236
        interval = interval[:first_letter] + " " + interval[first_letter:]   # :237
    return interval                                                   # :238


# ---------------------------------------------------------------- what the OK button does

def apply_properties(imp, cal, cal_orig, answers, *, global1=False, legacy_macro=False):
    """`:119-203` — every statement after `gd.showDialog()` returns, less the recorder block.

    `answers` is the dialog's readers in field order:

        (channels, slices, frames, [unit,] pixel_width, xunit, pixel_height, yunit,
         pixel_depth, zunit, frame_interval, origin, invert_y, global2)

    with `unit` present only under `legacy_macro` — ij1's own order, and the whole reason the
    tuple is positional: `getNextNumber` and `getNextString` walk two independent cursors, and
    a named mapping would hide a field-order change rather than break on it.

    **`cal` is the image's live calibration and this function mutates it**, which is ij1's
    shape and not a convenience. `imp.getCalibration()` returns the object itself (there being
    no global calibration to copy from), so every write below lands on the image before `:195`
    decides whether to call `setCalibration` at all. The `equals` test therefore decides only
    whether the object is *replaced by a copy of itself* — and the origins, the frame
    interval, the time unit and the Y and Z units, **six fields `Calibration.equals` does not
    compare**, take effect either way. `cal_orig` is `:47`'s copy and has to be taken by the
    caller, before the first write.

    Returns `(x_unit_changed, y_unit_changed, z_unit_changed)`, which is the recorder block's
    whole input (`:205-221`); returned rather than dropped because the block is unreachable
    here and the values are not.
    """
    reader = iter(answers)
    channels = int(next(reader))                                      # :119
    if channels < 1:                                                  # :120
        channels = 1
    slices = int(next(reader))                                        # :121
    if slices < 1:                                                    # :122
        slices = 1
    frames = int(next(reader))                                        # :123
    if frames < 1:                                                    # :124
        frames = 1
    # `imp.getImageStackSize()` (`:50`). PyFiji has no `oneSliceStack` flag, so `stack_size`
    # is already the answer `getImageStackSize` gives and that `getStackSize` can differ from
    # — see `image_plus.stack_size`.
    stack_size = imp.stack_size()
    if channels * slices * frames == stack_size:                      # :125
        imp.set_dimensions(channels, slices, frames)                  # :126
    else:                                                             # :127
        IJ.error("Properties",                                        # :128-129
                 f"The product of channels ({channels}), slices ({slices})\n"
                 f" and frames ({frames}) must equal the stack size ({stack_size}).")

    unit = ""                                                         # :130
    if legacy_macro:                                                  # :131
        unit = next(reader)                                           # :132
    pixel_width = next(reader)                                        # :133
    xunit2 = next(reader)                                             # :134
    pixel_height = next(reader)                                       # :135
    yunit2 = next(reader)                                             # :136
    pixel_depth = next(reader)                                        # :137
    zunit2 = next(reader)                                             # :138
    xunit, yunit, zunit = cal.get_x_unit(), cal.get_y_unit(), cal.get_z_unit()   # :57-59
    x_unit_changed = y_unit_changed = z_unit_changed = False          # :140

    if legacy_macro:                                                  # :141
        # **The legacy arm clears Y and Z whenever the single unit moved** (`:142-145`), which
        # the field arm never does: a macro written before the three-unit dialog existed says
        # `unit=mm` and means all three.
        if unit != cal.get_unit():                                    # :142
            cal.set_y_unit(None)                                      # :143
            cal.set_z_unit(None)                                      # :144
        cal.set_unit(unit)                                            # :146
    else:                                                             # :147
        x_unit_changed = xunit2 != xunit                              # :148
        if x_unit_changed:                                            # :149
            cal.set_x_unit(xunit2)                                    # :150
        y_unit_changed = yunit2 != yunit and yunit2 != SAME           # :151
        if y_unit_changed:                                            # :152
            cal.set_y_unit(yunit2)                                    # :153
        z_unit_changed = zunit2 != zunit and zunit2 != SAME           # :154
        if z_unit_changed:                                            # :155
            cal.set_z_unit(zunit2)                                    # :156
        unit = xunit2                                                 # :157

    # **Three ways to reset a calibration and one of them is a number** (`:159`): an empty
    # unit, the word `none` in any case, or a pixel *width* of zero. The third is why a user
    # who clears the width field loses the height and depth too — the reset writes all three.
    if unit == "" or unit.lower() == "none" or pixel_width == 0.0:    # :159
        cal.set_unit(None)                                            # :161
        cal.pixel_width = 1.0                                         # :162
        cal.pixel_height = 1.0                                        # :163
        cal.pixel_depth = 1.0                                         # :164
    else:                                                             # :165
        cal.pixel_width = pixel_width                                 # :166
        cal.pixel_height = pixel_height                               # :167
        cal.pixel_depth = pixel_depth                                 # :168

    frame_interval = validate_interval(next(reader))                  # :172
    int_and_unit = split(frame_interval, " -")                        # :173
    interval = parse_double(int_and_unit[0]) if int_and_unit else math.nan   # :174
    cal.frame_interval = 0.0 if math.isnan(interval) else interval    # :175
    time_unit = int_and_unit[1] if len(int_and_unit) >= 2 else "sec"  # :176
    # **`fps` is set and never cleared** (`:177-178`): an interval outside [1/30, 2] leaves
    # whatever `fps` the calibration already had, so a 0.5 s interval writes 2 fps and a later
    # OK with a 10 s interval leaves that 2 in place. ij1's, and visible in `Show Info...`,
    # which prints the frame *rate* in preference to the interval whenever `fps` is non-zero
    # (`ImageInfo.java:263-269`).
    if time_unit == "sec" and 1.0 / 30.0 <= cal.frame_interval <= 2.0:      # :177
        cal.fps = 1.0 / cal.frame_interval                            # :178
    if time_unit == "usec":                                           # :179
        time_unit = MICRON_SYMBOL + "sec"                             # :180
    cal.set_time_unit(time_unit)                                      # :181

    origin = split(next(reader), " ,")                                # :184
    x = parse_double(origin[0]) if len(origin) >= 1 else math.nan     # :186
    y = parse_double(origin[1]) if len(origin) >= 2 else math.nan     # :187
    z = parse_double(origin[2]) if len(origin) >= 3 else math.nan     # :188
    cal.x_origin = 0.0 if math.isnan(x) else x                        # :189
    # **A missing Y origin copies the X one and a missing Z origin does not** (`:190-191`), so
    # an origin field holding one number sets two coordinates.
    cal.y_origin = cal.x_origin if math.isnan(y) else y               # :190
    cal.z_origin = 0.0 if math.isnan(z) else z                        # :191

    cal.set_invert_y(next(reader))                                    # :193
    global2 = next(reader)                                            # :194
    if not cal.equals(cal_orig):                                      # :195
        imp.set_calibration(cal)                                      # :196
    image_plus.set_global_calibration(cal if global2 else None)       # :197
    if global2 or global2 != global1:                                 # :198
        ids = WindowManager.get_id_list()                             # :199
        if ids is None:
            imp.repaint_window()
        else:
            seen = False
            for image_id in ids:
                imp2 = WindowManager.get_image(image_id)
                if imp2 is not None:
                    imp2.repaint_window()
                    if imp2 is imp:
                        seen = True
            if not seen:
                imp.repaint_window()
    else:                                                             # :200
        imp.repaint_window()                                          # :201
    if global2 and global2 != global1:                                # :202
        file_opener.set_show_conflict_message(True)                   # :203
    return (x_unit_changed, y_unit_changed, z_unit_changed)


# --------------------------------------------------------------------------- the class

class ImageProperties:
    """ImageProperties, ImageProperties.java:13-358 — a `PlugInFilter` and a `TextListener`.

    **`DOES_ALL+NO_CHANGES`**, so the runner sends every image type and takes no snapshot: the
    class writes a calibration and never a pixel. `plugin_filter.NO_CHANGES` is 128 and not
    `0x20`, which #89 measured after writing the wrong value.
    """

    def __init__(self):
        self.imp = None
        #: What `show_dialog` had computed by the time it built its dialog —
        #: `scale_dialog.ScaleDialog`'s `pending`, and it outlived the refusal it was written
        #: for ([#525](https://github.com/aseeber/PyFiji/issues/525)): the seeds are still the
        #: half of this dialog a test can grade without laying anything out, and
        #: `tests/test_image_rows.py` reads them off here.
        self.pending = None
        #: `:24`'s three `TextField` references and `:22-23`'s four saved values — all seven
        #: read by `textValueChanged` alone, which has no event to arrive on here. Set by
        #: `show_dialog` because a reader of that method has to be able to find them; `None`
        #: until it runs, which is ij1's own initial state for all seven.
        self.pixel_width_field = None                                 # :24
        self.pixel_height_field = None                                # :24
        self.pixel_depth_field = None                                 # :24
        self.nfields = None                                           # :25
        self.sfields = None                                           # :25
        self.old_unit_index = 0                                       # :18
        self.old_units_per_cm = 0.0                                   # :19
        self.duplicate_pixel_width = True                             # :21
        self.text_changed_count = 0                                   # :20
        self.cal_unit = None                                          # :22
        self.cal_pixel_width = None                                   # :23
        self.cal_pixel_height = None                                  # :23
        self.cal_pixel_depth = None                                   # :23

    def setup(self, arg, imp):
        """setup, ImageProperties.java:27-30 — stash the image, take both flags.

        The argument is ignored in ij1 too: `Menus.java:174` registers the bare class name, so
        `Executer` sends `""` and no arm reads it.
        """
        self.imp = imp                                                # :28
        return DOES_ALL + NO_CHANGES                                  # :29

    def run(self, plane=None, *, roi=None, mask=None, snapshot=None):
        """run(ImageProcessor), ImageProperties.java:32-34 — `showDialog(imp)` and nothing else.

        The processor is never touched, which is what `NO_CHANGES` above declares, so all
        four parameters are read by nothing and the method returns `None`.

        **The signature is `PlugInFilterRunner`'s and it used to be `run(self, ip=None)`**,
        which [#507](https://github.com/aseeber/PyFiji/issues/507) measured as
        `ImageProperties.run() got an unexpected keyword argument 'roi'` by *registering* the
        class a probe had to register itself — this module declared `MENU_GAPS` only, so no
        click ever reached the runner and nothing in the suite could see it. #518 found the
        identical defect on `ij.plugin.filter.Analyzer` the expensive way, by landing a row
        whose every click became an `IJ.logs` entry inside `Executer.run`'s `catch
        (Throwable)`. Fixed here **with** the landing rather than after it, which is why
        `tests/test_image_rows.py` drives `executer.run` and not `plugin.run`: a test that
        constructs the plugin and calls `run` is not a test that the row runs.
        """
        self.show_dialog(self.imp)                                    # :33

    def show_dialog(self, imp):
        """showDialog, ImageProperties.java:36-223 — **whole since #525**, less the recorder.

        ~~*"Built to `:75` and refused at `:76`. The raise comes out of
        `generic_dialog.GenericDialog.add_to_same_row` ... `MENU_GAPS` carries that method's
        own sentence, so the row and the widget cannot drift apart."*~~ —
        [#525](https://github.com/aseeber/PyFiji/issues/525) built `addToSameRow`, and this
        method is what it cost: nineteen dialog calls, of which the seventh was the wall and
        the other eighteen were calls `ij1/generic_dialog.py` already had.

        **This dialog is the one that made `arrange_grid` count its columns.** Three of its
        rows are *label, field, label, field* — `Pixel_width:` with its unit box beside it,
        and the same for height and depth — so it needs **four** columns where every dialog
        measured before it needed two, and `addToSameRowCalled` gives its button row
        `REMAINDER` rather than `2` for the first time anywhere.

        The seeds stay their own functions and `pending` stays filled, because they are still
        the half of this dialog a test can grade without laying anything out — `digits_for`,
        `unit_fields`, `interval_string` and `origin_string`.

        **The macro rewrite at `:39-45` happens before anything else, and it rewrites the
        caller's options rather than a local.** `Macro.setOptions` replaces the thread's entry,
        so `depth=` becomes `slices=` and `interval=` becomes `frame=` for every reader that
        follows — including readers in other classes, if this one throws before the dialog is
        disposed, which is what `:42` actually does. Transcribed because it is observable: a
        macro saying `depth=17` reaches `Slices (z):`, and one saying `slices=17` reaches it
        too.

        `global1` at `:54` reads `image_plus.get_global_calibration() is not None`.
        """
        from pyfiji.ij1 import macro

        options = macro.get_options()                                 # :37
        legacy_macro = False                                          # :38
        if options is not None:                                       # :39
            options2 = options.replace(" depth=", " slices=")         # :40
            options2 = options2.replace(" interval=", " frame=")      # :41
            macro.set_options(options2)                               # :42
            if "unit=" in options:                                    # :43
                legacy_macro = True                                   # :44
        cal = imp.calibration                                         # :46
        cal_orig = cal.copy()                                         # :47
        old_unit_index = get_unit_index(cal.get_unit())               # :48
        old_units_per_cm = get_units_per_cm(old_unit_index)           # :49
        self.old_unit_index = old_unit_index
        self.old_units_per_cm = old_units_per_cm
        self.duplicate_pixel_width = True
        self.text_changed_count = 0
        stack_size = imp.stack_size()                                 # :50
        channels = imp.n_channels                                     # :51
        slices = imp.n_slices                                         # :52
        frames = imp.n_frames                                         # :53
        global1 = image_plus.get_global_calibration() is not None     # :54
        digits = digits_for(cal)                                      # :56
        xunit, yunit_text, zunit_text = unit_fields(cal)              # :57-59, :80, :83
        project = composite_projection(imp)                           # :60-64, dead in ij1
        # The refusal has to happen with the state ij1 would have, and every term of it is
        # here: the four the dialog below would have shown, the two `getNewScale` reads from
        # fields, the copy `:195` would compare against, and the two dead locals.
        self.pending = (stack_size, channels, slices, frames, digits, xunit,
                        interval_string(cal), origin_string(cal, imp.n_slices),
                        old_unit_index, old_units_per_cm, cal_orig,
                        global1, legacy_macro, project)

        gd = GenericDialog(imp.title)                                 # :65
        gd.add_numeric_field("Channels (c):", channels, 0)            # :66
        gd.add_numeric_field("Slices (z):", slices, 0)                # :67
        gd.add_numeric_field("Frames (t):", frames, 0)                # :68
        gd.set_insets(0, 5, 0)                                        # :69
        gd.add_message(f"Note: c*z*t must equal {stack_size}",        # :70
                       None, generic_dialog.DARK_GRAY)
        gd.set_insets(15, 0, 0)                                       # :71
        if legacy_macro:                                              # :72
            gd.add_string_field("Unit of length:", cal.get_unit())    # :73
        field_width = 9                                               # :74
        gd.add_numeric_field("Pixel_width:", cal.pixel_width,         # :75
                             digits, field_width, None)
        gd.add_to_same_row()                                          # :76
        gd.add_string_field("_", xunit, 5)                            # :77
        gd.add_numeric_field("Pixel_height:", cal.pixel_height,       # :78
                             digits, field_width, None)
        gd.add_to_same_row()                                          # :79
        gd.add_string_field("_", yunit_text, 5)                      # :80
        gd.add_numeric_field("Voxel_depth:", cal.pixel_depth,         # :81
                             digits, field_width, None)
        gd.add_to_same_row()                                          # :82
        gd.add_string_field("_", zunit_text, 5)                      # :83
        gd.set_insets(10, 0, 5)                                       # :84
        gd.add_string_field("Frame interval:", interval_string(cal))  # :85-87
        gd.add_string_field("Origin (pixels):",                       # :88-95
                            origin_string(cal, imp.n_slices))
        gd.set_insets(5, 20, 0)                                       # :96
        gd.add_checkbox("Invert Y coordinates", cal.get_invert_y())   # :97
        gd.add_checkbox("Global", global1)                            # :98
        # `:99-111` hang a `TextListener` on all six numeric fields and all four string ones
        # and keep three of the numeric ones in `pixelWidthField`/`pixelHeightField`/
        # `pixelDepthField`. The listener is `textValueChanged`, which the class docstring
        # names as unreachable here — `generic_dialog.notify_listeners` has no caller in
        # `ui/` — so the three references are the whole of what a transcription can keep,
        # and they are kept because a reader of that method has to be able to find them.
        nfields = gd.get_numeric_fields()                             # :99
        self.nfields = nfields
        if nfields is not None:                                       # :100
            self.pixel_width_field = nfields[3]                       # :101
            self.pixel_height_field = nfields[4]                      # :102
            self.pixel_depth_field = nfields[5]                       # :103
            for tf in nfields:                                        # :104-105
                tf.add_text_listener(self)
        sfields = gd.get_string_fields()                              # :107
        self.sfields = sfields
        if sfields is not None:                                       # :108
            for tf in sfields:                                        # :109-110
                tf.add_text_listener(self)
        # `:112-115` — the four values `textValueChanged` compares against to decide whether
        # the user has moved a field. Stored for the same reason.
        self.cal_unit = cal.get_unit()                                # :112
        self.cal_pixel_width = cal.pixel_width                        # :113
        self.cal_pixel_height = cal.pixel_height                      # :114
        self.cal_pixel_depth = cal.pixel_depth                        # :115
        gd.show_dialog()                                              # :116
        if gd.was_canceled:                                           # :117
            return                                                    # :118
        # **The thirteen reads in ij1's own order** — fourteen under `legacy_macro`, which is
        # the one arm that adds a widget — and the order is `apply_properties`' contract and
        # the reason its `answers` is positional rather than named. `getNextNumber` and
        # `getNextString` walk two independent cursors, so the interleaving here is a fact
        # about the *dialog's* field order and not about the sequence of calls: moving one
        # `addStringField` above another silently swaps two answers, and a named mapping
        # would hide that rather than break on it.
        #
        from pyfiji.ij1 import recorder

        interval = cal.frame_interval                                 # :85
        answers = [gd.get_next_number(), gd.get_next_number(),        # :119, :121
                   gd.get_next_number()]                              # :123
        if legacy_macro:                                              # :131
            answers.append(gd.get_next_string())                      # :132
        pw_idx = len(answers)
        answers += [gd.get_next_number(), gd.get_next_string(),       # :133-134
                    gd.get_next_number(), gd.get_next_string(),       # :135-136
                    gd.get_next_number(), gd.get_next_string()]       # :137-138
        gd.set_smart_recording(interval == 0)                         # :171
        answers.append(gd.get_next_string())                          # :172
        gd.set_smart_recording(
            cal.x_origin == 0 and cal.y_origin == 0 and cal.z_origin == 0)   # :183
        answers.append(gd.get_next_string())                          # :184
        gd.set_smart_recording(False)                                 # :185
        answers += [gd.get_next_boolean(),                            # :193
                    gd.get_next_boolean()]                            # :194
        x_unit_changed, y_unit_changed, z_unit_changed = apply_properties(
            imp, cal, cal_orig, answers,
            global1=global1, legacy_macro=legacy_macro)               # :119-203
        if IJ.recording():                                            # :205
            xunit2 = answers[pw_idx + 1]
            yunit2 = answers[pw_idx + 3]
            zunit2 = answers[pw_idx + 5]
            if recorder.script_mode():                                # :206
                if x_unit_changed:                                    # :207-208
                    recorder.record_call(
                        f'imp.getCalibration().setXUnit("{xunit2}");', True)
                if y_unit_changed:                                    # :209-210
                    recorder.record_call(
                        f'imp.getCalibration().setYUnit("{yunit2}");', True)
                if z_unit_changed:                                    # :211-212
                    recorder.record_call(
                        f'imp.getCalibration().setZUnit("{zunit2}");', True)
            else:                                                     # :213
                if x_unit_changed:                                    # :214-215
                    recorder.record("Stack.setXUnit", xunit2)
                if y_unit_changed:                                    # :216-217
                    recorder.record("Stack.setYUnit", yunit2)
                if z_unit_changed:                                    # :218-219
                    recorder.record("Stack.setZUnit", zunit2)

    def text_value_changed(self, event):
        """textValueChanged, ImageProperties.java:294-356 — live field duplication and unit rescaling."""
        self.text_changed_count += 1                                  # :295
        source = generic_dialog.event_source(event)                   # :296
        # `:298-300` parse three fields into unused locals in ij1.
        new_pixel_width = self.cal_pixel_width                        # :302
        new_width_text = self.pixel_width_field.text                  # :303
        if source is self.pixel_width_field:                          # :304
            new_pixel_width = parse_double(new_width_text, UNPARSEABLE)   # :305
        new_pixel_height = self.cal_pixel_height                      # :306
        if source is self.pixel_height_field:                         # :307
            new_height_text = self.pixel_height_field.text            # :308
            new_pixel_height = parse_double(new_height_text, UNPARSEABLE)  # :309
            if new_height_text != new_width_text:                     # :310
                self.duplicate_pixel_width = False                    # :311
        new_pixel_depth = self.cal_pixel_depth                        # :313
        if source is self.pixel_depth_field:                          # :314
            new_depth_text = self.pixel_depth_field.text              # :315
            new_pixel_depth = parse_double(new_depth_text, UNPARSEABLE)    # :316
            if new_depth_text != new_width_text:                      # :317
                self.duplicate_pixel_width = False                    # :318
        if self.text_changed_count == 1 and (                         # :320
                self.cal_pixel_height != 1.0 or self.cal_pixel_depth != 1.0):
            self.duplicate_pixel_width = False                        # :321
        if (source is self.pixel_width_field                          # :322
                and new_pixel_width != UNPARSEABLE
                and self.duplicate_pixel_width):
            self.pixel_height_field.text = new_width_text             # :323
            self.pixel_depth_field.text = new_width_text              # :324
            new_pixel_height = new_pixel_width                        # AWT setText TextEvent
            new_pixel_depth = new_pixel_width                         # AWT setText TextEvent
        self.cal_pixel_width = new_pixel_width                        # :328
        self.cal_pixel_height = new_pixel_height                      # :329
        self.cal_pixel_depth = new_pixel_depth                        # :330
        unit_field = self.sfields[0]                                  # :331
        new_unit = unit_field.text                                    # :332
        if new_unit != self.cal_unit:                                 # :333
            old_x_scale = 1.0 / new_pixel_width if new_pixel_width != 0 else 0  # :334
            old_y_scale = 1.0 / new_pixel_height if new_pixel_height != 0 else 0  # :335
            old_z_scale = 1.0 / new_pixel_depth if new_pixel_depth != 0 else 0  # :336
            new_x_scale = get_new_scale(new_unit, old_x_scale,        # :337
                                        self.old_unit_index, self.old_units_per_cm)
            new_y_scale = get_new_scale(new_unit, old_y_scale,        # :338
                                        self.old_unit_index, self.old_units_per_cm)
            new_z_scale = get_new_scale(new_unit, old_z_scale,        # :339
                                        self.old_unit_index, self.old_units_per_cm)
            if new_x_scale != 0.0:                                    # :340
                w = 1.0 / new_x_scale                                 # :341
                h = 1.0 / new_y_scale                                 # :342
                d = 1.0 / new_z_scale                                 # :343
                digits = 7 if (w < 1.0 or h < 1.0 or d < 1.0) else 4  # :344
                self.pixel_width_field.text = d2s(w, digits)          # :345
                self.pixel_height_field.text = d2s(h, digits)         # :346
                self.pixel_depth_field.text = d2s(d, digits)          # :347
                self.cal_pixel_width = w                              # :348
                self.cal_pixel_height = h                             # :349
                self.cal_pixel_depth = d                              # :350
                self.old_unit_index = get_unit_index(new_unit)        # :351
                self.old_units_per_cm = get_units_per_cm(self.old_unit_index)  # :352
            self.cal_unit = new_unit                                  # :354


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers, and it **runs** as of
#: [#525](https://github.com/aseeber/PyFiji/issues/525).
#:
#: ~~*"a `MENU_GAPS` entry rather than a `MENU_ROWS` one: `MENU_ROWS` is the table of labels a
#: click runs, and this one stops on the seventh call of its dialog. The value is
#: `generic_dialog`'s own constant rather than a second spelling of it."*~~ — the borrowing
#: is what made the swap one line: `roi_enlarger` was the other row on that constant and the
#: two moved together, in the same commit, because neither had a sentence of its own to
#: reconcile.
#:
#: **No `BUILT_LABELS`** — `executer.is_built`'s `built is None` fallthrough, for a module
#: that registers one label.
MENU_ROWS = {
    "Properties...": "",                              # Menus.java:174
}

MENU_COMMAND = ImageProperties
