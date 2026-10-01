"""TRANSCRIPTION — ij/plugin/filter/Analyzer.java, the accumulator and not the measurement.

The process-wide `ResultsTable` every measuring command in ij1 writes into, its two
preferences, and the two of this class's four menu arms that only move that table. The
measurement itself, and the dialog that chooses which numbers it takes, are declined by
name at the bottom of this header.

WHAT [#327](https://github.com/aseeber/PyFiji/issues/327) FOUND: FOUR ARMS, FOUR DIFFERENT
FLOORS, AND THE TABLE IS NOT ONE OF THEM
==========================================================================================

`setup` is a four-way branch on one string (`Analyzer.java:91-108`) and the four arms are
usually read as one command with options. They are not — they stop in four different
places, and the split is not where a reader of the class would draw it:

    "set"    doSetDialog        :149      GenericDialog.addCheckboxGroup     refuses
    "sum"    summarize          :888      the accumulator alone              runs
    "clear"  resetCounter       :938      the accumulator alone              runs
    ""       measure -> run     :258      ResultsTable.setDefaultHeadings    refuses

**`ij.measure.ResultsTable` is what two of them need and PyFiji has had it since
[#96](https://github.com/aseeber/PyFiji/issues/96)** ([`results_table.py`](results_table.py),
1128 lines of it). So the two rows that only move the table run here on the day this class
arrives, and the ticket that looked like *five rows behind a statistics engine* is two rows
behind nothing at all.

**And the refusing pair do not share a floor either.** ~~`Set Measurements...` is stopped by
a widget — `addCheckboxGroup`~~, which #378 built and which #324's successors then re-aimed
at the dialog's layout; [#502](https://github.com/aseeber/PyFiji/issues/502) measured both
readings against the arm the reference took and neither survives. `doSetDialog` is one
`_refuse` line here, every other call in it is a method `ij1/generic_dialog.py` already has
— `setInsets`, `addChoice`, `addNumericField`, `addHelp` and the three `getNext*` readers —
and the layout is a wall in front of a *click* that the macro arm returns above. So the row
is **an unbuilt arm of this class** and is a `MENU_ROWS` label outside `BUILT_LABELS`.
`Measure` is stopped one level below that, in the table itself, and **not** by the
statistics engine a reading of the class from the top would price it at — it is the one of
the two that is still a mechanism.

MEASURE STOPS TWO METHODS ABOVE `ImageStatistics`, IN A LINE `results_table.py` PREDICTED
=========================================================================================

`measure()`'s first statement is `rt.getColumnHeading(ResultsTable.LAST_HEADING)`
(`:259`), and when that is null it calls `reset()`, which calls `rt.setDefaultHeadings()`
(`:306-307`). `setDefaultHeadings` writes thirty-eight heading strings into slots 0-37 of a
table that has **no columns** (`ResultsTable.java:859-862`), so that `saveResults` can then
write through the *indexed* value door — `rt.addValue(ResultsTable.AREA, stats.area)` and
twenty-three more like it (`:556-704`).

PyFiji's table is dense: `_headings` is parallel to `_columns` and every door appends, so a
heading with no column cannot exist. That is a decision `results_table.py` took and
defended, and its header named the day it would end:

    **`addValue(int,double)` and `setHeading`, the two doors that can leave a column
    *hole*.** ... The day a caller needs the indexed write, this is where the sparse model
    goes.

This is that caller. `ij.process.ImageStatistics` — which PyFiji has no line of, and which
three other tickets name — is the **second** gate behind this row, not the first, and the
refusal says so.

THE ONE LINE THAT WAS ALREADY WRONG, AND ONLY THIS CLASS COULD SHOW IT
=====================================================================

`ResultsTable.showRowNumbers(false)` **beeps and refuses** when the table is the
process-wide one (`ResultsTable.java:888-892`). `results_table.py` transcribed the setter
without that guard and said why: *"PyFiji has neither that table nor a status bar on this
path, so the guard has nothing to test and is named rather than written."* Half of that
was true — PyFiji has a status bar — and the other half stops being true here. The guard
is written now, `get_results_table()` is what it tests against, and a caller that turns row
numbers off on the system table gets ij1's beep instead of ij1's field write.

That is the second claim this ticket retired. The first is `prefs.PRECISION`'s
*"PyFiji has no `Analyzer` — so this key IS that initialiser"*: it is that initialiser's
**input** now, `precision` below is the field, and `prefs.MEASUREMENTS` is its sibling at
`Analyzer.java:40` that no registry entry had.

THE MEASURED CELL FOR `Clear Results` TOOK AN ARM A CLICK CANNOT
===============================================================

`docs/wayfinder/command-effects.tsv` records `Clear Results` as `OK`, `rt=2>0`, on both
specimens. It got there because `resetCounter`'s save prompt has six conjuncts
(`:945`) and the harness falsified one of them: `tools/command_effects.js:2345` names its
thread `Run$_cef` and drives `IJ.run(label, options)` with a non-empty options string, so
`IJ.macroRunning()` is true — which makes `setup`'s `clear` arm clear `unsavedMeasurements`
outright (`:102-103`) *and* makes `resetCounter`'s own `macro` term true (`:943`).

A click takes neither. On a real desktop with two measurements in the Results window,
`Analyze > Clear Results` asks *"Save 2 measurements?"* in a `YesNoCancelDialog` and can be
cancelled — the row can **fail**, and the reference cannot see that.

PyFiji reaches the same outcome the reference recorded and reaches it a third way: the
prompt's `lineCount>0` conjunct reads a `TextPanel` that does not exist here, so it is 0,
and `IJ.getInstance()!=null` is false for the same reason `ij1/commands.py` gives about
`File > Quit`. **Three different reasons, one outcome, and only one of the three is
PyFiji's shortfall** — which is why this row ships built and its unreachable arm is named
below rather than stubbed.

`Summarize`'S STATISTICS ARE ij1'S OWN AND ONE OF THEM IS A SAMPLE SD
====================================================================

`summarize()` (`:888-927`) appends four rows labelled `Mean`, `SD`, `Min`, `Max` and fills
every column but the label one. The SD is

    Math.sqrt((sum2[col]-sum[col]*sum[col]/n)/(n-1))

— the **naive one-pass form** and the **sample** divisor, so it is `n-1` and not `n`, and
it recomputes from the accumulated square rather than from the mean. A table of two rows
therefore divides by one, and a table of *one* row never reaches this method at all
(`:892-893` returns for `n<2`).

`first` is `1` when the table has a label column and `0` otherwise (`:898`), so summarizing
a table that has never been labelled and one that has differ by a column — and the four
`setLabel` calls this method makes *create* that column, which is why the reference's
`rthead` goes ` ,X,Y` to ` ,Label,X,Y` across this one row.

`clearSummary` (`:726-732`) is the inverse and is **not** reached from any of this class's
menu rows: its callers are `saveResults`, `measurePoint`, `measureAngle` and `setOptions`,
all four inside the refusing pair. It is transcribed anyway, because `summarize`'s own
first line is the same test written the other way round (`:889`) and a reader comparing
them needs both.

NOT TRANSCRIBED, each named rather than dropped
===============================================

  * **`measure`, `saveResults`, `measurePoint`, `measureAngle`, `measureLength`,
    `savePoints`, `getFileName` and `getArea`** (`:258-809`) — the measuring half, behind
    `NOT_TRANSCRIBED["measure"]`'s floor and then `ij.process.ImageStatistics`. `Roi`'s
    `getLength`, `getFeretValues` and `getConvexHull`, `ij.process.EllipseFitter` and
    `ij.gui.ProfilePlot` are all below that again; `oval_mask.py` already names the first
    three.
  * **`doSetDialog` and `setOptions`** (`:149-255`) — behind
    `NOT_TRANSCRIBED["set"]`'s widget. `setOptions` is only ever called from that dialog,
    so it has no second door.
  * **`displayResults` and `updateHeadings`** (`:845-870`) — `IJ.setColumnHeadings`,
    `IJ.getTextPanel` and `IJ.write`, which is the `ij.text.TextPanel` PyFiji does not
    have. **`IJ.write` is the one call in this class that *creates* the Results window
    rather than refreshing it** (`IJ.java:539-546`), which is exactly why `Measure` could
    not have shipped as a row that quietly fills a table nobody can see.
  * **`addRoiToOverlay`** (`:119-147`) — reached only when the `ADD_TO_OVERLAY` bit is set,
    which only `doSetDialog` sets, and it ends in `Overlay.drawLabels`/`drawNames`/
    `drawBackgrounds`, three flags `ij1/overlay.py` **declines** under its own *WHAT IS NOT
    HERE* and `ui/canvas.py` could not paint if it had them. (*Carries* until
    [#318](https://github.com/aseeber/PyFiji/issues/318), which read the sentence while
    refusing the one row that writes the three, and found the second clause right and the
    first exactly backwards — `ij1/overlay_labels.py` is the refusal and ADR 0007 §6 is why.)
  * **`IJ.register(Analyzer.class)`** (`:94`) — ij1's class-unloading guard. PyFiji's
    modules are imported once and never discarded, so there is nothing to register.
  * **`getRedirectStats` and `getRedirectImageOrStack`** (`:332-378`) — the redirect
    fields are here because `doSetDialog` writes them and `isRedirectImage` is public API
    two other classes read, but the two methods that *use* a redirect are behind the same
    `ImageStatistics` the measuring half is.
  * **The save prompt inside `resetCounter`** (`:945-953`) — `ij.gui.YesNoCancelDialog` and
    `ij.plugin.MeasurementsWriter`. Unreachable here because two of its six conjuncts are
    false for want of a `TextPanel` and an `ImageJ` instance, and named rather than stubbed
    for that reason: a stub would be a branch no test could enter.
  * **`RoiManager.resetMultiMeasureResults()`** (`:956`) — two static fields on
    `ij.plugin.frame.RoiManager`, a `PlugInFrame` PyFiji has no window for. Nothing here
    writes them, so clearing them would be clearing a state that does not exist.
  * **`Interpreter.isBatchMode()`'s partner `switchingModes`** (`:943-944`) — a static
    written only by `ij.plugin.frame.ThresholdAdjuster`, so it is always false here.
    `macro.is_batch_mode()` is the other half and is read.
  * **`setDefaultHeadings`, the static** (`:1032-1034`) — one line, and it is the sparse
    heading write the header is about. It is public API, so it is named rather than
    silently absent.
  * **`markWidth`** (`:41`) — a public static whose only writer is a commented-out
    `prefs.put` (`:989`), so it holds its declared 0 for a whole session. It had no reader
    here until [#426](https://github.com/aseeber/PyFiji/issues/426): ij1 reads it in
    `savePoints` (`:761-763`) **and** in `PointRoi.drawPixels` (`PointRoi.java:332`), and
    the second is what `Edit > Draw` on a point selection reaches. So the field is read now,
    and what the reading gets is a zero that `setLineWidth` clamps up to 1.
"""
from __future__ import annotations

