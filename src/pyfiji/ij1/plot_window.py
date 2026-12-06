"""TRANSCRIPTION — ij/gui/PlotWindow.java, static preferences and interactive window model.

`PlotWindow` is 929 lines (`ImageWindow` subclass with bottom button row, Data >> and
More >> popup menus, live plotting listener/thread, clipboard copy, list values, and text
save). `ij1/` holds the preference state, window model, data export, live-plot wiring,
and menu/action dispatch without importing Qt (ADR 0002); `ui/plot_window.py` holds the
Qt `PlotWindowWidget` / `PlotWindow` frame and installs `show_listener` and
`copy_text_listener`.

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

import math

from pyfiji.ij1 import prefs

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
    global copy_text_listener
    save_x_values = True
    _auto_close = None
    list_values = False
    no_ticks = False
    no_grid_lines = False
    interpolate = True
    _plot_width = _plot_height = _default_font_size = _font_size = None
    copy_text_listener = None


# ---------------------------------------------------------------------------
# The window, bottom panel, menus, and interactive actions (`PlotWindow.java`)
# ---------------------------------------------------------------------------
#: `PlotWindow.draw:224-290`'s bottom panel, as the five labels it adds in order.
#: `Live` is added only when the plot has a `PlotMaker` (`:238-242`).
BUTTON_LABELS = (" List ", "Data >>", "More " + "»", "Live", "")

DATA_MENU_ITEMS = (
    "Save Data...",
    "Copy 1st Data Set",
    "Copy All Data",
    "List (Simple Headings)",
    "Add from Table...",
    "Add from Plot...",
    "Add Fit...",
)

MORE_MENU_ITEMS = (
    "Set Range...",
    "Previous Range",
    "Reset Range",
    "Set Range to Fit All",
    "Zoom to Selection",
    "Axis Options...",
    "Legend...",
    "Contents Style...",
    "Use Template...",
    "Reset Format",
    "Freeze Plot",
    "High-Resolution Plot...",
    "Plot Defaults...",
)

#: Optional UI seam `(window) -> widget_or_window` installed by `ui/plot_window`.
#: When `None`, `open_window(plot)` routes solely through `window.imp.show()`
#: (`image_plus.show_listener`), preserving full headless and committed-cell compatibility.
show_listener = None

#: Callback `(text: str) -> None` installed by `ui/plot_window` to mirror copied text
#: onto the Qt clipboard. Headless runs leave it `None` and inspect `window.last_copied_text`
#: or `clipboard._text_clipboard`.
copy_text_listener = None

#: All interactive controls and dialogs on `PlotWindow` are wired (`Plot.makeHighResolution`
#: remains refused on `Plot` under `#18`).
NOT_TRANSCRIBED: dict[str, str] = {}


def _build_results_table(plot_obj, write_first_x_column: bool, use_labels: bool):
    """Build a `ResultsTable` from `plot_obj` via `plot.get_results_table` or `Plot.java:3852-3913`."""
    if hasattr(plot_obj, "get_results_table"):
        try:
            return plot_obj.get_results_table(write_first_x_column, use_labels)
        except TypeError:
            return plot_obj.get_results_table(write_first_x_column)
    from pyfiji.ij1.macro_builtins_fit_plot import _get_plot_results_table

    return _get_plot_results_table(
        plot_obj, write_first_x_column=write_first_x_column, use_labels=use_labels
    )


def _plot_precision(values) -> int:
    """Delegate to `plot.get_precision` if present, else `Plot.getPrecision` (`:3990-4015`)."""
    from pyfiji.ij1.macro_builtins_fit_plot import _get_precision

    return _get_precision(values)


class PlotWindow:
    """`PlotWindow(Plot)`, `PlotWindow.java:148-929` — model, data export, live plot, and menus."""

    def __init__(self, plot):
        self.plot = plot                                      # :148 / :151
        self.imp = plot.get_image_plus()                      # :146 / :149
        #: `:147` — `PlotCanvas` holds a reference to the plot; kept as the plot itself
        #: in `ij1/` while `ui/` wraps the widget panel.
        self.canvas = plot
        self.ui_window = None
        self.user_status_text: str | None = None
        self.last_status_text: str = ""
        self.last_copied_text: str | None = None
        self.live_plot: bool = False
        self.live_state_listener = None
        self.status_listener = None
        self._live_plot_listener = None

    def button_labels(self):
        """`draw:228-242` — the three always-present buttons plus `Live` when `plot_maker` is set."""
        labels = [BUTTON_LABELS[0], BUTTON_LABELS[1], BUTTON_LABELS[2]]
        if self.plot is not None and getattr(self.plot, "plot_maker", None) is not None:  # :238-242
            labels.append(BUTTON_LABELS[3])
        return tuple(labels)

    def show_status(self, text: str | None) -> None:
        """`PlotWindow.showStatus(String)`, `PlotWindow.java:329-333`."""
        self.user_status_text = text                          # :330
        rendered = "" if text is None else str(text)
        self.last_status_text = rendered
        if self.status_listener is not None:                  # :331-332
            self.status_listener(rendered)

    def _descale_x(self, x: int) -> float:
        """`Plot.descaleX(int)`, `Plot.java:1796-1801`."""
        p = self.plot
        if hasattr(p, "descale_x"):
            return float(p.descale_x(x))
        if p.x_min == p.x_max:                                # :1797
            return float(p.x_min)
        xv = (x - p.x_base_pxl) / p.x_scale + p.x_min         # :1798
        if p.log_x_axis:                                      # :1799
            xv = math.pow(10.0, xv)
        return float(xv)

    def _descale_y(self, y: int) -> float:
        """`Plot.descaleY(int)`, `Plot.java:1805-1810`."""
        p = self.plot
        if hasattr(p, "descale_y"):
            return float(p.descale_y(y))
        if p.y_min == p.y_max:                                # :1806
            return float(p.y_min)
        yv = (p.y_base_pxl - y) / p.y_scale + p.y_min         # :1807
        if p.log_y_axis:                                      # :1808
            yv = math.pow(10.0, yv)
        return float(yv)

    def get_coordinates(self, x: int, y: int) -> str:
        """`Plot.getCoordinates(int, int)`, `Plot.java:3725-3762`."""
        p = self.plot
        if p is None or p.frame is None:                      # :3726
            return ""
        if hasattr(p, "get_coordinates"):
            return p.get_coordinates(x, y)
        from pyfiji.ij1 import plot as plot_mod
        from pyfiji.ij1.ij import d2s

        fx, fy, fw, fh = p.frame
        if not (fx <= x < fx + fw and fy <= y < fy + fh):     # :3728
            return ""
        xv = self._descale_x(x)                               # :3730
        yv = self._descale_y(y)                               # :3731
        y_is_value = False                                    # :3732
        xy_count = 0
        has_arrows = False
        for obj in p.all_plot_objects:
            if obj.type == plot_mod.PlotObject.ARROWS:
                has_arrows = True
                break
            if obj.type == plot_mod.PlotObject.XY_DATA:
                xy_count += 1
        if not has_arrows and xy_count <= 1:                  # :3733
            main_obj = p._get_main_curve_object()             # :3734
            if (main_obj is not None and main_obj.x_values is not None
                    and main_obj.y_values is not None):       # :3735
                n = min(len(main_obj.x_values), len(main_obj.y_values))
                if n > 0:
                    best_dx = float("inf")
                    x_best = 0.0
                    y_best = 0.0
                    for i in range(n):                        # :3738-3745
                        xp = float(main_obj.x_values[i])
                        dx = abs(xp - xv)
                        if dx < best_dx:
                            best_dx = dx
                            x_best = xp
                            y_best = float(main_obj.y_values[i])
                    if abs(p.scale_x_to_pxl(x_best) - x) < 50:  # :3746
                        xv = x_best                           # :3747
                        yv = y_best                           # :3748
                        y_is_value = True                     # :3749
        if math.isnan(xv):                                    # :3753
            return ""
        sig_x = -2 if p.log_x_axis else plot_mod.get_digits(
            xv, 0.001 * (p.x_max - p.x_min), 6, 0
        )                                                     # :3754
        text = "X=" + d2s(xv, sig_x) + ", Y"                  # :3755
        if y_is_value:                                        # :3756
            text += "(X)"
        sig_y = -2 if p.log_y_axis else plot_mod.get_digits(
            yv, 0.001 * (p.y_max - p.y_min), 6, 0
        )                                                     # :3757
        text += "=" + d2s(yv, sig_y)                          # :3758
        return text

    def mouse_moved(self, x: int, y: int) -> str:
        """`PlotWindow.mouseMoved(int, int)`, `PlotWindow.java:486-533` — coordinate/status readout."""
        if self.plot is None:                                 # :488
            return ""
        status_text = self.user_status_text                   # :529-530
        if status_text is None:
            status_text = self.get_coordinates(x, y)
        self.last_status_text = status_text
        if self.status_listener is not None:                  # :531-532
            self.status_listener(status_text)
        return status_text

    def get_results_table(self, use_labels: bool = False):
        """`PlotWindow.getResultsTable()`, `PlotWindow.java:675-677`."""
        return _build_results_table(self.plot, save_x_values, use_labels)

    def list_values(self, use_labels: bool = True):
        """`PlotWindow.showList(boolean)`, `PlotWindow.java:663-671`."""
        from pyfiji.ij1 import text_window

        rt = self.get_results_table(use_labels=use_labels)    # :664
        if rt is None:                                        # :665
            return None
        if text_window.show_listener is not None:
            rt.show("Plot Values")                            # :666
        else:
            rt.title = "Plot Values"
        if get_auto_close():                                  # :667-670
            if self.imp is not None:
                self.imp.changes = False
            self.close()
        return rt

    def show_list(self, use_labels: bool = True):
        """Alias matching `PlotWindow.showList(boolean)` (`:663`)."""
        return self.list_values(use_labels=use_labels)

    def save_as_text(self, path=None):
        """`PlotWindow.saveAsText()`, `PlotWindow.java:691-711`."""
        from pyfiji.ij1.ij import IJ
        from pyfiji.ij1.save_dialog import SaveDialog

        if self.plot is None or self.plot.get_x_values() is None:  # :692
            IJ.error("Plot has no data")                      # :693
            return False
        if path is None:                                      # :696-700
            ext = prefs.get(prefs.RESULTS_EXTENSION)
            sd = SaveDialog("Save as Text", "Values", ext)
            name = sd.get_file_name()
            if name is None:                                  # :698
                return False
            directory = sd.get_directory() or ""
            path = directory + name
        IJ.show_status("Saving plot values...")               # :701
        rt = _build_results_table(self.plot, save_x_values, True)  # :702
        if rt is None:
            IJ.error("Plot has no data")
            return False
        target = str(path)
        if not rt.save(target):                               # :703-708
            return False
        if get_auto_close():                                  # :709-710
            if self.imp is not None:
                self.imp.changes = False
            self.close()
        return target

    def copy_to_clipboard(self, all_data: bool = False):
        """`PlotWindow.copyToClipboard(boolean)`, `PlotWindow.java:714-754`."""
        from pyfiji.ij1 import clipboard
        from pyfiji.ij1.ij import IJ, d2s

        if self.plot is None:
            return None
        x_values = self.plot.get_x_values()                   # :715
        y_values = self.plot.get_y_values()                   # :716
        if x_values is None or y_values is None:              # :717
            return None
        IJ.show_status("Copying plot values...")              # :723
        lines: list[str] = []
        if all_data:                                          # :727-734
            rt = _build_results_table(self.plot, True, True)
            if rt is not None:
                if not prefs.bit(prefs.DONT_SAVE_HEADERS_BIT):  # :729-731
                    lines.append(rt.get_column_headings() + "\n")
                for i in range(rt.size()):                    # :733-734
                    lines.append(rt.get_row_as_string(i) + "\n")
        else:                                                 # :735-746
            xdigits = _plot_precision(x_values) if save_x_values else 0  # :737-738
            ydigits = _plot_precision(y_values)               # :739
            for i in range(min(len(x_values), len(y_values))):  # :740
                if save_x_values:                             # :741-742
                    lines.append(
                        f"{d2s(float(x_values[i]), xdigits)}\t"
                        f"{d2s(float(y_values[i]), ydigits)}\n"
                    )
                else:                                         # :743-744
                    lines.append(f"{d2s(float(y_values[i]), ydigits)}\n")
        text = "".join(lines)                                 # :747
        self.last_copied_text = text
        if hasattr(clipboard, "set_system_text"):
            clipboard.set_system_text(text)
        else:
            clipboard.copy_text(text)                         # :750
        if copy_text_listener is not None:
            copy_text_listener(text)
        IJ.show_status(f"{len(text)} characters copied to Clipboard")  # :751
        if get_auto_close():                                  # :752-753
            if self.imp is not None:
                self.imp.changes = False
            self.close()
        return text

    def get_x_values(self):
        """`PlotWindow.getXValues()`, `PlotWindow.java:758-760`."""
        return None if self.plot is None else self.plot.get_x_values()

    def get_y_values(self):
        """`PlotWindow.getYValues()`, `PlotWindow.java:762-764`."""
        return None if self.plot is None else self.plot.get_y_values()

    def draw_plot(self, new_plot) -> None:
        """`PlotWindow.drawPlot(Plot)`, `PlotWindow.java:767-775`."""
        self.plot = new_plot                                  # :768
        self.canvas = new_plot                                # :771
        if self.imp is not None:                              # :769
            plane = new_plot.get_processor()                  # :772
            self.imp.set_processor(None, plane.pixels, plane.image_type)
            new_plot.set_image_plus(self.imp)                 # :773
            self.imp.set_plot(new_plot)
            self.imp.update_and_draw()

    def _is_live_active(self) -> bool:
        return bool(
            self._live_plot_listener is not None
            and getattr(self._live_plot_listener, "active", False)
        )

    def enable_live_plot(self, enable: bool = True) -> bool:
        """`PlotWindow.enableLivePlot(boolean)`, `PlotWindow.java:791-844`."""
        from pyfiji.ij1.macro_builtins_fit_plot import _enable_live_plot_on_window

        if self.plot is None or getattr(self.plot, "plot_maker", None) is None:  # :792
            self.live_plot = False
            return False
        _enable_live_plot_on_window(self, self.plot, self.imp, bool(enable))
        self.live_plot = self._is_live_active()
        if self.live_state_listener is not None:
            self.live_state_listener(self.live_plot)
        return self.live_plot

    def toggle_live(self) -> bool:
        """`PlotWindow.toggleLivePlot()`, `PlotWindow.java:800-803`."""
        return self.enable_live_plot(not (self.live_plot or self._is_live_active()))

    def update_live_plot(self) -> bool:
        """`PlotWindow.run()`, `PlotWindow.java:878-893` — refresh plot from `plot_maker`."""
        if self._live_plot_listener is not None and self._live_plot_listener.active:
            self._live_plot_listener._refresh()
            if self.imp is not None:
                self.imp.update_and_draw()
            return True
        if self.plot is not None and getattr(self.plot, "plot_maker", None) is not None:
            from pyfiji.ij1 import plot as plot_mod

            plot_maker = self.plot.plot_maker
            new_plot = plot_maker.get_plot()
            if new_plot is not None and len(new_plot.all_plot_objects) > 0:
                flags = (
                    self.plot.template_flags
                    | plot_mod.COPY_SIZE
                    | plot_mod.COPY_LABELS
                    | plot_mod.COPY_AXIS_STYLE
                    | plot_mod.COPY_CONTENTS_STYLE
                    | plot_mod.COPY_LEGEND
                    | plot_mod.COPY_EXTRA_OBJECTS
                )
                new_plot.use_template(self.plot, flags)
                new_plot.set_plot_maker(plot_maker)
                self.draw_plot(new_plot)
                return True
        if self.plot is not None:
            self.plot.update_image()
            if self.imp is not None:
                self.imp.update_and_draw()
            return True
        return False

    def close(self) -> None:
        """`PlotWindow.dispose()`, `PlotWindow.java:280-288` — detach live listeners cleanly."""
        if self._live_plot_listener is not None:
            self.enable_live_plot(False)
        else:
            self.live_plot = False
            if self.live_state_listener is not None:
                self.live_state_listener(False)
        if self.imp is not None and self.imp.win is self:
            self.imp.win = None

    def _add_from_table(self, **kwargs):
        """`PlotContentsDialog.ADD_FROM_TABLE` (`PlotContentsDialog.java:430-569`)."""
        from pyfiji.ij1 import analyzer, generic_dialog, plot as plot_mod, text_window
        from pyfiji.ij1.ij import IJ
        from pyfiji.ij1.window_manager import WindowManager

        table = kwargs.get("table")
        if table is None and kwargs.get("table_title"):
            frame = WindowManager.get_frame(kwargs["table_title"])
            if frame is not None and text_window.is_text_window(frame):
                table = frame.get_text_panel().get_results_table()
        if table is None:
            for win in WindowManager.get_non_image_windows():
                if text_window.is_text_window(win):
                    cand = win.get_text_panel().get_results_table()
                    if cand is not None and cand.size() > 0:
                        table = cand
                        break
        if table is None:
            cand = analyzer.get_results_table()
            if cand is not None and cand.size() > 0 and cand.get_last_column() >= 0:
                table = cand
        if table is None:
            IJ.error("Plot From Table", "No table available")
            return False

        headings = table.get_headings()
        if not headings:
            IJ.error("Plot From Table", "Table has no columns")
            return False

        if ("y_column" not in kwargs and "x_column" not in kwargs
                and generic_dialog.show_listener is not None):
            gd = generic_dialog.GenericDialog("Plot From Table")
            gd.add_choice("X:", ["---", *headings], "---")
            gd.add_choice("Y:", headings, headings[min(1, len(headings) - 1)])
            gd.add_string_field("Color:", str(kwargs.get("color", "blue")), 10)
            gd.add_choice("Symbol:", list(plot_mod.SHAPE_NAMES),
                          str(kwargs.get("shape", "Line")))
            gd.show_dialog()
            if gd.was_canceled:
                return False
            x_choice = gd.get_next_choice()
            y_choice = gd.get_next_choice()
            color_str = gd.get_next_string()
            shape_str = gd.get_next_choice()
            x_col = None if x_choice == "---" else x_choice
            y_col = y_choice
            kwargs = {**kwargs, "color": color_str, "shape": shape_str}
        else:
            if "y_column" in kwargs:
                y_col = kwargs["y_column"]
                x_col = kwargs.get("x_column")
            else:
                x_col = headings[0] if len(headings) >= 2 else None
                y_col = headings[1] if len(headings) >= 2 else headings[0]

        def _col_values(col_spec):
            if col_spec is None or col_spec == "---":
                return None
            idx = (table.get_column_index(col_spec)
                   if isinstance(col_spec, str) else int(col_spec))
            if idx < 0:
                return None
            return table.get_column(idx)

        y_vals = _col_values(y_col)
        if y_vals is None or len(y_vals) == 0:
            return False
        x_vals = _col_values(x_col)
        if x_vals is None:
            x_vals = [float(i) for i in range(len(y_vals))]
        y_err = _col_values(kwargs.get("y_error_column"))
        x_err = _col_values(kwargs.get("x_error_column"))

        if "color" in kwargs or "color2" in kwargs:
            from pyfiji.ij1.images_to_stack import decode

            c1 = kwargs.get("color", (0, 0, 0))
            if isinstance(c1, str):
                c1 = decode(c1, (0, 0, 0))
            c2 = kwargs.get("color2")
            if isinstance(c2, str):
                c2 = decode(c2, None)
            self.plot.set_color(c1, c2)
        if "line_width" in kwargs:
            self.plot.set_line_width(float(kwargs["line_width"]))
        shape_arg = kwargs.get("shape", plot_mod.LINE)
        shape = plot_mod.to_shape(shape_arg) if isinstance(shape_arg, str) else int(shape_arg)
        label = kwargs.get("label") or str(y_col)
        self.plot.add_points(x_vals, y_vals, y_err, shape, label)
        if x_err is not None:
            self.plot.add_horizontal_error_bars(x_err)
        self.plot.set_limits_to_fit(True)
        self.draw_plot(self.plot)
        return len(self.plot.all_plot_objects) - 1

    def _add_from_plot(self, **kwargs):
        """`PlotContentsDialog.ADD_FROM_PLOT` (`PlotContentsDialog.java:369-426`)."""
        from pyfiji.ij1 import generic_dialog, plot as plot_mod
        from pyfiji.ij1.window_manager import WindowManager

        source_plot = kwargs.get("plot") or kwargs.get("source_plot")
        obj_index = int(kwargs.get("index", kwargs.get("object_index", 0)))
        if source_plot is None and kwargs.get("plot_title"):
            src_imp = WindowManager.get_image_by_title(kwargs["plot_title"])
            if src_imp is not None:
                source_plot = src_imp.get_property(plot_mod.PROPERTY_KEY) or src_imp.get_plot()
        if source_plot is None:
            candidates = []
            for img_id in WindowManager.get_id_list():
                imp = WindowManager.get_image(img_id)
                if imp is None:
                    continue
                cand = imp.get_property(plot_mod.PROPERTY_KEY) or imp.get_plot()
                if cand is not None and cand is not self.plot:
                    candidates.append((imp.title, cand))
            if candidates and generic_dialog.show_listener is not None:
                titles = [t for t, _ in candidates]
                gd = generic_dialog.GenericDialog("Add From Plot")
                gd.add_choice("Select Plot:", titles, titles[0])
                gd.add_numeric_field("Item index:", obj_index, 0)
                gd.show_dialog()
                if gd.was_canceled:
                    return False
                chosen = gd.get_next_choice_index()
                obj_index = int(gd.get_next_number())
                source_plot = candidates[chosen][1]
            elif candidates:
                source_plot = candidates[0][1]
        if source_plot is None or obj_index < 0 or obj_index >= len(source_plot.all_plot_objects):
            return False
        idx = self.plot.add_object_from_plot(source_plot, obj_index)
        self.plot.set_limits_to_fit(True)
        self.draw_plot(self.plot)
        return idx

    def _add_fit(self, **kwargs):
        """`PlotContentsDialog.addFitCurve()` (`PlotContentsDialog.java:572-620`)."""
        from pyfiji.ij1 import curve_fitter, generic_dialog, plot as plot_mod
        from pyfiji.ij1.ij import IJ

        data_objects = [
            obj for obj in self.plot.all_plot_objects
            if obj.type == plot_mod.PlotObject.XY_DATA
            and obj.x_values is not None and obj.y_values is not None
        ]
        if not data_objects:
            IJ.error("Add Fit...", "No Data For Fitting")
            return False
        data_index = int(kwargs.get("data_index", 0))
        if data_index < 0 or data_index >= len(data_objects):
            return False
        fit_spec = kwargs.get("fit_type", kwargs.get("fit"))
        if fit_spec is None and generic_dialog.show_listener is not None:
            gd = generic_dialog.GenericDialog("Add Fit")
            gd.add_choice("Fit Function:", list(curve_fitter.FIT_LIST), curve_fitter.FIT_LIST[0])
            gd.show_dialog()
            if gd.was_canceled:
                return False
            fit_spec = gd.get_next_choice()
        if fit_spec is None:
            fit_type = 0
        elif isinstance(fit_spec, str):
            lower = fit_spec.strip().lower()
            fit_type = 0
            for i, name in enumerate(curve_fitter.FIT_LIST):
                if name.lower() == lower:
                    fit_type = i
                    break
        else:
            fit_type = int(fit_spec)

        target = data_objects[data_index]
        x_arr = [float(v) for v in target.x_values]
        y_arr = [float(v) for v in target.y_values]
        cf = curve_fitter.CurveFitter(x_arr, y_arr)
        cf.do_fit(fit_type)
        params = cf.get_params()
        limits = self.plot.get_limits()
        x_lo = min(min(x_arr), limits[0] if not math.isnan(limits[0]) else min(x_arr))
        x_hi = max(max(x_arr), limits[1] if not math.isnan(limits[1]) else max(x_arr))
        n_points = int(kwargs.get("n_points", 200))
        if n_points < 2:
            n_points = 2
        if x_hi == x_lo:
            x_fit = [x_lo, x_hi]
        else:
            step = (x_hi - x_lo) / (n_points - 1)
            x_fit = [x_lo + i * step for i in range(n_points)]
        y_fit = [float(cf.f(params, xv)) for xv in x_fit]

        color = kwargs.get("color", (0, 0, 255))
        if isinstance(color, str):
            from pyfiji.ij1.images_to_stack import decode
            color = decode(color, (0, 0, 255))
        self.plot.set_color(color, kwargs.get("color2"))
        if "line_width" in kwargs:
            self.plot.set_line_width(float(kwargs["line_width"]))
        label = kwargs.get("label") or f"Fit: {curve_fitter.FIT_LIST[fit_type]}"
        self.plot.add_points(x_fit, y_fit, None, plot_mod.LINE, label)
        self.plot.update_image()
        self.draw_plot(self.plot)
        return cf

    def _add_from_manager(self, **kwargs):
        """Add curves or ROI profiles from `RoiManager` into this plot."""
        from pyfiji.ij1 import plot as plot_mod, profile_plot, roi_manager
        from pyfiji.ij1.ij import IJ
        from pyfiji.ij1.window_manager import WindowManager

        rm = kwargs.get("manager") or roi_manager.get_instance()
        if rm is None or rm.get_count() == 0:
            IJ.error("Add from Manager", "No ROIs in ROI Manager")
            return False
        rois = rm.get_rois_as_array()
        src_imp = kwargs.get("imp")
        if src_imp is None and getattr(self.plot, "plot_maker", None) is not None:
            if hasattr(self.plot.plot_maker, "get_source_image"):
                src_imp = self.plot.plot_maker.get_source_image()
        if src_imp is None:
            cur = WindowManager.current_image
            if cur is not None and cur is not self.imp:
                src_imp = cur
        added = 0
        for r in rois:
            if src_imp is not None and src_imp is not self.imp:
                saved_roi = src_imp.roi
                try:
                    src_imp.roi = r
                    prof = profile_plot.ProfilePlot(src_imp).get_profile()
                    if prof is not None and len(prof) > 0:
                        xs = [float(i) for i in range(len(prof))]
                        self.plot.add_points(xs, prof, None, plot_mod.LINE, getattr(r, "name", None))
                        added += 1
                        continue
                except Exception:
                    pass
                finally:
                    src_imp.roi = saved_roi
            xs = getattr(r, "xs", None)
            ys = getattr(r, "ys", None)
            if xs is not None and ys is not None and len(xs) > 0:
                self.plot.add_points(xs, ys, None, plot_mod.LINE, getattr(r, "name", None))
                added += 1
        if added == 0:
            return False
        self.plot.set_limits_to_fit(True)
        self.draw_plot(self.plot)
        return added

    def _previous_range(self) -> None:
        """`Plot.setPreviousMinMax()`, `Plot.java:1542-1549`."""
        if hasattr(self.plot, "set_previous_min_max"):
            self.plot.set_previous_min_max()
            self.draw_plot(self.plot)
            return
        if math.isnan(self.plot.saved_min_max[0]):             # :1543
            return
        swap = list(self.plot.current_min_max)                # :1544-1545
        self.plot.current_min_max = list(self.plot.saved_min_max)  # :1546
        self.plot.saved_min_max = swap                        # :1547
        self.plot.update_image()                              # :1548
        self.draw_plot(self.plot)

    def _zoom_to_selection(self) -> bool:
        """`PlotWindow.java:426-428` / `Plot.zoomToRect(Rectangle)`, `Plot.java:2363-2371`."""
        if self.imp is None or self.imp.roi is None or not self.imp.roi.is_area():
            return False
        rx, ry, rw, rh = self.imp.roi.bounds_rect()
        if hasattr(self.plot, "zoom_to_rect"):
            self.plot.zoom_to_rect((rx, ry, rw, rh))
        else:
            self.plot._save_min_max()                         # :2364
            self.plot.current_min_max[0] = self._descale_x(rx)         # :2365
            self.plot.current_min_max[1] = self._descale_x(rx + rw)    # :2366
            self.plot.current_min_max[2] = self._descale_y(ry + rh)    # :2367
            self.plot.current_min_max[3] = self._descale_y(ry)         # :2368
            self.plot.update_image()                          # :2370
        self.draw_plot(self.plot)
        return True

    def _save_plot_image(self, path=None):
        """Save the rendered plot image (`Save Plot...`)."""
        from pyfiji.ij1.file_saver import FileSaver
        from pyfiji.ij1.save_dialog import SaveDialog

        if self.imp is None:
            return False
        if path is None:
            sd = SaveDialog("Save Plot", self.imp.title or "Plot", ".tif")
            name = sd.get_file_name()
            if name is None:
                return False
            path = (sd.get_directory() or "") + name
        target = str(path)
        fs = FileSaver(self.imp)
        lower = target.lower()
        if lower.endswith(".png"):
            ok = fs.save_as_png(target)
        elif lower.endswith(".jpg") or lower.endswith(".jpeg"):
            ok = fs.save_as_jpeg(target)
        elif lower.endswith(".bmp"):
            ok = fs.save_as_bmp(target)
        else:
            ok = fs.save_as_tiff(target)
        return target if ok else False

    def _high_resolution_plot(self, **kwargs):
        """`PlotDialog.doHighResolutionDialog` (`PlotDialog.java:492-526`) -> `Plot.makeHighResolution`.

        Preserves `#18`'s integer font-atlas / fractional-size refusal when unbuilt.
        """
        title = kwargs.get("title", f"{self.plot.title}_HiRes")
        scale = float(kwargs.get("scale", 4.0))
        antialiased = bool(kwargs.get("antialiased", True))
        show_it = bool(kwargs.get("show_it", True))
        if hasattr(self.plot, "make_high_resolution"):
            return self.plot.make_high_resolution(title, scale, antialiased, show_it)
        from pyfiji.ij1 import plot as plot_mod

        plot_mod._refuse("scale")

    def _set_range(self, **kwargs):
        """`PlotDialog.SET_RANGE` (`PlotDialog.java:118-145, 304-346`)."""
        from pyfiji.ij1 import generic_dialog

        limits = self.plot.get_limits()
        if "limits" in kwargs:
            x0, x1, y0, y1 = kwargs["limits"]
            self.plot._save_min_max()
            if "log_x" in kwargs:
                self.plot.set_axis_x_log(bool(kwargs["log_x"]))
            if "log_y" in kwargs:
                self.plot.set_axis_y_log(bool(kwargs["log_y"]))
            self.plot.set_limits(float(x0), float(x1), float(y0), float(y1))
            self.draw_plot(self.plot)
            return True
        if any(k in kwargs for k in ("x_min", "x_max", "y_min", "y_max", "log_x", "log_y")):
            x0 = float(kwargs.get("x_min", limits[0]))
            x1 = float(kwargs.get("x_max", limits[1]))
            y0 = float(kwargs.get("y_min", limits[2]))
            y1 = float(kwargs.get("y_max", limits[3]))
            self.plot._save_min_max()
            if "log_x" in kwargs:
                self.plot.set_axis_x_log(bool(kwargs["log_x"]))
            if "log_y" in kwargs:
                self.plot.set_axis_y_log(bool(kwargs["log_y"]))
            self.plot.set_limits(x0, x1, y0, y1)
            self.draw_plot(self.plot)
            return True
        if generic_dialog.show_listener is not None:
            gd = generic_dialog.GenericDialog("Plot Range...")
            gd.add_numeric_field("X_From", limits[0], 3)
            gd.add_numeric_field("To", limits[1], 3)
            gd.add_checkbox("Log_X Axis", self.plot.log_x_axis)
            gd.add_numeric_field("Y_From", limits[2], 3)
            gd.add_numeric_field("To", limits[3], 3)
            gd.add_checkbox("Log_Y Axis", self.plot.log_y_axis)
            gd.show_dialog()
            if gd.was_canceled:
                return False
            x0 = gd.get_next_number()
            x1 = gd.get_next_number()
            lx = gd.get_next_boolean()
            y0 = gd.get_next_number()
            y1 = gd.get_next_number()
            ly = gd.get_next_boolean()
            self.plot._save_min_max()
            self.plot.set_axis_x_log(lx)
            self.plot.set_axis_y_log(ly)
            self.plot.set_limits(x0, x1, y0, y1)
            self.draw_plot(self.plot)
            return True
        self.plot.set_limits_to_fit(True)
        self.draw_plot(self.plot)
        return True

    def _use_template(self, **kwargs):
        """`PlotDialog.TEMPLATE` (`PlotDialog.java:251-285, 421-432`)."""
        from pyfiji.ij1 import generic_dialog, plot as plot_mod
        from pyfiji.ij1.ij import IJ
        from pyfiji.ij1.window_manager import WindowManager

        tpl = kwargs.get("template") or kwargs.get("template_plot") or kwargs.get("plot")
        flags = kwargs.get("flags")
        if tpl is None and kwargs.get("template_title"):
            imp = WindowManager.get_image_by_title(kwargs["template_title"])
            if imp is not None:
                tpl = imp.get_property(plot_mod.PROPERTY_KEY) or imp.get_plot()
        if tpl is None:
            candidates = []
            for img_id in WindowManager.get_id_list():
                imp = WindowManager.get_image(img_id)
                if imp is None:
                    continue
                cand = imp.get_property(plot_mod.PROPERTY_KEY) or imp.get_plot()
                if cand is not None and cand is not self.plot:
                    candidates.append((imp.title, cand))
            if not candidates:
                IJ.error("No plot to use as template")
                return False
            if generic_dialog.show_listener is not None:
                titles = [t for t, _ in candidates]
                gd = generic_dialog.GenericDialog("Use Template...")
                gd.add_choice("Template Plot", titles, titles[0])
                gd.show_dialog()
                if gd.was_canceled:
                    return False
                tpl = candidates[gd.get_next_choice_index()][1]
            else:
                tpl = candidates[0][1]
        self.plot.use_template(tpl, flags)
        self.plot.update_image()
        self.draw_plot(self.plot)
        return True

    def _axis_options(self, **kwargs):
        """`PlotDialog.AXIS_OPTIONS` (`PlotDialog.java:150-221, 354-401`)."""
        from pyfiji.ij1 import generic_dialog

        if kwargs:
            if "flags" in kwargs:
                self.plot.set_format_flags(int(kwargs["flags"]))
            x_lbl = kwargs.get("x_label", self.plot.get_label("x"))
            y_lbl = kwargs.get("y_label", self.plot.get_label("y"))
            if "x_label" in kwargs or "y_label" in kwargs:
                self.plot.set_xy_labels(x_lbl, y_lbl)
            if "font_size" in kwargs:
                self.plot.set_font_size(int(kwargs["font_size"]))
            if "axis_label_font_size" in kwargs or "bold" in kwargs:
                style = 1 if kwargs.get("bold", False) else 0
                sz = float(kwargs.get("axis_label_font_size", self.plot.dsize))
                self.plot.set_axis_label_font(style, sz)
            self.plot.update_image()
            self.draw_plot(self.plot)
            return True
        if generic_dialog.show_listener is not None:
            gd = generic_dialog.GenericDialog("Axis Options...")
            gd.add_string_field("X Axis Label", self.plot.get_label("x") or "", 20)
            gd.add_string_field("Y Axis Label", self.plot.get_label("y") or "", 20)
            gd.add_numeric_field("Number Font Size", self.plot.dsize, 1)
            gd.show_dialog()
            if gd.was_canceled:
                return False
            self.plot.set_xy_labels(gd.get_next_string(), gd.get_next_string())
            self.plot.set_font_size(int(gd.get_next_number()))
            self.plot.update_image()
            self.draw_plot(self.plot)
            return True
        return False

    def _legend(self, **kwargs):
        """`PlotDialog.LEGEND` (`PlotDialog.java:222-250, 402-420`)."""
        from pyfiji.ij1 import generic_dialog

        if "labels" in kwargs or "options" in kwargs or "flags" in kwargs:
            labels = kwargs.get("labels")
            if "flags" in kwargs:
                self.plot.set_legend(labels, int(kwargs["flags"]))
            else:
                self.plot.add_legend(labels, str(kwargs.get("options", "auto")))
            self.draw_plot(self.plot)
            return True
        if generic_dialog.show_listener is not None:
            gd = generic_dialog.GenericDialog("Add Legend...")
            gd.add_string_field("Labels:", "", 30)
            gd.add_choice("Legend position",
                          ["Auto", "Top-Left", "Top-Right", "Bottom-Left", "Bottom-Right"],
                          "Auto")
            gd.show_dialog()
            if gd.was_canceled:
                return False
            labels = gd.get_next_string()
            pos = gd.get_next_choice().lower()
            self.plot.add_legend(labels or None, pos)
            self.draw_plot(self.plot)
            return True
        self.plot.add_legend(None, "auto")
        self.draw_plot(self.plot)
        return True

    def _contents_style(self, **kwargs):
        """`PlotContentsDialog.STYLE` (`PlotContentsDialog.java:141-201, 315-364`)."""
        from pyfiji.ij1 import generic_dialog

        if not self.plot.all_plot_objects:
            return False
        index = int(kwargs.get("index", 0))
        if "style" in kwargs:
            self.plot.set_style(index, str(kwargs["style"]))
            if "label" in kwargs:
                self.plot.set_label(index, str(kwargs["label"]))
            self.plot.update_image()
            self.draw_plot(self.plot)
            return True
        if generic_dialog.show_listener is not None:
            gd = generic_dialog.GenericDialog("Plot Contents Style")
            gd.add_numeric_field("Item:", index, 0)
            gd.add_string_field("Style:", self.plot.get_plot_object_style(index), 24)
            gd.show_dialog()
            if gd.was_canceled:
                return False
            idx = int(gd.get_next_number())
            style = gd.get_next_string()
            self.plot.set_style(idx, style)
            self.plot.update_image()
            self.draw_plot(self.plot)
            return True
        return False

    def _stack_statistics(self, **kwargs):
        """Compute `StackStatistics` on the backing stack/image or plot dataset."""
        from pyfiji.ij1 import image_statistics

        target_imp = kwargs.get("imp") or self.imp
        if target_imp is not None:
            stats = image_statistics.stack_statistics(target_imp)
            return stats
        return None

    def data_menu_action(self, cmd: str, **kwargs):
        """Dispatch a `Data >>` popup menu command (`PlotWindow.java:345-357, 412-425`)."""
        if cmd == "Save Data...":                               # :412-413
            return self.save_as_text(kwargs.get("path"))
        if cmd == "Copy 1st Data Set":                          # :414-415
            return self.copy_to_clipboard(all_data=False)
        if cmd == "Copy All Data":                              # :416-417
            return self.copy_to_clipboard(all_data=True)
        if cmd == "List (Simple Headings)":                     # :418-419
            return self.list_values(use_labels=False)
        if cmd == "List Values":
            return self.list_values(use_labels=kwargs.get("use_labels", True))
        if cmd == "Add from Table...":                          # :420-421
            return self._add_from_table(**kwargs)
        if cmd == "Add from Plot...":                           # :422-423
            return self._add_from_plot(**kwargs)
        if cmd == "Add Fit...":                                 # :424-425
            return self._add_fit(**kwargs)
        if cmd == "Add from Manager":
            return self._add_from_manager(**kwargs)
        raise ValueError(f"Unknown PlotWindow Data menu command: {cmd!r}")

    def more_menu_action(self, cmd: str, **kwargs):
        """Dispatch a `More >>` popup menu command (`PlotWindow.java:360-379, 426-475`)."""
        from pyfiji.ij1 import plot as plot_mod
        from pyfiji.ij1.ij import IJ

        if cmd in ("Save Data...", "Copy 1st Data Set", "Copy All Data",
                   "List Values", "List (Simple Headings)"):
            return self.data_menu_action(cmd, **kwargs)
        if cmd == "Save Plot...":
            return self._save_plot_image(kwargs.get("path"))
        if cmd == "High-Resolution Plot...":                    # :451-452
            return self._high_resolution_plot(**kwargs)
        if cmd == "Set Range...":                               # :429-430
            return self._set_range(**kwargs)
        if cmd == "Previous Range":                             # :431-432
            self._previous_range()
            return True
        if cmd == "Reset Range":                                # :433-434
            self.plot.set_limits_to_defaults(True)
            self.draw_plot(self.plot)
            return True
        if cmd == "Set Range to Fit All":                       # :435-436
            self.plot.set_limits_to_fit(True)
            self.draw_plot(self.plot)
            return True
        if cmd == "Zoom to Selection":                          # :426-428
            return self._zoom_to_selection()
        if cmd == "Use Template" or cmd == "Use Template...":   # :443-444
            return self._use_template(**kwargs)
        if cmd == "Axis Options...":                            # :437-438
            return self._axis_options(**kwargs)
        if cmd == "Legend...":                                  # :439-440
            return self._legend(**kwargs)
        if cmd in ("Style...", "Contents Style..."):            # :441-442
            return self._contents_style(**kwargs)
        if cmd == "Reset Format":                               # :445-450
            self.plot.set_font(0, font_size())
            self.plot.set_axis_label_font(0, font_size())
            self.plot.set_format_flags(plot_mod.get_default_flags())
            self.plot.set_frame_size(plot_width(), plot_height())
            self.plot.update_image()
            self.draw_plot(self.plot)
            return True
        if cmd == "Stack Statistics":
            return self._stack_statistics(**kwargs)
        if cmd == "Freeze Plot":                                # :472-475
            frozen = kwargs.get("frozen", not self.plot.is_frozen())
            self.plot.set_frozen(bool(frozen))
            return self.plot.is_frozen()
        if cmd == "Plot Defaults...":                           # :453-454
            from pyfiji.ij1 import executer

            executer.do_command("Plots...")
            return True
        raise ValueError(f"Unknown PlotWindow More menu command: {cmd!r}")

    def action_performed(self, label: str, **kwargs):
        """`PlotWindow.actionPerformed(ActionEvent)`, `PlotWindow.java:399-457`."""
        if label in (" List ", "List"):                         # :404-405
            return self.list_values(use_labels=kwargs.get("use_labels", True))
        if label == "Live":                                     # :402-403
            return self.toggle_live()
        if label == "Data >>":                                  # :406-408
            if "cmd" in kwargs:
                cmd = kwargs.pop("cmd")
                return self.data_menu_action(cmd, **kwargs)
            return DATA_MENU_ITEMS
        if label in ("More \u00bb", "More >>"):                 # :409-411
            if "cmd" in kwargs:
                cmd = kwargs.pop("cmd")
                return self.more_menu_action(cmd, **kwargs)
            return MORE_MENU_ITEMS
        if label in ("Save Data...", "Copy 1st Data Set", "Copy All Data",
                     "List Values", "List (Simple Headings)",
                     "Add from Table...", "Add from Plot...", "Add Fit...",
                     "Add from Manager"):
            return self.data_menu_action(label, **kwargs)
        return self.more_menu_action(label, **kwargs)


def open_window(plot):
    """`new PlotWindow(plot)` — `Plot.show:1660`, and the frame comes from `ImagePlus.show`.

    When `show_listener` is `None`, routes through `window.imp.show()` (`image_plus.show_listener`),
    keeping headless callers and committed cells identical. When `show_listener` is installed,
    invokes `show_listener(window)` (preserving `image_plus.show_listener` when present, or
    registering `window.imp` cleanly when `image_plus.show_listener` is unset).
    """
    from pyfiji.ij1 import image_plus as image_plus_mod, macro
    from pyfiji.ij1.window_manager import WindowManager

    window = PlotWindow(plot)                                 # :148-153
    if show_listener is not None:
        if macro.is_batch_mode():
            WindowManager.set_temp_current_image(window.imp)
            return window
        if image_plus_mod.show_listener is not None:
            window.imp.show()                                 # ImageWindow.java:152
            ui_win = show_listener(window)
            window.ui_window = ui_win
            if window.imp.win is None:
                window.imp.win = ui_win if ui_win is not None else window
        else:
            ui_win = show_listener(window)
            window.ui_window = ui_win
            if window.imp.win is None:
                window.imp.win = window
            WindowManager.add_image(window.imp)
            WindowManager.set_current_image(window.imp)
            window.imp.notify_listeners(image_plus_mod.OPENED)
        if prefs.auto_live_plots and getattr(plot, "plot_maker", None) is not None:
            window.enable_live_plot(True)
        return window
    window.imp.show()                                         # ImageWindow.java:152
    if prefs.auto_live_plots and getattr(plot, "plot_maker", None) is not None:
        window.enable_live_plot(True)
    return window
