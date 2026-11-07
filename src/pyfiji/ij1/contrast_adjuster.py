"""TRANSCRIPTION — ij/plugin/frame/ContrastAdjuster.java, `Image > Adjust`'s three windows.

1,362 lines, **three menu rows, and one window**. `Brightness/Contrast...`,
`Window/Level...` and `Color Balance...` are one class at three arguments (`""`, `"wl"`,
`"balance"`), and `run` reads the argument only to decide which widgets the window it is
already standing in gets. [#451](https://github.com/aseeber/PyFiji/issues/451) filed all
three under **a non-image top-level window** naming `ij.plugin.frame.PlugInDialog`;
[#554](https://github.com/aseeber/PyFiji/issues/554) built them, and all three run.

THE ARGUMENT IS NOT A CHEAPER ARM, IT IS A TITLE — AND THAT IS WHY `show_listener` TAKES ONE
===========================================================================================
`IJ.runPlugIn` builds the object and *then* calls `run`, so by the time `:68`'s
`arg.equals("wl")` is evaluated the `java.awt.Dialog` exists and `ContrastPlot plot = new
ContrastPlot()` — a field initialiser at `:27` — has built its `Canvas` too. `run`'s whole
prologue is two assignments and at most one `setTitle` (`:68-75`).

Six of the ten `show_listener` seams in this tree take arguments and **one other passes the
row's own**: `command_finder.CommandFinder.run` hands its `arg` straight through, because
ij1 lets a macro open the finder with a search string already in it
(`CommandFinder.java:476-481`). So *the only seam handed `run(String)`'s parameter* would be
wrong by one, and the claim that survives is the pairing:

    show_listener(arg)  AND  len(MENU_ROWS) > 1

`command_finder` has one label, so its argument decides what the one row **starts with**;
this has three, so the argument decides **which row you clicked**. `ui/main_window`'s
seventy-odd lines of listener methods have no other instance of that, and
`tests/test_contrast_adjuster.py` derives the pair rather than restating it — two earlier
drafts of that test each claimed a wider uniqueness and each was false by a different
module.

**THE SINGLETON DOOR IS THE ONE PLACE `PlugInDialog`'S MISSING FIELD IS LOAD-BEARING**, and
[#499](https://github.com/aseeber/PyFiji/issues/499) predicted it from the other end.
`PlugInFrame.java:10,15` keep their own copy of the title and `PlugInDialog.java` keeps
none, so `getTitle()` on one of these **follows `setTitle`** — which `:78`'s
`!instance.getTitle().equals(getTitle())` depends on absolutely:

    if (instance!=null) {                                      // :77
        if (!instance.getTitle().equals(getTitle())) {         // :78
            ContrastAdjuster ca = instance;
            Prefs.saveLocation(LOC_KEY, ca.getLocation());     // :80
            ca.close();                                        // :81
        } else {
            instance.toFront();                                // :83
            return;                                            // :84
        }
    }

Give `PlugInDialog` the frame's field and that test compares `"B&C"` with `"B&C"` for all
three rows and `Window/Level...` raises the B&C window instead of replacing it. #499 wrote
that sentence as a prediction off two absent lines of Java; `run` below is the code that
would have been wrong, and `tests/test_contrast_adjuster.py` drives the three-way door.

WHAT THE COMMITTED CELLS SAY, AND WHERE EACH OF THE FOUR TERMS COMES FROM
=========================================================================
`command-effects.tsv:155-157`, both specimens. All three rows move exactly four watched
terms and no pixel key:

    wins      Results -> Results, B&C     WindowManager.addWindow(this) (:89)
    dlg       ContrastAdjuster[B&C]       show() (:246) -- the window itself
    undo      1 -> 0                      Undo.reset() (:339), from setup() at :251
    img.thr   51-199 -> none              setMinAndMax(imp,min2,max2) (:365)

(the `wins` cell spells its two window titles pipe-separated; it is written with a comma
here because a backslash in a docstring is an escape sequence and not a table.)

**THE FOURTH TERM FOUND A DEFECT IN A METHOD 462 TICKETS OLD.** The threshold term is two
different statements on the two specimens and the same effect:
`ByteProcessor.setMinAndMax:472` ends `minThreshold = NO_THRESHOLD;` and
`ShortProcessor.setMinAndMax:276` calls `resetThreshold()`. Both are reached through
`ImagePlus.setDisplayRange` (`ImagePlus.java:3124-3126`, a one-statement delegation to
`ip.setMinAndMax`) from `:365`. `ij1/image_plus.set_display_range` did **not** clear it —
only `reset_min_and_max` did, which [#414](https://github.com/aseeber/PyFiji/issues/414)
fixed after measuring `Bandpass Filter...`'s cell. The partition is identical in both
methods and for the same reason (`ColorProcessor` does not override `setMinAndMax`'s
threshold statement either, because it has no `minThreshold` to clear after baking its
table), so #414's ruling applies unchanged one method along and was never carried there.
Nothing found it because every earlier caller of `set_display_range` was on a row whose
cell carries no `img.thr` term.

**Three of the four are the window and the fourth is below `show()`.** `:251`'s `setup()` is
the statement after `show()`, so a port that produced `undo=0` and `img.thr=none` without a
window would be reproducing the cell by doing the two things the window does *to the image*
while doing none of the three things the reader sees — the false green #318 named from the
other direction. That was #451's argument for refusing above all four rows, and it is why
this landing is the window first and the arithmetic second.

**`Color Balance...`'s specimen-dependence is a coin and this project has already ruled it
one.** `run_order_tiers.KNOWN["Color Balance..."]` carries `stands: False` and the reason:
*"the only field the launches disagree on is `dlg`, and whether a 120 ms sweep catches a
dialog is a coin"*. `command-effects.b.tsv:157` is the cell with `dlg=-`; `a.tsv:157` has
`dlg=ContrastAdjuster[Color]`, and `tools/recorded_defaults.py:250-256` records the same
race running the other way on `Brightness/Contrast...`.

THE THREE ROWS ARE ALSO ONE *INSTANCE*, AND CLICKING TWO OF THEM CLOSES A WINDOW
================================================================================
`:29`'s `private static ContrastAdjuster instance` and `:77-86`. A second click compares
titles: same title takes `:83-84` (`toFront`, and nothing moves), a **different** title
takes `:78-81`, which saves the location and `close()`s the live window before building the
new one. The three rows ask for three different titles, so `docs/wayfinder/the-sixth-door.tsv:14-16`
records all three as `reaches=no` on the `toFront` door — the second of these rows a user
clicks takes the *closing* arm. One window, three labels, and no two of them on screen at
once; `tests/test_contrast_adjuster.py` drives all nine ordered pairs.

WHAT IS NOT TRANSCRIBED: THREE BRANCHES INSIDE A ROW THAT RUNS
==============================================================
`NOT_TRANSCRIBED` below holds three sentences; each names a thing this tree has no line of,
and none of them is reachable from `command-effects.tsv:155-157`, whose specimens are
single-slice, non-composite 8-bit and 16-bit images. `Apply` is the only one of the four
buttons that writes pixels and it is built for exactly that case:

* **RGB** wants `ColorProcessor.caSnapshot` (`ColorProcessor.java:222-229`, two accessors
  ij1's own javadoc labels *"Used by the ContrastAdjuster"*), a second snapshot slot *on
  the processor* that says whether this window in particular took it. It is read at `:342`
  and `:552` and written at `:345` and `:554`, and behind those sit `resetRGB`, `doMasking`,
  `applyRGB`/`applyRGBStack` (`:737-805`) and `plotHistogram`'s three-channel arm. ADR 0007
  gives a `Plane` no mutable snapshot field at all — `image_processor.snapshot` hands the
  pixels **back** to its caller — so this is a storage question and not an arithmetic one.
* **A stack** (`:687-715`) puts up a `ij.gui.YesNoCancelDialog`, ~~*which nothing in this
  tree has*~~ — **built by [#620](https://github.com/aseeber/PyFiji/issues/620)**, so the
  entry is **re-filed one statement on**: what the Yes answer reaches is `:694-712`'s
  per-slice `applyTable` loop over `ImageProcessor.applyTable` with a `snapshot` restore
  around it, and that loop needs the same `snapshotPixels` storage the entry above this one
  is about. The box is no longer the wall; the wall is the thing the box was in front of.
* **`propagate` on a composite** (`:962-979`) walks `CompositeImage.getChannelLut(c)` per
  channel over every open image; the non-composite arm (`:980-990`) is built.

`rgb` is placed at `setupNewImage:342`, the first statement an RGB image reaches, which
costs that image its window and is argued at the table itself.

**A FOURTH SENTENCE WAS WRITTEN, `claim_audit --check` REFUTED IT IN ONE LINE, AND THE
CORRECTION MOVED THE REFUSAL ONE CALL DOWN RATHER THAN DELETING IT.**
`plotHistogram`'s `:626-629` builds a `new StackStatistics(imp2, 256, 0, Math.pow(2,range))`
when the 16-bit range preference is set, and the first draft of this module refused it by
name — *"`ij1/image_statistics.py` has no stack-wide binner"*. It has one:
`image_statistics.stack_statistics`, three whole methods,
[#358](https://github.com/aseeber/PyFiji/issues/358) built them for
`ij.plugin.ContrastEnhancer`'s *Use stack histogram* box and #392 graded them against twelve
specimens. So the call is **made**, and it stops one method further down in
`StackStatistics.doCalculations`'s non-32-bit arm — a refusal `image_statistics.py` already
declares, and whose sentence names this exact caller shape: *ij1 reaches it only through a
custom bin count or a calibrated 16-bit image*. A custom bin count is what `:629` is.

Two findings and they point in opposite directions. The first is #553's
`ij.process.ImageStatistics` repeating one class along: a refusal is a claim about **this
tree**, and the only thing that can check it is a sweep of this tree. The second is that
the correction did not make the arm free — it moved the absence to the module that owns it,
so `claim_audit` sees one claim where the draft would have shipped two, and the sentence a
user eventually reads is the one written by whoever knows what is missing.

Everything else runs: the four sliders (`adjust_min`, `adjust_max`, `adjust_brightness`,
`adjust_contrast`), `Auto` (`auto_range`), `Reset`, `Set` on both the B&C and the W&L
dialogs, `Apply` on a single-slice 8- or 16-bit image, the seven-item channel `Choice`, the
`ContrastPlot` histogram on both its arms and `setup`/`setupNewImage`.

`recordSetMinAndMax` (`:1068-1088`) and `getSixteenBitRanges` (`:1017-1019`) are the two
`public static` doors other classes use; neither is reached from a menu row, and
`ij1/prefs.py`'s `DEFAULT_16BIT_RANGE` already carries the session value `set16bitRange`
writes (`ij1/image_plus.py:2223-2226`). The whole `Recorder` bracket — eight call sites in
this class — is PyFiji's standing absence and not this row's.
"""
from __future__ import annotations

