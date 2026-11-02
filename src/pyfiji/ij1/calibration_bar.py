"""TRANSCRIPTION — ij/plugin/CalibrationBar.java, the whole class.

`Analyze ▸ Tools ▸ Calibration Bar...` (`IJ_Props.txt`'s `tools07`, no argument), the one
row [#354](https://github.com/aseeber/PyFiji/issues/354) is about. 511 lines, one `PlugIn`
and one inner `GenericDialog`.

Struck by #636: ~~*"the whole class above its one refusal"*~~ (#636) and
~~*"the row refuses on `GenericDialog.addCheckboxGroup`"*~~ (#636) — **the row runs** as of
[#636](https://github.com/aseeber/PyFiji/issues/636), on both committed specimens, with every
key of `docs/wayfinder/command-effects.tsv:372` reproduced. The widget sentence was the first
of four this row wore; the account of all four is where the refusal used to be, below
`stats_is_dead`, and it is kept because what they have in common is the finding: each was true
about ij1 and three of the four were not the *first* thing in the way. The fourth was not
either. `docs/wayfinder/macro-fork.tsv:372` had named the widget for this row at that
statement — `structural:checkbox-group@CalibrationBar.showDialog:196` — and that census was
right about the statement for its whole life.

THE FINDING: THE ONLY MEASUREMENT THIS CLASS TAKES REACHES NOTHING
==================================================================
`drawBarAsOverlay` opens by taking statistics off the image, and it pays for them:

    :228-230    Roi roi = imp.getRoi(); if (roi!=null) imp.deleteRoi();
    :231        stats = imp.getStatistics(Measurements.MIN_MAX, nBins);
    :232-233    if (roi!=null) imp.setRoi(roi);
    :234        histogram = stats.histogram;

Four statements, a deleted and restored selection, and a 256-bin histogram. **Every one of
the three things they produce is read by nothing.**

* `histogram` (`:63`) is written at `:234` and appears nowhere else in the file. A `grep` of
  `CalibrationBar.java` for it returns exactly two lines, the declaration and the write.
* `stats` (`:61`) is read three times and every read is a dead end. One is `:234`'s write
  into `histogram` above; the other two are `addText:330-331`::

        double hmin = cal.getCValue(stats.histMin);
        double hmax = cal.getCValue(stats.histMax);

  and **`hmin` and `hmax` are themselves read by nothing** — two locals declared at the top
  of the method that no later statement mentions.
* `nBins` (`:33`) is a static whose one reader is `:231`, where it sizes the histogram
  nothing reads.

So the chain is four statements long and ends in two dead locals. What decides every number
the bar actually draws is `addText:355-356`, thirty lines below::

        ImageProcessor ipOrig = imp.getProcessor();
        double min = ipOrig.getMin();
        double max = ipOrig.getMax();

— the processor's **display range**, not the statistics. And the two are different numbers,
which is what makes the dead pair worth naming rather than merely noting:
`ByteStatistics.java:84-85` ends `getRawStatistics` with `histMin = 0.0; histMax = 255.0;`,
so an 8-bit image's pair is the *type's* extent whatever its pixels or its display range,
while `ShortStatistics.java:43-44` is `histMin = min; histMax = max;` off
`getRawMinAndMax` — the **data's** extremes, which is a third quantity again. So the class
computes, per specimen, a pair that is neither what it draws nor the same kind of thing on
the two specimens it is measured against. On the 8-bit one `hmax` is 255 and the top label
also reads 255 — they agree by coincidence of a full display range, and part company the
moment `Brightness/Contrast` narrows it.

**And the cost is not zero, because the dialog is live.** `LiveDialog.textValueChanged`
(`:431-492`) calls `updateColorBar()` on every keystroke in four numeric fields, and for
`Upper Right` and `Lower Right` `updateColorBar` calls `drawBarAsOverlay` **twice** — once
through `calculateWidth:415`, which re-enters it with `(-1,-1)` and returns at `:243-244`.
One keystroke in `Font size:` therefore deletes and restores the user's selection twice and
computes two 256-bin histograms, for four values nothing will read. Both measured specimens
carry `roi=32,32,16,16`, so the selection being churned is a real one.

`stats_is_dead` below is that reading as an assertion rather than a paragraph, and
`tests/test_calibration_bar.py` §2 asserts every clause of it out of `build/ij1src`.

TWELVE MORE DECLARATIONS WITH NO READER, AND ONE METHOD
=======================================================
The same `grep` settles the rest of the field block, and they are listed because a reader
finding them absent here would otherwise have to guess whether that was a reading:

    BOX_PAD :31   img :64   setup/redraw/insert/unInsert :65   ne/nw/se/sw :66
    locGroup :67  value/note :68   newMaxCount :69   logScale :70   userPadding :72
    backupPixels :75   byteStorage/intStorage/shortStorage/floatStorage :76-79

None is read anywhere in the class. (`:441`'s `String value` is a **local** of
`LiveDialog.textValueChanged` shadowing the `Label value` field, which is what makes the
field look alive to a plain search.) The four `*Storage` arrays and `backupPixels` are the
fossil of the pre-2013 version that wrote the bar into the pixels and had to keep a copy to
undo it; the overlay rewrite left the undo buffers behind.

`getFontHeight()` (`:386-391`) is the one **method** with no caller, and it is not a copy of
the live one: `addText:338-341` floors the size at 9 (`if (fontSize<9) font = new
Font("SansSerif", fontType, 9)`) and `getFontHeight` does not, so at `fontSize=8` the two
disagree about the face. Transcribed anyway, with the divergence named, because dropping it
would hide the divergence.

THE FLAG THE BAR SETS HAS THREE WRITERS AND ONE READER, AND THE ARM EVERY MACRO TAKES
=====================================================================================
`Overlay.isCalibrationBar` (`Overlay.java:21`) is one bit. Its writers in the whole 1.54p
tree are three, all of them in this file — `:120`, `:139`, `:260` — plus `Overlay.duplicate`
`:327`, which copies it. Its **readers** are `Overlay.isCalibrationBar()` `:439-440` and one
call site: `ContrastAdjuster.java:1123`::

        } else if (imp.getOverlay()!=null && imp.getOverlay().isCalibrationBar()) {
            IJ.beep();
            IJ.showStatus("Has calibration bar");
            return;
        }

That test sits above the `switch` in `ContrastAdjuster.doUpdate`, so it answers **every**
Brightness/Contrast action — `RESET`, `AUTO`, `SET`, `APPLY` and all four sliders — with a
beep on an image whose overlay carries the flag.

Two of the three writers clear it. `run:119-120` clears it on Cancel; `run:138-139` clears it
on `Separate Image`. **The third arm removes the bar's ROIs and clears nothing**::

        :153        overlay.remove(CALIBRATION_BAR);
        :154        imp.draw();

and that is the arm every macro takes, because `run:106-107` forces `flatten = true`
whenever `IJ.isMacro()`. `ImagePlus.getOverlay` (`ImagePlus.java:3413-3415`) returns the
field, so an overlay emptied by `:153` is still non-null; and on this row's measured
specimens it is not even empty, since both carry `ovl=1:4,4,8,8` of their own. So
`docs/wayfinder/command-effects.tsv:372`'s click leaves `s.tif` carrying an overlay with the
flag set and no calibration bar in it, and from then on Brightness/Contrast beeps at that
image with nothing on screen to say why.

**The flag has no reader in this port**, which is why nothing below writes it:
`ij1/contrast_adjuster.py` refuses above `run` under `a non-image top-level window`
([#451](https://github.com/aseeber/PyFiji/issues/451)), so its `:1123` is not transcribed and
could not read a flag if one existed. Writing it into `ImagePlus` would be a bit nothing can
observe — ADR 0007 §6's ruling that an overlay here is a plain list of `Roi` is what leaves
it nowhere to live, and `ij1/overlay.py`'s header is where that ruling is argued. If
`ContrastAdjuster` is ever built, this is the field it needs and this paragraph is where the
reason it was left out is written down.

THE SIX PLACEMENTS DO NOT AGREE ABOUT WHAT `insetPad` IS
=========================================================
`insetPad` is a pixel margin derived from the image once, at `run:102-104`::

        insetPad = (imp.getWidth()+imp.getHeight())/100;
        if (insetPad<4) insetPad = 4;

`updateColorBar:161-182` spends it six times — `:167` twice, `:170`, `:172` twice, `:175-176`
twice, `:179` twice — and **exactly one of those expressions scales it by `zoom`**: `:172`,
`Lower Left`'s y, which is `- (int)(insetPad*zoom)` where `Lower Right`'s y at `:176` is
`- insetPad`. The two arms are the two halves of one `else if` chain and differ in nothing
else but which corner they measure from.

The disagreement needs no unusual input to reach, because `zoom` is not only a dialog field:
`run:100-101` is `if (zoom<=1 && mag<1) zoom = (double) 1.0/mag;`, so any image the canvas
has zoomed out to fit arrives with `zoom>1` before the dialog opens. At `mag=0.5` on a
1024x1024 image, `insetPad` is 20 and `Lower Left` sits 40 px above the bottom edge where
`Lower Right` sits 20.

`bottom_inset` below is the pair as one function of the location, so the asymmetry is a
value a test can read rather than a sentence.

WHAT THE MEASURED CELL IS, AND WHY IT IS ENTIRELY THE FLATTEN ARM
==================================================================
`docs/wayfinder/command-effects.tsv:372`, both specimens, driven from
`docs/wayfinder/recorded-macros.tsv:175-176`::

    run("Calibration Bar...", "location=[Upper Right] fill=White label=Black
         number=5 decimal=0 font=12 zoom=1");

`IJ.isMacro()` is true, so `run:106-115` overwrites nine fields before the dialog is built,
and the option string carries no `bold`, `overlay` or `unit` keyword — so all three
checkboxes read false and `flatten = !false` stays true (`:210-212`). The cell records
`nimg=2>3`, a new image titled `s.tif with bar` at `img.bd=8>24`, which is `imp.flatten()`
at `:132`. There is no measured arm of this row that does not flatten.

The geometry that click produces is arithmetic over `font_advances.txt` and nothing else,
and `tests/test_calibration_bar.py` §1 derives it for both specimens. The 8-bit one is worth
naming here because it is the shape a reader would not predict: the five labels are `0 `,
`64 `, `128 `, `191 `, `255 ` at SansSerif PLAIN 12, so `maxTextWidth` is 29 and `win_width`
is 61 — on a **64-pixel-wide** image with `insetPad` 4, which puts `x` at **-1**. The box is
also `2*YMARGIN + BAR_LENGTH = 148` tall on a 64-tall image. The measured cell's flattened
RGB is mostly clipped calibration bar.

A DEFECT THE MEASURED SPECIMENS DO NOT REACH, KEPT BECAUSE IT DECIDES THAT GEOMETRY
===================================================================================
`addText:375-377` is what `win_width` is made of::

        int iLength = metrics.stringWidth(todisplay);
        if (iLength > maxLength)
            maxLength = iLength+5;

The accumulator holds a **padded** width and is compared against an **unpadded** one, so a
label wider than the running maximum by 1 to 5 pixels is silently dropped and the bar comes
out short by the difference. Neither measured specimen reaches it: Arial's digits are
tabular (advance 7 at 12 px, from `font_advances.txt`), so labels of equal digit count are
exactly equal in width and the comparison is never within the pad. `max_text_width` below
reproduces the accumulator rather than `max(...) + 5`, and the test asserts both that the
two agree on the measured specimens and that they part company on a specimen whose labels
differ by less than the pad.

THE WIDGET THIS ROW WAS FILED UNDER WAS PAID, AND THE ROW MOVED DOWN ITS OWN CLASS
==================================================================================
This row was filed at `showDialog:196` until
[#378](https://github.com/aseeber/PyFiji/issues/378). That statement is
`gd.addCheckboxGroup(2, 2, labels, states)` for `Bold text`, `Overlay` and `Show unit` — three
labels in a two-by-two grid, so the grid's last cell is empty, which is
`ij1/particle_analyzer.py`'s note one class along. `ij.plugin.ScaleBar` needed the same widget
for its own 3x2 grid and built it.

**The filing was then re-measured rather than re-pointed**, and that distinction is the whole
of this section. Four rows named that widget; with it built, each one's dialog was laid out and
the four answered four different ways. `Set Measurements...` still needs 272px of spanning cell
where its columns give 190, `Analyze Particles...` 240 against 196, and `Plots...` had already
said in its own second clause that paying the widget would not make it work — all three are
short of `GridBagLayout's column-growth pass`, which is what they are filed under now. This
dialog **fits**, under both of `tests/test_profiler.py`'s live measurers. So the widget was
never this row's wall; it was thirty statements of scaffolding in front of one.

Everything from `:196` to `:131` is transcribed below: the checkbox group, the
`getCheckboxes().elementAt(1)`/`setEnabled(false)` pair at `:197-199` — which fires only for
`Separate Image`, where `:149` flattens whatever the box says — `showDialog` at `:200`, the
cancel test, the ten `getNext*` readers, and the nine static writes behind
`if (!IJ.isMacro())` at `:213-223`. A PyFiji click used to leave all nine of this dialog's
remembered settings where it found them; they are written now, and `:117-123`'s Cancel arm is
reachable for the first time.

WHERE THIS STOPS, AND WHAT IS NOT TRANSCRIBED BELOW IT
=======================================================
The wall is `run:132`, `imp.flatten()`, and this docstring named it one ticket before it
became the filing.

* `:130-158` — the flatten and `Separate Image` arms. Both need the same method:
  `ImagePlus.flatten` is a declared mechanism of its own
  ([#288](https://github.com/aseeber/PyFiji/issues/288)), `:132` calls it on the user's image
  and `:149` calls it again on the RGB scratch image the `Separate Image` arm builds out of
  the bar's own ROIs. `:139`'s `overlay.setIsCalibrationBar(false)` is the flag with nowhere
  to live here, above.
* **The gate above them is `:127`, and the shipped click falls past it.** `sFlatten` is
  `false` (`:45`), so `Overlay` arrives ticked and `flatten` stays false; `Upper Right` is not
  `Separate Image`. What makes `ImagePlus.flatten` the honest filing anyway is that the row's
  one recorded cell is not a click: `run:106-107` forces `flatten = true` under
  `IJ.isMacro()`, so `docs/wayfinder/command-effects.tsv:372` — both specimens — is taken
  inside the block and ends at `:132`. The row is filed under what its **measurement**
  reaches, which is the only arm anybody has evidence about.
* `LiveDialog` (`:425-509`) — the two listeners. Transcribed as `live_dialog_refresh` below,
  which is the decision each of the four fields makes, because that decision is what turns
  one keystroke into two histograms; the `TextEvent`/`ItemEvent` plumbing around it is
  `generic_dialog`'s and has no counterpart here. This is why building the widget did not
  make the row work: `GenericDialog` here has no listener seam, so the bar under the dialog
  is drawn once at `:105` rather than on every keystroke.
* `Analyzer.getPrecision` at `:254` is reached only when `decimalPlaces == -1`, and that
  arm carries a defect of its own worth writing down: `win_width` is measured at `:241`,
  **before** `:253-254` replaces the sentinel, so the widths are taken from
  `IJ.d2s(d, -1)` — scientific notation — and the labels are then drawn with the
  Analyzer's precision. Measured with one format, drawn with another. `analyzer.get_precision`
  exists here and the arm is transcribed.

~~*"A refused click runs none of this: `MENU_GAPS` takes no class and `Executer` answers the
label with the sentence, so `run` below is reached by tests and not by a user."*~~ — a click
runs all of it as of [#636](https://github.com/aseeber/PyFiji/issues/636). The sentence is kept
struck because it was the argument for building the geometry under a refusal at all, and the
argument held: every number below was a measurement before anything could draw it, and when the
drawing arrived the only thing that moved was one `y`.
"""
from __future__ import annotations

