"""TRANSCRIPTION — ij/plugin/frame/ContrastAdjuster.java, `Image > Adjust`'s three windows.

1,362 lines, **three menu rows, and one window**. `Brightness/Contrast...`,
`Window/Level...` and `Color Balance...` are one class at three arguments (`""`, `"wl"`,
`"balance"`), and `run` reads the argument only to decide which widgets the window it is
already standing in gets. [#451](https://github.com/aseeber/PyFiji/issues/451) files all
three under **a non-image top-level window**, naming `ij.plugin.frame.PlugInDialog`, and
adds no vocabulary.

THE REFUSAL IS ABOVE `run`, WHICH NO OTHER ROW IN THIS PORT HAS BEEN
===================================================================
`ij1/channels.py` and `ij1/color_picker.py` are the two `PlugInDialog` rows already here
and both say *the refusal is at statement one* because for them `PlugInDialog` leaves
`run(String)` empty (`PlugInDialog.java:29-30`) and the **constructor is the command**.
This class overrides `run` (`:67`), so the two are different methods — and the window is
still first:

    public ContrastAdjuster() {          // :63-65
        super("B&C");                    // :64  -> PlugInDialog(String) -> java.awt.Dialog
    }

`IJ.runPlugIn` builds the object and *then* calls `run`, so by the time `:68`'s
`arg.equals("wl")` is evaluated the `java.awt.Dialog` exists and `ContrastPlot plot = new
ContrastPlot()` — a field initialiser at `:27` — has built its `Canvas` too. `run`'s whole
prologue is two assignments and at most one `setTitle` (`:68-75`). So the argument does not
select a cheaper arm; it selects the **title** of a window that is already there, which is
why one refusal answers three rows and why the three sentences below differ only in what
`:100-246` hangs inside it.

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

The threshold term is two different statements on the two specimens and the same effect:
`ByteProcessor.setMinAndMax:472` ends `minThreshold = NO_THRESHOLD;` and
`ShortProcessor.setMinAndMax:276` calls `resetThreshold()`. Both are reached through
`ImagePlus.setDisplayRange` (`ImagePlus.java:3124-3127`) from `:416`.

**Three of the four are the window and the fourth is below `show()`.** `:251`'s `setup()` is
the statement after `show()`, so a port that produced `undo=0` and `img.thr=none` without a
window would be reproducing the cell by doing the two things the window does *to the image*
while doing none of the three things the reader sees. That is the false green #318 named
from the other direction, and it is the argument for refusing above all four rather than
transcribing the reachable two.

**`Color Balance...`'s specimen-dependence is a coin and this project has already ruled it
one.** `run_order_tiers.KNOWN["Color Balance..."]` carries `stands: False` and the reason:
*"the only field the launches disagree on is `dlg`, and whether a 120 ms sweep catches a
dialog is a coin"*. `command-effects.b.tsv:157` is the cell with `dlg=-`; `a.tsv:157` has
`dlg=ContrastAdjuster[Color]`, and `tools/recorded_defaults.py:250-256` records the same
race running the other way on `Brightness/Contrast...`. So the one tier that would owe a
purpose-built reference owes it for a term the dismisser's poll sampled, and the term is
`dlg` — the window. #451 takes no reference: there is nothing above the window to measure.

THE THREE ROWS ARE ALSO ONE *INSTANCE*, AND CLICKING TWO OF THEM CLOSES A WINDOW
================================================================================
`:29`'s `private static ContrastAdjuster instance` and `:77-86`. A second click compares
titles: same title takes `:83-84` (`toFront`, and nothing moves), a **different** title
takes `:78-81`, which saves the location and `close()`s the live window before building the
new one. The three rows ask for three different titles, so `docs/wayfinder/the-sixth-door.tsv:14-16`
records all three as `reaches=no` on the `toFront` door — the second of these rows a user
clicks takes the *closing* arm. One window, three labels, and no two of them on screen at
once.

WHAT IS NOT TRANSCRIBED
=======================
Everything except `auto_range` below, and it is all inside or below the window.

`:100-246`, the build, in ij1's order: the `ContrastPlot` canvas, constructed at `:27` and
added at `:107-108`; the min/max `Label` pair (`:112-128`), four `java.awt.Scrollbar`s
(`:131-192`), the channel `Choice` (`:195-203`), the four `TrimmedButton`s (`:215-236`),
`pack()`, the remembered location off `LOC_KEY` (`:239-245`) and `show()` (`:246`).

`:248-250` and `:1089-1097`, the worker: the class is `Runnable` and its own listener, and
every widget's handler sets a flag and calls `notify()` (`:296-321`, `:1188-1204`) for a
thread whose whole body is `wait(); doUpdate();`. `doUpdate` (`:1099-1157`) is an
eight-action switch — `RESET`, `AUTO`, `SET`, `APPLY`, `MIN`, `MAX`, `BRIGHTNESS`,
`CONTRAST` — and `AUTO` is the one arm this module has (`:1141` -> `autoAdjust`, `:815`).

The other seven arms and their arithmetic: `reset` (`:588`), `setMinAndMax(ImagePlus,
ImageProcessor)` (`:866-943`, a `GenericDialog` with two numeric fields, the
`sixteenBitRanges` `Choice` and one or two checkboxes), `apply` (`:639-736`, which asks
before it changes pixels and asks again for a stack), `applyRGB`/`applyRGBStack`
(`:737-805`), the four slider arms and the `resetRGB` between them (`:520-587`),
`setWindowLevel` (`:1021-1067`), `propagate` (`:944-1016`) and `plotHistogram` (`:607-638`).
`macro-fork.tsv:155-157` puts the two forks of `the-macro-fork.md` at
`setMinAndMax:884` and `apply:689`, both behind a button, so the arm the reference did not
take is behind the same window as the arm it did.

`setup`/`setupNewImage` (`:284-409`) is the only part that runs with no click on a widget,
and it is `:251` — one statement below `show()`.

`recordSetMinAndMax` (`:1068-1088`) and `getSixteenBitRanges` (`:1017-1019`) are the two
`public static` doors other classes use; neither is reached from a menu row, and
`ij1/prefs.py`'s `DEFAULT_16BIT_RANGE` already carries the session value `set16bitRange`
writes (`ij1/image_plus.py:2223-2226`).
"""
from __future__ import annotations

