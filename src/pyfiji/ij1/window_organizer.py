"""TRANSCRIPTION — ij/plugin/WindowOrganizer.java, the four `Window` rows that move windows.

189 lines, one `run`, four arms, and ij1's own one-line summary of the file is the ticket:
*"This class implements the Window menu's 'Show All', 'Main Window', 'Cascade' and 'Tile'
commands."* All four are built, for [#326](https://github.com/aseeber/PyFiji/issues/326).

THE REFERENCE FOR THE TWO SPECIMEN-DEPENDENT ROWS WAS ALREADY COMMITTED
=======================================================================
`Cascade` and `Tile` are the tier that owes a measurement, and no new one was taken — not
because a launch was refused but because **two assets nothing had read together already
close the arithmetic**, and reading them together is what this ticket found.

`docs/wayfinder/command-effects.tsv:415-416` records where the specimen's window *went*,
in both specimen arms:

    Cascade  a: img.win=1564,137,170,146 > 12,118,170,146   b: … 154,146 > 12,118,154,146
    Tile     a: img.win=1564,137,170,146 > 168,94,170,146   b: … 154,146 > 160,94,154,146

and `image_window.frame_size` — the derivation #43 built so `img.win` could be checked
against arithmetic rather than against a copied string — supplies the *other* window's
size, which no cell carries. `command_effects.js:2197-2199` says what that window is:

    // The second window first, so the specimen ends up frontmost and current.
    var second = new ImagePlus("second", new ByteProcessor(16, 16));

`frame_size(16, 16, 1.0)` is `(154, 92)`. Feed that and the specimen's own recorded frame
into `tile_windows` and the arithmetic lands the specimen at 168 in arm a and 160 in arm b
— the two measured numbers, from two different average widths, on a table that never
recorded the 16x16 window at all. `tests/test_window_organizer.py` is that join, and it is
the reference this ticket owes: **the missing input was derivable and the output was
already measured, twice.**

SIX LINES OF `tileWindows` COMPUTE NOTHING
==========================================
`nColumns` (`:95-97`) is read only by `nRows` (`:98-100`), and **`nRows` is read nowhere**.
The placement loop at `:104-121` wraps on `hloc+tileWidth>screen.width` and never consults
either. So a reader who reconstructs the layout from the column count reconstructs a rule ij1
does not use — and `:96-97`'s `nColumns<=0` guard is a guard on a value nobody reads, over an
expression that cannot divide by zero either, because `GAP=2` gives `tileWidth+GAP` a floor of
2. Transcribed as a comment rather than as dead Python, on #306's finding that a
constructed-and-discarded object is worth naming once and building never.

The `do`/`while` above them (`:75-94`) is the opposite: its `hloc`/`vloc` are thrown away
too — `:101-102` resets both — but it is not dead, because its *loop condition* is what
shrinks `tileWidth`/`tileHeight` by 2% a pass until the row fits. It is a sizing search
written as a layout walk.

WHAT `toFront` COSTS, AND WHY THREE OF THE FOUR ROWS STILL MOVED A KEY
=====================================================================
`docs/wayfinder/empty-cells.tsv`'s row for `Main Window [enter]` is #172's, and its ruling
is `outside the JVM`: the whole body of `showImageJ` is `ij.toFront()` (`:165-169`), the
row was driven twice per arm with the main window genuinely behind the specimen, and every
in-JVM accessor — `getActiveWindow()`, `getFocusedWindow()`, per-window
`isVisible`/`isShowing`/`isActive`/`isFocused`, the `getWindows()` array's length **and its
order** — read identically before and after.

The three sibling rows call the same method and their cells are **not** empty, and the
reason is the target rather than the call. `Show All`, `Cascade` and `Tile` raise *image*
windows, and an image window that gains focus runs `ImageWindow.windowActivated` into
`WindowManager.setCurrentWindow` (`ImageWindow.java:602-610`), whose `WindowManager.java:48`
is `Undo.reset()` — which is exactly the one key all three moved: `undo=1>0`, in both arms, and nothing else
in `Show All`'s cell at all. So the observable is not the raise. It is AWT's focus event
rebounding into ij1 through a listener `WindowOrganizer` never mentions, and the one row
whose `toFront` targets a frame with no such listener is the one row that recorded nothing.

**PyFiji does not reproduce that key, and the reason is the same event.** `set_current_image`
is called by `ui/main_window.open_image` and by commands; no Qt focus event reaches it, so
raising a window here leaves `Undo` alone. Closing it means a `focusInEvent` on the image
window — a `ui/` change with two guard lists behind it, `WindowManager.setCurrentWindow`'s own
(`WindowManager.java:32`, `:37`) and `ImageWindow.focusGained`'s batch-mode and quitting tests
(`ImageWindow.java:594-599`) — and every row that raises a
window would inherit it at once. It is named here rather than built because it is a
**window-activation seam** and not this class's behaviour: `WindowOrganizer` would be its
first beneficiary and is nobody's right owner.

NOT TRANSCRIBED, and each for its own reason
============================================
* **`imp.setIJMenuBar(i==nPics-1)`** (`:118`, `:161`). ij1's field is
  `ImagePlus.java:102` and its getter `:3498-3500` is `setIJMenuBar && Prefs.setIJMenuBar`.
  It has exactly two readers and **neither runs on this platform's live path**:
  `ImageWindow.windowActivated`'s `:604` is behind `IJ.isMacOSX()`, false under ADR 0001's
  pin, and `ImagePlus.show`'s `:532-533` is `if (setIJMenuBar) IJ.wait(25)` — a 25 ms sleep
  before `notifyListeners(OPENED)` on an image being *shown*, and these rows move windows
  that are already on screen. A field written by two arms and read by none would be state
  that cannot go wrong, which is the kind this map does not add.
* **The unfrozen-plot guard** (`:42-45`), `IJ.error("Tile", "Unfrozen plot windows cannot
  be tiled.")`. Its test is `win instanceof PlotWindow`. ~~and PyFiji has no
  `ij.gui.PlotWindow` — no window it can hand `tile_windows` can satisfy it. Unreachable
  rather than skipped, which is why it is a comment: `ij.gui.ProfilePlot` is already the
  mechanism ~~three~~ two rows wait on and this is the window class behind it.
  [#509](https://github.com/aseeber/PyFiji/issues/509) took `Analyze ▸ Gels`' three off that
  name without paying it — they return at `GelAnalyzer.java:124-127` above every arm that
  constructs a plotter — and added none, so the count fell by three and rose by nothing. The
  two left are `Plot Profile` and `Plot XY Profile`; the argument here does not depend on how
  many there are, only that the name is live and this is the window class behind it.~~

  **Both halves of that reason have expired and the conclusion has not**, which is #581's
  shape in a file no plot ticket has opened. `ij.gui.ProfilePlot` left `MECHANISM_NAMES` at
  [#570](https://github.com/aseeber/PyFiji/issues/570) and `Plot XY Profile` ran at
  [#579](https://github.com/aseeber/PyFiji/issues/579), so neither of the two rows named
  above waits on anything; and `ij1/plot_window.PlotWindow` has existed since #570, so *PyFiji
  has no such class* is false.

  The guard is still unreachable, for a reason that is about **this** method rather than
  about the plot classes: `get_window:131` answers `imp.win`, and `imp.win` is whatever
  `image_plus.show_listener` returned — a `ui/` window under #295's protocol.
  `plot_window.open_window:319-331` builds an `ij1.plot_window.PlotWindow`, calls
  `window.imp.show()` and **returns** it; nothing assigns it to `imp.win` and nothing
  registers it with `WindowManager`. So no object this loop can see is of that class, and
  the guard is dead on the window seam rather than on the plot vocabulary. The day `ui/`
  grows a plot window is the day this comment has to become a branch.
* **`win.getImagePlus()`** (`:117`, `:160`), whose only use at both sites is the
  `setIJMenuBar` above. Not adding it keeps the window protocol at twelve methods.
"""
from __future__ import annotations

