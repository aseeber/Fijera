"""TRANSCRIPTION — ij/plugin/frame/ThresholdAdjuster.java, `Image ▸ Adjust ▸ Threshold...`.

One row, and it **runs**, as of [#555](https://github.com/aseeber/PyFiji/issues/555). The
window is `ui/threshold_adjuster.py`; what is here is the arithmetic, the four statics and the
door, which is `ij1/contrast_adjuster.py`'s split three rows above.

    Image ▸ Adjust ▸ Threshold...    ij.plugin.frame.ThresholdAdjuster
                                     IJ_Props.txt:124 adjust04, spelled "Threshold...[T]"

The `[T]` is a props-file shortcut `Menus` parses out, so the command table's key is the
bracketless label — `contrast_adjuster.MENU_ROWS` makes the same note three rows above this
one and cites the line, and `command-effects.tsv:158` joins on the same key.

THE CLASS HAS A `run`, AND IT IS NOT THE ROW'S `run`
====================================================
`:18` is `extends PlugInDialog implements PlugIn, Measurements, Runnable, ...`, and the class
defines exactly one method called `run`:

    public void run() {                                   // :873, Runnable's
        while (!done) { ... wait(); ... doUpdate(); }
    }

That is the **worker thread's body**, woken by `notify()` from every widget listener
(`:298`, `:314`, `:319`, `:330`, `:354`, `:417`). `PlugIn`'s entry is `run(String)`, this class
does not override it, and the one it inherits is `PlugInDialog`'s empty pair of braces
(`PlugInDialog.java:29-30`). So `IJ.runPlugIn` builds the object, the **constructor is the
command**, and then a method that does nothing is called.

`ij1/channels.py` and `ij1/color_picker.py` are the two `PlugInDialog` rows that already said
*the refusal is at statement one* for exactly that reason, and `ij1/contrast_adjuster.py` is
the one that does **not**: `ContrastAdjuster` overrides `run(String)` (`ContrastAdjuster.java:67`),
so there the two are different methods. This class is the third of the first kind and the
first where a reader — or a call graph keyed on the name `run` — has a same-named decoy to
land on. `ThresholdAdjuster.run` below is `PlugIn`'s and `ui/threshold_adjuster`'s `_worker`
is `Runnable`'s, which is the split that makes the decoy harmless here.

WHAT THE COMMITTED CELL SAYS, AND THE ONE STATEMENT THAT DECIDES IT
===================================================================
`command-effects.tsv:158`, both specimens, three watched terms and no pixel key:

    wins   Results -> Results, Threshold     WindowManager.addWindow(this) (:95)
    dlg    ThresholdAdjuster[Threshold]      show() (:279) -- the window itself
    thr    51-199 -> 98-255   on specimen a  autoSetLevels (:470)
           61259-62009 -> unchanged on b     the same call, not reached

(the `wins` cell spells its two window titles pipe-separated; it is written with a comma here
because a backslash in a docstring is an escape sequence and not a table.)

**Two specimens, one statement, opposite answers — and the statement carries ij1's own doubt
about it.** `setup` is called from the constructor at `:287` with `enableAutoThreshold` true,
and `:452-453` is what decides whether the image's existing threshold survives:

    boolean isThreshold = minThreshold != ImageProcessor.NO_THRESHOLD
            && ip.getCurrentColorModel() != ip.getColorModel(); //does not work???

`isThreshold` false takes `:469-470`, `autoSetLevels(imp)`, which **replaces** the threshold
with `imp.setAutoThreshold("Default dark no-reset")`. True takes `:466-467`, `scaleDown` of the
two levels the image already has, and `:474`'s `scaleUpAndSet` puts them back — `scale_down`
and `scale_up` below are exact inverses (`ImageProcessor.java:762`, `:769`), so that arm is a
round trip and the cell records no change.

Both specimens arrive with a threshold set: `tools/command_effects.js:2221` is
`ip.setThreshold(lo, hi, ImageProcessor.NO_LUT_UPDATE)`, so the first conjunct is true on both
and the **colour-model comparison is the whole decision**. It does not ask what its name says.
`getCurrentColorModel` returns `cm` (`ImageProcessor.java:180`) and `getColorModel` returns
`baseCM` whenever `baseCM` is non-null (`:159`, `:163`), so the test is really *"has this
processor's LUT ever been forked"* — and the three processors fork it under different rules:

    ImageProcessor.setThreshold:521-522   if (lutUpdate==NO_LUT_UPDATE) return;   <- above
    ImageProcessor.setThreshold:526       baseCM = cm;                            <- this
    ByteProcessor.setThreshold:480-481    super.setThreshold(...)  -- inherits the return
    ShortProcessor.setThreshold:1130      no such return; :1148 baseCM = cm; :1157 cm = default
    FloatProcessor.setThreshold:1061      no such return; :1076 baseCM = cm; :1085 cm = default

So a `NO_LUT_UPDATE` threshold leaves an 8-bit processor's `baseCM` null and forks a 16-bit
one's. Hence: specimen a's threshold is invisible to `:452` and is auto-replaced, specimen b's
is seen and kept, and the difference between the two cells is one missing early return in a
processor subclass. `ImagePlus.base_color_model` is the field `#555` gave this port for it,
and `is_threshold` below is the predicate it exists for.

`ImageProcessor.java:763-765` is the corroboration, not a fourth reading: `scaleAndSetThreshold`
sends an upper level of exactly 255 to **65535** on a 16-bit image, so had `autoSetLevels` run
on specimen b its upper bound could not have stayed at 62009. Driving the 16-bit specimen
through `ImagePlus.set_auto_threshold("Default dark no-reset")` directly answers `61710-65535`,
which is that sentence measured rather than argued.

AND `98` IS THE ROI'S NUMBER, NOT THE PLANE'S
==============================================
The 8-bit half of the cell grades `auto_thresholder.default_iso_data` end to end and grades
one more thing beside it: `IJ.setAutoThreshold`'s `ip.setRoi(imp.getRoi())` (`IJ.java:1496`).
The specimen's recipe is `(x*4 + y*7 + z*11) % 256` with four patched pixels
(`tools/command_effects.js:1922-1933`) and a `32,32,16,16` roi, and the two answers are:

    whole plane   threshold 127  ->  lower 128
    the roi       threshold  97  ->  lower  98

so a transcription that dropped one statement would still have produced a plausible pair of
numbers. `tests/test_threshold_adjuster.py` builds the specimen from that recipe rather than
from a blank stack for exactly this reason — `image_stack.create` makes an all-zero image,
whose histogram `bilevel` answers in one branch and whose threshold tells nobody anything.

`setMethod` COMPARES ITS ARGUMENT WITH ITSELF, SO THE VALIDITY CHECK IS VACUOUS
===============================================================================
`:993-1011`, a `public static` door three classes outside this one use:

    for (int i=0; i<methodNames.length; i++) {
        if (thresholdingMethod.startsWith(thresholdingMethod)) {   // :998
            valid = true;
            break;
        }
    }

Every string starts with itself, so `valid` is true for every non-null argument and the loop
over `methodNames` decides nothing — the seventeen names of `ij1/auto_thresholder.METHODS` are
walked and never read. What the method actually does is `:1005-1007`: keep everything before
the first space.

The caller that makes it matter is `IJ.java:1508`. `IJ.setAutoThreshold(imp, method)` passes
the **whole option string**, and it passes it *after* `:1502`'s `ip.setAutoThreshold(method)`
has been allowed to throw and be swallowed (`:1504`, `log(e.getMessage())`) — so a method name
`ImageProcessor.java:622-623` rejects as invalid still lands in this class's static `method`
field, one word wide. `ij.macro.Functions:1713` reads it back.

ij1's OWN COMMENT NAMES THE WRONG SUPERCLASS, AND THIS PORT HAD COPIED IT
=========================================================================
`:932` is `/** Overrides close() in PlugInFrame. */` above a `close()` that overrides
`PlugInDialog.close()` (`PlugInDialog.java:41-45`) — this class extends `PlugInDialog` at
`:18` and no `PlugInFrame` is in its hierarchy. `ij1/binary.py:64` read the comment rather than
the declaration and called this class *"a `PlugInFrame` PyFiji does not have"*; #452 corrected
that line. The distinction is load-bearing since
[#406](https://github.com/aseeber/PyFiji/issues/406): `ui/plug_in_frame.PlugInFrame` **is**
built, so a row filed under the wrong superclass would read as buildable today.

THREE THINGS THE WINDOW DOES NOT DO, EACH NAMED IN `NOT_TRANSCRIBED`
=====================================================================
`NOT_TRANSCRIBED` below is `contrast_adjuster`'s shape: a dict of arms, raised where the arm
is, with no entry in `MECHANISM_NAMES` because no label waits on any of them. The `Stack
histogram` checkbox, the 32-bit `Apply`, and the sixteen auto-threshold methods nothing in
this tree can grade — see each sentence. None of the three is on either specimen's path.
"""
from __future__ import annotations

