"""TRANSCRIPTION — ij/plugin/frame/ThresholdAdjuster.java, `Image ▸ Adjust ▸ Threshold...`.

One row, and it **refuses**, because the click the reference measured walks straight into the
window. For [#452](https://github.com/aseeber/PyFiji/issues/452).

    Image ▸ Adjust ▸ Threshold...    ij.plugin.frame.ThresholdAdjuster
                                     IJ_Props.txt:124 adjust04, spelled "Threshold...[T]"

The `[T]` is a props-file shortcut `Menus` parses out, so the command table's key is the
bracketless label — `contrast_adjuster.LABELS` makes the same note three rows above this one
and cites the line, and `command-effects.tsv:158` joins on the same key.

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

`ij1/channels.py` and `ij1/color_picker.py` are the two `PlugInDialog` rows that already say
*the refusal is at statement one* for exactly that reason, and `ij1/contrast_adjuster.py` is
the one that does **not**: `ContrastAdjuster` overrides `run(String)` (`ContrastAdjuster.java:67`),
so there the two are different methods. This class is the third of the first kind and the
first where a reader — or a call graph keyed on the name `run` — has a same-named decoy to
land on. The decoy is one statement below `show()` (`:279`, `:281-283`); the row is above it.

WHY THIS ROW REFUSES AND `Color Threshold...` DOES NOT, AND THE DIFFERENCE IS ONE `!`
=====================================================================================
`ij1/color_thresholder.py` sits one row **below** this one in the same submenu, is the same
shape — a `ij.plugin.frame.*` window class whose constructor is the command — and it is
**built**, because its guard turns the measured specimens away before the window:

    ColorThresholder.java:96    if (imp!=null && imp.getBitDepth()!=24) { IJ.error(...); return; }
    ThresholdAdjuster.java:76   if (cimp!=null && cimp.getBitDepth()==24) { IJ.error(...); return; }

The same test with the comparison negated. ADR 0014's two specimens are 8-bit and 16-bit
(`command-effects.tsv:158`), so `Color Threshold...`'s guard fires on both and this one fires
on neither: the same pair of images that makes one row an error message makes the other a
window. That is why this module is `MENU_GAPS` and that one is `MENU_ROWS`, and it is a
measurement rather than a reading of the class hierarchy — `docs/wayfinder/adjust-rows.md` §1
makes the same argument for the submenu's other pair.

The RGB arm is therefore real, reachable and **not built here**: `ERROR_TITLE` and
`ERROR_MESSAGE` below are what a 24-bit click gets in ij1, transcribed as constants so the
sentence can be checked, while the row itself answers every click with the refusal. A bucket
is per row and not per specimen, and both of this row's specimens reach `:95`.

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
one's. The specimen is `IJ.openImage` of a TIFF (`tools/command_effects.js:2201`), and
`FileOpener.java:513` builds it a **fresh** `IndexColorModel` through
`LookUpTable.createGrayscaleColorModel` (`LookUpTable.java:118`, whose `:135` is the `new`) —
content-identical to the static `ImageProcessor.defaultColorModel` (`:2678`) that `:1157` then
installs as `cm`, and a different object. Hence: specimen a's threshold is invisible to `:452`
and is auto-replaced, specimen b's is seen and kept, and the difference between the two cells
is one missing early return in a processor subclass.

`ImageProcessor.java:763-765` is the corroboration, not a fourth reading: `scaleAndSetThreshold`
sends an upper level of exactly 255 to **65535** on a 16-bit image, so had `autoSetLevels` run
on specimen b its upper bound could not have stayed at 62009.

AND THE PREDICATE READS A FIELD ADR 0007 GAVE PyFiji NO COUNTERPART FOR
=======================================================================
This is the second reason the row cannot be built, and it outlives the window.
`ij1/image_processor.py`'s `set_color_model` already writes it down from the other side —
*"`baseCM`, `rLUT1`/`rLUT2` and `inversionTested` are caches with no counterpart: the first two
are the threshold painting layer `ImagePlus.set_threshold` refuses"*. `:452-453` is the one
statement in this port's reading of ij1 that **decides an outcome** from that cache, so
building the window would not be enough: `is_threshold` below is transcribed as a function of
the two colour models rather than of an `ImageProcessor`, because PyFiji has no processor that
can answer it.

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
the declaration and called this class *"a `PlugInFrame` PyFiji does not have"*; #452 corrects
that line. The distinction is load-bearing since
[#406](https://github.com/aseeber/PyFiji/issues/406): `ui/plug_in_frame.PlugInFrame` **is**
built, so a row filed under the wrong superclass would read as buildable today.

WHAT IS NOT TRANSCRIBED
=======================
Everything from `:95`, which the refusal sentence names once. In ij1's order:

* the window — `WindowManager.addWindow(this)` (`:95`), a `ThresholdPlot` `Canvas` built as a
  field initialiser at `:41` and added at `:116`, a percentile `Label` (`:123`), two
  `java.awt.Scrollbar`s through `GUI.fixScrollbar` (`:128-170`), two `TextField`s (`:150`,
  `:177`), the method and mode `Choice`s (`:186-199`), five `Checkbox`es in a `GridLayout(3,2)`
  (`:209-235`), four `TrimmedButton`s (`:248-263`), `GUI.scale`/`pack`/`Prefs.getLocation`/
  `show()` (`:271-279`) and the `"ThresholdAdjuster"` worker thread (`:281-283`);
* `ThresholdPlot` itself (`:1040-1225`) — a 256×48 histogram at `Prefs.getGuiScale()`, its
  colour-damping pass at `:1146-1156` (any LUT entry whose `4R+5G+B` exceeds 1800 is pulled
  down so the bar stays visible), the second-highest-bin rule at `:1123-1131` that stops one
  spike flattening the plot, and a `paint` whose three modes draw different rectangles;
* `doUpdate`'s eight-action switch (`:886-930`) and every arm of it: `reset` (`:731`),
  `autoThreshold` (`:830`), `apply` (`:837`) through `runThresholdCommand` (`:859`), which is
  `ij1/thresholder.py`'s `run("mask")`, `changeState` (`:825`), `doSet` (`:749`) with its
  `Set Threshold Levels` `GenericDialog` (`:764-767`), and the two slider arms (`:693`, `:716`);
* `setup`'s own tail — `updateLabels` (`:646`), `updatePercentiles` (`:606`) and `updatePlot`
  (`:592`), all three below `show()`;
* `autoSetLevels` (`:503-550`) — `imp.setAutoThreshold(methodAndOptions)`, which is
  `ij1/auto_thresholder.get_threshold`'s refusal one call down, plus 19 commented-out lines
  (`:531-549`) of the arithmetic it replaced;
* the six preferences `close()` writes (`:937-942`). Five of them are in the fixture —
  `docs/wayfinder/ij-prefs-audit.md` lists `.threshold.dark`, `.loc`, `.mode`, `.no-reset` and
  `.raw` with citations into this file — and `ij1/prefs.py` carries none, for
  `contrast_adjuster.LOC_KEY`'s reason: nothing here can open the window that would save one.

`ThresholdAdjuster.update()` (`:968-980`) is the seventh absence and it is already named
elsewhere: `ij1/binary.py:334,349` refuses it by name where `Binary.java:96` fires it, and
`IJ.java:1487,1570` fire it twice more.
"""
from __future__ import annotations

