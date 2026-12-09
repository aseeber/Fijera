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

    "set"    doSetDialog        :149      GenericDialog.addCheckboxGroup     ~~refuses~~ runs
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
~~is **an unbuilt arm of this class** and is a `MENU_ROWS` label outside `BUILT_LABELS`~~
was an unbuilt arm, and is built now: `do_set_dialog` and `set_options` are `:149-255`
statement for statement, and the label is in `BUILT_LABELS`.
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

  * ~~**`measurePoint`, wide `measureLength` and `savePoints`**
    (`:383-426`, `:489-491`, `:747-800`)~~ — transcribed (`measure_point`,
    `save_points`, and wide-line `measure_length` via `roi.line_area_mask`).
    `measure_angle` (`:428-441`) and `measure_length` (`:443-530`) are transcribed.
  * ~~**`doSetDialog` and `setOptions`** (`:149-255`)~~ — transcribed, and the
    `NOT_TRANSCRIBED["set"]` sentence that named them is gone. `setOptions` is still only
    ever called from that dialog, so it has no second door.
  * **`displayResults` and `updateHeadings`** (`:845-870`) — `IJ.setColumnHeadings`,
    `IJ.getTextPanel` and `IJ.write`, which is the `ij.text.TextPanel` PyFiji does not
    have. **`IJ.write` is the one call in this class that *creates* the Results window
    rather than refreshing it** (`IJ.java:539-546`), which is exactly why `Measure` could
    not have shipped as a row that quietly fills a table nobody can see.
  * ~~**`addRoiToOverlay`** (`:119-147`)~~ — transcribed (`Analyzer.add_roi_to_overlay`),
    using `ij1.overlay.Overlay`'s Ruling R2 (#650) label properties (`draw_labels`,
    `draw_names`, `set_label_color`, `draw_backgrounds`). `Roi.setIgnoreClipRect` (`:133`)
    and `Toolbar.getBrushSize` (`:145`) are guarded via `getattr` until `ij1/roi.py` and
    `ij1/toolbar.py` add them.
  * **`IJ.register(Analyzer.class)`** (`:94`) — ij1's class-unloading guard. PyFiji's
    modules are imported once and never discarded, so there is nothing to register.
  * ~~**`getRedirectStats` and `getRedirectImageOrStack`** (`:332-378`)~~ — transcribed,
    together with `getRedirectImage` (`:346-364`), so `Measure`, `measureLength` and
    `ParticleAnalyzer` all resolve redirected measurements against the target image or
    matching stack slice.
  * **The save prompt inside `resetCounter`** (`:945-953`) — ~~*`ij.gui.YesNoCancelDialog`
    and*~~ `ij.plugin.MeasurementsWriter`, the box having been built by
    [#620](https://github.com/aseeber/PyFiji/issues/620). Unreachable here because two of
    its six conjuncts are false for want of a `TextPanel` and an `ImageJ` instance, and
    named rather than stubbed for that reason: a stub would be a branch no test could
    enter. **The item is one name shorter and not one item fewer**, which is the shape to
    notice — an unreachable arm naming two absences loses nothing a click can see when one
    of them lands, and would have gone on reading true for either.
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

import numpy as np

from . import prefs
from .float_processor import java_float
from .ij import IJ
from .measurements import (
    ADD_TO_OVERLAY,
    AREA,
    AREA_FRACTION,
    CENTER_OF_MASS,
    CENTROID,
    ELLIPSE,
    FERET,
    INTEGRATED_DENSITY,
    INVERT_Y,
    KURTOSIS,
    LABELS,
    LIMIT,
    MAX_STANDARDS,
    MEAN,
    MEDIAN,
    MIN_MAX,
    MODE,
    PERIMETER,
    RECT,
    SCIENTIFIC_NOTATION,
    SHAPE_DESCRIPTORS,
    SKEWNESS,
    STACK_POSITION,
    STD_DEV,
    NaN_EMPTY_CELLS,
)
from .plugin_filter import DOES_ALL, DONE, NO_CHANGES
from .results_table import COLUMN_NOT_FOUND, LAST_HEADING, ResultsTable

#: All measurement bits in `Analyzer.save_results` are now served (`FERET` via
#: `Roi.get_feret_values`, `LIMIT` via `image_statistics.get_statistics(..., threshold=...)`).
UNSERVED = 0

#: `:29-32`, `private static final int[] list` — ij1's own comment: *"Order must agree with
#: order of checkboxes in Set Measurements dialog box"*. Eighteen bits for the first grid
#: and six for the second, and `setOptions` reads one `getNextBoolean` per entry.
LIST = (AREA, MEAN, STD_DEV, MODE, MIN_MAX,
        CENTROID, CENTER_OF_MASS, PERIMETER, RECT, ELLIPSE, SHAPE_DESCRIPTORS, FERET,
        INTEGRATED_DENSITY, MEDIAN, SKEWNESS, KURTOSIS, AREA_FRACTION, STACK_POSITION,
        LIMIT, LABELS, INVERT_Y, SCIENTIFIC_NOTATION, ADD_TO_OVERLAY, NaN_EMPTY_CELLS)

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

#: `:19`, `private static boolean drawLabels = true` — read by `add_roi_to_overlay` and
#: written by `Image > Overlay > Labels...` (`ij1/overlay_labels.py`).
#: `tools/image_census.py` names this field as the one `Overlay Options...` leaks across a
#: census walk.
#:
#: **`true` here and `false` on a fresh `Overlay`** (`Overlay.java:15`), and
#: `OverlayLabels.java:93-94` syncs both via `analyzer.draw_labels(...)` when the dialog
#: changes.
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

#: `:45-47`, the "Redirect To:" trio. `doSetDialog` and `set_redirect_image` write them,
#: and `get_redirect_image` / `get_redirect_stats` read them during `measure`,
#: `measure_length` and `ParticleAnalyzer.analyze`.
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

#: All previously unbuilt `Analyzer` arms (`point`, `length`) are now transcribed.
NOT_TRANSCRIBED: dict[str, str] = {}


def _roi_module():
    """`ij.gui.Roi`'s type constants, imported **inside** every method that reads one.

    ij1 imports the class at the top of `Analyzer.java` and this module cannot, for a reason
    that is about preferences and not about cycles: `ij1/roi.py` reads `.group.names` and
    `roicolor` at *import* time, so a top-level import here would serve those two keys from
    their defaults before `prefs.load()` could run — `prefs.PrefsLoadedTooLate`, which
    `tests/test_text_window.py` is what catches. ij1's own ordering guarantee is
    `ImageJ.java:160` and this is the seam that keeps it.

    A function rather than a module-level `None` filled in later, so there is one spelling
    and no half-initialised state for a reader to wonder about.
    """
    from . import roi

    return roi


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

    `Image > Overlay > Labels...` (`ij1/overlay_labels.py`) calls this when its dialog
    changes, and `add_roi_to_overlay` reads `_draw_labels` (`:137`). `set_measurement`
    above also sets `_draw_labels = True` on the `ADD_TO_OVERLAY` arm (`:980-981`).
    """
    global _draw_labels
    _draw_labels = b


def is_redirect_image() -> bool:
    """`isRedirectImage()`, `:313-315` — ij1's own *"Returns true if an image is selected
    in the 'Redirect To:' popup menu"*.

    True once `Set Measurements...` picks an image under *Redirect to:*, or once
    `set_redirect_image` is handed one.
    """
    return _redirect_target != 0


def set_redirect_image(imp) -> None:
    """`setRedirectImage(ImagePlus)`, `:319-330`. `null` disables redirected sampling.

    Public API with callers outside this class — `ij.plugin.filter.ParticleAnalyzer` and
    the macro function `setOption("redirect", ...)` — and read by `get_redirect_image`.
    In headless PyFiji, images opened in `WindowManager` have `imp.win is None` even though
    they are tracked by `WindowManager.get_image`; `_redirect_image` is therefore kept only
    for genuinely unregistered standalone `ImagePlus` objects (`WindowManager.get_image(id)`
    is `None`), so closing a registered redirect image still reports it as not found.
    """
    from .window_manager import WindowManager

    global _redirect_target, _redirect_title, _redirect_image
    if imp is None:                                          # :320-323
        _redirect_target = 0
        _redirect_title = None
        _redirect_image = None
    else:                                                    # :324-329
        _redirect_target = imp.id
        _redirect_title = imp.title
        if (getattr(imp, "win", None) is None                # :327-328
                and WindowManager.get_image(imp.id) is None):
            _redirect_image = imp
        else:
            _redirect_image = None


def get_redirect_image(cimp):
    """`getRedirectImage(ImagePlus)`, `:346-364` — ij1's own *"Returns the image selected
    in the 'Redirect To:' popup menu of the Analyze/Set Measurements dialog, or null if
    'None' is selected, the image was not found or the image is not the same size as
    currentImage."*
    """
    from . import macro
    from .window_manager import WindowManager

    global _redirect_target
    rimp = WindowManager.get_image(_redirect_target)         # :347
    if rimp is None:                                         # :348-349
        rimp = _redirect_image
    if rimp is None:                                         # :350-356
        IJ.error("Analyzer", f'Redirect image ("{_redirect_title}")\n'
                 "not found.")
        _redirect_target = 0
        macro.abort()
        return None
    if rimp.width != cimp.width or rimp.height != cimp.height:   # :357-362
        IJ.error("Analyzer", f'Redirect image ("{_redirect_title}") \n'
                 "is not the same size as the current image.")
        macro.abort()
        return None
    return rimp                                              # :363


def reset_counter() -> bool:
    """`resetCounter()`, `:938-960` — ij1's own *"Sets the measurement counter to zero.
    Displays a dialog that allows the user to save any existing measurements. Returns false
    if the user cancels the dialog."*

    **The prompt has six conjuncts and PyFiji falsifies two of them** (`:945`):

        counter>0 && lineCount>0 && unsavedMeasurements && !macro && ij!=null && !ij.quitting()

    `lineCount` reads a `TextPanel` that does not exist here, so it is 0; `IJ.getInstance()`
    is null for the reason `ij1/commands.py` gives about `File > Quit`. So the branch is
    unreachable rather than unbuilt, and `ij.plugin.MeasurementsWriter` is named in the
    header instead of stubbed — `YesNoCancelDialog` was named beside it until
    [#620](https://github.com/aseeber/PyFiji/issues/620) built it, which changed nothing
    here, because `ij!=null` is the conjunct that stops this and no widget answers it.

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


def _disable_row_labels(rt: ResultsTable) -> None:
    """`ResultsTable.disableRowLabels()`, `ResultsTable.java:302-305`, written here.

    Two lines, and `setOptions` is their only caller in ij1, so they sit beside it rather
    than in `results_table.py`, which names the method under its own *no caller here*
    bullet. `_row_labels` is the field `rowLabels` is in that class.
    """
    if rt.row_label_heading == "Label":                      # :303
        rt._row_labels = None                                # :304


def set_default_headings() -> None:
    """`setDefaultHeadings()`, `:1032-1034` — `systemRT.setDefaultHeadings()`.

    One line, and it was a whole-body refusal until
    [#508](https://github.com/aseeber/PyFiji/issues/508). It is **not** the method
    `Analyze ▸ Measure` reaches — `Analyzer.reset` calls the table's own
    (`:306`) — so this static has no caller in ij1's tree either; it is public API a macro
    can name, which is why it was declared rather than left absent.
    """
    _system_rt.set_default_headings()                        # :1033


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

def _java_div(num: float, den: float) -> float:
    """IEEE 754 float division (`0.0/0.0 -> NaN`, `x/0.0 -> +-inf`), matching Java `/`."""
    if den != 0.0:
        return num / den
    if num == 0.0 or math.isnan(num):
        return float("nan")
    return math.copysign(float("inf"), num * den)


class Analyzer:
    """`ij.plugin.filter.Analyzer`, `Analyzer.java:17-1070`. A `PlugInFilter`.

    `setup(arg, imp)` returns `DONE` for three of the four arguments and
    `DOES_ALL+NO_CHANGES` for the fourth, so only `Measure` ever reaches `run(ip)` — and
    `NO_CHANGES` is why a measurement leaves no undo behind.
    """

    is_redirect_image = staticmethod(is_redirect_image)
    set_redirect_image = staticmethod(set_redirect_image)
    get_redirect_image = staticmethod(get_redirect_image)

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

    def run(self, ip, roi=None, mask=None, snapshot=None):
        """`run(ImageProcessor)`, `:110-117` — the `Measure` arm and nothing else.

        Its three statements are `measure()`, then `displayResults()` unless the selection
        is a point, then `addRoiToOverlay()` if the bit is set. All three are now
        transcribed (`add_roi_to_overlay` arrived under Ruling R2, #650).

        **`roi.getType()!=Roi.POINT` is what keeps `displayResults` off the point arm**
        (`:113-114`), because `measurePoint` has already written one row per point and
        `displayResults` only ever writes the last — so a ten-point selection would show
        one row of ten. The port's `measure` refuses on the point arm before this test is
        reached; the test is transcribed because it is the reason the two arms differ.

        **THE THREE KEYWORDS ARE `PlugInFilterRunner`'S CONTRACT AND #508 DID NOT HAVE
        THEM**, which made `Analyze ▸ Measure` a row that *ran* in every census and raised
        on every click ([#518](https://github.com/aseeber/PyFiji/issues/518)).
        `PlugInFilterRunner._call` invokes `run(plane, roi=…, mask=…, snapshot=…)`
        (`plugin_filter_runner.py:733-734`), this signature took one positional, and the
        `TypeError` landed in `Executer.run`'s `catch (Throwable)` — so a click logged an
        exception report and moved nothing. #508's own cell test calls `a.run(imp.processor())`
        directly, which is the one path that worked.

        It was found from two menus away: `OverlayCommands.measure:86` is
        `IJ.run(imp, "Measure", "")`, the first caller in this tree to reach this row
        through the registry rather than by constructing the filter.

        **All three arguments are ignored and are named rather than starred out.**
        `NO_CHANGES` is in the flags (`:106-107`), so the runner writes nothing back and
        `_call` accepts a `None` return; and `measure()` reads the selection off
        `self.imp` exactly as ij1's does (`:266`, `Analyzer.java:282`'s
        `imp.getStatistics`), so the rectangle and mask the runner computed are a second
        reading of the same thing rather than an input. Spelling them keeps the next reader
        from concluding the filter is roi-blind.
        """
        self.measure()                                       # :111
        roi = None if self.imp is None else self.imp.roi     # :112
        if roi is None or roi.type != _roi_module().POINT:      # :113-114
            self.display_results()
        if self.measurements & ADD_TO_OVERLAY:               # :115-116
            self.add_roi_to_overlay()                        # :116

    def add_roi_to_overlay(self) -> None:
        """`addRoiToOverlay()`, `Analyzer.java:119-147`.

        Clones the active selection onto `self.imp`'s `Overlay` (`draw_labels`,
        `draw_names`, `set_label_color(WHITE)`, `draw_backgrounds`). `Roi.setIgnoreClipRect`
        (`:133`) and `Toolbar.getBrushSize` (`:145`) are guarded via `getattr` until
        `ij1/roi.py` and `ij1/toolbar.py` add them.
        """
        from pyfiji.ij1 import colors, toolbar
        from pyfiji.ij1.overlay import Overlay

        if self.imp is None:
            return
        roi = self.imp.roi                                   # :120
        if roi is None:                                      # :121
            return                                           # :122
        roi = roi.clone()                                    # :123
        if self.imp.stack_size() > 1:                        # :124
            if self.imp.is_hyperstack() or self.imp.composite:  # :125
                pos = self.imp.position
                roi.set_position(0, pos[1], pos[2])          # :126
            else:
                roi.set_position(self.imp.current_slice)     # :128
        if roi.name is None:                                 # :130
            roi.name = str(self.rt.size())                   # :131
        setter = getattr(roi, "set_ignore_clip_rect", None)
        if setter is not None:
            setter(True)                                     # :133
        overlay = self.imp.overlay                           # :134
        if overlay is None:                                  # :135
            overlay = Overlay()                              # :136
        if _draw_labels:                                     # :137
            overlay.draw_labels(True)                        # :138
        if not overlay.get_draw_names():                     # :139
            overlay.draw_names(True)                         # :140
        overlay.set_label_color(colors.WHITE)                # :141
        overlay.draw_backgrounds(True)                       # :142
        overlay.add(roi)                                     # :143
        self.imp.set_overlay(overlay)                        # :144
        if (roi.type == _roi_module().COMPOSITE
                and toolbar.get_tool_id() == toolbar.OVAL
                and getattr(toolbar, "get_brush_size", lambda: 0)() > 0):  # :145
            self.imp.delete_roi()                            # :146

    def measure(self) -> None:
        """`measure()`, `:258-286` — ij1's own *"Measures the image or selection and adds
        the results to the default results table."*

        [#508](https://github.com/aseeber/PyFiji/issues/508) built it. **Its first
        statement is a heading and not a measurement**: `:259` reads
        `rt.getColumnHeading(ResultsTable.LAST_HEADING)`, which is `headings[37]` of a
        150-slot array and is null on any table that has not been given the default
        headings, and that sends `:260` into `reset()`. The second half of that test —
        `lastHdr.charAt(0)!='M'` — is what re-arms the headings on a table whose slot 37 is
        something other than `MaxThr`, and it reads the **first character** rather than the
        string, so any heading beginning with `M` satisfies it.

        `firstParticle`/`lastParticle` (`:263`) are `ParticleAnalyzer`'s two fields and are
        written here on every measurement. Not carried: nothing in this port reads them,
        and the class that does is not here.

        **All four selection arms (`POINT`, `ANGLE`, `LINE`/`POLYLINE`/`FREELINE`) run.**
        A rectangle, an oval and no selection at all reach `:282`'s
        statistics, which is the arm `command-effects.tsv:347` measured.

        `:283-284` resets the table when there is no Results window **and** there is an
        `ImageJ` — ij1 clearing a table whose window somebody closed. `IJ.getInstance()` is
        null here for the reason `ij1/commands.py` gives about `File ▸ Quit`, so the arm is
        unreachable rather than unbuilt and a measurement into a windowless PyFiji
        accumulates where ij1's would start again.
        """
        last_hdr = self.rt.get_column_heading(LAST_HEADING)  # :259
        if last_hdr is None or last_hdr[0] != "M":           # :260-262
            if not self.reset():
                return
        roi = None if self.imp is None else self.imp.roi     # :264
        if roi is not None and roi.type == _roi_module().POINT:          # :265-268
            self.measure_point(roi)
            return
        if roi is not None and roi.type == _roi_module().ANGLE:          # :269-272
            self.measure_angle(roi)
            return
        if roi is not None and roi.is_line():                # :273-276
            self.measure_length(roi)
            return
        if is_redirect_image():                              # :278-281
            stats = self.get_redirect_stats(self.measurements, roi)
            if stats is None:
                return
        else:
            stats = self.imp.get_statistics(self.measurements)   # :282
        # `:283-284` — `if (!IJ.isResultsWindow() && IJ.getInstance()!=null) reset()`.
        # Unreachable; see the docstring.
        self.save_results(stats, roi)                        # :285

    def _get_redirect_image_or_stack(self, cimp):
        """`getRedirectImageOrStack(ImagePlus)`, `:332-340`."""
        rimp = get_redirect_image(cimp)                      # :333
        if rimp is not None:                                 # :334
            depth = rimp.stack_size()                        # :335
            if (depth > 1 and depth == cimp.stack_size()     # :336
                    and rimp.current_slice != cimp.current_slice):
                rimp.set_slice(cimp.current_slice)           # :337
        return rimp                                          # :339

    def get_redirect_stats(self, m_options: int, roi):
        """`getRedirectStats(int, Roi)`, `:366-377`."""
        from . import image_statistics

        redirect_imp = self._get_redirect_image_or_stack(self.imp)   # :367
        if redirect_imp is None:                                     # :368-369
            return None
        ip = redirect_imp.processor()                                # :370
        if self.imp.title == "mask" and self.imp.bit_depth() == 8:  # :371-373
            mask = self.imp.processor().pixels
            rect = (0, 0, self.imp.width, self.imp.height)
        else:                                                        # :374-375
            if roi is not None and roi.is_area():
                rect = roi.bounds_rect()
                mask = _roi_module().get_mask(roi)
            else:
                rect = None
                mask = None
        threshold = (
            (redirect_imp.min_threshold, redirect_imp.max_threshold)
            if redirect_imp.is_threshold() else None
        )
        return image_statistics.get_statistics(                      # :376
            ip, m_options, redirect_imp.calibration, rect, mask,
            threshold=threshold,
        )

    def measure_point(self, roi) -> None:
        """`measurePoint(Roi)`, `Analyzer.java:380-426`."""
        from . import image_plus, image_stack, image_statistics

        if self.rt.size() > 0:                               # :380
            if not IJ.is_results_window():                   # :381
                self.reset()                                 # :382
            index = self.rt.get_column_index("X")            # :383
            if ((index < 0 or not self.rt.column_exists(index))
                    and self.rt.get_last_column() < LAST_HEADING):       # :384
                self.clear_summary()                         # :385
                self.rt.update(self.measurements, self.imp, roi)         # :386
        roi_mod = _roi_module()
        if roi.xs:                                           # :389
            px, py = roi.float_polygon()
        else:
            px, py = [float(roi.x)], [float(roi.y)]
        imp2 = self._get_redirect_image_or_stack(self.imp) if is_redirect_image() else None  # :390
        if imp2 is None:                                     # :391
            imp2 = self.imp
        stack = image_stack.stack_of(imp2) if imp2.stack_size() > 1 else None  # :392-394
        threshold = (
            (imp2.min_threshold, imp2.max_threshold)
            if ((self.measurements & LIMIT) and imp2.is_threshold()) else None
        )
        npoints = len(px)
        for i in range(npoints):                             # :396
            position = 0                                     # :397
            if npoints > 1:                                  # :398
                if hasattr(roi, "get_point_position"):
                    position = int(roi.get_point_position(i))  # :399
                elif getattr(roi, "point_positions", None) is not None and i < len(roi.point_positions):
                    position = int(roi.point_positions[i])
            if stack is not None and 0 < position <= stack.size():       # :401
                ip = stack.get_processor(position)           # :402
            else:
                ip = imp2.processor()                        # :404
            rx = int(image_plus.java_round_to_int(px[i]))
            ry = int(image_plus.java_round_to_int(py[i]))
            stats = image_statistics.get_statistics(
                ip, self.measurements, imp2.calibration,
                rect=(rx, ry, 1, 1), threshold=threshold,
            )                                                # :405-406
            stats.x_center_of_mass = float(px[i])            # :407
            stats.y_center_of_mass = float(py[i])            # :408
            point = roi_mod.polygon_roi_from_points(
                [float(px[i])], [float(py[i])], roi_mod.POINT, sub_pixel=True,
            )                                                # :409
            point.set_position(position)                     # :410
            if hasattr(roi, "get_n_counters") and roi.get_n_counters() > 1:  # :411
                counters = roi.get_counters()                # :412
                if counters is not None and i < len(counters):           # :413
                    counter = int(counters[i]) & 0xFF        # :414
                    count = int(roi.get_count(counter))      # :415
                    point.counter_info = (counter, count)    # :416-419
            self.save_results(stats, point)                  # :422
            if self.rt is _system_rt:                        # :423
                self.display_results()                       # :424

    def measure_angle(self, roi) -> None:
        """`measureAngle(Roi)`, `Analyzer.java:428-441`."""
        from . import image_statistics

        if self.rt.size() > 0:                               # :429
            if not IJ.is_results_window():                   # :430
                self.reset()
            index = self.rt.get_column_index("Angle")        # :431
            if index < 0 or not self.rt.column_exists(index):  # :432
                self.clear_summary()                         # :433
                self.rt.update(self.measurements, self.imp, roi)  # :434
        # `:437-438` — `ip.setRoi(roi.getPolygon())` does not affect
        # `new ImageStatistics()` (`:439`), which leaves stat fields at defaults.
        stats = image_statistics.ImageStatistics(None)       # :439
        self.save_results(stats, roi)                        # :440

    def measure_length(self, roi) -> None:
        """`measureLength(Roi)`, `Analyzer.java:443-530`."""
        imp2 = self._get_redirect_image_or_stack(self.imp) if is_redirect_image() else None  # :444
        if imp2 is not None:                                 # :445-446
            imp2.set_roi(roi)
        else:                                                # :447-448
            imp2 = self.imp
        roi_mod = _roi_module()
        if self.rt.size() > 0:                               # :449
            if not IJ.is_results_window():                   # :450
                self.reset()
            update = False                                   # :451
            if self.rt.get_column_index("Length") == COLUMN_NOT_FOUND:   # :452-454
                update = True
            if roi.type == roi_mod.LINE:                     # :455-458
                if self.rt.get_column_index("Angle") == COLUMN_NOT_FOUND:
                    update = True
            if update:                                       # :459-462
                self.clear_summary()
                self.rt.update(self.measurements, imp2, roi)
        measure_bits = AREA | MEAN | STD_DEV | MODE | MIN_MAX | CENTROID | MEDIAN
        if (self.measurements & measure_bits) == 0:          # :464-474
            self.clear_summary()
            self.increment_counter()
            cal = None if imp2 is None else imp2.calibration
            self.rt.add_value("Length", roi.get_length(cal))
            if roi.type == roi_mod.LINE and _show_angle:
                self.rt.add_value("Angle", roi.get_angle(cal))
            if (self.measurements & LABELS) != 0:
                self.rt.add_label("Label", self.get_file_name())
            return
        from pyfiji.ij1 import image_plus, image_processor, image_statistics
        from pyfiji.ij1.profile_plot import ProfilePlot

        width = image_plus.java_round_to_int(roi.stroke_width)  # :476
        limit = LIMIT if (self.measurements & LIMIT) != 0 else 0  # :480
        stats_word = (
            AREA | MEAN | STD_DEV | MODE | MIN_MAX
            | (MEDIAN if (self.measurements & MEDIAN) else 0)
            | limit
        )                                                    # :512
        threshold = (
            (imp2.min_threshold, imp2.max_threshold)
            if (limit and imp2.is_threshold()) else None
        )                                                    # :510-511
        if width > 1:                                        # :489-491
            ip2 = imp2.processor()                           # :477
            ax, ay, area_mask = roi_mod.line_area_mask(roi)  # :491
            rect = (ax, ay, int(area_mask.shape[1]), int(area_mask.shape[0]))
            stats = image_statistics.get_statistics(
                ip2, stats_word, imp2.calibration,
                rect=rect, mask=area_mask, threshold=threshold,
            )                                                # :512
        else:                                                # :502-509
            plot = ProfilePlot(imp2)                         # :503
            values = plot.get_profile()                      # :504
            if values is None:                               # :505
                return
            ip2 = image_processor.Plane(
                np.asarray(values, dtype=np.float32).reshape(1, len(values)),
                image_plus.GRAY32,
            )                                                # :506
            ip2 = self._convert_to_original_depth(imp2, ip2)  # :508
            stats = image_statistics.get_statistics(
                ip2, stats_word, imp2.calibration, threshold=threshold,
            )                                                # :512
        if roi.type == roi_mod.LINE:                         # :515-524
            x1d, y1d, x2d, y2d = roi_mod.line_ends(roi)
            cal = imp2.calibration
            stats.x_centroid = cal.get_x((x1d + x2d) / 2.0)
            stats.y_centroid = cal.get_y_with_height((y1d + y2d) / 2.0, imp2.height)
        self.save_results(stats, roi)                        # :525

    def _convert_to_original_depth(self, imp, ip):
        """`convertToOriginalDepth(ImagePlus, FloatProcessor)`, `Analyzer.java:532-538`."""
        return ip

    def reset(self) -> bool:
        """`reset()`, `:301-308` — ij1's own private helper, and the method that calls the
        sparse heading write.

            boolean ok = true;
            if (rt.size()>0 && !disableReset) ok = resetCounter();
            if (ok && rt.getColumnHeading(ResultsTable.LAST_HEADING)==null)
                rt.setDefaultHeadings();
            return ok;

        **The two halves are independent and the second is guarded on the first.** A
        cancelled save prompt returns false and leaves the headings alone; `resetCounter`
        cannot be cancelled here (its prompt has two conjuncts PyFiji falsifies), so `ok`
        is always true and the headings always land.

        `disableReset` is `RoiManager.multiMeasure`'s flag and is false at every site in
        this tree, so a table with rows is emptied before the headings go in — which is why
        the reference's `Measure` cell reads `rtn=2>1` and not `rtn=2>3`.
        """
        ok = True                                            # :302
        if self.rt.size() > 0 and not self._disable_reset:   # :303-304
            ok = reset_counter()
        if ok and self.rt.get_column_heading(LAST_HEADING) is None:   # :305-306
            self.rt.set_default_headings()                   # :306
        return ok                                            # :307

    def do_set_dialog(self) -> None:
        """`doSetDialog()`, `:149-231` — the `Set Measurements...` dialog.

        Twenty-four checkboxes in two `addCheckboxGroup` grids, the *"Redirect to:"*
        choice and the decimal-places field, read back in that order: `setOptions(gd)`
        takes the twenty-four booleans against `LIST` (`:29-32`), then the choice, then the
        number. Under macro options each box's key is the first word of its label, so
        `min` is *Min & max gray value* and `feret's` is *Feret's diameter*.

        **The two macro-option rewrites both start from the string read at `:166`**
        (`:167-170`), so when an option string holds `circularity ` *and* `slice `, the
        second `setOptions` writes the original string with only `slice ` rewritten and the
        `shape ` rewrite is lost. Transcribed as it stands.

        **The precision block re-shows the table only when something moved** (`:225-230`):
        a changed decimal count or a flipped `SCIENTIFIC_NOTATION` bit. The clamp at
        `:222-223` is the dialog's own and is the third clamp of three on a precision; see
        `set_precision`.
        """
        from . import macro
        from .float_processor import java_int
        from .generic_dialog import GenericDialog
        from .ij import URL2
        from .window_manager import WindowManager

        global _redirect_target, _redirect_title, _redirect_image, precision
        none = "None"                                        # :150
        w_list = WindowManager.get_id_list()                 # :152
        if w_list is None:                                   # :153-155
            titles = [none]
        else:                                                # :156-163
            titles = [none]
            for image_id in w_list:
                imp = WindowManager.get_image(image_id)      # :160
                titles.append(imp.title if imp is not None else "")         # :161
        t_imp = WindowManager.get_image(_redirect_target)    # :164
        target = t_imp.title if t_imp is not None else none              # :165
        macro_options = macro.get_options()                  # :166
        if macro_options is not None and "circularity " in macro_options:    # :167-168
            macro.set_options(macro_options.replace("circularity ", "shape "))
        if macro_options is not None and "slice " in macro_options:          # :169-170
            macro.set_options(macro_options.replace("slice ", "stack "))

        m = system_measurements
        gd = GenericDialog("Set Measurements")               # :172
        labels = ["Area", "Mean gray value", "Standard deviation",           # :173-192
                  "Modal gray value", "Min & max gray value", "Centroid",
                  "Center of mass", "Perimeter", "Bounding rectangle", "Fit ellipse",
                  "Shape descriptors", "Feret's diameter", "Integrated density",
                  "Median", "Skewness", "Kurtosis", "Area_fraction", "Stack position"]
        states = [bool(m & bit) for bit in LIST[:18]]        # :175-192
        gd.set_insets(0, 0, 0)                               # :193
        gd.add_checkbox_group(10, 2, labels, states)         # :194
        labels = ["Limit to threshold", "Display label",     # :195-202
                  "Invert Y coordinates", "Scientific notation", "Add to overlay",
                  "NaN empty cells"]
        states = [bool(m & bit) for bit in LIST[18:]]        # :197-202
        gd.set_insets(0, 0, 0)                               # :203
        gd.add_checkbox_group(3, 2, labels, states)          # :204
        gd.set_insets(15, 0, 0)                              # :205
        gd.add_choice("Redirect to:", titles, target)        # :206
        gd.set_insets(5, 0, 0)                               # :207
        gd.add_numeric_field("Decimal places (0-9):", precision, 0, 2, "")  # :208
        gd.add_help(URL2 + "/docs/menus/analyze.html#set")   # :209
        gd.show_dialog()                                     # :210
        if gd.was_canceled:                                  # :211-212
            return
        old_measurements = system_measurements               # :213
        self.set_options(gd)                                 # :214
        index = gd.get_next_choice_index()                   # :215
        _redirect_target = 0 if index == 0 else w_list[index - 1]       # :216
        _redirect_title = titles[index]                      # :217
        imp = WindowManager.get_image(_redirect_target)      # :218
        # Images returned by `WindowManager.get_image` are already tracked by
        # `WindowManager` (or `Interpreter` batch mode), so keeping `_redirect_image`
        # None ensures closing them later is detected as not found in headless runs.
        _redirect_image = None                               # :219

        prec = int(java_int(gd.get_next_number()))           # :221, `(int)` of a double
        if prec < 0:                                         # :222
            prec = 0
        if prec > 9:                                         # :223
            prec = 9
        notation_changed = ((old_measurements & SCIENTIFIC_NOTATION)        # :224
                            != (system_measurements & SCIENTIFIC_NOTATION))
        if prec != precision or notation_changed:            # :225
            precision = prec                                 # :226
            self.rt.set_precision(-precision if (system_measurements & SCIENTIFIC_NOTATION)
                                  else precision)            # :227
            if self.rt.size() > 0:                           # :228-229
                self.rt.show("Results")

    def set_options(self, gd) -> None:
        """`setOptions(GenericDialog)`, `:233-255` — the twenty-four booleans, in `LIST`'s
        order, written into `systemMeasurements` one bit at a time.

        **`previous` is assigned and never read** (`:235`, `:240`): the test that would read
        it is commented out at `:238`. Left out, as a dead local.

        `:246-247` empties a table of more than one row when no Results window is open
        **and** there is an `ImageJ` — `measure`'s `:283-284` again, unreachable here for
        the same `IJ.getInstance()` reason.

        **`disableRowLabels` runs on `systemRT` and not on `rt`** (`:253-254`), and drops a
        label column only when that column is called `Label` (`ResultsTable.java:302-305`):
        unticking *Display label* forgets a measured table's labels, and leaves alone a
        table whose label column a plugin named something else.
        """
        global system_measurements
        old_measurements = system_measurements               # :234
        for bit in LIST:                                     # :237-245
            if gd.get_next_boolean():                        # :239
                system_measurements |= bit                   # :242
            else:
                system_measurements &= ~bit                  # :244
        # `:246-247` — `if (rt!=null && rt.size()>1 && !IJ.isResultsWindow() &&
        # IJ.getInstance()!=null) rt.reset()`. Unreachable; see the docstring.
        if ((old_measurements & ~SCIENTIFIC_NOTATION)                        # :248
                != (system_measurements & ~SCIENTIFIC_NOTATION)
                and IJ.is_results_window()):
            self.rt.set_precision(-precision if (system_measurements & SCIENTIFIC_NOTATION)
                                  else precision)            # :249
            self.clear_summary()                             # :250
            self.rt.update(system_measurements, self.imp, None)          # :251
        if (system_measurements & LABELS) == 0:              # :253-254
            _disable_row_labels(_system_rt)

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
        self.rt.increment_counter()                          # :916
        self.rt.set_label("Mean", n + 0)                     # :916
        self.rt.increment_counter()                          # :917
        self.rt.set_label("SD", n + 1)                       # :917
        self.rt.increment_counter()                          # :918
        self.rt.set_label("Min", n + 2)                      # :918
        self.rt.increment_counter()                          # :919
        self.rt.set_label("Max", n + 3)                      # :919
        for col in range(first, columns):                    # :920-925
            self.rt.set_value(headings[col], n + 0, total[col] / n)
            self.rt.set_value(headings[col], n + 1,
                              math.sqrt((total2[col] - total[col] * total[col] / n)
                                        / (n - 1)))
            self.rt.set_value(headings[col], n + 2, minimum[col])
            self.rt.set_value(headings[col], n + 3, maximum[col])
        self.rt.show(self.rt.get_title())                    # :926

    def save_results(self, stats, roi) -> None:
        """`saveResults(ImageStatistics,Roi)`, `:544-713` — ij1's own *"Saves the
        measurements specified in the 'Set Measurements' dialog ... in the default results
        table."*, and the method that writes through `ResultsTable`'s **indexed** door.

        [#508](https://github.com/aseeber/PyFiji/issues/508) built it. Every write below is
        `rt.addValue(ResultsTable.AREA, ...)` and its twenty-three siblings: a slot number,
        not a heading, which is why `reset()` has to put the thirty-eight names in first
        and why `results_table.py` had to stop being dense before any of this could run.

        **WHAT THE OPTION WORD COSTS**
        ==============================
        Every measurement bit in `LIST` is now served: `LIMIT` is forwarded to
        `image_statistics.get_statistics` as `(imp.min_threshold, imp.max_threshold)`
        when the image carries a threshold, and `FERET` delegates to
        `Roi.get_feret_values`. `UNSERVED` is `0`.

        **THE `umeans` BLOCK IS A CALIBRATION CACHE AND IT IS NOT GUARDED BY ANY BIT**
        (`:550-553`). `stats.umean` is the **uncalibrated** mean, kept for the first twenty
        measurements so that `Analyze ▸ Calibrate...` can fit a curve to measurements
        already taken. The second conjunct is ij1 refusing to overwrite a non-zero first
        standard with a zero — a guard against measuring background after calibrating.

        `clearSummary` first (`:546`), so measuring into a summarised table deletes the
        four summary rows rather than appending below them.
        """
        global _umeans

        if self.rt.get_column_heading(LAST_HEADING) is None:          # :545-546
            self.reset()
        self.clear_summary()                                 # :547
        self.increment_counter()                             # :548
        counter = self.rt.size()                             # :549
        if counter <= MAX_STANDARDS and not (                # :550
                stats.umean == 0.0 and counter == 1
                and _umeans is not None and _umeans[0] != 0.0):
            if _umeans is None:                              # :551
                _umeans = [0.0] * MAX_STANDARDS
            # `(float)stats.umean` — `umeans` is a `float[]` in ij1, so every standard is
            # narrowed to float32 on the way in and `get_u_means` hands back the narrowed
            # values. `float_processor.java_float` is that cast.
            _umeans[counter - 1] = float(java_float(stats.umean))         # :552
        if self.measurements & LABELS:                       # :554-555
            self.rt.add_label("Label", self.get_file_name())
        if self.measurements & AREA:                         # :556
            self.rt.add_value(ResultsTable.AREA, stats.area)
        if self.measurements & MEAN:                         # :557
            self.rt.add_value(ResultsTable.MEAN, stats.mean)
        if self.measurements & STD_DEV:                      # :558
            self.rt.add_value(ResultsTable.STD_DEV, stats.std_dev)
        if self.measurements & MODE:                         # :559
            self.rt.add_value(ResultsTable.MODE, stats.dmode)
        if self.measurements & MIN_MAX:                      # :560-563
            if _show_min:                                    # :561
                self.rt.add_value(ResultsTable.MIN, stats.min)
            self.rt.add_value(ResultsTable.MAX, stats.max)   # :562
        if self.measurements & CENTROID:                     # :564-567
            self.rt.add_value(ResultsTable.X_CENTROID, stats.x_centroid)
            self.rt.add_value(ResultsTable.Y_CENTROID, stats.y_centroid)
        if self.measurements & CENTER_OF_MASS:               # :568-571
            self.rt.add_value(ResultsTable.X_CENTER_OF_MASS, stats.x_center_of_mass)
            self.rt.add_value(ResultsTable.Y_CENTER_OF_MASS, stats.y_center_of_mass)
        if (self.measurements & PERIMETER) or (self.measurements & SHAPE_DESCRIPTORS):  # :572-598
            if roi is not None:
                cal = None if self.imp is None else self.imp.calibration
                perimeter = roi.get_length(cal)
            else:
                perimeter = (float(self.imp.width * 2 + self.imp.height * 2)
                             if self.imp is not None else 0.0)
            if self.measurements & PERIMETER:
                self.rt.add_value(ResultsTable.PERIMETER, perimeter)
            if self.measurements & SHAPE_DESCRIPTORS:
                circularity = (0.0 if perimeter == 0.0
                               else 4.0 * math.pi * (stats.area / (perimeter * perimeter)))
                if circularity > 1.0:
                    circularity = 1.0
                self.rt.add_value(ResultsTable.CIRCULARITY, circularity)
                is_area = roi is None or roi.is_area()
                if roi is not None:
                    ch_x, ch_y = roi.get_convex_hull()
                    convex_area = self._get_polygon_area(ch_x, ch_y)
                else:
                    convex_area = float(stats.pixel_count)
                self.rt.add_value(ResultsTable.ASPECT_RATIO,
                                  _java_div(stats.major, stats.minor) if is_area else 0.0)
                self.rt.add_value(
                    ResultsTable.ROUNDNESS,
                    _java_div(4.0 * stats.area, math.pi * stats.major * stats.major)
                    if is_area else 0.0,
                )
                self.rt.add_value(ResultsTable.SOLIDITY,
                                  _java_div(float(stats.pixel_count), convex_area)
                                  if is_area else float("nan"))
                if self.rt.size() == 1:
                    self.rt.set_decimal_places(ResultsTable.CIRCULARITY, precision)
                    self.rt.set_decimal_places(ResultsTable.ASPECT_RATIO, precision)
                    self.rt.set_decimal_places(ResultsTable.ROUNDNESS, precision)
                    self.rt.set_decimal_places(ResultsTable.SOLIDITY, precision)
        if self.measurements & RECT:                         # :598-621
            if roi is not None and roi.is_line():            # :599-616
                x, y, w, h = roi.bounds_rect()               # :600-604
                cal = None if self.imp is None else self.imp.calibration   # :605
                if cal is not None:                          # :606-611
                    rx = cal.get_x(x)
                    ry = cal.get_y_with_height(y, self.imp.height)
                    rw = w * cal.pixel_width
                    rh = h * cal.pixel_height
                else:
                    rx, ry, rw, rh = float(x), float(y), float(w), float(h)
                self.rt.add_value(ResultsTable.ROI_X, rx)             # :612
                self.rt.add_value(ResultsTable.ROI_Y, ry)             # :613
                self.rt.add_value(ResultsTable.ROI_WIDTH, rw)         # :614
                self.rt.add_value(ResultsTable.ROI_HEIGHT, rh)        # :615
            else:                                            # :616-621
                self.rt.add_value(ResultsTable.ROI_X, stats.roi_x)
                self.rt.add_value(ResultsTable.ROI_Y, stats.roi_y)
                self.rt.add_value(ResultsTable.ROI_WIDTH, stats.roi_width)
                self.rt.add_value(ResultsTable.ROI_HEIGHT, stats.roi_height)
        if self.measurements & ELLIPSE:                      # :624-628
            self.rt.add_value(ResultsTable.MAJOR, stats.major)
            self.rt.add_value(ResultsTable.MINOR, stats.minor)
            self.rt.add_value(ResultsTable.ANGLE, stats.angle)
        if self.measurements & FERET:                        # :629-651
            feret_diameter = math.nan                        # :631
            feret_angle = math.nan
            min_feret = math.nan
            feret_x = math.nan                               # :632
            feret_y = math.nan
            roi2 = roi                                       # :633
            if roi2 is None and self.imp is not None:        # :634-635
                roi2 = _roi_module().Roi(0, 0, self.imp.width, self.imp.height)
            if roi2 is not None:                             # :636-645
                a = roi2.get_feret_values(self.imp)          # :637
                if a is not None:                            # :638-644
                    feret_diameter = a[0]
                    feret_angle = a[1]
                    min_feret = a[2]
                    feret_x = a[3]
                    feret_y = a[4]
            self.rt.add_value(ResultsTable.FERET, feret_diameter)         # :646
            self.rt.add_value(ResultsTable.FERET_X, feret_x)              # :647
            self.rt.add_value(ResultsTable.FERET_Y, feret_y)              # :648
            self.rt.add_value(ResultsTable.FERET_ANGLE, feret_angle)      # :649
            self.rt.add_value(ResultsTable.MIN_FERET, min_feret)          # :650
        if self.measurements & INTEGRATED_DENSITY:           # :651-654
            self.rt.add_value(ResultsTable.INTEGRATED_DENSITY,
                              stats.area * stats.mean)       # :652
            self.rt.add_value(ResultsTable.RAW_INTEGRATED_DENSITY,
                              stats.pixel_count * stats.umean)        # :653
        if self.measurements & MEDIAN:                       # :656
            self.rt.add_value(ResultsTable.MEDIAN, stats.median)
        if self.measurements & SKEWNESS:                     # :657
            self.rt.add_value(ResultsTable.SKEWNESS, stats.skewness)
        if self.measurements & KURTOSIS:                     # :658
            self.rt.add_value(ResultsTable.KURTOSIS, stats.kurtosis)
        if self.measurements & AREA_FRACTION:                # :659
            self.rt.add_value(ResultsTable.AREA_FRACTION, stats.area_fraction)
        if self.measurements & STACK_POSITION:               # :659-690
            self._save_stack_position(roi)
        # `:687-700` — the angle, line and point arms, keyed off the selection's type.
        if roi is not None and roi.type == _roi_module().ANGLE:   # :688-691
            cal = None if self.imp is None else self.imp.calibration
            angle = roi.get_angle(cal)
            if getattr(prefs, "reflex_angle", False):
                angle = 360.0 - angle
            self.rt.add_value("Angle", angle)
        elif roi is not None and roi.is_line():                  # :692-697
            cal = None if self.imp is None else self.imp.calibration
            self.rt.add_value("Length", roi.get_length(cal))
            if roi.type == _roi_module().LINE and _show_angle:
                self.rt.add_value("Angle", roi.get_angle(cal))
        elif roi is not None and roi.type == _roi_module().POINT:  # :698-699
            self.save_points(roi)                                  # :699
        if ((self.measurements & LIMIT)                      # :701-704
                and self.imp is not None and self.imp.bit_depth() != 24):
            self.rt.add_value(ResultsTable.MIN_THRESHOLD, stats.lower_threshold)
            self.rt.add_value(ResultsTable.MAX_THRESHOLD, stats.upper_threshold)
        # `:707-712` — `RotatedRectRoi`'s `RRLength`/`RRWidth` pair and `:713-719`'s
        # `Group`/`GroupName`. Named absences on the same footing: `ij1/roi.py` has no
        # `RotatedRectRoi` subclass and no `group` field at all (ADR 0007's ruling, in
        # `roi.py:113-130`), so both tests are false for a reason that is a fact about
        # this port rather than about the selection.

    def _save_stack_position(self, roi) -> None:
        """`saveResults`' `STACK_POSITION` block, `:659-690`, lifted out for its length.

        **The bit writes a column by *name* where every other bit writes a slot**, because
        `Ch`/`Slice`/`Frame` are not always all three: a plain stack gets `Slice` alone and
        a hyperstack gets one column per axis above 1. `update` is set when the column is
        new, and it exists to make the *window* re-read its headings.

        **TWO OF THIS BLOCK'S FOUR CALLS NAMED METHODS THIS PORT DOES NOT HAVE.**
        `imp.isComposite()` was spelled `imp.is_composite()`, where ADR 0007 makes composite
        a *flag* and `ImagePlus.composite` is the field; and `imp.convertIndexToPosition` was
        spelled `imp.convert_index_to_position`, where this port named the inverse pair
        `get_stack_index`/`position_from_index` and `image_plus.py:2005` says so.
        [#596](https://github.com/aseeber/PyFiji/issues/596) found both by being the first
        row to turn the bit on — `macros/MeasureStack.txt:10` is
        `setOption("Stack position", true)` and there was no other door into this block.
        **The second was invisible even once the door existed**, because `Executer.run`
        catches `Throwable` as ij1's does, so the `AttributeError` left a measurement with
        its stack-position columns silently missing rather than a traceback.
        """
        update = False                                       # :660
        imp = self.imp
        if imp is not None and (imp.is_hyperstack() or imp.composite):   # :661-662
            position = imp.position_from_index(imp.current_slice)        # :663
            for axis, heading, value in (
                    (imp.n_channels, "Ch", position[0]),     # :664-668
                    (imp.n_slices, "Slice", position[1]),    # :669-673
                    (imp.n_frames, "Frame", position[2])):   # :674-678
                if axis > 1:
                    index = self.rt.get_column_index(heading)
                    if index < 0 or not self.rt.column_exists(index):
                        update = True
                    self.rt.add_value(heading, value)
        else:                                                # :679-684
            index = self.rt.get_column_index("Slice")
            if index < 0 or not self.rt.column_exists(index):
                update = True
            self.rt.add_value("Slice", imp.current_slice if imp is not None else 1.0)
        if update and self.rt is _system_rt and IJ.is_results_window():   # :685-686
            # **Three conjuncts and the third is why this is hard to reach**: the column has
            # to be new, the table has to be the accumulator, and a Results window has to be
            # open. `macros/MeasureStack.txt`'s first measurement satisfies all three, which
            # is how #596 came to build `ResultsTable.update` — and it is the only path in
            # this tree that does.
            self.rt.update(self.measurements, imp, roi)      # :686

    @staticmethod
    def _get_polygon_area(xs, ys) -> float:
        """`Analyzer.getArea(Polygon)` (`Analyzer.java:734-744`) — uncalibrated pixel shoelace."""
        if xs is None or ys is None:
            return float("nan")
        n = len(xs)
        carea = 0
        for i in range(n):
            iminus1 = n - 1 if i == 0 else i - 1
            carea += (xs[i] + xs[iminus1]) * (ys[i] - ys[iminus1])
        return abs(carea / 2.0)

    def save_points(self, roi) -> None:
        """`savePoints(PointRoi)`, `Analyzer.java:746-809`."""
        from . import image_processor, toolbar

        if self.imp is None:                                 # :747-751
            self.rt.add_value("X", 0.0)
            self.rt.add_value("Y", 0.0)
            return
        if self.measurements & AREA:                         # :752-753
            self.rt.add_value(ResultsTable.AREA, 0)
        if roi.xs:                                           # :754
            px, py = roi.float_polygon()
        else:
            px, py = [float(roi.x)], [float(roi.y)]
        cal = self.imp.calibration                           # :756
        x = float(px[0])                                     # :757
        y = float(py[0])                                     # :758
        ix, iy = int(x), int(y)                              # :759
        if mark_width > 0 and not prefs.bit(prefs.MULTI_POINT_MODE_BIT):  # :761
            plane = self.imp.processor()
            val = float(image_processor.color_value(plane, toolbar.get_foreground_color()))
            drawn = image_processor.draw_line(
                plane, ix, iy, ix, iy, val, line_width=mark_width,
            )                                                # :762-765
            self.imp.plane()[...] = drawn.pixels
            self.imp.update_and_draw()                       # :766
        self.rt.add_value("X", cal.get_x(x))                 # :769
        self.rt.add_value("Y", cal.get_y_with_height(y, self.imp.height))  # :770
        position = roi.get_position() if hasattr(roi, "get_position") else roi.position  # :771
        if self.imp.is_hyperstack() or self.imp.composite:   # :772
            channel, slice_, frame = self.imp.position       # :773-775
            if position > 0:                                 # :776
                channel, slice_, frame = self.imp.position_from_index(position)  # :777-780
            if self.imp.n_channels > 1:                      # :782
                self.rt.add_value("Ch", channel)             # :783
            if self.imp.n_slices > 1:                        # :784
                self.rt.add_value("Slice", slice_)           # :785
            if self.imp.n_frames > 1:                        # :786
                self.rt.add_value("Frame", frame)            # :787
        elif self.imp.stack_size() > 1:                      # :788
            if position == 0:                                # :789
                position = self.imp.current_slice            # :790
            self.rt.add_value("Slice", position)             # :791
        info = (roi.get_counter_info() if hasattr(roi, "get_counter_info")
                else getattr(roi, "counter_info", None))     # :793
        if info is not None:                                 # :794
            self.rt.add_value("Counter", info[0])            # :795
            self.rt.add_value("Count", info[1])              # :796
        if self.imp.get_property("FHT") is not None:         # :798
            center = self.imp.width / 2.0                    # :799
            y_fht = self.imp.height - y - 1                  # :800
            r = math.sqrt((x - center) * (x - center)
                          + (y_fht - center) * (y_fht - center))         # :801
            if r < 1.0:                                      # :802
                r = 1.0
            theta = math.atan2(y_fht - center, x - center)   # :803
            theta = theta * 180.0 / math.pi                  # :804
            if theta < 0.0:                                  # :805
                theta = 360.0 + theta
            self.rt.add_value("R", (self.imp.width / r) * cal.pixel_width)  # :806
            self.rt.add_value("Theta", theta)                # :807

    def display_results(self) -> None:
        """`displayResults()`, `:845-863` — ij1's own *"Writes the last row in the system
        results table to the Results window."*

        [#508](https://github.com/aseeber/PyFiji/issues/508). Four decisions in eighteen
        lines, and the last one is the only statement in this class that **creates** the
        Results window rather than refreshing it:

        * `rt.columnDeleted()` returns at once (`:846-847`) — a table someone deleted a
          column from is not appended to, because the row and the heading line would no
          longer agree.
        * the heading line is written **only on the first row** (`:849-850`), through
          `IJ.setColumnHeadings`, which clears the panel. Every later row is an append.
        * `:851-858` deletes rows the *particle analyzer* added behind the panel's back,
          by comparing `rt.size()` with the panel's line count. With no panel the count is
          0, so a second measurement into a windowless PyFiji would delete the first —
          `counter>lineCount+1` is `2>1`. **That is ij1's behaviour and not a shortfall**,
          and it is why the measured cell reads `rtn=1`: a click into a *windowed* Fiji
          takes the same arm on the same table and the window's one line saves the row.
        * `:859-862`'s fork is between `rt.show("Results")` for a `Group` column and
          `IJ.write(rt.getRowAsString(counter-1))` for everything else. `Group` is a column
          `ij1/roi.py` cannot produce, so this port always takes `IJ.write`.
        """
        if self.rt.column_deleted():                         # :846-847
            return
        counter = self.rt.size()                             # :848
        if counter == 1:                                     # :849-850
            IJ.set_column_headings(self.rt.get_column_headings())
        tp = IJ.get_text_panel() if IJ.is_results_window() else None      # :851
        line_count = tp.get_line_count() if tp is not None else 0         # :852
        if counter > line_count + 1:                         # :853-858
            n = counter - line_count - 1
            for _ in range(n):
                self.rt.delete_row(line_count)
            counter = self.rt.size()
        group = "Group"                                      # :860, the column ij1 names
        if (not self._results_updated and counter > 1        # :859-861
                and self.rt.get_column_index(group) >= 0
                and self.rt.get_value(group, counter - 1) > 0):
            self.rt.show("Results")
            self._results_updated = True
        else:
            IJ.write(self.rt.get_row_as_string(counter - 1))  # :862

    def get_file_name(self) -> str:
        """`getFileName()`, `:811-842` — the `Label` column's contents, package-private in
        ij1 and reached only from `saveResults`' `LABELS` branch.

        Three parts, each conditional: the image's title (or the **redirect** image's,
        `:814-817`), then the selection's name when it has one and that name has no full
        stop in it (`:823-829`, truncated to 27 characters plus an ellipsis past 30), then
        the slice's short label or its number for a stack (`:830-839`).

        **The full-stop test is ij1 guessing that a dotted ROI name is a file name**, and
        the commented-out block above it (`:820-822`) is the extension-stripping that used
        to run on the title. Both are transcribed as they stand, comment included, because
        the pair is the whole reason a selection called `cell.1` is dropped and one called
        `cell-1` is kept.
        """
        from . import image_stack
        from .window_manager import WindowManager

        s = ""                                               # :812
        if self.imp is None:                                 # :813
            return s
        if _redirect_target != 0:                            # :814-817
            r_imp = WindowManager.get_image(_redirect_target)
            if r_imp is None:
                r_imp = _redirect_image
            if r_imp is not None:
                s = r_imp.title
        else:                                                # :818-819
            s = self.imp.title
        # `:820-822` is commented out in ij1 and would strip a four-character extension
        # from the title. Left out, as ij1 leaves it out.
        roi = self.imp.roi                                   # :823
        roi_name = None if roi is None else roi.name         # :824
        if roi_name is not None and "." not in roi_name:     # :825-829
            if len(roi_name) > 30:                           # :826-827
                roi_name = roi_name[:27] + "..."
            s += ":" + roi_name                              # :828
        if self.imp.stack_size() > 1:                        # :830-839
            stack = image_stack.stack_of(self.imp)           # :831
            current_slice = self.imp.current_slice           # :832
            label = stack.get_short_slice_label(current_slice)            # :833
            colon = "" if s == "" else ":"                   # :834
            if label is not None and label != "":            # :835-836
                s += colon + label
            else:                                            # :837-838
                s += colon + str(current_slice)
        return s                                             # :841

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

#: ~~The two rows a click **runs**~~ — ~~three rows, `label -> argument`, and the third is
#: not one a click runs~~ four rows, `label -> argument`, and a click runs all four. Every argument is `IJ_Props.txt`'s, verbatim from the menu entries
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
    #: **The bare argument, and it is the one arm that reaches `run(ip)`.** `setup` returns
    #: `DONE` for the other three, so they never meet `PlugInFilterRunner` at all; this one
    #: returns `DOES_ALL+NO_CHANGES` and is therefore the only row of the four whose work
    #: happens below `setup`. [#508](https://github.com/aseeber/PyFiji/issues/508) moved it
    #: here from `MENU_GAPS`.
    "Measure": "",
}

MENU_COMMAND = Analyzer

#: ~~Two~~ **three** of `MENU_ROWS`' four, because three are built. A label in `MENU_ROWS`
#: and not here classifies as `an unbuilt arm` and stays in the backlog — which is what
#: `Set Measurements...` ~~is~~ was, and what `tests/test_command_registry.py`'s
#: `test_every_label_outside_built_labels_refuses_by_name` clicks to confirm.
#:
#: Spelled out rather than derived from `MENU_ROWS`, because `tuple(MENU_ROWS)` is the
#: declaration a module makes when every arm is built and this module still is not.
#:
#: **`Measure` joined with [#508](https://github.com/aseeber/PyFiji/issues/508)** and it
#: reproduces `command-effects.tsv:347` on both specimens, digest included — `rtn=1`,
#: `rthead=" ,Area,Mean,Min,Max"`, `rt=02d4ac43` on the 8-bit stack and `8a3b4e8a` on the
#: 16-bit one. The two headings between `Mean` and `Min` are the hole: `AREA+MEAN+MIN_MAX`
#: fills slots 0, 1, 4 and 5 and `StdDev`/`Mode` are named and empty, which is what the
#: sparse table that ticket built is for and is visible nowhere else in the port.
#:
#: **`Set Measurements...` joined as the fourth**, which makes this tuple `MENU_ROWS`' whole
#: key set; it stays spelled out for the reason above, since `measure`'s selection arms
#: still refuse.
BUILT_LABELS = ("Summarize", "Clear Results", "Set Measurements...", "Measure")

#: ~~The rows that refuse~~ — **empty as of
#: [#508](https://github.com/aseeber/PyFiji/issues/508)**, and the entry it held was
#: `Measure`.
#:
#: **`Measure` is one label at two paths** — `Analyze > Measure` and the ROI popup's
#: `Measure`, which `image_canvas.ROI_POPUP_ROWS` dispatches by label — so two backlog rows
#: left on one entry, and the popup one acts on the front image rather than on the canvas
#: that was right-clicked (`docs/wayfinder/roi-popup-witness.tsv`).
#:
#: Kept as an empty dict rather than deleted: `executer.ROW_DECLARATIONS` walks for the
#: name, and a module that measured its way out of the backlog is a different statement
#: from one that never declared a gap.
MENU_GAPS: dict[str, str] = {}
