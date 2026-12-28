"""TRANSCRIPTION — ij/plugin/frame/MemoryMonitor.java, `Plugins > Utilities > Monitor Memory...`.

134 lines, one row, and for 336 tickets **the refusal was at statement one**: this class's
`run` is its constructor and the constructor opens `super("Memory")`, a
`ij.plugin.frame.PlugInFrame` (`PlugInFrame.java:8,12-24`). So
[#321](https://github.com/aseeber/PyFiji/issues/321) filed the row under **a non-image
top-level window** and added no vocabulary.

**THE WINDOW ARRIVED 251 TICKETS AGO AND THE ROW DID NOT MOVE.**
[#406](https://github.com/aseeber/PyFiji/issues/406) built `ui/plug_in_frame.PlugInFrame` —
the class this sentence named, at the line it named — and this row went on refusing, because
a `PlugInFrame` was never the whole of what was in the way. Three things were, and the
module docstring had listed all three since #321 without any instrument being able to say
that the first of them had landed:

* a plot drawn with `java.awt.Graphics2D` into an off-screen `Image` (`:47-52`);
* a `min`-priority thread the click **runs on** rather than starts (`:62-70`);
* `close()` writing `.memory.loc` (`:116`), into a preferences file ADR 0011 forbade.

The first was paid by `raster_painter.RasterPainter`, whose own docstring is
*"`(Graphics2D)new BufferedImage(w, h, TYPE_INT_ARGB).getGraphics()`"* and which
`ij1/lut_viewer.py` had been drawing into since #581 — the same four statements this class
makes at `:49-53`, in the same order. The second and third were **rulings** rather than
transcriptions, and [#646](https://github.com/aseeber/PyFiji/issues/646) took them on
2026-11-05: R1 for what a runtime fact may be reported about, R3 for what PyFiji may write.

So this row is the second in the tree to be freed by a ruling rather than by a line of Java
(`Threads` is the first, [#652](https://github.com/aseeber/PyFiji/issues/652)), and it is
the first to need **two** of them. `docs/adr/0018-refusal-classes.md`'s #648 addendum is R1
and `docs/adr/0022-what-pyfiji-writes.md` is R3; neither existed when the refusal was
written and neither is a thing a `(class, method)` site set can hold.

WHAT R1 CLASSIFIES HERE, AND WHY THE MIDDLE CLASS IS EMPTY
==========================================================
R1's last clause is that *"every row that applies R1 carries a table of what was renamed and
what was dropped, graded by a test from both ends, so the divergence is countable."*
`RUNTIME_FACTS` below is this row's, and it is **5 kept / 0 renamed / 2 dropped**.

**The empty middle is structural and not a near miss.** R1's rename clause exists for a
*key* — `java.version` printed as `python.version` — and this window prints no key names at
all. Its whole output is a polyline, a megabyte figure and an image count, so there is
nothing here that could carry a `python.` prefix, and a fact that cannot be renamed is kept
or dropped. `ij1/system_properties.py`'s table has eighteen names because
`JavaProperties.run` prints eighteen names.

**Two of the five kept facts are substituted quantities, and both substitutions predate
this row.** `IJ.current_memory` is the process's resident set where ij1 means JVM heap in
use (`ij.py:590`), and `IJ.max_memory` is the machine's physical memory where ij1 means the
`-Xmx` in its launcher config (`ij.py:647`). The second is the one a reader should stop at,
because the `-Xmx` ceiling really has no CPython analogue and R1's drop clause would reach
it on a literal reading. It is **kept** for a measured reason rather than a convenient one:
`IJ.freeMemory` is a built row — `ImageJ.mousePressed:407`, the status-bar click — and it
has been printing *" of N MB (x%)"* against that same substituted ceiling since
[#30](https://github.com/aseeber/PyFiji/issues/30). Dropping it here would leave **two
formatters of one quantity disagreeing about whether the quantity exists**, which is the
near miss this module's own docstring has recorded since #321. See `RUNTIME_FACTS`.

THE LOOP IS A TIMER, WHICH IS A DIVERGENCE OF MECHANISM AND NOT OF BEHAVIOUR
============================================================================
`:63-69` is

    while (!done) { updatePlot(); addText(); ic.repaint(); IJ.wait(50); frames++; }

on the thread `Executer` handed the click, at `Thread.MIN_PRIORITY`, and it does not return
until `close()` sets `done` (`:117`). #646 ruled that this becomes a repeating timer on the
GUI thread at ij1's own 50 ms, under ADR 0009. `LOOP_DIVERGENCE` below is the declaration.

What is kept is every observable: the period, the order of the three statements inside it,
the frame counter the sampling rule reads, and the exit through `close()`. What changes is
which thread runs them and therefore whether `executer.run` returns — and in this port it
must, because ADR 0009 decision 1 keeps `run` synchronous for `IJ.run`'s sake and a row
that never returned would hang a macro as well as a click.

**The committed cell is evidence for the divergence rather than against it.**
`command-effects.tsv:394` reads 2092 ms where every other row of this submenu is 38-485 ms,
and `docs/wayfinder/utilities-rows.md` §3 reads that figure as *"how long the harness let
the loop run"* before it could close the window and take the reading at all. A timer makes
that number a property of the harness alone, which is what it always was.

WHAT IS NOT TRANSCRIBED
=======================
* **`:55-60`, the three listener installs.** `addKeyListener(ij)`, `ic.addKeyListener(ij)`
  and `ic.addMouseListener(ij)` hang the **main window** off this frame and its canvas;
  `ij1/line_width_adjuster.py` names the first two as absent for `:83`'s reason — key
  handling is `ui/main_window`'s in this port and not a per-frame registration. The third
  is the one worth naming separately, because it is the class's own javadoc: *"Click on the
  plot to force the JVM to do garbage collection"* (`:10`). It reaches
  `ImageJ.mousePressed:403-409`, whose `System.gc()` four modules in this tree already
  decline — see `RUNTIME_FACTS["System.gc"]`.
* **`PlotCanvas.update(Graphics)`** (`:122-124`), AWT's flicker fix: overriding `update` to
  skip the background clear before `paint`. Qt's `paintEvent` never clears first, so the
  override has nothing to suppress. `ui/memory_monitor.PlotCanvas` has `paint` and not the
  pair.
* **`createImage(width,height)` returning null before `addNotify`** (`:48`). ij1's `pack()`
  at `:42` realises the peer four lines earlier, so the null can never arrive; a
  `RasterPainter` allocates its own array and has no peer to wait for.

`SIZE`, `LOC_KEY` and the rest below were declared under `profiler.MIN_FRAMEWIDTH`'s rule
while the row refused — so that a later reader finding them absent would not have to guess
whether that was a reading or an oversight — and every one of them is now read by something.
"""
from __future__ import annotations

