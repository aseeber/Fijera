"""TRANSCRIPTION — ij/plugin/RoiEnlarger.java, `Edit ▸ Selection ▸ Enlarge...`.

277 lines, one row, and **the row runs** as of
[#525](https://github.com/aseeber/PyFiji/issues/525) — it refused three statements into its
dialog from [#314](https://github.com/aseeber/PyFiji/issues/314) until then, while the
arithmetic its measured cell grades was built and driven from `tests/test_roi_enlarger.py`.
Findings in `docs/wayfinder/selection-rows.md`.

    Edit ▸ Selection ▸ Enlarge...    ij.plugin.RoiEnlarger    IJ_Props.txt:87 selection18

THE CELL IS A RECTANGLE GROWING BY FIFTEEN, AND NOTHING ELSE IS
===============================================================
`docs/wayfinder/command-effects.tsv:118`, identical on both specimens:

    prefs=96:8c932e80>98:cc51960d(+.enlarger.distance=15.0,+.enlarger.pixels=false)
    img.roi=0:32,32,16,16>0:17,17,46,46

Type 0 in and type 0 out — `enlargeRectOrOval` (`:173-188`) is the whole of what ran, and
it is eight lines of integer arithmetic on a `java.awt.Rectangle`: `x -= 15`, `y -= 15`,
`width += 30`, `height += 30`. 32-15 is 17 and 16+30 is 46. **Every other route through
this class builds a `ByteProcessor` and runs a distance map over it**, and the reference
never went near one, because the selection ADR 0014's precondition sets is a rectangle.

So the class's 277 lines are four public entry points over two arithmetics, and the split
is not where the method names put it. `enlarge` and `enlarge255` differ only in *which*
distance map they use — `EDM.makeFloatEDM` for the first, `EDM.toEDM` for the second — and
both dispatch a rectangle or an oval to the same eight lines before they reach it. The
`255` in the name is a range, not a route: `run:35` picks `enlarge255` for any distance
under 256 because `toEDM` writes a byte.

WHY THE ROW USED TO REFUSE, AND WHAT PAYING IT COST
===================================================
`showDialog:69` is `gd.addToSameRow()` — the units label goes *beside* the *Enlarge by*
field rather than under it — and `ij1/generic_dialog.py` named `addToSameRow` as an absence
from #37 to #525. The argument that kept it there was this: *"PyFiji's `arrange_grid` is
measured against real AWT dialogs and no dialog this repository has measured puts two
components on one row, so a transcription of the flags would be a layout with nothing
behind it that still draws."*

**That was right about the picture and wrong about the price.** The flags decide `gridx`,
`gridy`, whether the row's insets are recomputed, and whether the button row spans
(`GenericDialog.java:1551`), and all four are arithmetic *inside `GenericDialog`* — ten
statements of `GridBagConstraints`, not a peer. What `arrange_grid` was actually missing
was one constant: it counted two columns because that is all any dialog had ever needed,
and this one needs three. `generic_dialog.column_count` is that derivation, and the
measured dialogs it was written against all still come out at two.

**What stays unmeasured is the picture, and it is said rather than assumed.** No committed
reference has a drawn *Enlarge Selection*, so the three-column geometry below is ij1's
rules applied to peers this project has measured and is not itself graded against a
screenshot. The cell that *is* graded is the one at the top of this docstring, and it is
the whole of what the row does.

WHAT THE CELL'S TWO PREFERENCE KEYS ARE, AND WHICH WRITE THEY RECORD
====================================================================
`prefs.ENLARGER_DISTANCE` and `prefs.ENLARGER_PIXELS` (`.enlarger.distance`,
`.enlarger.pixels`) — 96 keys in the team's file before the click and 98 after, so neither
existed and both defaults are the values in force. They are read by **instance** field
initialisers (`:16-17`), which is the one timing in that registry that is neither
class-load nor a call site in the ordinary sense: a `RoiEnlarger` is constructed per click,
so an edit to `IJ_Prefs.txt` reaches this row on the next click rather than on the next
JVM.

`run:33-34` writes them **before** `:39` assigns the value it just used, and the order
matters: `showDialog:92` has already overwritten `defaultDistance` with the dialog's
answer, so what `Prefs.set` stores is the dialog's number and not the constructor's. Two
writes of one field either side of the save.

THE THREE ARMS ARE NOW TRANSCRIBED
====================================
`enlarge` (`:136-171`), `_shrink` (`:190-210`), `enlarge255` (`:212-250`), and
`_shrink255` (`:252-275`) now run for non-rectangular, non-oval ROIs via `image_processor.invert`,
`image_processor.fill`, `EDM`, and `threshold_to_selection`.

NOT TRANSCRIBED, each named where it is: `dialogItemChanged`'s live half (`:102-116`) —
`NO_EVENT_SOURCE` below, because the branch is guarded on `e.getSource()` and PyFiji
delivers no event with a source; its *arithmetic* is `rescaled_field`, lifted out and
tested on its own, so what is missing is the delivery and not the conversion;
`Recorder.recordCall` (`:42`), which is ij1's macro recorder and PyFiji has none; and
`roi.getStroke()`/`setStroke` (`:168-169`, `:247-248`), which are `java.awt.BasicStroke`
where PyFiji's `Roi` carries a width.

`updateWarning` (`:120-125`) is **transcribed** and is reachable only on a calibrated image
whose x and y scales differ. Such an image also reaches `:80`'s `addMessage(" \\n ")`, whose
newline makes it an `ij.gui.MultiLineLabel` — so the dialog stores its text and then cannot
be laid out, which is `generic_dialog.layout`'s existing refusal and not a second one here.
"""
from __future__ import annotations

