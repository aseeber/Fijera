"""TRANSCRIPTION — ij/gui/PlotWindow.java, its ten static fields and nothing that draws.

`PlotWindow` is 929 lines and an `ImageWindow` subclass with two popup menus, a background
plotting thread and a clipboard owner. **None of that is here and none of it is wanted by
either row [#325](https://github.com/aseeber/PyFiji/issues/325) answers.** What both rows
reach is the top of the file: ten static fields declared at `:44-64`, a static initialiser
that reads three preferences (`:105-115`), and the `defaultFontSize` accessor pair
(`:920-927`). `Edit ▸ Options ▸ Plots...` reads seven of the ten to fill its dialog and writes
back the same seven; `Analyze ▸ Plot Profile` reaches `interpolate` at depth 2 through
`ProfilePlot.getStraightLineProfile:185`, which `docs/wayfinder/static-writers.tsv` row 13
already records.

So this module is the class's **preference state**, split off from the class's window the way
`options.py` splits a setting from its reader: *"writing the value ij1 writes is the row's job,
and having a reader for it is the other row's job."* The window is the mechanism
`Analyze ▸ Plot Profile` waits on and is named there, not here.

WHAT A RESTART KEEPS, WHICH IS THREE OF THE TEN
===============================================
Reading the ten fields against the two `pp.*` sites — the initialiser and
`savePreferences` (`:778-787`) — prices every one of them:

    plotWidth        pp.width      read :108, written :781    round-trips
    plotHeight       pp.height     read :109, written :782    round-trips
    defaultFontSize  pp.fontsize   read :52,  written :783    round-trips
    autoClose        pp.options    read :107, written NEVER   read from a bit nothing writes
    interpolate      pp.options    read NEVER, written :785   written to a bit nothing reads
    listValues       pp.options    read NEVER, written NEVER  a session variable
    noTicks          pp.options    read NEVER, written NEVER  a session variable
    noGridLines      pp.options    read NEVER, written NEVER  a session variable, and no
                                                              widget on the dialog either:
                                                              `Profiler.java:58` is its
                                                              checkbox, commented out
    saveXValues      --            no site at all             declared `true`, `:44`
    fontSize         --            no site at all             `= defaultFontSize` once, `:58`

`prefs.PLOT_OPTIONS`' note carries the arithmetic of the middle five; the short form is that
`pp.options` has six named bits, the initialiser masks one out and `savePreferences` writes a
different one, so the key round-trips and no *setting* does.

The dialog's other four settings are not this class's fields at all —
`ProfilePlot.fixedMin`/`fixedMax` in `ij1/profile_plot.py`, and `Prefs.verticalProfile` /
`Prefs.autoLivePlots` in `prefs.py` under `disable_undo`'s rule. Neither pair has a
preference site, so **eleven of the twelve widgets on that dialog write something and three
of them survive a restart.**

THE ONE GUARD THAT IS AN ABSENCE
================================
`:110-114` re-defaults both dimensions when `plotWidth>screen.width && plotHeight>screen.height`,
off `IJ.getScreenSize()`. PyFiji has no transcription of that — nothing in `ij1/ij.py` asks
the desktop for its size — so the guard is named rather than reproduced and
`prefs.PLOT_WIDTH`'s note carries the consequence. It is an `&&`, so it takes a file whose
*both* dimensions exceed the monitor to reach; the shipped defaults cannot.
"""
from __future__ import annotations

from pyfiji.ij1 import prefs
from pyfiji.ij1.shortfall import NotTranscribed as _NotTranscribed

#: `PlotWindow.WIDTH` / `HEIGHT` / `FONT_SIZE`, `PlotWindow.java:24-26`. Also the defaults
#: the three `Prefs.getInt` calls pass, which is why they are `prefs.PLOT_*`' defaults too —
#: stated in both places because ij1 states them in both places, and a reader of either
#: should not have to find the other.
WIDTH = 600
HEIGHT = 340
FONT_SIZE = 14