from pyfiji.ij1 import gui, image_window, imagej
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.window_manager import WindowManager, to_front

#: `WindowOrganizer.java:11` — `private static final`, and every one of the six is read by
#: `tileWindows` or `cascadeWindows` and by nothing else in ij1.
XSTART = 4
YSTART = 94
XOFFSET = 8
YOFFSET = 24
MAXSTEP = 200
GAP = 2


def titlebar_height():
    """`titlebarHeight`, WindowOrganizer.java:12 — `IJ.isMacintosh()?40:20`.

    ij1's is an **instance field initialised at construction**, and a new `WindowOrganizer`
    is built per invocation (`Executer` constructs the plugin each run), so reading it per
    call is the same value at the same moments. A method rather than a module constant
    because `IJ.is_macintosh()` is a live read and a constant would freeze whichever
    platform imported this module first. It is the one platform term in the file.

    It is added to every window's *height* in `tile_windows` and to nothing in
    `cascade_windows`, which is the asymmetry ij1's own two methods have: tiling budgets
    for the decoration a frame will wear and cascading only steps past it.
    """
    return 40 if IJ.is_macintosh() else 20                    # :12


def get_window(image_id):
    """getWindow, WindowOrganizer.java:124-130 — id to window, through the image.

        ImageWindow win = null;
        ImagePlus imp = WindowManager.getImage(id);
        if (imp!=null) win = imp.getWindow();
        return win;

    **Two `None`s and they mean different things**, which is why all four arms test the
    result rather than the id: an id with no image is an image that was closed between
    `getIDList()` and here, and an image with no window is one that was never shown. ij1
    collapses both into one `null` and so does this.
    """
    imp = WindowManager.get_image(image_id)                   # :126
    return None if imp is None else imp.get_window()          # :127-129