import sys

from pyfiji.ij1 import window_manager
from pyfiji.ij1.ij import IJ, current_memory, d2s, max_memory
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.raster_painter import RasterPainter

#: `:12-13` — `(int)(250*scale)` by `(int)(90*scale)`, the `PlotCanvas`' size and therefore
#: the ring buffer's length (`mem = new double[width+1]`, `:61`). `scale` is
#: `Prefs.getGuiScale()`, which is **1 on the team's install** — `ij1/gui.py` says so where it
#: declines `GUI.scale` for the same reason — so the pair is 250x90 here and the multiplication
#: is kept in the citation rather than in the code.
WIDTH = 250
HEIGHT = 90

#: `:14`, and the key the committed cell watched move. `docs/wayfinder/ij-prefs-audit.md` is
#: the census of that file; `prefs.save_location` is what writes it, as of #657.
LOC_KEY = "memory.loc"

#: `:23`, `defaultMax` — 20 MB, the plot's ceiling before any sample has passed 86% of it.
DEFAULT_MAX = 20 * 1024 * 1024

#: `:69`, `IJ.wait(50)` — the loop's period, so the plot advances one pixel every 50 ms and
#: the 250-sample buffer holds 12.5 seconds of history.
LOOP_WAIT_MS = 50

#: `:53`, `new Font("SansSerif", Font.PLAIN, (int)(12*Prefs.getGuiScale()))`. The same face
#: and size `ij1/lut_viewer.py:288` sets on its own `RasterPainter`, which is why one measured
#: glyph table serves both.
FONT_SIZE = 12