#: `PlotWindow.java:67-72`, the six bits of `pp.options`.
#:
#: **Plain integers and not `prefs.Bit`**, which is a hazard avoided rather than a style
#: choice: `prefs.bit()` decides which options word to mask by asking whether the `Bit` is in
#: `OPTIONS2_BITS`, so a `Bit` declared here would be masked against `prefs.options` and
#: answer with somebody else's flag. These belong to this class — `private static final` at
#: `:66-72` — and `prefs.PLOT_OPTIONS`' note says the rest.
SAVE_X_VALUES = 1
AUTO_CLOSE = 2
LIST_VALUES = 4
INTERPOLATE = 8
NO_GRID_LINES = 16
NO_TICKS = 32

#: `PlotWindow.saveXValues`, `:44` — declared `true`, and one of the three fields with no
#: `pp.*` site in either direction. Five readers (`:664`, `:676`, `:702`, `:737`, `:741`),
#: every one of them inside the window: it is the `writeFirstXColumn` argument to
#: `Plot.getResultsTable`, so it decides a column of a table `List Values` and
#: `Save Values...` build. Nothing on the `Plots...` dialog touches it.
save_x_values: bool = True

#: `PlotWindow.autoClose`, `:46` — declared `false`, and `:107` reads it back out of
#: `pp.options`' `AUTO_CLOSE` bit at class load. `_load` below is that read, so this is
#: private and reached through `get_auto_close()`: the four lazy fields and this one all
#: answer *unread* as `None` and a bare `plot_window.auto_close` of `None` would read as
#: false wherever ij1's reads as false for a different reason.
_auto_close: bool | None = None

#: `PlotWindow.listValues`, `:48`; `PlotWindow.noGridLines`, `:61`; `PlotWindow.noTicks`,
#: `:64`. Three declared `false` with no load line at all, so ij1's own declaration is the
#: whole of their value on every launch.
list_values: bool = False
no_ticks: bool = False
no_grid_lines: bool = False

#: `PlotWindow.interpolate`, `:50` — **declared `true`**, which makes it the one field of the
#: ten whose declaration is not the falsy default, and the one `Edit ▸ Options ▸ Plots...`
#: was measured moving: `docs/wayfinder/static-writers.tsv` row 13 records
#: `Profiler.java:96` writing `false` over it under the reference's macro arm.
interpolate: bool = True

#: `PlotWindow.plotWidth` / `plotHeight` / `fontSize` / `defaultFontSize`, `:52-58`.
#: `None` until first asked, which is `animator._animation_rate`'s shape and for its reason:
#: ij1 reads these in a static initialiser and a Python module body runs at import, so a
#: read here would serve a preference before `prefs.load` could be called and
#: `prefs.PrefsLoadedTooLate` is what says so.
#:
#: **`fontSize` is a fourth field and not a synonym** (`:58`, `fontSize = defaultFontSize`):
#: it is the size a plot actually draws with and `Plot.setFont` overwrites it per plot, while
#: `defaultFontSize` is what the dialog edits. They are equal at class load and this module
#: keeps them separate because ij1 does.
_plot_width: int | None = None
_plot_height: int | None = None
_default_font_size: int | None = None
_font_size: int | None = None


def _load() -> None:
    """The static initialiser, `PlotWindow.java:105-115`, deferred to first ask.

    Three reads and one guard, in ij1's own order — except that `pp.fontsize` is a *field*
    initialiser at `:52` rather than a line in this block, so ij1 runs it first and its
    position here is the class-load order rather than the block's. `prefs.PLOT_FONT_SIZE`'s
    note is where that is recorded.

    **`:110-114` is not here** and the module docstring says why: it wants
    `IJ.getScreenSize()`. Omitted rather than approximated with a constant, because a screen
    size this repo invented would be a guard that fires on somebody else's monitor.
    """
    global _auto_close, _plot_width, _plot_height, _default_font_size, _font_size
    _default_font_size = prefs.get(prefs.PLOT_FONT_SIZE)         # :52
    options = prefs.get(prefs.PLOT_OPTIONS)                      # :106
    _auto_close = (options & AUTO_CLOSE) != 0                    # :107
    _plot_width = prefs.get(prefs.PLOT_WIDTH)                    # :108
    _plot_height = prefs.get(prefs.PLOT_HEIGHT)                  # :109
    # :110-114 — the screen-size guard, a named absence.
    _font_size = _default_font_size                              # :58


