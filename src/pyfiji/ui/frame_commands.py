"""SCAFFOLDING — the Commands window, Qt over `ij1/frame_commands.py`.

Scaffolding rather than measured, and `ui/color_picker.py`'s distinction applies word for
word: everything that decides *content* is transcribed and lives next door — which twelve
entries the list opens on, where the divider sits, what a row does when it is clicked — and
what is here is Qt assembling those into a window. **The window's own pixels have no
reference.** ij1's is an AWT `Frame` holding a `java.awt.List` and a `Button` in a
`GridBagLayout` (`Commands.java:66-77`) and `pack()`ed, and nothing has captured what that
comes out as at scale 1.0 on Windows; a frame's pixels against Fiji's are
[#201](https://github.com/aseeber/PyFiji/issues/201)'s shape, not
[#535](https://github.com/aseeber/PyFiji/issues/535)'s.

WHY THE LIST IS A `QListWidget` AND ITS HEIGHT IS COMPUTED RATHER THAN SET
==========================================================================
`new List(MAX_COMMANDS)` (`:40`) is **twenty visible rows**, not twenty rows held: AWT's
`List(int rows)` sizes the component to show that many and scrolls past them, and
`commandExecuting` is what keeps the list from having to — it drops the entry above the
divider once the count reaches twenty (`:146-147`). So the window's height is a function of
the *visible* count and not of the twelve entries `reset()` installs, and a `QListWidget` left
to its own `sizeHint` would size itself to the contents and make those two numbers one.
`VISIBLE_ROWS` below is the explicit height, and it is `ui/color_picker.ColorCanvas`'s
argument reaching a second widget: ij1 keeps two sizes and a port that keeps one has lost a
fact rather than simplified.

THE EMPTY GRID ROW IS ij1'S AND IT IS KEPT
===========================================
`:70` puts the list at `gridy = 0` and `:76` puts the button at `gridy = 2`. **Row 1 has no
component in it**, and the commented-out `c.insets = new Insets(2, 6, 6, 6);` at `:75` is what
used to put the gap there. A `GridBagLayout` gives a row with nothing in it zero height, and
so does `QGridLayout`, so the skipped index costs no pixels in either toolkit and the
transcription keeps the indices ij1 wrote rather than renumbering them to 0 and 1. Renumbering
would be the same window and a different file, and the next reader of `Commands.java:76` would
find no `2` here to match it to.

WHAT A CLICK ON A ROW DOES, AND THE ONE WIDGET THAT REFUSES
============================================================
`itemSelectionChanged` is `itemStateChanged` (`:119-136`) and goes through
`frame_commands.item_selected`, which runs the row through `executer.do_command` — the same
threaded door a menu click uses. The `Edit` button is `frame_commands.BUTTON_REFUSALS`' one
entry and raises: its dialog's first widget call is `GenericDialog.addTextAreas` (`:99`),
which `ij1/generic_dialog.py` has not got. **The button is built and wired anyway**, because a
window missing a button is a different window from Fiji's and ADR 0018 §3 would rather a click
say what is absent than do nothing at all.
"""
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QGridLayout, QListWidget, QPushButton

from pyfiji.ij1 import executer, frame_commands, imagej
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui.fonts import ij_font
from pyfiji.ui.plug_in_frame import PlugInFrame

#: `:40`'s `new List(MAX_COMMANDS)` — rows **shown**, not rows held. See the module docstring.
VISIBLE_ROWS = frame_commands.MAX_COMMANDS