from pyfiji.ij1 import (byte_processor, fonts, ij as ij_module, image_plus,
                        overlay as overlay_module, roi as roi_module, roi_decoder,
                        text_roi)
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed

# ---------------------------------------------------------------------------
# The constants, CalibrationBar.java:25-36
# ---------------------------------------------------------------------------

#: `:25`. **Not 1.0**, and the excess is the whole of it: a `Line` overlay ROI at stroke
#: width exactly 1.0 is drawn by `Roi.getStroke`'s null arm rather than by the
#: `BasicStroke` path, and the ramp's 128 lines need the second. Reproduced as the literal.
STROKE_WIDTH = 1.0001

BAR_LENGTH = 128                                                # :26
BAR_THICKNESS = 12                                              # :27
XMARGIN = 10                                                    # :28
YMARGIN = 10                                                    # :29
WIN_HEIGHT = BAR_LENGTH                                         # :30

#: `:31`, and **read by nothing** — see the module docstring's list. Declared because its
#: absence would read as a transcription gap rather than as ij1's own dead constant.
BOX_PAD = 0

#: `:32`. The name every ROI of the bar is added under, and the key `Overlay.remove(String)`
#: (`Overlay.java:82-88`) matches on. `|` is not legal in a user-typed ROI name, which is
#: what keeps it from colliding with an overlay the user built.
CALIBRATION_BAR = "|CB|"