def _loaded() -> None:
    """`_load` once. Every accessor below goes through this, so the four fields and
    `auto_close` cannot disagree about which launch they came from."""
    if _plot_width is None:
        _load()


def plot_width() -> int:
    """`PlotWindow.plotWidth`, `:54` — the field, after the initialiser."""
    _loaded()
    return _plot_width


def plot_height() -> int:
    """`PlotWindow.plotHeight`, `:56`."""
    _loaded()
    return _plot_height


def font_size() -> int:
    """`PlotWindow.fontSize`, `:58` — what a plot draws with, not what the dialog edits."""
    _loaded()
    return _font_size


def get_default_font_size() -> int:
    """`PlotWindow.getDefaultFontSize`, `:925-927`."""
    _loaded()
    return _default_font_size


def set_default_font_size(size: int) -> None:
    """`PlotWindow.setDefaultFontSize`, `:920-923`.

        public static void setDefaultFontSize(int size) {
            if (size < 9) size = 9;
            defaultFontSize = size;
        }

    **A floor of 9 and no ceiling**, and the floor is silent — a dialog that asked for 4 gets
    9 back with nothing said, which is `Profiler.doOptions`' `MIN_FRAMEWIDTH` clamp two
    statements over and the same shape. `fontSize` is *not* updated (`:58` runs once at class
    load), so a session that edits the default and then plots draws with the old size until
    the class reloads — transcribed as ij1 wrote it.
    """
    _loaded()
    global _default_font_size
    if size < 9:                                                 # :921
        size = 9
    _default_font_size = size                                    # :922


def get_auto_close() -> bool:
    """`PlotWindow.autoClose`, `:46` — the field, after `:107` has read its bit."""
    _loaded()
    return _auto_close


#: The three writers `Edit ▸ Options ▸ Plots...` needs, added by
#: [#502](https://github.com/aseeber/PyFiji/issues/502) when `Profiler.doOptions:81-88`
#: became reachable. **ij1 has no setters for these** — `Profiler` assigns the public statics
#: directly (`PlotWindow.plotWidth = w`) — so these three are PyFiji's, and they exist for
#: one reason: the fields are private here because they are lazy, and a caller writing
#: `_plot_width` without the load would satisfy `_loaded`'s `is None` test and strand
#: `_plot_height`, `_default_font_size` and `_auto_close` *unread for the life of the
#: process*. `set_default_font_size` above already had to call `_loaded()` for the same
#: reason and is the shape these follow. The one thing they must not do is clamp: ij1's
#: floor of 9 is `setDefaultFontSize`'s own and `Profiler`'s `MIN_FRAMEWIDTH` clamp belongs
#: to the caller, so a setter that defended itself here would apply a rule twice.
def set_plot_width(width: int) -> None:
    """`PlotWindow.plotWidth = w` — `Profiler.java:81`. See the note above."""
    _loaded()
    global _plot_width
    _plot_width = width


def set_plot_height(height: int) -> None:
    """`PlotWindow.plotHeight = h` — `Profiler.java:82`. See the note above."""
    _loaded()
    global _plot_height
    _plot_height = height


def set_auto_close(state: bool) -> None:
    """`PlotWindow.autoClose = ...` — `Profiler.java:87`. See the note above.

    The field is a *bit* of `prefs.PLOT_OPTIONS` on the way in (`:107`) and a plain boolean
    on the way out: ij1 writes the static and `Prefs.savePreferences` re-packs the bit at
    shutdown, which PyFiji does not do and `prefs`' own docstring names.
    """
    _loaded()
    global _auto_close
    _auto_close = state