def show_imagej():
    """showImageJ, WindowOrganizer.java:165-169 — `Window ▸ Main Window [enter]`, entire.

        ImageJ ij = IJ.getInstance();
        if (ij!=null)
            ij.toFront();

    Both lines are `imagej.to_front`, which carries the null arm — see there for why the
    guard is the unset listener and for #172's measurement of what this row leaves behind,
    which is nothing any accessor in the JVM can find.
    """
    imagej.to_front()                                         # :166-168


def show_all(w_list):
    """showAll, WindowOrganizer.java:171-186 — `Window ▸ Show All`, three raises deep.

        if (wList!=null) for (…) { win = getWindow(wList[i]); if (win!=null) WindowManager.toFront(win); }
        Window[] windows = WindowManager.getAllNonImageWindows();
        if (windows!=null) for (…) WindowManager.toFront(windows[i]);
        IJ.getInstance().toFront();

    **The last line has no null guard and `showImageJ`'s has one**, four lines apart in the
    same file. ij1 would throw here in a JVM with no `ImageJ` frame; `imagej.to_front`
    returns quietly on both paths, so PyFiji takes `showImageJ`'s answer for both. That is a
    divergence on an arm ij1 reaches only under `--headless`, where the row is unreachable
    anyway.

    The middle loop is a real walk over a real list — see
    `WindowManager.get_all_non_image_windows`, built for this ticket — and the list has one
    member on this port: `ui/command_finder.CommandFinderWindow`, registered from its show
    the way `CommandFinder.java:476-481` registers ij1's. The `windows!=null` test at `:181`
    guards against a method that returns a zero-length array and never null.

    **Order is the behaviour.** Images first, then the registered windows, then the main
    window last, so the main window ends in front of everything the row just raised. A
    reading that treats the three loops as a set gets the z-order backwards.
    """
    if w_list is not None:                                    # :172
        for image_id in w_list:                               # :173
            win = get_window(image_id)                        # :174
            if win is not None:                               # :175
                to_front(win)                                 # :176
    windows = WindowManager.get_all_non_image_windows()       # :180
    if windows is not None:                                   # :181
        for win in windows:                                   # :182
            to_front(win)                                     # :183
    imagej.to_front()                                         # :185


