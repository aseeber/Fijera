"""TRANSCRIPTION — ij/plugin/frame/LineWidthAdjuster.java, `Image ▸ Adjust ▸ Line Width... `.

222 lines, one row, and **the refusal is at statement one** for `memory_monitor`'s reason:
this class's `run` is its constructor and the constructor opens `super("Line Width")`, a
`ij.plugin.frame.PlugInFrame` (`PlugInFrame.java:8,12-24`). So
[#316](https://github.com/aseeber/PyFiji/issues/316) files the row under **a non-image
top-level window** and adds no vocabulary. Findings: `docs/wayfinder/adjust-rows.md`.

    Image ▸ Adjust ▸ Line Width...     ij.plugin.frame.LineWidthAdjuster    IJ_Props.txt:128
                                                                           adjust08

**THE LABEL ENDS IN A SPACE AND THAT IS ij1 DISAMBIGUATING ITSELF.** `adjust08` is
`"Line Width... ,ij.plugin.frame.LineWidthAdjuster"` and `options09` is
`"Line Width...,ij.plugin.Options("line")"` — two rows, two classes, two submenus, and the
only thing keeping them apart in `Menus`' command table is the trailing blank
(`IJ_Props.txt:128` against `:106`). `command-inventory.tsv` records `trailing=yes` on this
one and nothing on the other, and `MENU_GAPS` below keys on the label **with** the space for
exactly that reason: drop it and this module claims `Edit ▸ Options ▸ Line Width...`, which
`ij.plugin.Options` already answers.

WHAT THE COMMITTED CELL SAYS, AND HOW IT DIFFERS FROM THE OTHER FRAME'S
========================================================================
`command-effects.tsv:162` records `wins=Results|Line Width` on both specimens, `OK`, 54 ms
and 48 ms, and **no preference at all**. `Monitor Memory...` (`:394`) records the mirror
image: `prefs=(+.memory.loc=1152,318)` and **no window**. One class per cell, one pair of
outcomes, and the difference is entirely *whether the click returns*.

`MemoryMonitor`'s constructor ends in `while (!done) {...}` (`MemoryMonitor.java:64-70`), so
the sweep had to shut that window before it could read anything — and shutting it ran
`PlugInFrame.close`, which is where `Prefs.saveLocation` lives. This constructor's last
statements are `thread.start()` and `addKeyListener` (`:80-83`), both of which return at
once, so the click was over while the window was still up: the census read
`WindowManager.getNonImageTitles()` with `Line Width` in it and `IJ_Prefs.txt` without
`.line.loc`. The team's own file has neither key — `docs/wayfinder/ij-prefs-fixture.txt`
carries no `.line.loc` line — which is the same fact from the other side, since `:158`'s
`Prefs.saveLocation(LOC_KEY, getLocation())` has never been reached on that desktop.

So two rows in this tree wait on the same mechanism and their cells share **no** moved key.
A reading that took either one as *what a PlugInFrame does to the observable* would be wrong
about the other.

**The window's title is `Line Width`, not the row's label.** `:30`'s `super("Line Width")`
has no ellipsis and no trailing space, which is what `wins=Results|Line Width` is quoting.

WHAT IS NOT TRANSCRIBED
=======================
Everything, and it is all below `super`. In the constructor's order: the `instance`
singleton and `WindowManager.toFront` (`:31-34`), `WindowManager.addWindow` (`:35`), the
`Scrollbar` through `GUI.fixScrollbar` (`:37-39`), the `GridBagLayout` panel with its
`TextField` and its *Spline fit* `Checkbox` (`:41-67`), `GUI.scale`/`pack`/
`Prefs.getLocation`/`GUI.centerOnImageJScreen` (`:71-77`), `show()` (`:79`), the worker
thread (`:80-81`), and `addKeyListener(IJ.getInstance())` (`:83`).

Then the six methods that are the class's whole subject, none of which a row reaches without
the window:

* `run()` at `:107-119` — **not the `PlugIn` entry point.** This class's `run(String)` is
  `PlugInFrame`'s empty one (`PlugInFrame.java:27-28`); this `run()` is `Runnable`'s, and it
  is a `wait()`/`notify()` loop on the frame's own monitor that the two listeners wake. So
  the class has two methods called `run` and the click reaches the one that does nothing.
* `updateRoi()` at `:121-142` — `Line.setWidth` then `roi.updateWideLine(...)` on the front
  image's line selection, falling back to `Roi.getPreviousRoi()` and, for a **negative**
  image id, to `WindowManager.getImage(id)`. `roi.previous_roi` is here (#314 added it) and
  `updateWideLine` is not.
* `isSplineFit()` at `:144-151` and `itemStateChanged` at `:184-...` — `PolygonRoi.fitSpline`,
  which `ij1/straightener.py`'s `SPLINE_ABSENT` already names as the absence it is, and
  `Prefs.splineFitLines`.
* `adjustmentValueChanged`/`textValueChanged` (`:86-102`) — the two AWT listeners that feed
  the loop, and `ij.util.Tools.parseDouble`'s `-1` sentinel with them.
* `close()` at `:154-177` — `Prefs.saveLocation`, the `strokeWidth` comparison against
  `lineWidth0` (`:27`, read at class construction), and a `Recorder` bracket the macro
  recorder would need. `ij1/generic_dialog.py` rules the whole `Recorder` family out.

`LOC_KEY` and `WINDOW_TITLE` below are declared for `memory_monitor.LOC_KEY`'s reason: a
later reader finding them absent would have to guess whether that was a reading or an
oversight.
"""
from __future__ import annotations