import math

from . import prefs
from .ij import IJ
from .measurements import (
    ADD_TO_OVERLAY,
    AREA,
    INVERT_Y,
    LABELS,
    MAX_STANDARDS,
    MEAN,
    MIN_MAX,
    NaN_EMPTY_CELLS,
    SCIENTIFIC_NOTATION,
)
from .plugin_filter import DOES_ALL, DONE, NO_CHANGES
from .results_table import ResultsTable
from .shortfall import NotTranscribed

# ---------------------------------------------------------------------------
# The statics. One process, one of each — `Analyzer.java:19-56`.
# ---------------------------------------------------------------------------

#: `:34-36`, the three preference key names. **`MARK_WIDTH` has no live site at either
#: end** — `markWidth` is never loaded and its `prefs.put` is commented out (`:989`) — and
#: it is here for the reason `prefs.py` keeps such a key visible: a name with no site is a
#: fact about ij1, not an omission. `new_image.TYPE_KEY`'s shape.
MEASUREMENTS_KEY = "measurements"                            # :34
MARK_WIDTH_KEY = "mark.width"                                # :35
PRECISION_KEY = "precision"                                  # :36

#: `:40` and `:42`, `Analyzer.systemMeasurements` and `Analyzer.precision`, both
#: `Prefs.getInt` **static field initialisers** — so they are the file's values at class
#: load and nothing else's, which is `prefs.MEASUREMENTS.timing` and `prefs.PRECISION.timing`.
#:
#: Module globals because ij1's are fields and both are *written* after load — by
#: `set_measurements`, `set_measurement` and `set_precision`, and by the dialog behind
#: all three. `new_image.STATICS` keeps its five in a dict because nothing but the file
#: ever writes them; these two are not that shape.
system_measurements: int = 0                                 # :40
precision: int = 3                                           # :42


