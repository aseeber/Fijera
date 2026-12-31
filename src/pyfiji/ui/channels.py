"""SCAFFOLDING — the Channels window, Qt over `ij1/channels.py`.

Scaffolding rather than measured, and `ui/color_picker.py`'s distinction applies word for
word: everything that decides *content* is transcribed and lives next door — how many
checkboxes the column gets, which `MODES` entry the `Choice` opens on, what each popup item
dispatches — and what is here is Qt assembling those into a window. **The window's own pixels
have no reference.** ij1's is an AWT `Dialog` holding a `Choice`, a column of `Checkbox`es and
a right-aligned `Panel` of two `TrimmedButton`s in a `GridBagLayout` (`Channels.java:61-118`)
and `pack()`ed, and nothing has captured what that comes out as at scale 1.0 on Windows; a
dialog's pixels against Fiji's are [#201](https://github.com/aseeber/PyFiji/issues/201)'s
shape, not [#535](https://github.com/aseeber/PyFiji/issues/535)'s.

THE THREE `isMacOSX` TERNARIES ARE ONE RULING AND IT IS ADR 0001'S
===================================================================
`margin` (`:71-72`), `hgap` (`:101`) and the `TrimmedButton` trim at `:103` and `:108` are
four reads of `IJ.isMacOSX()` in sixty lines, and every one takes the else-arm on the target
ADR 0001 pins — 32, 5, 0 and 0. They are written as the constants rather than as a platform
test, because a test whose answer is fixed by an ADR reads to every instrument in `tools/` as
live code with an untaken branch. The same decision `ij1/gui.py` takes about
`GraphicsEnvironment.isHeadless()`, and the inverse of the arm it keeps.

**The trim being 0 is what makes `TrimmedButton` a `QPushButton`.** That class is 28 lines and
its whole subject is subtracting its trim from the minimum width (`TrimmedButton.java:20-22`),
with `getPreferredSize` returning that same value (`:24-26`); at a trim of 0 both are
`super.getMinimumSize()` and the class is an AWT `Button`. The constructor zeroes the trim
itself on any look-and-feel but Mac's (`:11-16`), so the field is 0 on ADR 0001's target twice
over — once from the argument and once from that guard. The absence is named in
`ij1/channels.py` and costs this window nothing it could measure.

WHY THE POPUP IS A `QMenu` HELD ON THE INSTANCE AND NOT A CONTEXT MENU POLICY
=============================================================================
`:118`'s `add(pm)` attaches the `PopupMenu` to the dialog and `:291`'s `pm.show(this, bloc.x,
bloc.y)` pops it **at the More » button's own location within the dialog** — not at the
pointer, and not under the button. A `Qt.CustomContextMenu` policy would put it at the
pointer and lose the second of those facts, so the menu is built once, held, and `popup()`ed
at the button's position mapped to the screen.

WHAT THE CHECKBOXES SHOW, AND HOW THEY SYNC
===========================================
Every box is constructed checked (`:88`), and `update_from_image` immediately syncs each
box to `channels.active_states(ci, len(self.checkbox))` (`:145-147`) with Qt's `toggled`
signal blocked so programmatic sync never re-enters `_checkbox_toggled`. In `COMPOSITE`
mode, each box reflects and toggles `CompositeImage.getActiveChannels()` (`:254-255`); in
`COLOR` or `GRAYSCALE` mode, only the active channel's box is checked and clicking any box
selects that channel (`:266`).
"""
import shiboken6
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QMenu,
    QPushButton,
    QWidget,
)

from pyfiji.ij1 import channels, gui, html_dialog, imagej
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui.command_thread import marshal_thread_is_current, run_on_gui_thread
from pyfiji.ui.fonts import ij_font
from pyfiji.ui.generic_dialog import _imagej_screen
from pyfiji.ui.plug_in_dialog import PlugInDialog

#: `:70-73` — `Insets(10, margin, 10, margin)` with `margin = 32` off ADR 0001's platform.
#: The `Choice` row's four margins, and the widest insets in the window.
CHOICE_INSETS = (10, 32, 10, 32)

#: `:89` — `Insets(0, 25, i<nCheckBoxes-1?0:10, 5)`. The bottom is 0 for every box but the
#: last, which gets 10; the ternary is the one thing about this ladder that is not a constant.
CHECKBOX_INSETS = (0, 25, 5)

#: `:96` — `Insets(0, 15, 10, 15)`, the button panel's.
PANEL_INSETS = (0, 15, 10, 15)

