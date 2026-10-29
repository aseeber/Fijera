"""TRANSCRIPTION — ij/plugin/Histogram.java, `Analyze ▸ Histogram`.

185 lines, four methods, six statics — and **the row touches `ij.gui.HistogramWindow`
twice, and the first time is not a window.** For
[#369](https://github.com/aseeber/PyFiji/issues/369) and
[#569](https://github.com/aseeber/PyFiji/issues/569), which built that class and made the
row run; findings in `docs/wayfinder/histogram-rows.md`.

    run(arg)                    the three-way door, the range, and two calls it cannot make :31-81
    showDialog(imp)             the static seed, eleven widgets, the static write-back      :83-151
    textValueChanged(e)         one listener body that only ever clears                     :153-158
    setupDialog(imp, flags)     a private copy of IJ.setupDialog that has drifted from it   :160-183

    Analyze ▸ Histogram    ij.plugin.Histogram    Menus.java:221 / :224

Not an `IJ_Props.txt` row — see `ij1/scale_dialog.py`'s docstring for why the `Analyze`
menu's own items cite `Menus.addPlugInItem` instead. **This row is the one platform fork in
that whole method**, and `ij1/menus.py:3155` already says so: `Menus.java:220-224` adds the
item with keycode `0` and puts `VK_H` in `shortcuts` separately on macOS, and passes
`KeyEvent.VK_H` straight to `addPlugInItem` everywhere else. The label is the same both ways
and so is the class, which is why the registry below carries one entry and not two.

~~THE FIELD THE ROW WAITS ON IS NOT A WINDOW, AND THE WINDOW NEVER READS IT~~
=========================================================================
**The row runs as of [#569](https://github.com/aseeber/PyFiji/issues/569)** and is waiting
for nothing, because that ticket built `ij.gui.HistogramPlot` and `ij.gui.HistogramWindow`; the static below moved to
`ij1/histogram_window.py:44`, its declaration site. The section is kept because the
argument for parking it here was *"the class PyFiji has ruled absent"* — a sentence whose
whole content was the absence, and which therefore had to retire with it rather than be
defended. Everything it says about ij1's own coupling is still true and is now checkable
from two modules instead of one.

`showDialog:85` is

    nBins = HistogramWindow.nBins;

and `:143` is `HistogramWindow.nBins = nBins`. Those two lines are **the only reader and
the only writer of that field in the whole 1.54p tree** — `grep -n "HistogramWindow" ij/
--include=*.java` outside `HistogramWindow.java` itself answers thirteen lines and exactly
two of them touch `nBins`, both here. `HistogramWindow.java:44` declares
`public static int nBins = 256` and its own 727 lines never read it: every other `nBins` in
that file is `stats.nBins`, a field of the statistics object it is handed.

So the row's remembered bin count is parked on a class that could have kept it itself.
~~*"`_window_n_bins` below is that field, and it lives in this module rather than in an
`ij1/histogram_window.py` for a reason that is a measurement and not a convenience"*~~ —
`histogram_window.n_bins` is that field now, and the reason the old placement gave was the
absence of the module rather than a property of the coupling. **ij1's own coupling is still
exactly one plugin class to one static**, and `window_n_bins()` plus `showDialog:143` are
still its only reader and its only writer here; what changed is that both now name the
class the declaration is on. `ij1/image_statistics.py:139-144` was cited as the precedent
from the other side and has moved the same way on the same ticket: `histYMax` is a field
there now, for the same reason.

**And the whole of it is inside `if (!IJ.isMacro())`.** `:84` guards the read and `:141`
guards the write, and `IJ.run` sets `macroRunning` for the duration (`IJ.java:324-327`), so
a click moves the static and the identical options string through `IJ.run` does not.
Measured both ways: `histogram-reference.tsv`'s `seed` group walks `mr=0` and `mr=1` over the
same eight option strings, and `windowNBins` is `64` on one and `256` on the other for
`bins=64 use`.

~~WHERE THE ROW STOPS~~ — AND `run:71` IS WHERE *Y_max* IS HONOURED OR DROPPED
==============================================================================
`run:70` is `new HistogramPlot()`, `:79` is `plot.draw(imp, nBins, xMin, xMax, iyMax)` and
`:80` is `plot.show()`. All three run as of
[#569](https://github.com/aseeber/PyFiji/issues/569), and the whole method is transcribed
and graded against `docs/wayfinder/histogram-reference.tsv`'s 363 measured cases — the two
groups that were gated, `plot` and `table`, are the ones this ticket paid.

**The fork at `:71` decides more than which statistics class runs.** `stackHistogram ||
customHistogram` sends a click to `:75-77`, which sets `stats.histYMax = iyMax` before
drawing; the `else` at `:79` passes `iyMax` to a parameter
`HistogramPlot.draw(ImagePlus,int,double,double,int)` **declares and never reads**. So the
dialog's *Y_max:* field is obeyed on one arm and silently dropped on the other, and which
arm a click takes is decided by `customHistogram` — a predicate about the pixel *range*.
`ij1/histogram_plot.py`'s docstring carries the reading; it is noted here because this is
the call site that writes the number down twice and gets one of them back.

**`:74` is the other statement worth reading twice**: `new ImagePlus("Temp",
imp.getProcessor())` wraps the current slice in an image with no selection, so a
single-slice custom histogram of a *stack* measures the whole plane even when a selection
is set. `command-effects.tsv:356`'s 8-bit specimen is exactly that case.

A BIN WIDTH THAT IS NOT 1 COSTS THE PLOT BOTH ITS MACRO PROPERTIES, SILENTLY
============================================================================
`HistogramPlot.show():374` is `rt.getColumnIndex("value")`. `HistogramWindow.getResultsTable
():508` is

    String vheading = stats.binSize==1.0?"value":"bin start";

so on any image whose bin width is not exactly `1.0` the column is called something else,
`rt.getColumn(-1)` throws, and `:380`'s `catch (Exception e) {}` swallows it. The plot is
shown with neither `XValues` nor `YValues` set, `Plot.getValues()` in the macro language
finds nothing, and nothing is logged.

Measured twice, independently. `histogram-reference.tsv`'s `table` group carries `binSize`
per specimen: `1.0` on 8-bit, on RGB and on the calibrated 8-bit, `19.53125` on 16-bit and
`0.9990234375` on 32-bit — so a float image loses them for being a *thousandth* off. And
`docs/wayfinder/command-effects.tsv:356` recorded this row on a running Fiji months before
the ticket: `img.prop=2:03bf2225` on the 64x64x17 8-bit specimen and `img.prop=0:e3b0c442`
on the 96x64x16 16-bit one, where `e3b0c442` is the empty digest.

THE PRIVATE COPY OF `IJ.setupDialog` HAS DRIFTED FROM IT IN SEVEN WAYS, AND ONE OF THEM IS
WHY THE COPY EXISTS
==========================================================================================
`setupDialog:160-183` is 24 lines; `IJ.setupDialog` (`IJ.java:1250-1293`) is 44. They ask the
same question — *does this row process the whole stack?* — and this class answers it itself.
Seven differences, in the order `IJ.setupDialog` reaches them, with the verdict each earns:

    :1251-1254  imp==null || ij.hotkey escape      absent    inert here, and measurably so
    :1258-1261  a composite arm                    absent    LIVE, not measured
    :1268-1269  if (hideProcessStackDialog) return absent    LIVE, and a user can tick it
    :1270       " There is\nno Undo..." note       absent    the question's text
    :1272       "Process Stack?" / "Process all N" :170-171  "Histogram" / "Include all N"
    :1276-1285  the virtual-stack refusal          absent    LIVE, and it is the reason
    :1260/:1264/:1287  flags | DOES_STACKS         :166/:177 flags + DOES_STACKS -- inert

**The sixth is why the copy is there at all.** `IJ.setupDialog:1276-1285` refuses a virtual
stack — *"Use the Process>Batch>Virtual Stack command…"* — and returns `DONE`, guarded on
`(flags&NO_CHANGES)==0`. Both of this class's call sites pass `flags=0`, so the guard would
fire, and the shared helper would stop `Analyze ▸ Histogram` on a virtual stack with an error
about a command for *processing* one. Counting pixels changes none of them. The copy is the
class opting out of a refusal written for rows that write, and the six other differences are
what a fork costs once it has been taken.

**The third is the one a user can see.** `Edit ▸ Options ▸ Misc...` draws a checkbox labelled
*Hide "Process Stack?" dialog* (`Options.java:38`) whose only effect is
`IJ.hideProcessStackDialog = gd.getNextBoolean()` (`:74`), and `IJ.java:1268` is its only
reader in the tree. Tick it and every `PlugInFilter` row stops asking; `Analyze ▸ Histogram`
keeps asking. Measured: the `setuparm` group drives both methods on the same inputs and
carries an `agrees` cell, plus one `hide=1` case on `IJ.setupDialog` alone.

**The first is inert, and the reason is a count rather than a reading.** `ij.hotkey` is
written `true` at exactly two sites in the tree — `ImageJ.java:521` for `Clear` and `:570`
for `Fill` and `Draw` — so no invocation of this row can set it, however the row is reached;
`Analyze ▸ Histogram`'s own `H` accelerator goes through `doCommand` at `:574` and touches
the field not at all. And `imp` cannot be null, because `run:32` is `IJ.getImage()`. The
seventh is inert too: `+` and `|` agree whenever the left operand has the bit clear, and both
call sites pass `0`. Both are recorded because a reader cannot tell an inert difference from
an absent one without being told which.

**The second is live and is not measured here**, which is said rather than left to the gate
count: no specimen in `histogram-reference.tsv` is a `CompositeImage`, so the `agrees` cell
is `true` in all 54 of the cases that carry it and would not be on a composite in COMPOSITE
mode under any options string without `slice` in it.

NOT TRANSCRIBED
===============
Three sites, and **none of them names a mechanism**, because the row runs:

    record    :175-180        ij.plugin.frame.Recorder        two recordOption calls
    alt       :35             IJ.setKeyUp                     clears a modifier, then repaints
    range16   :51             ImagePlus.getDefault16bitRange  a static nothing here can set

`plot` is gone: it named `ij.gui.HistogramWindow` and
[#569](https://github.com/aseeber/PyFiji/issues/569) built it.

~~**`modal` is still above everything else on a stack of more than one slice**~~ --
**paid by [#620](https://github.com/aseeber/PyFiji/issues/620)**, and the paragraph it
replaces is worth keeping as a shape. It said `setupDialog:170` asks *Include all N
images?* through a modal box PyFiji had no path to, so a **hand** click on either of ADR
0014's specimens stopped there, one statement before the histogram; a click arriving with a
macro options string takes `:164` instead and never sees the box, which is the arm
`command-effects.tsv:356` drove and the arm `classify_row` grades.

Both halves were true and the first one has stopped being. `ij.gui.YesNoCancelDialog` is
built, so this method's `:170-181` is transcribed whole -- the box, the three answers and
the two `Recorder.recordOption` calls -- and a hand click on a stack now gets ij1's own
question. **What that exposes is how little of this copy was ever ij1's shared helper**:
`IJ.setupDialog` has nine statements this one has not (the `hotkey` escape, the composite
arm, `hideProcessStackDialog`, the Undo note, the virtual-stack refusal), and the only
thing the two had in common was the widget. The old sentence pointed at `ij1/ij.py` to
avoid *"the same gap counted twice"*, which was right about the gap and is what made the
drift invisible: two doors onto one absence look like one door until the absence is paid.

`alt` is the smallest of the five and the only one that is a *write*: `:35` is
`IJ.setKeyUp(KeyEvent.VK_ALT)`, which sets `altDown=false` and calls `updateStatus()`
(`IJ.java:1132-1136`), so the row clears the modifier that chose its own branch before the
branch runs. `ij1/ij.py`'s `alt_key_down` is a constant `False` (`:1264-1277`), so PyFiji
takes the `else` arm of `:34` on every non-32-bit image and the write has nothing to undo.

`range16` is `ImagePlus.getDefault16bitRange()` (`ImagePlus.java:3200-3202`), a read of the
private static at `:98`. `grep -rn "setDefault16bitRange" ij/ --include=*.java` answers nine
lines and **exactly one of them is a call**: `ContrastAdjuster.set16bitRange:1013`, reached
from `Edit ▸ Options ▸ Appearance...`'s *16-bit range:* choice and from the contrast window.
Four of the other eight are `Recorder` strings naming the method for a macro to call, one is
a javadoc `@see`, and two are `Startup.java`'s canned statements. `ij1/prefs.py:2053`'s
`DEFAULT_16BIT_RANGE` carries that reading already — *"reachable only through
setDefault16bitRange (:3193) … which touches no Prefs at all"* — and defaults to `0`.
`default_16bit_range()` below is the read, and it answers `0` for the same reason
`alt_key_down` answers `False`.
"""
from __future__ import annotations