#: `:79` and `:81`, the baseline both `drawString` calls share.
TEXT_BASELINE = 15

#: `:81`'s `width-(5+images.length()*8)`. **An assumed 8 px per character**, where the font
#: ij1 set two lines earlier has advances of its own — so the right-hand figure is placed by
#: arithmetic rather than by measurement and drifts from the right edge as the count grows a
#: digit. Reproduced, not repaired (ADR 0005): `fonts` could answer the real advance here and
#: answering it would move the glyph by a pixel ij1 does not move it by.
ASSUMED_CHAR_WIDTH = 8

#: The window title, `:29`'s `super("Memory")`. **Not `Monitor Memory...`**: the row's label
#: and the window's title differ here, which is why the committed cell's `wins` column would
#: have said `Memory` had the window still been up.
WINDOW_TITLE = "Memory"

#: `:16`, `static MemoryMonitor instance` — held opaquely, exactly as
#: `line_width_adjuster.instance` is, and for its reason: what it is for is the test at `:30`,
#: whether a click raises a window or builds one. Cleared by `closed()` below, which is `:115`.
instance = None

#: What `ui/` installs so that this class can open its window — `line_width_adjuster
#: .show_listener`'s seam exactly, installed by `ui/main_window.MainWindow.__init__`, called
#: with no arguments and returning the window. No argument because `IJ_Props.txt` utilities06
#: is a bare class name and a click carries no initial state.
show_listener = None

#: Optional UI seam returning `(background_rgb, foreground_rgb)` for the active theme
#: (ADR 0002 — Layer A never imports `pyfiji.ui`). When unset (headless / classic light),
#: falls back to IJ1's white `(255, 255, 255)` background and black `(0, 0, 0)` ink so
#: light-mode pixels stay byte-for-byte identical.
theme_colors_listener = None


def _plot_colors() -> tuple[tuple[int, int, int], tuple[int, int, int]]:
    """Return `(bg_rgb, fg_rgb)` for the active theme; light/headless is white/black."""
    if theme_colors_listener is not None:
        pair = theme_colors_listener()
        if pair is not None:
            return pair
    theme_mod = sys.modules.get("pyfiji.ui.theme")
    if theme_mod is not None:
        current = getattr(theme_mod, "current_theme", None)
        if callable(current):
            spec = current()
            if getattr(spec, "name", "light") != "light":
                return spec.hist_plot_bg, spec.hist_plot_fg
    return (255, 255, 255), (0, 0, 0)


# ---------------------------------------------------------------------------
# R1's table — ADR 0018's #648 addendum, last clause
# ---------------------------------------------------------------------------