import math

import numpy as np

from pyfiji.ij1 import (
    edm as edm_module,
    generic_dialog,
    image_processor,
    macro,
    prefs,
    roi as roi_module,
    threshold_to_selection,
)
from pyfiji.ij1.ij import IJ, d2s
from pyfiji.ij1.image_plus import GRAY8, GRAY32, java_round_to_int
from pyfiji.ij1.image_processor import Plane
from pyfiji.ij1.roi import OVAL, RECTANGLE
from pyfiji.ij1.shortfall import NotTranscribed

#: `DISTANCE_KEY` and `USE_PIXELS_KEY` (`:14-15`) — ij1 spells them undotted and
#: `Prefs.get`/`Prefs.set` add the `"."` (`Prefs.java:41`, `:232`), which is why the
#: measured cell's lines are `.enlarger.distance` and `.enlarger.pixels`. The `Key` objects
#: carry the citations; these names exist so the two spellings sit next to each other once.
DISTANCE_KEY = "enlarger.distance"
USE_PIXELS_KEY = "enlarger.pixels"


#: `java.awt.Color.RED` — (255,0,0), the colour of the two-line warning at `:80`. Spelled
#: here rather than taken from `generic_dialog.DARK_GRAY`'s neighbourhood because that
#: module names the one colour *it* has a caller for, and this is the only row in the tree
#: that asks for red.
RED = (255, 0, 0)

#: What `dialog_item_changed`'s live branch refuses with. **Not a `MENU_GAPS` entry**:
#: `Enlarge...` runs, and declaring a mechanism here would put a name in
#: `command_survey.MECHANISM_NAMES`' queue with no row behind it —
#: `specify_roi.NO_EVENT_SOURCE`'s rule, and the sentence is deliberately its sibling
#: rather than a second spelling of the same fact: the two refuse the same absence at two
#: different widgets, and `mechanism_named` never sees either.
NO_EVENT_SOURCE = (
    "a dialog event with a source. RoiEnlarger.dialogItemChanged:102-116 is one branch "
    "guarded on e.getSource()==usePixelsCbx, and it rewrites the Enlarge by field between "
    "pixels and calibrated units when the box is ticked. ij.gui.GenericDialog delivers that "
    "event from AWT's own itemStateChanged (GenericDialog.java:1808-1827); "
    "generic_dialog.notify_listeners is transcribed and has no caller in ui/, so no PyFiji "
    "dialog produces an event at all and the only listener call there is is "
    "finalize_recording's, with None. rescaled_field below is the arithmetic the branch "
    "would run, tested on its own")


def rescaled_field(pixel_width: float, number: float, use_pixels: bool):
    """`dialogItemChanged:103-112`'s arithmetic, without the event — `(text, decimals)`.

    Lifted out of the branch `NO_EVENT_SOURCE` refuses, for the reason
    `image_properties.duplicate_pixel_width` is lifted out of `textValueChanged`: the
    conversion is a fact about the dialog and the delivery is a fact about the toolkit, and
    only the second is missing. **The two directions are not inverses of each other in what
    they print**: going to pixels divides and always shows `0` decimals, going to units
    multiplies and asks `get_decimal_places` — so ticking the box and unticking it leaves
    the field reading `15` where it started at `15.000`, on a pixel width of 0.001.

    `IJ.d2s(n, 0)` is what makes the first direction whole, and it rounds rather than
    truncating, so a distance of 15 units at a pixel width of 0.4 comes back as `38` and
    not `37`.
    """
    decimal_places = 0                                            # :104
    if use_pixels:                                                # :105
        number /= pixel_width                                     # :106
    else:                                                         # :107
        number *= pixel_width                                     # :108
        decimal_places = get_decimal_places(pixel_width, number)   # :109
    return d2s(number, decimal_places), decimal_places             # :112


