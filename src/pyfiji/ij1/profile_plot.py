"""TRANSCRIPTION — ij/gui/ProfilePlot.java, the two static fields and their three accessors.

**This is not the class, and the class is a declared mechanism.**
`command_survey.MECHANISM_NAMES` has carried `ij.gui.ProfilePlot` since
[#290](https://github.com/aseeber/PyFiji/issues/290), where `Analyze ▸ Gels`' plot rows named
it, and `mechanism_reach.SITES` points at the two members those rows reach —
`ProfilePlot.<init>` (`:37,46`) and `getProfile` (`:149-151`).
[#325](https://github.com/aseeber/PyFiji/issues/325) adds a fourth row on the same name,
`Analyze ▸ Plot Profile` — ~~*a fourth*~~ **a second since
[#509](https://github.com/aseeber/PyFiji/issues/509)**, which found that the three rows #290
named it for reach neither of those two sites: `GelAnalyzer.java:124-127` returns on the
no-first-lane guard above every arm that constructs a `ProfilePlot`, so `mechanism_reach.SITES`
was pointing at members no Gels row arrives at. The name is still carried and is still owed —
`Plot Profile` and `Plot XY Profile` are behind it — but it has been owed by two labels rather
than five for as long as the guard has been there. And **neither site is transcribed here**:
what is here is the pair of
`private static double`s the class keeps for its y-axis, because a *different* row writes them
from a *different* submenu and that row can be read without the plotter.

    fixedMin   :18   set by ProfilePlot.setMinAndMax  (:168-172)
    fixedMax   :19   read by getFixedMin/getFixedMax  (:175-182)

`Edit ▸ Options ▸ Plots...` — `Profiler.doOptions` — reads both at `:47-48` to fill *Minimum Y*
and *Maximum Y*, and writes both back at `:108`. That is the whole of this module's reason to
exist, and it is `plot_window.py`'s reason one class over: the setting and its reader are
different rows' work, so the state goes where ij1 declares it and the mechanism keeps its name.

WHAT (0, 0) MEANS, AND WHY IT IS NOT A DEFAULT
==============================================
`getFixedMin`'s javadoc says *"Auto-scaling is used if min=max=0"*, so the pair is a **sentinel
and not a range**: zero-to-zero is off, anything else is a fixed axis. `Profiler.doOptions`
carries that convention in three statements a reader would otherwise take for arithmetic —
`:49` derives *Fixed y-axis scale*'s tick from `ymin!=0.0 || ymax!=0.0` rather than storing it,
`:98` turns the box back on when the user typed a limit without ticking it, and `:100-102`
zeroes both when it is off. There is no fourth field; the checkbox is the two numbers.

**No preference site in either direction.** Both are plain statics with no load line and no
save line, so every launch of ij1 starts auto-scaled — which is worth stating because
`PlotWindow.savePreferences` looks like it persists them: `:779-780` reads both into locals
named `min` and `max` and then never mentions either again (the word it builds at `:784-786`
has one bit in it and it is `INTERPOLATE`). Two dead locals are the whole residue of whatever
used to write them. `prefs.PLOT_OPTIONS`' note has the rest of that key's arithmetic.

`IJ.register(ProfilePlot.class)` at `:171` is not transcribed: it is ij1's class-unloading
guard (`IJ.java`'s `classes` vector, so a plugin class that owns statics is not garbage
collected between runs), and Python module state has no equivalent problem to guard against.
"""
from __future__ import annotations

#: `ProfilePlot.MIN_WIDTH` / `ASPECT_RATIO`, `ProfilePlot.java:14-15` — package-private, and
#: read by exactly one method: `getPlotSize` (`:93-108`), which is inside the mechanism and
#: is not transcribed here. Declared anyway, for `profiler.MIN_FRAMEWIDTH`'s reason — a later
#: reader finding them absent would have to guess whether that was a reading or an
#: oversight, and the aspect ratio in particular is the sort of number a re-derivation
#: would invent.
MIN_WIDTH = 350
ASPECT_RATIO = 0.5

#: `ProfilePlot.fixedMin` / `fixedMax`, `:18-19`. `private static double`, declared — so
#: `0.0`, which is `getFixedMin`'s documented *auto-scale* sentinel and not a limit.
#:
#: Module-level rather than lazy, unlike `plot_window`'s four: there is no preference behind
#: them, so nothing here can be served too early and `prefs.PrefsLoadedTooLate` has nothing
#: to say about it.
_fixed_min: float = 0.0
_fixed_max: float = 0.0


def set_min_and_max(min_value: float, max_value: float) -> None:
    """`ProfilePlot.setMinAndMax`, ProfilePlot.java:168-172.

        public static void setMinAndMax(double min, double max) {
            fixedMin = min;
            fixedMax = max;
            IJ.register(ProfilePlot.class);
        }

    **No validation of any kind** — not a `min<=max` test, not a NaN test. The ordering is
    imposed by the *caller*: `Profiler.doOptions:103-107` swaps them when `ymin>ymax`, so a
    macro or plugin reaching this method directly can leave the pair inverted and nothing
    here will say so. Transcribed as the plain pair of assignments it is; `IJ.register` is
    the module docstring's named absence.
    """
    global _fixed_min, _fixed_max
    _fixed_min = min_value                                      # :169
    _fixed_max = max_value                                      # :170


def get_fixed_min() -> float:
    """`ProfilePlot.getFixedMin`, ProfilePlot.java:175-177."""
    return _fixed_min


def get_fixed_max() -> float:
    """`ProfilePlot.getFixedMax`, ProfilePlot.java:180-182."""
    return _fixed_max


def reset() -> None:
    """Not ij1's — `plot_window.reset`'s contract: a class loaded once has no reset and
    tests need one, and these two outlive the row that wrote them exactly the way
    [#222](https://github.com/aseeber/PyFiji/issues/222) is about — a test that drove
    `Plots...` would hand the next one a fixed axis.

    **A cancel is not one of the ways that happens**, and it is worth saying because
    `setMinAndMax` looks like a late write — `:108` is the last assignment in the method,
    thirty-five lines past `showDialog` — but `wasCanceled` returns at `:74-75`, so *every*
    write in `doOptions` is behind that guard and a cancelled row leaves nothing at all.
    """
    global _fixed_min, _fixed_max
    _fixed_min = 0.0
    _fixed_max = 0.0