#: R1's first class: a fact that means the same thing on both runtimes, so it keeps ij1's
#: name and its place in the output. `name -> why`, five entries.
#:
#: Two of them are **substituted quantities** and say so: the substitution was made at
#: `IJ.current_memory` and `IJ.max_memory` long before this row, under the same reading R1
#: later wrote down, and this table cites those two functions rather than restating them.
KEPT = {
    "IJ.currentMemory": (
        "`:85`, the plotted series and the megabyte figure. ij1 means JVM heap in use "
        "(`totalMemory()-freeMemory()`) and `ij.current_memory` answers the process's "
        "resident set through Win32 `psapi`, which is the nearest thing that answers the "
        "question a teammate asks by clicking the status bar: how much is this using. The "
        "substitution is `ij.py:590`'s and predates R1 by 627 tickets."),
    "IJ.maxMemory": (
        "`:25`, the denominator of the `(x%)` term. ij1 reads the `-Xmx` in its launcher "
        "config and `ij.max_memory` answers the machine's physical memory, because CPython "
        "has no heap ceiling to read. **This is the entry R1's drop clause would reach on a "
        "literal reading, and it is kept for a measured reason**: `IJ.freeMemory` is already "
        "a built row through `ImageJ.mousePressed:407` and has printed `\" of N MB (x%)\"` "
        "against this same ceiling since #30, so dropping it here would leave two formatters "
        "of one quantity disagreeing about whether the quantity exists. `ij.py:647`."),
    "WindowManager.getImageCount": (
        "`:80`, the right-hand figure. The same fact under the same name on both runtimes, "
        "with nothing substituted: `window_manager.get_image_count` is "
        "`WindowManager.java:429-440` transcribed, three sources and all."),
    "Prefs.getGuiScale": (
        "`:12-14` and `:53`, the window's size and its font size. 1 on ADR 0001's install, "
        "which `ij1/gui.py` measured when it declined `GUI.scale` — so `250x90` and a 12 px "
        "font are what both runtimes compute and the multiplication lives in the citations "
        "above rather than in the code."),
    "RenderingHints.KEY_TEXT_ANTIALIASING": (
        "`:50`, `VALUE_TEXT_ANTIALIAS_ON` on the off-screen `Graphics2D`. "
        "`RasterPainter.set_text_antialias` is the same hint under the same name, and #629 "
        "measured that the greyscale rasteriser it selects is the one "
        "`fonts.glyph_pixels_grey` holds — 0 differing pixels of 1,658,880."),
}

#: R1's second class, and **it is empty by construction rather than by luck.** The rename
#: clause takes a Java *key* to a Python one (`java.version` -> `python.version`), and this
#: window prints no key names: a polyline, a megabyte figure and an image count. A fact with
#: no name in the output cannot carry a `python.` prefix, so every fact above is kept or
#: dropped and nothing can land here.
#:
#: Declared rather than omitted because R1's both-ends grading is over three classes, and an
#: absent third class would make the forward half unfalsifiable. `Threads` (#652) reports the
#: same emptiness from the other direction — there the names exist and mean the same thing.
RENAMED: dict[str, tuple[str, str]] = {}

#: R1's third class: a field or structure with **no analogue**, dropped from the output
#: rather than invented or refused. `name -> why`. R1's own text names `Thread.getPriority`
#: as its exemplar, and the first entry here is that exemplar's setter.
DROPPED = {
    "Thread.setPriority": (
        "`:62`, `Thread.currentThread().setPriority(Thread.MIN_PRIORITY)` — the class asking "
        "to be the last thing scheduled, because it wakes 20 times a second to draw 250 "
        "pixels. **Python exposes no thread priority portably**, which ADR 0009 declared as "
        "a divergence 622 tickets before R1 gave it a class, and a GUI-thread timer has no "
        "priority to set in any case. Nothing is substituted: the cost is that a PyFiji busy "
        "elsewhere pays the plot its ordinary share of the event loop where Fiji pays it the "
        "smallest share it can."),
    "System.gc": (
        "`ImageJ.mousePressed:405-406`, reached from `:59`'s `ic.addMouseListener(ij)` — ij1's "
        "own javadoc for this class is *\"Click on the plot to force the JVM to do garbage "
        "collection\"* (`:10`), so the gesture is the class's advertised feature and not an "
        "incidental listener. `gc.collect()` on a reference-counted interpreter is not that "
        "operation, and this is the one site where substituting it would be self-refuting: "
        "the next sample the plot takes would be **reporting the effect of a collection "
        "PyFiji had just invented**. Four modules already decline it for the general reason "
        "(`imagej.click_status`, `about_box`, `java_properties`, `new_image`); this entry is "
        "the specific one."),
}