def _load_statics() -> None:
    """`:40` and `:42`, the two `Prefs.getInt` field initialisers, run once.

    A function rather than two module-level reads, for `new_image._load_statics`'
    reason: the reading has to be repeatable by a test, and ij1 cannot repeat it — a
    running Fiji ignores an edit to `IJ_Prefs.txt` for both of these until it restarts.
    """
    global system_measurements, precision
    system_measurements = prefs.get(prefs.MEASUREMENTS)      # :40
    precision = prefs.get(prefs.PRECISION)                   # :42


_load_statics()

#: `:19`, `private static boolean drawLabels = true` — read by `addRoiToOverlay` and
#: written by `Image > Overlay > Labels...`. `tools/image_census.py` names this field as the
#: one `Overlay Options...` leaks across a census walk.
#:
#: **`true` here and `false` on a fresh `Overlay`** (`Overlay.java:15`), and
#: `OverlayLabels.java:93-94` is the only place in ij1 that makes the two agree — inside a
#: guard a dialog dismissed unchanged does not pass. `ij1/overlay_labels.py` refuses that
#: row, so in PyFiji the two never meet.
_draw_labels = True

#: `:38`, `private static boolean unsavedMeasurements`. Set by `incrementCounter` and by
#: `ResultsTable.show("Results")` on a non-empty table; cleared by `resetCounter` and by
#: `setResultsTable`. It is one of the six conjuncts of the save prompt.
_unsaved_measurements = False

#: `:43`, `private static float[] umeans` — the first twenty *uncalibrated* means, which
#: `ij.plugin.filter.Calibrator` reads back as its standards. `resetCounter` sets it to
#: null and `saveResults` fills it, so with the measuring half absent it stays None.
_umeans: list[float] | None = None

