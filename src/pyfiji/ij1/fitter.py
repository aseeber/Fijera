"""TRANSCRIPTION — ij/plugin/frame/Fitter.java, `Analyze ▸ Tools ▸ Curve Fitting...`.

328 lines, one row, and **the refusal is at statement one** for `memory_monitor`'s and
`line_width_adjuster`'s reason: this class's `run` is its constructor and the constructor
opens `super("Curve Fitter")`, a `ij.plugin.frame.PlugInFrame` (`PlugInFrame.java:8,12-24`).
So [#329](https://github.com/aseeber/PyFiji/issues/329) files the row under **a non-image
top-level window** and adds no vocabulary. Findings:
`docs/wayfinder/analyze-tools-rows.md`.

    Analyze ▸ Tools ▸ Curve Fitting...    ij.plugin.frame.Fitter    IJ_Props.txt:361
                                                                    tools04

**THIS IS THE ONE `PlugInFrame` IN THE TREE WITH NO `instance` FIELD**, and it is the
ticket's sharpest source reading. `ColorThresholder.java:91-94`, `LineWidthAdjuster.java:31-34`,
`MemoryMonitor.java:29-34`, `RoiManager.java:89-92` and `SyncWindows.java:94-97` each open
with `if (instance!=null) { WindowManager.toFront(instance); return; }`. This class opens
`super("Curve Fitter"); WindowManager.addWindow(this);` and never mentions such a field —
`:36-39` declare `cf`, `fitType`, `equation` and `USER_DEFINED` and that is every static it
has. So a second click on this row builds a **second** `Curve Fitter` window and registers it
too, where every sibling raises the one that is already up.

`docs/wayfinder/imagej1-ui-inventory.md` said the opposite in as many words —
*"each class holds a private `static instance` and the constructor does `instance.toFront();
return;` before building any widgets"* — over a table this class was not in. #329 corrected it
there and `tests/test_analyze_tools_rows.py` derives the field's absence from the pinned tree,
so the sentence cannot go false again without a test saying so.

WHAT THE COMMITTED CELL SAYS
============================
`command-effects.tsv:369` records `wins=Results|Curve Fitter` on both specimens, `OK`, 69 ms
and 122 ms, and **nothing else at all** — no preference, no image term, no `log`. That is
`Line Width... `'s cell exactly (`:162`), and the two rows reach it by different routes:
`LineWidthAdjuster` has a `line.loc` it never wrote, and this class has no location key to
write. `:75` is `GUI.centerOnImageJScreen(this)` with no `Prefs.getLocation` above it and no
`close()` override below it, so the window opens centred every time and forgets where it was
put. Of the three rows of this submenu it is the only one that remembers its position
**nowhere**; `roi_manager` remembers across sessions and `sync_windows` within one.

**The window's title is `Curve Fitter`, not the row's label.** `:42`'s `super("Curve Fitter")`
has no ellipsis and is not the `Curve Fitting...` `Menus` draws, which is what
`wins=Results|Curve Fitter` is quoting.

WHAT IS NOT TRANSCRIBED
=======================
Everything, and it is all below `super`. In the constructor's order: `WindowManager.addWindow`
(`:43`), `addKeyListener` (`:44`), the `Choice` filled from `CurveFitter.fitList` through
`CurveFitter.sortedTypes` plus a literal `*User-defined*` (`:46-51`), the four `Button`s and
the *Show settings* `Checkbox` (`:52-63`), the `TextArea` seeded with six `(x, y)` pairs in
`IJ.d2s(v,2)` (`:65-72`), `GUI.scale`/`pack`/`GUI.centerOnImageJScreen` (`:73-75`), `show()`
(`:76`) and `IJ.register` (`:77`).

Then the methods that are the class's whole subject, none of which a row reaches without the
window:

Method extents below are the brace walk's, not an eye's — `tools/macro_fork.py`'s
`_method_spans` over the pinned file:

* `doFit` (`:84-123`) — `new CurveFitter(x, y)`, `setStatusAndEsc`, `doFit`/`doCustomFit` and
  `ij.measure.Minimizer`. `ij1/curve_fitter.py` is the **evaluator** and holds none of the
  fitting, which its own header rules on: `f(fitType, p, x)` and the fourteen arms
  `Calibration`'s gate admits. `ij1/calibrator.CALIBRATE_ABSENT` already names that absence
  for `Analyze ▸ Calibrate...`, and names this class's `plot` with it — `Calibrator.java:215`
  is `Fitter.plot(curveFitter, bitDepth==8)`, the two-argument overload.
* `plot` is two overloads, `:135-137` and `:139-142` — `cf.getPlot(...)` and an `ij.gui.Plot`
  window, the second window this row can produce and the one `Calibrate...`'s custom arm
  wants.
* `getData` (`:146-171`) and `zapGremlins` (`:265-280`) — the `TextArea` parsed by
  `StringTokenizer`, with a per-character sweep that replaces control characters and counts
  them into an `IJ.log` line. Arithmetic with no caller until the text area exists.
* `applyFunction` (`:174-203`) — a `Calibration` built from the last fit and pushed onto the
  front image, which is the one method here that would change an image.
* `open` (`:205-228`) — `ij.io.OpenDialog`, the row's single `macro-fork` site (see below).
* `itemStateChanged` (`:230-232`), `actionPerformed` (`:234-263`) and `keyPressed`
  (`:284-287`) — the button and menu handlers, with a `Thread` started per *Fit* press
  (`:249-256`); and `copy` (`:289-298`), `cut` (`:301-307`) and `paste` (`:309-324`) through
  `java.awt.datatransfer.Clipboard`.

WHAT THE FORK TABLE SAYS, AND WHY THE CLICK CANNOT REACH IT
===========================================================
`macro-fork.tsv:369` gives this row **one** site —
`class-level:open-dialog@Fitter.open:206` — and reads `verdict=needs a reading`. `open` is the
*Open* button's handler, dispatched inside `actionPerformed`, so the site is behind the window
and the click stops at `:42`. `class-level` is `tools/macro_fork.py`'s own way of saying that:
*nothing here decides whether this row reaches these sites*. One site, one button, and the
same answer the transcription gives from the other side.

`CurveFitter.sortedTypes` and `CurveFitter.fitList` are what `:47-48` walks, and
`curve_fitter.FIT_LIST` already holds the second of the two. The first is **not** declared
here: a `Choice`'s item order is a fact about the widget this module does not build, and
`curve_fitter.py`'s own header draws that line for `Calibrator` — a name is a string in a
`Choice` and a constant names an arm of `f`.
"""
from __future__ import annotations

