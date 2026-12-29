"""TRANSCRIPTION — ij/gui/StackWindow.java and ij/gui/ScrollbarWithLabel.java.

A stack's window: the plain image window plus one selector per dimension longer
than 1, each a bar with a 12-px icon west of it. Every dimension here was
**measured** against the running Fiji in #36 rather than read out of ij1, because
the numbers are not ij1's — see `ij1/image_window.py`'s band section and
`docs/wayfinder/stack-window.md`.

**A subclass, not a mode.** ij1 has `StackWindow extends ImageWindow` and chooses
between the two where the image is shown (`ImagePlus.java:511`, `:867-877`); #38
took the subclass deliberately, so `ImageWindow`'s `_sliders_enabled` and
`update_slice_selector` are the no-op branch of ij1's `win instanceof StackWindow`
and the overrides below are the true one. The layout loop stays on the base class,
because `ImageLayout` is shared and knows nothing about stacks.

**The band is a sum.** `addScrollbars` accumulates `preferred.height + VGAP` per
selector (`StackWindow.java:76,89,102`) and pushes the total through
`setSliderHeight` (`:111-113`). One selector cannot tell a sum from an assignment,
which is why #36 measured a three-selector control as well: 66, and the frame
height closes with residual 0 in all three cases.

Three things NOT transcribed, each for a reason worth stating:

  * **The `zSelector` thread.** ij1 gives the slider its own thread that waits on
    `notify()` and does the `setSlice` off the event queue (`:47-48,241-257`), so
    dragging a scrollbar cannot block the EDT while a slice is read. PyFiji's
    planes are in memory for this milestone's import, and adding a second standing
    worker alongside #32's command thread is a threading decision
    [ADR 0009](../../../docs/adr/0009-command-threading.md) owns rather than a
    chrome one. The guard the thread's `run` provides — *don't act if the slice did
    not change* (`:251`) — is kept, in `_slice_changed`.
  * ~~**The hyperstack demotion gauntlet**~~ — **transcribed by #52**, in
    `ij1.image_window.scrollbar_axes`. This entry read *"they read
    `imp.getOpenAsHyperStack()`, a flag PyFiji's `ImagePlus` does not have, so
    there is nothing to demote. Selectors are built straight from the c/z/t
    counts, which is what the gauntlet resolves to once the flag is gone."* The
    last sentence was wrong: with the flag absent ij1 builds **one** bar over the
    whole stack, not one per axis, so building from the counts is the *opposite*
    of what the gauntlet resolves to. #52's three hyperstack rows are 22 or 44 px
    taller for it. The flag is now `ImagePlus.open_as_hyperstack` and this method
    reads the rule rather than the counts.
  * ~~**`SyncWindows`** (`:149-166`)~~ — **transcribed by
    [#547](https://github.com/aseeber/PyFiji/issues/547)**, in `_sync_windows` below.
    This entry read *"neither is chrome, and `SyncWindows` is a plugin frame that does
    not exist"*, which was true for 511 tickets and is the whole of why it waited:
    `syncWindows` is a **publisher** and its subscriber had no class. `:150`'s
    `if (SyncWindows.getInstance()==null) return` is why the wait cost nothing — with
    no window open the method is one read and a return.
  * The mouse wheel's zoom branch (`:171-205`), which is still out, and whose
    `SyncWindows.setZ(this, slice)` at `:202` is this class's **second** publisher.
    `showSlice:221` is the third and lives on the other side of the seam; see
    `ij1/image_window.show_slice`, which names it.
"""
import shiboken6
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QScrollBar, QWidget

from pyfiji.ij1 import image_window, sync_windows
from pyfiji.ij1.executer import do_command
from pyfiji.ui import theme
from pyfiji.ui.image_window import ImageWindow
from pyfiji.ui.painter import QtPainter