#: Every runtime fact or structure `MemoryMonitor` asks for, in ij1's line order — the
#: enumeration R1's both-ends grading runs over, and `system_properties.PROPERTY_KEYS`'
#: counterpart. Forward: each name is in exactly one of the three classes. Backward: no class
#: holds a name this tuple does not.
RUNTIME_FACTS = (
    "Prefs.getGuiScale",                                           # :12-14
    "IJ.maxMemory",                                                # :25
    "RenderingHints.KEY_TEXT_ANTIALIASING",                        # :50
    "System.gc",                                                   # :59 -> ImageJ.java:405
    "Thread.setPriority",                                          # :62
    "WindowManager.getImageCount",                                 # :80
    "IJ.currentMemory",                                            # :85
)

#: The one divergence of **mechanism** this row declares, #646's third ruling for it. Prose
#: rather than a flag because nothing branches on it: the timer is simply what `ui/` builds,
#: and this constant is what a reader comparing the two files is owed. See the module
#: docstring for what is kept and what changes.
LOOP_DIVERGENCE = (
    "MemoryMonitor.java:63-69's `while (!done)` loop runs on the thread Executer handed the "
    "click, at Thread.MIN_PRIORITY, and does not return until close() sets done (:117). In "
    "PyFiji it is a repeating QTimer on the GUI thread at ij1's own 50 ms (#646, under "
    "ADR 0009), so executer.run returns and IJ.run keeps the synchronous contract ADR 0009 "
    "decision 1 gives it. The period, the order of updatePlot/addText/repaint, the frame "
    "counter and the exit through close() are all ij1's; the thread is not.")


def classify(name):
    """Which of R1's three classes `name` is in, or `None` if it is not a runtime fact here.

    `system_properties.printed_name`'s shape with the printing taken out, because there is
    no name in this window's output to print. Raises for a name in `RUNTIME_FACTS` and in no
    class, which is `printed_name`'s rule and its reason: a fact outside the three is a
    transcription error rather than an absent one.
    """
    if name in KEPT:
        return "kept"
    if name in RENAMED:
        return "renamed"
    if name in DROPPED:
        return "dropped"
    if name in RUNTIME_FACTS:
        raise KeyError(f"{name} is a runtime fact of MemoryMonitor with no R1 class")
    return None


# ---------------------------------------------------------------------------
# The class
# ---------------------------------------------------------------------------

