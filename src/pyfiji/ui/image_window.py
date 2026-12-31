"""SCAFFOLDING — one image's window, the Qt half of ij.gui.ImageWindow.

**Takes an `ImagePlus`.** It used to take a bare `uint16` plane and a name, which
was enough while nothing could change an image; `Image ▸ Type ▸ 8-bit` changes the
type, the subtitle and the drawn bytes, so the window has to hold the image and
re-read it.

**A stack gets a different class, not a flag.** ij1 has `StackWindow extends
ImageWindow` and picks between them where the image is shown
(`ImagePlus.java:511`); `ui/stack_window.py` is that subclass, and #38 chose the
subclass over a mode deliberately. What is left here is the plain-image window,
plus the three seams the subclass hangs off: `slider_height` (ij1's own field,
`ImageWindow.java:35`), the `selectors` list `_place` lays out, and the two
no-op hooks below.

**The no-ops are the transcription, not a gap.** ij1 guards its slider calls with
`win instanceof StackWindow` (`ImagePlus.java:216,235,2010`); here the base class
simply does nothing, which is the same branch reached the same way. A plain image
has no sliders to grey out and no selector to move, so *doing nothing* is the
correct behaviour rather than an unimplemented one — and it means the marshalled
connection can stay in one place.
"""
import math
import warnings
from pathlib import Path

import shiboken6
from PySide6.QtCore import QEvent, QRect, Qt
from PySide6.QtGui import QColor, QFontMetrics, QPainter
from PySide6.QtWidgets import QApplication, QLabel, QWidget

from pyfiji.ij1 import awt_listener, fonts, image_plus, image_window
from pyfiji.ij1.ij import IJ
from pyfiji.ui import awt_events, theme
from pyfiji.ui.canvas import Canvas, effective_dpr
from pyfiji.ui.command_thread import marshal, run_on_gui_thread
from pyfiji.ui.fonts import ij_font

_ABOUT_IMAGE_TITLE = "About ImageJ"


def _licenses_dir() -> Path:
    """Return the directory containing NOTICE.md, LGPL-3.0.txt, and GPL-3.0.txt."""
    pkg_licenses = Path(__file__).resolve().parent.parent / "licenses"
    if pkg_licenses.is_dir():
        return pkg_licenses
    repo_licenses = Path(__file__).resolve().parents[3] / "licenses"
    if repo_licenses.is_dir():
        return repo_licenses
    return pkg_licenses