def get_decimal_places(pixel_width: float, number: float) -> int:
    """getDecimalPlaces, RoiEnlarger.java:128-134 — how many decimals the field shows.

        if (number == (int)number || pixelWidth == 1) return 0;
        int decimalPlaces = (int)(-Math.log10(pixelWidth)+1.9);
        if (decimalPlaces < 0) decimalPlaces = 0;
        if (decimalPlaces >9) decimalPlaces = 9;

    **`(int)` on a negative is a truncation toward zero, not a floor**, which is why the
    clamp at `-1` exists at all: a `pixelWidth` of 100 gives `-2+1.9 = -0.1`, and Java's
    cast makes that `0` where a floor would make it `-1`. The clamp below it is therefore
    dead for that input and live for `pixelWidth` above 794, where `-log10(w)+1.9` drops
    below `-1`. Transcribed as the cast rather than as the clamp, because the two disagree
    on exactly one decade and the clamp is what a reader would keep.

    `pixelWidth == 1` short-circuits before the log, so an uncalibrated image never divides
    by a zero logarithm — and the `number == (int)number` test in front of it is what makes
    the reference's own cell `15` and not `15.0`: `IJ.d2s(15.0, 0)` is `"15"`.
    """
    if number == int(number) or pixel_width == 1:                 # :129
        return 0
    decimal_places = int(-math.log10(pixel_width) + 1.9)          # :130, and `(int)` truncates
    if decimal_places < 0:                                        # :131
        decimal_places = 0
    if decimal_places > 9:                                        # :132
        decimal_places = 9
    return decimal_places                                         # :133


def _enlarge_rect_or_oval(roi, n: int):
    """enlargeRectOrOval, RoiEnlarger.java:173-188 — **the arithmetic the reference graded.**

        Rectangle bounds = roi.getBounds();
        bounds.x -= n; bounds.y -= n;
        bounds.width += 2*n; bounds.height += 2*n;
        if (bounds.width<=0 || bounds.height<=0)
            return roi;
        Roi roi2 = roi.getType()==Roi.RECTANGLE ? new Roi(bounds) : new OvalRoi(bounds);
        roi2.copyAttributes(roi);

    Private in ij1 and private here, reached only through `enlarge` and `enlarge255`.

    **`getBounds()` returns a fresh `Rectangle` and ij1 mutates it**, which is why nothing
    puts the original selection back afterwards: the four assignments touch a copy. PyFiji's
    `bounds_rect()` returns a tuple, so the copy is free and the four lines are one
    expression — said rather than silently simplified, because the same four lines written
    against `roi.x` directly would move the caller's selection.

    **The degenerate guard returns the argument itself, not a clone**, so shrinking a 16×16
    rectangle by 8 or more hands back the very object it was given. A caller that then set
    it on the image would be setting the selection that is already there, which is exactly
    what `run:36-37` does — and is why `run`'s `if (roi2!=null)` cannot tell the two apart.
    """
    x, y, width, height = roi.bounds_rect()                       # :174
    x -= n                                                        # :175
    y -= n                                                        # :176
    width += 2 * n                                                # :177
    height += 2 * n                                               # :178
    if width <= 0 or height <= 0:                                 # :179-180
        return roi
    kind = RECTANGLE if roi.type == RECTANGLE else OVAL           # :182-185
    roi2 = roi_module.Roi(x, y, width, height, type=kind)
    roi2.copy_attributes(roi)                                     # :186
    return roi2                                                   # :187


def _move_roi_temp(roi, x: int, y: int):
    """Temporarily move `roi` (or a clone when `bounds` is set) to `(x, y)` for masking."""
    if roi.bounds is not None:
        work = roi.clone()
        work.set_location_double(float(x), float(y))
        return work
    roi.set_location(x, y)
    return roi