class PlayPauseIcon(QWidget):
    """ScrollbarWithLabel.Icon, ScrollbarWithLabel.java:148-231.

    A 12x14 canvas that draws one of three things: a play triangle, a pause pair, or
    a letter. Which one is the `type` char — `'t'` gets the button and anything else
    gets its own letter drawn (`:177-180`), so a **plain z-stack's selector is the
    animation selector** because its label is `'t'`. See
    `ij1.image_window.selector_label`.

    **The box is 12x17 and `paint` covers 12x14.** `BorderLayout.WEST` stretches the
    Canvas to the panel's height and the peer clears the whole box to the
    *background* before `paint` runs, so three rows are background rather than fill.
    Invisible on this desktop because both are white; visible the moment
    `Prefs.blackCanvas` is set. `CONTEXT.md`'s nineteenth caution, and the reason
    #36 committed the icon at both sizes.
    """

    def __init__(self, stack_window, type_char):
        super().__init__()
        self.stack_window = stack_window
        self.type = type_char
        self.setFixedWidth(image_window.ICON_WIDTH)
        # `setFocusable(false)` is set on the selector and its bar (`:124-127`), not
        # on the icon — but a Canvas is not focusable in AWT to begin with, so this
        # is the same end state reached the way Qt reaches it.
        self.setFocusPolicy(Qt.NoFocus)

    def paint(self, qp):
        """Hand a `Painter` to `image_window.draw_slider_icon`.

        The geometry lives on the `ij1/` side, so this method is only the adapter —
        which is also why the stroke normalisation the bars need is `QtPainter`'s
        rather than something re-derived here.
        """
        resolver = theme.slider_icon_color_resolver(theme.current_theme())
        image_window.draw_slider_icon(
            QtPainter(qp, color_resolver=resolver), self.type, self.stack_window.get_animate())  # :193

    def paintEvent(self, _):
        qp = QPainter(self)
        # The peer's clear-to-background, which is what makes the box 12x17 rather
        # than 12x14. Drawn explicitly because Qt does not clear an opaque widget
        # for us the way an AWT peer does.
        qp.fillRect(self.rect(), QColor(*theme.current_theme().image_window_bg))
        self.paint(qp)

    def mousePressEvent(self, e):
        """Icon.mousePressed, ScrollbarWithLabel.java:217-224.

        A letter icon swallows the click entirely (`:218`). The modifier branch runs
        `Animation Options...`, which **opens its dialog** as of
        [#303](https://github.com/aseeber/PyFiji/issues/303) — and, with *Start Animation*
        left ticked as ij1 draws it, comes back through this same widget by starting the
        animation the icon toggles. (~~*"whose `options` branch of `Animator.run` raises, so
        it refuses by name through the same path every unbuilt command takes"*~~ until #303;
        ~~*"needs `GenericDialog`; until #37 lands"*~~ until #153, because #37 landed on
        2026-07-28 and that sentence went on naming it as pending — the stale-issue-
        reference shape [#124](https://github.com/aseeber/PyFiji/issues/124) asked for,
        in the same clause as the stale mechanism.)
        """
        if self.type != "t":                               # :218
            return
        if e.modifiers() & (Qt.AltModifier | Qt.ControlModifier
                            | Qt.MetaModifier):            # :219-221
            do_command("Animation Options...")
        else:
            do_command("Start Animation [\\]")             # :223

    def update_play_pause_icon(self):
        """ScrollbarWithLabel.updatePlayPauseIcon, `:143-145` — `icon.repaint()`."""
        self.update()