import struct

from pyfiji.ij1 import auto_thresholder
from pyfiji.ij1.image_plus import NO_THRESHOLD
from pyfiji.ij1.shortfall import NotTranscribed

#: `:74`'s `super("Threshold")`. **Not the row's label**, which is `Threshold...`;
#: `command-effects.tsv:158`'s `wins` and `dlg` terms both read this string, which is why the
#: cell says `Threshold` where the menu says `Threshold...`. `color_thresholder.WINDOW_TITLE`
#: is the same distinction one row below, and there the two words are also in a different
#: order.
WINDOW_TITLE = "Threshold"

#: `:21-26`, the six preference keys `close()` writes at `:937-942`. Five of the six are rows
#: of `docs/wayfinder/ij-prefs-audit.md` whose citation is a line of this file. The sixth,
#: `SIXTEEN_BIT`, is written by the same `close()` and is **not** in
#: `docs/wayfinder/ij-prefs-fixture.txt`; nothing here can say why, and the pair is recorded
#: rather than explained.
#:
#: Five of the six are *read* by `ui/threshold_adjuster` as of #555 and `LOC_KEY` is not, for
#: `contrast_adjuster.LOC_KEY`'s reason: the `Prefs.getLocation` at `:273` and the
#: `Prefs.saveLocation` at `:937` are both named absences. **The reason used to be that
#: `ij1/prefs.py` had no location family and is not since
#: [#657](https://github.com/aseeber/PyFiji/issues/657)**; it is now ADR 0022's clause that
#: each geometry key arrives with the window that writes it, and this one has not.
LOC_KEY = "threshold.loc"
MODE_KEY = "threshold.mode"
DARK_BACKGROUND = "threshold.dark"
NO_RESET = "threshold.no-reset"
RAW_VALUES = "threshold.raw"
SIXTEEN_BIT = "threshold.16-bit"

#: `:27-28` — the three display modes, in the order the `modeChoice` lists them, and the
#: `ImageProcessor` LUT constant each selects at `:368-379`. `RED` is index 0 and is what
#: `Prefs.get(MODE_KEY, RED)` falls back to at `:97`; `ij1/image_processor.py:4276` is where
#: this port spells the three constants, and the note there that `RED_LUT` being 0 is
#: load-bearing applies to `:98`'s range check as well.
MODES = ("Red", "B&W", "Over/Under")
RED, BLACK_AND_WHITE, OVER_UNDER = 0, 1, 2