def _to_edm_255(ip: Plane) -> Plane:
    """Run `new EDM().toEDM(ip)` with `Prefs.blackBackground` forced true (`:237-240`, `:261-264`)."""
    bb = prefs.black_background()                                 # :237 / :261
    prefs.set_black_background(True)                              # :238 / :262
    try:
        return edm_module.EDM().to_edm(ip)                        # :239 / :263
    finally:
        prefs.set_black_background(bb)                            # :240 / :264


def _enlarge_edm(roi, n: int, use_255: bool):
    """Shared body of `enlarge` (`:145-170`) and `enlarge255` (`:221-249`)."""
    bx, by, width, height = roi.bounds_rect()                     # :145-147
    width += 2 * n + 2                                            # :148
    height += 2 * n + 2                                           # :149
    ip = Plane(np.zeros((height, width), dtype=np.uint8), GRAY8)  # :150
    ip = image_processor.invert(ip)                               # :151
    work = _move_roi_temp(roi, n + 1, n + 1)                      # :152
    try:
        mask = image_processor.set_roi_mask(
            ip, work.bounds_rect(), roi_module.get_mask(work))
        ip = image_processor.fill(ip, work.bounds_rect(), 0, mask)  # :153-154
        roi2 = threshold_to_selection.convert(ip, 0.0, 0.0)       # :155-156
        if roi2 is None:
            return roi
        bx2, by2, _, _ = roi2.bounds_rect()                       # :157
        xoffset = bx2 - (n + 1)                                   # :158
        yoffset = by2 - (n + 1)                                   # :159
    finally:
        if work is roi:
            roi.set_location(bx, by)                              # :160
    if use_255:
        ip = _to_edm_255(ip)                                      # :237-240
        roi2 = threshold_to_selection.convert(ip, 0.0, float(n))  # :241-242
    else:
        edm_arr = edm_module.EDM().make_float_edm(ip.pixels, 0, False)  # :161
        edm = Plane(edm_arr, GRAY32)
        roi2 = threshold_to_selection.convert(edm, 0.0, float(n))  # :162-163
    if roi2 is None:                                              # :164-165
        return roi
    roi2.copy_attributes(roi)                                     # :166
    roi2.set_location(bx - n + xoffset, by - n + yoffset)         # :167
    if roi.stroke_width > 0:                                      # :168-169
        roi2.set_stroke_width(roi.stroke_width)
    return roi2                                                   # :170


def _shrink_edm(roi, n: int, use_255: bool):
    """Shared body of `shrink` (`:190-210`) and `shrink255` (`:252-275`)."""
    bx, by, width, height = roi.bounds_rect()                     # :191
    width += 2                                                    # :192
    height += 2                                                   # :193
    ip = Plane(np.zeros((height, width), dtype=np.uint8), GRAY8)  # :194
    work = _move_roi_temp(roi, 1, 1)                              # :195
    try:
        mask = image_processor.set_roi_mask(
            ip, work.bounds_rect(), roi_module.get_mask(work))
        ip = image_processor.fill(ip, work.bounds_rect(), 255, mask)  # :196-197
    finally:
        if work is roi:
            roi.set_location(bx, by)                              # :198
    if use_255:
        ip = _to_edm_255(ip)                                      # :261-264
        roi2 = threshold_to_selection.convert(ip, float(n + 1), 255.0)  # :265-266
    else:
        edm_arr = edm_module.EDM().make_float_edm(ip.pixels, 0, False)  # :199
        edm = Plane(edm_arr, GRAY32)
        roi2 = threshold_to_selection.convert(
            edm, float(n + 1), float(edm_module.FLOAT_MAX))       # :200-201
    if roi2 is None:                                              # :202-203
        return roi
    bx2, by2, bw2, bh2 = roi2.bounds_rect()                       # :204
    if bw2 <= 0 and bh2 <= 0:                                     # :205-206
        return roi
    roi2.copy_attributes(roi)                                     # :207
    roi2.set_location(bx + bx2 - 1, by + by2 - 1)                 # :208
    return roi2                                                   # :209


def _shrink(roi, n: int):
    """shrink(Roi,int), RoiEnlarger.java:190-210 — float-EDM shrink."""
    return _shrink_edm(roi, n, use_255=False)


def _shrink255(roi, n: int):
    """shrink255(Roi,int), RoiEnlarger.java:252-275 — byte-EDM shrink."""
    return _shrink_edm(roi, n, use_255=True)