#: `:33`, a static, and its one reader is `drawBarAsOverlay:231`, where it sizes a histogram
#: nothing reads.
N_BINS = 256

COLORS = ("White", "Light Gray", "Dark Gray", "Black", "Red", "Green", "Blue",
          "Yellow", "None")                                     # :34
LOCATIONS = ("Upper Right", "Lower Right", "Lower Left", "Upper Left",
             "At Selection", "Separate Image")                  # :35

UPPER_RIGHT, LOWER_RIGHT, LOWER_LEFT = 0, 1, 2                  # :36
UPPER_LEFT, AT_SELECTION, SEPARATE_IMAGE = 3, 4, 5              # :36

#: `getColor`, `:393-412`, as the table it is written as a chain of `else if`. `None` is the
#: ninth entry and the only one that answers `null`; everything unrecognised answers white,
#: because `c` is initialised to `Color.white` at `:394` and no arm resets it.
AWT_COLORS = {
    COLORS[0]: (255, 255, 255),                                 # :394, the initialiser
    COLORS[1]: (192, 192, 192),                                 # :396, Color.lightGray
    COLORS[2]: (64, 64, 64),                                    # :398, Color.darkGray
    COLORS[3]: (0, 0, 0),                                       # :400, Color.black
    COLORS[4]: (255, 0, 0),                                     # :402, Color.red
    COLORS[5]: (0, 255, 0),                                     # :404, Color.green
    COLORS[6]: (0, 0, 255),                                     # :406, Color.blue
    COLORS[7]: (255, 255, 0),                                   # :408, Color.yellow
    COLORS[8]: None,                                            # :410
}


def get_color(color):
    """getColor, CalibrationBar.java:393-412.

    An unknown string is **white**, not an error and not `None`: `:394` initialises `c` and
    the chain has no `else`. That matters for the two fields nothing in the dialog can set —
    `boxOutlineColor` is `colors[8]` and `barOutlineColor` is `colors[3]` (`:80-81`) — and
    for a macro whose `fill=` names a colour ij1 does not have, which draws a white box
    rather than refusing.
    """
    return AWT_COLORS.get(color, AWT_COLORS[COLORS[0]])


# ---------------------------------------------------------------------------
# The nine remembered fields, CalibrationBar.java:38-46
# ---------------------------------------------------------------------------

#: The `s`-prefixed statics at `:38-46`, in one dict for `reset_statics` below.
#:
#: `showUnit` is **not** among them and is not a slip: `:74` declares it as an instance field
#: with no static behind it, so `Show unit` is the one checkbox of this dialog that does not
#: persist between clicks. `boldText` does persist (`sBoldText`, `:46`) and its checkbox sits
#: beside it in the same `addCheckboxGroup` call.
STATICS = {
    "s_fill_color": COLORS[0],                                  # :38
    "s_text_color": COLORS[3],                                  # :39
    "s_location": LOCATIONS[UPPER_RIGHT],                       # :40
    "s_zoom": 1.0,                                              # :41
    "s_num_labels": 5,                                          # :42
    "s_font_size": 12,                                          # :43
    "s_decimal_places": 0,                                      # :44
    "s_flatten": False,                                         # :45
    "s_bold_text": False,                                       # :46
}

_DEFAULT_STATICS = dict(STATICS)


def reset_statics() -> None:
    """Put the nine class statics back to their initialisers.

    A JVM-restart in one call, for tests. ij1 has no such method — the fields are written
    at `:214-222` and read at `:48-56`, and nothing resets them — so this exists for the
    same reason `scale_bar.reset_statics` did not have to: every test that builds a
    `CalibrationBar` inherits whatever the previous one left behind.
    """
    STATICS.update(_DEFAULT_STATICS)


# ---------------------------------------------------------------------------
# The two arithmetic seams, held out of the class so a test can read them
# ---------------------------------------------------------------------------

def max_text_width(widths):
    """`addText`'s accumulator, CalibrationBar.java:375-377, over the label widths.

    **Reproduced rather than simplified**, and the module docstring says why: ij1 compares a
    raw width against a maximum that has already had 5 added to it, so
    `max_text_width([50, 53])` is 55 where `max([50, 53]) + 5` is 58. `:376`'s `>` is the
    statement, and writing `max(widths) + 5` here would have made the transcription right
    and the port wrong.

    `[]` answers 0, which is `numLabels<=0` — reachable from a macro, since the dialog's
    live listener rejects `i<1` (`:452-453`) and the macro path never runs it.
    """
    out = 0
    for length in widths:
        if length > out:                                        # :376
            out = length + 5                                    # :377
    return out


def bottom_inset(location, inset_pad, zoom):
    """How far above the bottom edge `updateColorBar` puts the box, for the two lower arms.

    The module docstring's asymmetry as a value. `Lower Left` (`:172`) subtracts
    `(int)(insetPad*zoom)`; `Lower Right` (`:176`) subtracts `insetPad`. Every other
    placement — `:167`, `:170`, `:179` — spends `insetPad` unscaled, so `:172` is the one
    expression of six that scales it.

    Raises for any other location, because there is no third lower arm: `Upper Left`,
    `Upper Right`, `At Selection` and `Separate Image` all set y directly.
    """
    if location == LOCATIONS[LOWER_LEFT]:
        return int(inset_pad * zoom)                            # :172
    if location == LOCATIONS[LOWER_RIGHT]:
        return inset_pad                                        # :176
    raise ValueError(f"{location!r} is not one of the two lower placements")


def box_height(zoom):
    """`(int)(WIN_HEIGHT*zoom + 2*(int)(YMARGIN*zoom))`, `:247` and `:172`/`:176`.

    **Two truncations and not one**, and they are nested rather than sequential: the inner
    `(int)` is inside the doubled term, so the margin is floored before it is doubled. At
    `zoom=1.5` that is `128*1.5 + 2*15 = 222` where flooring the whole would give `2*15.0`
    as `30.0` anyway and flooring only at the end would give `2*22.5` — 173 against 171.
    Three sites spell it identically, so it is one function here.
    """
    return int(WIN_HEIGHT * zoom + 2 * int(YMARGIN * zoom))


def stats_is_dead():
    """The module docstring's headline as a value: what `drawBarAsOverlay:231` buys.

    Returns the tuple of names `CalibrationBar.java` produces from the statistics call and
    never reads — `("histogram", "hmin", "hmax")`. `tests/test_calibration_bar.py` §2 checks
    each of them against `build/ij1src` rather than against this tuple, so the tuple is the
    claim and the pinned tree is the oracle. Held as a function and not a constant so that
    the docstring travels with it.
    """
    return ("histogram", "hmin", "hmax")