import math

from pyfiji.ij1 import histogram_plot
from pyfiji.ij1 import histogram_window
from pyfiji.ij1 import image_statistics
from pyfiji.ij1 import macro
from pyfiji.ij1 import plugin_filter
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import IJ, d2s
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.image_processor import get_n_channels
from pyfiji.ij1.shortfall import NotTranscribed

#: `Histogram.java:17-21` — five statics and an image id, remembered between clicks and
#: written to no preference file, so a JVM restart puts all six back. `staticXMin` and
#: `staticXMax` share `:18`.
_static_use_image_min_and_max = True                              # :17
_static_x_min = 0.0                                               # :18
_static_x_max = 0.0                                               # :18
_static_y_max = "Auto"                                            # :19
_static_stack_histogram = False                                   # :20
_image_id = 0                                                     # :21

#: `Histogram.java:22-26` — the per-click fields, as the defaults a fresh instance carries.
#: `nBins` is 256 and is the value the `else` arm of `run` never changes, which is what makes
#: `:69`'s `nBins!=256` disjunct dead on that arm.
_DEFAULT_N_BINS = 256                                             # :22


def reset() -> None:
    """Put the six statics and `HistogramWindow.nBins` back where class load leaves them.

    Not ij1's — `plot_window.reset`'s contract: a class loaded once has no reset and tests
    need one. `tools/histogram_survey.py` calls it before every case for the same reason the
    oracle's `resetStatics` does, which is that `:143` writes through.
    """
    global _static_use_image_min_and_max, _static_x_min, _static_x_max
    global _static_y_max, _static_stack_histogram, _image_id
    _static_use_image_min_and_max = True
    _static_x_min = 0.0
    _static_x_max = 0.0
    _static_y_max = "Auto"
    _static_stack_histogram = False
    _image_id = 0
    histogram_window.reset()