#: `:41`, `public static int markWidth`. **Zero for every PyFiji session**, because its one
#: writer in ij1 is commented out (`:989`) — the header has the account.
#:
#: Read by `image_processor.draw_points`, which is `PointRoi.drawPixels`' line width
#: (`PointRoi.java:332`) and therefore what `Edit > Draw` uses on a point selection. Zero
#: reaches `setLineWidth`'s clamp (`ImageProcessor.java:1210-1213`) and comes out as 1, so
#: the row draws a single pixel per point — which is the `row`/`draw`/`point` cell of
#: `docs/wayfinder/filler-reference.tsv`.
mark_width = 0

#: `:45-47`, the "Redirect To:" trio. `doSetDialog` is their only writer and it refuses, so
#: they hold their initial values for the whole of a PyFiji session — which is what makes
#: `is_redirect_image()` answer False and the measuring half's redirect arm unreachable
#: twice over.
_redirect_target = 0
_redirect_title = ""
_redirect_image = None

#: `:48`, `static int firstParticle, lastParticle` — package-private, written by `measure`
#: and read by `ij.plugin.filter.ParticleAnalyzer`. Carried so the pair exists; both halves
#: are in the refusing arm.
first_particle = 0
last_particle = 0

#: `:49`, written only by `ij.plugin.frame.ThresholdAdjuster` — see the header's
#: NOT TRANSCRIBED list.
_switching_modes = False

#: `:50-51`, `showMin` and `showAngle`, both written only by `setOption(String,boolean)`.
_show_min = True
_show_angle = True

# ---------------------------------------------------------------------------
# What each unbuilt arm is waiting on
# ---------------------------------------------------------------------------

#: `argument -> the mechanism that arm stops on`, read by `MENU_GAPS` for the two that are
#: menu rows and raised by `run`/`setup` for a macro or a direct call, so a click and a call
#: get the same words — `gel_analyzer.NOT_TRANSCRIBED`'s contract.
#:
#: **Phrased as the mechanism and never as this class**, which matters more here than
#: usual: half of this class is transcribed, so *"ij1 answers this row with
#: ij.plugin.filter.Analyzer"* would send a reader to a file that is already open in front
#: of them.
#:
#: **Neither sentence names `ij.process.ImageStatistics`, and that is the ticket's
#: finding rather than an omission.** It is the second gate behind `Measure` and the first
#: is two methods above it — the header has the reading.
NOT_TRANSCRIBED = {
    "measure": ("ResultsTable.setDefaultHeadings, which writes thirty-eight heading "
                "strings into slots 0-37 of a table that has no columns "
                "(ij/measure/ResultsTable.java:859-862) so that saveResults can write "
                "through the indexed value door for all twenty-four measurement bits "
                "(Analyzer.java:556-704). Analyze > Measure reaches it on its first "
                "statement, through reset (:259, :306-307), before it asks the image for "
                "single number; ij1/results_table.py builds the dense model that named "
                "this door as the one a sparse model would be needed for"),
    "set": ("Analyzer.doSetDialog:149-231 itself, which is not transcribed: eighteen "
            "labels and eighteen bit tests, two addCheckboxGroup calls, the Redirect to: "
            "choice, the decimal-places field, and then setOptions(gd) and the precision "
            "block that re-shows the table. Not one statement of it is below, so this is an "
            "unbuilt arm of a class that is otherwise here and not a mechanism anybody is "
            "waiting on -- which is why the label is a MENU_ROWS row outside BUILT_LABELS "
            "rather than a MENU_GAPS entry"),
}


def _refuse(key):
    """The mechanism sentence for one argument, raised.

    A function rather than an inline `raise` at each site, so `NOT_TRANSCRIBED` is the one
    place a mechanism is named and `tests/test_analyzer.py` can walk it —
    `commands._refuse`'s reason and the same shape. The wording is
    `executer.NeedsMechanism.run`'s, so the class door and the row door are one string
    apart rather than two sentences apart.
    """
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED[key]} yet")


# ---------------------------------------------------------------------------
# The statics' public API, `:930-1067`. Module functions because ij1's are `static`,
# which is `results_table.d2s`' precedent.
# ---------------------------------------------------------------------------

def get_counter() -> int:
    """`getCounter()`, `:930-932` — the accumulator's size."""
    return _system_rt.size()


def get_results_table() -> ResultsTable:
    """`getResultsTable()`, `:999-1001`.

    ij1's own doc: *"Returns the default results table. This table should only be
    displayed in a the 'Results' window."* `ResultsTable.getResultsTable()`
    (`ResultsTable.java:98-100`) is a one-line delegate to this, so a caller reaching for the
    system table through either name gets this object.
    """
    return _system_rt


def set_results_table(rt: ResultsTable | None) -> None:
    """`setResultsTable(ResultsTable)`, `:1047-1058`.

    `null` means *a fresh empty one*, not *none* — so there is always an accumulator and
    `get_results_table()` never answers None. The precision and the empty-cell fill are
    re-applied from the system measurement bits, which is the one place those two
    preferences reach a table that was made somewhere else.

    `TextPanel.clear()` (`:1048-1050`) is the display half and is named in the header.
    """
    global _system_rt, _umeans, _unsaved_measurements
    if rt is None:                                           # :1051-1052
        rt = ResultsTable()
    rt.set_precision(-get_precision() if (get_measurements() & SCIENTIFIC_NOTATION)
                     else get_precision())                   # :1053
    rt.set_nan_empty_cells(bool(get_measurements() & NaN_EMPTY_CELLS))        # :1054
    _system_rt = rt                                          # :1055
    _umeans = None                                           # :1056
    _unsaved_measurements = False                            # :1057