import numpy as np

from pyfiji.ij1.shortfall import NotTranscribed

AUTO_THRESHOLD = 5000     # ContrastAdjuster.java:22

#: `:19`, `public static final String LOC_KEY = "b&c.loc"` — the one preference key this
#: class writes, and it is written by `close()` (`:1164`) rather than by any of the three
#: rows. Declared for `memory_monitor.SIZE`'s reason: a reader finding it absent would have
#: to guess whether that was a reading or an oversight. `prefs_audit` has no `b&c.loc` row
#: because nothing here can open the window that would save one.
LOC_KEY = "b&c.loc"

#: `:64`, `:71` and `:73` — the three titles one object wears, keyed by the argument the
#: command table sends. **The title is not the label**, which is `color_picker.py`'s note
#: one class along: the row says `Brightness/Contrast...` and the window says `B&C`, and
#: `command-effects.tsv:155-157`'s `dlg=` term reads the title.
WINDOW_TITLES = {"": "B&C", "wl": "W&L", "balance": "Color"}

#: `:32`, `int sliderRange = 256` — the initial span of every `Scrollbar`, rewritten per
#: image by `setupNewImage`'s ladder (`:370-385`) to a value in 256..1707. Declared because
#: the refusals below count the scrollbars and a reader should be able to see what they are
#: made of rather than take the count on trust.
SLIDER_RANGE = 256

#: `:23-25` — the `Choice` that only `arg="balance"` adds, and the `channels` bitmask each
#: item selects. `altChannelLabels` is what `addBalanceChoices` (`:254-263`) offers instead
#: when the current image is a composite, so the same seven slots read two ways.
CHANNEL_LABELS = ("Red", "Green", "Blue", "Cyan", "Magenta", "Yellow", "All")
ALT_CHANNEL_LABELS = ("Channel 1", "Channel 2", "Channel 3", "Channel 4",
                      "Channel 5", "Channel 6", "All")
CHANNEL_CONSTANTS = (4, 2, 1, 3, 5, 6, 7)

#: `:20-21`, `public static final String[] sixteenBitRanges` — the `Choice` inside the
#: *Set* dialog (`:876`), not inside the window. Public and static because
#: `ij.plugin.Options` reads it for `Edit > Options > Appearance`, which is the row that
#: owns the preference; this class only offers it a second door.
SIXTEEN_BIT_RANGES = ("Automatic", "8-bit (0-255)", "10-bit (0-1023)", "12-bit (0-4095)",
                      "14-bit (0-16383)", "15-bit (0-32767)", "16-bit (0-65535)")

#: `:217-232` — the four buttons, in the order `GridLayout(0,2,0,0)` lays them out. `Auto`
#: is the only one whose arithmetic is in this file (`auto_range` below); the other three
#: reach `reset`, the *Set* `GenericDialog` and `apply`.
BUTTONS = ("Auto", "Reset", "Set", "Apply")


