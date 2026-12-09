"""TRANSCRIPTION — ij/plugin/Zoom.java, the eight rows of `Image ▸ Zoom`.

`Zoom` is `ij.plugin.Zoom("in")`, `("out")`, `("orig")`, `("100%")`, `("to")`,
`("set")`, `("max")` and `("scale")` — one class, one submenu, eight arguments and
**exactly** eight rows, which is [#295](https://github.com/aseeber/PyFiji/issues/295)'s
whole scope. Two carry a `Ctrl` accelerator (`Original Scale` Ctrl+4, `View 100%`
Ctrl+5) and two more name a bare key inside the label itself, which is ij1's own
notation for one: `In [+]` and `Out [-]`. `Original Scale` is also one of the twelve
`<popup>` labels, so the class reaches the image window's right-click menu as well as
the bar.

WHERE THE WORK IS, AND IT IS NOT HERE
=====================================
Six of the eight arguments are one line: `ic.zoomIn`, `ic.zoomOut`, `ic.unzoom`,
`ic.zoom100Percent`, `win.maximize`, `ic.setScaleToFit`+`ic.fitToWindow`. The
arithmetic they run is `ij.gui.ImageCanvas`' and `ij.gui.ImageWindow`'s, so it is
transcribed there — `image_canvas.ImageCanvas` and `image_window.ImageWindow` — and
this module is the dispatcher plus the two methods `Zoom` owns outright:
`zoomToSelection` and `setZoom`.

That split is ij1's own and it is what makes the rows testable with no display. The
canvas holds numbers; the window answers a short protocol of readings and three calls;
**neither imports a toolkit**.
`ui/canvas.Canvas` holds one canvas state and paints what it says, and
`image_window.ImageWindow` is a second implementation of the same window protocol that
computes AWT's frame — so #43's recorded `img.mag` and `img.win` cells can be checked
against a derivation. `tests/test_zoom.py` drives all eight rows on both of #43's
specimens and asserts sixteen cells.

WHAT THE REFERENCE SAYS, AND THE ONE ROW WHOSE TIER IS THE PLATFORM'S
=====================================================================
Four rows are recorded **specimen-dependent** (`in`, `out`, `to`, `max`) and four
**invariant** (`orig`, `100%`, `scale`, `set`). Three of the four invariant ones moved
nothing on either specimen and the transcription says why in one word each: `unzoom`
and `zoom100Percent` return immediately when the magnification is already the initial
one and already 1.0 — both true of both preconditions — and `scaleToFit` sets a flag
whose only other reader is `ImageCanvas.resizeCanvas`, which nothing in the reference
resized. Those are **inert cells with a control** (the precondition prints `mag=1`),
which is ADR 0014's fifteenth caution answered rather than triggered.

The fourth is `Set... ` and it is not invariant for any reason ij1 has.
`setZoom`'s area-selection branch asks the frame for
`srcWidth*mag + insets.left + insets.right + HGAP*2`, which is **122** on the 64x64
specimen and **90** on the 96x64 one — two different answers, because the small-image
margins differ. Both rows recorded 136. That is Win32's minimum tracking width, and it
erased a specimen-dependent computation before the reference could see it:
`image_window.MIN_FRAME_WIDTH` carries the evidence and `tests/test_zoom.py`
re-derives 122 and 90 rather than quoting 136 twice. **A row's tier is measured, and
this one measured the platform.**

NOT TRANSCRIBED, EACH BY NAME
=============================
* **`waitUntilActivated`** (`:68-80`), which **all eight** arms reach: `run` calls it
  itself for `in`, `out` and `100%` (`:103`, `:109`, `:118`) and the other five reach
  it inside the method they call (`:54`, `:62`, `:133`, `:157`, `:260`). It polls
  `imp.windowActivated()` for up to a second and its only other effect is an
  `IJ.debugMode` log line — so it is a wait for an AWT `windowActivated` event, and
  PyFiji has no window-activation flag for it to wait on. A transcription that added
  one would be a guard that cannot change an answer, which is `CONTEXT.md`'s twelfth
  caution and the shape mutation testing kills.
* **`Recorder.recordCall`**, at five of `run`'s arms (`:107`, `:113`, `:116`, `:122`,
  `:127`) and twice more in `setZoom` (`:203`, `:205`). `ij.plugin.frame.Recorder` is
  `Plugins ▸ Macros ▸ Record...`'s own class and its own backlog row; every call site
  is inert unless that window is open, and PyFiji cannot open it.
* **`ic instanceof PlotCanvas`** (`:90-93`), which sends `Analyze ▸ Plot Profile`'s
  own canvas down a different zoom entirely. `ij.gui.PlotCanvas` is a subclass PyFiji
  has no class for and `ij.plugin.Profiler` is a backlog ticket of its own, so the
  test is false by construction rather than skipped.
* **`IJ.wait(100)`** at `:64` and `:256`. Two sleeps AWT needs to let a resize settle
  before the next command reads the frame; PyFiji's canvas is not repainted
  asynchronously by this path.

`set(imp, mag)` and `in(imp)` are `set_magnification` and `zoom_in` here: `set` shadows
a builtin and `in` is a keyword, and both are static entry points ij1 offers to
plugins rather than menu rows, so nothing outside this file spells either name.
"""
from __future__ import annotations