def set_unsaved_measurements(b: bool) -> None:
    """`setUnsavedMeasurements(boolean)`, `:962-964`.

    Public because `ResultsTable.show("Results")` calls it on a non-empty table
    (`ResultsTable.java:1095-1096`), the only way a table that was never measured
    into arrives at `resetCounter` with the prompt's third conjunct true.
    """
    global _unsaved_measurements
    _unsaved_measurements = b


def get_measurements() -> int:
    """`getMeasurements()`, `:967-969` — the system-wide measurement bits."""
    return system_measurements


def set_measurements(measurements: int) -> None:
    """`setMeasurements(int)`, `:972-974`."""
    global system_measurements
    system_measurements = measurements                       # :973


def set_measurement(option: int, state: bool) -> None:
    """`setMeasurement(int,boolean)`, `:977-984`.

    **Setting `ADD_TO_OVERLAY` also turns `drawLabels` back on** (`:980-981`), and clearing
    it does not turn it off — an asymmetry with one consequence, which is that a macro that
    sets and clears the bit leaves the labels flag where `Image > Overlay > Labels...` did
    not put it.
    """
    global _draw_labels, system_measurements
    if state:                                                # :978
        system_measurements |= option                        # :979
        if option & ADD_TO_OVERLAY:                          # :980-981
            _draw_labels = True
    else:                                                    # :982
        system_measurements &= ~option                       # :983


def save_preferences(props: dict) -> None:
    """`savePreferences(Properties)`, `:987-990`, reached from `Prefs.savePreferences`.

    Two `put`s and a third that is commented out in 1.54p — `MARK_WIDTH` is written
    nowhere, which is why `mark_width` above is carried and never read.
    """
    props[MEASUREMENTS_KEY] = str(get_measurements())        # :988
    props[PRECISION_KEY] = str(get_precision())              # :990


def get_u_means() -> list[float] | None:
    """`getUMeans()`, `:993-995` — ij1's own *"the first 20 uncalibrated means"*.

    None until something measures, because `saveResults` is the only writer and it is in
    the refusing arm. `MAX_STANDARDS` is imported for the same reason the field is here:
    `ij.plugin.filter.Calibrator` reads this array and its length is that constant.
    """
    return _umeans


def get_precision() -> int:
    """`getPrecision()`, `:1004-1006` — ij1's own *"the number of digits displayed to the
    right of decimal point"*.

    `ResultsTable.init` reads this to raise a new table's precision (`:88-94`), which is
    the one ambient value in that class and was read straight off `prefs.PRECISION` until
    this module existed. The difference is observable: `set_precision(6)` now moves the
    next table PyFiji makes, where a preference could only move the first.
    """
    return precision


def set_precision(decimal_places: int) -> None:
    """`setPrecision(int)`, `:1009-1013` — clamped at **both** ends, 0 and 9.

    Which is not `ResultsTable.setPrecision`, one call away, that clamps only above
    (`ResultsTable.java:867-869`) and lets a negative precision send a whole table
    exponential. Two clamps on two methods with one name; the dialog's own read clamps a
    third time (`:221-224`).
    """
    global precision
    if decimal_places < 0:                                   # :1010
        decimal_places = 0
    if decimal_places > 9:                                   # :1011
        decimal_places = 9
    precision = decimal_places                               # :1012


def update_y(y, image_height: int):
    """`updateY(int,int)` (`:1017-1021`) and `updateY(double,int)` (`:1025-1029`).

    One body twice in ij1 because Java needs the overload; one here because Python does
    not, and the int form's arithmetic on an int is an int. This is the whole of the
    `INVERT_Y` bit's effect, and `ij1/calibration.py`'s two coordinate converters are its
    other callers.
    """
    if get_measurements() & INVERT_Y:                        # :1018
        y = image_height - y - 1
    return y


def set_option(option: str, b: bool) -> None:
    """`setOption(String,boolean)`, `:1036-1041`.

    **A `contains` on the option name, not an equals**, so `"showmin"` and `"min"` and
    `"minimum"` all reach the first arm, and an option naming neither substring is
    silently ignored — there is no `else`.
    """
    global _show_min, _show_angle
    if "min" in option:                                      # :1037-1038
        _show_min = b
    elif "angle" in option:                                  # :1039-1040
        _show_angle = b


def add_to_overlay() -> bool:
    """`addToOverlay()`, `:1043-1045`."""
    return bool(get_measurements() & ADD_TO_OVERLAY)