from pyfiji.ij1 import auto_thresholder
from pyfiji.ij1.image_plus import NO_THRESHOLD
from pyfiji.ij1.shortfall import NotTranscribed

#: `:74`'s `super("Threshold")`. **Not the row's label**, which is `Threshold...`;
#: `command-effects.tsv:158`'s `wins` and `dlg` terms both read this string, which is why the
#: cell says `Threshold` where the menu says `Threshold...`. `color_thresholder.WINDOW_TITLE`
#: is the same distinction one row below, and there the two words are also in a different
#: order.
WINDOW_TITLE = "Threshold"

#: `:21-26`, the six preference keys `close()` writes at `:937-942`. Declared for
#: `memory_monitor.SIZE`'s reason — a reader finding them absent would have to guess whether
#: that was a reading or an oversight — and because five of the six are rows of
#: `docs/wayfinder/ij-prefs-audit.md` whose citation is a line of this file. The sixth,
#: `SIXTEEN_BIT`, is written by the same `close()` and is **not** in
#: `docs/wayfinder/ij-prefs-fixture.txt`; nothing here can say why, and the pair is recorded
#: rather than explained.
LOC_KEY = "threshold.loc"
MODE_KEY = "threshold.mode"
DARK_BACKGROUND = "threshold.dark"
NO_RESET = "threshold.no-reset"
RAW_VALUES = "threshold.raw"
SIXTEEN_BIT = "threshold.16-bit"