def cascade_windows(w_list):
    """cascadeWindows, WindowOrganizer.java:132-163 — `Window ▸ Cascade`.

    Down and right by `(XOFFSET, YOFFSET)` per window from `(XSTART, YSTART)`, starting a
    new column when the next window's *two-thirds* height would pass the bottom of the work
    area. Three things a reading of the shape misses:

    **`xstep` is measured from the first window only** (`:144-148`), so a cascade of a
    narrow image followed by wide ones steps its columns by the narrow one's 80%. And it is
    measured from the first window **that exists**: the `i==0` test is *after* the
    `continue` at `:140-141`, so if `wList[0]`'s image was never shown, `xstep` stays 0 for
    the whole run and every wrapped column lands on the previous one.

    **The two thirds are not the same two thirds.** `:149` tests the height of the window
    about to be placed against `screen.height`, and `:151` tests the width of that same
    window against `screen.width` — one decides *whether* to wrap and the other whether the
    new column would run off the right, and the fallback for the second is
    `XSTART+XOFFSET` (12) rather than `XSTART` (4). So a run that wraps twice on a narrow
    screen does not return to the left margin it started from.

    **`screen.x`/`screen.y` are added at `:156` and nowhere else.** The whole arithmetic is
    in work-area coordinates and the origin is applied once, at the `setLocation`. On this
    desktop both are 0 (`ij1/gui.py`) so no committed cell can tell the two apart, and a
    second monitor is where they would.

    Measured: with the 16x16 `second` window and #43's specimen open in that order, the
    specimen lands at `(12, 118)` — `command-effects.tsv:415`, both arms, and the two arms
    differ in the specimen's width without moving the answer, because `cascade` never reads
    a width it has not already stepped past.
    """
    screen = gui.max_window_bounds()                          # :133
    sx, sy, screen_w, screen_h = screen
    x = XSTART                                                # :134
    y = YSTART                                                # :135
    xstep = 0                                                 # :136
    xstart = XSTART                                           # :137
    for i, image_id in enumerate(w_list):                     # :138
        win = get_window(image_id)                            # :139
        if win is None:                                       # :140-141
            continue
        win.set_extended_state(image_window.NORMAL)           # :142
        _wx, _wy, d_width, d_height = win.bounds()            # :143, getSize()
        if i == 0:                                            # :144
            xstep = int(d_width * 0.8)                        # :145
            if xstep > MAXSTEP:                               # :146
                xstep = MAXSTEP                               # :147
        if y + d_height * 0.67 > screen_h:                    # :149
            xstart += xstep                                   # :150
            if xstart + d_width * 0.67 > screen_w:            # :151
                xstart = XSTART + XOFFSET                     # :152
            x = xstart                                        # :153
            y = YSTART                                        # :154
        win.set_location(x + sx, y + sy)                      # :156
        win.to_front()                                        # :157
        x += XOFFSET                                          # :158
        y += YOFFSET                                          # :159
        # `:160-161`, `imp.setIJMenuBar(i==wList.length-1)` — the module docstring's first
        # named absence. Two readers, neither of them live on this platform.