class CommandsWindow(PlugInFrame):
    """`Plugins ▸ Utilities ▸ Commands...`, and the sixth window class through
    `ui/command_thread.Marshal.plug_in_frame`.

    **The one window class in the port with a signal of its own.** `ui/command_thread.py`
    owns every seam `ij1/` can push across, and this is not one of those: nothing in `ij1/`
    knows this window exists, the emitter is this class's own `commandExecuting`, and the
    receiver is this class's own list. A seam on `Marshal` would be a seam from `ij1/` to
    `ui/` with no `ij1/` end. See `command_executing` for what it carries and why half of
    that method stays on the worker's thread.

    ij1's layout, top to bottom (`:66-77`): a `GridBagLayout` holding the `java.awt.List` at
    row 0 and the `Edit` `Button` at row 2. `Commands.java:32-83` is the constructor this is
    the second half of — `ij1/frame_commands.Commands.run` is the first half and the door a
    click opens.
    """

    #: `(entries)` — `commandExecuting`'s widget half, posted to the GUI thread. Private
    #: because it has no caller outside this class and is not a seam anything else may use.
    _rows_changed = Signal(object)

    def __init__(self, entries, parent=None):
        """`new Commands()`, Commands.java:32-83, minus the four statements named next door.

        `entries` is what `:42-60` computed — `frame_commands.stored_list` over the
        `commands.cmds` default — handed in rather than read here, because the parse is the
        model's and a window that re-derived it could disagree with the model about what the
        preference meant. `frame_commands.show_listener`'s docstring is the seam.
        """
        super().__init__(frame_commands.WINDOW_TITLE, parent)       # :33, super("Commands")

        #: `:29`, `private String command` — the label the user picked **in this window**,
        #: set by `:125` and cleared by `:150`. Its one reader is `command_executing` below,
        #: and the field was declared here one ticket before that method had a publisher,
        #: *"because a window that dropped it would have to grow it back on the day the
        #: registry lands"*. The registry landed at
        #: [#538](https://github.com/aseeber/PyFiji/issues/538) and it did not have to.
        #: `None` is ij1's implicit `null`.
        self.command = None                                         # :29

        # `:38`'s `instance = this` is the assignment in `frame_commands.Commands.run`: ij1
        # stores the frame it *is*, and this stores the frame the listener made.
        WindowManager.add_window(self)                              # :39

        self.list = QListWidget(self)                               # :40
        # `:63` — `Executer.addCommandListener(this)`, ij1's own `this` and its own place in
        # the constructor: `executer.run` calls `listener.command_executing(cmd)` exactly as
        # `Executer.java:60` calls `CommandListener.commandExecuting`, so the thing in the
        # list is the window. Safe above `:64` because everything the callback touches —
        # `self.list` and the connection on the line before it — exists by here.
        self._rows_changed.connect(self.set_entries)
        executer.add_command_listener(self)                         # :63
        # `:64`'s `GUI.scale(list)` — the font, which is the only thing `GUI.scale` does to a
        # `java.awt.List`. `ui/color_picker.py` takes the same font for the same statement.
        self.list.setFont(ij_font(imagej.UI_FONT_SIZE))
        self.set_entries(entries)                                   # :53-55, :59-60
        # `:41`'s `list.addItemListener(this)`. Qt's `itemSelectionChanged` fires on both
        # edges where AWT's `ItemEvent` carries one, so `_item_selected` is where `:121`'s
        # `getStateChange()==ItemEvent.SELECTED` is asked — see that method.
        self.list.itemSelectionChanged.connect(self._item_selected)
        # `:65`'s `list.addKeyListener(ij)` is the main window's key handling, which
        # `ij1/frame_commands.py` names as absent.

        self.button = QPushButton(frame_commands.EDIT_BUTTON, self)  # :72
        self.button.clicked.connect(self._edit)                     # :73
        # `:74`'s `button.addKeyListener(ij)` — the same absence as `:65`.

        # `:66-77` — the `GridBagLayout`, `Insets(0, 0, 0, 0)`, the list at `gridy = 0`
        # anchored `WEST` and the button at `gridy = 2` anchored `CENTER`. Row 1 is ij1's own
        # empty row; see the module docstring.
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)                         # :69
        grid.setSpacing(0)                                          # :69
        grid.addWidget(self.list, 0, 0)                             # :70-71
        grid.addWidget(self.button, 2, 0)                           # :76-77

        self.adjustSize()                                           # :78, pack()
        # `:79`'s `Dimension size = getSize()` is dead in ij1 and has no statement here;
        # `:80-82`'s `Prefs.getLocation(LOC_KEY)` is `null` on every open, so the window keeps
        # `pack()`'s position. Both are named in `ij1/frame_commands.py`.
        # `:83`'s `show()` is `ui/main_window._build_plug_in_frame`, for the reason that file
        # gives: the suite builds these windows and never paints on anybody's desktop.

    # -- the list ----------------------------------------------------------
    def entries(self):
        """The list's rows, as `ij1/frame_commands.py`'s functions take them.

        ij1 reads them back off the widget one `list.getItem(i)` at a time — `:92`, `:104`,
        `:144`, `:157`, `:182` — and this is that read done once. The model functions are
        pure over a tuple, so the widget is the only store and there is no second copy to keep
        in step.
        """
        return tuple(self.list.item(i).text() for i in range(self.list.count()))

    def set_entries(self, entries):
        """`list.clear()` plus the adds — `:167-171`'s shape, used by every writer.

        `reset()`, the preference install (`:53-55`) and `commandExecuting`'s rewrite
        (`:144-148`) are three different computations with one effect on the widget, which is
        what makes this one method rather than three.
        """
        self.list.clear()                                           # :167
        self.list.addItems(list(entries))                           # :168, :170-171

    def sizeHint(self):
        """`pack()`'s input — the list's **visible** row count, not its contents.

        `java.awt.List(20)` asks its peer for the height of twenty rows, and Qt's
        `QListWidget` asks its contents. The twelve entries `reset()` installs would therefore
        open a window eight rows shorter than Fiji's if this were left alone, which is the one
        place the two toolkits' defaults disagree about a number ij1 wrote down. See the
        module docstring.
        """
        hint = super().sizeHint()
        row = self.list.sizeHintForRow(0)
        if row > 0:
            frame = 2 * self.list.frameWidth()
            hint.setHeight(hint.height()
                           - self.list.height()
                           + row * VISIBLE_ROWS + frame)
        return hint

    def _item_selected(self):
        """`itemStateChanged`, Commands.java:119-136 — and Qt's edge is not AWT's.

        `ItemEvent` carries a state change and `:121` tests it for `SELECTED`, so a
        *deselection* reaches ij1's handler and returns one statement later.
        `QListWidget.itemSelectionChanged` carries nothing, so the test is
        `currentRow()`/`selectedItems()`: an empty selection is the deselect edge and is
        `:123-124`'s `index<0` as well. One Qt signal stands for both AWT edges and the two
        guards collapse into one, which is why this method asks the widget rather than an
        event.

        `:134`'s `list.deselect(index)` is below the dispatch and is what makes the edge
        happen a second time — so the deselect this clears re-enters here with no selection
        and takes the `index<0` arm. **The re-entry is ij1's too**: AWT fires `DESELECTED` for
        `deselect(int)` and `:121` drops it. Blocking the signal would be a divergence; taking
        the same arm is not.
        """
        if not self.list.selectedItems():                           # :121, :123
            return                                                  # :124
        index = self.list.currentRow()                              # :122
        entries = self.entries()
        try:
            self.command = frame_commands.item_selected(entries, index)   # :125-133
        finally:
            self.list.clearSelection()                              # :134

    def command_executing(self, command):
        """`commandExecuting`, Commands.java:138-152 — the `CommandListener` half.

        `frame_commands.command_executing` is the whole computation and this is the two
        statements that are a widget: read the rows, write them back. The arithmetic was
        built and graded one ticket before anything could call it — see that function, and
        the module docstring's last section for why the caller arrived separately.

        **Returns `command` unchanged, which is the contract and not a convenience.**
        `executer.run` walks the chain and runs whatever the last listener hands back
        (`Executer.java:57-63`), so a listener that returned `None` here would cancel every
        command in the session; ij1 returns `cmd2` at `:151` for the same reason.

        `self.command` is `:150`'s `command = null`, cleared by the model and stored back
        here, so a click on row five does not move row five under the pointer and the clear
        happens exactly where ij1 puts it.

        **Reading the rows is done on the calling thread and writing them is not**, which is
        `ui/command_thread.py`'s hop arriving in a window rather than in the `Marshal`. Every
        menu click runs its command on `executer.do_command`'s thread and ij1's `:144-148`
        mutates a `java.awt.List` straight from it; AWT tolerates that and Qt does not. The
        read above it is a `QListWidget.item(i).text()` and is the one half that cannot wait,
        because the chain at `Executer.java:57-63` is synchronous and the answer is this
        method's return value — so the model is computed where ij1 computes it and only the
        widget write is posted. `_rows_changed` is `AutoConnection` for that module's reason:
        `executer.run` called synchronously (a test, a macro) still sees the rows move before
        it returns, and only the threaded door queues.
        """
        entries, self.command = frame_commands.command_executing(    # :139-150
            self.entries(), command, self.command)
        self._rows_changed.emit(entries)                             # :144-148
        return command                                               # :151

    def _edit(self):
        """`actionPerformed`, Commands.java:86-117 — the `Edit` button, which refuses.

        `frame_commands.BUTTON_REFUSALS[EDIT_BUTTON]` is the sentence and `:99`'s
        `addTextAreas` is the statement; `frame_commands.edit_summary` and
        `edit_field_labels` are the two halves of this method that are arithmetic rather than
        widgets, and they are built and graded with no dialog to put them in.
        """
        frame_commands._refuse(                                     # :99
            frame_commands.BUTTON_REFUSALS[frame_commands.EDIT_BUTTON])

    # -- PlugInFrame.close's override, :175-190 ----------------------------
    def close(self):
        """`close()`, `ij/plugin/frame/Commands.java` lines 175-190 — the `PlugInFrame` idiom.

        **Spelled in words**, which `ij1/frame_commands.stored_value` carries the whole reason
        for: the basename collision makes this file's `Commands.java` citations resolve against
        `ij/plugin/Commands.java`, and 190 is past the end of it.

            super.close();
            instance = null;
            Executer.removeCommandListener(this);
            Prefs.saveLocation(LOC_KEY, getLocation());
            ... Prefs.set(CMDS_KEY, cmds);

        `super.close()` first (`:176`) — hide plus `WindowManager.removeWindow` — then the
        statics. `frame_commands.closed` is the statics half and it is the one statement that
        outlives the window: `instance = null`, which is what makes the row work a second
        time. `:178` is here rather than next door because the thing the registry holds is
        **this object**; the last two are the ij1 module's named absences, and the preference
        write is the one ADR 0007 §7 has not ruled on — `frame_commands.stored_value` is the
        value it would store.

        **`:178` is load-bearing and not symmetry.** `Executer.listeners` is a `static
        Vector` and `executer._command_listeners` is its module-level list, so a window left
        in it outlives its own `close()`: every later command would reach `commandExecuting`,
        which reads and rewrites a `QListWidget` that `super().close()` has already hidden.
        `tests/conftest.py`'s `_no_leaked_event_listeners` is the suite-wide form of the same
        hazard and says why a leaked registry entry is worse than a leaked door.
        """
        super().close()                                             # :176
        frame_commands.closed()                                     # :177
        executer.remove_command_listener(self)                      # :178