#: `:29-30`, and both carry ij1's own commented-out earlier values (`//85`, `//170`). Read by
#: `doSet` at `:754-755` when the image has no threshold yet, through `scale_up` — so they are
#: 0-255 slider coordinates and not pixel values.
DEFAULT_MIN_THRESHOLD = 0.0
DEFAULT_MAX_THRESHOLD = 255.0

#: `:31` and `:38-39`. The seventeen names come from `ij1/auto_thresholder.get_methods()`
#: rather than being retyped, which is `join_keys`' rule: a tuple whose entries are another
#: module's entries is one tuple, and the second copy is how it goes stale. `DEFAULT` is the
#: index, so `METHOD_NAMES[DEFAULT]` is ij1's `method` field at its initial value — and it is
#: `"Default"`, which is the one name `auto_thresholder` has arithmetic for.
DEFAULT = 0
METHOD_NAMES = auto_thresholder.get_methods()

#: `:46`, `int sliderRange = 256` — the span of both `Scrollbar`s, and unlike
#: `contrast_adjuster.SLIDER_RANGE` it is never rewritten: this class's sliders are always in
#: the 0-255 coordinate `scale_down` produces.
SLIDER_RANGE = 256

#: `:248-263`, in the order `FlowLayout(FlowLayout.RIGHT, hgap, 0)` lays them out — which is
#: **not** the order of `doUpdate`'s switch (`:870`, `RESET` first). `contrast_adjuster.BUTTONS`
#: is the same four words in a different order for the same reason: there they are a
#: `GridLayout(0,2)`.
BUTTONS = ("Auto", "Apply", "Reset", "Set")

#: `:209-235` — five `Checkbox`es in a `GridLayout(3, 2)` whose sixth cell is empty, in the
#: order they are added. Each is keyed by the attribute `ui/threshold_adjuster` stores it
#: under, because three of the five are read back by name from more than one place.
CHECKBOXES = (
    ("dark_background", "Dark background"),     # :212
    ("stack_histogram", "Stack histogram"),     # :216
    ("no_reset", "Don't reset range"),          # :224
    ("raw_values", "Raw values"),               # :228
    ("sixteen_bit", "16-bit histogram"),        # :232
)

#: `:870` — `doUpdate`'s eight actions, **in the priority order the ladder tests them**, which
#: is not the order of the widgets and not the order of the switch's `case` labels either.
#: `HIST` is declared by ij1 and is set by nothing: `grep -n "HIST" ThresholdAdjuster.java`
#: answers with this one line, so the constant is a seventh action that no listener raises and
#: the switch has no `case` for. Transcribed with its value, because dropping it would
#: renumber the three below it.
RESET, AUTO, HIST, APPLY, STATE_CHANGE, MIN_THRESHOLD, MAX_THRESHOLD, SET = range(8)

#: `:76`'s `getBitDepth()==24`, the one bit depth this class turns away — the exact negation of
#: `color_thresholder.RGB_BIT_DEPTH`'s test. Written as the number ij1 compares against.
RGB_BIT_DEPTH = 24

#: `:77`'s `IJ.error(title, ...)` and `:78-84`'s message, with ij1's own newlines and its
#: `"\n \n"` blank line. **Reachable as of #555**: a 24-bit click now gets this error box and
#: no window, where before #555 the whole row refused. Neither ADR 0014 specimen is RGB, so
#: the arm is driven by a test rather than by a cell.
ERROR_TITLE = "Threshold Adjuster"
ERROR_MESSAGE = (
    "Image>Adjust>Threshold only works with grayscale images.\n \n"
    "You can:\n"
    "   Convert to grayscale: Image>Type>8-bit\n"
    "   Convert to RGB stack: Image>Type>RGB Stack\n"
    "   Convert to HSB stack: Image>Type>HSB Stack\n"
    "   Convert to 3 grayscale images: Image>Color>Split Channels\n"
    "   Do color thresholding: Image>Adjust>Color Threshold\n")

#: `:36`, `static ThresholdAdjuster instance`. Assigned at `:96`; `closed()` below clears it.
#: A module-level name rather than a class attribute because ij1's is `static`: `Executer`
#: builds a fresh `ThresholdAdjuster` object per click, so a second click has to find the
#: first one's window somewhere that outlives the object.
instance = None

#: `:39`, `static String method = methodNames[DEFAULT]`. A **static**, so it outlives the
#: window; `get_method` and `set_method` below are its two doors and both work with no window
#: open at all.
method = METHOD_NAMES[DEFAULT]

#: `:37`, `static int mode = RED`. The other static the window shares, overwritten from
#: `Prefs` at `:97-98` by the first constructor that gets as far as `:95`.
mode = RED

#: What `ui/` installs so that this class can open its window — `contrast_adjuster.show_listener`'s
#: seam, installed by `ui/main_window.MainWindow.__init__`. It takes no argument, because this
#: class is one menu row; `contrast_adjuster`'s takes one because that class is three.
show_listener = None