def reset() -> None:
    """Not ij1's. A class loaded once has no reset and tests need one.

    `animator.reset`'s contract: every static this module owns goes back to the value a
    fresh class load would give it, which for the four lazy fields is `None` — *unread* —
    rather than the declaration, so the next ask re-reads the preferences a test has just
    written. The five eager fields go back to their declarations at `:43-64`.
    """
    global _auto_close, list_values, no_ticks, no_grid_lines, interpolate, save_x_values
    global _plot_width, _plot_height, _default_font_size, _font_size
    save_x_values = True
    _auto_close = None
    list_values = False
    no_ticks = False
    no_grid_lines = False
    interpolate = True
    _plot_width = _plot_height = _default_font_size = _font_size = None


# ---------------------------------------------------------------------------
# The window, as far as showing one goes (#570)
# ---------------------------------------------------------------------------
#: `PlotWindow.draw:224-290`'s bottom panel, as the five labels it adds in order. A census
#: and not a widget: `ij1/` builds no widgets, and what the port owes the reader is which
#: five are missing from the frame it does open. `Live` is added only when the plot has a
#: `PlotMaker` (`:249-253`) — `Analyze ▸ Plot Profile` sets one at `Profiler.run:24`, so a
#: profile plot's row is all five and a plot made by a macro is four.
BUTTON_LABELS = (" List ", "Data >>", "More " + "»", "Live", "")

NOT_TRANSCRIBED = {
    "window": (
        "ij.gui.PlotWindow's own frame -- draw:224-290's five-widget bottom panel, the two "
        "popup menus behind Data >> and More " + "»"
        " (:294-360), the background plotting thread run:640-690 and the clipboard owner. "
        "929 lines of ImageWindow subclass, of which a click on any of the three profile "
        "rows needs only the frame: the plot has already drawn itself and the panel adds no "
        "pixel to it"),
}


class PlotWindow:
    """`PlotWindow(Plot)`, `PlotWindow.java:148-153` — the fields, not the frame.

    **There is no `HistogramWindow` exemption on this path.** `ImageWindow.java:146` sends a
    window built with no ImageJ instance to the batch table only when it `instanceof
    HistogramWindow`, so a `PlotWindow` shows on every click, and this port's analogue is
    that `open_window` goes through `image_plus.show_listener` rather than through a
    `show_listener` of its own.

    What that costs is named rather than hidden: the frame PyFiji opens is an ordinary
    `ImageWindow`'s, so `img.win`'s **height** is short by the bottom panel's
    — `command-effects.tsv:357` records `722x493` for an image 696x405, where an
    `ImageWindow` round this image is 44 px shorter. The *pixels* are unaffected, which is
    why the committed cell reproduces and the window key does not; `BUTTON_LABELS` above is
    the census of what is missing and `NOT_TRANSCRIBED["window"]` is the sentence.
    """

    def __init__(self, plot):
        self.plot = plot                                      # :151
        self.imp = plot.get_image_plus()                      # :149
        #: `:146`'s `PlotCanvas`, which `setPlot` hands the plot to so that a drag can
        #: re-range it. Held as the plot itself here, because nothing in `ij1/` asks a
        #: canvas anything a plot cannot answer and `ui/` owns the real one.
        self.canvas = plot

    def button_labels(self):
        """`draw:228-253` — the five, or the four a plot with no `PlotMaker` gets."""
        labels = [BUTTON_LABELS[0], BUTTON_LABELS[1], BUTTON_LABELS[2]]
        if self.plot.plot_maker is not None:                  # :249-253
            labels.append(BUTTON_LABELS[3])
        return tuple(labels)

    def _refuse_buttons(self):
        """Every one of them, by the one name they share."""
        raise _NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED['window']} yet")


def open_window(plot):
    """`new PlotWindow(plot)` — `Plot.show:1660`, and the frame comes from `ImagePlus.show`.

    ij1 reaches the screen through `ImageWindow`'s constructor (`:152`'s `show()`); this
    port reaches it through `image_plus.show_listener`, which is the one door `ij1/` has and
    which `ImagePlus.show` is already written against. So a plot window is an image window
    with five named absences on it rather than a second seam `ui/` would have to install —
    and `tools/command_survey.py` installs that listener already, which is what lets this
    row be driven at all.
    """
    window = PlotWindow(plot)                                 # :148-153
    window.imp.show()                                         # ImageWindow.java:152
    return window