def tile_windows(w_list):
    """tileWindows, WindowOrganizer.java:30-122 — `Window ▸ Tile`.

    Every window gets a cell of the **average** size, laid left to right and wrapped at the
    right edge, with each window zoomed out until it fits its cell. Four readings the source
    is the only place to get:

    **The average, not the minimum.** `:63-66` divides the totals by `nPics` and truncates,
    and `minWidth`/`minHeight`/`allSameSize` (`:32-34`, `:53-58`) are computed on the way
    past and **never read again** — three more variables in this method that decide nothing.
    So two windows of 154 and 170 tile at 162, which is wider than one of them and narrower
    than the other.

    **The height carries `titlebarHeight` and the width carries nothing** (`:47-48`). A
    tile's height is budgeted for decoration ij1 assumes and cannot measure; its width is
    the frame's own. `vspace` then subtracts `YSTART` from the screen height (`:70`) while
    `hspace` subtracts `2*GAP` from the width (`:67`) — the two clamps are not symmetrical
    either, and neither is reachable on a 2560x1392 work area with windows this size.

    **The fitting loop is a sizing search** (`:75-94`). Its `hloc`/`vloc` are discarded at
    `:101-102`; what survives is `tileWidth`/`tileHeight` shrunk by 2% per pass — `(int)(w
    *0.98+0.5)`, which rounds rather than truncates — until one row of `nPics` cells fits.

    **`nColumns` and `nRows` are dead** (`:95-100`); see the module docstring.

    Measured, both arms of `command-effects.tsv:416`: `second` (16x16, frame 154x92) and
    #43's specimen, in that order. Arm a's specimen is 170 wide, the average is 162, and it
    lands at `x=168`; arm b's is 154, the average is 154, and it lands at `x=160`. Both at
    `y=94`, which is `YSTART` — one row, no wrap. The zoom-out loop runs zero times in both,
    because `170*0.85` is 144.5 and the tile is 162: **a window is only shrunk when it is
    more than 18% wider than its share**, and the reference records `img.mag=1` after.
    """
    screen = gui.max_window_bounds()                          # :31
    sx, sy, screen_w, screen_h = screen
    # `minWidth`/`minHeight`/`allSameSize`/`width`/`height` (`:32-35`) are computed by the
    # measuring loop below and read by nothing after it — see the docstring. Only the two
    # totals leave this loop.
    total_width = 0.0                                         # :36
    total_height = 0.0                                        # :37
    tbh = titlebar_height()
    for image_id in w_list:                                   # :38
        win = get_window(image_id)                            # :39
        if win is None:                                       # :40-41
            continue
        # `:42-45`'s unfrozen-plot refusal is the module docstring's second named absence:
        # its test is `win instanceof PlotWindow` and ~~PyFiji has no such class~~ no object
        # `get_window` can answer is one — `imp.win` holds a `ui/` window and
        # `plot_window.open_window` never writes there. See the docstring (#579).
        _wx, _wy, d_width, d_height = win.bounds()            # :46, getSize()
        total_width += d_width                                # :59, w
        total_height += d_height + tbh                        # :60, h = d.height+titlebarHeight
    n_pics = len(w_list)                                      # :62
    average_width = total_width / n_pics                      # :63
    average_height = total_height / n_pics                    # :64
    tile_width = int(average_width)                           # :65
    tile_height = int(average_height)                         # :66
    hspace = screen_w - 2 * GAP                               # :67
    if tile_width > hspace:                                   # :68
        tile_width = hspace                                   # :69
    vspace = screen_h - YSTART                                # :70
    if tile_height > vspace:                                  # :71
        tile_height = vspace                                  # :72
    while True:                                               # :75-94, the sizing search
        hloc = XSTART                                         # :76
        vloc = YSTART                                         # :77
        they_fit = True                                       # :78
        i = 0                                                 # :79
        while True:                                           # :80-89
            i += 1                                            # :81
            if hloc + tile_width > screen_w:                  # :82
                hloc = XSTART                                 # :83
                vloc = vloc + tile_height                     # :84
                if vloc + tile_height > screen_h:             # :85
                    they_fit = False                          # :86
            hloc = hloc + tile_width + GAP                    # :88
            if not (they_fit and i < n_pics):                 # :89
                break
        if not they_fit:                                      # :90
            tile_width = int(tile_width * 0.98 + 0.5)         # :91
            tile_height = int(tile_height * 0.98 + 0.5)       # :92
        if they_fit:                                          # :94
            break
    # `:95-100` — `nColumns`, its `<=0` guard and `nRows`, all three read by nothing.
    hloc = XSTART                                             # :101
    vloc = YSTART                                             # :102
    for i, image_id in enumerate(w_list):                     # :104
        if hloc + tile_width > screen_w:                      # :105
            hloc = XSTART                                     # :106
            vloc = vloc + tile_height                         # :107
        win = get_window(image_id)                            # :109
        if win is not None:                                   # :110
            win.set_extended_state(image_window.NORMAL)       # :111
            win.set_location(hloc + sx, vloc + sy)            # :112
            canvas = win.get_canvas()                         # :113
            while (win.bounds()[2] * 0.85 >= tile_width       # :114
                   and canvas.get_magnification() > 0.03125):
                canvas.zoom_out(0, 0)                         # :115
            win.to_front()                                    # :116
            # `:117-118`, `imp.setIJMenuBar(i==nPics-1)` — see `cascade_windows`.
        hloc += tile_width + GAP                              # :120, outside the null test