def is_threshold(min_threshold, current_color_model, color_model):
    """`setup`'s `isThreshold`, ThresholdAdjuster.java:452-453 — and it does not mean that.

        boolean isThreshold = minThreshold != ImageProcessor.NO_THRESHOLD
                && ip.getCurrentColorModel() != ip.getColorModel(); //does not work???

    ij1's trailing `//does not work???` is the only comment in this file that questions its own
    statement, and the module docstring is the account of why it is right to: the second
    conjunct compares `cm` with `baseCM` (`ImageProcessor.java:180`, `:163`), so what it asks
    is whether the processor's LUT has ever been *forked* — by `setThreshold` with a LUT
    update, by `ByteProcessor.setMinAndMax:441`, or by `ShortProcessor.setThreshold:1148` and
    `FloatProcessor.setThreshold:1076` on **any** update including `NO_LUT_UPDATE`. A
    threshold set on an 8-bit image with `NO_LUT_UPDATE` is therefore invisible here and one
    set on a 16-bit image the same way is not, which is the whole difference between the two
    halves of `command-effects.tsv:158`.

    **Takes two colour models and not an `ImageProcessor`.** That was forced before
    [#555](https://github.com/aseeber/PyFiji/issues/555) — ADR 0007 gave this port no
    `baseCM` — and it is kept now that `ImagePlus.base_color_model` exists, because the two
    models are what the statement is about and a signature that took the image would hide
    which two. `ui/threshold_adjuster._setup_image` is the one caller and passes
    `imp.current_color_model()` and `imp.get_color_model()`.

    Java's `!=` on two references is an identity comparison, so this is `is not` and not `!=`:
    the two models the measured specimens hold are *content*-identical 256-entry grey ramps
    and different objects, and an equality test would answer false where ij1 answers true.
    """
    return (min_threshold != NO_THRESHOLD
            and current_color_model is not color_model)


def scale_down(threshold, minimum, maximum, is_byte):
    """scaleDown, ThresholdAdjuster.java:568-580 — an actual level to the 0-255 sliders.

        if (ip instanceof ByteProcessor) return threshold;
        double min = ip.getMin(), max = ip.getMax();
        if (max>min) {
            double scaledThr = ((threshold-min)/(max-min))*255.0;
            if (scaledThr < 0.0) scaledThr = 0.0;
            if (scaledThr > 255.0) scaledThr = 255.0;
            return scaledThr;
        } else
            return ImageProcessor.NO_THRESHOLD;

    The `ByteProcessor` arm is the identity because an 8-bit image's display range is already
    the slider's range, and `is_byte` is passed rather than sniffed for `is_threshold`'s
    reason: this port's processors are not ij1's class hierarchy.

    **`max<=min` returns the sentinel and not a clamp**, which is the one arm a reader is
    likely to write differently: an image whose display range has collapsed reports *no
    threshold* rather than *threshold at the floor*, and `:472`'s comment calls that state
    "an invisible threshold after 'apply'".
    """
    if is_byte:                                                      # :569-570
        return threshold
    if maximum > minimum:                                            # :573
        scaled = ((threshold - minimum) / (maximum - minimum)) * 255.0
        if scaled < 0.0:                                             # :575
            scaled = 0.0
        if scaled > 255.0:                                           # :576
            scaled = 255.0
        return scaled
    return NO_THRESHOLD                                              # :579


def scale_up(threshold, minimum, maximum):
    """scaleUp, ThresholdAdjuster.java:583-590 — the 0-255 sliders back to an actual level.

        if (max>min) return min + (threshold/255.0)*(max-min);
        else return ImageProcessor.NO_THRESHOLD;

    **No `ByteProcessor` arm**, unlike `scale_down`: ij1 does not need one because an 8-bit
    processor's `min` and `max` are 0 and 255, which makes the formula the identity by
    arithmetic rather than by branch. Transcribing the asymmetry rather than levelling it is
    what makes `tests/test_threshold_adjuster.py`'s round-trip assertion mean something.

    This is the function `:474`'s `scaleUpAndSet` reaches through
    `ImageProcessor.scaleAndSetThreshold:762,769`, spelled there as
    `min + (lower/255.0)*(max-min)` — the same expression, which is why the arm of `setup`
    that keeps an existing threshold is a round trip and the cell for specimen b of
    `command-effects.tsv:158` records no change.

    **The two are not quite the same function and the difference is at the ends.**
    `scaleAndSetThreshold` reads an argument of exactly `0.0` or exactly `255.0` as *the
    type's full range* rather than as a position (`ImageProcessor.java:758-768`), where this
    one interpolates them like any other value. Only `doSet` calls this one directly, and it
    calls it on `DEFAULT_MIN_THRESHOLD`/`DEFAULT_MAX_THRESHOLD`, which are exactly 0 and 255 —
    so the one caller is the one that would see the difference, and it wants the interpolation.
    """
    if maximum > minimum:                                            # :586
        return minimum + (threshold / 255.0) * (maximum - minimum)
    return NO_THRESHOLD                                              # :589


def d2s(x):
    """d2s, ThresholdAdjuster.java:673-679 — what the two `TextField`s show.

        int digits = 2;
        if (Math.abs(x)<100) digits=3;
        if (Math.abs(x)<10) digits=4;
        if (x<0 && digits==4) digits=3;
        return Math.abs(x)>=1e6 ? IJ.d2s(x,-2) : ResultsTable.d2s(x,digits);

    A private helper and not `IJ.d2s`, because the fields are four columns wide (`:149`) and
    the number has to fit: the ladder spends precision on small magnitudes and takes one digit
    back from a negative one, where the minus sign costs a column.

    **The third line's `digits==4` test is not the same as `Math.abs(x)<10`** even though only
    that line can set 4, and the difference shows if a later edit adds a rung — it is written
    as ij1 writes it. `ResultsTable.d2s` is `ij1/results_table.d2s` and its
    exponential-notation arm is what `:678`'s comment warns about; `IJ.d2s(x,-2)` is
    `ij1/ij.d2s` at a negative precision, which is that module's scientific arm.
    """
    from pyfiji.ij1 import ij as ij_module, results_table

    digits = 2                                                       # :674
    if abs(x) < 100:                                                 # :675
        digits = 3
    if abs(x) < 10:                                                  # :676
        digits = 4
    if x < 0 and digits == 4:                                        # :677
        digits = 3
    if abs(x) >= 1e6:                                                # :678
        return ij_module.d2s(x, -2)
    return results_table.d2s(x, digits)


