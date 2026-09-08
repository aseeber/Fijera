"""TRANSCRIPTION — ij/plugin/frame/MemoryMonitor.java, `Plugins > Utilities > Monitor Memory...`.

134 lines, one row, and **the refusal is at statement one** for the same reason
`ij1/frame_commands.py`'s is: this class's `run` is its constructor and the constructor opens
`super("Memory")`, a `ij.plugin.frame.PlugInFrame` (`PlugInFrame.java:8,12-24`). So
[#321](https://github.com/aseeber/PyFiji/issues/321) files the row under **a non-image
top-level window**, and adds no vocabulary.

**It is not only a window, and that is worth knowing before anyone prices the row.** The
constructor's last statement is a loop that never ends —

    mem = new double[width+1];
    Thread.currentThread().setPriority(Thread.MIN_PRIORITY);
    while (!done) { updatePlot(); addText(); ic.repaint(); IJ.wait(50); frames++; }   // :62-70

— so `Executer`'s click into this class does not return until `close()` sets `done` (`:117`).
Three things follow, all of them absences PyFiji would have to answer *after* the frame:
a plot drawn with `java.awt.Graphics2D` into an off-screen `Image` (`:47-52`), a
`min`-priority thread the click **runs on** rather than starts, and a repaint at 20 Hz.

WHAT THE COMMITTED CELL SAYS, WHICH IS THE HARNESS AND NOT THE CLASS
====================================================================
`command-effects.tsv:394` records `prefs=(+.memory.loc=1152,318)` on both specimens, 2092 ms
and no window at all — where its sibling `Commands...` (`:391`) records `wins=Results|Commands`
and no preference. **Neither cell is evidence about what its class does on close**, and the
loop above is why: a sweep records before it dismisses
([#210](https://github.com/aseeber/PyFiji/issues/210)), so this window had to be shut before
the reading could be taken at all — which is what wrote `.memory.loc` (`:116`, and
`PlugInFrame.close` behind it) and what took the title out of
`WindowManager.getNonImageTitles()` before the census read it. `docs/wayfinder/utilities-rows.md`
§3 reads the pair together.

The 2092 ms is the same fact from the other side: every other row in this submenu is 38-485 ms
and this one is two seconds, because two seconds is how long the harness let the loop run.

WHAT IS NOT TRANSCRIBED
=======================
Everything, and it is all below `super`. In the constructor's order: the `instance` singleton
and `WindowManager.toFront` (`:29-34`), `WindowManager.addWindow` (`:35`), the `PlotCanvas`
and `BorderLayout` (`:37-40`), `pack`/`Prefs.getLocation`/`GUI.centerOnImageJScreen`
(`:41-46`), the off-screen `Image` and its `Graphics2D` with `KEY_TEXT_ANTIALIASING`
(`:47-52`), `show()` (`:53`), the three listener installs (`:54-60`), and the loop.

Then the two methods the loop calls, which are the class's whole subject:

* `updatePlot` (`:84-110`) — a ring buffer of `width+1` samples of `IJ.currentMemory()`, a
  ceiling that **doubles when a sample passes 0.86 of it** (`:87`) and falls back to
  `defaultMax` or twice it depending on the window's own maximum (`:94-95`), and a polyline
  drawn right-to-left from the oldest sample. `IJ.current_memory` exists here
  (`ij.py:274`, the Win32 working set); the buffer, the ceiling rule and the drawing do not.
* `addText` (`:72-82`) — the megabyte figure and the percentage. **It is not
  `IJ.freeMemory`'s string**, which is the near-miss worth recording: `IJ.freeMemory`
  (transcribed at `ij.py:366`) switches units at `10000*1024` bytes and prints
  `" of NMB (x%)"`, and this method prints `IJ.d2s(value/1048576, value>50?0:2)+"MB"` with a
  bare `" (x%)"` — two decimals under 50 MB and none above, where `freeMemory` has no decimal
  place at all. Two formatters for one quantity, and only one of them is built.
  `WindowManager.getImageCount()` is the other half of the line, right-aligned by
  `width-(5+len*8)` on an assumed 8 px character (`:81`).

`SIZE` and `LOC_KEY` below are declared for `profiler.MIN_FRAMEWIDTH`'s reason: a later reader
finding them absent would have to guess whether that was a reading or an oversight.
"""
from __future__ import annotations

from pyfiji.ij1.shortfall import NotTranscribed

#: `:12-13` — `(int)(250*scale)` by `(int)(90*scale)`, the `PlotCanvas`' size and therefore
#: the ring buffer's length (`mem = new double[width+1]`, `:61`). `scale` is
#: `Prefs.getGuiScale()`, which is **1 on the team's install** — `ij1/gui.py` says so where it
#: declines `GUI.scale` for the same reason — so the pair is 250x90 here and the multiplication
#: is kept in the citation rather than in the code.
WIDTH = 250
HEIGHT = 90

#: `:14`, and the key the committed cell watched move. `docs/wayfinder/ij-prefs-audit.md` is
#: the census of that file.
LOC_KEY = "memory.loc"

#: `:23`, `defaultMax` — 20 MB, the plot's ceiling before any sample has passed 86% of it.
DEFAULT_MAX = 20 * 1024 * 1024

#: `:69`, `IJ.wait(50)` — the loop's period, so the plot advances one pixel every 50 ms and
#: the 250-sample buffer holds 12.5 seconds of history.
LOOP_WAIT_MS = 50

#: The window title, `:29`'s `super("Memory")`. **Not `Monitor Memory...`**: the row's label
#: and the window's title differ here, which is why the committed cell's `wins` column would
#: have said `Memory` had the window still been up.
WINDOW_TITLE = "Memory"

#: The mechanism this row waits on, at statement one. One sentence naming one mechanism,
#: `profiler.NOT_TRANSCRIBED`'s rule — the loop and the plot are named in this module's
#: docstring and not in the refusal.
NOT_TRANSCRIBED_SENTENCE = (
    "a non-image top-level window for ij.plugin.frame.PlugInFrame, which this class's "
    "constructor is (MemoryMonitor.java:29, super(\"Memory\")) — and the whole class is "
    "below that statement, ending in a while (!done) loop the click never returns from "
    "(:64-70) that draws a Graphics2D plot of IJ.currentMemory into an off-screen image "
    "every 50 ms")


def _refuse():
    """One raiser, so the class door and the row door say the same sentence.

    `profiler._refuse`'s contract; see `thread_lister._refuse`.
    """
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED_SENTENCE} yet")


class MemoryMonitor:
    """MemoryMonitor, MemoryMonitor.java:11-134. `PlugInFrame`, one row, and the only class in
    `Plugins > Utilities` whose click does not return.
    """

    def run(self, arg):
        """The constructor, MemoryMonitor.java:28-70, entered as `Executer` enters it.

        A `run` method rather than an `__init__`, `frame_commands.Commands.run`'s reason: the
        door `executer` opens, and a refusal inside an object's initialisation is one a caller
        cannot catch as a row's answer.
        """
        _refuse()                                                      # :29


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers, and it is on **two** paths — `Plugins > Utilities` and
#: the image popup (`command-effects.tsv:394`'s `paths` column). One label, one gap, two
#: rows: `MECHANISM_GAPS` is keyed on the label, so the second path costs nothing here and is
#: why `tools/command_survey.py`'s `live_refusals` counts labels rather than rows.
MENU_GAPS = {
    "Monitor Memory...": NOT_TRANSCRIBED_SENTENCE,    # IJ_Props.txt utilities06
}