def draw_labels(b: bool) -> None:
    """`drawLabels(boolean)`, `:1060-1062`.

    `Image > Overlay > Labels...` is the caller ij1 has and `ij1/overlay_labels.py` is where
    PyFiji refuses it: a private static that row sets and no `reset()` restores, which is why
    `tools/image_census.py` carries it as the census walk's one leaking field.

    **So this setter has no live caller here and is not dead vocabulary either.**
    `set_measurement` above writes the same global on the `ADD_TO_OVERLAY` arm, which is what
    keeps the field itself reachable; what refuses is the one door that would set it *false*.
    """
    global _draw_labels
    _draw_labels = b


def is_redirect_image() -> bool:
    """`isRedirectImage()`, `:313-315` — ij1's own *"Returns true if an image is selected
    in the 'Redirect To:' popup menu"*.

    Always False here, because `doSetDialog` is the only writer and it refuses.
    """
    return _redirect_target != 0


def set_redirect_image(imp) -> None:
    """`setRedirectImage(ImagePlus)`, `:319-330`. `null` disables redirected sampling.

    Public API with callers outside this class — `ij.plugin.filter.ParticleAnalyzer` and
    the macro function `setOption("redirect", ...)` — so it is built even though the two
    methods that *read* a redirect are not. `imp.win` is held opaquely by
    `ij1/window_manager.py`, so the *"non-displayed images"* arm at `:327-328` tests
    `imp.win is None` the way ij1 tests `imp.getWindow()==null`.
    """
    global _redirect_target, _redirect_title, _redirect_image
    if imp is None:                                          # :320-323
        _redirect_target = 0
        _redirect_title = None
        _redirect_image = None
    else:                                                    # :324-329
        _redirect_target = imp.id
        _redirect_title = imp.get_title()
        if getattr(imp, "win", None) is None:                # :327-328
            _redirect_image = imp


def reset_counter() -> bool:
    """`resetCounter()`, `:938-960` — ij1's own *"Sets the measurement counter to zero.
    Displays a dialog that allows the user to save any existing measurements. Returns false
    if the user cancels the dialog."*

    **The prompt has six conjuncts and PyFiji falsifies two of them** (`:945`):

        counter>0 && lineCount>0 && unsavedMeasurements && !macro && ij!=null && !ij.quitting()

    `lineCount` reads a `TextPanel` that does not exist here, so it is 0; `IJ.getInstance()`
    is null for the reason `ij1/commands.py` gives about `File > Quit`. So the branch is
    unreachable rather than unbuilt, and `YesNoCancelDialog` and
    `ij.plugin.MeasurementsWriter` are named in the header instead of stubbed.

    **The reference falsified a third**, and differently: `command-effects.tsv`'s cell for
    this row ran on a thread named `Run$_cef`, so `IJ.macroRunning()` was true. Three
    routes to one outcome, and a real click takes none of them — the header has that
    reading.

    Returns True always, here: the only `return false` is the cancelled prompt.
    """
    global _umeans, _unsaved_measurements, _switching_modes
    _switching_modes = False                                 # :944
    # `:939-942` — the TextPanel, the line count and the ImageJ instance. Named absences,
    # and what makes `:945`'s conjunction false whatever the counter holds.
    _umeans = None                                           # :954
    _system_rt.reset()                                       # :955
    # `:956` — RoiManager.resetMultiMeasureResults(). Named in the header.
    _unsaved_measurements = False                            # :957
    # `:958` — `if (tp!=null) tp.clear()`. The display half of the same line.
    return True                                              # :959


def set_default_headings() -> None:
    """`setDefaultHeadings()`, `:1032-1034` — `systemRT.setDefaultHeadings()`.

    Public API, so it is here rather than absent, and it refuses for the reason
    `Analyze > Measure` refuses: the one line under it is the sparse heading write.
    """
    _refuse("measure")


#: `:53-56`, the static initialiser block: one `ResultsTable` for the process, with row
#: numbers on. **This is the accumulator**, and `ResultsTable.getResultsTable()` in ij1 is
#: a one-line delegate to `get_results_table` above.
#:
#: **Built here rather than at the top of the module, and the reason is a cycle Java does
#: not have.** `ResultsTable.init` reads `Analyzer.getPrecision()` (`ResultsTable.java:89`),
#: so constructing this table imports this module back; if the construction ran before
#: `get_precision` was defined, a session that touched `results_table` first would die on
#: the recursion. ij1's class loader resolves the same cycle by initialising fields in
#: declaration order and letting the partially-loaded class answer, which is what this
#: placement reproduces. `STATICS` is populated well above, so the value is the same one
#: ij1's static block sees.
_system_rt = ResultsTable()
_system_rt.show_row_numbers(True)                            # :55


# ---------------------------------------------------------------------------
# The filter
# ---------------------------------------------------------------------------