def get_method():
    """getMethod, ThresholdAdjuster.java:988-990 — the static, read by `ij.macro.Functions:1713`.

    A `public static` door above `:95`, so PyFiji can answer it with no window at all. The
    value it returns is whatever `set_method` last left, which is why that function's defect is
    this one's problem too.
    """
    return method


def set_method(thresholding_method):
    """setMethod, ThresholdAdjuster.java:993-1011 — **and `:998` compares a string with itself**.

        boolean valid = false;
        for (int i=0; i<methodNames.length; i++) {
            if (thresholdingMethod.startsWith(thresholdingMethod)) {   // :998
                valid = true;
                break;
            }
        }
        if (valid) {
            method = thresholdingMethod;
            int index = method.indexOf(" ");
            if (index>0) method = method.substring(0,index);
            if (instance!=null) instance.methodChoice.select(method);
        }

    Every string starts with itself, so the loop is a seventeen-iteration way of writing
    `valid = true` and the seventeen names in `METHOD_NAMES` are never compared against
    anything. The module docstring names the caller this reaches: `IJ.java:1508` hands over the
    whole option string **after** `:1502`'s `ip.setAutoThreshold(method)` has been allowed to
    throw for an invalid name and the exception has been swallowed at `:1503-1504`, so a name
    `ImageProcessor.java:622-623` rejects still ends up in this field.

    **Transcribed as ij1 has it, loop included.** `translator`'s rule: a defect reproduced is a
    fidelity, and levelling this one to a membership test would make PyFiji answer
    `get_method()` differently from a running Fiji for exactly the arguments that matter. The
    loop is written as a loop rather than folded to `valid = True` so that the statement a
    reader has to disbelieve is on screen, and `tests/test_threshold_adjuster.py` drives a name
    that is not in `METHOD_NAMES` and asserts it is accepted.

    `:1008-1009`'s `instance.methodChoice.select(method)` is reached as of #555 and is the one
    place a static writes into a live widget.
    """
    global method

    if thresholding_method is None:                                  # :994-995
        return
    valid = False                                                    # :996
    for _name in METHOD_NAMES:                                       # :997
        if thresholding_method.startswith(thresholding_method):      # :998
            valid = True
            break
    if valid:                                                        # :1003
        method = thresholding_method                                 # :1004
        index = method.find(" ")                                     # :1005
        if index > 0:                                                # :1006
            method = method[:index]                                  # :1007
        if instance is not None:                                     # :1008-1009
            instance.select_method(method)


def get_mode():
    """getMode, ThresholdAdjuster.java:1014-1016 — `modes[mode]`, the word and not the index."""
    return MODES[mode]                                               # :1015


def set_mode(mode_name):
    """setMode, ThresholdAdjuster.java:1019-1035 — **and it does nothing with no window open**.

        if (instance!=null) synchronized (instance) {
            if (modes[0].equals(tmode)) mode = 0; ... else return;
            ta.setLutColor(mode); ta.doStateChange = true;
            ta.modeChoice.select(mode); ta.notify();
        }

    The whole body is inside the `instance!=null` test, which `setMethod` three methods above
    is **not** — so the sibling static that a macro can set with the window closed is the
    method and not the mode. That asymmetry is ij1's and is the reason `mode` is read back out
    of `Prefs` at `:97` while `method` is not.

    `Recorder.recordCall("ThresholdAdjuster.setMode(...)")` at `:394-396` is the caller a macro
    reaches, and ADR 0008 has no macro recorder, so the one live caller here is a test.
    """
    global mode

    if instance is None:                                             # :1020
        return
    if MODES[0] == mode_name:                                        # :1022-1023
        mode = 0
    elif MODES[1] == mode_name:                                      # :1024-1025
        mode = 1
    elif MODES[2] == mode_name:                                      # :1026-1027
        mode = 2
    else:                                                            # :1028-1029
        return
    instance.set_mode_from_static(mode)                              # :1030-1033


def is_dark_background():
    """isDarkBackground, ThresholdAdjuster.java:982-984 — a checkbox read from outside.

        return instance!=null?instance.darkBackgroundCheckbox.getState():false;

    **False when the window is closed**, which is not the same as the preference's value: a
    session that has never opened this window answers `False` even if `threshold.dark` is
    `true` on disk. `grep -rn "isDarkBackground" ij/` answers with `Thresholder.java:97` alone,
    where `Convert to Mask` uses it to decide which way round the mask goes — so closing the
    Threshold window changes what the next `Convert to Mask` produces. Reproduced.
    """
    return instance.dark_background.isChecked() if instance is not None else False


def update():
    """update, ThresholdAdjuster.java:968-980 — *"Notifies the ThresholdAdjuster that the
    image has changed. If the image has no threshold, it does not autothreshold the image."*

        if (instance!=null) {
            ThresholdAdjuster ta = ((ThresholdAdjuster)instance);
            ImagePlus imp = WindowManager.getCurrentImage();
            if (imp!=null && ta.previousImageID==imp.getID()) {
                if ((imp.getCurrentSlice()!=ta.previousSlice) && ta.entireStack(imp)) return;
                ta.previousImageID = 0;
                ta.setup(imp, false);
                ta.updateScrollBars();
            }
        }

    `previousImageID = 0` is the invalidation: `setup`'s staleness test at `:448` compares
    against it, so zeroing it forces the body to run. `enableAutoThreshold` is **false**, which
    is the javadoc's second sentence — a broadcast cannot create a threshold, only re-read one.

    **The guard on the stack arm reads the opposite way round to how it sounds**: a slice
    change while *Stack histogram* is ticked returns early, because the stack histogram is the
    same for every slice and recomputing it would cost a `StackStatistics` for nothing.

    Four callers in ij1: `Binary.java:96`, `IJ.java:1487` and `:1570`, and
    `ThresholdAdjuster.java:404` (the *Raw values* checkbox). `ij1/binary.py:343` is the one
    this port wires; the two in `IJ` are inside `setThreshold`/`resetThreshold` arms this port
    reaches by another route.
    """
    from pyfiji.ij1.window_manager import WindowManager

    if instance is None:                                             # :969
        return
    imp = WindowManager.current_image                                # :971
    if imp is None or instance.previous_image_id != imp.id:          # :972
        return
    if (imp.current_slice != instance.previous_slice               # :973-974
            and instance.entire_stack(imp)):
        return
    instance.previous_image_id = 0                                   # :975
    instance.setup_image(imp, False)                                 # :976
    instance.update_scroll_bars()                                    # :977