# ---------------------------------------------------------------------------
# The refusal that was here, and the four sentences it went through
# ---------------------------------------------------------------------------
#
# `NOT_TRANSCRIBED` and `_refuse` were removed by
# [#636](https://github.com/aseeber/PyFiji/issues/636), which built `run:130-157`. The
# history is kept because the row's filing moved **four times** and each move was a
# different kind of event, which is worth more than the last sentence was:
#
# 1. `GenericDialog.addCheckboxGroup`, until [#378](https://github.com/aseeber/PyFiji/issues/378)
#    paid that widget for `Analyze > Tools > Scale Bar...`. Re-pointed by *measurement* and
#    not on the strength of the retirement: `show_dialog` was laid out with the widget built,
#    under both of `tests/test_profiler.py`'s live measurers, and it fit.
# 2. `ImagePlus.flatten`, which `run:132` calls, until
#    [#526](https://github.com/aseeber/PyFiji/issues/526) built it.
# 3. `ij.gui.TextRoi.drawText`, one statement **inside** the method the row had been waiting
#    on, because `:371` hangs a `TextRoi` per label on the overlay `:125` installs and
#    `ImageCanvas.java:418-419` forks that element out. #526 priced it in pixels (32 distinct
#    colours for `drawString` under `KEY_ANTIALIASING` ON against 2 with it off) and
#    [#629](https://github.com/aseeber/PyFiji/issues/629) paid the coverage into
#    `src/pyfiji/ij1/glyph_pixels_grey.txt` -- and the row still did not move, because
#    `roi.draw_roi` had no test for the subtype at all and drew the labels' **boxes**.
# 4. Nothing. #636 built `drawText`, found the fifth thing in the way (`addText:371`'s `y`
#    was a baseline and not a top edge -- see the note there) and the whole 21-key cell
#    reproduced on both specimens on the first drive.
#
# **Three of those four sentences were true when written and were each falsified by a
# landing that paid the thing they named.** What none of them could say is which statement
# was *first* in the way: #526 and #629 both pointed at the glyph and the glyph was never
# the only thing missing. `docs/wayfinder/non-image-windows.md` section 1's operational test
# -- a fall of a different size means a sentence was pointing at the wrong class -- passes on
# every one of them, because the class was right every time and the statement was not.

# ---------------------------------------------------------------------------
# CalibrationBar, CalibrationBar.java:24-511
# ---------------------------------------------------------------------------