class Analyzer:
    """`ij.plugin.filter.Analyzer`, `Analyzer.java:17-1070`. A `PlugInFilter`.

    `setup(arg, imp)` returns `DONE` for three of the four arguments and
    `DOES_ALL+NO_CHANGES` for the fourth, so only `Measure` ever reaches `run(ip)` — and
    `NO_CHANGES` is why a measurement leaves no undo behind.
    """

    def __init__(self, imp=None, measurements=None, rt=None):
        """ij1's four constructors, `:58-89`, told apart by which arguments arrive.

        The no-argument form (`:58-65`) is the one the runner uses and it is the only one
        that adopts the **system** table; every other form makes or takes a private one, so
        a plugin measuring into its own table cannot disturb the Results window. That is
        the distinction the four constructors exist for and it is invisible from any menu
        row.
        """
        self.arg = ""
        self.imp = imp
        self._disable_reset = False
        self._results_updated = False
        if measurements is None and rt is None:              # :58-65, :69-72
            self.rt = _system_rt                             # :59
            self.rt.set_is_results_table(True)               # :60
            self.rt.show_row_numbers(True)                   # :61
            self.rt.set_precision(-get_precision()
                                  if (get_measurements() & SCIENTIFIC_NOTATION)
                                  else get_precision())      # :62
            self.rt.set_nan_empty_cells(
                bool(get_measurements() & NaN_EMPTY_CELLS))  # :63
            self.measurements = get_measurements()           # :64
        else:                                                # :75-78, :81-89
            if measurements is None:                         # :75-78
                measurements = get_measurements()
            self.measurements = measurements                 # :83
            if rt is None:                                   # :84-85
                rt = ResultsTable()
            rt.set_precision(-get_precision()
                             if (get_measurements() & SCIENTIFIC_NOTATION)
                             else get_precision())           # :86
            rt.set_nan_empty_cells(
                bool(get_measurements() & NaN_EMPTY_CELLS))  # :87
            self.rt = rt                                     # :88

    def setup(self, arg, imp):
        """`setup(String,ImagePlus)`, `:91-108` — the four-way branch.

        `IJ.register(Analyzer.class)` (`:94`) is named in the header.

        **`clear` clears `unsavedMeasurements` before it resets when a macro is running**
        (`:101-103`), which is not the same as `resetCounter` skipping the prompt for its
        own `macro` term: this one is a *write*, so a macro that clears the table and then
        measures again starts from `false` where a click would have started from whatever
        the prompt left. Two lines, two arms, one outcome on the harness and two in a
        session.
        """
        self.arg = arg
        self.imp = imp
        if arg == "set":                                     # :95-97
            self.do_set_dialog()
            return DONE
        elif arg == "sum":                                   # :98-100
            self.summarize()
            return DONE
        elif arg == "clear":                                 # :101-105
            if IJ.macro_running():                           # :102-103
                set_unsaved_measurements(False)
            reset_counter()                                  # :104
            return DONE
        else:                                                # :106-107
            return DOES_ALL + NO_CHANGES

    def run(self, ip):
        """`run(ImageProcessor)`, `:110-117` — the `Measure` arm and nothing else.

        Its three statements are `measure()`, then `displayResults()` unless the selection
        is a point, then `addRoiToOverlay()` if the bit is set. The first refuses, so the
        other two are named in the header rather than reached.
        """
        self.measure()                                       # :111

    def measure(self) -> None:
        """`measure()`, `:258-286` — ij1's own *"Measures the image or selection and adds
        the results to the default results table."*

        Refuses on its **first statement's** consequence. `:259` reads
        `rt.getColumnHeading(ResultsTable.LAST_HEADING)`, which is `headings[37]` of a
        150-slot array and is null on any table PyFiji can build; that sends `:260` into
        `reset()`, whose second line is the sparse heading write. Read the header.
        """
        _refuse("measure")

    def do_set_dialog(self) -> None:
        """`doSetDialog()`, `:149-231` — the `Set Measurements...` dialog.

        Refuses on the first widget it asks for. `WindowManager.get_id_list` and
        `get_image(int)` — the *"Redirect to:"* choice's contents, `:152-163` — are built
        for this method and are what it gets past.
        """
        _refuse("set")

    def increment_counter(self) -> None:
        """`incrementCounter()`, `:882-886`.

        Two statements, and the second is the point: **every appended row marks the
        session's measurements unsaved**, which is the state `Clear Results` would prompt
        about if it could reach the prompt.
        """
        self.rt.increment_counter()                          # :884
        set_unsaved_measurements(True)                       # :885

    def clear_summary(self) -> None:
        """`clearSummary()`, `:726-732`.

        **Four rows, identified by one label.** If the last row is labelled `Max`, the last
        four rows are a summary and are deleted — so a measurement whose *own* row label
        happens to be `Max` loses three rows that were not a summary. ij1 has no other
        marker for the block `summarize` appends.

        `rt.show("Results")` at `:730` reaches the display half; `results_table.show`
        transcribes it as far as the window.
        """
        if self.rt.size() >= 4 and self.rt.get_label(self.rt.size() - 1) == "Max":  # :727
            for _ in range(4):                               # :728-729
                self.rt.delete_row(self.rt.size() - 1)
            self.rt.show("Results")                          # :730

    def summarize(self) -> None:
        """`summarize()`, `:888-927` — four rows of column statistics appended to the table.

        Read the header for the SD's two decisions. Three guards before any work: a table
        that already ends in a summary (`:889`), fewer than two rows (`:892-893`), and no
        columns at all (`:896-897`).

        **`rt.getLabel(rt.size()-1)` on an empty table raises**, in ij1 as here
        (`ResultsTable.java:543-544` throws for `row<0`), so `Summarize` with nothing
        measured is an exception ij1's `Executer` swallows — not a no-op. Transcribed
        rather than guarded, because a guard would be PyFiji answering where ij1 throws.
        """
        if self.rt is None or self.rt.get_label(self.rt.size() - 1) == "Max":   # :889-890
            return
        n = self.rt.size()                                   # :891
        if n < 2:                                            # :892-893
            return
        headings = self.rt.get_headings()                    # :894
        columns = len(headings)                              # :895
        if columns == 0:                                     # :896-897
            return
        first = 1 if headings[0] == "Label" else 0           # :898
        minimum = [1.7976931348623157e308] * columns         # :899-906, Double.MAX_VALUE
        maximum = [-1.7976931348623157e308] * columns
        total = [0.0] * columns
        total2 = [0.0] * columns
        for row in range(n):                                 # :907-915
            for col in range(first, columns):
                v = self.rt.get_value(headings[col], row)
                if v < minimum[col]:
                    minimum[col] = v
                if v > maximum[col]:
                    maximum[col] = v
                total[col] += v
                total2[col] += v * v
        self.rt.increment_counter(); self.rt.set_label("Mean", n + 0)    # :916
        self.rt.increment_counter(); self.rt.set_label("SD", n + 1)      # :917
        self.rt.increment_counter(); self.rt.set_label("Min", n + 2)     # :918
        self.rt.increment_counter(); self.rt.set_label("Max", n + 3)     # :919
        for col in range(first, columns):                    # :920-925
            self.rt.set_value(headings[col], n + 0, total[col] / n)
            self.rt.set_value(headings[col], n + 1,
                              math.sqrt((total2[col] - total[col] * total[col] / n)
                                        / (n - 1)))
            self.rt.set_value(headings[col], n + 2, minimum[col])
            self.rt.set_value(headings[col], n + 3, maximum[col])
        self.rt.show(self.rt.get_title())                    # :926

    def disable_reset(self, b: bool) -> None:
        """`disableReset(boolean)`, `:1065-1067`, ij1's own *"Used by
        RoiManager.multiMeasure() to suppress save as dialogs."*

        The flag is read by `reset()`, which is in the refusing arm; it is here because the
        method is public API and its one ij1 caller is a class PyFiji names elsewhere.
        """
        self._disable_reset = b