def closed():
    """`close()`'s statics half, ThresholdAdjuster.java:935 — `instance = null`.

    The window's own `close()` calls this; it is here rather than there because `instance` is
    this module's name and a window that cleared it would be writing into another module's
    global. `contrast_adjuster.closed()` is the same split for the same reason, and this one
    is shorter because the five preferences `:938-942` writes are the window's to read off its
    own checkboxes and are saved there.
    """
    global instance

    instance = None                                                  # :935


def lut_color(display_mode):
    """setLutColor, ThresholdAdjuster.java:368-380 — the mode index to an `ImageProcessor`
    LUT constant.

        case RED: lutColor = ImageProcessor.RED_LUT; break;
        case BLACK_AND_WHITE: lutColor = ImageProcessor.BLACK_AND_WHITE_LUT; break;
        case OVER_UNDER: lutColor = ImageProcessor.OVER_UNDER_LUT; break;

    **A switch with no default**, so a mode outside 0..2 leaves `lutColor` at whatever it was —
    and `lutColor` is an uninitialised `int`, which is `RED_LUT`. `:98` is the guard that makes
    that unreachable from the preference; nothing else writes `mode`. A function returning the
    constant rather than a method writing a field, because the only reader is the argument of a
    `setThreshold`.
    """
    from pyfiji.ij1.image_processor import (BLACK_AND_WHITE_LUT, OVER_UNDER_LUT, RED_LUT)

    if display_mode == BLACK_AND_WHITE:                              # :373-375
        return BLACK_AND_WHITE_LUT
    if display_mode == OVER_UNDER:                                   # :376-378
        return OVER_UNDER_LUT
    return RED_LUT                                                   # :370-372


def method_and_options(dark, histogram16, stack, no_reset):
    """`autoSetLevels`' option string, ThresholdAdjuster.java:508.

        String methodAndOptions = method+(darkb?" dark":"")+(hist16?" 16-bit":"")
                +(stack?" stack":"")+(noReset?" no-reset":"");

    Four words appended in a fixed order to the static `method`, and
    `ImageProcessor.setAutoThreshold(String)` reads every one of them back with
    `String.contains` — so the order is cosmetic to the parser and is transcribed anyway,
    because it is what a recorded macro would show and what `IJ.log` prints.

    **`" 16-bit"` sets two flags through one substring.** `:599`'s `method.contains("16")` and
    `:600`'s `addOne = !method.contains("16")` both fire, so asking for a 16-bit histogram also
    turns off the *add one to the threshold* rule — which is why an 8-bit and a 16-bit
    histogram of the same image do not give thresholds one apart.

    On a fresh preferences file this returns `"Default dark no-reset"`, which is the string
    `command-effects.tsv:158`'s 8-bit half is the answer to.
    """
    return (method                                                   # :508
            + (" dark" if dark else "")
            + (" 16-bit" if histogram16 else "")
            + (" stack" if stack else "")
            + (" no-reset" if no_reset else ""))


def threshold_high(dark, inverted_lut):
    """thresholdHigh, ThresholdAdjuster.java:556-560 — *"whether the (auto)-thresholded pixels
    should be those with high values"*.

        boolean invertedLut = ip.isInvertedLut();
        return invertedLut ? !darkb : darkb;

    An exclusive-or written as a conditional. **It has no caller**: `grep -n "thresholdHigh"
    ThresholdAdjuster.java` answers with the declaration and one line inside the nineteen-line
    commented-out block at `:543`, so this method is dead in ij1 1.54p and survives because the
    arithmetic it names moved into `ImageProcessor.setAutoThreshold:661-671` — the same four
    arms, spelled out rather than folded.

    Transcribed with no caller for `contrast_adjuster.auto_range`'s reason, and because a
    reader comparing the two spellings is the only way to see that they agree.
    """
    return (not dark) if inverted_lut else dark                      # :559


def roi_hash_code(roi):
    """roiHashCode, ThresholdAdjuster.java:961-963, over `Roi.getHashCode` (Roi.java:2873-2876).

        return roi!=null?roi.getHashCode():0;
        // Roi: hashCode() ^ Double.valueOf(getXBase()).hashCode()
        //             ^ Integer.rotateRight(Double.valueOf(getYBase()).hashCode(),16)

    ij1's comment says what it is for: *"a hashcode for the specified ROI that typically changes
    if it is moved, even though it is still the same object"*. `setup` reads it as one of five
    staleness terms (`:449`), and nothing else in ij1 calls either method.

    **`Object.hashCode()` is an identity hash and `id()` is the counterpart**, which is the
    file's one divergence that cannot be made exact: the two produce different numbers and the
    same *equivalence* — two reads of one unmoved roi agree, and a read after a move does not.
    Since the only use is `!=` against the previous read, equivalence is the whole requirement.

    `Double.hashCode` is `(int)(bits ^ (bits>>>32))` over the IEEE bit pattern, and
    `Integer.rotateRight(v, 16)` is a 32-bit rotation; both are transcribed exactly, because
    they are the half that *does* change when the roi moves and a Python `hash(float)` would
    not reproduce the bin a sub-pixel move lands in.
    """
    if roi is None:                                                  # :962
        return 0
    return (_identity_hash(roi)
            ^ _double_hash(float(roi.x))
            ^ _rotate_right(_double_hash(float(roi.y)), 16)) & 0xFFFFFFFF