class ScrollbarWithLabel(QWidget):
    """ScrollbarWithLabel, ScrollbarWithLabel.java:14-233.

    A `Panel` with `BorderLayout(2, 0)`: the icon at WEST keeping its 12-px
    preferred width, the bar at CENTER taking the rest. Measured on a 1434-wide
    selector: the icon at `0,0 12x17` and the bar at `14,0 1420x17`, so the 2 is
    real and the icon's box takes the panel's full height.

    **The scrollbar's own range is AWT's, and Qt spells it differently.** ij1 builds
    `new Scrollbar(HORIZONTAL, 1, 1, 1, nSlices+1)` — value, *visibleAmount*,
    minimum, maximum — where the reachable values run to `maximum - visibleAmount`,
    i.e. `nSlices`. `QScrollBar` has no visibleAmount: `setRange(1, nSlices)` gives
    the same reachable values, but the **thumb's length** comes from `pageStep`
    rather than from a separate amount. For this milestone they coincide, because a
    17-slice stack's `blockIncrement` is 1 and so is its `visibleAmount`; from 20
    slices up they part company, and Qt's thumb would be `blockIncrement` wide where
    AWT's stays one slice wide. Recorded rather than worked around — the fix is a
    `QProxyStyle` overriding the thumb rect, and nothing this map draws needs it.
    """

    def __init__(self, stack_window, value, minimum, maximum, label,
                 block_increment=1):
        super().__init__()
        self.stack_window = stack_window
        dim_name = {"c": "Channel", "z": "Slice", "t": "Frame"}.get(
            str(label).lower(), str(label)
        )
        self.icon = PlayPauseIcon(stack_window, label)     # :28
        self.icon.setAccessibleName(f"{dim_name} play/pause")
        self.icon.setParent(self)
        self.bar = QScrollBar(Qt.Horizontal, self)         # :26
        self.bar.setAccessibleName(f"{dim_name} slider")
        self.bar.setRange(minimum, maximum)
        self.bar.setValue(value)
        self.bar.setSingleStep(1)                          # setUnitIncrement(1)
        self.bar.setPageStep(block_increment)
        # `setFocusable(false)` — *"prevents scroll bar from blinking on Windows"*
        # (`StackWindow.java:79`), and ADR 0001 pins Windows, so ij1's comment names
        # this branch's bug rather than someone else's.
        #
        # **Both calls are no-ops on Qt 6**, and saying so is the point: `QWidget` and
        # `QScrollBar` already default to `NoFocus`, so mutating these lines away
        # changes nothing and a mutation test proved it. They stay because the state
        # they pin is one AWT had to be *told* — `ScrollbarWithLabel.setFocusable`
        # forwards to the bar (`:124-127`) precisely because AWT's default is the
        # other way — and a Qt style that ever defaults otherwise would reintroduce
        # ij1's blink. `test_the_bar_is_not_focusable_...` asserts the default itself,
        # so the redundancy is measured rather than assumed.
        self.setFocusPolicy(Qt.NoFocus)
        self.bar.setFocusPolicy(Qt.NoFocus)
        self.setFixedHeight(image_window.SELECTOR_HEIGHT)
        self._layout()

    def _layout(self):
        """BorderLayout(2, 0) — WEST at its preferred width, CENTER takes the rest."""
        h = self.height()
        w = image_window.ICON_WIDTH
        self.icon.setGeometry(0, 0, w, h)
        self.bar.setGeometry(w + image_window.ICON_GAP, 0,
                             max(0, self.width() - w - image_window.ICON_GAP), h)

    def resizeEvent(self, _):
        self._layout()

    def setGeometry(self, *args):
        """Lay the children out **synchronously**, because `_place` is `pack()`.

        Qt *posts* `resizeEvent`, so a widget resized by `ImageWindow._place` keeps its
        children where they were until the event loop turns. AWT's `pack()` validates
        the whole tree there and then — so a caller that measured the bar immediately
        after would read 626 px inside an 80 px panel, which is what a test caught.
        """
        super().setGeometry(*args)
        self._layout()

    def update_play_pause_icon(self):
        """ScrollbarWithLabel.updatePlayPauseIcon, `:143-145`."""
        if shiboken6.isValid(self.icon):
            self.icon.update_play_pause_icon()

    # No `setEnabled` override. There was one, forwarding to the bar, and a mutation
    # test showed it did nothing: Qt propagates a parent's disabled state to its
    # children, so `sel.setEnabled(False)` already greys the bar. A comment claiming
    # otherwise sat in `test_command_marshal.py` until the mutation contradicted it —
    # `CONTEXT.md`'s twelfth caution, a line crediting itself with a mechanism it does
    # not implement. AWT needs the forward (`ScrollbarWithLabel` has no such
    # override, but `setFocusable` does exactly that at `:124-127`); Qt does not.