from pyfiji.ij1 import generic_dialog, image_canvas, image_window, macro, roi
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.window_manager import WindowManager


class Zoom:
    """Zoom, Zoom.java:10-275. `run(arg)` dispatches on the argument."""

    def run(self, arg):
        """Zoom.run, Zoom.java:82-130 — the eight-way chain, and its shared preamble.

            ImagePlus imp = WindowManager.getCurrentImage();
            if (imp==null) { IJ.noImage(); return; }
            ImageCanvas ic = imp.getCanvas();
            if (ic==null) return;
            ...
            Point loc = ic.getCursorLoc();
            if (!ic.cursorOverImage()) {
                Rectangle srcRect = ic.getSrcRect();
                loc.x = srcRect.x + srcRect.width/2;
                loc.y = srcRect.y + srcRect.height/2;
            }
            int x = ic.screenX(loc.x);
            int y = ic.screenY(loc.y);

        **`ic==null` is a silent return and it is the live arm for most of PyFiji.**
        `ImagePlus.getCanvas` is `win==null?null:win.getCanvas()`, so an image that has
        never been shown answers `None` and every one of the eight rows does nothing at
        all — no dialog, no error, no `NotTranscribed`. That is ij1's behaviour and not
        a shortfall, and it is why `image_plus.ImagePlus.get_canvas` asks the window
        rather than holding a canvas of its own.

        **The centre fallback is the source rectangle's, not the image's** (`:96-98`),
        so with the pointer off the canvas a zoom step recentres on what is on screen
        rather than jumping to the middle of the image. `x` and `y` are then converted
        *back* to screen coordinates for `zoomIn`/`zoomOut`, which convert them to
        image coordinates again — a round trip ij1 makes so that the two entry points
        (`run` and the static `in(imp)`) can share one signature.

        Only `in` and `out` use `x` and `y`. The other six ignore them, and `orig`,
        `100%` and `scale` do not even read the cursor — the preamble runs for all
        eight because it is above the chain.
        """
        imp = WindowManager.current_image                     # :83
        if imp is None:                                       # :84
            IJ.no_image()                                     # :85
            return                                            # :86
        ic = imp.get_canvas()                                 # :88
        if ic is None:                                        # :89
            return
        # `:90-93`'s PlotCanvas fork — see the module docstring.
        loc_x, loc_y = ic.get_cursor_loc()                    # :94
        if not ic.cursor_over_image():                        # :95
            sx, sy, sw, sh = ic.get_src_rect()                # :96
            loc_x = sx + sw // 2                              # :97
            loc_y = sy + sh // 2                              # :98
        x = ic.screen_x(loc_x)                                # :100
        y = ic.screen_y(loc_y)                                # :101
        if arg == "in":                                       # :102
            ic.zoom_in(x, y)                                  # :104
            if ic.get_magnification() <= 1.0:                 # :105
                imp.repaint_window()                          # :106
        elif arg == "out":                                    # :108
            ic.zoom_out(x, y)                                 # :110
            # **`<` here and `<=` three lines up**, and it is the source's. A step out
            # that lands exactly on 1.0 repaints in one arm and not in the other.
            if ic.get_magnification() < 1.0:                  # :111
                imp.repaint_window()                          # :112
        elif arg == "orig":                                   # :114
            self.unzoom(imp)                                  # :115
        elif arg == "100%":                                   # :117
            ic.zoom_100_percent()                             # :119
        elif arg == "to":                                     # :120
            self.zoom_to_selection(imp, ic)                   # :121
        elif arg == "set":                                    # :123
            self.set_zoom(imp, -1, -1, -1)                    # :124
        elif arg == "max":                                    # :125
            self.maximize(imp)                                # :126
        elif arg == "scale":                                  # :128
            self.scale_to_fit(imp)                            # :129

    # -- the statics, Zoom.java:12-66 --------------------------------------
    @staticmethod
    def to_selection(imp):
        """Zoom.toSelection, Zoom.java:12-17 — the static behind `Zoom ▸ To Selection`.

        Silently returns with no canvas, exactly as `run` does.
        """
        ic = imp.get_canvas()                                 # :14
        if ic is not None:                                    # :15
            Zoom().zoom_to_selection(imp, ic)                 # :16

    @staticmethod
    def set_magnification(imp, magnification, x=-1, y=-1):
        """Zoom.set, Zoom.java:19-27 — both overloads, whose only difference is `(x, y)`.

        ij1 writes them as two methods because Java needs two; the two-argument one
        passes `-1, -1`, which `setZoom` reads as *use the image's centre* (`:163-166`).
        A default argument is the same program with one body.
        """
        Zoom().set_zoom(imp, magnification, x, y)             # :21, :26

    @staticmethod
    def zoom_in(imp):
        """Zoom.in, Zoom.java:29-38 — one rung up about the image's centre.

        **Not `run("in")` with the cursor ignored.** This one takes `imp.getWidth()/2`
        — the *image's* middle, converted to screen — where `run` takes the cursor's
        position, or the **source rectangle's** centre when the pointer is off the
        canvas. The image's middle and the source rectangle's coincide only while the
        whole image is visible, which is exactly the state a zoomed-in window is not in.
        """
        ic = imp.get_canvas()                                 # :30
        if ic is None:                                        # :31
            return
        x = ic.screen_x(imp.width // 2)                       # :33
        y = ic.screen_y(imp.height // 2)                      # :34
        ic.zoom_in(x, y)                                      # :35
        if ic.get_magnification() <= 1.0:                     # :36
            imp.repaint_window()                              # :37

    @staticmethod
    def zoom_out(imp):
        """Zoom.out, Zoom.java:40-49 — and note the `<=`.

        `run`'s `out` arm repaints on `< 1.0` (`:111`) and this one on `<= 1.0`
        (`:47`). Same command, two thresholds, and the disagreement is ij1's.
        """
        ic = imp.get_canvas()                                 # :41
        if ic is None:                                        # :42
            return
        x = ic.screen_x(imp.width // 2)                       # :44
        y = ic.screen_y(imp.height // 2)                      # :45
        ic.zoom_out(x, y)                                     # :46
        if ic.get_magnification() <= 1.0:                     # :47
            imp.repaint_window()                              # :48

    @staticmethod
    def unzoom(imp):
        """Zoom.unzoom, Zoom.java:51-57 — `Image ▸ Zoom ▸ Original Scale`."""
        ic = imp.get_canvas()                                 # :52
        if ic is not None:                                    # :53
            ic.unzoom()                                       # :55

    @staticmethod
    def maximize(imp):
        """Zoom.maximize, Zoom.java:59-66 — `Image ▸ Zoom ▸ Maximize`.

        Guarded on the **window** rather than the canvas, which is the one arm of the
        eight that is: `ImageWindow.maximize` needs the frame and not the picture.
        """
        win = imp.win                                         # :60
        if win is not None:                                   # :61
            win.maximize()                                    # :63

    # -- the two methods Zoom owns -----------------------------------------
    def zoom_to_selection(self, imp, ic):
        """zoomToSelection, Zoom.java:132-152 — zoom in until the selection fills the frame.

            Roi roi = imp.getRoi();
            ic.unzoom();
            if (roi==null) return;
            Rectangle w = imp.getWindow().getBounds();
            Rectangle r = roi.getBounds();
            double mag = ic.getMagnification();
            int marginw = (int)((w.width  - mag * imp.getWidth()));
            int marginh = (int)((w.height - mag * imp.getHeight()));
            int x = r.x+r.width/2, y = r.y+r.height/2;
            mag = ic.getHigherZoomLevel(mag);
            while (r.width*mag<w.width-marginw && r.height*mag<w.height-marginh) {
                ic.zoomIn(ic.screenX(x), ic.screenY(y));
                double cmag = ic.getMagnification();
                if (cmag==32.0) break;
                mag = ic.getHigherZoomLevel(cmag);
                w = imp.getWindow().getBounds();
            }

        **`unzoom()` runs before the null test**, so `To Selection` with no selection
        is `Original Scale`. That is the one thing about this method a reading would
        get backwards, and it is the reason the row is not simply inert without a ROI.

        **The margins are frozen at the start and the frame is re-read every step**
        (`:150`), so the loop condition compares a growing frame against a margin taken
        when the window was small. On #43's 96x64 specimen it takes **nine** steps and
        stops at `mag=24` with the canvas 768x512 (`build/probe295c.py` traces them):
        six of the nine enlarge the window, and after `mag=8` `canEnlarge` has run out
        of screen, so the last three shrink the source rectangle and leave the frame
        alone. The recorded frame is 794x594, which is that canvas packed; the whole
        image at 24x would have been 2330 px wide.

        `marginw`/`marginh` are the frame's chrome — width minus the drawn image — and
        `(int)` truncates a double that is already whole. Transcribed as written.

        The `cmag==32.0` break is the ladder's ceiling reached from inside the loop,
        where `zoomIn`'s own `magnification>=32` guard would only stop the *next* step.
        """
        selection = imp.roi                                   # :134
        ic.unzoom()                                           # :135
        if selection is None:                                 # :136
            return
        _wx, _wy, w_width, w_height = imp.win.bounds()        # :137
        r_x, r_y, r_w, r_h = selection.bounds_rect()          # :138
        mag = ic.get_magnification()                          # :139
        marginw = int(w_width - mag * imp.width)              # :140
        marginh = int(w_height - mag * imp.height)            # :141
        x = r_x + r_w // 2                                    # :142
        y = r_y + r_h // 2                                    # :143
        mag = image_canvas.higher_zoom(mag)                   # :144
        while (r_w * mag < w_width - marginw                  # :145
               and r_h * mag < w_height - marginh):
            ic.zoom_in(ic.screen_x(x), ic.screen_y(y))        # :146
            cmag = ic.get_magnification()                     # :147
            if cmag == 32.0:                                  # :148
                break
            mag = image_canvas.higher_zoom(cmag)              # :149
            _wx, _wy, w_width, w_height = imp.win.bounds()    # :150

    def set_zoom(self, imp, mag, x, y):
        """setZoom, Zoom.java:154-257 — `Image ▸ Zoom ▸ Set... `, and **two exits**.

        Albert Cardona's `ZoomExact` plugin, absorbed into ij1 (`:154-155`). The dialog
        offers a percentage and a centre, plus a width and a height when the selection
        is an area — five fields at most, and which five decides which of the two
        bodies below runs.

        **The first body is the live one for every menu click**, because a click with
        no selection still reaches it through `smallImage`: `mag` comes back as 2.0
        from a default of `getMagnification()*200`, and any image that fits on screen
        at 2x is a small image. The second body is reachable from
        `Zoom.set(imp, mag)` with a magnification of 1 or less.

        **`canvasWidth` and `canvasHeight` are frame sizes despite their names**
        (`:217-218`): they add the insets and the gaps and go to `win.setSize`, while
        the *canvas* gets `srcWidth*mag` two lines later. Transcribing the names as
        written keeps a reader's diff against ij1 clean; what they hold is said here.

        **And there is no `pack()` after them**, which is what makes this the one row
        whose frame is a request rather than a layout — and therefore the one row Win32's
        minimum width can clamp. See `image_window.MIN_FRAME_WIDTH`.

        `legacyMacro` (`:210`) keeps a pre-1.52 macro that passed `x=` without `width=`
        out of the first body. It needs macro options with an `x=` in them, so no click
        reaches it and no PyFiji caller can: `IJ.macro_running()` is what gates the read.
        """
        ic = imp.get_canvas()                                 # :158
        if ic is None:                                        # :159-160
            return
        width, height = imp.width, imp.height                 # :161-162
        if x == -1:                                           # :163
            x = width // 2                                    # :164
            y = height // 2                                   # :165
        _src_x, _src_y, src_w, src_h = ic.get_src_rect()      # :167
        selection = imp.roi                                   # :168
        area_selection = False                                # :169
        if selection is not None:                             # :170
            b_x, b_y, b_w, b_h = selection.bounds_rect()      # :171
            x = b_x + b_w // 2                                # :172
            y = b_y + b_h // 2                                # :173
            area_selection = selection.is_area()              # :174
            if area_selection:                                # :175
                _src_x, _src_y, src_w, src_h = b_x, b_y, b_w, b_h   # :176
        win = imp.win                                         # :178
        src_width, src_height = src_w, src_h                  # :179-180
        if mag == -1:                                         # :181
            gd = generic_dialog.GenericDialog("Set Zoom")     # :182
            gd.add_numeric_field("Zoom:", ic.get_magnification() * 200,
                                 0, 4, "%")                   # :183
            gd.add_numeric_field("X center:", x, 0, 5, "")    # :184
            gd.add_numeric_field("Y center:", y, 0, 5, "")    # :185
            if area_selection:                                # :186
                gd.add_numeric_field("Width:", src_w, 0, 5, "")    # :187
                gd.add_numeric_field("Height:", src_h, 0, 5, "")   # :188
            gd.show_dialog()                                  # :190
            # A property here and a method in ij1 — `GenericDialog.was_canceled`
            # says why, and reading it is what aborts a macro.
            if gd.was_canceled:                               # :191
                return
            mag = gd.get_next_number() / 100.0                # :192
            x2 = int(gd.get_next_number())                    # :193
            y2 = int(gd.get_next_number())                    # :194
            # `:195`'s `defaultLocation` decides only which call the Recorder writes
            # down, and the Recorder is not transcribed — so the flag is read and
            # dropped here rather than computed and unused.
            x, y = x2, y2                                     # :196-197
            if area_selection:                                # :198
                src_width = int(gd.get_next_number())         # :199
                src_height = int(gd.get_next_number())        # :200
        x = max(x, 0)                                         # :207
        y = max(y, 0)                                         # :208
        options = macro.get_options() if IJ.macro_running() else None   # :209
        legacy_macro = (area_selection and options is not None          # :210
                        and "x=" in options and "width=" not in options)
        _bx, _by, b_width, b_height = win.max_window_bounds()  # :211
        small_image = (mag > 1.0 and width * mag < b_width      # :212
                       and height * mag < b_height)
        if ((area_selection or small_image or src_width != src_w         # :213
                or src_height != src_h) and not legacy_macro):
            if area_selection and selection.type == roi.RECTANGLE:       # :214
                imp.delete_roi()                              # :215
            top, left, bottom, right = win.insets()           # :216
            canvas_width = int(src_width * mag + right + left  # :217
                               + 2 * image_window.HGAP)
            canvas_height = int(src_height * mag + top + bottom           # :218
                                + 2 * image_window.VGAP + win.get_slider_height())
            ic.set_source_rect((x - src_width // 2, y - src_height // 2,  # :219
                                src_width, src_height))
            ic.set_magnification(mag)                         # :220
            ic.set_size(int(src_width * mag), int(src_height * mag))      # :221
            win.set_size(canvas_width, canvas_height)         # :222
            return                                            # :223
        x = min(x, width - 1)                                 # :225
        y = min(y, height - 1)                                # :226
        if mag <= 0.0:                                        # :227
            mag = 1.0
        ic.set_magnification(mag)                             # :228
        new_width = width * mag                               # :229
        new_height = height * mag                             # :230
        size_w, size_h = ic.dst_width, ic.dst_height          # :231
        if new_width >= size_w and new_height >= size_h:      # :232
            # `Math.round` and not Python's `round`, which is banker's rounding.
            # `image_canvas.java_round` is the one spelling of that; the two places
            # that need it are here and `ImageCanvas.zoomOut`, and a second copy is
            # what `CONTEXT.md` argues against.
            src_width = image_canvas.java_round(size_w / mag)   # :233
            src_height = image_canvas.java_round(size_h / mag)  # :234
            if int(src_width * mag) < size_w:                 # :235-236
                src_width += 1
            if int(src_height * mag) < size_h:                # :237-238
                src_height += 1
            x = x - src_width // 2                            # :239
            y = y - src_height // 2                           # :240
            if x + src_width > width:                         # :241
                x = width - src_width                         # :242
            if y + src_height > height:                       # :243
                y = height - src_height                       # :244
            x = max(x, 0)                                     # :245-246
            y = max(y, 0)
            ic.set_source_rect((x, y, src_width, src_height))  # :247
        else:                                                 # :248
            src_width, src_height = width, height             # :249-250
            ic.set_size(int(new_width), int(new_height))      # :251
            ic.set_source_rect((0, 0, src_width, src_height))  # :252
            win.pack()                                        # :253

    def scale_to_fit(self, imp):
        """scaleToFit, Zoom.java:259-273 — a **toggle**, and the only row that is one.

            if (ic.getScaleToFit()) {
                ic.setScaleToFit(false);
                ic.unzoom();
                IJ.showStatus("Exiting scale to fit mode (resize with 'alt' key to scale to fit)");
            } else {
                ic.setScaleToFit(true);
                ic.fitToWindow();
                IJ.showStatus("Resize window to scale (use 'alt' key as shortcut)");
            }

        **The flag's other reader is `ImageCanvas.resizeCanvas`** (`:751`), which is
        what makes this a *mode* rather than a one-off fit: with it set, every
        subsequent window resize re-fits instead of revealing more of the image. That
        reader is not transcribed — nothing in PyFiji resizes an image window by drag —
        so the flag is set, read back by the toggle, and cleared by `zoomIn` (`:843`),
        which is three of its four ij1 readers and the whole of what a click can show.

        #43 recorded the row as moving nothing on either specimen, and the reason is
        the `else` arm's second line rather than the first: `fitToWindow` computes a
        magnification from the frame it is already packed to, and the frame was packed
        for that magnification. Both preconditions were at `mag=1` with the window at
        its packed size, so `width==dstWidth && height==dstHeight` and `:784-785`
        returns before the source rectangle is touched. The **flag still moved**, and
        no column of the reference can see it — an effect the instrument cannot
        observe, which ADR 0014 calls `NO INSTRUMENT` where it can name it.
        """
        ic = imp.get_canvas()                                 # :261
        if ic is None:                                        # :262-263
            return
        if ic.get_scale_to_fit():                             # :264
            ic.set_scale_to_fit(False)                        # :265
            ic.unzoom()                                       # :266
            IJ.show_status("Exiting scale to fit mode (resize with 'alt' key "
                           "to scale to fit)")                # :267
        else:
            ic.set_scale_to_fit(True)                         # :269
            ic.fit_to_window()                                # :270
            IJ.show_status("Resize window to scale (use 'alt' key as shortcut)")  # :271
        imp.repaint_window()


#: All eight labels this module registers run, and the declaration says so because
#: [#141](https://github.com/aseeber/PyFiji/issues/141)'s contract requires it of every
#: multi-label module. Eight arguments, eight branches, no `NotTranscribed` among them —
#: which is unusual for a class this size and is a property of the class rather than of the
#: work: `Zoom` delegates every one of its rows to `ImageCanvas` or `ImageWindow`, so the
#: arms that would have refused are methods on those two and there are none.
#:
#: **What `BUILT_LABELS` cannot say here is the same thing it cannot say for `Commands`**:
#: it is keyed on the label, and `Set... `'s two bodies are chosen by a *value* — the
#: magnification the dialog comes back with. Both are transcribed, so nothing is hidden;
#: the point is that a per-label declaration is not a per-branch one.
BUILT_LABELS = ("In [+]", "Out [-]", "Original Scale", "View 100%",
                "To Selection", "Set... ", "Maximize", "Scale to Fit")

#: `Zoom`'s eight arguments, each under the label ij1's command table gives it. Seven come
#: from `Menus.java`'s `Image ▸ Zoom` block and `Original Scale` is also one of the twelve
#: `<popup>` rows, which is why it carries an accelerator and a second path.
#:
#: **`"Set... "` has a trailing space and it is load-bearing.** `IJ_Props.txt` gives
#: `ij.plugin.filter.ImageMath("set")` the label `Set...` and this row the label `Set... `;
#: the two are different keys in `executer.COMMANDS` and different rows on the bar, and a
#: transcription that trimmed the string would claim `Process ▸ Math ▸ Set...` for this
#: module and collide with `image_math`'s claim on it. `executer._claim` is what would say
#: so, loudly, at import — which is the check that makes the trailing space safe to state
#: rather than merely to remember.
MENU_ROWS = {
    "In [+]": "in",                                           # Ctrl+Plus
    "Out [-]": "out",                                         # Ctrl+Minus
    "Original Scale": "orig",                                 # Ctrl+4 · also <popup>
    "View 100%": "100%",                                      # Ctrl+5
    "To Selection": "to",
    "Set... ": "set",                                         # NOT "Set..." — see above
    "Maximize": "max",
    "Scale to Fit": "scale",
}
MENU_COMMAND = Zoom