def _double_hash(value: float) -> int:
    """`java.lang.Double.hashCode()` — `(int)(bits ^ (bits >>> 32))` over `doubleToLongBits`."""
    bits = struct.unpack(">Q", struct.pack(">d", value))[0]
    return (bits ^ (bits >> 32)) & 0xFFFFFFFF


def _rotate_right(value: int, distance: int) -> int:
    """`java.lang.Integer.rotateRight(int, int)` on a 32-bit word."""
    value &= 0xFFFFFFFF
    return ((value >> distance) | (value << (32 - distance))) & 0xFFFFFFFF


def _identity_hash(obj) -> int:
    """`Object.hashCode()`'s counterpart — see `roi_hash_code` on why it is `id()`."""
    return id(obj) & 0xFFFFFFFF


def plot_hmax(stats):
    """`ThresholdPlot.setHistogram`'s y-scale rule, ThresholdAdjuster.java:1123-1131.

        int maxCount2 = 0;
        for (int i = 0; i < stats.nBins; i++)
            if ((histogram[i] > maxCount2) && (i != stats.mode)) maxCount2 = histogram[i];
        hmax = stats.maxCount;
        if ((hmax>(maxCount2 * 1.5)) && (maxCount2 != 0)) hmax = (int)(maxCount2 * 1.2);

    One spike taller than one and a half times the runner-up is drawn at 1.2 times it instead,
    so a saturated background does not flatten every other bar to a pixel.

    **It is a different rule from the one `Default` uses on the same histogram.**
    `auto_thresholder.default_iso_data` damps at `2`/`1.5` where this damps at `1.5`/`1.2`, and
    `contrast_adjuster`'s plot damps at `2`/`1.5` again — three rules over two files, and the
    only one that *writes back* into the histogram is `defaultIsoData`'s (into its own copy).
    This one leaves `stats.histogram` alone and returns the ceiling, which is why
    `originalModeCount` (`:1125`) can be read afterwards.

    Returns `(hmax, original_mode_count)`, the two things `:1125` and `:1129-1131` produce;
    `originalModeCount` has exactly one reader, the commented-out `autoSetLevels` block at
    `:539`, so it is returned and stored and never used — ij1's state, kept so the field a
    reader greps for exists.
    """
    histogram = stats.histogram                                      # :1124
    original_mode_count = int(histogram[stats.mode])                 # :1125
    max_count2 = 0                                                   # :1123
    for i in range(stats.n_bins):                                    # :1126-1128
        if histogram[i] > max_count2 and i != stats.mode:
            max_count2 = int(histogram[i])
    hmax = stats.max_count                                           # :1129
    if hmax > (max_count2 * 1.5) and max_count2 != 0:                # :1130
        hmax = int(max_count2 * 1.2)                                 # :1131
    return hmax, original_mode_count


def damped_colors(palette):
    """`ThresholdPlot.setHistogram`'s brightness clamp, ThresholdAdjuster.java:1146-1156.

        final int brightnessLimit = 1800; // 0 ... 2550 scale; brightness is reduced above
        for (int i=0; i<256; i++) {
            int sum = 4*(r[i]&255) + 5*(g[i]&255) + (b[i]&255);
            if (sum > brightnessLimit) {
                r[i] = (byte)(((r[i]&255)*brightnessLimit*2)/(sum+brightnessLimit));
                ...

    The histogram's bars are drawn in the image's own LUT colours, and a bar painted in a LUT
    entry near white is invisible against the white background — so any entry whose weighted
    brightness `4R + 5G + B` exceeds 1800 out of 2550 is scaled down by
    `2*limit/(sum+limit)`, a factor that is 1 at the limit and falls towards 0 for pure white.

    **The weights are not the luminance coefficients** (which would be about 2.1/7.2/0.7 on the
    same scale) — ij1 weights blue a tenth of green, so a saturated blue entry is never damped
    at all: `4*0 + 5*0 + 255 = 255`, far under the limit. That is why a `Blue` LUT's histogram
    is drawn in full-strength blue and a `Yellow` one is not.

    Integer division throughout, and the `&255` are Java's sign-extension tax on `byte`. A
    256x3 `uint8` array in and another out; the input is not modified, where ij1 damps `r`,
    `g` and `b` in place — they are local copies there, so nothing observes the difference.
    """
    import numpy as np

    out = np.array(palette, dtype=np.int32, copy=True)
    limit = 1800                                                     # :1147
    total = 4 * out[:, 0] + 5 * out[:, 1] + out[:, 2]                # :1149
    over = total > limit                                             # :1150
    if over.any():
        scaled = (out[over] * (limit * 2)) // (total[over] + limit)[:, None]   # :1151-1153
        out[over] = scaled
    return out.astype(np.uint8)