def enlarge(roi, pixels: float):
    """enlarge(Roi,double), RoiEnlarger.java:136-171 — the public static, float-EDM arm.

        if (pixels==0) return roi;
        int type = roi.getType();
        int n = (int)Math.round(pixels);
        if (type==Roi.RECTANGLE || type==Roi.OVAL)
            return enlargeRectOrOval(roi, n);
        if (n<0) return shrink(roi, -n);

    **`Math.round` and not Python's `round`**, which is `image_plus.java_round_to_int`'s
    whole reason for existing: `round(0.5)` is 0 here and 1 in Java, and a distance of 0.5
    is what a calibrated image's `n/pixelWidth` lands on often enough to matter.

    **`pixels==0` returns the argument and not a copy**, the same identity `_enlarge_rect_or_oval`'s
    degenerate guard has, and it is reachable from the row: the dialog accepts 0.

    The difference between this and `enlarge255` is one call:
    `new EDM().makeFloatEDM(ip, 0, false)` here against `new EDM().toEDM(ip)` there, so
    this one measures in float and is what `run` picks for a distance of 256 or more.
    """
    if pixels == 0:                                               # :137-138
        return roi
    kind = roi.type                                               # :139
    n = java_round_to_int(pixels)                                 # :140
    if kind in (RECTANGLE, OVAL):                                 # :141-142
        return _enlarge_rect_or_oval(roi, n)
    if n < 0:                                                     # :143-144
        return _shrink(roi, -n)
    return _enlarge_edm(roi, n, use_255=False)


def enlarge255(roi, pixels: float):
    """enlarge255(Roi,double), RoiEnlarger.java:212-250 — `enlarge`'s byte-EDM twin.

    **The row's own route, and the two are the same function above the distance map.** Same
    three guards, same dispatch to `_enlarge_rect_or_oval`, same `shrink` on a negative;
    `run:35` chooses between them on `Math.abs(n)<256` because `EDM.toEDM` writes into the
    8-bit processor it was handed and so cannot represent a distance past 255.

    The one thing this arm does that its twin does not is **borrow a global**: `:237-240`
    saves `Prefs.blackBackground`, forces it true for the `toEDM` call and puts it back. So
    a row that never shows a preference dialog still depends on one — and repairs it, which
    is the difference between this and #189's `Conversions...` static. Named here because
    the repair is what makes the borrow invisible to the next row, and a transcription that
    kept the force and dropped the restore would leak it.
    """
    if pixels == 0:                                               # :213-214
        return roi
    kind = roi.type                                               # :215
    n = java_round_to_int(pixels)                                 # :216
    if kind in (RECTANGLE, OVAL):                                 # :217-218
        return _enlarge_rect_or_oval(roi, n)
    if n < 0:                                                     # :219-220
        return _shrink255(roi, -n)
    return _enlarge_edm(roi, n, use_255=True)


def enlarge_imp(imp, pixels: int):
    """enlarge(ImagePlus,int), RoiEnlarger.java:45-52 — **the other public door, and it
    admits less than the row does.**

        Roi roi = imp.getRoi();
        if (roi==null || roi.isLine() || (roi instanceof PointRoi))
            return;
        Roi roi2 = Math.abs(pixels)<256?enlarge255(roi,pixels):enlarge(roi,pixels);
        if (roi2!=null)
            imp.setRoi(roi2);

    `RoiEnlarger.enlarge(imp, n);` is the line ij1's macro recorder writes for this row
    (`:42`), so this is the shape a recorded macro replays — and it is **not** the shape the
    row runs. Three differences, all of them silent:

    * it excludes a `PointRoi` where `run` does not, so a recorded macro declines a
      selection the click would have grown;
    * it never asks `okToDeleteRoi`, so it discards a multi-point selection without the
      prompt `run:28` would have shown;
    * it never calls `Roi.setPreviousRoi`, so *Restore Selection* cannot undo it.

    A `PointRoi` is `type == POINT` here — ADR 0007's `Roi` carries a type where ij1 carries
    a class — so the third disjunct is a type test rather than an `instanceof`, and
    `is_line()` is `Roi.java:2311`'s range, `LINE` through `ANGLE`, with `POINT` at 10
    deliberately outside it. That is why ij1 needs both tests and so does this.
    """
    from pyfiji.ij1.roi import POINT

    roi = imp.roi                                                 # :46
    if roi is None or roi.is_line() or roi.type == POINT:         # :47-48
        return
    roi2 = (enlarge255(roi, pixels) if abs(pixels) < 256          # :49
            else enlarge(roi, pixels))
    if roi2 is not None:                                          # :50
        imp.roi = roi2                                            # :51