from pyfiji.ij1.shortfall import NotTranscribed

#: `:17`, `public static final String LOC_KEY = "line.loc"`. The key `close:158` would write
#: and which the team's `IJ_Prefs.txt` does not carry — see the module docstring, where the
#: absence is the evidence rather than a gap.
LOC_KEY = "line.loc"

#: `:30`'s `super("Line Width")`. **Not `Line Width... `**: the row's label carries an
#: ellipsis and a trailing space and the window's title carries neither, which is why
#: `command-effects.tsv:162` reads `wins=Results|Line Width`.
WINDOW_TITLE = "Line Width"

#: `:18`, `sliderRange` — the `Scrollbar`'s maximum, so the widget offers 1..300 pixels.
SLIDER_RANGE = 300

#: The mechanism this row waits on, at statement one. One sentence naming one mechanism,
#: `memory_monitor.NOT_TRANSCRIBED_SENTENCE`'s rule — the listeners, the worker loop and the
#: spline fit are named in this module's docstring and not in the refusal.
NOT_TRANSCRIBED_SENTENCE = (
    "a non-image top-level window for ij.plugin.frame.PlugInFrame, which this class's "
    "constructor is (LineWidthAdjuster.java:30, super(\"Line Width\")) — and the whole "
    "class is below that statement: a Scrollbar, a TextField and a Spline fit Checkbox in "
    "a GridBagLayout (:37-67), shown at :79, driving a wait/notify worker thread (:107-119) "
    "that is the only writer of ij.gui.Line.setWidth this row has")


def _refuse():
    """One raiser, so the class door and the row door say the same sentence.

    `memory_monitor._refuse`'s contract; see `thread_lister._refuse`.
    """
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED_SENTENCE} yet")


class LineWidthAdjuster:
    """LineWidthAdjuster, LineWidthAdjuster.java:14-222. A `PlugInFrame`, one row, and the
    only class in `Image ▸ Adjust` whose click leaves a window behind.
    """

    def run(self, arg):
        """The constructor, LineWidthAdjuster.java:29-84, entered as `Executer` enters it.

        A `run` method rather than an `__init__`, `memory_monitor.MemoryMonitor.run`'s
        reason: the door `executer` opens, and a refusal inside an object's initialisation
        is one a caller cannot catch as a row's answer.
        """
        _refuse()                                                      # :30


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers, **trailing space and all** — `IJ_Props.txt:128`'s
#: `adjust08`. See the module docstring: without the space this table would claim
#: `ij.plugin.Options("line")`'s row one submenu away, and `executer.MisdeclaredRows` is
#: what would say so.
MENU_GAPS = {
    "Line Width... ": NOT_TRANSCRIBED_SENTENCE,       # IJ_Props.txt:128 adjust08
}