class CalibrationBar:
    """CalibrationBar, `CalibrationBar.java:24-511`. A `PlugIn`, and one per click.

    The nine configurable fields are copied **out of the statics at construction**
    (`:48-56`) and back **into them at `:214-222`**, which is why `reset_statics` exists and
    why the two halves are at opposite ends of `showDialog`. Everything between them reads
    the instance copy, so a click that refuses at `:196` leaves all nine statics alone.
    """

    def __init__(self):
        self.fill_color = STATICS["s_fill_color"]               # :48
        self.text_color = STATICS["s_text_color"]               # :49
        self.location = STATICS["s_location"]                   # :50
        self.zoom = STATICS["s_zoom"]                           # :51
        self.num_labels = STATICS["s_num_labels"]               # :52
        self.font_size = STATICS["s_font_size"]                 # :53
        self.decimal_places = STATICS["s_decimal_places"]       # :54
        self.flatten = STATICS["s_flatten"]                     # :55
        self.bold_text = STATICS["s_bold_text"]                 # :56

        self.imp = None                                         # :58
        self.stats = None                                       # :61
        self.cal = None                                         # :62
        #: `:63`, written at `:234` and read by nothing — the module docstring's headline.
        #: Kept so the write has somewhere to land and so a test can assert it stays unread.
        self.histogram = None
        self.win_width = 0                                      # :71
        self.font_height = 0                                    # :73
        self.show_unit = False                                  # :74
        #: `:80-81`. Neither has a writer anywhere in the class, so the box outline is always
        #: `None` (`getColor("None")`) and the bar outline is always black.
        self.box_outline_color = COLORS[8]
        self.bar_outline_color = COLORS[3]
        self.inset_pad = 0                                      # :85
        self.decimal_places_changed = False                     # :86

    # -- run, :88-159 -------------------------------------------------------

    def run(self, arg=""):
        """run(String), CalibrationBar.java:88-159.

        The argument is never read — `:88`'s parameter is unused, and `IJ_Props.txt`'s
        `tools07` entry carries none, so `""` is the live path rather than a placeholder.

        ~~*"Stops at `show_dialog` below."*~~ — all seventy-two lines run as of
        [#636](https://github.com/aseeber/PyFiji/issues/636), both arms of `:127` included.
        `:105`'s `updateColorBar()` is where the bar is built and installed **before** the
        dialog is shown; ij1 takes it away again at `:119` on Cancel or `:153` on OK, and both
        are below `showDialog:200`, so the statement that removes what `:105` installs used to
        be on the far side of a refusal and is now simply further down.

        **Which arm a click takes is not the arm the cell records.** `IJ.isMacro()` forces
        `flatten = true` at `:106-107`, so `command-effects.tsv:372` was taken inside `:127`'s
        block and ends with a flattened copy shown; a user's default click has `sFlatten` false
        and `Upper Right` not `Separate Image`, falls past the whole block, and finishes with
        the overlay `:125` installed. Both are transcribed and only the first is graded.
        """
        self.imp = IJ.get_image()                               # :89
        # `:90-93`. `getCompositeMode()` is `IJ.COMPOSITE` only for a `CompositeImage` in
        # composite mode; PyFiji's `composite` flag is the same question (`image_plus.py`'s
        # `composite=` constructor argument), and `bit_depth == 24` is the RGB half.
        if self.imp.bit_depth() == 24 or self.imp.composite:    # :90
            IJ.error("Calibration Bar",
                     "RGB and composite images are not supported")   # :91
            return                                              # :92
        roi = self.imp.roi                                      # :94
        if roi is not None and roi.is_area():                   # :94
            self.location = LOCATIONS[AT_SELECTION]             # :95
        elif self.location == LOCATIONS[AT_SELECTION]:          # :96
            self.location = LOCATIONS[UPPER_RIGHT]              # :97
        # `:98-101`. `getCanvas()` is `null` on an image that has never been shown, and
        # `mag` is then 1.0 — so the automatic zoom is reachable only from a displayed,
        # zoomed-out canvas. See the module docstring for what it does to `:172`.
        canvas = self.imp.get_canvas()                          # :98
        mag = canvas.get_magnification() if canvas is not None else 1.0   # :99
        if self.zoom <= 1 and mag < 1:                          # :100
            self.zoom = 1.0 / mag                               # :101
        self.inset_pad = (self.imp.width + self.imp.height) // 100        # :102
        if self.inset_pad < 4:                                  # :103
            self.inset_pad = 4                                  # :104
        self.update_color_bar()                                 # :105
        if IJ.is_macro():                                       # :106
            # Nine assignments, and **`showUnit` and `boldText` are not among them**
            # (`:107-114`). Both are read out of the option string a few lines later
            # instead, so a macro that says `bold` gets bold and one that does not gets
            # whatever `sBoldText` held — which is the one remembered field a macro can
            # still inherit.
            self.flatten = True                                 # :107
            self.fill_color = COLORS[0]                         # :108
            self.text_color = COLORS[3]                         # :109
            self.location = LOCATIONS[UPPER_RIGHT]              # :110
            self.zoom = 1                                       # :111
            self.num_labels = 5                                 # :112
            self.font_size = 12                                 # :113
            self.decimal_places = 0                             # :114
        if not self.show_dialog():                              # :116
            # `:117-123`, the Cancel arm. Reached now that `show_dialog` is whole — it was
            # unreachable until [#378](https://github.com/aseeber/PyFiji/issues/378) built
            # the widget above `:200` — and it is still the **only** statement in ij1 that
            # pairs `remove(CALIBRATION_BAR)` with a cleared flag on an image that keeps its
            # overlay. See the module docstring.
            overlay = self.imp.overlay                          # :117
            if overlay is not None:                             # :118
                remove_named(overlay, CALIBRATION_BAR)          # :119
                # `:120` is `overlay.setIsCalibrationBar(false)`, which has nowhere to live
                # here and no reader in this port. Named in the module docstring.
                self.imp.draw()                                 # :121
            return                                              # :123
        # `:125`. The **second** `updateColorBar()`, and the first thing below the dialog.
        # `:105`'s built the bar with the statics; this one rebuilds it with whatever the
        # seven reads at `:203-209` replaced them with.
        self.update_color_bar()                                 # :125
        separate = self.location == LOCATIONS[SEPARATE_IMAGE]   # :126
        # `:127`. ~~**The gate this row stops behind.**~~ — paid by
        # [#636](https://github.com/aseeber/PyFiji/issues/636). Both its terms are false for
        # the shipped click — `sFlatten` is `False` (`:45`) so the `Overlay` checkbox arrives
        # ticked, and `Upper Right` is not `Separate Image` — so a default click falls past
        # the whole block and finishes with the overlay `:125` installed. Every arm *inside*
        # it flattens: `:132` for `flatten` and `:149` for `separate`, and ij1's own comment
        # on the second is *"ignore the 'overlay' checkbox"*.
        #
        # `IJ.isMacro()` is what makes that gate the measured one rather than the rare one:
        # `run:106-107` forces `flatten = true`, so `docs/wayfinder/command-effects.tsv:372`
        # — the only recorded cell this row has, on both specimens — is taken **inside** this
        # block and ends at `:132`. **A click takes the other arm**, which is why the two
        # halves are both transcribed and only one of them is graded: the user's default
        # leaves the bar as an overlay and never reaches here at all.
        if self.flatten or separate:                            # :127
            self.imp.delete_roi()                               # :128
            IJ.wait(100)                                        # :129
            imp2 = None                                         # :130
            if not separate:                                    # :131
                imp2 = self.imp.flatten()                       # :132
                imp2.set_title(self.imp.title + " with bar")    # :133
            overlay = self.imp.overlay                          # :135
            if overlay is not None:                             # :136
                if separate:                                    # :137
                    # `:138-151`. The bar's own ROIs, lifted off the image and flattened
                    # onto a fresh RGB canvas of their own. `:139`'s
                    # `overlay.setIsCalibrationBar(false)` is on the **original's** overlay
                    # and not the copy's, which is the same no-op this port names at `:120`.
                    overlay_sep = overlay_module.duplicate(overlay)      # :138
                    # `:140-144` walks the copy backwards and drops everything the bar did
                    # not put there. Backwards because it removes as it goes, which is the
                    # same reason `remove_named` below is a comprehension rather than a
                    # loop — and here it has to be one: ij1 removes by **identity** and a
                    # list of value objects removes the first one that compares equal, so
                    # two identical ramp lines would lose the wrong element.
                    overlay_sep[:] = [e for e in overlay_sep              # :140-143
                                      if e.name == CALIBRATION_BAR]      # :142
                    # `:145-146`. **The first surviving element decides the origin**, and
                    # that is the fill box at `:247` — `drawBarAsOverlay` adds it before
                    # anything else, so `get(0)` is the box and the translation puts its
                    # top-left at (0,0). An overlay whose first bar element were anything
                    # else would frame the image differently, and nothing in ij1 asserts it.
                    rx, ry, rw, rh = overlay_sep[0].bounds_rect()        # :145, getBounds
                    overlay_module.translate(overlay_sep, -rx, -ry)      # :146
                    imp_sep = IJ.create_image("CBar", "RGB", rw, rh, 1)  # :147
                    imp_sep.set_overlay(overlay_sep)                     # :148
                    # `:149` — ij1's own comment is *"ignore the 'overlay' checkbox"*: this
                    # arm flattens whatever the checkbox said, because a separate image of a
                    # bar is the bar's pixels and not a second overlay to carry around.
                    imp_sep = imp_sep.flatten()                          # :149
                    imp_sep.set_title("CBar")                            # :150
                    imp_sep.show()                                       # :151
                remove_named(overlay, CALIBRATION_BAR)          # :153
                self.imp.draw()                                 # :154
            if imp2 is not None:                                # :156
                imp2.show()                                     # :157

    # -- updateColorBar, :161-182 -------------------------------------------

    def update_color_bar(self):
        """updateColorBar, CalibrationBar.java:161-182 — the six placements.

        **The `At Selection` arm is guarded on the ROI and the location together** (`:163`),
        so a location of `At Selection` on an image with no selection falls through the
        whole chain and draws nothing at all — `updateAndDraw` at `:181` then runs over an
        unchanged overlay. `run:94-97` makes that unreachable from a click by rewriting the
        location, but `LiveDialog.itemStateChanged:495` sets it straight off the `Choice`
        with no such guard, so picking `At Selection` in the dialog on an unselected image
        is the gesture that reaches it.

        Two of the six call `calculate_width` first and four do not, which is not an
        oversight: only the two right-hand placements need the width before they can choose
        an x, and `calculate_width` is `draw_bar_as_overlay` re-entered with `(-1,-1)`.
        """
        roi = self.imp.roi                                      # :162
        if roi is not None and self.location == LOCATIONS[AT_SELECTION]:  # :163
            r = roi.bounds_rect()                               # :164
            self.draw_bar_as_overlay(self.imp, r[0], r[1])      # :165
        elif self.location == LOCATIONS[UPPER_LEFT]:            # :166
            self.draw_bar_as_overlay(self.imp, self.inset_pad, self.inset_pad)   # :167
        elif self.location == LOCATIONS[UPPER_RIGHT]:           # :168
            self.calculate_width()                              # :169
            self.draw_bar_as_overlay(
                self.imp, self.imp.width - self.inset_pad - self.win_width,
                self.inset_pad)                                 # :170
        elif self.location == LOCATIONS[LOWER_LEFT]:            # :171
            self.draw_bar_as_overlay(
                self.imp, self.inset_pad,
                self.imp.height - box_height(self.zoom)
                - bottom_inset(self.location, self.inset_pad, self.zoom))     # :172
        elif self.location == LOCATIONS[LOWER_RIGHT]:           # :173
            self.calculate_width()                              # :174
            self.draw_bar_as_overlay(
                self.imp, self.imp.width - self.win_width - self.inset_pad,
                self.imp.height - box_height(self.zoom)
                - bottom_inset(self.location, self.inset_pad, self.zoom))     # :175-176
        elif self.location == LOCATIONS[SEPARATE_IMAGE]:        # :178
            self.draw_bar_as_overlay(self.imp, self.inset_pad, self.inset_pad)  # :179
        self.imp.update_and_draw()                              # :181

    # -- showDialog, :184-225 -----------------------------------------------

    def show_dialog(self):
        """showDialog, CalibrationBar.java:184-225 — the whole method.

        **It stopped at `:196` until [#378](https://github.com/aseeber/PyFiji/issues/378)**,
        which built `GenericDialog.addCheckboxGroup` for `Analyze ▸ Tools ▸ Scale Bar...` and
        retired the name this row was filed under. What #354 could not know, and what that
        ticket measured, is that the widget was the *only* thing between here and the end of
        the method: the eleven `gd.` calls above `:196` were already built, and the ten
        `getNext*` readers and nine static writes below it are assignments. So the row moved
        down **twenty-nine statements** for one widget, and where it stops now is `run:132`.

        **`LiveDialog` is a `GenericDialog` subclass and the subclass is still the point**:
        ij1 builds one here (`:185`) so that every keystroke and every choice redraws the bar
        under the dialog. `generic_dialog.GenericDialog` has no listener seam to hang that
        on, so the plain class is built and `live_dialog_refresh` below carries what the
        listeners decide. That is a divergence in *when* the bar is drawn, not in what this
        method returns, and it is why building the widget did not make the row work.
        """
        gd = GenericDialog("Calibration Bar")                   # :185
        gd.add_choice("Location:", LOCATIONS, self.location)    # :186
        gd.add_choice("Fill color: ", COLORS, self.fill_color)  # :187
        gd.add_choice("Label color: ", COLORS, self.text_color)  # :188
        gd.add_numeric_field("Number of labels:", self.num_labels, 0)     # :189
        gd.add_numeric_field("Decimal places:", self.decimal_places, 0)   # :190
        gd.add_numeric_field("Font size:", self.font_size, 0)   # :191
        gd.add_numeric_field("Zoom factor:", self.zoom, 1)      # :192
        # `:193-194` — the three labels and their states, built here and passed at `:196`.
        # `states[1]` is `!flatten`, so the checkbox is `Overlay` and the field is its
        # negation; `:211` inverts it back.
        labels = ("Bold text", "Overlay", "Show unit")          # :193
        states = (self.bold_text, not self.flatten, self.show_unit)       # :194
        gd.set_insets(10, 30, 0)                                # :195
        # `:196`. Three labels in a **two-by-two** grid, so the last cell is empty — the
        # smallest of the five grids in the tree and the only one that does not fill.
        gd.add_checkbox_group(2, 2, labels, states)             # :196
        # `:197-199`. `getCheckboxes()` hands back the vector `addCheckboxGroup` filled, and
        # `elementAt(1)` is `Overlay` — an index into the grid's **fill order**, not a lookup
        # by label, which is why the empty fourth cell above it costs nothing here and would
        # have cost everything had the gap been in the middle.
        #
        # `setEnabled(false)` is the one statement of this dialog that disables a widget, and
        # it fires only for `Separate Image`, where the checkbox decides nothing anyway:
        # `run:126`'s `separate` takes the same arm as `flatten` and `:148`'s `impSep.flatten()`
        # runs whatever the box says — ij1's own comment on that line is *"ignore the 'overlay'
        # checkbox"*. So the disabling is honest rather than defensive.
        overlay_box = gd.get_checkboxes()[1]                    # :197
        if self.location == LOCATIONS[SEPARATE_IMAGE]:          # :198
            overlay_box.enabled = False                         # :199
        gd.show_dialog()                                        # :200
        if gd.was_canceled:                                     # :201
            return False                                        # :202
        self.location = gd.get_next_choice()                    # :203
        self.fill_color = gd.get_next_choice()                  # :204
        self.text_color = gd.get_next_choice()                  # :205
        self.num_labels = image_plus.java_int_cast(gd.get_next_number())        # :206
        self.decimal_places = image_plus.java_int_cast(gd.get_next_number())    # :207
        self.font_size = image_plus.java_int_cast(gd.get_next_number())         # :208
        self.zoom = gd.get_next_number()                        # :209
        self.bold_text = gd.get_next_boolean()                  # :210
        # `:211`. The checkbox is `Overlay` and the field is `flatten`, so the read is
        # negated — the same inversion `:194` wrote going in.
        self.flatten = not gd.get_next_boolean()                # :211
        self.show_unit = gd.get_next_boolean()                  # :212
        # `:213-223`. Nine statics written, and `showUnit` is **not** among them although it
        # was just read — see `STATICS`' note. A macro writes none of the nine, so a macro
        # run leaves every remembered setting of this dialog where it found it.
        if not IJ.is_macro():                                   # :213
            STATICS["s_flatten"] = self.flatten                 # :214
            STATICS["s_fill_color"] = self.fill_color           # :215
            STATICS["s_text_color"] = self.text_color           # :216
            STATICS["s_location"] = self.location               # :217
            STATICS["s_zoom"] = self.zoom                       # :218
            STATICS["s_num_labels"] = self.num_labels           # :219
            STATICS["s_font_size"] = self.font_size             # :220
            STATICS["s_decimal_places"] = self.decimal_places   # :221
            STATICS["s_bold_text"] = self.bold_text             # :222
        return True                                             # :224

    # -- drawBarAsOverlay, :227-266 -----------------------------------------

    def draw_bar_as_overlay(self, imp, x, y):
        """drawBarAsOverlay, CalibrationBar.java:227-266.

        Returns the overlay it installed, or `None` on the width-only call — `:243-244`'s
        `if (x==-1 && y==-1) return;`, which is how `calculate_width` gets a `win_width`
        without drawing. That early return is **after** the statistics, after the
        `remove(CALIBRATION_BAR)` at `:240` and after `win_width` is assigned, so the
        width-only call is not free: it empties the live overlay of any bar already in it
        and churns the selection. The module docstring prices that.

        `overlay` is the image's own list, mutated in place at `:240` and re-installed at
        `:265`; an image with no overlay gets a new list at `:238` which the width-only call
        then throws away.
        """
        roi = imp.roi                                           # :228
        if roi is not None:                                     # :229
            imp.delete_roi()                                    # :230
        # `:231`. The two locals this buys are dead — see the module docstring. Taken
        # anyway, because the selection delete/restore around it is observable state.
        self.stats = statistics_of(imp)                         # :231
        if roi is not None:                                     # :232
            imp.roi = roi                                       # :233
        self.histogram = self.stats.histogram                   # :234
        self.cal = imp.calibration                              # :235
        overlay = imp.overlay                                   # :236
        if overlay is None:                                     # :237
            overlay = []                                        # :238
        else:
            remove_named(overlay, CALIBRATION_BAR)              # :240
        max_text_width_px = self.add_text(None, 0, 0)           # :241
        self.win_width = (int(XMARGIN * self.zoom) + 5
                          + int(BAR_THICKNESS * self.zoom) + max_text_width_px
                          + int((XMARGIN // 2) * self.zoom))    # :242
        if x == -1 and y == -1:                                 # :243
            return None                                         # :244
        c = get_color(self.fill_color)                          # :245
        if c is not None:                                       # :246
            r = roi_module.Roi(x, y, self.win_width, box_height(self.zoom))   # :247
            r.fill_color = c                                    # :248
            add_named(overlay, r, CALIBRATION_BAR)              # :249
        x_offset = x                                            # :251
        y_offset = y                                            # :252
        if self.decimal_places == -1:                           # :253
            # **After `:241`**, which measured the widths with `IJ.d2s(d, -1)`. The module
            # docstring's bullet on `Analyzer.getPrecision at :254` prices that:
            # *"Measured with one format, drawn with another."*
            #
            # **Imported here and not at the top of the file**, which is a rule of this
            # package and not a style: `ij1/analyzer.py` reads `measurements` and
            # `precision` at *import* time, and `Executer`'s walk imports every module that
            # declares a row — so a module-level import here serves both keys from their
            # defaults before `prefs.load()` can run, and ij1's ordering guarantee
            # (`ImageJ.java:160`, `prefs.PrefsLoadedTooLate`) is broken for the whole
            # application by one unused name. `statistics_of` below defers
            # `image_statistics` for symmetry rather than necessity.
            from pyfiji.ij1 import analyzer
            self.decimal_places = analyzer.get_precision()      # :254
        x = int(XMARGIN * self.zoom) + x_offset                 # :255
        y = int(YMARGIN * self.zoom) + y_offset                 # :256
        self.add_vertical_color_bar(overlay, x, y,
                                    int(BAR_THICKNESS * self.zoom),
                                    int(BAR_LENGTH * self.zoom))          # :257
        self.add_text(overlay, x + int(BAR_THICKNESS * self.zoom), y)     # :258
        # `:259` is `c = getColor(boxOutlineColor);` — an assignment whose value is never
        # read again, over a field (`:80`) that is always `"None"`. Dead twice over, and
        # transcribed as the read it is so the tree and this file agree on it.
        get_color(self.box_outline_color)                       # :259
        # `:260` is `overlay.setIsCalibrationBar(true)`. See the module docstring: three
        # writers in ij1, one reader, and the reader is in a window this port refuses at.
        # `:261-264`'s composite arm is unreachable — `run:90` returns on a composite.
        imp.set_overlay(overlay)                                # :265
        return overlay

    # -- addVerticalColorBar, :268-323 --------------------------------------

    def add_vertical_color_bar(self, overlay, x, y, thickness, length):
        """addVerticalColorBar, CalibrationBar.java:268-323 — the ramp and its outline.

        **The colour table is `getCurrentColorModel`, not `getColorModel`** (`:273`), so for
        an 8-bit image it is the table `ByteProcessor.setMinAndMax` has already stretched
        over the display range (`ImageProcessor.java:178-182` against `:161-166`). The
        `ByteProcessor` arm at `:297-304` then indexes that stretched table over `min..max`
        — which is the stretch read backwards, and the two compose to the base LUT. It looks
        like a double application and is not.

        **The divisor is the length and the last index is length-1** (`:306`), so the top
        row of the bar is one LUT step short of the entry the top label's value maps to. At
        `zoom=1` on a 256-entry table the step is 2 and the top row is entry 254. The bottom
        row is exactly `start`, so the error is at one end only.

        `:307-308` clamps against `mapSize` and **not** against `max`, so a `ByteProcessor`
        with a narrow display range can be sampled above its own maximum: at `min=100,
        max=110` the top row is index 111.
        """
        width = thickness                                       # :269
        height = length                                         # :270
        cm = current_color_model(self.imp)                      # :273-293
        map_size = len(cm)                                      # :276, :284
        colors = float(map_size)                                # :294
        start = 0                                               # :295
        ip_orig = self.imp.processor()                          # :296
        if ip_orig.bit_depth == 8:                              # :297
            lo, hi = ip_orig.range()                            # :298, :300
            lo = int(lo)                                        # :298, the (int) cast
            hi = int(hi)                                        # :300
            if lo < 0:                                          # :299
                lo = 0
            if hi > 255:                                        # :301
                hi = 255
            colors = float(hi - lo + 1)                         # :302
            start = lo                                          # :303
        span = BAR_LENGTH * self.zoom
        for i in range(int(span)):                              # :305
            i_map = start + java_round(i * colors / span)       # :306
            if i_map >= map_size:                               # :307
                i_map = map_size - 1                            # :308
            j = int(span) - i - 1                               # :309
            line = roi_module.Roi(x, j + y, thickness, 0,
                                  type=roi_module.LINE,
                                  bounds=(float(x), float(j + y),
                                          float(thickness + x), float(j + y)))   # :310
            line.stroke_color = tuple(int(v) for v in cm[i_map])              # :311
            line.set_stroke_width(STROKE_WIDTH)                 # :312
            add_named(overlay, line, CALIBRATION_BAR)           # :313
        c = get_color(self.bar_outline_color)                   # :316
        if c is not None:                                       # :317
            r = roi_module.Roi(x, y, width, height)             # :318
            r.stroke_color = c                                  # :319
            r.set_stroke_width(1.0)                             # :320
            add_named(overlay, r, CALIBRATION_BAR)              # :321

    # -- addText, :325-380 --------------------------------------------------

    def add_text(self, overlay, x, y):
        """addText, CalibrationBar.java:325-380 — the labels, and the width of the box.

        Called twice per draw. With `overlay=None` (`:241`) it only measures, which is what
        `:370`'s `if (overlay!=null)` decides; with an overlay (`:258`) it also builds the
        label ROIs. Both passes return the same number, so the measuring pass is the one
        that matters and the second one's return value is discarded.

        Returns 0 when the label colour is `None` (`:328-329`), which is the one input that
        makes `win_width` `XMARGIN + 5 + BAR_THICKNESS + XMARGIN/2` with no text term.

        **`hmin` and `hmax` are computed at `:330-331` and read by nothing**; they are the
        only readers of `stats`, and the module docstring is the account of that. Kept as
        locals here for the same reason `BOX_PAD` is kept: their absence would read as a
        transcription gap rather than as ij1's own dead code.

        **`decimalPlaces` is mutated inside the loop** (`:366-367`) on a calibrated image
        whose calibrated extremes are not integers, and the mutation survives the method, the
        draw, and — on a non-macro click — `:221`'s write into `sDecimalPlaces`. So opening
        this dialog once on a calibrated image changes the remembered `Decimal places` from 0
        to 2 for every later image, and the guard's `decimalPlaces==0` term means nothing ever
        changes it back.
        """
        c = get_color(self.text_color)                          # :327
        if c is None:                                           # :328
            return 0                                            # :329
        # `:330-331`. Dead, and deliberately kept — see the docstring above.
        _hmin = self.cal.get_c_value(self.stats.hist_min)       # :330
        _hmax = self.cal.get_c_value(self.stats.hist_max)       # :331
        del _hmin, _hmax
        bar_step = float(BAR_LENGTH * self.zoom)                # :332
        if self.num_labels > 2:                                 # :333
            bar_step /= (self.num_labels - 1)                   # :334

        style = "BOLD" if self.bold_text else "PLAIN"           # :336
        if self.font_size < 9:                                  # :338
            size = 9                                            # :339
        else:
            size = int(self.font_size * self.zoom)              # :341
        max_length = 0                                          # :342
        self.font_height = fonts.java_font_metrics(size)[3]     # :344-345

        widths = []
        for i in range(self.num_labels):                        # :347
            # `:348` declares `double yLabelD` and nothing reads it — the fourth dead name
            # in this file. Not transcribed as a variable because Python has no way to
            # declare one and drop it; named here instead.
            y_label = java_round(y + BAR_LENGTH * self.zoom
                                 - i * bar_step - 1)            # :349
            cal = self.imp.calibration                          # :350
            s = ""                                              # :351
            if self.show_unit:                                  # :352
                s = cal.value_unit                              # :353
            ip_orig = self.imp.processor()                      # :354
            lo, hi = ip_orig.range()                            # :355-356
            if ip_orig.bit_depth == 8:                          # :357
                if lo < 0:                                      # :358
                    lo = 0
                if hi > 255:                                    # :359
                    hi = 255
            # `:361`. **Divides by `numLabels-1`**, so `numLabels==1` is a division by zero;
            # Java answers `Infinity` for a non-zero numerator and `NaN` for `max==min`, and
            # `IJ.d2s` prints those rather than raising. The dialog's live listener rejects
            # `i<1` (`:452-453`) but accepts 1, and a macro can send it.
            gray_label = lo + java_div(hi - lo, self.num_labels - 1) * i      # :361
            if cal.calibrated():                                # :362
                gray_label = cal.get_c_value(gray_label)        # :363
                cmin = cal.get_c_value(lo)                      # :364
                cmax = cal.get_c_value(hi)                      # :365
                if (not self.decimal_places_changed and self.decimal_places == 0
                        and (int(cmax) != cmax or int(cmin) != cmin)):        # :366
                    self.decimal_places = 2                     # :367
            to_display = self.d2s(gray_label) + " " + s         # :369
            i_length = string_width(to_display, size, style)    # :375
            widths.append(i_length)
            if overlay is not None:                             # :370
                # `:371`. ~~*"`TextRoi(text, x, y, font)` puts the box's **top-left** at the
                # point, which is why the half font height is added."*~~ — **it does not**,
                # and this was wrong from #354 until
                # [#636](https://github.com/aseeber/PyFiji/issues/636). That overload is
                # `TextRoi.java:48-58`, the one constructor of six that subtracts
                # `metrics.getAscent()` from the `y` that `updateBounds` returned, so the
                # argument is a **baseline**: the label's box starts 13 px above it at size
                # 12 and the glyphs sit on the tick rather than hanging a line below it.
                # `text_roi.box_from_baseline` is that statement, and
                # `about_box.text_roi_bounds` had transcribed the same constructor
                # correctly for `AboutBox.java:70` the whole time — the right answer was in
                # the tree, unread, which is #629's own lesson in a second shape. No
                # reference could have caught it: every one of them reads `getBounds`, and
                # both readings give the same width and height.
                box = text_roi.box_from_baseline(
                    x + 5, y_label + self.font_height // 2,
                    to_display, size, style=style)
                # The string, the face and the two drawing flags, which `TextRoi`'s `init`
                # sets (`:98-110`) and which `drawText` reads back. They were dropped here
                # until #636, on a reading of ADR 0007 §6 that was one ticket stale: #378
                # added `Roi.text`/`text_font` for `ScaleBar`, so there has been somewhere
                # to put them since, and a label whose string was thrown away is a label
                # nothing can draw.
                label = roi_module.Roi(*box, type=roi_module.RECTANGLE,
                                       subtype=roi_decoder.SUBTYPE_TEXT,
                                       text=to_display,         # :371, theText
                                       text_font=(text_roi.DEFAULT_FAMILY, style, size),
                                       anti_alias=text_roi.is_antialiased())   # :108
                label.stroke_color = c                          # :372
                add_named(overlay, label, CALIBRATION_BAR)      # :373
            if i_length > max_length:                           # :376
                max_length = i_length + 5                       # :377
        # Asserted rather than assumed: the accumulator above *is* `max_text_width`.
        assert max_length == max_text_width(widths)
        return max_length                                       # :379

    # -- the four small ones, :382-423 --------------------------------------

    def d2s(self, d):
        """d2s, CalibrationBar.java:382-384 — `IJ.d2s(d, decimalPlaces)`.

        A method and not a call so that the mutation at `:367` is read at print time rather
        than captured at loop entry.
        """
        return ij_module.d2s(d, self.decimal_places)            # :383

    def get_font_height(self):
        """getFontHeight, CalibrationBar.java:386-391 — **and it has no caller**.

        Kept because it is not a copy of the live path: `addText:338-341` floors the size at
        9 and this does not, so the two disagree for `fontSize < 9`. `font_height` is
        maintained by `add_text` instead, at `:345`.
        """
        style = "BOLD" if self.bold_text else "PLAIN"           # :387
        return fonts.java_font_metrics(int(self.font_size * self.zoom))[3]    # :388-390

    def calculate_width(self):
        """calculateWidth, CalibrationBar.java:414-416 — `drawBarAsOverlay(imp, -1, -1)`.

        A name for a sentinel. Every side effect of a real draw happens except the drawing:
        see `draw_bar_as_overlay`'s docstring for what `:243`'s early return is above.
        """
        self.draw_bar_as_overlay(self.imp, -1, -1)              # :415


# ---------------------------------------------------------------------------
# LiveDialog, CalibrationBar.java:425-509
# ---------------------------------------------------------------------------

#: The four numeric fields `LiveDialog.textValueChanged` watches, in `numberField` order —
#: `:434-437` reads the names off the first four text fields and `:449-487` is a chain over
#: them. The guard is the value: a field whose new text fails it returns without redrawing,
#: so the bar keeps the last value that passed.
LIVE_FIELDS = ("num_labels", "decimal_places", "font_size", "zoom")


def live_dialog_refresh(field, text):
    """`LiveDialog.textValueChanged`, CalibrationBar.java:431-492, as one decision.

    Returns `(field, value)` for a keystroke that redraws the bar, or `None` for one that
    returns early. The four guards are `:452`, `:460`, `:470` and `:481`, and **they are not
    the same guard**: three reject `<1`, `<0` and `<1` on integers, and the fourth rejects
    `<=0` on a double.

    **`:480` is `getValue("0" + value)`**, which is the only one of the four that prepends
    anything — so a `Zoom factor:` field holding `.5` parses as `0.5` where the three integer
    fields reading `.5` would fail. A partially typed `-` parses as `0-`, which fails, so the
    field cannot be emptied into a negative zoom mid-keystroke.

    An empty field returns at `:443-444` before any of the four, which is what lets a user
    clear a field and type a new number without the bar redrawing at zero.
    """
    if text == "":                                              # :443
        return None                                             # :444
    if field not in LIVE_FIELDS:
        raise ValueError(f"{field!r} is not one of LiveDialog's four fields")
    if field == "zoom":                                         # :478
        try:
            d = float("0" + text)                               # :480
        except ValueError:
            return None
        if d <= 0:                                              # :481
            return None                                         # :482
        return field, d                                         # :485
    try:
        i = int(float(text))                                    # :451, :459, :469
    except ValueError:
        return None
    floor = 0 if field == "decimal_places" else 1               # :452, :460, :470
    if i < floor:
        return None                                             # :453, :461, :471
    return field, i                                             # :456, :464, :474


# ---------------------------------------------------------------------------
# The four helpers ij1 gets from classes this port models differently
# ---------------------------------------------------------------------------

def add_named(overlay, roi, name):
    """`Overlay.add(Roi, String)`, `Overlay.java:43-46` — `roi.setName(name); add(roi)`.

    A function over a list because ADR 0007 §6 makes an overlay one; `ij1/overlay.py`'s
    header is where that is argued. The `null` guard is `Overlay.add(Roi)`'s (`:37-39`) and
    not this overload's, so a `None` is dropped here after `setName` would have thrown in
    ij1 — a difference that no caller in this file can reach, since every ROI it adds is one
    it has just constructed.
    """
    roi.name = name                                             # :44
    if roi is not None:                                         # :38
        overlay.append(roi)                                     # :39


def remove_named(overlay, name):
    """`Overlay.remove(String)`, `Overlay.java:81-88` — every ROI with that name.

    Backwards over the indices in ij1 because it removes while it walks; a list
    comprehension is the same answer and says so. `name==null` returns at `:83`.
    """
    if name is None:                                            # :83
        return
    overlay[:] = [r for r in overlay if r.name != name]         # :84-87


def current_color_model(imp):
    """`ImageProcessor.getCurrentColorModel`, `ImageProcessor.java:178-182`.

    **The stretched table, not the base one**, which is the distinction that method exists
    for: `getColorModel` (`:163-167`) answers `baseCM` where this answers `cm`, and for a
    `ByteProcessor` `setMinAndMax` has replaced `cm` with the base table read through
    `byte_processor.ramp` (`ByteProcessor.java:449-470`). PyFiji stores the base palette and
    the range separately, so the composition is done here rather than cached.

    Only 8-bit composes: `ShortProcessor.setMinAndMax` does not touch the colour model — the
    display range is applied when the 8-bit image is created — so 16- and 32-bit answer the
    palette unchanged, which is what `addVerticalColorBar`'s `else` arm at `:283-293`
    assumes when it takes `mapSize` from the model and `start` from zero.
    """
    ip = imp.processor()
    palette = imp.color_model.palette
    if ip.bit_depth != 8:
        return palette
    lo, hi = ip.range()
    return palette[byte_processor.ramp(lo, hi)]


def statistics_of(imp):
    """`ImagePlus.getStatistics(int, int)`, `ImagePlus.java`'s two-argument overload.

    `Measurements.MIN_MAX` with `nBins=256`. `image_statistics.get_statistics` takes the
    processor and the calibration where ij1's takes neither, because ij1 reads them off
    `this`.

    The bin count is passed nowhere: `image_statistics` builds a 256-bin histogram for the
    integer types by construction, and the only caller of this function reads neither the
    histogram nor `histMin`/`histMax` for anything that survives. See the module docstring.
    """
    from pyfiji.ij1 import image_statistics
    return image_statistics.get_statistics(imp.processor(), image_statistics.MIN_MAX,
                                           cal=imp.calibration)


def string_width(text, size, style="PLAIN", family="SansSerif"):
    """`FontMetrics.stringWidth`, `FontDesignMetrics.java:459-486` — the **rounded** sum.

    `addText:375` is the one caller in this file, and it is not
    `fonts.java_string_bounds_width`: that one is `TextRoi.stringWidth`'s unrounded double
    (`TextRoi.java:544-547`), and `fonts`' own docstring separates the two. This is
    `(int)(0.5 + width)` over the same measured advances.

    Returns `None` for an unmeasured `(family, style, size)`, which is `fonts.advances`'
    contract and this row's route to `an unmeasured Java2D advance`: `addText:341` builds the
    face at `(int)(fontSize*zoom)`, so a zoom of 2 at the default font size asks for 24 —
    which `font_advances.txt` has — and a zoom of 1.7 asks for 20, which it also has, but
    `fontSize=11, zoom=3` asks for 33, which it has not.
    """
    total = fonts.java_string_bounds_width(text, size, style, family)
    return None if total is None else int(0.5 + total)


def java_round(x) -> int:
    """`Math.round(double)` — floor(x + 0.5), which is **not** Python's `round`.

    `image_plus.java_round` is the same function and this is not a second copy of it: that
    one returns a `long` for the whole port and is imported wherever the shape is needed.
    Named here only because `addVerticalColorBar:306` and `addText:349` both cast the result
    to `int` immediately, and the cast is a second operation worth keeping visible.
    """
    from pyfiji.ij1.image_plus import java_round_to_int
    return java_round_to_int(x)


def java_div(numerator, denominator):
    """Java's `/` on two doubles, which answers an infinity rather than raising.

    `addText:361` divides by `numLabels-1` and the dialog admits `numLabels==1`. Java gives
    `Infinity`, `-Infinity` or `NaN`; Python raises `ZeroDivisionError`. Transcribed as the
    behaviour and not as the operator, for `scale_bar._jdiv`'s reason one class along: a
    transcription that raised where ij1 printed `Infinity` would be a different program on an
    input a macro can send.
    """
    if denominator == 0:
        if numerator == 0:
            return float("nan")
        return float("inf") if numerator > 0 else float("-inf")
    return numerator / denominator


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one row. ~~**`MENU_GAPS` rather than `MENU_ROWS`**~~ until
#: [#636](https://github.com/aseeber/PyFiji/issues/636): #141's rule is that a label in
#: `MENU_ROWS` with a reachable `NotTranscribed` is a row whose *measured* arm runs, and this
#: row's measured arm is the flatten at `:132` — thirty lines below the widget `run` stopped
#: at. That arm runs now, so the row crosses, and the rule is what decided the crossing
#: rather than the absence of raises: `run` still reaches two, and neither is on the measured
#: arm. `show_dialog`'s `:196` widget is built (#378) and the `Separate Image` arm at
#: `:137-151` is transcribed whole, so what is left refusing below this line is
#: `text_roi.draw_text`'s rotation and its `CENTER`/`RIGHT` measurement — a `Calibration Bar`
#: label is `LEFT` at `TextRoi.java:31`'s instance default and carries no angle, so a click
#: reaches neither.
MENU_ROWS = {"Calibration Bar...": ""}                          # tools07
MENU_COMMAND = CalibrationBar