def auto_range(img16, auto_threshold=AUTO_THRESHOLD):
    """ContrastAdjuster.autoAdjust, ContrastAdjuster.java:839-878.

    A 256-bin histogram walked in from both ends, skipping bins that are too
    tall as well as those that are too short:

        int limit = stats.pixelCount/10;
        int threshold = stats.pixelCount/autoThreshold;
        ...
        count = histogram[i];
        if (count>limit) count = 0;      // ignore spikes (saturated background)
        found = count>threshold;         // ignore noise

    Then, ContrastAdjuster.java:871-875:

        min = stats.histMin+hmin*stats.binSize;
        max = stats.histMin+hmax*stats.binSize;

    Note that `max` uses hmax's *left* edge, not its right — both ends take the
    bin's lower bound. Getting that wrong widens the range by one bin, which is
    a visible brightness shift on a low-contrast image. (The bake-off prototype
    used the right edge; this is the corrected version.)

    **THIS FUNCTION HAS NO CALLER IN `src/pyfiji`, AND THE SENTENCE THAT SAID WHY IT WAS
    HERE EARLY NAMED A ROLE NOTHING GIVES IT.** The module header read *"it earns its place
    early because without it a 16-bit image opens near-black"* until
    [#451](https://github.com/aseeber/PyFiji/issues/451). Opening an image does not come
    through here: `ImagePlus.resetDisplayRange`'s third branch is `resetMinAndMax`, the
    plane's true min and max, and `ij1/image_plus.py:2228-2232` and
    [ADR 0007](../../../docs/adr/0007-image-data-model.md):75 both say so in as many words —
    *"two different numbers, and conflating them changes what a 16->8-bit conversion
    exports"*. So the port is doing the thing the old sentence called the failure mode, and
    `auto_range`'s one door is the `Auto` button inside a window `MENU_GAPS` below refuses.
    The reading is kept and the justification is corrected: this is the *Auto* arm of
    `doUpdate`'s switch (`:1141`), transcribed ahead of the window it lives in, and
    `tests/test_contrast_adjuster.py` derives the caller count so the claim cannot rot.

    NOT transcribed:
      - `autoThreshold /= 2` (ContrastAdjuster.java:848). ij1 halves the
        threshold on every successive press of Auto, so the button gets more
        aggressive each time you click it and resets only when the window is
        recreated. Exposed here as a parameter rather than hidden state.
      - ShortStatistics' exact binning. ij1 derives histMin/binSize from
        ImageStatistics; the approximation below bins over lo..hi+1 directly.
        Close, but not proven identical — flagged rather than assumed.
    """
    lo, hi = int(img16.min()), int(img16.max())
    if hi <= lo:
        return lo, lo + 1
    hist, edges = np.histogram(img16, bins=256, range=(lo, hi + 1))
    n = img16.size
    threshold, limit = n / auto_threshold, n / 10
    counts = np.where(hist > limit, 0, hist)
    above = np.nonzero(counts > threshold)[0]
    if above.size == 0:
        # ContrastAdjuster.java:869 — if the walk finds nothing (hmax<hmin),
        # ij1 leaves the range alone. Full min..max is the honest equivalent.
        return lo, hi
    dmin, dmax = int(edges[above[0]]), int(edges[above[-1]])
    if dmin == dmax:
        # ContrastAdjuster.java:874 — {min=stats.min; max=stats.max;}
        return lo, hi
    return dmin, dmax