# ---------------------------------------------------------------------------
# Row declarations — `executer.ROW_DECLARATIONS`
# ---------------------------------------------------------------------------

#: ~~The two rows a click **runs**~~ — three rows, `label -> argument`, and the third is
#: not one a click runs. Every argument is `IJ_Props.txt`'s, verbatim from the menu entries
#: `menus.py:3334`, `:3340` and `:3331` build.
#:
#: **`Set Measurements...` arrived here from `MENU_GAPS` with
#: [#502](https://github.com/aseeber/PyFiji/issues/502)** and the move is a re-classification
#: and not a build: the sentence it carried named `GridBagLayout's column-growth pass`, and
#: that pass gates a *click*, while the arm `command-effects.tsv:353` measures goes through
#: `GenericDialog.showDialog`'s macro return at `:1509-1512` and never lays anything out. So
#: the row was never behind that mechanism; it is behind `doSetDialog` itself, which is one
#: `_refuse` line.
MENU_ROWS = {
    "Summarize": "sum",
    "Clear Results": "clear",
    "Set Measurements...": "set",
}

MENU_COMMAND = Analyzer

#: Two of `MENU_ROWS`' three, because two are built. A label in `MENU_ROWS` and not here
#: classifies as `an unbuilt arm` and stays in the backlog — which is what `Set
#: Measurements...` now is, and what `tests/test_command_registry.py`'s
#: `test_every_label_outside_built_labels_refuses_by_name` clicks to confirm.
#:
#: Spelled out rather than derived from `MENU_ROWS`, because `tuple(MENU_ROWS)` is the
#: declaration a module makes when every arm is built and this module no longer is.
BUILT_LABELS = ("Summarize", "Clear Results")

#: The rows that refuse, `label -> mechanism`. **`Measure` is one label at two paths** —
#: `Analyze > Measure` and the ROI popup's `Measure`, which `image_canvas.ROI_POPUP_ROWS`
#: dispatches by label — so two backlog rows leave on one entry here, and the popup one
#: acts on the front image rather than on the canvas that was right-clicked
#: (`docs/wayfinder/roi-popup-witness.tsv`).
MENU_GAPS = {
    "Measure": NOT_TRANSCRIBED["measure"],
}