class RoiEnlarger:
    """RoiEnlarger, RoiEnlarger.java:13-277 — a `PlugIn` **and** a `DialogListener`.

    The two interfaces are why `showDialog` returns a `double` rather than a `boolean`: the
    listener has already consumed the fields once by the time `run` reads the answer, and
    `GenericDialog.dispose` resets the counters between the two (`GenericDialog.java:1947-
    1949`), so both readings start at index 0 and see the same numbers.
    """

    def __init__(self):
        """`:16-19`, the instance field initialisers — **and they read the file per click.**

            private double defaultDistance = Prefs.get(DISTANCE_KEY, 15); // pixels
            private boolean defaultUsePixels = Prefs.get(USE_PIXELS_KEY, false);

        Not statics, which is what separates this class from `ij.plugin.RoiScaler` one row
        away: `RoiScaler.defaultXScale` is a `private static double` that survives the
        session and ignores the file, and these two are the file's own values read afresh
        each time `IJ.runPlugIn` constructs the plugin. Two adjacent rows, two opposite
        answers about where a dialog's memory lives.
        """
        self.default_distance = prefs.get(prefs.ENLARGER_DISTANCE)   # :16
        self.default_use_pixels = prefs.get(prefs.ENLARGER_PIXELS)   # :17
        #: `:18-19` — the two fields `showDialog` writes for `dialogItemChanged` to read.
        #: `cal` is the calibration both halves ask about; `unitsLabel` is the `Label` the
        #: live listener rewrites, taken at `:71` through `gd.getMessage()` and never
        #: reached on the macro arm, where no event ever arrives.
        self.cal = None
        self.units_label = None

    def run(self, arg):
        """RoiEnlarger.run, RoiEnlarger.java:21-43 — the row.

        Two guards, a dialog, and three writes. The **first** guard is the one a click can
        actually reach with the toolbar as ij1 leaves it — `roi==null` for no selection at
        all, `roi.isLine()` for any of the four line types — and it is `IJ.error("Enlarge",
        ...)`, which aborts a macro as well as showing a box (`ij1/ij.py`). The reference's
        precondition sets a rectangle, so its cell records neither.

        `Roi.setPreviousRoi(roi)` at `:38` is handed the **live** selection rather than a
        clone, and `Roi.setPreviousRoi` clones for it (`roi.set_previous_roi`) — which is
        what makes it safe, since `_enlarge_rect_or_oval` has already returned a different
        object and `imp.setRoi` has already installed it. `ij.plugin.RoiScaler.run:36` does
        the copy on its own side instead, so the two rows depend on opposite ends of the
        same pair of clones.

        **`defaultDistance = n` at `:39` is the third write of that field in eleven lines**
        and the only one a reader would predict: `showDialog:92` set it from the dialog,
        `:33` saved that to the file, and this puts back the value the dialog returned —
        which is the same number, because `:91-94` returns exactly what it stored. So the
        statement is a no-op on every path that reaches it, and it is transcribed because
        the *path* is what decides it: `Double.isNaN` at `:31` returns before the write on a
        cancel, and `roi2==null` at `:36` skips it while still having written the file.
        """
        imp = IJ.get_image()                                      # :22
        roi = imp.roi                                             # :23
        if roi is None or roi.is_line():                          # :24
            IJ.error("Enlarge", "This command requires an area selection")   # :25
            return                                                # :26
        if not imp.ok_to_delete_roi():                            # :28-29
            return
        n = self.show_dialog(imp, self.default_distance)          # :30, and it raises
        if n != n:                                                # :31-32, Double.isNaN
            return
        prefs.set(prefs.ENLARGER_DISTANCE, self.default_distance)    # :33
        prefs.set(prefs.ENLARGER_PIXELS, self.default_use_pixels)    # :34
        roi2 = (enlarge255(roi, n) if abs(n) < 256 else enlarge(roi, n))   # :35
        if roi2 is not None:                                      # :36
            imp.roi = roi2                                        # :37
            roi_module.set_previous_roi(roi)                      # :38
            self.default_distance = n                             # :39
        # `:41-42`'s `Recorder.recordCall("RoiEnlarger.enlarge(imp, "+pixels+");")` is ij1's
        # macro recorder, which PyFiji has none of — `generic_dialog.py`'s docstring rules
        # the whole `Recorder` bracket out. `enlarge_imp` above is the method it names.

    def show_dialog(self, imp, pixels: float):
        """showDialog, RoiEnlarger.java:54-95 — **built whole since #525.**

        The six lines above the raise are the ones that decide what the field says, and
        they are a fork on the calibration rather than on the preference:

            boolean scaled = cal.scaled();
            boolean usePixels = defaultUsePixels;
            double n = pixels;
            int decimalPlaces = 0;
            if (scaled && !usePixels) { n *= pixelWidth; decimalPlaces = getDecimalPlaces(...); }

        so on an uncalibrated image — which is both of ADR 0014's specimens — `n` is the
        preference's 15 untouched, `decimalPlaces` is 0, and the units label reads
        `"pixels "` with the trailing space ij1 put there. `xyScaleDifferent` is computed
        two lines earlier and used only by the warning label, which is the live listener's.

        **It is `cal.scaled()` here and `cal.scaledOrOffset()` in `SpecifyROI` one row
        away**, and the pair is the reason both predicates are transcribed: this row wants a
        *unit name* to print and that one wants a *conversion* to do, so an image whose unit
        was renamed without its pixel size moving is calibrated for this dialog and not for
        that one.

        Returns `Double.NaN` on cancel (`:86-87`), which `run:31` tests with
        `Double.isNaN` — reproduced as `n != n` there rather than with `math.isnan`, because
        that is the test ij1 writes and the two agree on every float.
        """
        self.cal = imp.calibration                                # :55
        scaled = self.cal.scaled()                                # :56
        pixel_width = self.cal.pixel_width                        # :57
        # `:58` — computed here as ij1 does, read only by `updateWarning`, which is the live
        # listener's and is not transcribed. Kept because dropping it would hide that the
        # dialog has a third state.
        _xy_scale_different = scaled and self.cal.pixel_width != self.cal.pixel_height
        use_pixels = self.default_use_pixels                      # :59
        n = pixels                                                # :60
        decimal_places = 0                                        # :61
        if scaled and not use_pixels:                             # :62
            n *= pixel_width                                      # :63
            decimal_places = get_decimal_places(pixel_width, n)   # :64
        gd = generic_dialog.GenericDialog("Enlarge Selection")    # :66
        gd.add_numeric_field("Enlarge by", n, decimal_places)     # :67
        # `:68` — the trailing spaces are ij1's and are part of the label's width.
        units = (self.cal.get_units() + "       ") if scaled and not use_pixels else "pixels "
        gd.add_to_same_row()                                      # :69
        # `:70`'s own comment is *"just in case of a newline character, which would make it
        # a MultiLineLabel"* — ij1 defending against exactly the absence `GenericDialog.layout`
        # names, from the caller's side, four years before this port existed. A unit string
        # with a newline in it is the only way `cal.getUnits()` could reach that branch, and
        # this statement is what stops it.
        gd.add_message(units.replace("\n", " "))                  # :70
        self.units_label = gd.get_message()                       # :71
        if scaled:                                                # :72
            gd.set_insets(0, 20, 0)                               # :73
            gd.add_checkbox("Pixel units", use_pixels)            # :74
        gd.set_insets(10, 0, 0)                                   # :76
        gd.add_message("Enter negative number to shrink",         # :77
                       None, generic_dialog.DARK_GRAY)
        if _xy_scale_different:                                   # :78
            gd.set_insets(5, 0, 0)                                # :79
            # `" \n "` — two spaces around a newline, which is a `MultiLineLabel` by
            # `GenericDialog.java:793-794` and therefore a dialog `layout` refuses. So an
            # image whose x and y scales differ reaches this row and cannot be *drawn*,
            # while the macro arm — which never lays anything out — runs it to the end.
            # The refusal is `generic_dialog`'s existing one and is not re-declared here.
            gd.add_message(" \n ", None, RED)                     # :80
        gd.add_dialog_listener(self)                              # :82
        if _xy_scale_different and macro.get_options() is None:   # :83
            self.update_warning(gd)                               # :84
        gd.show_dialog()                                          # :85
        if gd.was_canceled:                                       # :86
            return float("nan")                                   # :87
        n = gd.get_next_number()                                  # :88
        if scaled:                                                # :89
            use_pixels = gd.get_next_boolean()                    # :90
        # `:91` — **the division is the one that is not the identity on a scaled image**:
        # the field holds a distance in the calibration's units unless *Pixel units* is
        # ticked, and `run:35` wants pixels. On both of ADR 0014's specimens `pixelWidth`
        # is 1.0 and `usePixels` is the preference's `false`, so the whole of it is
        # `15.0 / 1.0`.
        pixels = n if use_pixels else n / pixel_width             # :91
        self.default_distance = pixels                            # :92
        self.default_use_pixels = use_pixels                      # :93
        return pixels                                             # :94

    def dialog_item_changed(self, gd, e):
        """dialogItemChanged, RoiEnlarger.java:97-118 — the live field rewriter.

        **Both readers run on every call and only the rewrite is conditional**, which is
        ij1's own comment at `:101`: *"getNextBoolean also needed for macro recorded"*. The
        counters have to be walked whether or not the event came from the checkbox, because
        `GenericDialog.dispose` runs this once with a null event (`:1580`) and a listener
        that read nothing would leave `nfIndex` at 0 for `showDialog:88`.

        `getCheckboxes()` is `null` on an uncalibrated image — there is no *Pixel units* box
        to add — so `:98-99` is a null test and not a convenience, and
        `generic_dialog.get_checkboxes` returns `None` for exactly this caller.

        **`:102-116` is refused by name rather than written as dead code**, which is
        `ij1/specify_roi.py`'s treatment of the same shape: the branch is guarded on
        `e.getSource()` and PyFiji produces no event with a source at all, so writing it
        would be writing thirteen statements nothing can execute and nothing can grade.
        `NO_EVENT_SOURCE` below is the sentence; `rescaled_field` above the class is the
        arithmetic inside the branch, lifted out and tested on its own, which is what
        `image_properties.duplicate_pixel_width` does with the same problem.

        Returns `not gd.invalid_number`, so a field holding `"abc"` disables OK. ij1 writes
        `!gd.invalidNumber()`, whose method *clears* the flag as it reads it; PyFiji reads
        the attribute and leaves it set, which is this package's standing treatment of that
        pair (`maximum_finder.dialog_item_changed:714` and eleven other call sites).
        """
        checkboxes = gd.get_checkboxes()                          # :98
        _use_pixels_cbx = None if checkboxes is None else checkboxes[0]   # :99
        _n = gd.get_next_number()                                 # :100
        if self.cal.scaled():                                     # :101
            gd.get_next_boolean()
        if e is not None:                                         # :102
            raise NotTranscribed(f"PyFiji has no {NO_EVENT_SOURCE}")
        return not gd.invalid_number                              # :117

    def update_warning(self, gd):
        """updateWarning, RoiEnlarger.java:120-125 — the two-line red label's text.

            MultiLineLabel warningLabel = (MultiLineLabel)gd.getMessage();
            boolean showWarning = !usePixelsCbx.getState();
            warningLabel.setText(showWarning ? "WARNING: ..." : " \\n ");

        **Unreachable except on a calibrated image whose x and y scales differ**, which
        neither of ADR 0014's specimens is, and on such an image the dialog cannot be laid
        out at all — both strings this writes contain a newline, so `GenericDialog.layout`
        refuses them as `ij.gui.MultiLineLabel`s. Transcribed rather than refused for two
        reasons: the text is *stored* whether or not anything measures it, exactly as
        `add_message` stores it (#167's split), and `show_dialog:84` calls this before
        `showDialog` so a reader following that path would otherwise find a hole.

        `gd.getMessage()` is the **last** message added, which is `:80`'s — the cast at
        `:122` is ij1 asserting that, and it holds only because `:78`'s guard puts that
        `addMessage` last on both paths that reach here.
        """
        use_pixels_cbx = gd.get_checkboxes()[0]                   # :121
        warning_label = gd.get_message()                          # :122
        show_warning = not use_pixels_cbx.state                   # :123
        warning_label.text = (                                    # :124
            "WARNING: x & y scales differ\nConversion to pixels uses x scale"
            if show_warning else " \n ")


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one row, and it **runs** as of [#525](https://github.com/aseeber/PyFiji/issues/525).
#:
#: ~~*"No `MENU_ROWS` and no `MENU_COMMAND` ... `RoiEnlarger` above is therefore constructed
#: by `tests/test_roi_enlarger.py` and by nothing else until the mechanism lands, which is
#: the day this dict empties and the two lines that replace it are
#: `MENU_ROWS = {"Enlarge...": ""}` and `MENU_COMMAND`."*~~ — this is that day, and the two
#: lines are the two the comment predicted, spelling for spelling.
#:
#: **No `BUILT_LABELS`**, which is `executer.is_built`'s `built is None` fallthrough: the
#: declaration exists to separate the built labels of a module that registers several, and
#: this module registers one.
MENU_ROWS = {
    "Enlarge...": "",                                             # IJ_Props.txt:87
}

MENU_COMMAND = RoiEnlarger