#: The mechanism all three rows wait on, one sentence each. One sentence names one
#: mechanism, `memory_monitor.NOT_TRANSCRIBED_SENTENCE`'s rule — the worker thread, the
#: eight-action switch and the *Set* dialog are named in this module's docstring and not in
#: a refusal.
#:
#: **Three sentences and not one shared constant**, which is the choice worth recording: the
#: three rows stop at the same class at the same statement, so `rotator.MENU_GAPS`' idiom of
#: pointing every label at one object would have been defensible. What decides it is that
#: `:112`, `:177` and `:195` give the three arms three different windows — `W&L` has two
#: scrollbars where `B&C` has four, and `Color` trades the contrast one for a `Choice` — so
#: a shared sentence would have to describe the union and would then be false of each of the
#: three rows it answers. `writer.MENU_GAPS` shares one sentence across eleven rows because
#: those eleven really do stop at one `getPath`; these do not.
NOT_TRANSCRIBED = {
    "": ("a non-image top-level window for ij.plugin.frame.PlugInDialog, which this class "
         "extends (ContrastAdjuster.java:16) and whose constructor is its own first "
         "statement (:64, super(\"B&C\")) — so the window is standing before run(String) is "
         "entered and everything :100-246 hangs in it is below that: the ContrastPlot "
         "canvas built at :27, four java.awt.Scrollbars for minimum, maximum, brightness "
         "and contrast (:131-192), the Auto/Reset/Set/Apply buttons (:215-236), and the "
         "worker thread :248-250 starts for them"),
    "wl": ("a non-image top-level window for ij.plugin.frame.PlugInDialog, which this class "
           "extends (ContrastAdjuster.java:16) and whose constructor is its own first "
           "statement (:64, super(\"B&C\")) — this arm only renames it to W&L at :71 and "
           "drops the minimum/maximum half (:112, :131, :146), leaving the ContrastPlot "
           "canvas built at :27, two java.awt.Scrollbars relabelled Level: and Window: by "
           "the TrimmedLabels at :172 and :189, the Auto/Reset/Set/Apply buttons "
           "(:215-236), and the worker thread :248-250 starts for them"),
    "balance": ("a non-image top-level window for ij.plugin.frame.PlugInDialog, which this "
                "class extends (ContrastAdjuster.java:16) and whose constructor is its own "
                "first statement (:64, super(\"B&C\")) — this arm only renames it to Color "
                "at :73 and trades the contrast scrollbar (:177) for the seven-item channel "
                "Choice at :195-203, leaving the ContrastPlot canvas built at :27, three "
                "java.awt.Scrollbars, that Choice, the Auto/Reset/Set/Apply buttons "
                "(:215-236), and the worker thread :248-250 starts for them"),
}


def _refuse(arg):
    """One raiser, so the class door and the three row doors say the same sentences.

    `memory_monitor._refuse`'s contract; see `thread_lister._refuse`. Takes the argument
    because this class is three rows and the sentence is per arm — `compiler._refuse` is
    the precedent for a raiser keyed on `arg` rather than closing over one constant.
    """
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED[arg]} yet")


class ContrastAdjuster:
    """ContrastAdjuster, ContrastAdjuster.java:16-1220. A `PlugInDialog` at three arguments.

    A `run` method rather than an `__init__`, `channels.Channels.run`'s reason: the door
    `executer` opens, and a refusal inside an object's initialisation is one a caller cannot
    catch as a row's answer. Here that shape is also the *true* one — ij1 overrides
    `run(String)` on this class where `Channels` and `ColorPicker` leave `PlugInDialog`'s
    empty one — and it still refuses above `run`'s own first statement, because the object
    `Executer` built is already the window.
    """

    def run(self, arg):
        """`run(String)`, ContrastAdjuster.java:67-252, refused above `:68`.

            public ContrastAdjuster() {super("B&C");}                      // :63-65
            public void run(String arg) {
                windowLevel = arg.equals("wl");                            // :68
                balance = arg.equals("balance");                           // :69
                if (windowLevel) setTitle("W&L");                          // :70-71
                else if (balance) {setTitle("Color"); channels = 4;}       // :72-75

        `:68-75` are four statements on a `java.awt.Dialog` that exists, so there is no
        prefix of this method PyFiji can take: `setTitle` needs the window `super("B&C")`
        made. An argument the command table cannot send reaches `NOT_TRANSCRIBED[arg]` and
        comes back a `KeyError` rather than a refusal, which is the honest answer — ij1's
        own `:68-69` would treat it as `B&C`, and a refusal naming a window no row asks for
        would be this module inventing a row.
        """
        _refuse(arg)                                                       # :64, above :68


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The three labels this class answers and the argument each sends, read off
#: `command-inventory.tsv:293-295` (`props`, keys `adjust01`-`adjust03`) rather than off
#: `IJ_Props.txt`, because `adjust01` is spelled `"Brightness/Contrast...[C]"` and the `[C]`
#: is a props-file shortcut `Menus` parses out (`Menus.java:1523`) — so the command table's
#: key is the bracketless label, which is what `command-effects.tsv:155` joins on.
#: `channels.MENU_GAPS`' note on `Channels Tool...` is the same distinction one submenu
#: along. `MENU_GAPS` cannot record an argument, so the pairing lives here.
LABELS = {
    "Brightness/Contrast...": "",           # adjust01 · Ctrl+Shift+C
    "Window/Level...": "wl",                # adjust02
    "Color Balance...": "balance",          # adjust03
}

#: `label -> mechanism`, derived from `LABELS` so the two cannot disagree. Spelled as a
#: comprehension rather than three literals for `join_keys`' reason: a table whose keys are
#: another table's keys is one table, and writing it twice is how the second copy goes
#: stale.
MENU_GAPS = {label: NOT_TRANSCRIBED[arg] for label, arg in LABELS.items()}