#: `:27-28` — the three display modes, in the order the `modeChoice` lists them, and the
#: `ImageProcessor` LUT constant each selects at `:368-379`. `RED` is index 0 and is what
#: `Prefs.get(MODE_KEY, RED)` falls back to at `:97`; `ij1/image_processor.py:4120` is where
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
#: index, so `METHOD_NAMES[DEFAULT]` is ij1's `method` field at its initial value.
DEFAULT = 0
METHOD_NAMES = auto_thresholder.get_methods()

#: `:46`, `int sliderRange = 256` — the span of both `Scrollbar`s, and unlike
#: `contrast_adjuster.SLIDER_RANGE` it is never rewritten: this class's sliders are always in
#: the 0-255 coordinate `scale_down` produces. Declared because the refusal counts the
#: scrollbars and a reader should be able to see what they are made of.
SLIDER_RANGE = 256

#: `:248-263`, in the order `FlowLayout(FlowLayout.RIGHT, hgap, 0)` lays them out — which is
#: **not** the order of `doUpdate`'s switch (`:870`, `RESET` first). `contrast_adjuster.BUTTONS`
#: is the same four words in a different order for the same reason: there they are a
#: `GridLayout(0,2)`.
BUTTONS = ("Auto", "Apply", "Reset", "Set")

#: `:76`'s `getBitDepth()==24`, the one bit depth this class turns away — the exact negation of
#: `color_thresholder.RGB_BIT_DEPTH`'s test. Written as the number ij1 compares against.
RGB_BIT_DEPTH = 24

#: `:77`'s `IJ.error(title, ...)` and `:78-84`'s message, with ij1's own newlines and its
#: `"\n \n"` blank line. Unreached in PyFiji — see the module docstring's second section — and
#: transcribed so the sentence that says a 24-bit click gets an error box rather than a window
#: can be checked against the source instead of believed.
ERROR_TITLE = "Threshold Adjuster"
ERROR_MESSAGE = (
    "Image>Adjust>Threshold only works with grayscale images.\n \n"
    "You can:\n"
    "   Convert to grayscale: Image>Type>8-bit\n"
    "   Convert to RGB stack: Image>Type>RGB Stack\n"
    "   Convert to HSB stack: Image>Type>HSB Stack\n"
    "   Convert to 3 grayscale images: Image>Color>Split Channels\n"
    "   Do color thresholding: Image>Adjust>Color Threshold\n")

#: `:36`, `static ThresholdAdjuster instance`. Assigned at `:96`, one statement **below** the
#: raise, so this is `None` on every path PyFiji can take — `color_thresholder.instance` is
#: `None` for the same reason and says the same thing. A module-level name rather than a class
#: attribute because ij1's is `static`: a second click would find whatever the first left.
instance = None

#: `:39`, `static String method = methodNames[DEFAULT]`. A **static**, so it outlives the
#: window and is the one piece of this class's state that a port with no window can still be
#: asked for — `get_method` and `set_method` below are its two doors and both are above `:95`.
method = METHOD_NAMES[DEFAULT]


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

    **Takes two colour models and not an `ImageProcessor`, which is the transcription's one
    deliberate divergence and is forced.** ADR 0007 gave this port no `baseCM`:
    `ij1/image_processor.py`'s `set_color_model` says so in as many words. Java's `!=` on two
    references is an identity comparison, so this is `is not` and not `!=` — the two models the
    measured specimens hold are *content*-identical 256-entry grey ramps
    (`command-effects.tsv:158` records `img.lut=256:f3a25aa9` for both) and different objects,
    and an equality test would answer false where ij1 answers true.

    No caller in `src/pyfiji`: every path into `setup` is below `:95`. It is here for
    `contrast_adjuster.auto_range`'s reason — the statement the row's measured cell turns on,
    transcribed ahead of the window it lives in, with `tests/test_threshold_adjuster.py`
    deriving the claim from `build/ij1src/` so it cannot rot.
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

    `:1008-1009`'s `instance.methodChoice.select(method)` is the window and is not reached:
    `instance` is `None` on every path here, for the reason that name's comment gives.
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
        # `:1008-1009` — `instance.methodChoice.select(method)`. Unreachable; see `instance`.