def window_n_bins() -> int:
    """`HistogramWindow.nBins`, read — and it is now a read of
    `ij1/histogram_window.n_bins`, which is where `HistogramWindow.java:44` declares it.

    The field lived here from [#369](https://github.com/aseeber/PyFiji/issues/369) until
    [#569](https://github.com/aseeber/PyFiji/issues/569) built the class; the module
    docstring's section on it is kept, struck, because the argument it makes is exactly
    the one the move answers."""
    return histogram_window.n_bins


def default_16bit_range() -> int:
    """`ImagePlus.getDefault16bitRange()` (`ImagePlus.java:3200-3202`) — always `0` here.

    The backing `private static int default16bitDisplayRange` (`:98`) has one call site in
    the tree that writes it — `ContrastAdjuster.set16bitRange:1013`, behind
    `Edit ▸ Options ▸ Appearance...` — and `ij1/prefs.py:2053` already records the key and
    its default. So the read is a constant and the arm it guards at `run:51` is unreachable
    — stated here rather than left for a reader to infer from a missing branch, which is
    `ij1/ij.py`'s `alt_key_down` arrangement one class over.
    """
    return 0


def parse_double(s, default_value=float("nan")) -> float:
    """`ij.util.Tools.parseDouble(String, double)` (`Tools.java:87-94`) — the default, not NaN.

    `ij.util.Tools` has no module in this package; `ij1/distribution.py:281` carries the
    reason and this is the two-argument overload of the same three lines. `run:68` calls it
    as `Tools.parseDouble(yMax, 0.0)`, so an unparseable *Y_max* field is zero and `:69`'s
    `iyMax>0` is false — the field is a silent no-op rather than an error.
    """
    try:
        return float(s)
    except (TypeError, ValueError):
        return default_value