class MemoryMonitor:
    """MemoryMonitor, MemoryMonitor.java:11-134. A `PlugInFrame`, one row, and the only
    class in `Plugins ▸ Utilities` whose click does not return in ij1.

    **One Java object becomes two Python ones**, and the split is `line_width_adjuster`'s
    with the halves swapped. There the `Runnable` loop moved to the window because both its
    wakers were widget events; here the *arithmetic* stays and the window owns an instance of
    this class, because `updatePlot` and `addText` are a ring buffer and two format strings
    and the only toolkit they touch is a `Graphics2D` that `raster_painter` already is.

    So `ui/memory_monitor.MemoryMonitorWindow` holds one of these and ticks it; `executer`
    builds a second one per click and reads only `run` off it. ij1 builds one object and
    abandons it on the `instance!=null` arm, so a constructed-and-unused `MemoryMonitor` is
    something ij1 does too — see `:30-33`.
    """

    def __init__(self):
        """`:17-26` and `:48-53` — the fields, the off-screen image and its `Graphics2D`.

        ij1's field initialisers run before the constructor body, so they are here in their
        own order; `:48-53` follows because that is where the constructor reaches it, four
        statements after `pack()` and one before `show()`.

        `createImage(width,height)` (`:48`) is `java.awt.Component`'s, which answers null
        before the peer exists — `pack()` at `:42` is what makes it non-null in ij1, and a
        `RasterPainter` allocates its own `(90, 250)` uint32 array with no peer to wait for.
        """
        self.frames = 0                                            # :19
        self.index = 0                                             # :21
        self.value = 0                                             # :22
        self.default_max = float(DEFAULT_MAX)                      # :23
        self.max = self.default_max                                # :24
        self.max_memory = max_memory()                             # :25
        self.done = False                                          # :26

        bg, _fg = _plot_colors()
        self.g = RasterPainter(WIDTH, HEIGHT)                      # :48-49
        self.g.set_text_antialias(True)                            # :50
        self.g.set_color(bg)                                       # :51
        self.g.fill_rect(0, 0, WIDTH, HEIGHT)                      # :52
        self.g.set_font(FONT_SIZE)                                 # :53

        #: `:61`, `mem = new double[width+1]` — **251 samples for a 250 px plot**, and the
        #: extra one is what `updatePlot`'s `index2 = index+1` skips over. See there.
        self.mem = [0.0] * (WIDTH + 1)                             # :61

    # -- the door, :28-70 --------------------------------------------------
    def run(self, arg):
        """The constructor, MemoryMonitor.java:28-70, entered as `Executer` enters it.

        A `run` method rather than an `__init__`, `frame_commands.Commands.run`'s reason: the
        door `executer` opens, and a refusal inside an object's initialisation is one a caller
        cannot catch as a row's answer. It keeps that shape now the row runs, because the
        reason is about where a *caller* stands.

        `arg` is never read; `IJ_Props.txt` utilities06 is a bare class name, so it is `""`.

        Two arms, `line_width_adjuster.LineWidthAdjuster.run`'s exactly: with a window up,
        raise it and return (`:30-33`); otherwise build one (`:34-70`). The second arm's
        statements are the window's — `WindowManager.addWindow`, the canvas, `pack`,
        `Prefs.getLocation`, `show()` and the loop — because every one of them is Qt's to
        make, and `:34`'s `instance = this` is the assignment below: ij1 stores the frame it
        **is**, and this stores the frame the listener made.
        """
        global instance

        if instance is not None:                                   # :30
            window_manager.to_front(instance)                      # :31
            return                                                 # :32
        if show_listener is None:
            raise RuntimeError(
                "MemoryMonitor.run has no way to open a window: "
                "memory_monitor.show_listener is unset. Install ui/main_window "
                "(the application does) or build a MemoryMonitorWindow directly "
                "(a test does).")
        instance = show_listener()                                 # :34-70

    # -- the two methods the loop calls, :72-110 ---------------------------
    def add_text(self):
        """`addText()`, MemoryMonitor.java:72-82 — the megabyte figure and the image count.

            double value2 = (double)value/1048576L;
            String s = IJ.d2s(value2,value2>50?0:2)+"MB";
            if (maxMemory>0L) {
                double percent = value*100/maxMemory;
                s += " ("+(percent<1.0?"<1":IJ.d2s(percent,0)) + "%)";
            }
            g.drawString(s, 2, 15);
            String images = ""+WindowManager.getImageCount();
            g.drawString(images, width-(5+images.length()*8), 15);

        **It is not `IJ.freeMemory`'s string**, which is the near miss this module has
        recorded since #321 and which R1's table above now turns on. `IJ.freeMemory`
        (`ij.py:682`) switches units at `10000*1024` bytes and prints `" of N MB (x%)"`;
        this prints `IJ.d2s(value/1048576, value>50?0:2)+"MB"` with a bare `" (x%)"` — two
        decimals under 50 MB and none above, where `freeMemory` has no decimal place at all.
        Two formatters for one quantity, and this is the second.

        **`value*100/maxMemory` is long arithmetic in Java**, so `percent` is a whole number
        before it is ever compared to `1.0`: the `<1.0` test can only fire on a true share
        under one percent and any fractional part is already gone. `//` reproduces it and `/`
        would not — `ij.free_memory`'s docstring is where that was first written down, and
        this is the second site it decides.

        **`value2>50` is tested on the megabytes and not on the bytes**, so the switch from
        two decimals to none happens at 52,428,800 bytes and not at 50,000,000. Transcribed
        as the comparison ij1 makes rather than as the threshold it implies.

        Returns the two strings and the second one's pen x, so that a test can grade the
        format without a raster and the window can draw them without re-deriving either.
        """
        value2 = self.value / 1048576                              # :73
        s = d2s(value2, 0 if value2 > 50 else 2) + "MB"            # :74
        if self.max_memory > 0:                                    # :75
            percent = self.value * 100 // self.max_memory          # :76
            s += " (" + ("<1" if percent < 1.0 else d2s(percent, 0)) + "%)"   # :77
        _bg, fg = _plot_colors()
        self.g.set_color(fg)
        self.g.draw_string(s, 2, TEXT_BASELINE)                    # :79
        images = str(WindowManager.get_image_count())              # :80
        images_x = WIDTH - (5 + len(images) * ASSUMED_CHAR_WIDTH)  # :81
        self.g.draw_string(images, images_x, TEXT_BASELINE)        # :81
        return s, images, images_x

    def update_plot(self):
        """`updatePlot()`, MemoryMonitor.java:84-110 — the ring buffer, the ceiling and the
        polyline, in ij1's statement order.

        Four things here are worth reading rather than skimming, and three of them are why
        this is transcribed instead of re-derived.

        **The sample is taken every call and *reported* every tenth** (`:86`,
        `if (frames%10==0) value = (long)used`). So the plot moves at 20 Hz and the number
        beside it changes at 2 Hz, which is a deliberate flicker fix and not a sampling
        error: `addText` reads `value`, never `used`.

        **The ceiling has three rules and they fight** (`:87`, `:94-95`). A sample above 86%
        of the current ceiling doubles it; then the whole buffer's maximum is scanned, and if
        that maximum is below `defaultMax` the ceiling is set to `2*defaultMax`, and if it is
        below `defaultMax/2` to `defaultMax`. The second and third run **after** the first and
        unconditionally, so on a process using under 10 MB the doubling at `:87` is undone on
        the same call it happened. Both `if`s are plain statements rather than an `else if`
        chain, which is what makes the third win over the second.

        **`index2 = index+1` skips a sample** (`:96`). `index` has already been advanced past
        the slot just written (`:88-89`), so the oldest sample is at `index` and the plot
        starts one further on. That is why `mem` is `width+1` long: 251 slots, 250 drawn, and
        the one skipped is the oldest. Reproduced because it is observable — the leftmost
        pixel of the plot is the second-oldest sample, every frame.

        **`(int)(mem[index2]*scale)` truncates toward zero** where Python's `//` floors. Every
        sample is non-negative so the two agree here, and `int()` is used rather than `//` so
        that the one case they differ in is a transcription of Java's cast and not of its
        division.

        Returns the polyline as `((x, y), …)`, 250 points, so that a test can grade the
        geometry without reading pixels back out of a raster.
        """
        used = float(current_memory())                             # :85
        if self.frames % 10 == 0:                                  # :86
            self.value = int(used)
        if used > 0.86 * self.max:                                 # :87
            self.max *= 2.0
        self.mem[self.index] = used                                # :88
        self.index += 1                                            # :88
        if self.index == len(self.mem):                            # :89
            self.index = 0
        maxmax = 0.0                                               # :90
        for sample in self.mem:                                    # :91-93
            if sample > maxmax:
                maxmax = sample
        if maxmax < self.default_max:                              # :94
            self.max = self.default_max * 2
        if maxmax < self.default_max / 2:                          # :95
            self.max = self.default_max
        index2 = self.index + 1                                    # :96
        if index2 == len(self.mem):                                # :97
            index2 = 0
        bg, fg = _plot_colors()
        self.g.set_color(bg)                                       # :98
        self.g.fill_rect(0, 0, WIDTH, HEIGHT)                      # :99
        self.g.set_color(fg)                                       # :100
        scale = HEIGHT / self.max                                  # :101
        x1 = 0                                                     # :102
        y1 = HEIGHT - int(self.mem[index2] * scale)                # :103
        points = [(x1, y1)]
        for x2 in range(1, WIDTH):                                 # :104
            index2 += 1                                            # :105
            if index2 == len(self.mem):                            # :106
                index2 = 0
            y2 = HEIGHT - int(self.mem[index2] * scale)            # :107
            self.g.draw_line(x1, y1, x2, y2)                       # :108
            x1, y1 = x2, y2                                        # :109
            points.append((x1, y1))
        return tuple(points)

    def tick(self):
        """One pass of `:64-68`, in ij1's order, without `:67`'s `IJ.wait`.

        `updatePlot(); addText(); ic.repaint(); IJ.wait(50); frames++;` — the first two are
        here, the repaint is the caller's because it is a widget's, and the wait is the
        timer's interval. `frames++` is here because `updatePlot:86` reads it and nothing
        else does, so a counter left to the caller would put ij1's sampling rule on the far
        side of the seam.

        `:63`'s `while (!done)` is the timer's own repetition; `done` is still the flag that
        ends it, and `closed()` below is what sets it.
        """
        plot = self.update_plot()                                  # :64
        text = self.add_text()                                     # :65
        self.frames += 1                                           # :68
        return plot, text

    def wait(self):
        """`:67`, `IJ.wait(50)` — kept as a statement because it is one.

        The timer's interval is `LOOP_WAIT_MS` and this is never called by the window, so it
        exists for the reader and for `IJ.waits`: a test driving the loop by hand runs ij1's
        five statements including this one, and `ij.Ij.wait` records the call. Named rather
        than dropped because a transcription that silently loses ij1's only `IJ.` call in the
        loop would make `IJ.waits` evidence of something it is not.
        """
        IJ.wait(LOOP_WAIT_MS)                                      # :67