#: The three arms of this running row that are **not** built, keyed by the arm. Each is raised
#: where the arm is, in `ui/threshold_adjuster.py`, which is `contrast_adjuster.NOT_TRANSCRIBED`'s
#: shape and #290's rule: a row names what it reaches first. None of the three is on either
#: specimen's path and none buys a mechanism name — `command_survey.mechanism_named` answers
#: `None` for all three, which `tests/test_threshold_adjuster.py` asserts.
NOT_TRANSCRIBED = {
    "stack": ("ij.process.StackStatistics behind ThresholdAdjuster's `Stack histogram` "
              "checkbox, which ThresholdPlot.setHistogram:1081-1087 builds over the whole "
              "stack (or over one channel of a hyperstack through "
              "ChannelSplitter.getChannel) and :1090-1095 then writes back as the image's "
              "display range; ij1/stack_statistics.py has the class and declines a custom "
              "bin count, and IJ.setStackThreshold (IJ.java:1512-1550) is the second half, "
              "saving and restoring Analyzer.getMeasurements around its own StackStatistics"),
    "nan": ("ij.plugin.filter.NaNBackgrounder, which the `Set to NaN` answer to "
            "ThresholdAdjuster.java:844-845's box runs as a command, and which is not in "
            "this tree. The box is ij.gui.YesNoCancelDialog and is built as of #620, so "
            "this entry names what the answer reaches rather than the widget that asks: "
            "both of its arms are a whole class away, the other being the 8-bit mask "
            "conversion"),
    "method": ("fifteen of ij.process.AutoThresholder's seventeen histogram algorithms, "
               "which auto_thresholder.get_threshold refuses by name because "
               "command-effects.tsv:158 grades Default and nothing else — the drop-down "
               "lists all seventeen because ij1's does, and selecting one of the fifteen "
               "raises where ij1 would compute"),
}


def _refuse(arm):
    """One raiser for the three branches of this running row that are not built.

    `contrast_adjuster._refuse`'s shape exactly: the sentences live in this module because
    they are ij1 readings, and the raise sites live in `ui/threshold_adjuster.py` because
    that is where the arm is. `claim_audit` sees one claim per arm either way; what the split
    buys is that a reader who greps the window for `_refuse` finds three lines and a reader
    who greps this module for a sentence finds three paragraphs.
    """
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED[arm]} yet")


class ThresholdAdjuster:
    """ThresholdAdjuster, ThresholdAdjuster.java:18-1037. A `PlugInDialog`, one row.

    A `run` method rather than an `__init__`, `channels.Channels.run`'s reason: the door
    `executer` opens, and a refusal inside an object's initialisation is one a caller cannot
    catch as a row's answer. Here it is also the *true* shape, and ij1 makes it hard to see —
    the class has a `public void run()` at `:873` and that is `Runnable`'s, not `PlugIn`'s. See
    the module docstring.
    """

    def run(self, arg):
        """The constructor, ThresholdAdjuster.java:73-290.

            public ThresholdAdjuster() {
                super("Threshold");                                     // :74
                ImagePlus cimp = WindowManager.getCurrentImage();       // :75
                if (cimp!=null && cimp.getBitDepth()==24) {             // :76
                    IJ.error("Threshold Adjuster", "...grayscale...");  // :77-84
                    return;                                             // :85
                }
                if (instance!=null) {                                   // :87
                    instance.firstActivation = true;                    // :88
                    instance.toFront();                                 // :89
                    instance.setup(cimp, true);                         // :90
                    instance.updateScrollBars();                        // :91
                    return;                                             // :92
                }
                WindowManager.addWindow(this);                          // :95

        `arg` is never read; `IJ_Props.txt:124` is a bare class name.

        **The singleton door is `contrast_adjuster.run`'s with the title test removed.** There
        the live window might be one of three and the second click decides between raising it
        and replacing it; here there is one title, so every second click raises — and then does
        three more things ij1's `ContrastAdjuster` does not: it re-runs `setup` with
        `enableAutoThreshold` **true**, which means a second `Image ▸ Adjust ▸ Threshold...` on
        an unthresholded image auto-thresholds it, and it arms `firstActivation` so that the
        activation this `toFront` is about to cause does **not** re-read the image.

        **The 24-bit guard is above `super(...)` in effect and below it in text**, which is why
        ij1's error box appears with no window behind it: `super("Threshold")` has built the
        `java.awt.Dialog` by `:76` but nothing has shown it. Here the window is built by
        `show_listener` *after* the guard, so the two orders agree on everything observable and
        this port never constructs a window it throws away — `contrast_adjuster.run`'s same
        reordering, with the same argument.
        """
        global instance

        from pyfiji.ij1.ij import IJ
        from pyfiji.ij1 import window_manager
        from pyfiji.ij1.window_manager import WindowManager

        cimp = WindowManager.current_image                           # :75
        if cimp is not None and cimp.bit_depth() == RGB_BIT_DEPTH:   # :76
            IJ.error(ERROR_TITLE, ERROR_MESSAGE)                     # :77-84
            return                                                   # :85
        if instance is not None:                                     # :87
            # `:88` is overwritten by `:90` whenever `cimp` is non-null, because `setup` ends
            # with `firstActivation = false` (`:485`) on every path past its null guard. So
            # the assignment is live exactly when there is no current image, which is the one
            # case `setup` returns at `:427` before reaching `:485`.
            instance.first_activation = True                         # :88
            window_manager.to_front(instance)                        # :89
            instance.setup_image(cimp, True)                         # :90
            instance.update_scroll_bars()                            # :91
            return                                                   # :92
        if show_listener is None:
            raise RuntimeError(
                "ThresholdAdjuster.run has no way to open a window: "
                "threshold_adjuster.show_listener is unset. Install ui/main_window "
                "(the application does) or build a ThresholdAdjusterWindow directly "
                "(a test does).")
        # `:95-289` — `WindowManager.addWindow`, `instance = this`, the mode preference,
        # `IJ.register`, the widgets, `pack`, the remembered location, `show()`, the worker
        # thread and `setup()`, all of which the window does for itself.
        instance = show_listener()                                   # :95-289


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers. `MENU_ROWS` maps label to the argument `run` is handed,
#: and this class reads none — `IJ_Props.txt:124` is a bare class name, so the argument is the
#: empty string `Executer` passes for every props row without one.
MENU_ROWS = {
    "Threshold...": "",                           # IJ_Props.txt:124 adjust04 · Ctrl+Shift+T
}

#: The class those labels run — `executer.ROW_DECLARATIONS`' second name.
MENU_COMMAND = ThresholdAdjuster