def is_rgb(imp) -> bool:
    """`ImagePlus.isRGB()` (`ImagePlus.java:3535-3537`) — **and it is not a type test.**

        return ip!=null && ip.getNChannels()==3;

    It reads the cached *current processor*, not `imageType`, and `getNChannels` is the
    two-line pair `ImageProcessor.java:2510` (`1`) and `ColorProcessor.java:1419` (`3`) —
    `image_processor.get_n_channels` already carries both. So the two readings agree on
    every image that has a processor, and the `ip!=null` conjunct is the whole of the
    difference: `ImagePlus`' no-argument constructor (`:141-143`) leaves `ip` null and
    `setProcessor2` is the only writer, so an `ImagePlus` that has never been given one
    answers `false` here whatever `getType()` says.

    Transcribed through the processor rather than through `imp.image_type` because the
    shorter form was what the first draft of this module wrote, and
    `tools/range_citations.py` refused it: the citation said `:1096-1098` and the method is
    at `:3535`, which is the tool's own finding sentence — *either the citation is wrong or
    the sentence beside it is* — arriving with both of them wrong at once.
    """
    ip = imp.processor()                                              # :3536
    return ip is not None and get_n_channels(ip) == 3                 # :3536


def custom_histogram(bit_depth: int, rgb: bool, n_bins: int,
                     x_min: float, x_max: float, iy_max: int) -> bool:
    """`run:69` — the predicate that sends an 8-bit or RGB image through `StackStatistics`.

        boolean customHistogram = (bitDepth==8||imp.isRGB())
            && (!(xMin==0.0&&xMax==0.0)||nBins!=256||iyMax>0);

    **The first disjunct cannot fire on the arm that reaches it through `:64-67`**, because
    those four lines set `xMin` and `xMax` to exactly `0.0` whenever `useImageMinAndMax` is
    true and `:69` then asks whether they are both zero. So it is live only on the two arms
    of `:51-58` that write a range — 16-bit with a default display range, and an 8-bit or RGB
    *stack* histogram, which writes `0.0` and `256.0`.

    **The second is dead on the `else` arm of `:34` and live on the other.** `nBins` is the
    instance default `256` (`:22`) and only `showDialog:135` ever changes it, so an image
    that took the no-dialog path can only reach this predicate with `nBins==256`.
    """
    return (bit_depth == 8 or rgb) and (
        not (x_min == 0.0 and x_max == 0.0) or n_bins != 256 or iy_max > 0)