from pyfiji.ij1.shortfall import NotTranscribed

#: `:42`'s `super("Curve Fitter")`. **Not `Curve Fitting...`**: the row's label carries an
#: ellipsis and the window's title carries neither that nor the gerund, which is why
#: `command-effects.tsv:369` reads `wins=Results|Curve Fitter`. `memory_monitor.WINDOW_TITLE`
#: is the same distinction and `sync_windows.WINDOW_TITLE` is the one row of this submenu
#: where it does not arise.
WINDOW_TITLE = "Curve Fitter"

#: `:49`, the item `:47-48`'s loop does **not** produce. The `Choice` holds
#: `CurveFitter.fitList` in `sortedTypes` order and then this literal, so the widget offers
#: one more entry than the fit table has and its index is `USER_DEFINED`'s arm at `:92`.
#: Declared for `line_width_adjuster.SLIDER_RANGE`'s reason — a later reader finding it absent
#: would have to guess whether that was a reading or an oversight.
USER_DEFINED_ITEM = "*User-defined*"

#: `:39`, `static final int USER_DEFINED = -1` — the `fitType` the item above selects, and the
#: one value of that field which is not an index into `curve_fitter.FIT_LIST`.
USER_DEFINED = -1

#: `:38`, the `static String equation` the *Formula* dialog opens with (`getEquation:127`).
#: A **static**, so it outlives the window that edited it; `docs/wayfinder/static-writers.tsv`
#: is the census of that kind of write and this class has three of them (`cf`, `fitType`,
#: `equation`), none reached by a click on this row.
DEFAULT_EQUATION = "y = a + b*x + c*x*x"

#: `:32-33`, the six `(x, y)` pairs `:66-67` writes into the `TextArea` through
#: `IJ.d2s(v, 2)`. The window's whole initial content, and the input a *Fit* press with no
#: editing would fit.
DEMO_DATA = ((0.0, 0.0), (1.0, 0.9), (2.0, 4.5), (3.0, 8.0), (4.0, 18.0), (5.0, 24.0))

#: The mechanism this row waits on, at statement one. One sentence naming one mechanism,
#: `line_width_adjuster.NOT_TRANSCRIBED_SENTENCE`'s rule — the fitter, the plot and the
#: clipboard handlers are named in this module's docstring and not in the refusal.
NOT_TRANSCRIBED_SENTENCE = (
    "a non-image top-level window for ij.plugin.frame.PlugInFrame, which this class's "
    "constructor is (Fitter.java:42, super(\"Curve Fitter\")) — and the whole class is below "
    "that statement: a Choice over CurveFitter.fitList, four Buttons and a TextArea of six "
    "(x, y) pairs (:45-72), shown at :76, whose Fit button runs ij.measure.Minimizer and "
    "whose plot (:135-146) is an ij.gui.Plot window of its own")


class Fitter:
    """Fitter, Fitter.java:24-328. A `PlugInFrame`, one row, and the only one of ij1's
    window classes that holds no `instance` field — so this is the one command in the tree
    whose second click opens a second window.
    """

    def run(self, arg):
        """The constructor, Fitter.java:41-78, entered as `Executer` enters it.

        A `run` method rather than an `__init__`, `memory_monitor.MemoryMonitor.run`'s
        reason: the door `executer` opens, and a refusal inside an object's initialisation is
        one a caller cannot catch as a row's answer.

        **The raise is here and there is no `_refuse` helper**, which is
        [#301](https://github.com/aseeber/PyFiji/issues/301)'s finding applied rather than
        `memory_monitor`'s shape copied: `claim_audit.refusing_functions` grades a whole
        `def`, so a `run` whose body is a *call* reads as a transcription and
        `mechanism_reach`'s `sealed` walk seals on it. The sentence is still one object,
        because both doors read `NOT_TRANSCRIBED_SENTENCE`.
        """
        raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED_SENTENCE} yet")   # :42


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers — `IJ_Props.txt:361`'s `tools04`, a bare class name and
#: therefore an argument of `""` had this been a `MENU_ROWS` entry. **No `MENU_ROWS` and no
#: `MENU_COMMAND`**: `executer._register_module` reads that as a module which registers a
#: refusal and no command.
MENU_GAPS = {
    "Curve Fitting...": NOT_TRANSCRIBED_SENTENCE,     # IJ_Props.txt:361 tools04
}