from pyfiji.ij1 import window_manager
from pyfiji.ij1.shortfall import NotTranscribed

AUTO_THRESHOLD = 5000     # ContrastAdjuster.java:22

#: `:19`, `public static final String LOC_KEY = "b&c.loc"` — the one preference key this
#: class writes, and it is written by `close()` (`:1164`) rather than by any of the three
#: rows. `:80` and `:1164` are named absences the way `line_width_adjuster.LOC_KEY`'s are;
#: the key is declared for `memory_monitor.LOC_KEY`'s reason, that a reader finding it
#: absent would have to guess whether that was a reading or an oversight.
#:
#: **Until [#657](https://github.com/aseeber/PyFiji/issues/657) the reason was *"`ij1/
#: prefs.py` has no location family"*, and it is not any more**: that ticket built
#: `Prefs.getLocation`/`saveLocation` for `.memory.loc`. The two statements here are
#: still absent, now on ADR 0022's clause rather than on a missing transcription — each
#: geometry key arrives with the window that writes it, and `B&C`'s window is not this
#: ticket's.
LOC_KEY = "b&c.loc"

#: `:64`, `:71` and `:73` — the three titles one object wears, keyed by the argument the
#: command table sends. **The title is not the label**, which is `color_picker.py`'s note
#: one class along: the row says `Brightness/Contrast...` and the window says `B&C`, and
#: `command-effects.tsv:155-157`'s `dlg=` term reads the title.
#:
#: It is also the key `:78`'s singleton test compares, which is why `run` below reads it out
#: of here rather than off the window it is about to build.
WINDOW_TITLES = {"": "B&C", "wl": "W&L", "balance": "Color"}

#: `:32`, `int sliderRange = 256` — the initial span of every `Scrollbar`, rewritten per
#: image by `setup_new_image`'s ladder (`slider_range_for` below) to a value between 256 and
#: 1706 inclusive. See that function: the upper figure was stated as one more than this
#: before #554 and is enumerated now.
SLIDER_RANGE = 256

#: `:23-25` — the `Choice` that only `arg="balance"` adds, and the `channels` bitmask each
#: item selects. `altChannelLabels` is what `addBalanceChoices` (`:254-263`) offers instead
#: when the current image is a composite, so the same seven slots read two ways.
CHANNEL_LABELS = ("Red", "Green", "Blue", "Cyan", "Magenta", "Yellow", "All")
ALT_CHANNEL_LABELS = ("Channel 1", "Channel 2", "Channel 3", "Channel 4",
                      "Channel 5", "Channel 6", "All")
CHANNEL_CONSTANTS = (4, 2, 1, 3, 5, 6, 7)

#: `:56`, `int channels = 7` — the field's initialiser, which `:74` overwrites with `4` on
#: the `balance` arm alone. Two constants rather than a literal `7` and a literal `4`,
#: because `plot_histogram` and `set_min_and_max` both branch on the value and a reader has
#: to be able to see that `ALL_CHANNELS` is the no-op.
ALL_CHANNELS = 7
RED_CHANNEL = 4