class ImageWindow(QWidget, awt_listener.ListenerRegistries):
    #: `ImageWindow.java:114` — *"layout now unless components will be added later"*.
    #: ij1 writes it as a type test inside the base class,
    #: `!(this instanceof StackWindow || this instanceof PlotWindow)`, and this port
    #: writes it as a class attribute for `window_manager.is_frame`'s stated reason: a
    #: class attribute is read without importing the subclass, where `isinstance` here
    #: would make `ui/image_window` import `ui/stack_window`, which imports this one.
    #: Only the **replacing** arm reads it — the fresh-window arm lays out in `__init__`
    #: and in `StackWindow.__init__` respectively, whichever class was built.
    LAYS_OUT_WHEN_REPLACING = True

    def __init__(self, app, imp):
        super().__init__()
        from pyfiji.ui.app_icon import fijera_icon

        self.setWindowIcon(fijera_icon())
        self.app = app
        self.imp = imp
        #: ImageWindow.java:35 — set by `StackWindow.addScrollbars` through
        #: `set_slider_height`, and 0 for a window that has no band.
        self.slider_height = 0
        #: The non-canvas components `ImageLayout` stacks below the image. Empty
        #: here; `StackWindow` fills it. The layout is ij1's *shared* one — it knows
        #: nothing about stacks — so the loop belongs on this class.
        self.selectors = []
        # ij1's `running2` (`ImageWindow.java:58`) is **not** here: it moved to the
        # `ImagePlus`, because `Animator`'s loop condition has to read it from `ij1/`.
        # `paintEvent` reads `imp.animating` for the subtitle branch that ij1 reads
        # `running2` for (`:323`). See `ImagePlus.set_animate`.
        self.canvas = Canvas(self, imp)
        self.canvas.setParent(self)
        iw, ih = imp.width, imp.height
        screen = QApplication.primaryScreen()
        #: `GUI.getMaxWindowBounds(this)` — read once, on the GUI thread, and kept.
        #: `ImageCanvas.canEnlarge` and `ImageWindow.getMaximumBounds` both ask for it
        #: and both are reached from a **command's** thread, where touching a
        #: `QScreen` is not safe. `ij1/gui.py` already says the two toolkits report
        #: the same rectangle (in Qt6 logical/DIP coordinates across HiDPI scales),
        #: so caching it costs nothing but a second monitor being plugged in mid-session.
        if screen is not None:
            scr = screen.availableGeometry()
            self.max_window = (scr.x(), scr.y(), scr.width(), scr.height())
        else:
            self.max_window = (0, 0, 1920, 1080)
        mag = image_window.initial_mag(iw, ih, self.max_window[2], self.max_window[3])
        self.canvas.mag = mag
        #: `ImageWindow.initialMagnification` (`ImageWindow.java:27`, set at `:231-232`
        #: and only when the fit stepped below 1). `Image ▸ Zoom ▸ Original Scale` and
        #: `View 100%` both return early when the magnification is already this, which
        #: is why both rows moved nothing in #43's reference.
        self.initial_mag = mag
        #: The frame's origin, mirrored so `bounds()` can answer off the GUI thread.
        #: `_place` is the only writer and it runs where `self.pos()` is safe to read.
        self.frame_origin = (0, 0)
        #: A frame size `Zoom.setZoom` forced, or `None` while the layout decides —
        #: the same field and the same reason as `image_window.ImageWindow.set_bounds`.
        self._forced = None
        #: The three `java.awt` calls #326 added, queued for the GUI thread. `None`/`False`
        #: means nothing is owed; each is consumed by the slot that applies it, so a second
        #: emit for an unrelated reason cannot re-move or re-raise the window. `set_bounds`
        #: writes `_pending_move` too — see there.
        #:
        #: The last two are **public** and the first is not, because their readers differ:
        #: `_pending_move` is consumed by this widget's own `_geometry_changed`, and the
        #: other two by `MainWindow._front`, which is one slot for every window the `front`
        #: signal can carry and reads them off whichever object arrives.
        self._pending_move = None
        self.pending_front = False
        self.pending_state = None
        #: `ImageWindow.closed`, ImageWindow.java:29 — written by `close()` at `:446` and
        #: read by `closeEvent` below, which is `windowClosing`'s own `:620` guard.
        self.closed = False
        #: `ImageWindow.textGap`, ImageWindow.java:49 — **resolved once, here**, which is
        #: where ij1 resolves it: `textGap = centerOnScreen?0:TEXT_GAP` is a field
        #: initialiser, so it reads the static at construction and every later use is of
        #: the field. `take_center_on_screen` clears the static as `:145` does, so the next
        #: window built gets the ordinary band however this one went.
        #:
        #: Zero means **no info line at all** — `paintEvent` has nothing to draw a subtitle
        #: into and `_place` lifts the canvas by 11 px. `Help ▸ About ImageJ...` is the one
        #: menu row that reaches it, and `command-effects.tsv:425`'s 475-px window is the
        #: evidence; see `ij1/image_window._CENTER_ON_SCREEN`.
        self._raw_text_gap = (0 if image_window.take_center_on_screen()
                              else image_window.TEXT_GAP)
        self.text_gap, self._info_baseline = self._info_line_metrics()
        # ADR 0004 §4(c): when displaying Help > About ImageJ..., attach Qt's LGPLv3
        # copyright notice, license file pointers, and non-affiliation notice below the
        # canvas without altering imp's pixels or 7-member overlay.
        self.about_notice = (
            self._build_about_notice()
            if imp.title == _ABOUT_IMAGE_TITLE
            else None
        )
        self.canvas.fit(int(iw * mag), int(ih * mag))
        self._place()
        # Weakly held, so a closed window is not kept alive by the theme's list.
        theme.subscribe(self.apply_theme)
        self.apply_theme(theme.current_theme())
        # `ImagePlus.repaintWindow` and `StackWindow.setSlidersEnabled` are the
        # image's own two listener seams, and since #32 a command raises both from
        # its worker thread — so they arrive through the Marshal's signals rather
        # than as direct calls. `install_image` is what points the ImagePlus at
        # them; see `ui/command_thread.py`.
        #
        # **ij1 marshals this one too**, and it is the only place it marshals
        # anything: `setSlidersEnabled` wraps its body in `EventQueue.invokeLater`
        # (`StackWindow.java:117-127`) because AWT will not have a `Scrollbar`
        # enabled off the event thread, where it tolerates `statusLine.setText`.
        m = marshal()
        m.repaint.connect(self._repainted)
        m.sliders_enabled.connect(self._sliders_enabled)
        m.animate.connect(self._animate_changed)
        m.geometry.connect(self._geometry_changed)
        self.refresh()

    def apply_theme(self, spec):
        """`theme.subscribe`'s callback. **Chrome only — never `self.canvas`'s pixels.**

        The selector is scoped to this window's class, so the background cannot cascade
        into a child (a `HistogramWindow`'s `Live` button, a `StackWindow`'s scrollbars).
        """
        if not shiboken6.isValid(self):
            return
        self.setStyleSheet(
            f"{type(self).__name__} {{ background-color: rgb{spec.image_window_bg}; }}")
        if self.about_notice is not None and shiboken6.isValid(self.about_notice):
            self.about_notice.setStyleSheet(theme.about_notice_stylesheet(spec))
        self.update()

    # -- ij.gui.ImageWindow, as ij.plugin.Zoom sees it (#295) --------------
    # Six readings and three calls, and `ij1/image_window.ImageWindow` is the second
    # implementation of the same nine. Neither is the other's approximation: that one
    # carries AWT's 42,8,8,8 frame and its small-image margins so #43's `img.win` cells
    # can be checked against a derivation, and this one carries PyFiji's, which is a
    # `TEXT_GAP` band and nothing else (see `ij1/image_window.window_height`).

    def get_canvas(self):
        """`ImageWindow.getCanvas`, ImageWindow.java:506-508 — the **state**, not the widget.

        `ij1/` holds no toolkit, so what a command gets back is the
        `image_canvas.ImageCanvas` this widget paints from. Writing to it and then
        letting `pack()` or `repaint_window()` come back through the Marshal is the
        whole of how a zoom row reaches the screen.
        """
        return self.canvas.state

    def get_image_plus(self):
        """`ImageWindow.getImagePlus`, ImageWindow.java:468-470 — `return imp`.

        One caller and it arrived with [#547](https://github.com/aseeber/PyFiji/issues/547):
        `ij1/sync_windows.synced` asks a window which image it is showing, because the three
        statics `SyncWindows.setC/setZ/setT` are handed an `ImageWindow` and the vector they
        test against holds image **ids**. `self.imp` is the same field under a different name
        and is read directly by eight methods of this class; this is the name ij1 gives a
        caller standing outside.
        """
        return self.imp                                            # ImageWindow.java:469

    def bounds(self):
        """`java.awt.Window.getBounds()` — **derived, and never `self.geometry()`**.

        Two reasons and both are hard. `canEnlarge` runs on a command's own thread,
        where reading a widget's geometry is not defined; and Qt reports the size it
        has *laid out*, which lags the canvas by one `pack()` whenever a command has
        just moved the magnification. The arithmetic is `_place`'s, so this and the
        window a user sees cannot disagree.
        """
        if self._forced is not None:
            return self.frame_origin + self._forced
        c = self.canvas.state
        footer_band = self._about_notice_band(c.dst_width)
        content_w = (max(c.dst_width, image_window.SELECTOR_MIN_WIDTH)
                     if self.about_notice is not None else c.dst_width)
        return (
            *self.frame_origin,
            content_w + 2 * image_window.HGAP,
            image_window.window_height(c.dst_height,
                                       self.get_slider_height() + footer_band,
                                       self.text_gap))

    def insets(self):
        """`ImageWindow.getInsets(true)` for a **frameless** window.

        `super.getInsets()` is all zeros here, so the only term left is the `textGap`
        ij1 adds to the top (`ImageWindow.java:276`) — the info line, which is painted
        rather than laid out. **The small-image margins are not reproduced**, and that
        is not an omission: they exist to pad a canvas out to `MIN_WIDTH` inside a
        frame, and `_place` does no padding, so a window claiming them would report a
        size it does not have.
        """
        return self.text_gap, 0, 0, 0

    def bare_insets(self):
        """`ImageWindow.getInsets(false)` — the same, since there are no margins to drop."""
        return self.insets()

    def get_slider_height(self):
        """`ImageWindow.getSliderHeight`, ImageWindow.java:742-744 — the field below."""
        return self.slider_height

    def max_window_bounds(self):
        """`GUI.getMaxWindowBounds(this)`, cached at construction. See `max_window`."""
        return self.max_window

    def canvas_location(self):
        """`ImageCanvas.getLocation()` — what `_place` moves the canvas to."""
        return image_window.HGAP, self.text_gap + image_window.VGAP

    def initial_magnification(self):
        """`ImageWindow.getInitialMagnification`, ImageWindow.java:253-255."""
        return self.initial_mag

    def pack(self):
        """`Window.pack()` — from a command's thread, through the Marshal.

        `ImageCanvas.zoomIn` calls this five lines after it changes the drawn size, on
        whichever thread the command is running on, and Qt will not have a widget
        resized there. So this drops the forced size (which is what packing *is* — see
        `ij1/image_window.ImageWindow.pack`) and emits; `_geometry_changed` does the
        resizing on the GUI thread. `AutoConnection` means a synchronous
        `executer.run` — a test — still sees it happen immediately.
        """
        self._forced = None
        marshal().geometry.emit(self.imp)

    def update_image(self, imp):
        """`ImageWindow.updateImage`, ImageWindow.java:484-504 — the ij1 twin's #353 method.

        `ImagePlus.setStack` calls it when the new stack's slices are a different size
        from the old ones (`ImagePlus.java:879-880`), which is what `Image ▸ Transform ▸
        Bin...` does to the image it is run on. Without it this widget keeps drawing a
        binned image through the source rectangle of the one it replaced.

        `self.canvas.state` is the same `image_canvas.ImageCanvas` the ij1 twin holds, so
        `:488` is one call here as it is there; `pack()` then emits and
        `_geometry_changed` re-fits the widget and re-places the frame on the GUI thread.

        The band block at `:490-498` is a named absence. This class has no
        `removeScrollbars` — `ui/stack_window.StackWindow` builds its selectors in
        `add_scrollbars` at construction and nothing takes one away — so a stack binned
        down to a single slice keeps a slider it no longer needs. The ij1 twin does draw
        that arm, and `image_window.ImageWindow.update_image` is where to read it.
        """
        if imp is not self.imp:                                  # :485-486
            raise ValueError("imp!=this.imp")
        self.canvas.state.update_image(imp)                      # :488
        self.pack()                                              # :499

    def set_bounds(self, x, y, width, height):
        """`setBounds` — move and force a size, then lay out. See the ij1 twin.

        **The move was declared here and never performed until #326.** This method wrote
        `frame_origin`, `_geometry_changed` never called Qt's `move`, and `_place` overwrote
        the field from `self.pos()` on the next layout — so the window stayed where it was
        and `bounds()` agreed with it, which is why nothing read wrong.

        **Two callers, and only one of them made it a no-op.** `set_size` passes
        `*self.frame_origin` — literally the current origin — and that is the path
        `Zoom.setZoom`'s area-selection branch takes (`Zoom.java:222`, `win.setSize`, not
        `setBounds`). `maximize` is the other, and it passes `maximum_bounds`' rectangle,
        whose origin is `xloc, maxWindow.y` and is generally **not** where the window is. So
        `Image ▸ Zoom ▸ Maximize` resized this window and never moved it, where ij1's
        `setLocationAndSize(rect.x, rect.y, …)` (`ImageWindow.java:727-731`) does both — and
        `image_window.ImageWindow`, the other implementation of #295's protocol, moved
        correctly the whole time, because its `set_bounds` is an assignment to `self.x`.
        A divergence between two implementations of one protocol, on a row that runs.

        `set_location` needed a real move, all three callers now share one, and the
        docstring's first sentence is true for the first time.
        """
        self._pending_move = (x, y)
        self.frame_origin = (x, y)
        self._forced = (width, height)
        marshal().geometry.emit(self.imp)

    def set_size(self, width, height):
        """`Window.setSize`.

        **No `MIN_FRAME_WIDTH` here**, and that is the divergence rather than an
        oversight: Win32's minimum tracking width applies to a decorated top-level
        frame, and this window is frameless. `Zoom ▸ Set... ` therefore gets the size
        ij1 asked for where Fiji gets 136 — the two are different windows, and
        `image_window.MIN_FRAME_WIDTH` is where the measurement that says so lives.
        """
        self.set_bounds(*self.frame_origin, width, height)

    # -- java.awt, as ij.plugin.WindowOrganizer sees it (#326) --------------
    def set_location(self, x, y):
        """`java.awt.Component.setLocation(int,int)` — move, and leave the size alone.

        **The move is pending until the GUI thread takes it**, and it is a field rather
        than a call for the same reason `pack` emits: `Window ▸ Cascade` runs on a
        command's thread and Qt will not have a widget moved there. `_geometry_changed`
        applies it.

        `frame_origin` is written here as well as queued, so `bounds()` — which a command
        may read on the next line, and `tile_windows` does — reports where the window is
        going rather than where it was. That is the same mirror `_place` maintains for the
        size, and the same reason: the arithmetic is the answer, not the widget.
        """
        self._pending_move = (x, y)
        self.frame_origin = (x, y)
        marshal().geometry.emit(self.imp)

    def to_front(self):
        """`java.awt.Window.toFront()` — raise, through the Marshal.

        Carries `WindowManager.toFront`'s un-iconify (`WindowManager.java:642-643`) as
        well, because the guard is `getState()==Frame.ICONIFIED` and only this end can
        read it: minimising is the window manager's doing and nothing tells `ij1/` about
        it. See `ij1/window_manager.to_front` for why the pair is split here and not
        there.
        """
        self.pending_front = True
        marshal().front.emit(self)

    def set_extended_state(self, state):
        """`java.awt.Frame.setExtendedState(int)`, with `NORMAL` as the only caller's value.

        **It rides the `front` signal and does not raise anything**, which is the whole of
        why the far end reads two flags off this widget instead of acting on the signal
        alone. `WindowOrganizer` calls this and then `setLocation` (`:142` then `:156`,
        `:111` then `:112`), never this alone; a slot that raised on every emit would
        reorder every window a `Tile` un-maximises before it has moved it.

        A frameless `QWidget` can still be maximised by the window manager — nothing on
        this window offers it, which is why the state is restored rather than assumed
        clear.
        """
        self.pending_state = state
        marshal().front.emit(self)

    def maximize(self):
        """`ImageWindow.maximize`, ImageWindow.java:575-581 — with this window's insets.

        `self.slider_height` and not the selectors' heights: `getExtraSize`'s loop
        totals exactly what `setSliderHeight` was handed, and reading a widget's
        `height()` here would be a Qt call from a command's thread.
        """
        x, y, w, h = image_window.maximum_bounds(
            self.imp.width, self.imp.height, self.insets(),
            self.max_window, self.slider_height)
        self.set_bounds(x, y, w, h)                       # :728
        self.canvas.state.fit_to_window()                 # :729
        self.pack()                                       # :730

    # -- ImageWindow's replacing constructor, ImageWindow.java:107-131 (#580) ---
    def replace_previous_window(self, previous, open_as_hyperstack, show=None):
        """`ImageWindow.java:107-131` — the arm a second window built over an image that
        already has one takes, and the one thing about it that is **not** a line of that
        file is that it is a method rather than the tail of a constructor.

        `ui/main_window.open_image` is this port's body of `ImageWindow(ImagePlus,
        ImageCanvas)` — its own comment has said so since #38 — so the two reads `:84` and
        `:92` make *before* the registration at `:104-105` are made there, and this is
        everything below it. Called with the window already registered, exactly as ij1
        reaches `:107` with `WindowManager.addWindow(this)` and `imp.setWindow(this)`
        already done.

        **`:108-111` is a fork this port can only take one side of.** `newCanvas` is
        `ic==null` at `:87`, and no caller in this tree passes a canvas: ij1's four
        `new ImageWindow(imp, imp.getCanvas())` lines are `ij.plugin.Converter`'s
        (`:62`, `:65`, `:68`, `:71`), named absent in `ij1/converter.py` since #353. So
        `newCanvas` is **true for every window this port can build**, `:109`'s
        `setLocationAndSize(false)` is what `__init__` has already done through
        `image_window.initial_mag` and `_place`, and `:111`'s `ic.update(previousWindow
        .getCanvas())` — the arm that inherits the outgoing window's magnification and
        source rectangle — has no door. Twenty-five statements with no caller for one of
        them is twenty-three paid and two named; `tests/test_hyperstack_rows.py` asserts
        the absence from the Converter end so that the day a canvas is passed, the arm is
        missing loudly.

        Four behaviours, in ij1's order:

        * **The location is the outgoing window's** (`:112-113`), so the replacement
          lands where the user put the thing it replaces rather than wherever
          `setLocationAndSize` would have put a new window.
        * **Pack and show before registering the close** (`:114-119`), and only for a
          class that has nothing left to add. `LAYS_OUT_WHEN_REPLACING` is `:114`'s type
          test; `StackWindow` sets it false and lays out in its own constructor
          (`StackWindow.java:33,39`), which is why the band is not laid out twice.
          `:116-117`'s `imp.setDeactivated()` is `waitTillActivated`'s half of the macro
          protocol and has no counterpart — `ImagePlus.show` names the same absence.
        * **The title is rewritten** when the canvas has a magnification (`:120-121`),
          which is `ImagePlus.setTitle`'s route to the new window's own title bar: the
          title string does not change, the window showing it does.
        * **`changes` is saved and restored around the close** (`:122-126`), so the
          window being destroyed provably cannot prompt. `ImageWindow.close` reaches
          `image_window.prompts_before_closing` on the way out, and an image a filter has
          modified would otherwise put a *"Save changes?"* dialog on screen in the middle
          of a conversion. **The lock is the other half of the same guard and it is not
          decoration**: `close()` ends in `imp.flush()`, which returns on its first line
          for a locked image (`ImagePlus.java:2488`) — so without `:122`'s
          `lockSilently()` the flush would null `imp.win`, which now points at *this*
          window, and the image would come out of its own replacement with no window at
          all. `ImagePlus.hide`'s docstring is the same pair read from the other side.

        **What `previous.close()` costs this port that it does not cost ij1**, and it is
        the one divergence here worth stating. ij1's `:451` is
        `WindowManager.removeWindow(this)`, which removes **the outgoing window** from an
        `imageList` that already holds the incoming one, so the image never leaves the
        list; `WindowManager` here keys on images (its own docstring says so), so
        `remove_image` takes the image out and `:131`'s `setCurrentWindow` puts it back —
        at the **end** of the list rather than at its old index. An image that was not
        already last therefore moves in `WindowManager.get_image_titles()`. It is
        invisible on this row's committed cell, where `s.tif` is last on both specimens,
        and `tests/test_hyperstack_rows.py` asserts it rather than leaving it to be
        rediscovered.

        `:129`'s `if (this.imp!=null)` is transcribed rather than reduced: `close()` nulls
        the *outgoing* window's `imp` and not this one's, so the guard is true here for
        every input this port can construct — but it is the guard ij1 put in front of the
        one statement that reads the field after a close, and a reader who found it gone
        would have to re-derive why.

        Returns whether it showed the window, so `open_image` does not show it twice.
        """
        from pyfiji.ij1.window_manager import WindowManager

        # `:108-109` — `newCanvas` is always true here; see the docstring. The fit is
        # `__init__`'s, so what is left of `setLocationAndSize(false)` is the location,
        # which the next statement overwrites anyway.
        self.set_location(*previous.bounds()[:2])              # :112-113
        shown = False
        if self.LAYS_OUT_WHEN_REPLACING:                       # :114
            self.pack()                                        # :115
            if show is not None:
                show(self)                                     # :118
                shown = True
        imp = self.imp
        if self.canvas.state.magnification != 0.0:             # :120
            imp.set_title(imp.title)                           # :121
        unlocked = imp.lock_silently()                         # :122
        changes = imp.changes                                  # :123
        imp.changes = False                                    # :124
        previous.close()                                       # :125
        imp.changes = changes                                  # :126
        if unlocked:                                           # :127
            imp.unlock()                                       # :128
        if self.imp is not None:                               # :129
            self.imp.open_as_hyperstack = open_as_hyperstack   # :130
        WindowManager.set_current_image(self.imp)              # :131
        return shown

    # -- ij.gui.ImageWindow.close, ImageWindow.java:415-466 (#501) ----------
    def close(self):
        """`close()` — the widget end of the method `ij1/image_window.ImageWindow.close`
        transcribes statement by statement. Read that docstring first; this one is the
        differences.

        **`dispose()` is the one statement the three implementations do not share**, and
        here it is a `hide()` plus the two lists a Qt session keeps that `ij1/` cannot:
        `MainWindow.image_windows`, which is the widget half of ij1's `imageList`, and the
        widget's own parentless lifetime.

        **This overrides `QWidget.close()` on purpose**, exactly as
        `ui/plug_in_frame.PlugInFrame.close` and `ui/text_window.TextWindow.close` do, and it
        carries their hazard with it: the hide is done directly rather than through
        `QWidget.close()`, which would re-enter `closeEvent` and back into here.

        **The marshalled connections are disconnected and that is not ij1's.** Every
        `ImageWindow` connects four signals on one process-wide `Marshal` (see the
        constructor), and Qt keeps a closed-but-not-deleted widget's connections alive — so a
        later `repaint_window()` on any image would reach a window nobody is looking at and
        `_repainted`'s `imp is self.imp` test would stop discriminating the moment `flush`
        set `self.imp` to `None`. AWT has no equivalent because ij1's listeners are on the
        image, not on a bus. `deleteLater` is not used: a test holds the widget and asserts
        against it after the close.

        `Prefs.saveLocation` (`:458`) is the same named absence here as there, and the same
        predicate decides it — `bounds()` is this widget's derived rectangle, so the guard
        can be evaluated on the command's own thread as `:454` does.
        """
        from pyfiji.ij1 import macro
        from pyfiji.ij1.window_manager import WindowManager

        imp = self.imp
        is_running = imp is not None and imp.animating             # :416
        if imp is not None:
            imp.animating = False                                  # :417
        if imp is None:                                            # :418
            return True
        if is_running:                                             # :420
            IJ.wait(500)
        if image_window.prompts_before_closing(                    # :422-428
                imp, image_window.HAS_APPLICATION,
                macro.is_batch_mode(), IJ.macro_running()):
            if not image_window.raise_save_prompt(imp):            # :429-445
                return False
        self.closed = True                                         # :446
        WindowManager.remove_image(imp)                            # :451
        WindowManager.set_window(None)                             # :451 -> :403
        image_window.save_location_reached(                        # :454-460
            self.bounds(), *self.max_window[2:], IJ.macro_running())
        self._dispose()                                            # :461
        imp.flush()                                                # :462-463
        self.imp = None                                            # :464
        return True                                                # :465

    def _dispose(self):
        """`java.awt.Window.dispose()` — hide, forget, and stop listening.

        A separate method because it is the one part of `close` that is not a line of
        `ImageWindow.java`, and `ui/stack_window.StackWindow` has nothing to add to it: its
        selectors are child widgets of this one and go with it.
        """
        if self in self.app.image_windows:
            self.app.image_windows.remove(self)

        def _qt_teardown() -> None:
            m = marshal()
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", RuntimeWarning)
                for signal, slot in ((m.repaint, self._repainted),
                                     (m.sliders_enabled, self._sliders_enabled),
                                     (m.animate, self._animate_changed),
                                     (m.geometry, self._geometry_changed)):
                    try:
                        signal.disconnect(slot)
                    except (RuntimeError, TypeError):
                        pass
            if shiboken6.isValid(self):
                self.hide()

        run_on_gui_thread(_qt_teardown)

    def closeEvent(self, event):
        """`windowClosing(WindowEvent)`, ImageWindow.java:619-629 — the title-bar X.

            public void windowClosing(WindowEvent e) {
                if (closed) return;
                if (ij!=null) { WindowManager.setCurrentWindow(this); IJ.doCommand("Close"); }
                else { dispose(); WindowManager.removeWindow(this); }
            }

        **ij1 takes the `else` here and PyFiji takes the `if`**, which is the one place in
        this method where `IJ.getInstance()` being null means something other than what it
        means at `:426`. A running Fiji routes the X through the *menu row*, so closing a
        window with the mouse and closing it with `File ▸ Close` are one code path and one
        recorded macro line; ij1's `else` is the applet-and-headless arm that tears the window
        down directly and never reaches `imp.flush()`.

        PyFiji has a `File ▸ Close` row that runs and no `ij.ImageJ` object, so taking the
        `else` literally would give a user two different closes depending on where they
        clicked — one that flushes and one that does not. `image_window.HAS_APPLICATION`'s
        note says the constant is the *save-prompt* reading of `ij!=null`; this is the other
        reading (`is there an application to route through`) and here it is **true**, because
        `executer` is that application. So the X runs the row.
        """
        from pyfiji.ij1 import executer

        # **The registry first here, and it is the one handler where that is right.**
        # `ImageWindow.<init>:96` adds the window as its own `WindowListener` before any
        # plug-in can, so by `AWTEventMulticaster`'s left-first walk ij1's body IS listener
        # zero and the chain below it runs after — which is the order every other handler
        # in this class has. It is inverted here because the body does not return: it runs
        # `File ▸ Close`, which flushes the image and tears the window down, and a
        # `windowClosing` listener called after that would be handed a window that no
        # longer has one. `Orthogonal_Views.windowClosing:904-907` is the live case — it
        # calls `dispose`, which closes the two derived images and unsubscribes from eight
        # registries, all of which need this window's image still to be there.
        awt_events.dispatch(self, "window_closing", awt_events.window_event(self))
        if self.closed:                                            # :620-621
            event.accept()
            return
        from pyfiji.ij1.window_manager import WindowManager

        WindowManager.set_current_image(self.imp)                  # :623
        WindowManager.set_window(None)
        executer.do_command("Close")                               # :624
        if hasattr(event, "ignore") and self.isVisible():
            event.ignore()
        else:
            event.accept()

    def _geometry_changed(self, imp):
        """`pack()`/`setBounds`/`setLocation`'s far end. One signal, every window.

        The move goes **first** and is consumed, so a later `pack` from a zoom does not
        drag the window back to wherever the last explicit move put it — `_place` reads
        `self.pos()` back into `frame_origin` and a user who dragged the window would
        otherwise see it jump on the next repaint.
        """
        if not shiboken6.isValid(self) or imp is not self.imp:
            return
        if self._pending_move is not None:
            self.move(*self._pending_move)
            self._pending_move = None
        c = self.canvas.state
        self.canvas.fit(c.dst_width, c.dst_height)
        if self._forced is None:
            self._place()
        else:
            self.canvas.move(image_window.HGAP,
                             self.text_gap + image_window.VGAP)
            self.resize(*self._forced)
        self.setWindowTitle(image_plus.title_bar(self.imp.title, c.magnification))
        self.update()

    # -- ImageWindow.setSliderHeight, ImageWindow.java:738-740 -------------
    def set_slider_height(self, height):
        """The band's total, pushed here by `StackWindow.addScrollbars` (`:111-113`).

        ij1 uses this field for exactly one thing — reserving the band's height in
        `setLocationAndSize`'s zoom-fit (`ImageWindow.java:220`) — and it is 0 every
        time that runs, because `StackWindow` calls `super()` before
        `addScrollbars`. See `ij1/image_window.initial_mag`'s docstring. Here it is
        what `_place` adds to the window height, which is the use ij1 gets from
        `ImageLayout` recomputing the same sum.
        """
        self.slider_height = height

    def _repainted(self, imp):
        """`ImagePlus.repaintWindow`'s far end. One signal, every window."""
        if not shiboken6.isValid(self):
            return
        if imp is self.imp:
            self.image_changed()

    def _sliders_enabled(self, imp, enabled):
        """`ImagePlus.java:216,235`'s **false** branch: not a StackWindow.

        Locking an image greys its slice sliders out and unlocking restores them, so
        a stack being converted *looks* busy rather than merely being unresponsive.
        A plain image has none, so ij1's `win instanceof StackWindow` skips it — and
        so does this. `StackWindow` overrides.
        """

    def update_slice_selector(self):
        """`ImagePlus.java:2010`'s **false** branch, for the same reason."""

    def _animate_changed(self, imp, animating):
        """`StackWindow.setAnimate`'s `animationSelector!=null` **false** branch.

        A plain image cannot animate — `Animator` refuses one outright
        (`Animator.java:26-27,31-38`) — so there is no icon to repaint.
        """

    def image_changed(self):
        """A command has altered the image: re-read type, pixels and subtitle."""
        self.update_slice_selector()
        self.canvas.refresh_pixels()
        self.refresh()

    #: Stylesheet padding + top border used by `_build_about_notice` (logical px).
    _ABOUT_NOTICE_HPAD = 12   # 6 px left + 6 px right
    _ABOUT_NOTICE_VPAD = 9    # 4 px top + 4 px bottom + 1 px top border
    _ABOUT_NOTICE_FONT_PX = 11

    def _info_line_metrics(self) -> tuple[int, int]:
        """Return ``(text_gap, baseline_y)`` in logical pixels for the info line.

        Preserves ``image_window.TEXT_GAP`` (11 px) whenever the resolved UI
        font's ascent and descent fit cleanly above the 1 px canvas border
        (Windows/macOS Arial 12 px: ascent 11, descent 3 -> ``(11, 11)``), and
        expands only if a cross-platform fallback face (e.g. Linux Liberation
        Sans / DejaVu Sans) needs more vertical room so neither ascenders nor
        descenders clip.
        """
        if self._raw_text_gap <= 0:
            return 0, 0
        fm = QFontMetrics(ij_font(fonts.INFO_LINE_FONT_SIZE))
        baseline = max(self._raw_text_gap, fm.ascent())
        extra_below = max(0, fm.descent() - (image_window.VGAP - 1))
        gap = baseline + extra_below
        return gap, baseline

    def hidpi_metrics(self, dpr: float | None = None) -> dict[str, object]:
        """Diagnostic snapshot of logical/physical sizes and DPR for this window.

        All Qt6 widget geometry is expressed in device-independent logical
        pixels; ``physical_size`` and ``canvas_physical_size`` report the
        corresponding backing-store pixel dimensions at ``dpr`` (defaulting to
        ``effective_dpr(self)``).
        """
        eff_dpr = effective_dpr(self) if dpr is None else float(dpr)
        if not math.isfinite(eff_dpr) or eff_dpr < 1.0:
            eff_dpr = 1.0
        lw, lh = int(self.width()), int(self.height())
        cw, ch = int(self.canvas.width()), int(self.canvas.height())
        return {
            "dpr": eff_dpr,
            "logical_size": (lw, lh),
            "physical_size": (round(lw * eff_dpr), round(lh * eff_dpr)),
            "canvas_size": (cw, ch),
            "canvas_physical_size": (round(cw * eff_dpr), round(ch * eff_dpr)),
            "info_line_height": int(self.text_gap),
            "about_notice_height": (
                int(self.about_notice.height())
                if self.about_notice is not None
                else 0
            ),
        }

    def _build_about_notice(self) -> QLabel:
        """Build the LGPLv3 §4(c) Qt copyright and license notice footer."""
        licenses_dir = _licenses_dir()
        notice_text = (
            "Qt / PySide6: Copyright © The Qt Company Ltd and other contributors (LGPLv3).\n"
            f"License files: licenses/NOTICE.md, licenses/LGPL-3.0.txt, licenses/GPL-3.0.txt "
            f"({licenses_dir})\n"
            "Fijera (formerly PyFiji) is an independent source-available project, not affiliated with or "
            "endorsed by ImageJ or Fiji."
        )
        label = QLabel(notice_text, self)
        label.setObjectName("aboutNoticeFooter")
        label.setWordWrap(True)
        label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        label.setFont(ij_font(self._ABOUT_NOTICE_FONT_PX))
        label.setStyleSheet(theme.about_notice_stylesheet(theme.current_theme()))
        return label

    def _about_notice_height(self, canvas_w: int) -> int:
        """Return the wrapped footer height in logical pixels, or 0 if absent.

        Combines Qt's ``heightForWidth`` / ``sizeHint`` with an explicit
        logical ``QFontMetrics.boundingRect(..., Qt.TextWordWrap, ...)`` floor
        plus stylesheet padding so wrapped text never clips on 125%–200% HiDPI
        scaling or Linux ``Liberation Sans`` metrics.
        """
        if self.about_notice is None or not shiboken6.isValid(self.about_notice):
            return 0
        width = max(canvas_w, image_window.SELECTOR_MIN_WIDTH)
        self.about_notice.ensurePolished()
        self.about_notice.setFixedWidth(width)
        height = self.about_notice.heightForWidth(width)
        if height <= 0:
            height = self.about_notice.sizeHint().height()
        fm = QFontMetrics(self.about_notice.font())
        margins = self.about_notice.contentsMargins()
        content_w = max(
            1,
            width - self._ABOUT_NOTICE_HPAD - margins.left() - margins.right(),
        )
        text_rect = fm.boundingRect(
            QRect(0, 0, content_w, 100_000),
            Qt.TextWordWrap,
            self.about_notice.text(),
        )
        metrics_h = (
            text_rect.height()
            + self._ABOUT_NOTICE_VPAD
            + margins.top()
            + margins.bottom()
        )
        return max(height, metrics_h)

    def _about_notice_band(self, canvas_w: int) -> int:
        """Return the total vertical band (footer + VGAP) reserved for the About notice."""
        if self.about_notice is None or not shiboken6.isValid(self.about_notice):
            return 0
        return self._about_notice_height(canvas_w) + image_window.VGAP

    def _place(self):
        """`ImageLayout.preferredLayoutSize` and `moveComponents`, in client coords.

        The canvas goes at `insets.left+hgap, insets.top+vgap`, where `insets.top`
        ALREADY includes the 11 px text gap — the info line is not a widget, so it
        does not participate in the layout. PyFiji's window is frameless, so the
        side insets contribute nothing and `insets.top` contributes only `textGap`.
        """
        cw, ch = self.canvas.width(), self.canvas.height()
        self.canvas.move(image_window.HGAP,
                         self.text_gap + image_window.VGAP)
        heights = [s.height() for s in self.selectors]
        for sel, y in zip(self.selectors,
                          image_window.selector_origins(ch, heights), strict=False):
            sel.setGeometry(image_window.HGAP, y,
                            image_window.selector_width(cw), sel.height())
        footer_band = 0
        win_w = cw + 2 * image_window.HGAP
        if self.about_notice is not None and shiboken6.isValid(self.about_notice):
            footer_w = max(cw, image_window.SELECTOR_MIN_WIDTH)
            footer_h = self._about_notice_height(cw)
            footer_y = self.text_gap + image_window.VGAP + ch + image_window.VGAP
            if self.selectors:
                last = self.selectors[-1]
                footer_y = last.y() + last.height() + image_window.VGAP
            self.about_notice.setGeometry(image_window.HGAP, footer_y, footer_w, footer_h)
            footer_band = footer_h + image_window.VGAP
            win_w = max(win_w, footer_w + 2 * image_window.HGAP)
        self.resize(win_w,
                    image_window.window_height(ch, self.slider_height + footer_band,
                                               self.text_gap))
        # The mirror `bounds()` answers off the GUI thread (#295). Written here
        # because this method is the one place the frame's geometry is decided, and
        # `self.pos()` is only safe to read from here.
        self.frame_origin = (self.pos().x(), self.pos().y())

    def refresh(self):
        self._place()
        self.setWindowTitle(image_plus.title_bar(self.imp.title, self.canvas.mag))
        self.update()

    def paintEvent(self, _):
        qp = QPainter(self)
        spec = theme.current_theme()
        qp.fillRect(self.rect(), QColor(*spec.image_window_bg))
        # SUBPIXEL ON PURPOSE — do not route this through
        # `pyfiji.ui.painter.text_antialias_on`. ImageWindow.drawInfo calls
        # Java2.setAntialiasedText(g, true) (ImageWindow.java:298), which sets
        # VALUE_TEXT_ANTIALIAS_LCD_HRGB (Java2.java:26), not the greyscale
        # VALUE_TEXT_ANTIALIAS_ON that the toolbar asks for. Qt's default on
        # Windows is subpixel, so this line is already what ij1 draws. An earlier
        # comment here cited MultiLineLabel.java:95, which is a different surface
        # (GenericDialog's message text) and is one of the five greyscale ones.
        if self.text_gap > 0:
            qp.setRenderHint(QPainter.TextAntialiasing, True)
            # 12 px, and it is an absence rather than a literal: at gui.scale 1.0
            # ImageWindow.drawInfo sets no font and inherits the Graphics default,
            # which the JDK fixes at Dialog 12. An earlier version used 9.
            qp.setFont(ij_font(fonts.INFO_LINE_FONT_SIZE))
            qp.setPen(QColor(*spec.image_window_fg))
            imp = self.imp
            c_pos, z_pos, t_pos = imp.position
            qp.drawText(5, self._info_baseline,
                        image_window.subtitle(imp.width, imp.height, imp.bit_depth(),
                                              imp.stack_size(), imp.current_slice,
                                              imp.short_slice_label(),
                                              imp.animating,
                                              hyperstack=getattr(self, "hyper_stack", False),
                                              channels=imp.n_channels,
                                              slices=imp.n_slices,
                                              frames=imp.n_frames,
                                              channel=c_pos,
                                              z_slice=z_pos,
                                              frame=t_pos))
        c = self.canvas
        if image_window.draws_border(c.width(), c.height()):
            qp.setPen(QColor(*spec.image_border))
            qp.drawRect(c.x() - 1, c.y() - 1, c.width() + 1, c.height() + 1)

    def keyPressEvent(self, e):
        """The window's keys, ij1's forwarding, and **the canvas's key registry**.

        `addKeyListener(ij)` at `ImageWindow.java:98` and `ImageCanvas.java:107` is why
        the body below is here rather than delegated: Escape typed over an image reaches
        the same flag as Escape typed over the main window, and PyFiji's own zoom and pan
        keys are this window's.

        **The chain dispatched is the CANVAS's, and that is a divergence with a cause**
        ([#614](https://github.com/aseeber/PyFiji/issues/614)).
        `Orthogonal_Views.java:171` registers its `KeyListener` on the canvas and
        `dispose:598` removes it from the canvas, so in ij1 the keys only reach it while
        the canvas has focus — which `focusGained:937`'s `canvas.requestFocus()` is there
        to make true. `ui/canvas.Canvas` sets no focus policy and never takes focus, so in
        this port a key over an image window arrives *here*. Dispatching to the canvas's
        registry from the window's handler is what makes `:171` reachable at all; the
        window's own key registry is dispatched too and is empty on every window in this
        tree, because `addKeyListener(ij)` is the body above and not a subscription.
        """
        self._key_pressed(e)
        awt_events.dispatch(self.canvas.state, "key_pressed",
                            awt_events.key_event(self.canvas.state, e))
        awt_events.dispatch(self, "key_pressed", awt_events.key_event(self, e))

    def keyReleaseEvent(self, e):
        """Clear Space-bar pan state and dispatch ``key_released`` to canvas and window."""
        if e.key() == Qt.Key_Space and not e.isAutoRepeat():
            self.canvas._space_down = False
        awt_events.dispatch(self.canvas.state, "key_released",
                            awt_events.key_event(self.canvas.state, e))
        awt_events.dispatch(self, "key_released", awt_events.key_event(self, e))

    def changeEvent(self, event):
        """`windowActivated`/`windowDeactivated` and the two iconify callbacks.

        **Qt's `ActivationChange` is AWT's window focus AND its window activation.** AWT
        delivers `focusGained` to a `Window`'s `FocusListener` and `windowActivated` to its
        `WindowListener` for the same gesture — a window coming to the front with the
        keyboard — and `Orthogonal_Views` implements both and does the same thing in each
        (`focusGained:935-939`, `windowActivated:897-899`, both `arrangeWindows(sticky)`).
        So both registries are dispatched here, and `ui/awt_events.DISAGREEMENTS`
        ["window focus"] records why it is this event and not `focusInEvent`: that one
        fires for keyboard focus moving *within* an already-active window, which AWT
        spells as `Component`'s focus and not as `Window`'s.

        `WindowStateChange` carries the *old* state, so the test is on the window's state
        now: AWT's `windowIconified` and `windowDeiconified` are the two edges of
        `Frame.ICONIFIED`, and Qt's `Qt.WindowMinimized` is that bit.
        """
        super().changeEvent(event)
        if event.type() == QEvent.ActivationChange:
            if self.isActiveWindow():
                if self.imp is not None and not self.closed:
                    from pyfiji.ij1 import menus
                    from pyfiji.ij1.window_manager import WindowManager

                    WindowManager.set_current_image(self.imp)
                    WindowManager.set_window(None)
                    menus.update_menus()
                awt_events.dispatch(self, "window_activated",
                                    awt_events.window_event(self))
                awt_events.dispatch(self, "focus_gained",
                                    awt_events.focus_event(self))
            else:
                awt_events.dispatch(self, "window_deactivated",
                                    awt_events.window_event(self))
                awt_events.dispatch(self, "focus_lost",
                                    awt_events.focus_event(self))
        elif event.type() == QEvent.WindowStateChange:
            was_minimised = bool(event.oldState() & Qt.WindowMinimized)
            now_minimised = bool(self.windowState() & Qt.WindowMinimized)
            if now_minimised and not was_minimised:
                awt_events.dispatch(self, "window_iconified",
                                    awt_events.window_event(self))
            elif was_minimised and not now_minimised:
                awt_events.dispatch(self, "window_deiconified",
                                    awt_events.window_event(self))

    def _key_pressed(self, e):
        """ij1's own body. See `keyPressEvent`."""
        if e.key() == Qt.Key_Escape:
            IJ.set_escape_pressed()
            return
        if (self.app is not None
                and hasattr(self.app, "dispatch_shortcut")
                and self.app.dispatch_shortcut(e)):
            return
        if self.canvas.handle_text_key(e):
            return
        if e.key() == Qt.Key_Space:
            self.canvas._space_down = True
            return
        k = e.text()
        has_mod = bool(e.modifiers() & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier))
        if not has_mod and k in ("+", "="):
            self.canvas.zoom(True)
        elif not has_mod and k == "-":
            self.canvas.zoom(False)
        elif e.key() == Qt.Key_Left:
            self.canvas.pan(-10, 0)
        elif e.key() == Qt.Key_Right:
            self.canvas.pan(10, 0)
        elif e.key() == Qt.Key_Up:
            self.canvas.pan(0, -10)
        elif e.key() == Qt.Key_Down:
            self.canvas.pan(0, 10)