#: `:102` — `FlowLayout(FlowLayout.RIGHT, hgap, 0)`, with `hgap = 5` off ADR 0001's platform.
PANEL_HGAP = 5


class ChannelsWindow(PlugInDialog):
    """`Image ▸ Color ▸ Channels Tool...`, and the second window built on
    `ui/plug_in_dialog.PlugInDialog`.

    ij1's layout, top to bottom (`:61-118`): a single-column `GridBagLayout` holding the mode
    `Choice`, then one `Checkbox` per channel, then a right-aligned `Panel` of the `Help` and
    `More »` buttons, with a `PopupMenu` attached to the dialog itself.
    `Channels.java:52-129` is the constructor this is the second half of —
    `ij1/channels.Channels.run` is the first half and the door a click opens.
    """

    def __init__(self, parent=None):
        super().__init__(channels.WINDOW_TITLE, parent)       # :53, super("Channels")

        # `:58`'s `ImageJ ij = IJ.getInstance()` is read only to pass to the five
        # `addKeyListener` calls, which `ij1/channels.py` names as absent — so it has no
        # statement here.
        WindowManager.add_window(self)                        # :59
        # `:60`'s `instance = this` is the assignment in `ij1/channels.Channels.run`.

        # `:61-63` — `GridBagLayout`, one column, `y` counting rows.
        grid = QGridLayout(self)
        grid.setSpacing(0)
        grid.setContentsMargins(0, 0, 0, 0)
        y = 0                                                 # :64

        # `:74-80` — the seven-item mode `Choice`, selected at 0 before `update()` moves it.
        self.choice = QComboBox(self)                         # :74
        self.choice.setAccessibleName("Display mode")
        self.choice.addItems(list(channels.MODES))            # :75-76
        self.choice.setCurrentIndex(0)                        # :77
        # `:78`'s `choice.addItemListener(this)`. **Connected after `:77`'s select and
        # guarded in `_select_mode`**, because AWT's `Choice.select(int)` fires no
        # `ItemEvent` and Qt's `setCurrentIndex` does emit `currentIndexChanged`: left
        # alone, `update`'s sync at `:162` would re-enter `itemStateChanged` and set the
        # mode it had just read, turning a repaint into a write. See `_select_mode`.
        self.choice.currentIndexChanged.connect(self._choice_selected)
        self.choice.setFont(ij_font(imagej.UI_FONT_SIZE))
        grid.addWidget(self.choice, y, 0)                     # :80
        grid.setRowMinimumHeight(y, 0)
        self._set_margins(self.choice, CHOICE_INSETS)         # :73
        y += 1                                                # :66

        # `:82-94` — the checkbox column, as long as the current image has channels.
        ci = channels.get_image()                             # :82
        count = channels.checkbox_count(ci)                   # :83-85
        self.checkbox = []                                    # :86
        for i in range(count):                                # :87
            box = QCheckBox(f"Channel {i + 1}", self)         # :88
            box.setAccessibleName(f"Channel {i + 1}")
            box.setChecked(True)                              # :88, the `true` argument
            box.setFont(ij_font(imagej.UI_FONT_SIZE))
            top, left, right = CHECKBOX_INSETS                # :89
            box.setContentsMargins(left, top,
                                   right, 0 if i < count - 1 else 10)
            grid.addWidget(box, y, 0)                         # :91
            # `:92`'s `addItemListener` — `toggled` carries the new state, which is
            # `cb.getState()` at `:255`, so the two signals agree about what an event means.
            box.toggled.connect(
                lambda checked, index=i: self._checkbox_toggled(index, checked))
            self.checkbox.append(box)
            y += 1                                            # :90

        # `:96-111` — the button panel: a `FlowLayout(RIGHT, 5, 0)` with `Help` then `More »`.
        # `:106` adds the help button and `:107` adds the panel, then `:111` adds the more
        # button to the already-added panel, so the children are `[Help, More »]` however the
        # statements are ordered.
        panel = QWidget(self)                                 # :100
        row = QHBoxLayout(panel)                              # :102
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(PANEL_HGAP)                            # :102
        row.addStretch(1)                                     # FlowLayout.RIGHT
        self.help_button = QPushButton(channels.HELP_BUTTON, panel)      # :103
        self.help_button.setAccessibleName("Channels Help")
        self.help_button.clicked.connect(self._help)          # :104
        row.addWidget(self.help_button)                       # :106
        self.more_button = QPushButton(channels.MORE_LABEL, panel)       # :108
        self.more_button.setAccessibleName("More channel actions")
        self.more_button.clicked.connect(self._more)          # :109
        row.addWidget(self.more_button)                       # :111
        grid.addWidget(panel, y, 0)                           # :107
        self._set_margins(panel, PANEL_INSETS)                # :96

        self.update_from_image()                              # :112

        # `:114-118` — the fourteen-item popup, built once and attached to the dialog.
        self.popup = QMenu(self)                              # :114
        self.popup.setFont(ij_font(imagej.UI_FONT_SIZE))      # :115, GUI.scalePopupMenu
        for item in channels.MORE_ITEMS:                      # :116-117
            self._add_popup_item(item)

        # `:120`'s `addKeyListener(ij)` is the main window's key handling, absent.
        self.adjustSize()                                     # :123, pack()
        self._place()                                         # :124-128
        self.setFixedSize(self.size())                        # :121, setResizable(false)
        # `:122`'s `GUI.scale(this)` is the font, taken per widget above.
        # `:129`'s `show()` is `ui/main_window._build_plug_in_frame`, for the reason that file
        # gives: the suite builds these windows and never paints on anybody's desktop.

    @staticmethod
    def _set_margins(widget, insets):
        """One `GridBagConstraints.insets` assignment, as Qt content margins.

        AWT's `Insets` is `(top, left, bottom, right)` and Qt's `setContentsMargins` is
        `(left, top, right, bottom)`, which is the same four numbers in a different order and
        the one conversion in this file worth doing in a named place rather than four times
        inline.
        """
        top, left, bottom, right = insets
        widget.setContentsMargins(left, top, right, bottom)

    def _add_popup_item(self, item):
        """addPopupItem, Channels.java:170-174.

            MenuItem mi = new MenuItem(s);
            mi.addActionListener(this);
            pm.add(mi);

        `MORE_ITEMS[6]` is `"-"`, which AWT draws as a separator and fires no action for;
        `channels.popup_command` answers `None` for it and this adds a `QMenu` separator
        instead of an action, so the two toolkits agree that it is not clickable.
        """
        if channels.popup_command(item) is None:
            self.popup.addSeparator()
            return
        self.popup.addAction(item, lambda checked=False, label=item:
                             self._popup_chosen(label))

    def _select_mode(self, index):
        """`:162`'s `choice.select(index)`, with Qt's extra event suppressed.

        **AWT's `Choice.select(int)` fires no `ItemEvent` and Qt's `setCurrentIndex` emits
        `currentIndexChanged` whoever moved it.** So the one statement that ends `update` would,
        left alone, re-enter `itemStateChanged` and *write back* the mode it had just read —
        and not harmlessly: `choice_selected` reaches `should_set_prop`, so a plain composite
        synced to `Composite` would be stamped with `CompositeProjection=Sum`, which is exactly
        the state `:220`'s guard exists to avoid. A repaint would have changed the image.

        `blockSignals` is the narrowest fix that matches AWT's semantics rather than working
        around them: the programmatic selection is silent in both toolkits afterwards, and a
        *user's* selection still emits. The alternative — a re-entrancy flag — would leave the
        signal firing and make the suppression a property of this class rather than of the
        statement.
        """
        if not shiboken6.isValid(self.choice):
            return
        blocked = self.choice.blockSignals(True)
        try:
            self.choice.setCurrentIndex(index)                # :162
        finally:
            self.choice.blockSignals(blocked)

    def _sync_checkboxes(self, states):
        """`:145-147`'s `checkbox[i].setState(active[i])`, with Qt's extra event suppressed.

        AWT's `Checkbox.setState(boolean)` fires no `ItemEvent`, whereas Qt's `setChecked`
        emits `toggled` whenever the state changes. Blocking signals per widget mirrors
        `_select_mode` so programmatic syncs never re-enter `_checkbox_toggled`.
        """
        for box, state in zip(self.checkbox, states, strict=False):
            if not shiboken6.isValid(box):
                continue
            blocked = box.blockSignals(True)
            try:
                box.setChecked(bool(state))                   # :147
            finally:
                box.blockSignals(blocked)

    def update_from_image(self):
        """update, Channels.java:132-163 — the sync, and the rebuild it can turn into.

        **Not named `update`, and the rename is forced rather than chosen.** ij1's method is
        `public void update()`; `QWidget.update()` is Qt's own repaint request, called by the
        toolkit's paint machinery and by every `ui/` caller that wants a widget redrawn, so
        binding ij1's body to that name would run a channel-count check and a possible window
        rebuild on every repaint. `close()` next door *is* overridden on purpose
        (`ui/plug_in_frame.PlugInFrame.close` says so), which is the contrast: an override is
        a decision about one method, and this one cannot be taken. `channels.update_channels`
        calls this name, so `Channels.java:167`'s `instance.update()` still resolves to one
        method and only its spelling moved.

            CompositeImage ci = getImage();
            if (ci==null || checkbox==null) return;
            if (nChannels!=n && nChannels<=MAX_CHANNELS) { instance=null; location=...;
                                                           close(); new Channels(); return; }
            boolean[] active = ci.getActiveChannels();
            for (...) checkbox[i].setState(active[i]);
            ... choice.select(index);

        `:145-147` syncs the checkbox column from `channels.active_states(ci, n)` through
        `_sync_checkboxes` with signals blocked so syncing never re-enters `_checkbox_toggled`.

        The rebuild arm (`:139-143`) is live and is the reason this class holds its checkbox
        count: the column's length is fixed at construction, so a channel count that moved
        needs a new window rather than a new row. It closes **before** it builds, and the
        `location` it saves one statement earlier is what puts the replacement where the
        original was.
        """
        if not marshal_thread_is_current():
            run_on_gui_thread(self.update_from_image)
            return
        if not shiboken6.isValid(self):
            return
        ci = channels.get_image()                             # :133
        if ci is None or not self.checkbox:                   # :134
            return                                            # :135
        if channels.channel_count_changed(ci, len(self.checkbox)):       # :137-138
            channels.closed()                                 # :139
            channels.close_position(self._position())         # :140
            self.close()                                      # :141
            if channels.show_listener is not None:
                channels.instance = channels.show_listener()  # :142
            return                                            # :143
        self._sync_checkboxes(
            channels.active_states(ci, len(self.checkbox)))   # :145-147
        self._select_mode(channels.mode_index(ci))            # :148-162

    # -- the widgets -------------------------------------------------------
    def _checkbox_toggled(self, index, checked):
        """`:249-277`, through `channels.checkbox_toggled`.

        `:185-203`'s preamble runs first and for this widget too: ij1 asks it at the top of
        `itemStateChanged`, before it has looked at the source, so a checkbox on a plain image
        offers the same conversion a `Choice` does.
        """
        if not self._converted():
            return
        ci = channels.get_image()
        channels.checkbox_toggled(index, checked)
        if ci is not None:
            from pyfiji.ij1 import composite_image, recorder
            from pyfiji.ij1.ij import IJ

            if IJ.recording():                                     # :256-272
                if ci.display_mode == composite_image.COMPOSITE:
                    active = composite_image.get_active_channels(ci)
                    bits = "".join(
                        "1" if active[c] else "0" for c in range(ci.n_channels)
                    )
                    if recorder.script_mode():
                        recorder.record_call(f'imp.setActiveChannels("{bits}");')
                    else:
                        recorder.record("Stack.setActiveChannels", bits)
                else:
                    if recorder.script_mode():
                        recorder.record_call(f"imp.setC({index + 1});")
                    else:
                        recorder.record("Stack.setChannel", index + 1)
        if channels.instance is not self:
            self.update_from_image()

    def _choice_selected(self, index):
        """`:207-248`, through `channels.choice_selected`."""
        if not self._converted():
            return
        cmode = channels.choice_selected(index)
        if cmode is not None:
            from pyfiji.ij1 import composite_image, recorder
            from pyfiji.ij1.ij import IJ

            if IJ.recording() and index != channels.DIVIDER:       # :228-248
                _mode_val, cstr = channels.mode_for_index(index)
                if recorder.script_mode():
                    script_modes = {
                        composite_image.COMPOSITE: "IJ.COMPOSITE",
                        composite_image.COLOR: "IJ.COLOR",
                        composite_image.GRAYSCALE: "IJ.GRAYSCALE",
                    }
                    mode_str = script_modes.get(cmode, "IJ.COMPOSITE")
                    if cstr is not None:
                        recorder.record_call(
                            f'imp.setProp("CompositeProjection", "{cstr}");'
                        )
                    recorder.record_call(f"imp.setDisplayMode({mode_str});")
                else:
                    macro_modes = {
                        composite_image.COMPOSITE: "composite",
                        composite_image.COLOR: "color",
                        composite_image.GRAYSCALE: "grayscale",
                    }
                    mode_str = macro_modes.get(cmode, "composite")
                    if cstr is not None:
                        recorder.record_string(
                            f'Property.set("CompositeProjection", "{cstr}");\n'
                        )
                    recorder.record("Stack.setDisplayMode", mode_str)
        if channels.instance is not self:
            self.update_from_image()

    def _converted(self):
        """`:185-203` — the non-composite preamble both widget arms share.

        `channels.convert_prompt` is the ladder; this is the two widgets it chooses between.
        **`IJ.doCommand("Make Composite")` is asynchronous in ij1** (`Executer` runs it on its
        own thread), so `:204`'s `if (!imp.isComposite()) return;` almost always returns —
        the conversion lands after this handler has finished and the user's click is spent on
        the conversion alone. `executer.do_command` is threaded for the same reason, so the
        `False` below is ij1's behaviour and not an early exit invented here.
        """
        from pyfiji.ij1 import executer
        from pyfiji.ij1.generic_dialog import GenericDialog
        from pyfiji.ij1.ij import IJ
        from pyfiji.ij1.window_manager import WindowManager

        state = channels.convert_prompt()                     # :185-201
        if state == "composite":
            return True
        if state is None:                                     # :186
            return False
        if state == "error":                                  # :200
            IJ.error(channels.WINDOW_TITLE, channels.error_message())
            return False                                      # :201
        gd = GenericDialog(WindowManager.current_image.title)  # :192
        gd.add_message("Convert to multichannel composite image?")       # :193
        gd.show_dialog()                                      # :194
        if gd.was_canceled:                                   # :195
            return False                                      # :196
        executer.do_command("Make Composite")                 # :198
        return False                                          # :204

    def _help(self):
        """`:283-285` — the `Help` button opens `HTMLDialog("Channels", help, false)`."""
        html_dialog.HTMLDialog(channels.WINDOW_TITLE, channels.HELP_HTML, False)  # :284

    def _more(self):
        """`:289-291` — the `More »` button pops the menu at its own location.

            Point bloc = moreButton.getLocation();
            pm.show(this, bloc.x, bloc.y);

        The button's location **within the dialog**, mapped to the screen because `QMenu.popup`
        takes a global point where AWT's `show(Component, x, y)` takes one relative to the
        component it is shown over. See the module docstring on why this is not a context-menu
        policy.
        """
        self.popup.popup(self.mapToGlobal(self.more_button.pos()))       # :290-291

    def _popup_chosen(self, item):
        """`:292-295` — every other item of the popup, dispatched by `channels.popup_command`.

        `Create RGB Image` is the one whose label is not its command; the rest go through
        unchanged. `IJ.doCommand` is `executer.do_command`, the threaded door a menu click
        uses, and the thread is returned for nothing to wait on.
        """
        from pyfiji.ij1 import executer

        command = channels.popup_command(item)
        if command is not None:
            executer.do_command(command)                      # :293, :295

    # -- geometry ----------------------------------------------------------
    def _position(self):
        """`getLocation()`, as `ij1/channels.close_position` takes it."""
        return (self.frameGeometry().x(), self.frameGeometry().y())

    def _place(self):
        """`:124-128` — centred the first time, and remembered after that.

            if (location==null) { GUI.centerOnImageJScreen(this); location = getLocation(); }
            else setLocation(location);

        **Both arms are live here**, which is the difference from `ui/color_picker.py`: that
        window's saved position is a `Prefs.getLocation` this port has no family for, and this
        one's is a `static Point` in the class. So `Channels Tool...` is the first row in this
        project whose second open lands where the user left the first.

        `GUI.centerOnImageJScreen(win)` is `center(win, IJ.getInstance())` (`GUI.java:38-40`),
        i.e. `gui.center` against the screen the **main window** is on; `_imagej_screen` is
        shared with `ui/generic_dialog.place` rather than copied.
        """
        if channels.location is not None:                     # :124
            self.move(*channels.location)                     # :128
            return
        screen = _imagej_screen()
        if screen is None:
            return
        area = screen.availableGeometry()
        loc = gui.center((self.frameGeometry().width(), self.frameGeometry().height()),
                         (area.x(), area.y(), area.width(), area.height()))   # :125
        if loc is not None:
            self.move(*loc)
        channels.close_position(self._position())             # :126

    # -- PlugInDialog.close's override, :303-307 ---------------------------
    def close(self):
        """`close()`, Channels.java:303-307 — the `PlugInDialog` idiom.

            super.close();
            instance = null;
            location = getLocation();

        `super.close()` first (`:304`) — hide plus `WindowManager.removeWindow` — then the two
        statics. `ij1/channels.closed` and `close_position` are those two statements, split
        because the second needs a widget and the first does not.

        **`:306` reads the position after the dispose**, which AWT allows and Qt does too, so
        the order here is ij1's unchanged.
        """
        position = self._position()
        super().close()                                       # :304
        channels.closed()                                     # :305
        channels.close_position(position)                     # :306