#: `:20-21`, `public static final String[] sixteenBitRanges` — the `Choice` inside the
#: *Set* dialog (`:876`), not inside the window. Public and static because
#: `ij.plugin.Options` reads it for `Edit > Options > Appearance`, which is the row that
#: owns the preference; this class only offers it a second door.
SIXTEEN_BIT_RANGES = ("Automatic", "8-bit (0-255)", "10-bit (0-1023)", "12-bit (0-4095)",
                      "14-bit (0-16383)", "15-bit (0-32767)", "16-bit (0-65535)")

#: `:993-1015` — the index of `SIXTEEN_BIT_RANGES` and the bit count it means, as one table
#: rather than as the two if-ladders ij1 writes. `get16bitRangeIndex` reads it one way and
#: `set16bitRange` the other, and ij1 spells the same seven pairs twice.
SIXTEEN_BIT_DEPTHS = (0, 8, 10, 12, 14, 15, 16)

#: `:217-232` — the four buttons, in the order `GridLayout(0,2,0,0)` lays them out.
BUTTONS = ("Auto", "Reset", "Set", "Apply")

#: `:1085-1086`, `static final int RESET=0, AUTO=1, ...` — `doUpdate`'s switch labels.
#: `THRESHOLD` and `UPDATE` are declared by ij1 and reached by nothing in the file, which is
#: why they are here: a reader counting the switch's arms against this tuple would otherwise
#: find eight and ten and have to go looking.
RESET, AUTO, SET, APPLY, THRESHOLD, MIN, MAX, BRIGHTNESS, CONTRAST, UPDATE = range(10)

#: `:58-59` — the two placeholder strings the min/max labels are *sized* by. `:118` and
#: `:122` build the labels holding eight dashes and `:127` then replaces the field with
#: eight spaces, so every later `update_labels` pads to eight. Both spellings are eight
#: characters wide and only the width is ever read after `:127`, which is the whole reason
#: one variable can hold two different strings.
BLANK_LABEL_8 = "--------"
BLANK_LABEL_8_AFTER = "        "
BLANK_LABEL_12 = "------------"

#: `:29`, `private static ContrastAdjuster instance` — held opaquely, read by `run`'s
#: three-way door and cleared by `closed()`. A module global rather than a class attribute
#: because that is what ij1's `static` is, and because `Executer` builds a fresh object per
#: click: a class attribute would be shadowed by whichever instance wrote it last.
#: `line_width_adjuster.instance` carries the longer form of the argument.
instance = None

#: What `ui/` installs so that this class can open its window — `color_picker.show_listener`'s
#: seam, installed by `ui/main_window.MainWindow.__init__`.
#:
#: **Called with the row's argument**, which `command_finder`'s seam also is and which is
#: load-bearing here in a way it is not there: `""`, `"wl"` and `"balance"` select which
#: widgets `:100-246` hangs in the window, so the window cannot be built before the argument
#: is known. See the module docstring for the pairing that makes this one unique. It returns
#: the window, which becomes `instance`.
show_listener = None


# ---------------------------------------------------------------------------
# Java's two numeric conversions, which Python does not have
# ---------------------------------------------------------------------------

def to_int(value):
    """Java's narrowing `double` -> `int`, JLS 5.1.3 — **and it saturates.**

    `grid._to_int` is the precedent and `float_processor.java_int` the array form; this is
    the scalar one, written over the array one so the tree keeps a single implementation of
    the three arms rather than a third copy of them.

    It is not decoration here. `scale_down` (`:501-505`) and `update_scroll_bars`
    (`:464-499`) both divide by `defaultMax-defaultMin`, which is **zero on a flat image** —
    an 8-bit plane of one value has `defaultMin == defaultMax == 0` through `:362-363`'s
    else-arm only when the ladder is not taken, and a 16-bit one reaches it through
    `getRawStatistics` on constant pixels. Java answers `NaN` or `Infinity` there and casts
    them to `0` and `Integer.MAX_VALUE`; Python raises `ValueError` and `OverflowError`.
    A port that raised would be refusing an image ij1 opens a window on.
    """
    from pyfiji.ij1.float_processor import java_int

    return int(java_int([float(value)])[0])


def divide(numerator, denominator):
    """Java `double` division, which answers `Infinity` and `NaN` where Python raises.

    Written as a function rather than inlined with guards because the three call sites
    (`scale_down`, `contrast_slider_value`, `brightness_slider_value`) all divide by the
    same `defaultMax-defaultMin` and all three would otherwise need the same two-branch
    guard. `0.0/0.0` is `NaN` and `x/0.0` is a signed infinity, which `to_int` above then
    turns into ij1's own answers.
    """
    if denominator == 0.0:
        if numerator == 0.0:
            return float("nan")
        return float("inf") if numerator > 0.0 else float("-inf")
    return numerator / denominator


# ---------------------------------------------------------------------------
# The slider arithmetic, :464-586
# ---------------------------------------------------------------------------

def scale_down(value, default_min, default_max, slider_range):
    """`scaleDown(double)`, ContrastAdjuster.java:501-505 — a value to a slider position.

        if (v<defaultMin) v = defaultMin;
        if (v>defaultMax) v = defaultMax;
        return (int)((v-defaultMin)*(sliderRange-1.0)/(defaultMax-defaultMin));

    The clamp is on the **value** and not on the result, so a display range wider than the
    data's never pushes the thumb past the end — and `sliderRange-1.0` rather than
    `sliderRange` is why the maximum reachable position is one short of the scrollbar's own
    maximum, which is `adjust_max`'s inverse exactly.
    """
    if value < default_min:                                        # :502
        value = default_min
    if value > default_max:                                        # :503
        value = default_max
    return to_int(divide((value - default_min) * (slider_range - 1.0),
                         default_max - default_min))               # :504


