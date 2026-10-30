"""TRANSCRIPTION — ij/plugin/frame/ColorThresholder.java, `Image ▸ Adjust ▸ Color Threshold...`.

1572 lines, one row, and **the row runs** — because the click the reference measured never
reaches the window. For [#316](https://github.com/aseeber/PyFiji/issues/316); findings in
`docs/wayfinder/adjust-rows.md`.

    Image ▸ Adjust ▸ Color Threshold...    ij.plugin.frame.ColorThresholder
                                           IJ_Props.txt:125 adjust05

WHY THIS `PlugInFrame` IS NOT `MENU_GAPS` AND THE OTHER ONE IN THIS SUBMENU IS
==============================================================================
`ij1/line_width_adjuster.py` sits one row above this one, is also a `PlugInFrame`, and is
refused whole. The difference is four lines of ij1 and it is **measured**, not argued:

    LineWidthAdjuster.java:29-35    super("Line Width"); ... WindowManager.addWindow(this);
    ColorThresholder.java:89-99     super("Threshold Color"); ... IJ.error(...); return;

`command-effects.tsv:162` records `wins=Results|Line Width` — the frame went up. `:159`
records, on **both** specimens:

    outcome=THREW
    wins=Results|Log
    log=Color Thresholder: The Color Thresholder only works with RGB images. \\n
        Use Image>Type>RGB Color to convert to RGB. \\n
    threw=java.lang.RuntimeException: Macro canceled

No `Threshold Color` in `wins`, no preference, no pixel. The row's whole observable on the
team's specimens is a log line and an abort, and both are things PyFiji has: `IJ.error`
stores `lastErrorMessage`, logs, and calls `Macro.abort` because the title is non-null
(`IJ.java:843,852-853`). So this row is **built**, and what is refused is the arm the guard
turns away from.

**`super("Threshold Color")` runs first and leaves nothing behind.** `PlugInFrame(String)`
is `super(title)` on `java.awt.Frame`, `enableEvents`, two listener installs and a
`setIconImage` (`PlugInFrame.java:12-24`) — no `show()`, no `WindowManager.addWindow`. The
frame exists as an object and is invisible to every observable the reference records; the
two statements that would put it on screen are `WindowManager.addWindow(this)` at `:101`
and `setVisible(true)` at `:465`, and the guard returns before either. That is the whole
argument for building the row, and it is falsifiable: a cell recording `Threshold Color` in
`wins` for a non-RGB specimen would sink it.

`ij.plugin.StackReverser` is the standing precedent for the shape — a built row with one
refused arm inside it (`stack_reverser.COMPOSITE_SETUP_ABSENT`) — and this one differs in
the direction that matters: there the refused arm was unreachable, and here it is reached by
**any RGB image and by no image at all**. `:96`'s test is `imp!=null && getBitDepth()!=24`,
so a click with nothing open falls straight through to the frame.

THE `instance` BRANCH CANNOT BE ENTERED, AND IT IS ij1's OWN DOING
===================================================================
`:91-94` is `if (instance!=null) { WindowManager.toFront(instance); return; }`, and
`instance` is a `private static Frame` assigned in exactly one place: `:102`, four lines
**below** the refusal. So no path PyFiji can take ever sets it, and the branch is dead the
way `flipStack:38`'s composite test is dead — by a statement upstream rather than by a
missing feature. Transcribed as a guard that reads a module-level `None`, because the day
the frame is built is the day it starts firing, and a reader meeting the field absent would
have to guess whether that was a reading or an oversight.

WHAT IS NOT TRANSCRIBED
=======================
Everything from `:100`, which is 1469 of the file's 1572 lines. The refusal sentence below
names the mechanism once; this is what sits behind it, so the row's price is on the record
rather than implied:

* the frame itself — six `Scrollbar`s through `GUI.fixScrollbar`, three `BandPlot` canvases,
  nine `Button`s, four `Checkbox`es and three `Choice`s in a `GridBagLayout` (`:106-461`),
  `GUI.scale`/`pack`/`GUI.centerOnImageJScreen`/`setVisible` (`:462-465`), and a
  `"BandAdjuster"` worker thread (`:100`, `:467`) the listeners wake through `wait`/`notify`;
* `setup(ImagePlus)` at `:881-959`, which decomposes an RGB stack into three `byte[]`
  planes per the chosen colour space — HSB, RGB, **Lab** and **YUV**, of which PyFiji has
  none: `getYUV` is `:1309-...` and the Lab conversion is its neighbour;
* `autoSetThreshold` at `:961-1021`, which runs `ij.process.AutoThresholder` over each
  band's histogram — `ij1/auto_thresholder.py` **is** here, which is why this bullet names
  the *caller* and not the method;
* `apply`/`applyStack`/`reset` (`:1121-1282`), `createSelection` (`:588-601`),
  `generateMacro` (`:603-680`), and `showHelp` (`:682-705`). **`createSelection`'s class is
  no longer the missing part** ([#621](https://github.com/aseeber/PyFiji/issues/621)):
  `ij1/threshold_to_selection.py` is here, `:594`'s `tts.showStatus(false)` is its one ij1
  caller, and what those eight statements still want is the band-thresholded
  `ByteProcessor` that `applyThreshold` builds out of the colour space above — which is the
  bullet before this one. A re-read of this bullet that stops at the class name would now be
  reading a sentence about an absence that is not there;
* `Prefs.get("cthresholder.dark", true)` at `:402`, the *Dark background* checkbox's own
  preference, which is **not** in `ij1/prefs.py`: it is read only inside the constructor's
  widget section, so no built path here can reach it.

`WINDOW_TITLE` and `COLOR_SPACES` below are declared for `memory_monitor.LOC_KEY`'s reason.
"""
from __future__ import annotations