def closed():
    """`close()`'s three statements that are not the window's, MemoryMonitor.java:113-118.

        super.close();
        instance = null;
        Prefs.saveLocation(LOC_KEY, getLocation());
        done = true;

    `super.close()` is `ui/plug_in_frame.PlugInFrame.close` and `saveLocation` needs the
    window's own position, so both are `ui/memory_monitor`'s; `instance = null` is this
    module's static and is here. `done` belongs to the object rather than the module, so the
    window sets it on its monitor — `line_width_adjuster.closed()`'s division exactly.

    **Clearing `instance` is load-bearing and silent when forgotten.** Without it a click
    after the user shut the window takes `run`'s `:30` arm and raises a hidden widget, which
    is the silent row ADR 0018 §5 refuses to have and the failure `ui/command_finder` was
    given `frame = None` to avoid.
    """
    global instance

    instance = None                                                # :115


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers, and it is on **two** paths — `Plugins ▸ Utilities` and
#: the image popup (`command-effects.tsv:394`'s `paths` column). One label, two rows.
#:
#: `MENU_ROWS` and not `MENU_GAPS` as of [#657](https://github.com/aseeber/PyFiji/issues/657),
#: which is the whole of the landing in the registry: the walk reads this name instead of
#: that one and `command_survey.classify_row` answers `runs`. **No `BUILT_LABELS`**, which
#: `executer.ROW_DECLARATIONS` requires only of a module whose `MENU_ROWS` holds more than one
#: label.
MENU_ROWS = {
    "Monitor Memory...": "",                          # IJ_Props.txt utilities06
}

#: The class those labels run — `executer.ROW_DECLARATIONS`' second name.
MENU_COMMAND = MemoryMonitor