def no_dialog(stack_size: int, label1) -> bool:
    """`run:40-46` — whether the stack question is asked at all, and a *string* decides it.

        boolean noDialog = stackSize==1;
        if (stackSize==3) {
            String label1 = stack.getSliceLabel(1);
            if ("Hue".equals(label1)) noDialog = true;
        }

    The three-slice arm is ij1's HSB stack, which `ImageConverter.convertToHSB` labels
    `Hue`/`Saturation`/`Brightness` — so this row special-cases a colour space by reading the
    *first slice's label* and comparing it against a literal. `"Hue".equals(label1)` is
    null-safe and case-sensitive in that order: a null label is false, and a stack labelled
    `hue` is asked the question a stack labelled `Hue` is not.

    A three-slice stack anybody made by hand and happened to label `Hue` gets the same
    exemption, which is the whole of the test — nothing else about the image is consulted.
    """
    if stack_size == 1:                                           # :40
        return True
    if stack_size == 3:                                           # :41
        return label1 == "Hue"                                    # :44-45
    return False


def text_value_changed(min_text: str, max_text: str,
                       default_min: str, default_max: str) -> bool:
    """`Histogram.textValueChanged`, `:153-158` — whether *Use pixel value range* stays on.

        boolean rangeChanged = !defaultMin.equals(minField.getText())
            || !defaultMax.equals(maxField.getText());
        if (rangeChanged) checkbox.setState(false);

    Returns the state the checkbox would be left in. **It only ever clears** — there is no
    arm that sets it — so typing a value into *X_min* and then typing the original back
    leaves *Use pixel value range* off, which is `ij1/distribution.py`'s finding on the same
    shape one row over and is why `:103-104` captures the two default strings before the
    fields exist rather than reading them back later.

    A function and not a method, because no PyFiji dialog can call it:
    `generic_dialog.notify_listeners` is transcribed and nothing in `ui/` calls it, the gap
    `ij1/specify_roi.py:46` and `ij1/resizer.py:88` already carry. Graded here so the rule is
    written down somewhere a test can reach.
    """
    range_changed = default_min != min_text or default_max != max_text   # :154-155
    return not range_changed                                      # :156-157