def contrast_slider_value(default_min, default_max, minimum, maximum, slider_range):
    """The contrast thumb, ContrastAdjuster.java:465-477 — `updateScrollBars`' first third.

        double mid = sliderRange/2;
        double c = ((defaultMax-defaultMin)/(max-min))*mid;
        if (c>mid)
            c = sliderRange - ((max-min)/(defaultMax-defaultMin))*mid;
        contrast = (int)c;

    **`sliderRange/2` is integer division assigned to a `double`**, so an odd slider range
    — which `slider_range_for`'s `1.6666` multiply can produce, 1024*1.6666 being 1706 and
    not every rung being even — loses the half before the multiply rather than after it.
    `slider_range // 2` is that, and `/ 2` would be a quarter of a step out at the top of
    the ladder.

    The two branches are one curve written twice: below midpoint the thumb is proportional
    to the *compression* of the range and above it to the *expansion*, reflected about
    `mid`. `adjust_contrast` (`:570-586`) is the inverse and splits at the same place.
    """
    mid = float(slider_range // 2)                                 # :466
    c = divide(default_max - default_min, maximum - minimum) * mid  # :467
    if c > mid:                                                    # :468
        c = slider_range - divide(maximum - minimum,
                                  default_max - default_min) * mid  # :469
    return to_int(c)                                               # :470


def brightness_slider_value(default_min, default_max, minimum, maximum, slider_range):
    """The brightness thumb, ContrastAdjuster.java:479-481.

        double level = min + (max-min)/2.0;
        double normalizedLevel = 1.0 - (level - defaultMin)/(defaultMax-defaultMin);
        brightness = (int)(normalizedLevel*sliderRange);

    **Inverted**, which is the one thing about this slider a reader has to be told: the
    thumb is at the *left* for a bright image, because moving it right lowers the centre of
    the displayed window. `adjust_brightness` (`:558-568`) reads `(sliderRange-bvalue)` for
    the same reason and the two agree only because both carry the inversion.

    `/2.0` here and not `//2`: this one is a `double` literal in ij1 where `:466`'s is an
    `int` expression, and the difference is load-bearing on an odd range.
    """
    level = minimum + (maximum - minimum) / 2.0                    # :479
    normalized = 1.0 - divide(level - default_min,
                              default_max - default_min)           # :480
    return to_int(normalized * slider_range)                       # :481


def slider_range_for(default_min, default_max, minimum, maximum):
    """`setupNewImage`'s ladder, ContrastAdjuster.java:370-380 — how wide the sliders get.

        int valueRange = (int)(defaultMax-defaultMin);
        int newSliderRange = valueRange;
        if (newSliderRange>640 && newSliderRange<1280) newSliderRange /= 2;
        else if (newSliderRange>=1280) newSliderRange /= 5;
        if (newSliderRange<256) newSliderRange = 256;
        if (newSliderRange>1024) newSliderRange = 1024;
        double displayRange = max-min;
        if (valueRange>=1280 && valueRange!=0 && displayRange/valueRange<0.25)
            newSliderRange *= 1.6666;

    Five rungs and a kicker, and the kicker is the only part that is about the *current*
    display range rather than the image's: a 16-bit image whose window is narrower than a
    quarter of its data range gets 1.6666x the resolution, so 1024 becomes 1706. That is
    where `SLIDER_RANGE`'s note gets its upper figure, and that note said **one more** than
    this until #554: the cap at `:377` is 1024 and `:380` truncates, so the reachable
    maximum is 1706 and the number one above it was never reachable by any image. 1707 is
    the figure the arithmetic reaches only if `newSliderRange` were 1024.4, which it cannot
    be. Measured by enumeration in `tests/test_contrast_adjuster.py` rather than re-derived
    by hand.

    `newSliderRange *= 1.6666` is a Java compound assignment to an `int`, which carries an
    implicit narrowing cast — so it truncates, and `1024 * 1.6666` is 1706.
    """
    value_range = to_int(default_max - default_min)                # :370
    new_range = value_range                                        # :371
    if 640 < new_range < 1280:                                     # :372-373
        new_range = to_int(new_range / 2)
    elif new_range >= 1280:                                        # :374-375
        new_range = to_int(new_range / 5)
    if new_range < 256:                                            # :376
        new_range = 256
    if new_range > 1024:                                           # :377
        new_range = 1024
    display_range = maximum - minimum                              # :378
    if (value_range >= 1280 and value_range != 0
            and display_range / value_range < 0.25):               # :379
        new_range = to_int(new_range * 1.6666)                     # :380
    return new_range


def adjust_min(minimum, maximum, min_value, default_min, default_max, slider_range):
    """`adjustMin`, ContrastAdjuster.java:520-532 — the minimum slider's new range.

        min = defaultMin + minvalue*(defaultMax-defaultMin)/(sliderRange-1.0);
        if (max>defaultMax) max = defaultMax;
        if (min>max) max = min;

    `scale_down`'s inverse, and then two clamps that are **not** symmetric with
    `adjust_max`'s: this one pulls `max` down to the data's maximum first and then pushes it
    *up* to meet `min`. Dragging the minimum past the maximum therefore collapses the
    window rather than refusing, which is what makes `:528`'s `if (min==max) setThreshold`
    reachable at all.

    `resetRGB(ip)` (`:521`) and `doMasking` (`:530`) are the RGB half and are the window's;
    `updateScrollBars(minSlider, false)` (`:531`) is the echo and is the window's too.
    """
    minimum = default_min + min_value * (default_max - default_min) / (
        slider_range - 1.0)                                        # :522
    if maximum > default_max:                                      # :523-524
        maximum = default_max
    if minimum > maximum:                                          # :525-526
        maximum = minimum
    return minimum, maximum


def adjust_max(minimum, maximum, max_value, default_min, default_max, slider_range):
    """`adjustMax`, ContrastAdjuster.java:534-547 — and the asymmetry with `adjust_min`.

        max = defaultMin + maxvalue*(defaultMax-defaultMin)/(sliderRange-1.0);
        if (min<defaultMin) min = defaultMin;
        if (max<min) min = max;

    `defaultMin +` and not `defaultMax -`: both sliders map position to value through the
    *same* affine map, so the two thumbs are on one axis and crossing them is a real state
    rather than a reflected one.
    """
    maximum = default_min + max_value * (default_max - default_min) / (
        slider_range - 1.0)                                        # :536
    if minimum < default_min:                                      # :538-539
        minimum = default_min
    if maximum < minimum:                                          # :540-541
        minimum = maximum
    return minimum, maximum


def adjust_brightness(minimum, maximum, b_value, default_min, default_max, slider_range):
    """`adjustBrightness`, ContrastAdjuster.java:558-568 — slide the window, keep its width.

        double center = defaultMin + (defaultMax-defaultMin)*((sliderRange-bvalue)/sliderRange);
        double width = max-min;
        min = center - width/2.0;
        max = center + width/2.0;

    `(sliderRange-bvalue)` is `brightness_slider_value`'s inversion arriving from the other
    side. **No clamp at all** — this is the one slider that can take the display range
    entirely outside the data, and `ContrastPlot.paint`'s `min>=defaultMin` /
    `max<=defaultMax` branches (`:1292-1311`) exist precisely because it can.
    """
    center = default_min + (default_max - default_min) * (
        (slider_range - b_value) / slider_range)                   # :559
    width = maximum - minimum                                      # :560
    return center - width / 2.0, center + width / 2.0              # :561-562


def adjust_contrast(minimum, maximum, c_value, default_min, default_max, slider_range):
    """`adjustContrast`, ContrastAdjuster.java:570-586 — widen or narrow about the centre.

        double center = min + (max-min)/2.0;
        double range = defaultMax-defaultMin;
        double mid = sliderRange/2;
        if (cvalue<=mid) slope = cvalue/mid; else slope = mid/(sliderRange-cvalue);
        if (slope>0.0) {
            min = center-(0.5*range)/slope;
            max = center+(0.5*range)/slope;
        }

    **`if (slope>0.0)` is the whole guard and it is a one-sided one.** A thumb at the far
    left gives `slope == 0.0` and the range is left alone; a thumb at the far *right* gives
    `mid/0`, which is `Infinity`, which is `>0.0`, so `(0.5*range)/Infinity` is `0.0` and
    the window collapses to a single value. ij1 does not guard that end and neither does
    this, which is why the right-hand stop of the contrast slider shows a two-tone image.

    `sliderRange/2` is integer division again — see `contrast_slider_value`.
    """
    center = minimum + (maximum - minimum) / 2.0                   # :572
    value_range = default_max - default_min                        # :573
    mid = float(slider_range // 2)                                 # :574
    if c_value <= mid:                                             # :575-576
        slope = divide(c_value, mid)
    else:                                                          # :577-578
        slope = divide(mid, slider_range - c_value)
    if slope > 0.0:                                                # :579
        minimum = center - divide(0.5 * value_range, slope)        # :580
        maximum = center + divide(0.5 * value_range, slope)        # :581
    return minimum, maximum


# ---------------------------------------------------------------------------
# Auto, Reset, and the labels
# ---------------------------------------------------------------------------

def auto_range(stats, auto_threshold):
    """`autoAdjust`'s histogram walk, ContrastAdjuster.java:818-856.

        int limit = stats.pixelCount/10;
        int[] histogram = stats.histogram;
        int threshold = stats.pixelCount/autoThreshold;
        ... walk in from 0, then in from 255 ...
            count = histogram[i];
            if (count>limit) count = 0;      // ignore spikes (saturated background)
            found = count>threshold;         // ignore noise
        if (hmax>=hmin) {
            min = stats.histMin+hmin*stats.binSize;
            max = stats.histMin+hmax*stats.binSize;
            if (min==max) {min=stats.min; max=stats.max;}
        } else
            reset(imp, ip);

    Returns `(min, max)` or **`None`** for the `hmax<hmin` arm, which is ij1's *"reset"*:
    the caller is the only thing that can reset, because `reset` touches the processor and
    the plot and this does not.

    **THIS FUNCTION WAS AN APPROXIMATION FOR 103 TICKETS AND #554 MADE IT EXACT, BECAUSE THE
    THING IT WAS APPROXIMATING LANDED TWO TICKETS EARLIER.** It used to take the pixel array
    and bin it with `np.histogram(img16, bins=256, range=(lo, hi+1))`, with a declared
    shortfall: *"ShortStatistics' exact binning. ij1 derives histMin/binSize from
    ImageStatistics; the approximation below bins over lo..hi+1 directly. Close, but not
    proven identical — flagged rather than assumed."*
    [#556](https://github.com/aseeber/PyFiji/issues/556) built `ImagePlus.getRawStatistics`
    for `RankFilters.showDialog`, and `:818` is `imp.getRawStatistics()` — the same call. So
    the approximation's own replacement had been sitting in the tree for two tickets with a
    different row's name on it, and what retired it was not new code but a new *caller*.
    `histogram-reference.tsv`'s plot group is what grades the seven fields it reads.

    The three spellings that were wrong in the approximation and are right here, each
    reachable: `histMin` is `stats.min` for a 16-bit plane and `0.0` for an 8-bit one
    (`image_statistics.py:676`, `:682`), not `lo` in both; `binSize` is
    `(histMax-histMin)/nBins` and not `(hi+1-lo)/256`; and `stats.pixelCount` counts the
    **roi**, where `img16.size` counted the plane. All three specimens of ADR 0014 carry a
    `roi=32,32,16,16`, so the third one was wrong on every measured cell.

    NOT transcribed: `autoThreshold /= 2` (`:824`). ij1 halves the threshold on every
    successive press of Auto, so the button gets more aggressive each time you click it and
    resets only when the window is recreated. That state is the window's — `:821-824` reads
    and writes a field — so it is kept there and passed in, which is also what lets a test
    drive the ladder without a widget.
    """
    histogram = stats.histogram                                    # :820
    limit = stats.pixel_count // 10                                # :819
    threshold = stats.pixel_count // auto_threshold                # :825
    i = -1                                                         # :826
    found = False
    while True:                                                    # :829-834
        i += 1
        count = histogram[i]
        if count > limit:
            count = 0
        found = count > threshold
        if found or i >= 255:
            break
    hmin = i                                                       # :835
    i = 256                                                        # :836
    while True:                                                    # :837-842
        i -= 1
        count = histogram[i]
        if count > limit:
            count = 0
        found = count > threshold
        if found or i <= 0:
            break
    hmax = i                                                       # :843
    if hmax < hmin:                                                # :845, the else at :853
        return None
    minimum = stats.hist_min + hmin * stats.bin_size               # :847
    maximum = stats.hist_min + hmax * stats.bin_size               # :848
    if minimum == maximum:                                         # :849-850
        minimum, maximum = stats.min, stats.max
    return minimum, maximum


def next_auto_threshold(auto_threshold):
    """`:821-824` — the halving that makes *Auto* more aggressive on every press.

        if (autoThreshold<10) autoThreshold = AUTO_THRESHOLD;
        else autoThreshold /= 2;

    `<10` and not `==0`: the field starts at 0 and is reset to 0 by `reset` (`:604`) and by
    `setupNewImage` (`:406`), and the ladder 5000, 2500, ... 12, 6 stops at 6 because 6 is
    the last rung below 10, which sends the next press back to 5000. **Eleven presses and
    it wraps**, which is a cycle and not a monotone — enumerated in the tests, because a
    reading of two statements does not make that obvious.
    """
    if auto_threshold < 10:                                        # :821-822
        return AUTO_THRESHOLD
    return to_int(auto_threshold / 2)                              # :824


def label_values(minimum, maximum, is_float, calibration):
    """`updateLabels`' prologue, ContrastAdjuster.java:428-449 — the values and the digits.

        boolean realValue = type==ImagePlus.GRAY32;
        if (cal.calibrated()) {
            min = cal.getCValue((int)min); max = cal.getCValue((int)max); realValue = true;
        }
        digits = realValue?4:0;
        if (realValue) { ... six inequalities, each narrowing digits ... }

    **`(int)min` inside `getCValue`** is ij1's and it is a real truncation: a calibrated
    16-bit image whose display minimum is 10.6 is labelled with the calibrated value of
    **10**. Transcribed rather than smoothed, because the label is what a user reads back
    and this is what ij1 shows them.

    The six inequalities are a staircase on the larger magnitude, and `s` is `0.1` when
    either endpoint is negative — so a calibrated range of -5..5 gets three digits where
    0..5 gets four. One statement, easy to read past, and it changes every label on a
    signed 16-bit image.

    Returns `(min, max, digits)`; `digits` can be `-2`, which both `ij.d2s` and
    `results_table.d2s` read as scientific notation.
    """
    real_value = is_float                                          # :432
    if calibration is not None and calibration.calibrated():       # :433
        minimum = calibration.get_c_value(to_int(minimum))         # :434
        maximum = calibration.get_c_value(to_int(maximum))         # :435
        real_value = True                                          # :436
    digits = 4 if real_value else 0                                # :438
    if real_value:                                                 # :439
        s = 0.1 if (minimum < 0 or maximum < 0) else 1.0           # :440
        amin, amax = abs(minimum), abs(maximum)                    # :441-442
        if amin > 99.0 * s or amax > 99.0 * s:                     # :443
            digits = 3
        if amin > 999.0 * s or amax > 999.0 * s:                   # :444
            digits = 2
        if amin > 9999.0 * s or amax > 9999.0 * s:                 # :445
            digits = 1
        if amin > 99999.0 * s or amax > 99999.0 * s:               # :446
            digits = 0
        if amin > 9999999.0 * s or amax > 9999999.0 * s:           # :447
            digits = -2
        if (amin > 0 and amin < 0.001) or (amax > 0 and amax < 0.001):  # :448
            digits = -2
    return minimum, maximum, digits


def min_max_label_text(minimum, maximum, digits, blank=BLANK_LABEL_8_AFTER):
    """`updateLabels`' else-arm, ContrastAdjuster.java:456-460 — two eight-character cells.

        String minString = IJ.d2s(min, min==0.0?0:digits) + blankLabel8;
        minLabel.setText(minString.substring(0,blankLabel8.length()));
        String maxString = blankLabel8 + IJ.d2s(max, digits);
        maxString = maxString.substring(maxString.length()-blankLabel8.length(), ...);

    Pad-then-slice, in opposite directions, which is AWT's left/right alignment done in the
    string because the two `Label`s share one `BorderLayout` and a monospaced font. The
    minimum is left-justified and the maximum right-justified in eight characters, and a
    number wider than eight is **truncated** rather than overflowing — the left one loses
    its tail and the right one its head.

    `min==0.0?0:digits` is the one special case: an exactly-zero minimum is spelled `0` and
    not `0.0000`, whatever `digits` says. The maximum has no such clause.
    """
    from pyfiji.ij1.ij import d2s

    width = len(blank)
    min_string = d2s(minimum, 0 if minimum == 0.0 else digits) + blank    # :456
    max_string = blank + d2s(maximum, digits)                             # :458
    return min_string[:width], max_string[len(max_string) - width:]       # :457, :459


def window_level_label_text(minimum, maximum, digits):
    """`updateLabels`' `windowLevel` arm, ContrastAdjuster.java:450-454.

        double window = max-min;
        double level = min+(window)/2.0;
        windowLabel.setText(ResultsTable.d2s(window, digits));
        levelLabel.setText(ResultsTable.d2s(level, digits));

    **`ResultsTable.d2s` and not `IJ.d2s`**, which is the one place in this class the two
    formatters are told apart and is not a slip: `ResultsTable.d2s` switches to scientific
    notation whenever the value is below `10^-digits` or above `999999999999`
    (`ResultsTable.java:924`), where `IJ.d2s` only does so for a *negative* `digits`. So a
    W&L window of 0.0001 at four digits reads `1.0E-4` here and `0.0001` in the B&C labels.

    Returns `(window_text, level_text)` in ij1's own order, which is the order the two
    `TrimmedLabel`s were created in (`:189` then `:172`) and the reverse of the order they
    appear on screen.
    """
    from pyfiji.ij1.results_table import d2s

    window = maximum - minimum                                     # :451
    level = minimum + window / 2.0                                 # :452
    return d2s(window, digits), d2s(level, digits)                 # :453-454


# ---------------------------------------------------------------------------
# Apply, and the three arms it refuses
# ---------------------------------------------------------------------------

#: `:643-645`, the warning `Apply` puts up before it touches pixels. `!IJ.isMacro()` guards
#: it and PyFiji has no macro interpreter, so the guard is always true here — the dialog is
#: not optional on any path a click can take.
APPLY_WARNING_TITLE = "Apply Lookup Table?"
APPLY_WARNING = "WARNING: the pixel values will\nchange if you click \"OK\"."

#: `:662`, the 32-bit refusal — ij1's own, raised with `IJ.error` after an `IJ.beep()`. Not
#: a PyFiji absence: a float image has no lookup table to bake and ij1 says so.
APPLY_32BIT_ERROR = "\"Apply\" does not work with 32-bit images"


def apply_table_values(bit_depth, minimum, maximum, default_16bit_range):
    """`apply`'s table, ContrastAdjuster.java:666-685 — the only pixels this class writes.

        int range = 256;
        if (bitDepth==16) {
            range = 65536;
            int defaultRange = imp.getDefault16bitRange();
            if (defaultRange>0) range = (int)Math.pow(2,defaultRange)-1;
        }
        int tableSize = bitDepth==16?65536:256;
        ...
            if (i<=min) table[i] = 0;
            else if (i>=max) table[i] = range-1;
            else table[i] = (int)(((double)(i-min)/(max-min))*range);

    **`range` and `tableSize` are two different numbers on a 16-bit image and only one of
    them is a power of two.** With a 12-bit preference set, `range` is `2^12-1 = 4095` and
    the top of the table is `4094`, one short of the preference's own maximum — ij1's
    `Math.pow(2,defaultRange)-1` is applied *before* the `range-1`, so the two subtractions
    compound. That is ij1's and it is visible: Apply on a 12-bit-ranged image tops out at
    4094 and not 4095.

    `min` and `max` are `(int)` casts of the display range (`:675-676`), so the table's
    breakpoints are truncated where the range itself is not.

    Returns a `numpy` array of `tableSize` ints, which `byte_processor.apply_table` and
    `short_processor.apply_table` both take.
    """
    import numpy as np

    value_range = 256                                              # :666
    if bit_depth == 16:                                            # :667
        value_range = 65536                                        # :668
        if default_16bit_range > 0:                                # :670
            value_range = to_int(2.0 ** default_16bit_range) - 1   # :671
    table_size = 65536 if bit_depth == 16 else 256                 # :673
    minimum = to_int(minimum)                                      # :675
    maximum = to_int(maximum)                                      # :676
    i = np.arange(table_size, dtype=np.float64)                    # :678
    table = np.empty(table_size, dtype=np.int64)
    table[:] = to_int(value_range) - 1                             # :682, i>=max
    span = maximum - minimum
    if span != 0:
        middle = (i > minimum) & (i < maximum)                     # :679, :681
        table[middle] = np.trunc((i[middle] - minimum) / span * value_range)   # :684
    table[i <= minimum] = 0                                        # :680
    return table


#: The three branches inside this running row that are not taken, one sentence each, each
#: naming the one thing that is missing rather than the method it is missing from.
#: `memory_monitor.NOT_TRANSCRIBED_SENTENCE`'s rule — one sentence names one mechanism — and
#: `channels.py`'s shape: a row that runs can still hold a refusal for a branch inside it,
#: and two of `Channels Tool...`'s `More >` items already do.
#:
#: **None of the three is on a measured cell.** Both ADR 0014 specimens are single-slice,
#: non-composite 8-bit and 16-bit images, so `command-effects.tsv:155-157` is reproduced
#: whole with all three raising. That is the test `channels.py`'s two refusals pass too, and
#: it is the line between a refusal inside a running row and a false green.
#:
#: **`rgb` is the widest of the three and it is placed at the first statement that needs it**,
#: which is #290's rule rather than a convenience. `setupNewImage:342` is
#: `RGBImage && !((ColorProcessor)ip).caSnapshot()` — the *first* thing a window opened over
#: an RGB image does — and behind it are `resetRGB` (`:549-556`), `doMasking` (`:508-518`),
#: `applyRGB`/`applyRGBStack` (`:737-805`), `plotHistogram`'s three-channel arm (`:609-624`)
#: and `doUpdate`'s `imp.lock()` (`:1129`), every one of which reads or writes that same
#: flag or the snapshot it guards. Refusing at `:342` costs an RGB image its window; refusing
#: at each of the six would let one open and then fail on a slider.
NOT_TRANSCRIBED = {
    "rgb": ("a ColorProcessor snapshot slot for ij.plugin.frame.ContrastAdjuster, which "
            "ColorProcessor.caSnapshot (ColorProcessor.java:222-229, two accessors ij1's "
            "own javadoc labels 'Used by the ContrastAdjuster') is — a second flag on "
            "the processor saying whether this window in particular took the snapshot, "
            "read at ContrastAdjuster.java:342 and :552 and written at :345 and :554. "
            "ADR 0007 gives a Plane no mutable snapshot field at all: "
            "image_processor.snapshot hands the pixels back to its caller, so there is "
            "nowhere for a second flag to live"),
    "stack": ("ContrastAdjuster.java:694-712's per-slice applyTable loop, which the Yes "
              "answer to the :689-690 box reaches: it walks every slice through "
              "ImageProcessor.applyTable with a snapshot restore around it, and that is the "
              "same snapshotPixels storage the rgb entry above declines. The box itself is "
              "ij.gui.YesNoCancelDialog and is built as of #620, so this entry names the "
              "statement after it and not the widget"),
    "propagate": ("ij.CompositeImage's per-channel LUTs for ContrastAdjuster.propagate, "
                  "which :972's getChannelLut(c) reads once per channel of every other open "
                  "image (:962-979); ij1/composite_image.py has get_channel_lut and no "
                  "reader that walks the window list with it"),
}


def _refuse(arm):
    """One raiser for the three branches of this running row that are not built.

    `memory_monitor._refuse`'s contract, keyed on the arm because this class has three
    different absences inside one running row — `compiler._refuse` is the precedent for a
    raiser taking a key rather than closing over one constant.
    """
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED[arm]} yet")


def propagate(imp):
    """`propagate(ImagePlus)`, ContrastAdjuster.java:944-991 — the *Set* dialog's checkbox.

    Two arms and this port takes one. The composite arm (`:962-979`) is `APPLY_REFUSALS`'
    third sentence; the one here is `:980-990`:

        for (int i=0; i<nImages; i++) {
            ImagePlus img2 = WindowManager.getImage(list[i]);
            if (img2!=null && img2.getBitDepth()==depth && img2.getID()!=id
            && img2.getNChannels()==1 && img2.getWindow()!=null) {
                ImageProcessor ip2 = img2.getProcessor();
                ip2.setMinAndMax(min, max);
                img2.updateAndDraw();
            }
        }

    **Four conditions and `getWindow()!=null` is the one that matters here**: an image with
    no window is one `WindowManager.getIDList` can still answer with, and ij1 declines to
    move the range on an image the user cannot see. `ij1/window_manager.get_id_list` answers
    with registered images only, so this port's list is already the narrower one and the
    test is still transcribed — the two sets agree today and the condition is ij1's.

    `:945-951`'s RGB arm is ij1 refusing its own feature with a `GenericDialog` that has no
    Cancel button; it is a message and not a mechanism, so it is transcribed as the early
    return it is and the dialog is the window's.

    `min` and `max` come off the **processor** (`:957-958`, `ip.getMin()`/`getMax()`) and
    not off `imp.getDisplayRange*`, which is the same number for a non-composite image and
    a different one for a composite — on the arm this one is not.
    """
    if imp.bit_depth() == 24:                                      # :945, :960
        return
    ids = window_manager.WindowManager.get_id_list()               # :952
    if ids is None or len(ids) <= 1:                               # :953-955
        return
    if imp.composite:                                              # :962
        _refuse("propagate")
    minimum, maximum = imp.display_range()                         # :957-958
    depth = imp.bit_depth()                                        # :959
    image_id = imp.id                                              # :961
    for other_id in ids:                                           # :981
        other = window_manager.WindowManager.get_image(other_id)   # :982
        if (other is not None and other.bit_depth() == depth       # :983
                and other.id != image_id
                and other.n_channels == 1):                        # :984
            other.set_display_range(minimum, maximum)              # :986
            other.update_and_draw()                                # :987


# ---------------------------------------------------------------------------
# The 16-bit range preference, :993-1015
# ---------------------------------------------------------------------------

def get_16bit_range_index(default_16bit_range):
    """`get16bitRangeIndex()`, ContrastAdjuster.java:993-1003 — bits to `Choice` index.

    ij1 writes an if-ladder of six comparisons; this reads `SIXTEEN_BIT_DEPTHS`, which is
    the same seven pairs as a table. **A depth the table does not hold answers 0**, which is
    `index = 0`'s initialiser falling through every branch — reachable, because the
    preference is an integer anything can write.
    """
    if default_16bit_range in SIXTEEN_BIT_DEPTHS[1:]:              # :996-1001
        return SIXTEEN_BIT_DEPTHS.index(default_16bit_range)
    return 0                                                       # :995


def set_16bit_range(index):
    """`set16bitRange(int)`, ContrastAdjuster.java:1005-1015 — index to bits, and a write.

        int range = 0; ... ImagePlus.setDefault16bitRange(range); return range;

    The write is **session-scoped** and not a preference: `ImagePlus.setDefault16bitRange`
    sets a static and `ij1/prefs.DEFAULT_16BIT_RANGE` carries the same value here
    (`ij1/image_plus.py:2223-2226`), which is why `Edit > Options > Appearance` and this
    dialog can disagree with `IJ_Prefs.txt` and agree with each other.
    """
    from pyfiji.ij1 import prefs

    depth = SIXTEEN_BIT_DEPTHS[index] if 0 <= index < len(SIXTEEN_BIT_DEPTHS) else 0
    prefs.set(prefs.DEFAULT_16BIT_RANGE, depth)                    # :1013
    return depth                                                   # :1014


def default_16bit_range():
    """`ImagePlus.getDefault16bitRange()`, ImagePlus.java:3200-3202 — the read half.

    `prefs.DEFAULT_16BIT_RANGE` is this port's carrier for ij1's `private static int
    default16bitDisplayRange` and `ij1/image_plus.reset_display_range` already reads it
    there, so this is the same read and not a second spelling.

    **`histogram.default_16bit_range` is a hard `0` and is not wrong**, which is worth a
    sentence because the two functions have the same name. That one is a *reading*: it was
    written when `set16bitRange` had no caller in this tree, so the static could not move
    and the arm it guards at `Histogram.run:51` was unreachable. `set_16bit_range` above is
    now that caller, so the reading has expired on the one function that re-derives it and
    not on the one that asserted it — `tests/test_contrast_adjuster.py` drives the *Set*
    dialog's choice and then asks `histogram.default_16bit_range()`, which answers `0`
    while this answers `12`. Named rather than fixed: `ij.plugin.Histogram`'s row is not
    this ticket's and its constant is its own module's claim to re-derive.
    """
    from pyfiji.ij1 import prefs

    return prefs.get(prefs.DEFAULT_16BIT_RANGE)


def channel_labels_for(imp):
    """`addBalanceChoices()`, ContrastAdjuster.java:254-263 — which seven words the Choice gets.

        if (imp!=null && imp.isComposite()) altChannelLabels else channelLabels

    Seven either way, and the seventh is `All` in both — so only the first six words change
    and the bitmask behind every slot (`CHANNEL_CONSTANTS`) does not. `setupNewImage`
    (`:393-401`) re-reads this whenever the front image's compositeness disagrees with the
    first item, which is the only place in the class a widget is rebuilt rather than
    updated.
    """
    if imp is not None and imp.composite:                          # :256
        return ALT_CHANNEL_LABELS                                  # :257-258
    return CHANNEL_LABELS                                          # :260-261


def closed():
    """The statics half of `close()`, ContrastAdjuster.java:1160-1168.

        super.close();
        instance = null;
        done = true;
        Prefs.saveLocation(LOC_KEY, getLocation());
        synchronized(this) {notify();}

    `super.close()` is `ui/plug_in_dialog.PlugInDialog.close` and `done`/`notify` are the
    worker thread's, so both stay on the widget's side — `line_width_adjuster.closed`'s
    split exactly. What is here is the one statement that outlives the window,
    `instance = null` (`:1162`), which is what makes the three rows work a second time and
    what keeps `run`'s `to_front` arm off a hidden widget.

    `Prefs.saveLocation` (`:1164`) is the module docstring's named absence.
    """
    global instance

    instance = None                                                # :1162


class ContrastAdjuster:
    """ContrastAdjuster, ContrastAdjuster.java:16-1220. A `PlugInDialog` at three arguments.

    A `run` method rather than an `__init__`, `channels.Channels.run`'s reason: the door
    `executer` opens, and a refusal inside an object's initialisation is one a caller cannot
    catch as a row's answer. Here that shape is also the *true* one — ij1 overrides
    `run(String)` on this class where `Channels` and `ColorPicker` leave `PlugInDialog`'s
    empty one.
    """

    def run(self, arg):
        """`run(String)`, ContrastAdjuster.java:67-252 — three labels, one window, one door.

            windowLevel = arg.equals("wl");                            // :68
            balance = arg.equals("balance");                           // :69
            if (windowLevel) setTitle("W&L");                          // :70-71
            else if (balance) {setTitle("Color"); channels = 4;}       // :72-75

        **Reordered**, and the reordering is `color_picker.ColorPicker.run`'s: ij1's
        `super("B&C")` at `:64` builds the window *before* the singleton test at `:77`, and
        this builds it after, because a `show_listener` that built a window the test then
        threw away would leave two on screen for however long `close()` takes. ij1 gets away
        with it because `:78` compares the *new* object's title, which `:71` has already
        set; here the new object's title is `WINDOW_TITLES[arg]` and is known without a
        window at all.

        `windowLevel` and `balance` are not stored: the argument reaches the window
        unchanged and the window derives both, which is the one fact `:68-69` carry and the
        window needs them at every widget.

        An argument the command table cannot send reaches `WINDOW_TITLES[arg]` and comes
        back a `KeyError`, which is the honest answer — ij1's own `:68-69` would treat it as
        `B&C`, and inventing that arm here would be inventing a row.
        """
        global instance

        title = WINDOW_TITLES[arg]                                 # :64, :71, :73
        if instance is not None:                                   # :77
            if instance.get_title() != title:                      # :78
                # `:80`'s `Prefs.saveLocation(LOC_KEY, ca.getLocation())` is the module
                # docstring's named absence; `:81` is the close, and `closed()` above is
                # what clears `instance` out from under us before the assignment below.
                instance.close()                                   # :81
            else:
                window_manager.to_front(instance)                  # :83
                return                                             # :84
        if show_listener is None:
            raise RuntimeError(
                "ContrastAdjuster.run has no way to open a window: "
                "contrast_adjuster.show_listener is unset. Install ui/main_window "
                "(the application does) or build a ContrastAdjusterWindow directly "
                "(a test does).")
        # `:87-251` — `instance = this`, `IJ.register`, `WindowManager.addWindow`, the
        # widgets, `pack`, the remembered location, `show()`, the worker thread and
        # `setup()`, all of which the window does for itself.
        instance = show_listener(arg)                              # :87-251


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The three labels this class answers and the argument each sends, read off
#: `command-inventory.tsv:293-295` (`props`, keys `adjust01`-`adjust03`) rather than off
#: `IJ_Props.txt`, because `adjust01` is spelled `"Brightness/Contrast...[C]"` and the `[C]`
#: is a props-file shortcut `Menus` parses out (`Menus.java:1523`) — so the command table's
#: key is the bracketless label, which is what `command-effects.tsv:155` joins on.
#: `channels.MENU_ROWS`' note on `Channels Tool...` is the same distinction one submenu
#: along.
#:
#: `MENU_ROWS` and not `MENU_GAPS` as of [#554](https://github.com/aseeber/PyFiji/issues/554).
MENU_ROWS = {
    "Brightness/Contrast...": "",           # adjust01 · Ctrl+Shift+C
    "Window/Level...": "wl",                # adjust02
    "Color Balance...": "balance",          # adjust03
}

#: The class those labels run — `executer.ROW_DECLARATIONS`' second name.
MENU_COMMAND = ContrastAdjuster

#: **All three**, and `tests/test_command_registry.py` requires the declaration of any module
#: registering more than one label whether or not any arm is unbuilt. Derived from
#: `MENU_ROWS` rather than typed, `MENU_GAPS`' old comprehension for its reason: a table whose
#: keys are another table's keys is one table, and writing it twice is how the second copy
#: goes stale.
#:
#: **An empty complement makes the pairing test one test up weaker rather than stronger**,
#: which `ij1/animator.py` was the first module here to find and this is the third: there is
#: nothing to click and demand a refusal from, so the claim that all three arms run is carried
#: by `tests/test_contrast_adjuster.py` against `command-effects.tsv:155-157` instead. That
#: is the right place for it — the three rows differ in *widgets* and not in reachability,
#: so an arm-by-arm refusal census could never have discriminated them anyway.
BUILT_LABELS = frozenset(MENU_ROWS)