#: The mechanism this row waits on. One sentence naming one mechanism,
#: `memory_monitor.NOT_TRANSCRIBED_SENTENCE`'s rule — the worker thread, the eight-action
#: switch, the `ThresholdPlot` canvas and the six preferences are named in this module's
#: docstring and not in the refusal.
#:
#: The class is named rather than the window's contents because that is the node
#: `mechanism_reach` can walk to, and `ij.plugin.frame.PlugInDialog` is the group this row
#: joins: `channels`, `color_picker` and `contrast_adjuster`'s three labels are already in it,
#: and `docs/wayfinder/non-image-windows.md` §1's prediction is that the queue's largest entry
#: falls in class-sized groups rather than all at once.
NOT_TRANSCRIBED_SENTENCE = (
    "a non-image top-level window for ij.plugin.frame.PlugInDialog, which this class extends "
    "(ThresholdAdjuster.java:18) and whose constructor is the command — super(\"Threshold\") "
    "at :74 has already built the java.awt.Dialog when :76 asks whether the image is RGB, and "
    "everything from :95 is that window: a ThresholdPlot histogram Canvas, two "
    "java.awt.Scrollbars, two TextFields, two Choices, five Checkboxes and four "
    "TrimmedButtons in a GridBagLayout, and the worker thread :281-283 starts to serve them")


class ThresholdAdjuster:
    """ThresholdAdjuster, ThresholdAdjuster.java:18-1037. A `PlugInDialog`, one row.

    A `run` method rather than an `__init__`, `channels.Channels.run`'s reason: the door
    `executer` opens, and a refusal inside an object's initialisation is one a caller cannot
    catch as a row's answer. Here it is also the *true* shape, and ij1 makes it hard to see —
    the class has a `public void run()` at `:873` and that is `Runnable`'s, not `PlugIn`'s. See
    the module docstring.

    Registered through `MENU_GAPS` and therefore never constructed by `executer`; the class is
    declared so that a citation into `ij.plugin.frame.ThresholdAdjuster` lands somewhere true
    and so that the day the window is built there is a door to hang it on.
    """

    def run(self, arg):
        """The constructor, ThresholdAdjuster.java:73-290 — refused at `:74`.

            public ThresholdAdjuster() {
                super("Threshold");                                     // :74
                ImagePlus cimp = WindowManager.getCurrentImage();       // :75
                if (cimp!=null && cimp.getBitDepth()==24) {             // :76
                    IJ.error("Threshold Adjuster", "...grayscale...");  // :77-84
                    return;                                             // :85
                }
                if (instance!=null) { ... instance.toFront(); ... }     // :87-93
                WindowManager.addWindow(this);                          // :95

        `arg` is never read; `IJ_Props.txt:124` is a bare class name.

        **Refused at `:74` and not at `:95`**, which is the difference from
        `color_thresholder.ColorThresholder.run` one row below. There `super(...)` is a
        `PlugInFrame` constructor that shows nothing and registers nothing, so the two
        statements of the guard could be built above it. Here the guard is reachable too — a
        24-bit click gets `ERROR_MESSAGE` and no window — but the two specimens
        `command-effects.tsv:158` measures are 8-bit and 16-bit, so the row's *measured*
        answer is the window and the honest bucket is the whole row's.
        """
        raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED_SENTENCE} yet")


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers, and it goes in `MENU_GAPS` rather than `MENU_ROWS`: both
#: specimens of `command-effects.tsv:158` reach `:95`, so a click has no arm here that answers.
#: `contrast_adjuster.MENU_GAPS` is the same declaration three rows above, over three labels of
#: one window; this is one label of another.
MENU_GAPS = {
    "Threshold...": NOT_TRANSCRIBED_SENTENCE,     # IJ_Props.txt:124 adjust04 · Ctrl+Shift+T
}