class Histogram:
    """Histogram, Histogram.java:15-185 — a `PlugIn` and a `TextListener`.

    ij1's class comment is one line — *"This plugin implements the Analyze/Histogram
    command."* — and the class is as plain as that says: no arithmetic of its own, four
    methods, and every number it produces comes out of `ImageStatistics`.
    """

    def __init__(self):
        #: `Histogram.java:22-29` — the per-click fields.
        self.n_bins = _DEFAULT_N_BINS                             # :22
        self.use_image_min_and_max = True                         # :23
        self.x_min = 0.0                                          # :24
        self.x_max = 0.0                                          # :24
        self.y_max = "Auto"                                       # :25
        self.stack_histogram = False                              # :26
        self.default_min = None                                   # :29
        self.default_max = None                                   # :29
        #: What `run` had computed when it reached `:70`. Not ij1's; see
        #: `scale_dialog.ScaleDialog.pending` for the arrangement and its reason.
        self.pending = None

    def run(self, arg):
        """Histogram.run(String), Histogram.java:31-81 — **stops at `:70`.**

        **`:34` is a three-way door and not one of the three reads a pixel value.**

            if (bitDepth==32 || IJ.altKeyDown() || (IJ.isMacro()&&Macro.getOptions()!=null))

        The first is the image's type, the second is a modifier key and the third is a
        thread's options string. `IJ.isMacro()` is `macroRunning || Interpreter.getInstance()
        !=null` (`IJ.java:440-442`), which is **not** the bare `IJ.macroRunning()` field at
        `:434-436` that `ij1/composite_converter.py` found `CompositeConverter` asking — the
        two differ exactly when a macro interpreter is running without `IJ.run`.

        `:35` is `IJ.setKeyUp(KeyEvent.VK_ALT)`, and it is inside the `if`: the row clears
        the modifier that chose this branch, for every later row on the same key press. Not
        transcribed — see the module docstring's `alt` entry.
        """
        imp = IJ.get_image()                                      # :32
        if imp is None:
            return
        bit_depth = imp.bit_depth()                               # :33
        if bit_depth == 32 or IJ.alt_key_down() or (               # :34
                IJ.is_macro() and macro.get_options() is not None):
            # `:35` — IJ.setKeyUp(VK_ALT). Named in the docstring, not transcribed.
            if not self.show_dialog(imp):                         # :36
                return                                            # :37
        else:
            stack_size = imp.stack_size()                         # :39
            label1 = None
            if stack_size == 3:                                   # :41
                label1 = imp.slice_label(1)                       # :43
            if no_dialog(stack_size, label1):                     # :40-46
                flags = 0                                         # :47
            else:
                flags = self.setup_dialog(imp, 0)                 # :47
            if flags == plugin_filter.DONE:                       # :48
                return                                            # :48
            self.stack_histogram = flags == plugin_filter.DOES_STACKS          # :49
            cal = imp.calibration                                 # :50
            if bit_depth == 16 and default_16bit_range() != 0:    # :51
                self.x_min = 0.0                                  # :52
                self.x_max = math.pow(2, default_16bit_range()) - 1             # :53
                self.use_image_min_and_max = False                # :54
            elif self.stack_histogram and (                       # :55
                    (bit_depth == 8 and not cal.calibrated()) or is_rgb(imp)):
                self.x_min = 0.0                                  # :56
                self.x_max = 256.0                                # :57
                self.use_image_min_and_max = False                # :58
            else:
                self.use_image_min_and_max = True                 # :60
            self.y_max = "Auto"                                   # :61
        if self.use_image_min_and_max:                            # :64
            self.x_min = 0.0                                      # :65
            self.x_max = 0.0                                      # :66
        iy_max = int(parse_double(self.y_max, 0.0))               # :68
        custom = custom_histogram(bit_depth, is_rgb(imp), self.n_bins,
                                  self.x_min, self.x_max, iy_max)  # :69
        self.pending = (self.n_bins, self.use_image_min_and_max, self.x_min,
                        self.x_max, self.y_max, self.stack_histogram, iy_max, custom)
        plot = histogram_plot.HistogramPlot()                     # :70
        if self.stack_histogram or custom:                        # :71
            imp2 = imp                                            # :72
            if custom and not self.stack_histogram and imp.stack_size() > 1:    # :73
                # `new ImagePlus("Temp", imp.getProcessor())` — **the current slice, with
                # no selection**. `ImagePlus.setProcessor` resets the roi of an image whose
                # own `roi` is null (`:758-761`), so a histogram taken this way measures the
                # whole plane however small the selection was, and `StackStatistics` below
                # is handed a one-slice stack. Both specimens of
                # `command-effects.tsv:356` carry `roi=32,32,16,16` and the 8-bit one takes
                # this branch, so the committed digest is a histogram of all 4,096 pixels.
                imp2 = ImagePlus("Temp", imp.processor().pixels[None, :, :],
                                 imp.image_type, calibration=imp.calibration)   # :74
            stats = image_statistics.stack_statistics(imp2, self.n_bins,        # :75
                                                      self.x_min, self.x_max)
            stats.hist_y_max = iy_max                             # :76
            plot.draw_stats(imp, stats)                           # :77
        else:
            # `:79` passes `iyMax` and `draw(ImagePlus,int,double,double,int)` never reads
            # it — see `histogram_plot`'s module docstring. The argument is spelled here
            # because the call site is ij1's and the drop is the callee's.
            plot.draw(imp, self.n_bins, self.x_min, self.x_max, iy_max)         # :79
        plot.show()                                               # :80
        return plot

    def show_dialog(self, imp) -> bool:
        """Histogram.showDialog, Histogram.java:83-151 — the seed, the widgets, the write-back.

        **`:94` is two tests and the second is a three-way equality.**

            if (imp.getID()!=imageID || (min==xMin&&min==xMax))
                useImageMinAndMax = true;

        `min==xMin && min==xMax` is true whenever the remembered pair is degenerate *and*
        happens to equal this image's own minimum — which on a fresh class is `0.0==0.0` on
        any image whose darkest pixel is zero, so the first click on almost every 8-bit image
        arrives with *Use pixel value range* forced on however the user last left it.

        **The calibration is applied to the seed and not to the data** (`:100-101`): `xMin`
        and `xMax` are pushed through `cal.getCValue` before they are shown, so the two
        fields speak calibrated values while `:137-138` reads them straight back as the
        histogram's raw range. That asymmetry is ij1's and is not corrected here.

        `:113-114`'s `fwidth` is the column width of the two numeric fields, and `:116-117`'s
        `digits` is `0` when both ends are integral and `-2` — *use scientific notation if
        needed*, ij1's own comment — when either is not.
        """
        global _static_use_image_min_and_max, _static_x_min, _static_x_max
        global _static_y_max, _static_stack_histogram, _image_id
        if not IJ.is_macro():                                     # :84
            self.n_bins = histogram_window.n_bins                 # :85
            self.use_image_min_and_max = _static_use_image_min_and_max          # :86
            self.x_min = _static_x_min                            # :87
            self.x_max = _static_x_max                            # :87
            self.y_max = _static_y_max                            # :88
            self.stack_histogram = _static_stack_histogram        # :89
        # `:91-93` is `ip.getMin()`/`ip.getMax()` on the *current* processor, which is
        # `ImagePlus.display_range` here — the same per-plane fallback, and the same 0..255
        # for 8-bit and RGB whatever the pixels are (`image_plus.py:2240-2245`).
        minimum, maximum = imp.display_range()                    # :92-93
        if imp.id != _image_id or (                               # :94
                minimum == self.x_min and minimum == self.x_max):
            self.use_image_min_and_max = True                     # :95
        if imp.id != _image_id or self.use_image_min_and_max:     # :96
            self.x_min = minimum                                  # :97
            self.x_max = maximum                                  # :98
            cal = imp.calibration                                 # :99
            self.x_min = cal.get_c_value(self.x_min)              # :100
            self.x_max = cal.get_c_value(self.x_max)              # :101
        self.default_min = d2s(self.x_min, 2)                  # :103
        self.default_max = d2s(self.x_max, 2)                  # :104
        _image_id = imp.id                                        # :105
        stack_size = imp.stack_size()                             # :106
        gd = GenericDialog("Histogram")                           # :107
        gd.add_numeric_field("Bins:", self.n_bins, 0)             # :108
        gd.add_checkbox("Use pixel value range", self.use_image_min_and_max)    # :109
        gd.set_insets(5, 40, 10)                                  # :110
        gd.add_message("or use:")                                 # :111
        fwidth = 8                                                # :112
        nwidth = max(len(d2s(self.x_min, 2)), len(d2s(self.x_max, 2)))    # :113
        if nwidth > fwidth:                                       # :114
            fwidth = nwidth                                       # :114
        digits = -2                                               # :115
        if self.x_min == int(self.x_min) and self.x_max == int(self.x_max):     # :116
            digits = 0                                            # :117
        gd.add_numeric_field("X_min:", self.x_min, digits, fwidth, None)        # :118
        gd.add_numeric_field("X_max:", self.x_max, digits, fwidth, None)        # :119
        gd.set_insets(15, 0, 10)                                  # :120
        gd.add_string_field("Y_max:", self.y_max, fwidth)         # :121
        if stack_size > 1:                                        # :122
            gd.add_checkbox("Stack histogram", self.stack_histogram)            # :123
        # `:124-130` — the two `addTextListener` registrations. The fields are taken out of
        # the dialog exactly as ij1 takes them; the subscription is what PyFiji cannot
        # deliver to, which `ij1/distribution.py:63-75` accounts for on the same shape.
        numbers = gd.get_numeric_fields()                         # :124
        if numbers:                                               # :125
            self._min_field = numbers[1]                          # :126
            self._max_field = numbers[2]                          # :128
        self._checkbox = gd.get_checkboxes()[0]                   # :131
        gd.show_dialog()                                          # :132
        if gd.was_canceled:                                       # :133
            return False                                          # :134
        self.n_bins = int(gd.get_next_number())                   # :135
        self.use_image_min_and_max = gd.get_next_boolean()        # :136
        self.x_min = gd.get_next_number()                         # :137
        self.x_max = gd.get_next_number()                         # :138
        self.y_max = gd.get_next_string()                         # :139
        self.stack_histogram = gd.get_next_boolean() if stack_size > 1 else False   # :140
        if not IJ.is_macro():                                     # :141
            if 2 <= self.n_bins <= 1000:                          # :142
                histogram_window.n_bins = self.n_bins             # :143
            _static_use_image_min_and_max = self.use_image_min_and_max          # :144
            _static_x_min = self.x_min                            # :145
            _static_x_max = self.x_max                            # :145
            _static_y_max = self.y_max                            # :146
            _static_stack_histogram = self.stack_histogram        # :147
        IJ.register(Histogram)                                    # :149
        return True                                               # :150

    def setup_dialog(self, imp, flags: int) -> int:
        """Histogram.setupDialog, Histogram.java:160-183 — a private copy of `IJ.setupDialog`.

        The module docstring lists the four ways the copy has drifted from the original. The
        macro arm is transcribed whole:

            if (macroOptions.indexOf("stack ")>=0) return flags+PlugInFilter.DOES_STACKS;
            else return flags;

        **The search term carries a trailing space** (`:165`), so `stack` on its own does not
        match and neither does `stack=1`, while `restack ` does. That is the same substring
        test `IJ.setupDialog:1265` makes, and it is the one place the copy did not drift.

        **`:170`'s box is built as of [#620](https://github.com/aseeber/PyFiji/issues/620)**
        and so are `:175-180`'s two `Recorder.recordOption` calls, which are the only writes
        in this method and are what makes the answer reproducible from a recorded macro
        afterwards. Both are behind `IJ.recording()`, which is false with no recorder
        window, so the `record` entry in the module docstring is about a *call site* that
        exists and cannot fire rather than about a method that does not.

        **The title is `"Histogram"` and not `"Process Stack?"`**, and the question is
        *Include all N images?* rather than *Process all N images?* -- the copy's two
        visible differences from `IJ.setupDialog`, and the reason this method exists at all.
        Neither message begins with `Save`, so both boxes take `YesNoCancelDialog.java:38`'s
        `else` and show Yes / No / Cancel.
        """
        from pyfiji.ij1 import recorder, yes_no_cancel_dialog
        from pyfiji.ij1.ij import IJ as _IJ

        stack_size = imp.stack_size()                             # :161
        if stack_size > 1:                                        # :162
            macro_options = macro.get_options()                   # :163
            if macro_options is not None:                         # :164
                if macro_options.find("stack ") >= 0:             # :165
                    return flags + plugin_filter.DOES_STACKS      # :166
                return flags                                      # :168
            # `:170-171` passes `IJ.getInstance()`; PyFiji has no `ij.ImageJ`, so the parent
            # is null exactly as it is in a headless ij1.
            d = yes_no_cancel_dialog.YesNoCancelDialog(           # :170-171
                None, STACK_QUESTION_TITLE, f"Include all {stack_size} images?")
            if d.cancel_pressed:                                  # :172
                return plugin_filter.DONE                         # :173
            if d.yes_pressed:                                     # :174
                if _IJ.recording():                               # :175
                    recorder.record_option("stack")               # :176
                return flags + plugin_filter.DOES_STACKS          # :177
            if _IJ.recording():                                   # :179
                recorder.record_option("slice")                   # :180
        return flags                                              # :182