class StackWindow(ImageWindow):
    """StackWindow, StackWindow.java:10-378."""

    # Class attributes, not instance ones, because `super().__init__` connects
    # `_animate_changed` before this constructor's body can run and a QWidget
    # subclass cannot assign anything before `super().__init__`. ij1's are instance
    # fields (`:13,17`) initialised to null, which is the same starting state.
    c_selector = z_selector = t_selector = None            # :13
    animation_selector = None                              # :17
    hyper_stack = False                                    # :21

    #: `ImageWindow.java:114`'s `this instanceof StackWindow`, as the class attribute
    #: `ui/image_window.ImageWindow` declares it. **The band is why**: `addScrollbars`
    #: runs after `super(imp, ic)` returns, so a replacing `ImageWindow` that had packed
    #: and shown at `:115-118` would have sized the frame without the selectors and shown
    #: it before they existed. ij1 lays this class out at `StackWindow.java:33` and shows
    #: it at `:39`, four and ten statements later; here `_place()` and `refresh()` at the
    #: tail of `__init__` are that pack, and `ui/main_window.open_image`'s `display` is
    #: that show.
    #:
    #: `PlotWindow`, the other class `:114` excludes, has no Qt counterpart — ADR 0014's
    #: `Plot Profile` row builds `ij.gui.Plot` and shows its output through
    #: `ImagePlus.show` like any image (#570) — so this is the only override there is.
    LAYS_OUT_WHEN_REPLACING = False                        # :114

    def __init__(self, app, imp):
        super().__init__(app, imp)                         # :28
        self.add_scrollbars(imp)                           # :29
        self._place()                                      # :33, `pack()`
        self.refresh()

    def apply_theme(self, spec):
        """Repaint selector chrome (play/pause icon and bar) on live theme switch."""
        if not shiboken6.isValid(self):
            return
        super().apply_theme(spec)
        for sel in self.selectors:
            if not shiboken6.isValid(sel):
                continue
            if hasattr(sel, "update_play_pause_icon"):
                sel.update_play_pause_icon()
            sel.update()

    # -- StackWindow.addScrollbars, StackWindow.java:51-114 -----------------
    def add_scrollbars(self, imp):
        """One selector per dimension longer than 1, and the band's sum.

        The order is ij1's — c, then z, then t — and so is the odd bit at `:100`:
        `animationSelector` is set to the z selector when its label came out `'t'`
        (`:87`) and then **overwritten** by the t selector if there is one, so a
        hyperstack with frames animates on its t bar and a plain stack on its only
        bar. Measured both ways in #36.
        """
        # `:55-68`'s hyperstack gate decides how many bars there are and what each spans,
        # and it lives in `ij1.image_window` — #52 moved it there so this and
        # `command_survey`'s `img.win` derivation read one rule. Before that both assumed
        # one bar per stack, which is right for every plain stack and wrong for all three
        # of #52's hyperstack rows.
        stack_size = imp.stack_size()
        hyper = bool(imp.open_as_hyperstack)               # :56
        n_dims = (2 + (imp.n_channels > 1)
                  + (imp.n_slices > 1) + (imp.n_frames > 1))   # :59
        if n_dims <= 3 and imp.n_channels != stack_size:   # :60-61
            hyper = False
        if not hyper or imp.n_slices == stack_size:        # :67
            hyper = False
        if imp.n_channels * imp.n_slices * imp.n_frames != stack_size:  # :68
            hyper = False
        self.hyper_stack = hyper
        axes = image_window.scrollbar_axes(
            stack_size, imp.n_channels, imp.n_slices, imp.n_frames,
            imp.open_as_hyperstack, imp.composite)
        slider_height = 0
        for slot, label, n in axes:
            # `:81` — the c selector's block increment is a literal 1, where the other two
            # get `n/10` floored at 1 (`:93-94`, `:106-107`).
            block = 1 if slot == "c" else image_window.block_increment(n)
            selector = self._add_selector(n, label, block)
            slider_height += selector.height() + image_window.VGAP
            if slot == "c":                                # :73-82
                self.c_selector = selector
            elif slot == "z":                              # :83-98
                self.z_selector = selector
                # `:87` — `animationSelector` is the z bar only when its letter came out
                # `'t'`, and is then overwritten by the t bar below if there is one. So a
                # hyperstack with frames animates on its t bar and a plain stack on its
                # only bar. Measured both ways in #36.
                if label == "t":
                    self.animation_selector = selector
            else:                                          # :99-110
                self.t_selector = selector
                self.animation_selector = selector         # :100, overwrites
        self.set_slider_height(slider_height)              # :111-113

    def _add_selector(self, n, label, block):
        sel = ScrollbarWithLabel(self, 1, 1, n, label, block)
        sel.setParent(self)
        sel.bar.valueChanged.connect(
            lambda v, s=sel: self._selector_moved(s, v))
        self.selectors.append(sel)
        return sel

    # -- StackWindow.adjustmentValueChanged, StackWindow.java:129-147 -------
    def _selector_moved(self, selector, value):
        """The three branches, collapsed to the position each one writes.

        Hyperstacks update `(c, z, t)` on `imp.position` (`StackWindow.java:131-143`,
        `setPosition`) before `show_slice` so `set_slice` repaints the moved axis and
        later slider drags preserve the other axes. Non-hyperstack 1D Z/T/C stacks use
        `value` directly as the flat slice index (`1..stack_size()`).
        """
        if self.hyper_stack:
            c, z, t = self.imp.position
            if selector is self.c_selector:                # :131-134
                c = value
            elif selector is self.z_selector:              # :135-137
                z = value
            elif selector is self.t_selector:              # :138-140
                t = value
            n = self.imp.stack_index(c, z, t)              # :142
            if n == self.imp.current_slice and list(self.imp.position) == [c, z, t]:
                return                                     # :251
            if not self.imp.locked:
                self.imp.set_position(c, z, t)
            if image_window.show_slice(self.imp, n):
                self._sync_windows(selector)               # :145-146
            else:
                cur_c, cur_z, cur_t = self.imp.position
                cur = (cur_c if selector is self.c_selector
                       else cur_z if selector is self.z_selector
                       else cur_t)
                prev = selector.bar.blockSignals(True)
                try:
                    selector.bar.setValue(cur)
                finally:
                    selector.bar.blockSignals(prev)
            return
        n = int(value)
        if n == self.imp.current_slice:                    # :251
            return
        # `StackWindow.setSlice`'s locked-image guard, which lives in `ij1/` because
        # `Animator` needs the same one and cannot see a widget.
        if image_window.show_slice(self.imp, n):
            self._sync_windows(selector)                   # :145-146
        else:
            prev = selector.bar.blockSignals(True)
            try:
                selector.bar.setValue(self.imp.current_slice)
            finally:
                selector.bar.blockSignals(prev)

    # -- StackWindow.syncWindows, StackWindow.java:149-166 -----------------
    def _sync_windows(self, source):
        """`syncWindows(Object source)`, StackWindow.java:149-166 — the one publisher
        `ij.plugin.frame.SyncWindows` has in the whole 1.54p tree.

            if (SyncWindows.getInstance()==null) return;
            if (source==cSelector) SyncWindows.setC(this, cSelector.getValue());
            else if (source==zSelector) {
                int stackSize = imp.getStackSize();
                if (imp.getNChannels()==stackSize) SyncWindows.setC(this, ...);
                else if (imp.getNFrames()==stackSize) SyncWindows.setT(this, ...);
                else SyncWindows.setZ(this, ...);
            } else if (source==tSelector) SyncWindows.setT(this, tSelector.getValue());
            else throw new RuntimeException("Unknownsource:"+source);

        **The z selector sends three different events** depending on which axis spans the
        whole stack, because a plain z-stack, a plain channel stack and a plain time series
        all put their one selector in the z slot — `ij1.image_window.selector_label` is the
        same reading from the labelling end. The receiver asks a *different* question
        (`SyncWindows.java:190`, `nSlices==1 && nFrames>1`) and the two disagree on exactly
        one shape; `ij1/sync_windows.display_changed` carries which.

        **Called below `show_slice` and below the did-not-move guard, where ij1 calls it
        above the thread's.** ij1's `:145-146` runs on every adjustment event and its slice
        guard is inside the worker (`:251`); AWT fires no `AdjustmentEvent` for a
        programmatic `setValue` and Qt fires `valueChanged` for one, so the guard above is
        also what stops `update_slice_selector`'s echo from re-entering here. Broadcasting
        above it would send a second, identical event back down every wire the first one came
        up — which is the whole hazard the guard was put there for.

        `:145`'s `if (!running)` is the animation thread's flag and has no counterpart:
        `ij1/animator.py` drives the slice through `image_window.show_slice` rather than
        through a selector, so nothing can reach this method while an animation runs.

        `:165`'s `throw new RuntimeException("Unknownsource:"+source)` is the fourth arm, and
        it is unreachable from here for the same reason it is unreachable in ij1 — the three
        selectors are the only objects this window connects — so it is an `else` that does
        nothing rather than a raise this port invented a way to hit.
        """
        if sync_windows.get_instance() is None:            # :150
            return                                        # :151
        if source is self.c_selector:                      # :152
            sync_windows.set_c(self, source.bar.value())   # :153
        elif source is self.z_selector:                    # :154
            stack_size = self.imp.stack_size()             # :155
            if self.imp.n_channels == stack_size:          # :156
                sync_windows.set_c(self, source.bar.value())   # :157
            elif self.imp.n_frames == stack_size:          # :158
                sync_windows.set_t(self, source.bar.value())   # :159
            else:
                sync_windows.set_z(self, source.bar.value())   # :161
        elif source is self.t_selector:                    # :162
            sync_windows.set_t(self, source.bar.value())   # :163

    # -- StackWindow.updateSliceSelector, StackWindow.java:226-239 ---------
    def update_slice_selector(self):
        """Move the bar to the image's slice, and grow its range if the stack did.

        Honors `StackWindow.java:227`'s `if (hyperStack || zSelector==null || imp==null)
        return` and sizes the plain-stack bar against `imp.stack_size()` (`:229`) so 1D
        T-stacks and 1D C-stacks keep their full range.
        """
        if not shiboken6.isValid(self):
            return
        if self.hyper_stack or self.z_selector is None or self.imp is None:  # :227
            return
        n = self.imp.stack_size()                          # :229
        if self.z_selector.bar.maximum() != n:             # :230-232
            self.z_selector.bar.setRange(1, n)
        self.z_selector.bar.setValue(self.imp.current_slice)

    def image_changed(self):
        """Sync hyperstack selectors to `imp.position` alongside `ImageWindow.image_changed`."""
        if shiboken6.isValid(self) and self.hyper_stack and self.imp is not None:
            c, z, t = self.imp.position
            for sel, pos, limit in (
                (self.c_selector, c, self.imp.n_channels),
                (self.z_selector, z, self.imp.n_slices),
                (self.t_selector, t, self.imp.n_frames),
            ):
                if sel is not None and shiboken6.isValid(sel):
                    prev = sel.bar.blockSignals(True)
                    try:
                        if sel.bar.maximum() != limit:
                            sel.bar.setRange(1, limit)
                        if sel.bar.value() != pos:
                            sel.bar.setValue(pos)
                    finally:
                        sel.bar.blockSignals(prev)
        super().image_changed()

    # -- StackWindow.mouseWheelMoved, StackWindow.java:171-205 -------------
    def wheelEvent(self, e):
        """Zoom with Ctrl/Shift + wheel; otherwise step slices (`StackWindow.java:171-205`)."""
        delta = e.angleDelta().y() or e.angleDelta().x()
        if delta == 0:
            return
        mods = e.modifiers()
        if mods & (Qt.ControlModifier | Qt.ShiftModifier):  # :180-185
            self.canvas.zoom(delta > 0)
            e.accept()
            return
        step = -1 if delta > 0 else 1                      # wheel up -> prev, down -> next
        if self.hyper_stack:
            c, z, t = self.imp.position
            sel = None
            if (mods & Qt.AltModifier) and self.imp.n_frames > 1:
                t = min(max(t + step, 1), self.imp.n_frames)
                sel = self.t_selector
            elif self.imp.n_slices > 1:
                z = min(max(z + step, 1), self.imp.n_slices)
                sel = self.z_selector
            elif self.imp.n_frames > 1:
                t = min(max(t + step, 1), self.imp.n_frames)
                sel = self.t_selector
            elif self.imp.n_channels > 1:
                c = min(max(c + step, 1), self.imp.n_channels)
                sel = self.c_selector
            n = self.imp.stack_index(c, z, t)
            if n != self.imp.current_slice or list(self.imp.position) != [c, z, t]:
                if not self.imp.locked:
                    self.imp.set_position(c, z, t)
                if image_window.show_slice(self.imp, n) and sel is not None:
                    self._sync_windows(sel)                # :202
        else:
            n = min(max(self.imp.current_slice + step, 1), self.imp.stack_size())
            if n != self.imp.current_slice:
                if image_window.show_slice(self.imp, n) and self.z_selector is not None:
                    self._sync_windows(self.z_selector)    # :202
        e.accept()

    def _key_pressed(self, e):
        """Step slices on `<`/`,` and `>`/`.` (`Animator.nextSlice`/`previousSlice`)."""
        k = e.text()
        key = e.key()
        mods = e.modifiers()
        is_prev = k in ("<", ",") or key in (Qt.Key_Less, Qt.Key_Comma)
        is_next = k in (">", ".") or key in (Qt.Key_Greater, Qt.Key_Period)
        if (is_prev or is_next) and not (mods & Qt.MetaModifier):
            step = -1 if is_prev else 1
            alt_down = bool(mods & Qt.AltModifier)
            ctrl_down = bool(mods & Qt.ControlModifier)
            if self.hyper_stack:
                c, z, t = self.imp.position
                sel = None
                if (
                    self.imp.n_channels > 1
                    and not ((self.imp.n_slices > 1 or self.imp.n_frames > 1)
                             and (ctrl_down or alt_down))
                ):
                    c = min(max(c + step, 1), self.imp.n_channels)
                    sel = self.c_selector
                elif self.imp.n_slices > 1 and not (self.imp.n_frames > 1 and alt_down):
                    z = min(max(z + step, 1), self.imp.n_slices)
                    sel = self.z_selector
                elif self.imp.n_frames > 1:
                    t = min(max(t + step, 1), self.imp.n_frames)
                    sel = self.t_selector
                n = self.imp.stack_index(c, z, t)
                if n != self.imp.current_slice or list(self.imp.position) != [c, z, t]:
                    if not self.imp.locked:
                        self.imp.set_position(c, z, t)
                    if image_window.show_slice(self.imp, n) and sel is not None:
                        self._sync_windows(sel)
            else:
                delta = step * 10 if alt_down else step    # Animator.java:285,314
                n = min(max(self.imp.current_slice + delta, 1), self.imp.stack_size())
                if n != self.imp.current_slice:
                    if image_window.show_slice(self.imp, n) and self.z_selector is not None:
                        self._sync_windows(self.z_selector)
            return
        super()._key_pressed(e)

    # -- StackWindow.setSlidersEnabled, StackWindow.java:117-127 -----------
    def _sliders_enabled(self, imp, enabled):
        """The marshalled far end; `ImageWindow`'s is the not-a-StackWindow branch."""
        if not shiboken6.isValid(self):
            return
        if imp is self.imp:
            self.set_sliders_enabled(enabled)

    def set_sliders_enabled(self, b):
        """Every selector, which is how ADR 0009's locked image looks busy.

        #36 captured the greyed band as well as the enabled one — 1440 px apart —
        so this state has pixels rather than an assumption behind it.
        """
        if not shiboken6.isValid(self):
            return
        for sel in self.selectors:                         # :120-124
            if shiboken6.isValid(sel):
                sel.setEnabled(b)

    # -- StackWindow.getNScrollbars, StackWindow.java:352-358 --------------
    def n_scrollbars(self):
        return len(self.selectors)

    # -- StackWindow.setAnimate / getAnimate, StackWindow.java:342-350 -----
    def _animate_changed(self, imp, animating):
        """`setAnimate`'s repaint half, arriving marshalled.

        The **whole window**, not only the icon: the subtitle drops to bare `n/N`
        while animating (`ImageWindow.java:323-325`), so ij1's single
        `updatePlayPauseIcon()` is enough there only because every slice change
        repaints the window anyway. Starting an animation on a one-slice-per-second
        stack would otherwise leave the old subtitle up until the first tick.
        """
        if not shiboken6.isValid(self):
            return
        if (imp is not self.imp or self.animation_selector is None
                or not shiboken6.isValid(self.animation_selector)):  # :343
            return
        self.animation_selector.update_play_pause_icon()            # :344
        self.update()

    def get_animate(self):
        """StackWindow.getAnimate, `:348-350` — what `Icon.paint` asks (`:193`).

        Kept on the window so the icon reads it the way ij1's does, even though the
        flag itself now lives on the `ImagePlus`.
        """
        return self.imp.get_animate()