class WindowOrganizer:
    """`WindowOrganizer implements PlugIn`, WindowOrganizer.java:9 — the four-arm dispatch."""

    def run(self, arg):
        """run, WindowOrganizer.java:14-28 — and the guard sits between two of the arms.

            if (arg.equals("imagej")) {showImageJ(); return;}
            int[] wList = WindowManager.getIDList();
            if (arg.equals("show")) {showAll(wList); return;}
            if (wList==null) { IJ.noImage(); return; }
            if (arg.equals("tile")) tileWindows(wList);
            else cascadeWindows(wList);

        **`IJ.noImage()` guards two of the four rows and not the other two**, and the order
        is the whole of it. `imagej` returns before the list is fetched, and `show` is
        handed the list *including* a null — `showAll`'s own `wList!=null` at `:172` is
        what makes that safe, and it is the only one of the four arms that tests it. So
        `Window ▸ Show All` with nothing open raises the main window and says nothing,
        while `Window ▸ Cascade` with nothing open puts up ij1's *"There are no images
        open"* and aborts a macro — `IJ.noImage` passes a title, and a titled `IJ.error`
        sets `abortMacro`. See `IJ.no_image`.

        The final `else` is `cascade` by fallthrough rather than by name (`:26-27`), so any
        argument that is not one of the other three cascades. `MENU_ROWS` binds only the
        four ij1 ships.
        """
        if arg == "imagej":                                   # :15
            show_imagej()                                     # :16
            return
        w_list = WindowManager.get_id_list()                  # :17
        if arg == "show":                                     # :18
            show_all(w_list)                                  # :19
            return
        if w_list is None:                                    # :20
            IJ.no_image()                                     # :21
            return                                            # :22
        if arg == "tile":                                     # :24
            tile_windows(w_list)                              # :25
        else:                                                 # :26
            cascade_windows(w_list)                           # :27


#: All four, since #326 — so this equals `set(MENU_ROWS)`, which
#: `tests/test_command_registry.py` requires a multi-label module to declare either way.
BUILT_LABELS = ("Cascade", "Main Window [enter]", "Show All", "Tile")

#: **None of the four is an `IJ_Props.txt` row.** ij1 builds the whole `Window` menu in
#: code — `Menus.addPlugInItem(window, …)` at `Menus.java:234,236,238,239` — which is why
#: `command-inventory.tsv` gives them origin `ij1-source` where a props row reads `rule`.
#: The label at `:236` is assembled (`"Main Window ["+key+"]"`, `key` being `enter` off
#: `:235`), so the string PyFiji binds is the one the *menu* carries and not one this file
#: could have read out of a table.
MENU_ROWS = {
    "Show All": "show",                                       # Menus.java:234
    "Main Window [enter]": "imagej",                          # Menus.java:236
    "Cascade": "cascade",                                     # Menus.java:238
    "Tile": "tile",                                           # Menus.java:239
}
MENU_COMMAND = WindowOrganizer