# ---------------------------------------------------------------------------
# Refusals
# ---------------------------------------------------------------------------

#: Four sites, one row, and **no `MENU_GAPS`**: the row runs, so none of these may name a
#: mechanism. The readings about the field, the heading and the drifted copy are in this
#: module's docstring, never inside a refusal.
#: `Histogram.java:171` -- the box's title, and it is **not** `IJ.setupDialog`'s. A
#: constant because `tests/test_histogram.py` grades it against ij1's own literal and
#: because the pair of titles is the cheapest evidence that this method is a copy rather
#: than a call.
STACK_QUESTION_TITLE = "Histogram"

NOT_TRANSCRIBED: dict[str, str] = {
    # ~~`"modal"`~~ -- `ij.gui.YesNoCancelDialog` built and `:170-181` transcribed whole by
    # [#620](https://github.com/aseeber/PyFiji/issues/620). The entry had been here since
    # the row landed and was one of the two doors onto one absence; see the module
    # docstring for what paying it showed about the other.
    "record": (
        "ij.plugin.frame.Recorder (Histogram.java:175-180), the two recordOption calls that "
        "write stack or slice into the macro a user is recording. ij1/recorder.py:199 "
        "refuses for the class, and these are its only two call sites on this row"),
    "alt": (
        "IJ.setKeyUp (Histogram.java:35), which sets altDown=false and calls updateStatus "
        "at IJ.java:1132-1136. The row clears the modifier key that chose its own branch, "
        "one statement after reading it, and ij1/ij.py:1264-1277 answers altKeyDown with a "
        "constant so there is nothing here to clear"),
    "range16": (
        "ImagePlus.getDefault16bitRange (Histogram.java:51), whose backing static "
        "ImagePlus.java:98 has one writing call site in the tree -- "
        "ContrastAdjuster.set16bitRange:1013, behind Edit > Options > Appearance... -- and "
        "whose key ij1/prefs.py:2053 already carries at its default. "
        "default_16bit_range() answers 0, so :52-54's arm never fires"),
}


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one row, and it **runs** as of
#: [#569](https://github.com/aseeber/PyFiji/issues/569).
#:
#: ~~*"No `MENU_ROWS` and no `MENU_COMMAND`: `_register_module` reads that as a module
#: which registers a refusal and no command"*~~ — it registers a command now, and
#: `MENU_GAPS` is gone. The struck sentence is kept because it is the shape every module in
#: this port takes on the way here.
#:
#: **Not an `IJ_Props.txt` row.** `Menus.java:220-224` is a hard-coded `addPlugInItem` with
#: the platform fork the module docstring opens on, so the argument is the empty string by
#: the call and not by a parse.
#:
#: **No `BUILT_LABELS`** — `executer.is_built`'s `built is None` fallthrough, for a module
#: that registers one label.
MENU_ROWS = {
    "Histogram": "",                                  # Menus.java:221 / :224
}

MENU_COMMAND = Histogram