from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager

#: `:90`'s `super("Threshold Color")`. **Not the row's label**, which is
#: `Color Threshold...` — the two words are in the other order and the class's own error
#: title is a third string again. `command-effects.tsv:159` never had to quote this one,
#: because the window it names is the thing the measured click did not reach.
WINDOW_TITLE = "Threshold Color"

#: `:97`'s `IJ.error(title, ...)`. The **title**, and it is what puts `Macro.abort` on the
#: path: `IJ.error`'s two-argument body aborts when the title is non-null
#: (`IJ.java:843,852-853`), which is the `threw=java.lang.RuntimeException: Macro canceled`
#: the cell records beside the log line.
ERROR_TITLE = "Color Thresholder"

#: `:97`'s message, with ij1's own newline. The sweep renders it as ` \n `; the string here
#: is the bytes `IJ.error` is given.
ERROR_MESSAGE = ("The Color Thresholder only works with RGB images.\n"
                 "Use Image>Type>RGB Color to convert to RGB.")

#: `:51`, the four colour spaces the `Choice` at `:398` offers. Declared because the
#: refusal below names the pair PyFiji has no conversion for and a reader should be able to
#: see the whole list rather than take the count on trust.
COLOR_SPACES = ("HSB", "RGB", "Lab", "YUV")

#: `:96`'s `getBitDepth()!=24` — the one bit depth this class accepts, and `ij1/image_plus.py`
#: spells it `COLOR_RGB`. Written as the number ij1 tests against.
RGB_BIT_DEPTH = 24

#: `:55`, `private static Frame instance`. **Assigned only at `:102`**, which is below the
#: raise, so this is `None` on every path PyFiji can take — see the module docstring. It is
#: a module-level name rather than a class attribute because ij1's is `static`: a second
#: click would find whatever the first left.
instance = None

#: The mechanism the RGB arm waits on. One sentence naming one mechanism,
#: `memory_monitor.NOT_TRANSCRIBED_SENTENCE`'s rule — the colour spaces, the auto-threshold
#: and the apply/reset pair are named in this module's docstring and not in the refusal.
NOT_TRANSCRIBED_SENTENCE = (
    "a non-image top-level window for ij.plugin.frame.PlugInFrame, which this class "
    "extends (ColorThresholder.java:47) and puts on screen at :101 and :465 — everything "
    "from :100 is that window: six Scrollbars and three BandPlot canvases in a "
    "GridBagLayout, a BandAdjuster worker thread the sliders wake, and behind them "
    "setup(ImagePlus) at :881-959 decomposing an RGB stack into three byte[] bands in one "
    "of four colour spaces, of which Lab and YUV have no conversion here")


class ColorThresholder:
    """ColorThresholder, ColorThresholder.java:47-1568. A `PlugInFrame`, one row, and the
    only class in `Image ▸ Adjust` whose measured cell is an error.

    ij1's `run(String)` for this class is `PlugInFrame`'s empty one
    (`PlugInFrame.java:27-28`): the constructor is the command, which is why `run` below is
    the constructor and not a wrapper around one. `memory_monitor.MemoryMonitor.run` takes
    the same shape for the same reason.
    """

    def run(self, arg):
        """The constructor, ColorThresholder.java:89-472 — built to `:99`, refused at `:100`.

            super("Threshold Color");                                       // :90
            if (instance!=null) { WindowManager.toFront(instance); return; }// :91-94
            ImagePlus imp = WindowManager.getCurrentImage();                // :95
            if (imp!=null && imp.getBitDepth()!=24) {                       // :96
                IJ.error("Color Thresholder", "...only works with RGB images...");
                return;                                                     // :98
            }
            thread = new Thread(this, "BandAdjuster");                      // :100

        `arg` is never read; `IJ_Props.txt:125` is a bare class name.

        **`WindowManager.getCurrentImage()` and not `IJ.getImage()`**, which is the
        difference between this row and every other row in the submenu: `IJ.getImage`
        errors and aborts when nothing is open, and this one takes `null` in its stride and
        opens the window anyway. So *no image* is an arm of the refusal and not an arm of
        the guard.

        `super("Threshold Color")` at `:90` is transcribed as nothing at all, and the
        module docstring is the argument: `PlugInFrame`'s constructor shows no window and
        registers none, so the statement has no observable a reference could have recorded.
        """
        # `:90` — `super("Threshold Color")`. A `java.awt.Frame` is constructed and neither
        # shown nor registered (`PlugInFrame.java:12-24`); see the module docstring.
        if instance is not None:                                     # :91
            # `:92-93` — `WindowManager.toFront(instance); return;`. Unreachable: `:102` is
            # the only assignment to `instance` and it is below the raise.
            raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED_SENTENCE} yet")
        imp = WindowManager.current_image                            # :95
        if imp is not None and imp.bit_depth() != RGB_BIT_DEPTH:     # :96
            IJ.error(ERROR_TITLE, ERROR_MESSAGE)                     # :97
            return                                                   # :98
        # `:100` onwards — the window, and 1469 lines behind it.
        raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED_SENTENCE} yet")


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers. A bare class name in `IJ_Props.txt`, so the argument is
#: `""` and `run("")` is the live path. `MENU_ROWS` and not `MENU_GAPS`: the row **answers**
#: on every non-RGB image, which is what both of ADR 0014's specimens are and what
#: `command-effects.tsv:159` measured.
MENU_ROWS = {
    "Color Threshold...": "",                         # IJ_Props.txt:125 adjust05
}
MENU_COMMAND = ColorThresholder
