"""SCAFFOLDING — the main window, standing in for ij.ImageJ.

ij1's is an AWT Frame with a BorderLayout: toolbar in Center, status panel in
South, and the menu bar attached as the frame's **native** menu bar. PyFiji's is
drawn by Qt instead — the one knowing divergence in ADR 0002, accepted because
the toolkits that give a real Win32 menu bar provably cannot set ij1's 15 pt menu
font.
"""
import sys
import threading

import shiboken6
from PySide6.QtCore import QEvent, QKeyCombination, QObject, Qt, QTimer
from PySide6.QtGui import QAction, QFontDatabase, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QApplication,
    QComboBox,
    QDialog,
    QLineEdit,
    QMenuBar,
    QMessageBox,
    QPlainTextEdit,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from pyfiji import ext, fiji_bridge, fiji_hooks, fiji_menubar, plugins
from pyfiji.ij1 import (
    channels,
    color_picker,
    color_thresholder,
    command_finder,
    contrast_adjuster,
    control_panel,
    editor,
    executer,
    fitter,
    frame_commands,
    function_finder,
    gui,
    histogram_window,
    image_canvas,
    image_plus,
    imagej,
    line_width_adjuster,
    lut_window,
    macro_installer,
    memory_monitor,
    menus,
    paste_controller,
    recorder,
    roi_manager,
    sync_windows,
    text,
    text_window,
    threshold_adjuster,
    toolbar as ij1_toolbar,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.text_panel import append_rows
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui import crash_log, theme
from pyfiji.ui.command_thread import marshal
from pyfiji.ui.fonts import ij_font
from pyfiji.ui.menu import Ij1Menu
from pyfiji.ui.menu_style import Ij1MenuStyle
from pyfiji.ui.status_bar import StatusBar
from pyfiji.ui.toolbar import Toolbar

# ADR 0005 (and its 2026-12-28 Fijera addendum / ADR 0025): the title is the single
# deliberate divergence from Fiji's window. Fiji's reads "(Fiji Is Just) ImageJ"; Fijera
# names itself, so that the two stay distinguishable in the taskbar while both are
# installed during a swap.
#
# **That same string turns up in a second place (#15).** Fiji patches
# `ImageJ.version()` to return `(Fiji Is Just) ImageJ 2.14.0/1.54p; …`, so the status
# line carries the window title's text — which makes `imagej.version()`'s `Fijera`
# the same divergence applied a second time rather than a new one.
WINDOW_TITLE = "Fijera"

# Qt's default QMenuBar item padding is far wider than Win32's — about 34.6 px
# per item. With the correct Arial-at-15-px font (ADR 0003) the default gives a
# bare sizeHint of exactly 609, which is coincidentally ij1's toolbar width and
# therefore exactly at the limit: one Qt style change or a longer menu label and
# the menu bar starts driving the window.
#
# Tightening keeps the **toolbar** determining the window width, which is what ij1
# does (Toolbar.java:163 sets the toolbar's preferred size, and the frame packs
# around it). tests/test_main_window.py guards both the resulting 609 and the fact
# that the menu bar stays under it.
#
# The horizontal 7 px is not a taste: Fiji's menu bar is a native Win32 menu, and
# every one of its items measured exactly its label width plus 14 px — 7 a side.
# See pyfiji.fiji_menubar, which pins the measurement. With that padding and the
# hinting rule in pyfiji.ui.fonts, PyFiji's item widths equal the native bar's
# 37 39 54 69 65 62 67 43 item for item.
#
# Getting there needed both halves. Before #17 the bar totalled 433 against
# native's 436 — but only because too-wide advances were cancelling too-small
# padding; correcting the advances alone would have taken it to 420.
#
# The vertical is asymmetric, 1 px over 2, and every term is derived rather than
# tuned (#19).
#
# 20 px rather than 19, because a native menu bar costs a window the band *plus* a
# border row below it. At 20 PyFiji's toolbar sits at frame-relative y 51, which is
# Fiji's own `Frame.getInsets().top`. See pyfiji.fiji_menubar for all three
# independent confirmations of that 20.
#
# Within it, a styled QMenuBar puts the text cell's top at `padding-top` and the
# baseline at `padding-top + ascent` — exactly the arithmetic
# `AwtMenuItem::DrawSelf` uses, where `y` is the cell top and `TextOut` is TA_TOP so
# the baseline falls at `y + tmAscent`. AWT centres a 17 px cell in the 19 px band,
# giving a cell top of 1, so `padding-top` is 1 and the remainder of the footprint
# is below. With that, PyFiji's label ink lands on the native band's rows exactly,
# every label, both edges.
#
# THE BACKGROUND IS LOAD-BEARING, NOT DECORATION. Without `background-color` on the
# **item**, Qt takes a different paint path and rasterises the same font into 250 ink
# pixels instead of 287, one row short — measured, and it is what made the labels
# look unmatchable at any padding. The bar's own background does not substitute: with
# it alone the labels land at rows 3..12 instead of 4..14. So both rules are needed,
# the item's for the glyphs and the bar's for the 173 px to the right of the last item.
#
# WHICH IS WHY THERE IS A `:selected` RULE. A background on the item applies in every
# state, so without this the highlight under a hovered menu is painted over with the
# band colour and there is no feedback at all — measured, not feared.
#
# #20 replaced `palette(...)` here with the measured pair. Qt's palette highlight is
# (0,103,192); `AwtMenuItem::DrawSelf` reads `COLOR_HIGHLIGHT`, which is (0,120,215) on
# the target desktop. See pyfiji.fiji_menubar for why that is pinned rather than read
# from `GetSysColor` at run time even though a user can theme it.
#
# THE BORDER ROW IS THE ITEM'S MARGIN, NOT ITS PADDING. The item's background covers
# every row inside its border box, so keeping the footprint's 20th row as padding
# stretched the highlight over it — and the native highlight stops at the band: measured
# across all 19 band rows at both edges of a selected item, with the border row below
# staying the band colour. Margin is outside the background, so the item paints 19 rows
# and the bar's own background shows through for the 20th. Identical to before while
# resting, since both rows are the same colour then, and correct while selected.
#
# `padding-bottom` on `QMenuBar` does not work for this: it is not added to the bar's
# height, so the row simply vanished and the footprint became 19.
#
# ADR 0002 recorded 723 px for the untightened case; that was measured with the
# 15-*point* font the bake-off used, before ADR 0003 established pixel sizing.
_PAD_TOP = fiji_menubar.LABEL_CELL_TOP_Y                    # 1
_PAD_BOTTOM = (fiji_menubar.BAND_HEIGHT                     # 1
               - fiji_menubar.LABEL_CELL_H - _PAD_TOP)
_PAD_X = fiji_menubar.ITEM_PADDING_X // 2                   # 7
#
# **Both are `pyfiji.ui.theme`'s, at Light.** The text colour is explicit (`color: rgb(0, 0,
# 0)`) so that a dark OS palette never turns the label white on the light band; a live
# switch re-applies the same builders with the other spec in `MainWindow.apply_theme`.
MENUBAR_STYLESHEET = theme.menubar_stylesheet(theme.LIGHT_THEME)

# THE DROP-DOWNS MUST NOT BE STYLED BY A STYLESHEET AT ALL — not even for their
# background. Any rule matching `QMenu`, however narrow, makes Qt paint menu *items*
# itself and silently stop calling the style's `drawControl`, while still calling its
# `sizeFromContents`. That failure mode is nasty precisely because it half-works: the
# item heights come out at the measured 26 and 9, the separator looks etched because
# `QCommonStyle` draws an etched one too, and only the label's position gives it away
# — 4 px right and 1 px low, which reads as a font bug rather than as a style that is
# never consulted.
#
# So MainWindow's own background is scoped to MainWindow instead of cascading. The
# toolbar and status bar paint their own (`pyfiji.ij1.toolbar`, `progress_bar`), so the
# cascade was only ever reaching places that did not need it — and one that must not
# have it, since ij1's (237,237,237) is not a popup's (240,240,240).
WINDOW_STYLESHEET = theme.window_stylesheet(theme.LIGHT_THEME)


def qt_label(label):
    """One ij1 menu label, as Qt has to be given it.

    **Qt reads `&` as a mnemonic marker and AWT does not**, so `Edit ▸ Options ▸ Memory &
    Threads...` — `options13` of `IJ_Props.txt` — renders as `Memory  Threads...` with the
    T underlined unless the ampersand is doubled. `QMenu` has no way to turn the
    interpretation off; `&&` is the escape.

    One row of the 1065 needs this and #68 is what found it: while `ij1/menus.py` was a
    hand-written table no label in it had an ampersand, and the moment the tree came out
    of the props file `tools/command_survey.py --check` reported a label no Fiji menu has.
    A one-row bug that the port could not avoid producing and could not fail to notice,
    which is the shape a good `--check` is for.

    Applied at the last possible moment — here, where a `str` becomes a `QAction` — so
    nothing upstream carries a Qt-shaped label. `Menus.getCommands()` is keyed by ij1's
    text, and a doubled ampersand reaching `executer` would be a command nothing can find.
    """
    return label.replace("&", "&&")


def display(window):
    """`window.show()` — the only line that puts an image window on screen.

    Behind a name for the reason `ui/generic_dialog.run_modal` is: **the test suite
    must show nothing** (`tests/conftest.py`), and since #39 a *command* can open a
    window, so a test driving `Z Project...` reaches this without ever having asked
    for a window. Substituting this exercises the whole show seam — the emit, the
    Event, the class choice, the `WindowManager` update — with nothing displayed.

    `open_image`'s `show=False` is the older half of the same problem and stays: it
    is for the caller that never wanted a window. This is for the caller that does
    and the test that must not.
    """
    window.show()


#: `IJ.error`'s line in the log stream, and the cap on dialogs one session will open.
ERROR_PREFIX = "<<error>> "
MAX_ERROR_DIALOGS = 20

#: Non-text tool windows forward menu/app shortcuts to `MainWindow`; text-centric
#: windows keep their own shortcuts (`Ctrl+C`/`Ctrl+V`/`Ctrl+S`/`Ctrl+R`/`Ctrl+F`).
_SHORTCUT_EXCLUDED_WINDOWS = frozenset({
    "Editor",
    "RecorderWindow",
    "TextWindow",
    "CommandFinderWindow",
    "FunctionFinderWindow",
})
_MODIFIER_KEYS = frozenset({
    Qt.Key_Control,
    Qt.Key_Shift,
    Qt.Key_Alt,
    Qt.Key_Meta,
    Qt.Key_AltGr,
    Qt.Key_CapsLock,
    Qt.Key_NumLock,
    Qt.Key_ScrollLock,
})


class _ShortcutForwardFilter(QObject):
    """Forward `MainWindow` shortcuts from focused tool windows without stealing text edits."""

    def __init__(self, main_window):
        super().__init__(main_window)
        self.main_window = main_window

    def eventFilter(self, obj, event):
        if event.type() == QEvent.KeyPress:
            mw = self.main_window
            if mw is not None and shiboken6.isValid(mw) and mw.dispatch_shortcut(event):
                return True
        return False


class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self._log_window = None
        self._force_log_ui = False
        self._error_presenter = None
        self._error_dialog_open = False
        self._error_dialog_count = 0
        self.setWindowTitle(WINDOW_TITLE)
        from pyfiji.ui.app_icon import fijera_icon

        self.setWindowIcon(fijera_icon())
        self.setStyleSheet(WINDOW_STYLESHEET)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)

        self.menubar = QMenuBar()
        # Keep ImageJ's compact in-window menu bar inside MainWindow on macOS
        # and Ubuntu Unity/global-menu desktops, matching Windows (ADR 0001).
        self.menubar.setNativeMenuBar(False)
        self.menu_font = ij_font(menus.menu_font_size())
        self.menubar.setFont(self.menu_font)
        self.menubar.setStyleSheet(MENUBAR_STYLESHEET)
        self.menubar.setContextMenuPolicy(Qt.CustomContextMenu)
        self.menubar.customContextMenuRequested.connect(
            lambda pos: self._show_theme_menu(self.menubar, pos))
        # Held on the instance because `setStyle` does not take ownership: let this go
        # out of scope and the popups revert mid-session.
        self.menu_style = Ij1MenuStyle()
        app_inst = QApplication.instance()
        self._menu_style_base = (
            app_inst.style().objectName().lower() if app_inst is not None else ""
        )
        self._retired_menu_styles = []
        self.image_windows = []
        self._plug_in_frames = []
        self._shortcut_map = {}
        self._shortcut_filter = _ShortcutForwardFilter(self)
        #: label -> QAction, for the nine checkable `Image ▸ Type` rows.
        self._type_actions = {}
        #: The image canvas's right-click popup, built on first ask (#72), and the canvas
        #: that last raised it. The pair is `Component.add(PopupMenu)` plus
        #: `PopupMenu.getParent()`: ij1 re-parents its one popup to whichever canvas is
        #: showing it (`ImageCanvas.java:1331`) and **both** listeners read the image back
        #: off that parent — `ImageJ.actionPerformed` (`:369-373`) for a props-built row and
        #: `MacroRunner.run` (`:149-158`) for a macro-built one. So a popup command acts on
        #: the image it was raised over rather than on whatever window is current, and this
        #: is where that is held.
        self._popup = None
        self._popup_parent = None
        #: `ij1.menus.Menu` -> the `QMenu` drawing it, by object identity
        #: ([#515](https://github.com/aseeber/PyFiji/issues/515)). Filled by the walk in
        #: `_build_menus` and `_fill`, and read by `add_item`/`remove_item`, which are this
        #: window's half of `java.awt.MenuComponent`'s peer — see `menus.set_menu_bar_peer`.
        #: Keyed by `id()` rather than by the object, which is the same key for a class
        #: with the default `__hash__` and says out loud which one is meant: the question
        #: is identity, because a rebuild makes a second `Menu` with the same label and
        #: `menus.showing` draws the same distinction on the same objects.
        self._qmenus = {}
        self._build_menus()
        v.addWidget(self.menubar)

        self.toolbar = Toolbar(self)
        v.addWidget(self.toolbar)

        # Absolute geometry, measured from Fiji — see pyfiji.fiji_status_bar. The
        # status font is ImageJ.java:179's 13 px, applied inside StatusBar; no
        # fudge, since the earlier `- 2` only compensated for point sizing making
        # everything 4/3 too large.
        self.status_bar = StatusBar()
        v.addWidget(self.status_bar)
        self.pbar = self.status_bar.pbar
        self.status = self.status_bar.label
        self.status_bar.setContextMenuPolicy(Qt.CustomContextMenu)
        self.status_bar.customContextMenuRequested.connect(
            lambda pos: self._show_theme_menu(self.status_bar, pos))
        # Weakly held (`theme.subscribe`), so no `closeEvent` and no leak across windows.
        theme.subscribe(self.apply_theme)
        self.apply_theme(theme.current_theme())

        self.setFixedSize(self.sizeHint())

        # Fiji's search field, wired to ij1's finder rather than SciJava's Quick
        # Search dialog (ADR 0013). The window is made on demand and kept, which is
        # `CommandFinder`'s own `private static JFrame frame` (`:48`) — one instance,
        # re-queried rather than rebuilt.
        self.command_finder = None
        self.status_bar.search_requested.connect(self._open_command_finder)

        # `Plugins ▸ Utilities ▸ Focus Search Bar` owns keycode 76 in Fiji, measured;
        # `Find Commands…` is left unbound there. A QShortcut on the window rather
        # than a menu action, because `ij1/menus.py` is scaffolding and adding Fiji's
        # row to it would be citing that table for a row it has never held.
        self._focus_search = QShortcut(QKeySequence("Ctrl+L"), self)
        self._focus_search.activated.connect(self.status_bar.focus_search)
        # The live theme switch. `Alt+Shift+T` avoids both `Ctrl+Shift+T` (`Image ▸
        # Adjust ▸ Threshold...`, `IJ_Props.txt:124`) and `Ctrl+Alt+T` (GNOME/Ubuntu open
        # terminal / Windows AltGr). A shortcut and a right-click menu rather than a
        # menu-bar row, because the bar is Fiji's 501 leaves and no more.
        self._toggle_theme = QShortcut(QKeySequence("Alt+Shift+T"), self)
        self._toggle_theme.activated.connect(self.toggle_theme)
        self._focus_search_key = QKeySequence("Ctrl+L")[0].toCombined()
        self._toggle_theme_key = QKeySequence("Alt+Shift+T")[0].toCombined()

        # The seams `ij1.ij` and `ij1.menus` expose, wired once. A command reaches
        # the status bar and the check mark without knowing Qt exists, which is what
        # lets `tests/test_convert.py` drive the whole command with no event loop.
        #
        # Since #32 a command runs on its own thread, so `IJ`'s four go through the
        # Marshal rather than straight to a widget — see `ui/command_thread.py`.
        # `update_menus_listener` does not: `Menus.updateMenus` is called from the
        # UI's own `open_image`, never from inside a command.
        self.marshal = marshal()
        self.marshal.install_ij()
        self._marshal_connections = []
        self._marshal_disconnected = False
        self._connect_marshal(self.marshal.status, self.set_status)
        self._connect_marshal(self.marshal.log, self._log)
        self._connect_marshal(self.marshal.progress, self._show_progress)
        self._connect_marshal(self.marshal.beep, self._beep)
        menus.update_menus_listener = self._check_type_row
        from pyfiji.ui import (
            clipboard as clipboard_ui,
            directory_chooser as directory_chooser_ui,
            generic_dialog as generic_dialog_ui,
            open_dialog as open_dialog_ui,
            printer_qt as printer_qt_ui,
            save_dialog as save_dialog_ui,
            screen_grabber as screen_grabber_ui,
            yes_no_cancel_dialog as yes_no_cancel_ui,
        )

        # The dialog seam, which is the only one that asks rather than tells: a
        # command calling `GenericDialog.show_dialog` blocks until the answer comes
        # back. `ui/generic_dialog` owns both ends because the reason for the hop is
        # Qt's thread affinity, which is a `ui/` fact and not ij1's.
        generic_dialog_ui.install(self)
        # The **ninth** backwards seam and the fourth modal one: `ij.gui
        # .YesNoCancelDialog`, the three-button box eleven ij1 files construct and the one
        # dialog class in this application with **no** way out that is not a window — no
        # macro arm the way `GenericDialog.showDialog` has (`:1509-1512`) and no `ij==null`
        # arm the way `IJ.showMessage` has (`IJ.java:816-817`). Separate from
        # `generic_dialog`'s seam because the payload shares no code with a `GenericDialog`
        # in ij1 either and because the answer that comes back is one of three. #620.
        yes_no_cancel_ui.install(self)
        # The **third** backwards seam, and the second modal one: `File ▸ Open...`'s file
        # dialog. Separate from `generic_dialog`'s because the payload is three strings
        # rather than a laid-out `GenericDialog` — #61 measured that ij1 hands this whole
        # window to the platform (`OpenDialog.java:159-188`), so there is nothing here to
        # position or measure. `ui/open_dialog` says why that makes it the one surface
        # PyFiji does not draw.
        open_dialog_ui.install(self)
        # Its writing twin, and the one eighteen menu rows stopped at until
        # [#482](https://github.com/aseeber/PyFiji/issues/482). A separate seam because
        # `SaveDialog.save` constructs its `FileDialog` with `FileDialog.SAVE`
        # (`SaveDialog.java:192`) and Qt's SAVE-mode static is a different function that
        # brings the shell's overwrite prompt with it — see `ui/save_dialog`.
        save_dialog_ui.install(self)
        # The **sixth** backwards seam and the third chooser: `ij.io.DirectoryChooser`, the
        # one arm of `IJ.getDirectory` that is a dialog rather than a path expression
        # (`IJ.java:1904-1910`), which `Process ▸ Batch`'s four rows all end at. Separate
        # from the two above because ij1's is a `JFileChooser` and not a `FileDialog`, and
        # it is the one chooser of the three whose window is **not** the one ij1 shows —
        # `ui/directory_chooser` argues that divergence and #561 took it.
        directory_chooser_ui.install(self)
        # The fourth and fifth backwards seams, and the first that open no window: the
        # system clipboard, which `ij1/clipboard.setup` names and cannot reach because
        # `ij1/` may name no Qt class. `Edit ▸ Copy to System` writes it and
        # `File ▸ New ▸ System Clipboard` reads it, both from a command's own thread and
        # both against a `QClipboard` that belongs to the GUI one. #304; the eagerness this
        # preserves is #211's ruling.
        clipboard_ui.install()
        # The **eighth** backwards seam and the second that opens no window: the screen
        # itself, which `ij1/screen_grabber.new_robot` names and cannot reach for
        # `clipboard`'s reason. `Plugins ▸ Utilities`' three capture rows are its only
        # callers, all three from a command's own thread and all three against a `QScreen`
        # that belongs to the GUI one. #599; the rectangle each row hands it is graded by
        # `docs/wayfinder/sampled-cells.tsv:18`'s rule rather than by its pixels.
        screen_grabber_ui.install()
        # `File ▸ Print...` (`#651`, Ruling R5): `QPrinter` + `QPrintDialog` + `QPainter`,
        # installed onto `ij1/printer.print_listener` so `ij1/` never imports `PySide6`.
        printer_qt_ui.install(self)
        # The second backwards seam, and the first one a *command* needs to open a
        # window with: `ImagePlus.show`. Emit-and-wait like the dialog's, because
        # ij1's `show()` is synchronous and leaves the new image current on the next
        # line. See `_show_image`.
        image_plus.show_listener = self._show_image
        self._connect_marshal(self.marshal.show_image, self._open_shown_image)

        # The sixth seam, and the first that raises a window rather than making or
        # changing one: `java.awt.Window.toFront` and `Frame.setExtendedState`, which
        # `ij.plugin.WindowOrganizer`'s four `Window` rows call from a command's own
        # thread (#326). One slot for every window the signal can carry — see
        # `ui/command_thread.Marshal.front` on why the payload is the widget.
        self.pending_front = False
        self.pending_state = None
        self._connect_marshal(self.marshal.front, self._front)
        # `IJ.getInstance().toFront()`. The main window is its own target, so this is the
        # one `front` emitter that is also its receiver.
        imagej.to_front_listener = self.to_front
        # **`ImageJ.run:867`'s `dispose()` and `:869`'s `System.exit(0)`**, which is what
        # `File ▸ Quit` ends on ([#630](https://github.com/aseeber/PyFiji/issues/630)). Two
        # seams rather than one because ij1 has two statements and only the second is gated,
        # and the *first* is also this port's answer to `Commands.java:44`'s `ij!=null` —
        # `imagej.has_application` reads it, so installing these is what makes the row reach
        # anything at all.
        #
        # **Only the first is marshalled, and the asymmetry is Qt's rather than a choice.**
        # `dispose()` hides and destroys a widget, which Qt forbids off the GUI thread, so it
        # goes through `Marshal.dispose` like every other backwards seam here. `exit` is
        # `QApplication.quit()`, a request to the event loop and not a widget mutation —
        # `QCoreApplication::exit`'s own documentation says it may be called from any thread —
        # so it is installed bare, and a hop would buy nothing but a second queued event
        # behind the one it already posts.
        #
        # **`exit_when_quitting` is left alone here** — `ImageJ.java:764` sets it in `main`
        # and not in the constructor, so `pyfiji.__main__` is the only place it becomes true
        # and a test that builds a `MainWindow` cannot end the pytest process however the row
        # is driven.
        self._connect_marshal(self.marshal.dispose, self._dispose_window)
        imagej.dispose_listener = self.dispose_window
        imagej.exit_listener = QApplication.quit
        # `GUI.getMaxWindowBounds(IJ.getInstance())`. `Window ▸ Cascade` and `Window ▸ Tile`
        # need the work area before they have a window to ask for it; every earlier reader
        # had one. `ij1/gui.max_window_bounds` says why the seam takes no component.
        gui.max_window_bounds_listener = self._max_window_bounds
        # `GUI.getScreenBounds(IJ.getInstance())` — the same rectangle *without* the taskbar
        # deducted, which `ScreenGrabber.java:49` hands its Robot. The 48 px between the two
        # are in `Capture Screen`'s picture (#599).
        gui.screen_bounds_listener = self._screen_bounds
        # `GraphicsEnvironment.getScreenDevices()` — the whole screen list rather than one
        # window's screen, which no `GUI` method answers. `JavaProperties.listMonitors`
        # (`:138-159`) is its one reader in ij1 and `Plugins ▸ Utilities ▸ ImageJ
        # Properties` is the row (#648); `ij1/gui.screen_device_bounds` says why the
        # enumeration lives beside the two rectangles.
        gui.screen_device_bounds_listener = self._screen_device_bounds
        # The seventh seam, and the first that opens a window which is **not** an image:
        # `ij.plugin.CommandFinder`'s `frame = new JFrame("Command Finder")`
        # (`CommandFinder.java:476-481`), which `Plugins ▸ Utilities ▸ Find Commands...`
        # reaches from a command's own thread (#321). The far end is
        # `_open_command_finder`, which Fiji's search field already called — so the row
        # and the field converge on one window, which is what ij1's own static `frame`
        # does with its two callers.
        command_finder.show_listener = self._open_command_finder
        self._connect_marshal(self.marshal.command_finder, self._open_finder_window)
        # The eighth seam, and the first that is about a **class** rather than a window:
        # `ij.plugin.frame.PlugInFrame`, whose constructor *is* the command for eleven ij1
        # classes and which 25 of the mechanism queue's 95 labels stopped at until #406.
        # One slot for every subclass — the payload is a factory, see
        # `ui/command_thread.Marshal.plug_in_frame` — and each subclass keeps its own window
        # in its own module static, as ij1's do, so there is nothing here to remember.
        # **Two subclasses share the one slot as of
        # [#330](https://github.com/aseeber/PyFiji/issues/330)**, which is what the sentence
        # above predicted and is the whole of what a second `PlugInFrame` row costs here: a
        # `show_listener` assignment and a method, with no second `Marshal` member and no
        # bookkeeping, because `_build_plug_in_frame` takes the factory as its payload.
        line_width_adjuster.show_listener = self._open_line_width_adjuster
        paste_controller.show_listener = self._open_paste_controller
        # **Three subclasses as of [#657](https://github.com/aseeber/PyFiji/issues/657)**,
        # and the third is the first one that ticks: `MemoryMonitor`'s `while (!done)` loop
        # is a `QTimer` the window starts from its own `showEvent`, so it needs nothing of
        # this slot either — which is the prediction above holding for a window whose whole
        # subject is that it keeps running after the click returns.
        memory_monitor.show_listener = self._open_memory_monitor
        memory_monitor.theme_colors_listener = self._memory_monitor_theme_colors
        self._connect_marshal(self.marshal.plug_in_frame, self._build_plug_in_frame)
        # The ninth seam, and the **second window class** under the same mechanism name:
        # `ij.text.TextWindow` ([#483](https://github.com/aseeber/PyFiji/issues/483)), which
        # `extends Frame` directly and is therefore not a `PlugInFrame` subclass —
        # `ui/text_window.py`'s module docstring lists the three statements that say so.
        # It shares `Marshal.plug_in_frame` all the same, because that slot's payload is a
        # factory and not a class: `_open_text_window` closes the constructor's five
        # arguments into one, so a window with arguments costs the same here as one without.
        # **One listener for five labels and a sixth to come**, unlike the two above: this is
        # not a row's window, it is a window five rows build and `ResultsTable.show` will be
        # the next caller.
        text_window.show_listener = self._open_text_window
        # And its **second door**, for the fourth constructor
        # ([#528](https://github.com/aseeber/PyFiji/issues/528)): a seam of its own rather than
        # a fifth argument, because `TextWindow(path, w, h)` does not call `create` and can
        # answer `None`. `ij1/text_window.file_show_listener` carries the argument.
        text_window.file_show_listener = self._open_text_file_window
        # The tenth seam, and the **third window class** under the same mechanism name:
        # `ij.plugin.frame.Editor` ([#495](https://github.com/aseeber/PyFiji/issues/495)),
        # which *is* a `PlugInFrame` subclass where `ij.text.TextWindow` is not. It shares
        # `Marshal.plug_in_frame` for the reason the paragraph above gives — the payload is a
        # factory — and the four constructor arguments are closed over in
        # `_open_editor`. **Seven labels and a second caller outside the menu**: six rows of
        # `ij.plugin.NewPlugin`, `Plugins ▸ Macros ▸ Edit...`, and `ij.io.Opener`'s text arm
        # at `Opener.java:139-141`, which is not transcribed.
        editor.show_listener = self._open_editor
        function_finder.show_listener = self._open_function_finder
        # The eleventh seam, and the **fourth window class** under the same mechanism name:
        # `ij.plugin.frame.PlugInDialog` ([#499](https://github.com/aseeber/PyFiji/issues/499)),
        # which is a `java.awt.Dialog` and therefore the first user of this slot that is not a
        # `java.awt.Frame` at all — six of the queue's labels name it and `Color Picker...` is
        # the one that runs. It shares `Marshal.plug_in_frame` for the reason the three
        # paragraphs above give, and the parent the far end passes is ij1's `owner` argument
        # here rather than a Qt-only convenience: see `ui/plug_in_dialog.PlugInDialog`.
        color_picker.show_listener = self._open_color_picker
        # The twelfth seam, and the **fifth window class** under the same mechanism name:
        # `ij.plugin.frame.RoiManager` ([#537](https://github.com/aseeber/PyFiji/issues/537)),
        # which is a `PlugInFrame` subclass and the first one with a *model* under it — the
        # ROIs live in `ij1/roi_manager.RoiManager` and this slot's factory is closed over
        # that object rather than over four constructor arguments. **Three labels**:
        # `Analyze ▸ Tools ▸ ROI Manager...` and the two `Image ▸ Overlay` rows that hand an
        # overlay across, which reach the same seam through
        # `ij1/overlay_commands.to_roi_manager`.
        roi_manager.show_listener = self._open_roi_manager
        # The thirteenth and fourteenth seams, and **no new window class**: #535's two rows
        # are a `PlugInDialog` and a `PlugInFrame` subclass body each, built on the two
        # frames #499 and #406 already landed. So the slot's name is no wider than it was and
        # the entry it empties is the queue's largest — which is the first landing through
        # here that adds a window without adding a kind of window.
        channels.show_listener = self._open_channels
        frame_commands.show_listener = self._open_frame_commands
        # The fifteenth seam, #547's, and again no new window class — the fifth
        # `ui/plug_in_frame.PlugInFrame` through the same slot. What it does add is the first
        # window here that subscribes to a listener registry from its own constructor, which
        # costs this method nothing: the window registers itself.
        sync_windows.show_listener = self._open_sync_windows
        # #588's, the third and last row of `Analyze ▸ Tools` and the **first seam here whose
        # factory may be called twice in one session and must build two windows**:
        # `ij.plugin.frame.Fitter` is the one `PlugInFrame` in ij1 with no `instance` static,
        # so its `run` has no guard above it and every click comes back through here. Nothing
        # in this method has to know — the slot has always built whatever it was handed — and
        # the only reason it is worth a comment is that every other seam above it is reached
        # at most once per session by construction.
        fitter.show_listener = self._open_fitter
        # #597's, and the one seam whose window is **read by code that never saw it**:
        # `GenericDialog` and `Executer` write into `ij1/recorder.py`'s statics from any
        # thread, and `recorder.recording_enabled()` is the test that this listener has been
        # taken. So installing it is what turns macro recording from inert to live, which no
        # other seam on this list does for anything but its own row.
        recorder.show_listener = self._open_recorder
        # The sixteenth seam, #554's, and **the first whose argument chooses which row was
        # clicked.** `_open_command_finder` above also takes the row's argument, and there it
        # is the one row's initial query; `Brightness/Contrast...`, `Window/Level...` and
        # `Color Balance...` are one `PlugInDialog` subclass at three arguments and the
        # argument chooses which widgets the window gets, so the factory cannot be a bare
        # class the way the other fifteen are — `_open_contrast_adjuster` closes over it.
        contrast_adjuster.show_listener = self._open_contrast_adjuster
        # The seventeenth, #555's, and the one that takes the sixteenth's argument back out:
        # `Threshold...` is one row of one class, so the factory is a bare class again and
        # this slot is back to `_open_channels`' shape after one landing away from it.
        threshold_adjuster.show_listener = self._open_threshold_adjuster
        # The eighteenth, #569's, and **the first that is an image window rather than a
        # frame**: `ij.gui.HistogramWindow` extends `ImageWindow`, so it goes through
        # `open_image`'s bookkeeping and not through `Marshal.plug_in_frame`. It needs a
        # seam of its own all the same, because `HistogramPlot.show:369-381` overrides
        # `ImagePlus.show()` and never calls it — routing the plot through
        # `image_plus.show_listener` would run machinery ij1 skips, and `open_image`'s
        # stack-size fork would then have had to learn an `ij1` class name to undo it.
        histogram_window.show_listener = self._open_histogram_window
        # The nineteenth, [#629](https://github.com/aseeber/PyFiji/issues/629)'s, and the
        # **second** image window with a seam of its own. The reason is the mirror image of
        # the one above: `LutViewer.java:122` constructs `new LutWindow(imp, new
        # ImageCanvas(imp), ip)` directly and never calls `ImagePlus.show()`, so routing it
        # through `image_plus.show_listener` would run machinery that path skips.
        lut_window.show_listener = self._open_lut_window
        # The twentieth, [#631](https://github.com/aseeber/PyFiji/issues/631)'s, and the
        # **sixth window class** under the mechanism name `a non-image top-level window`:
        # `ControlPanel`'s `TreePanel`, a `javax.swing.JFrame` and the first Swing window in
        # the queue to land. It shares `Marshal.plug_in_frame` for the reason the paragraphs
        # above give — the payload is a factory — and the four constructor arguments are
        # closed over in `_open_control_panel`. **One row, and the panel it opens can open
        # more of itself**: a branch dragged out of the tree is a second `TreePanel`, built
        # through `ControlPanel.new_panel` and therefore through this same seam, which is
        # the first window here that is reached from inside another window of its own class.
        control_panel.show_listener = self._open_control_panel
        from pyfiji.ui import (
            channel_arranger as channel_arranger_ui,
            drag_and_drop as drag_and_drop_ui,
            html_dialog as html_dialog_ui,
            lut_editor as lut_editor_ui,
            plot_window as plot_window_ui,
        )

        # Wire the five additional Qt dialogs/panels thread-safely and cache the
        # GUI-thread font family list for `ij1/text.get_fonts()` (called off-thread
        # by `SimpleCommands.showFonts`).
        html_dialog_ui.install(self)
        color_thresholder.show_listener = self._open_color_thresholder
        channel_arranger_ui.install(self)
        lut_editor_ui.install(self)
        plot_window_ui.install(self)
        self._font_families = tuple(QFontDatabase.families())
        text.available_font_families_listener = lambda fams=self._font_families: fams

        # `ImageJ.java:237` — `IJ.runPlugIn("ij.plugin.DragAndDrop", "")`, at startup
        # and unconditionally (`if (applet==null)`, and there is no applet). So a drop
        # works from the moment the window exists, which is why this is here rather
        # than something a caller opts into.
        #
        # **Held on the instance**, like `menu_style` above and for the same kind of
        # reason: an event filter is not owned by the widget it watches, so letting it
        # go out of scope would stop every drop with nothing to say why. #62.
        self.drop_filter = drag_and_drop_ui.install(self)

    # -- the theme (#106) ---------------------------------------------------
    def apply_theme(self, spec):
        """`theme.subscribe`'s callback — dress the frame, bar, popups and status row.

        The `QProxyStyle` is rebuilt only when the underlying application style changes
        (e.g. Fusion vs native), avoiding unbounded growth while never wrapping a freed
        base style. Image windows subscribe themselves.
        """
        if not shiboken6.isValid(self):
            return
        self.setStyleSheet(theme.window_stylesheet(spec))
        if shiboken6.isValid(self.menubar):
            self.menubar.setStyleSheet(theme.menubar_stylesheet(spec))
        app_inst = QApplication.instance()
        base_now = app_inst.style().objectName().lower() if app_inst is not None else ""
        if base_now != self._menu_style_base:
            self._retired_menu_styles.append(self.menu_style)
            if len(self._retired_menu_styles) > 4:
                self._retired_menu_styles = self._retired_menu_styles[-4:]
            self.menu_style = Ij1MenuStyle()
            self._menu_style_base = base_now
        popups = [self._popup] + [getattr(getattr(w, "canvas", None), "_roi_popup", None)
                                  for w in self.image_windows]
        for m in [*self._qmenus.values(), *popups]:
            if m is not None:
                try:
                    m.setStyle(self.menu_style)
                except RuntimeError:
                    pass
        if shiboken6.isValid(self.status_bar):
            self.status_bar.apply_theme(spec)
        if shiboken6.isValid(self.toolbar):
            self.toolbar.update()
        mm_win = memory_monitor.instance
        if mm_win is not None and shiboken6.isValid(mm_win):
            mon = getattr(mm_win, "monitor", None)
            canvas = getattr(mm_win, "canvas", None)
            if mon is not None and canvas is not None and shiboken6.isValid(canvas):
                mon.update_plot()
                mon.add_text()
                canvas.update()

    def set_theme(self, mode, *, persist=True):
        """Switch the live theme to `mode` (`light`, `dark` or `system`) and say so."""
        spec = theme.apply_theme(mode, persist=persist)
        self.set_status(f"Theme: {spec.name.title()}")
        return spec

    def toggle_theme(self):
        target = "dark" if theme.current_theme().name == "light" else "light"
        return self.set_theme(target, persist=True)

    def _build_theme_context_menu(self):
        """A fresh `QMenu` of the three modes. **Never added to the menu bar.**"""
        return theme.build_theme_context_menu(
            self,
            style=self.menu_style,
            font=self.menu_font,
            on_select=self.set_theme,
        )

    def _show_theme_menu(self, widget, pos):
        menu = self._build_theme_context_menu()
        menu.setAttribute(Qt.WA_DeleteOnClose)
        menu.exec(widget.mapToGlobal(pos))

    def _build_menus(self):
        # **One call, and the frame is a consumer rather than the builder.**
        # `Menus.addMenuBar` (`Menus.java:95-283`) builds the whole tree — from
        # `IJ_Props.txt`, the preferences file and the imperative rows, with
        # `setupPluginsAndMacrosPaths` as its own opening statement (`:109`) — and hands it
        # over at `:271-273`'s `ij.setMenuBar(mbar)`. So this asks for the bar
        # (`menu_bar()`, building it if nothing has yet) rather than calling `add_menu_bar`
        # itself, which is the same division ij1 has: `Menus` owns the build and `ImageJ`
        # receives the result. Until #68 this loop read a hand-written table and called the
        # plugins scan by hand; `ui/` now holds no menu content at all.
        #
        # **The macro set goes here, between the build and the widgets** — `ImageJ.java:189`
        # is `IJ.init(this, applet)`, which builds the bar, and `:193` is
        # `m.installStartupMacroSet(); //add custom tools`, four statements later and still
        # inside the constructor. This method *is* that constructor's menu half, so the two
        # calls belong to it and not to the entry point. `restore_tools` is Fiji's trigger
        # for the same file and the only ladder that finds `StartupMacros.fiji.ijm`; see
        # `menus.install_startup_macro_set`.
        # **The popup goes between them, because `ImageJ` puts it there** (#72).
        # `ImageJ.java:162-164` is `addMenuBar()` and then `installPopupMenu(this)`, two
        # statements apart, and `installStartupMacroSet()` at `:193` is what replaces the
        # rows it just built — `MacroInstaller.installPopupMenu` opens with
        # `popup.removeAll()`. Calling this *after* the macro set would silently invert
        # that: the props rows would win and PyFiji would show a popup Fiji has not shown
        # since a `StartupMacros` first declared a `Popup Menu`. So the order is the
        # transcription, and `menu_bar()` above it is `addMenuBar` having returned.
        menus.menu_bar()                                         # ImageJ.java:162
        # **Fiji's class-path `plugins.config` sweep, the moment ij1's tree is
        # finished** ([#76](https://github.com/aseeber/PyFiji/issues/76)).
        # `net.imagej.legacy.DefaultLegacyHooks.addMenuItem` is told about every row ij1
        # adds and takes `File>Quit` — ij1's deliberate *last* row, `Menus.java:265-267` —
        # as the signal to read `ClassLoader.getResources("plugins.config")` and hand each
        # line to `IJ1Helper.addCommand`. That is the five rows out of `jars/`, and firing
        # it here rather than inside `add_menu_bar` is observably the same: nothing between
        # `menu_bar()` returning and this line touches `File ▸ Import`,
        # `File ▸ Open Samples` or `Plugins ▸ Tracking`. The dependency decides where the
        # call lives — `ij1/` is transcription and may not import a reading of somebody
        # else's bytecode — which is `fiji_bridge`'s rule from this same method.
        #
        # **One class path, scanned once.** All three of #76's mechanisms ask the same
        # question of the same 546 jars, and Fiji asks it of one class loader; scanning per
        # mechanism would pay `fiji_hooks.class_path`'s cost three times for one answer.
        class_path = fiji_hooks.class_path(menus.imagej_path())
        fiji_hooks.add_menu_items(menus, class_path)
        menus.install_popup_menu()                               # ImageJ.java:164
        menus.install_startup_macro_set()                        # ImageJ.java:193
        ij1_toolbar.restore_tools()                              # Fiji's own call
        # **Fiji's legacy bridge, last, and gated on there being an install** (#71).
        # `imagej-legacy` registers its 103 rows after ij1 has finished building, which is
        # why every one of them lands at the tail of its submenu; and it ships *in the
        # install*, so with no install there is no bridge and the rows are absent — ADR
        # 0017 §4's rule, the same one the LUT rows and the jar rows obey. `get_plugins()`
        # is the install test the jar scan already uses: `None` means no `plugins/`.
        #
        # Called from here rather than from `menus.add_menu_bar` on purpose: `ij1/` is
        # transcription and `fiji_bridge` is measured, so the dependency may only run this
        # way round. The bridge appends to what ij1 built, which the `menu_bar()` above has
        # already forced.
        if menus.get_plugins() is not None:
            fiji_bridge.install(menus)
        # **`runAfterRefreshMenus`, and with it the other two of #76's mechanisms.**
        # `sc.fiji.compat.MenuRefresher` is a `LegacyPostRefreshMenus` service, so
        # `DefaultLegacyHooks.runAfterRefreshMenus()` runs it once the bridge's own service
        # list exists — hence after `fiji_bridge` here. It inserts
        # `Plugins ▸ Install PlugIn...` in front of the `Plugins` menu's first separator,
        # retargets two commands `IJ_Props.txt` gave ij1 classes, and calls
        # `fiji.Main.installRecentCommands` for `Plugins ▸ Shortcuts ▸ *recent commands`.
        #
        # **Its position cannot change a row here and that is measured, not assumed.** The
        # `*recent commands` row appends to `Plugins ▸ Shortcuts`, where the bridge has no
        # rows at all, and the `Plugins` insert is a *search* for the first separator, which
        # sits above everything an install adds. So the two orders are indistinguishable —
        # spelled Fiji's way anyway, because the next mechanism to arrive here may not be.
        fiji_hooks.run(menus, class_path)
        # **`IJ1Helper.initialize`'s search-bar hack, which is the one mechanism that takes
        # something away** ([#109](https://github.com/aseeber/PyFiji/issues/109)).
        # `SearchBarHacker.addSearchBar` nulls `Plugins ▸ Utilities ▸ Find Commands...`'s
        # `Ctrl+L` and gives keycode 76 to `Focus Search Bar` — one of the bridge rows above,
        # which draws no accelerator of its own.
        #
        # **Its position relative to the bridge cannot change an answer, and that is measured
        # rather than assumed.** A mutant that moved this line above `fiji_bridge.install`
        # survived the whole suite and both `--check` runs, which is the honest result: the row
        # it edits is ij1's and predates the bridge, and the table entry it overwrites is
        # ij1's too, so the bridge has nothing to say about either. What the position *does*
        # need is to be after `menu_bar()`, and mutants 11-14 cover that. Spelled Fiji's own
        # order anyway — `IJ1Helper.initialize()` runs after the service list exists — for the
        # reason `run`'s comment gives: the next mechanism to arrive here may not commute.
        #
        # PyFiji's own `Ctrl+L` — the `QShortcut` in `__init__` that focuses the search field,
        # ADR 0013 — is the *other* half of the same measurement, and until this line the two
        # contradicted each other: the row drew an accelerator that reached the field instead.
        fiji_hooks.add_search_bar(menus, class_path)
        # **Register whatever the tree now holds, or the rows are labelled, enabled and
        # silent.** `executer._register_builtins` runs at *import*, when the command table is
        # still empty, so every row added after it is invisible to the registry. #71 put this
        # line here for the bridge's 102 after a `MainWindow` test walking the real `QMenu`
        # tree caught them silent; it was **inside the `if`**, which tied the registry's
        # completeness to there being an install.
        #
        # **Unconditional as of [#74](https://github.com/aseeber/PyFiji/issues/74)**, whose
        # tree-wide partition is what found the rest of it. The reason the call is needed is
        # not the bridge's — it is *"the table was empty at import"* — and that is equally
        # true of the three `Plugins ▸ Shortcuts` rows ij1's own `installPlugins` reads out of
        # `IJ_Prefs.txt`. With no install those three were silent, and nothing said so:
        # `python -m pyfiji` escapes it only because `__main__` loads the preferences *before*
        # importing anything that reads one (ij1's ordering, `ImageJ.java:160`), so
        # `_register_builtins` happens to walk a tree that already has them. A registry whose
        # completeness rests on import order is one refactor from three silent rows, and
        # `prefs.PrefsLoadedTooLate` polices that ordering for preferences and for nothing
        # else.
        #
        # Safe to call whatever ran before it: every branch is guarded by `label in COMMANDS`,
        # so it may only fill gaps — `test_registering_the_menu_rows_twice_changes_nothing`
        # asserts exactly that, because a version which overwrote would replace `URLOpener`
        # on the four `File ▸ Open Samples` rows PyFiji runs.
        #
        # **Third-party plugins go immediately above it, and the position is the whole of the
        # registry story** ([#99](https://github.com/aseeber/PyFiji/issues/99),
        # [ADR 0020](../../../docs/adr/0020-python-plugin-contract.md) §5). A declared row
        # registers its own command here, so the `label in COMMANDS` guard below leaves it
        # alone and no refusal branch ever sees it; put the two the other way round and every
        # plugin row would take `NotIj1`, because a `plugin:` entry does not start with `ij.`.
        #
        # **Last of all the mechanisms, and that is deliberate rather than incidental.**
        # `fiji_bridge`'s 103 rows and `fiji_hooks`' five are readings of one install on one
        # day; a plugin's rows are nobody's measurement, so they go after everything that is
        # one and cannot perturb a measured order. It also happens to be Fiji-shaped: a `.py`
        # under `plugins/` reaches Fiji's bar through the SciJava script service, which
        # registers after ij1 has finished building, which is why those rows sit at the tail
        # of their submenus too.
        plugins.install(menus)
        ext.install(menus)
        # **`ij.setMenuBar(mbar)`, and the tree stops being a model nobody is watching.**
        # ij1 runs it inside `addMenuBar` itself (`Menus.java:271-273`), before
        # `installPopupMenu` and the bridge; PyFiji runs it here, after the eight mechanisms,
        # because the walk *is* the peer creation and there is nothing to notify until it has
        # happened. The difference is observable only to a mechanism that adds a row above
        # this line and then reads the widget back, and none of the eight does — each of
        # them writes the tree and returns, which is what makes one walk below them
        # sufficient. See `menus.set_menu_bar_peer`, `add_item` and `remove_item`.
        #
        # **One statement as of [#529](https://github.com/aseeber/PyFiji/issues/529)**, which
        # is what `Help ▸ Refresh Menus` needed: the registry call and the walk used to be
        # written out here, so they were things only a *constructor* could do, and a rebuild
        # had nowhere to put its result. `set_menu_bar` below is `java.awt.Frame.setMenuBar`
        # and `menus.add_menu_bar` calls it from `Menus.java:270-273` — so the second build
        # and the first now reach the same four statements, and this line is the only caller
        # that reaches them with a bar the mechanisms above have already added to.
        self.set_menu_bar(menus.menu_bar())                  # Menus.java:271

    def set_menu_bar(self, bar):
        """`java.awt.Frame.setMenuBar(mbar)` — adopt a `MenuBar` and become its peer.

        **The frame wears one bar at a time and adopting a second one replaces the first**,
        which is the whole of what `Menus.updateImageJMenus` needed and did not have
        ([#529](https://github.com/aseeber/PyFiji/issues/529)). In AWT the adoption is where
        the peers are created: `Frame.setMenuBar` removes the old bar's peer and calls
        `addNotify()` down the new tree, so every `Menu` in it becomes a widget at that
        moment. Here the four statements are that, in the order AWT reaches them:

        1. **drop the old widgets.** `QMenuBar.clear()` and the two maps keyed on the old
           tree's objects — `_qmenus` by `id()` and `_type_actions` by label. Leaving either
           would keep a `QAction` belonging to a bar nothing wears, and `_type_actions` is the
           one that would be *silently* wrong: `update_type_checks` would tick a row on a menu
           that is no longer on screen.
        2. **re-derive the registry.** `executer.register_menu_rows()`, which has to run
           before the walk because `_fill` asks `executer.answers` and
           `executer.owes_a_ticket` of every leaf. ij1 needs no counterpart — `Menus.pluginsTable`
           *is* the registry and `addMenuBar` wrote it on the way past — so this is PyFiji's
           own derivation placed at the only moment that makes it true of the bar being
           adopted. Safe to call again by its own contract: every branch is guarded by
           `label in COMMANDS`, so it may only fill gaps.
        3. **walk the new tree into `QMenu`s**, which is the peer creation.
        4. **record which bar object the peer is installed over**, so `menus.showing` answers
           for the new tree and stops answering for the old one.

        **`QMenuBar.clear()` is the removal and the `QMenu`s are not deleted**, which is
        deliberate and is the one place this diverges from a plain reading of AWT. A rebuilt
        bar's menus are unreachable from `_qmenus` the moment step 1 runs, so nothing can add
        a row to them; the widgets themselves stay parented to this window until it closes,
        because deleting a `QMenu` out from under a `QAction` Qt may still be holding is a
        crash rather than a leak, and `Help ▸ Refresh Menus` runs once or twice in a session.
        `tests/test_live_menu_bar.py` asserts the reachability half — what the bar draws after
        a rebuild — rather than the lifetime half, because the reachability half is the one a
        row can observe.
        """
        self.menubar.clear()
        self._qmenus.clear()
        self._type_actions.clear()
        self._shortcut_map.clear()
        executer.register_menu_rows()
        for menu in bar.menus:
            # Ij1Menu rather than addMenu(str) here too: a top-level drop-down has to
            # know its *bar*, because Windows hangs it off the bar item's 19 px band
            # where Qt measures the 20 px footprint — and shifts it sideways by the
            # item's width when it fits neither below nor above. See pyfiji.ui.menu.
            m = Ij1Menu(qt_label(menu.label), self, parent_bar=self.menubar)
            self.menubar.addMenu(m)
            m.setFont(self.menu_font)
            m.setStyle(self.menu_style)
            self._qmenus[id(menu)] = m
            self._fill(m, menu)
        menus.set_menu_bar_peer(self, bar)                   # Menus.java:271

    def _fill(self, qmenu, menu):
        """One `ij1.menus.Menu` rendered into one `QMenu`, recursing into submenus.

        **The whole method is now a walk of ij1's own tree** (#68). It used to read a
        hand-written table of `Label ^X` strings and ask `menus.submenu_items` for one
        level at a time; `Menus.addMenuBar` builds the tree, so what is left here is
        AWT-node to Qt-widget and nothing else. Two things that used to live in this
        loop have gone with the table: parsing an accelerator out of a label (it is
        `MenuItem.shortcut` now) and the `(contents)` placeholder for a submenu nothing
        described.

        Depth is whatever the tree has — `Image ▸ Stacks ▸ Tools ` is three deep below
        the bar and `Plugins ▸ Utilities` two, and neither needs a special case.

        **And it collects the popup's unbuilt rows on the way through** (#285). One
        `executer.owes_a_ticket` per leaf, accumulated into `qmenu.marked` for
        `Ij1MenuStyle.drawControl` to read. Here rather than in `_add_row` because the set is
        the *popup's* and this is the loop that knows which popup a row landed in; and asked
        of `command` rather than of `item.label` for the reason `act.setData(command)` below
        gives — `COMMANDS` is keyed by what a click sends.

        **Submenu titles are not asked**, which is #285 §6: a parent is not a leaf, it has no
        command to refuse, and `Analyze` being 0 of 28 is a fact a user still has to open the
        menu to see. The recursion below therefore contributes nothing to *this* menu's set —
        each `Ij1Menu` gets its own from its own `_fill`.
        """
        marked = set()
        for item in menu.items:
            if item.separator:
                qmenu.addSeparator()
                continue
            if isinstance(item, menus.Menu):
                # Ij1Menu rather than addMenu(str): a submenu has to know the menu
                # it hangs off, because Windows places it against that menu's *item*
                # and Qt's own answer is a pixel out horizontally and much further
                # out when the submenu will not fit below. See pyfiji.ui.menu.
                sub = Ij1Menu(qt_label(item.label), self, parent_menu=qmenu)
                qmenu.addMenu(sub)
                sub.setFont(self.menu_font)
                sub.setStyle(self.menu_style)
                self._qmenus[id(item)] = sub
                self._fill(sub, item)
                continue
            act = self._add_row(qmenu, item)
            # `Menus.addCheckboxItem` marks these, and there are exactly ten:
            # `Image ▸ Type`'s nine plus `Help ▸ Examples ▸ Autorun Examples`.
            # **Checkable off `item.checkbox`, but the type map off `menus.type_items()`**
            # — and the two are not the same set, which is what #70 exposed by building
            # the tenth. `update_type_checks` below does `setChecked(name == label)` over
            # `_type_actions`, so an `Autorun Examples` entry in that dict would be
            # unchecked by the next image shown: `updateMenus` (`Menus.java:1234-1290`)
            # touches ij1's nine named fields and nothing else. Until the tenth checkbox
            # existed, "every checkbox" and "the nine type rows" named one set and reading
            # `item.checkbox` for both was accidentally right.
            if item.checkbox:
                act.setCheckable(True)
                act.setChecked(item.state)           # CheckboxMenuItem.setState
                if item.label in menus.type_items():
                    self._type_actions[item.label] = act
                # **A `CheckboxMenuItem` sends an `ItemEvent`, not an `ActionEvent`**, so all
                # ten arrive at `ImageJ.itemStateChanged` (`:343-352`) and only *some* of them
                # reach `doCommand`. `Autorun Examples` sets a preference and returns, which
                # is why it is the one row on the bar with no command at all — see
                # `imagej.item_state_changed`.
                if imagej.is_item_state_only(item.label):
                    act.toggled.connect(
                        lambda checked, name=item.label:
                        imagej.item_state_changed(name, checked))
                    continue
            # **The label is the command for every row but 85** — ij1 strips the
            # accelerator bracket before keying its table (`Menus.java:526-536`, then
            # `:553`), so by the time a row exists there is nothing left to strip.
            #
            # The exception is `addExample`'s `item.setActionCommand(command)`
            # (`Menus.java:409`): AWT's `ActionEvent.getActionCommand()` returns the action
            # command when one is set and the label otherwise, and `ImageJ.actionPerformed`
            # builds its `Executer` from *that*. So `Help ▸ Examples ▸ Sphere` sends
            # `Sphere.js`, which is why `Editor.openExample` can test five file extensions
            # and be sure of its answer — and why #65's inventory read those rows as
            # file-driven when they are 85 hard-coded calls.
            command = item.action_command or item.label
            # `QAction.data()` is PyFiji's stand-in for `MenuItem.getActionCommand()`, so a
            # reader of the built widgets — `tools/command_survey.py` is the one that
            # matters — can ask what a row *sends* rather than what it says.
            act.setData(command)
            self._connect_command(act, command)
            if executer.owes_a_ticket(command):
                # `qt_label(item.label)` and not `item.label`: the style reads the label off
                # `option.text`, which is what `_add_row` put in the `QAction`, ampersand
                # doubling and all. Undoing it here would put `Memory & Threads...` in the
                # set while the widget draws `Memory && Threads...` and the mark would miss
                # the one row it is asked about most — #68's trap, one layer out.
                marked.add(qt_label(item.label))
        qmenu.marked = frozenset(marked)

    # -- the live bar: `java.awt.MenuPeer`, #515 ---------------------------
    def add_item(self, menu, item, index):
        """One row appearing on a menu that is already drawn — `MenuPeer.addItem`.

        Called from `menus.Menu.add` and `menus.Menu.insert` through
        `menus._item_added`, and only for a menu whose root is the bar this window walked
        (`menus.showing`). ij1's two run-time callers are `Menus.installPlugin`
        (`Menus.java:1520`), which is `Plugins ▸ Shortcuts ▸ Add Shortcut...` and Fiji's own
        `*recent commands`, and `SearchBarHacker.nullShortcut`'s re-insert, which is the
        other half of `remove_item` below.

        **The three shapes are `_fill`'s three and they are built the same way**, so a row
        that arrives at run time is indistinguishable from one the walk drew: a separator,
        a submenu — which registers in `_qmenus` so its own rows can arrive later — and a
        leaf, which gets its `QAction`, its accelerator through `_add_row` and its
        `setData(command)`.

        **The listener goes on unconditionally, and that is `Menus.java:1521`.** `_fill`
        asks `executer.answers(label)` first because the bar is walked *after*
        `register_menu_rows`, so the answer is already final; here it is not, and the
        reason is one statement of ij1's: `installPlugin` adds the row at `:1520` and only
        writes `pluginsTable` at `:1522`, so at the moment this runs the command table does
        not yet know the label. ij1 has no such ordering problem because it resolves at
        *click* time — `Executer.runCommand` reads `Menus.getCommands()` when the click
        arrives — and `_run_added` below is PyFiji asking the same question at the same
        moment.

        **The mark is not extended to these rows** ([ADR 0021](../../../docs/adr/0021-unbuilt-row-mark.md)).
        `executer.owes_a_ticket` would be asked one statement too early for the same
        reason, and the answer would be `False` anyway: a row with no command-table entry
        takes `else_branch`, which ADR 0021 §4 does not mark. `qmenu.marked` is PyFiji's
        own overlay over a *measured inventory* and a run-time row is in no inventory, so
        leaving it unmarked is the honest reading rather than a shortfall — and
        `tests/test_live_menu_bar.py` asserts it rather than leaving it to be noticed.
        """
        # **The one state this guard is for, named rather than left blank.** `showing` has
        # already said the menu's root is on the peered bar, so a missing entry can only
        # mean a *top-level* menu that joined that bar after the walk — and ij1 has no such
        # caller: `MenuBar.add` is reached only from `Menus.getMenu`, which runs inside
        # `addMenuBar`. Nothing is notified for it here, because a notification with no
        # caller is code no test can tell from its absence;
        # `tests/test_live_menu_bar.py`'s parallel-index walk is what says `_qmenus` covers
        # every menu the peered bar reaches, on the bare tree and on an install's.
        qmenu = self._qmenus.get(id(menu))
        if qmenu is None:
            return None
        if item.separator:
            act = qmenu.addSeparator()
        elif isinstance(item, menus.Menu):
            sub = Ij1Menu(qt_label(item.label), self, parent_menu=qmenu)
            act = qmenu.addMenu(sub)
            sub.setFont(self.menu_font)
            sub.setStyle(self.menu_style)
            self._qmenus[id(item)] = sub
            self._fill(sub, item)
        else:
            act = self._add_row(qmenu, item)
            command = item.action_command or item.label
            act.setData(command)
            act.triggered.connect(                               # Menus.java:1521
                lambda _checked=False, cmd=command: self._run_added(cmd))
        self._place(qmenu, act, index)
        return act

    def remove_item(self, menu, item, index):
        """One row disappearing from a menu that is already drawn — `MenuPeer.delItem`.

        Reached from `menus.Menu.remove`, from the move inside `menus.Menu.add` and from
        `PopupMenu.remove_all`. ij1's live caller is `SearchBarHacker.nullShortcut`, which
        removes a row and re-inserts it at the same index precisely because AWT will not
        repaint an accelerator that was deleted in place (`fiji_hooks.null_shortcut`) — so
        the pair has to work in this order or `Plugins ▸ Utilities ▸ Find Commands...`
        would come back drawing a `Ctrl+L` it no longer owns.

        `item` is accepted and read once, to drop a removed submenu out of `_qmenus`. AWT's
        shape is `delItem(int)` and takes no component; the argument is here because the
        model has already dropped the row by the time this runs, so a caller that wanted to
        say *which* row left could not recover it.

        **`_qmenus` is keyed by `id()` and cannot collide, by construction rather than by
        luck.** Every key in it is a `Menu` reachable from the peered `MenuBar`, so none of
        them is garbage and no id is reused underneath one; the single way an entry could
        outlive its object is this method, and it pops the entry in the same statement that
        drops the widget. A submenu's *children* would survive that pop — but no ij1 path
        removes a submenu from a built menu at all (`Menu.remove`'s callers are
        `MacroInstaller.resetMenu` and `SearchBarHacker.nullShortcut`, both on leaf rows),
        so the case is named here rather than guarded against.
        """
        qmenu = self._qmenus.get(id(menu))
        if qmenu is None:
            return None
        actions = qmenu.actions()
        if not 0 <= index < len(actions):
            return None
        act = actions[index]
        seq = act.shortcut()
        if not seq.isEmpty():
            comb = seq[0].toCombined()
            if self._shortcut_map.get(comb) is act:
                self._shortcut_map.pop(comb, None)
        qmenu.removeAction(act)
        self._qmenus.pop(id(item), None)
        return act

    def _place(self, qmenu, act, index):
        """Move a freshly appended `QAction` to the index the model put it at.

        `Menu.add` appends and `Menu.insert` does not, and Qt has no *add at index*: both
        `addAction` and `addMenu` go on the end. So the insert case is an append followed
        by a move, which is also how `java.awt.Menu.insert` does it — that method removes
        every item from `index` on, adds the new one, and adds the removed ones back.

        **The two index spaces are the same one**, which is what makes this a lookup rather
        than a search: `_fill` contributes exactly one `QAction` per `menus.Menu` item — a
        separator, a submenu's `menuAction`, or a row — so `qmenu.actions()[i]` draws
        `menu.items[i]`. `tests/test_live_menu_bar.py` asserts that over the whole tree
        and over an install's larger one, because it is an invariant of `_fill` rather
        than of Qt.
        """
        actions = qmenu.actions()
        if index >= len(actions) - 1:
            return
        before = actions[index]
        qmenu.removeAction(act)
        qmenu.insertAction(before, act)

    def _run_added(self, label):
        """A click on a row that appeared after the bar was walked.

        One statement more than `_run`, and it is the statement ij1 does not need:
        `executer.register_menu_rows()` re-derives the registry from
        `Menus.getCommands()`, which is where `Menus.installPlugin` wrote this row's entry
        at `Menus.java:1522` — one statement *after* the `menu.add` that drew it. ij1 reads
        that table inside `Executer.runCommand` when the click arrives and so has nothing
        to re-derive; PyFiji reads it once at startup, and `register_menu_rows` is the
        function that exists to be called again (its own docstring: *"callable more than
        once … registering only into gaps is what makes a second call safe"*).

        Guarded by that function and not by this one: every branch of it tests
        `label in COMMANDS`, so a second click costs one walk of the command table and
        changes nothing.
        """
        executer.register_menu_rows()
        executer.do_command(label)

    # -- the image canvas's right-click popup (#72) ------------------------
    def image_popup(self):
        """The popup as a `QMenu`, built on first ask, or `None` if none is installed.

        **Built once and kept**, because ij1 keeps one: `Menus.popup` is a single static
        `PopupMenu` (`Menus.java:53`) that every canvas shows in turn. So this is not a
        cache — two popups would be two objects where ij1 has one, and
        `MacroInstaller.installPopupMenu`'s `removeAll()` would then edit only one of them.
        Lazily rather than in `_build_menus` for the same reason AWT creates a peer on the
        first `show()`: the rows are final only after `install_startup_macro_set` has run,
        and a widget nobody has right-clicked has cost nothing.

        No submenu arm, deliberately. `java.awt.PopupMenu` can hold a `Menu` — the probe in
        `tools/menupopup_fiji.js` gives it one — but neither builder ij1 has adds one, so
        recursing here would be `ui/` describing a shape no measurement and no source
        produces. `_fill` is the method that walks a tree; this one walks a list.
        """
        if self._popup is not None:
            return self._popup
        popup = menus.popup_menu()
        if popup is None:
            return None
        self._popup = Ij1Menu("", self)
        self._popup.setFont(self.menu_font)
        self._popup.setStyle(self.menu_style)
        for item in popup.items:
            if item.separator:
                self._popup.addSeparator()
                continue
            act = QAction(qt_label(item.label), self)
            self._popup.addAction(act)
            # `QAction.data()` is `MenuItem.getActionCommand()`, as on the bar — the survey
            # reads it to ask what a row *sends*. No popup row has an action command of its
            # own (that is `addExample`'s alone), so it is the label.
            act.setData(item.label)
            act.triggered.connect(
                lambda _checked=False, i=item: self._run_popup_row(i))
        return self._popup

    def roi_popup(self, canvas):
        """The **second** popup as a `QMenu` — `ImageCanvas.addRoiPopupMenu`'s eight rows.

        **One per canvas, cached on the canvas**, which is where ij1 keeps it: `Menus.popup`
        is a single static every canvas shows in turn (#72) while `roiPopupMenu` is an
        instance field built behind `if (roiPopupMenu==null)` at the call site
        (`ImageCanvas.java:1322-1323`). Three image windows, three of these. The cache is
        the canvas's because that is ij1's field; the *builder* is here because the font and
        the style are, and a `ui/canvas.py` that reached for `Ij1MenuStyle` would be the
        second place in this package that knows how a menu is dressed.

        No submenu arm and no separator arm, and unlike `image_popup` that is not a
        deliberate omission with a shape behind it — `ROI_POPUP_ROWS` is a literal eight
        items and neither is expressible.

        **This surface is marked and `image_popup` is not** (#285), which is the same split
        the survey's `classify_row` makes and for the same measured reason: every row here
        carries `ij` as its listener (`ImageCanvas.java:1822`), so a click goes to `Executer`
        and the command table decides — seven of the eight refuse. The image popup's rows go
        to `MacroInstaller.actionPerformed` with no `Executer` in the path, so whatever
        `COMMANDS` holds under a shared label is not what a click there reaches, and marking
        them from the table would be marking rows on evidence about somebody else's.
        """
        cached = getattr(canvas, "_roi_popup", None)
        if cached is not None:
            return cached
        popup = Ij1Menu("", self)
        popup.setFont(self.menu_font)
        popup.setStyle(self.menu_style)
        marked = set()
        # One font for both popups by two different routes: `GUI.scalePopupMenu` here
        # against `Menus.getCachedFont()` for the image popup (`Menus.java:1195`), and both
        # land on `Menus.getFont(false)` — measured `Dialog 15` on this install
        # (`docs/wayfinder/roi-popup-env.tsv`).
        for item in image_canvas.roi_popup_menu().items:
            act = QAction(qt_label(item.label), self)
            popup.addAction(act)
            # **`getActionCommand()`, and here it differs from the label on three rows** —
            # the only surface in the program where that is true of anything but a
            # `Help ▸ Examples` row. `act.data()` is what the survey reads to ask what a
            # row sends, so the difference has to be *in* the widget and not applied on
            # the way out.
            command = image_canvas.popup_item_command(item)
            act.setData(command)
            act.triggered.connect(
                lambda _checked=False, i=item: self._run_popup_row(i, canvas))
            # #285, and `command` rather than `item.label` matters *here* more than anywhere:
            # three of these eight send a command their label is not, which is the whole
            # reason the line above exists.
            if executer.owes_a_ticket(command):
                marked.add(qt_label(item.label))
        popup.marked = frozenset(marked)
        canvas._roi_popup = popup
        return popup

    def show_roi_popup(self, canvas, x, y):
        """`handlePopupMenu`'s ROI arm, `ImageCanvas.java:1321-1327`.

        **`_popup_parent` is deliberately not written here**, and the absence is the
        transcription. `add(roiPopupMenu)` happened at build time (`:1815`), so there is no
        re-parent on this path — which is exactly why `_popup_imp` answers `None` for these
        rows. Each row's own handler already closes over the canvas it was built for, so
        recording it a second time would be a fact with two homes and no reader.
        """
        popup = self.roi_popup(canvas)
        popup.popup_at(x, y)                                     # :1325
        return popup

    def show_image_popup(self, canvas, x, y):
        """`ImageCanvas.handlePopupMenu`'s tail, `ImageCanvas.java:1329-1334`.

            PopupMenu popup = Menus.getPopupMenu();
            if (popup!=null) { add(popup); ... popup.show(this, sx, sy); }

        `x, y` are screen coordinates. `add(popup)` is the re-parent that tells both
        listeners which image to act on, and `_popup_parent` is it — see `__init__`.

        `if (IJ.isMacOSX()) IJ.wait(10)` (`:1332`) is not transcribed: it is a platform
        workaround for a toolkit this project does not target.

        **Which popup a right click gets is `image_canvas.popup_for`'s** since #104, and
        `ui/canvas.handle_popup_menu` is the caller that asks. This method is one arm of
        four, and reaching it with the cursor inside a selection now takes an Alt or a
        Shift, exactly as it does in ij1.
        """
        popup = self.image_popup()
        if popup is None:
            return None
        self._popup_parent = canvas                              # :1331, `add(popup)`
        popup.popup_at(x, y)                                     # :1333
        return popup

    def _popup_imp(self, item, canvas):
        """`ImageJ.actionPerformed`'s `imp`, `ImageJ.java:365-373`.

            ImagePlus imp = null;
            ...
            } else if (item.getParent()==Menus.getPopupMenu()) {
                Object parent = Menus.getPopupMenu().getParent();
                if (parent instanceof ImageCanvas)
                    imp = ((ImageCanvas)parent).getImage();
            }

        **The test is which popup the row hangs off, not which popup was clicked**, and
        that is the whole of #104's finding: the ROI popup is a *different* `PopupMenu`
        object, so this is false for its eight rows and they act on the **front** image
        rather than on the canvas that was right-clicked. Measured with a control rather
        than deduced — `docs/wayfinder/roi-popup-witness.tsv`, and see
        `image_canvas.roi_popup_menu` for how.

        So this reproduces ij1's *test* rather than its outcome. Special-casing the ROI
        popup would give the same answer today and would stop giving it the day
        `addRoiPopupMenu` is changed to re-parent — and it would hide the fact that ij1's
        behaviour here looks like an oversight, which is a thing a reader of this method
        should meet.

        `Menus.getOpenRecentMenu()`'s arm (`:366-368`) is not here: those rows are on the
        bar, `RecentOpener` is a thread PyFiji has no reader for, and `ui/` reaching them
        is `File ▸ Open Recent`'s own work.
        """
        if item.parent is not menus.popup_menu():                  # :369
            return None
        return canvas.imp if canvas is not None else None          # :370-372

    def _run_popup_row(self, item, canvas=None):
        """Send one popup row where **its own listener** sends it.

        The bar can dispatch on the label alone because every row on it has the same
        listener; the popup cannot, because its two builders attach different ones. See
        `menus.MenuItem.listener` — this method is the reason that field exists.

        **Three builders now**, and the third agrees with the first: `addRoiPopupMenu`
        also attaches `ij`, so its rows take the `Executer` path — with a null `imp`, which
        `_popup_imp` decides rather than this method.
        """
        if canvas is None:
            canvas = self._popup_parent
        imp = self._popup_imp(item, canvas)
        # **`String cmd = e.getActionCommand()`** (`ImageJ.java:358`), which is not the
        # label on three of the ROI popup's eight rows. This line read `item.label` until
        # #104 and was right only because no popup row had ever had an action command of
        # its own — `Add to Overlay` would have gone to `Executer` under its own name and
        # been answered *"Unrecognized command"*, since the command is `Add Selection...`.
        cmd = image_canvas.popup_item_command(item)
        if item.listener == macro_installer.LISTENER:
            # `MacroInstaller.actionPerformed` (`:549-563`) → a `MacroRunner` on the file's
            # own `macro "Popup Menu"` block. It refuses, naming the interpreter, and the
            # refusal is reported here rather than on a thread: ij1's runner is a `Thread`
            # because a macro can take seconds, and PyFiji's answer is immediate, so a
            # thread would exist only to carry one sentence. Same argument as `install`'s
            # `AutoRun` arm, which also declines to start what it cannot run.
            try:
                return macro_installer.popup_action_performed(cmd)
            except NotTranscribed as e:
                return executer.report_shortfall(cmd, e)
        # `ImageJ.actionPerformed`'s popup arm (`:369-373`): the image comes off the
        # popup's parent canvas and goes to `new Executer(cmd, imp)`, which is
        # `do_command`'s `imp` argument — the only caller in the whole program that passes
        # one, and the reason that parameter has always been there.
        return executer.do_command(cmd, imp)

    def _add_row(self, qmenu, item):
        """One `QAction` from one `ij1.menus.MenuItem`.

        The accelerator arrives as a **Java key code** with 0 meaning none, which is
        `Menus.addItem`'s own sentinel, and `menus.shortcut_token` turns it into the
        token `fiji_menubar` measured its column against.
        """
        if item.shortcut == 0:
            act = QAction(qt_label(item.label), self)
            qmenu.addAction(act)
            return act
        key = menus.shortcut_token(item.shortcut)
        # The accelerator's *text* is AWT's, not Qt's. Qt appends
        # `QKeySequence::toString(NativeText)` only when the text carries no tab of
        # its own, so writing the tab here displaces it — and NativeText is per-OS,
        # which ADR 0001 forbids. The QAction keeps the real sequence, so key
        # handling is untouched. See `fiji_menubar.accelerator_text`.
        act = QAction(f"{qt_label(item.label)}\t"
                      f"{fiji_menubar.accelerator_text(key, item.shift)}", self)
        seq = QKeySequence(("Ctrl+Shift+" if item.shift else "Ctrl+") + key)
        act.setShortcut(seq)
        if not seq.isEmpty():
            self._shortcut_map[seq[0].toCombined()] = act
        qmenu.addAction(act)
        return act

    # -- the command layer's UI end ---------------------------------------
    def _connect_command(self, act, label):
        """Point a menu row at `ij1.executer`, which owns the label -> command map.

        The UI holds no command identity of its own — it passes the label through,
        exactly as `Executer` does. A row nothing answers is a no-op, as ij1's is
        (`executer.Executer.run`), which matters because `ij1/menus.py` is a hand-written
        table with many rows nothing backs yet.

        **The predicate is `executer.answers`, and it was `label in COMMANDS` until
        [#198](https://github.com/aseeber/PyFiji/issues/198).** That was the right question
        while every answerable row had a table entry;
        [#70](https://github.com/aseeber/PyFiji/issues/70)'s four generators made it the
        wrong one. `answers` exists precisely because 137 rows are answered by `else_branch`
        and are in no table, and its own docstring says the survey's silent-row ratchet
        asked `label in COMMANDS` and had to stop. **The survey moved; this wire did not**,
        so 126 rows were enabled, labelled and silent — the shape
        [#15](https://github.com/aseeber/PyFiji/issues/15) called worse than a row that is
        not there, because each one has a refusal already worded and waiting in
        `LADDER_GAPS` and no user had ever seen one. Third recurrence of one predicate in
        two homes on this map (#141, #168).

        `answers` and not a second predicate, which is the ticket's own instruction: the
        two facts must not be able to drift again, and the only way to promise that is for
        there to be one of them.

        **`Autorun Examples` stays unconnected and is not a gap.** `answers` says no, and it
        is right: a `CheckboxMenuItem` sends an `ItemEvent`, so ij1 answers that row in
        `ImageJ.itemStateChanged`'s own first arm and never in `actionPerformed`. `_fill`
        wires it to `imagej.item_state_changed` through `toggled`, which is a different
        signal for a different event, and `imagej.is_item_state_only` is the one name both
        this file and `tools/command_survey.py` ask so the exemption cannot be two lists.
        """
        if not executer.answers(label):
            return
        act.triggered.connect(lambda _checked=False, lbl=label: self._run(lbl))

    def _run(self, label):
        """Start a command on its own thread and return at once.

        `IJ.doCommand` (`IJ.java:287-293`), which is the entry point every ij1 menu
        click and keyboard shortcut uses (`ImageJ.java:331, 383`). The click handler
        must not be where a command is *waited* for; that is the whole difference
        between this and `executer.run`, which is ij1's synchronous entry point and
        still exists for scripts and tests.

        Nothing is caught here any more. A command's own failures are handled where
        ij1 handles them, in `Executer.run`'s `catch (Throwable)`, and `NotTranscribed`
        — PyFiji's own shortfall, which must never be silent — is reported by
        `Executer._run_reporting`, because a `try` around a thread start would catch
        nothing at all.
        """
        executer.do_command(label)

    def _log(self, s):
        """`IJ.log`'s sink. Always goes to stderr, so a swallowed
        `<<Converter: image is locked>>` is never a silent failure; once the main window is
        on screen it also lands in a desktop `Log` window, and `<<error>> ` lines open an
        error dialog — a Fijera launched without a terminal would otherwise lose both."""
        print(s, file=sys.stderr)
        if crash_log.is_installed() and isinstance(s, str) and s.startswith("Exception\n \n"):
            crash_log.report_logged_exception(s, source="command")
        if not self._interactive_log_active():
            return
        try:
            self._append_to_log_window(str(s))
        except Exception:
            pass
        if isinstance(s, str) and s.startswith(ERROR_PREFIX):
            body = s[len(ERROR_PREFIX):]
            title, sep, message = body.partition(": ")
            if not sep or not title or len(title) > 60:
                title, message = "Fijera Error", body
            self._present_error_dialog(title, message)

    def _interactive_log_active(self):
        """True once the window is on screen (or a test forces it); a bare `MainWindow()`
        built by the suite never opens a `Log` window or a dialog."""
        try:
            return bool(self._force_log_ui or self.isVisible())
        except RuntimeError:
            return False

    def _live_log_window(self):
        """The registered, still-alive `Log` window — ours, or one another path registered."""
        win = self._log_window
        if win is not None:
            try:
                if shiboken6.isValid(win) and WindowManager.get_window(
                        text_window.LOG_TITLE) is win:
                    return win
            except RuntimeError:
                pass
            self._log_window = None
        other = WindowManager.get_window(text_window.LOG_TITLE)
        if other is not None and hasattr(other, "append") and shiboken6.isValid(other):
            self._log_window = other
            return other
        return None

    def _append_to_log_window(self, text):
        """Append `text` to the desktop `Log` window, creating it on first use.

        Opening it must not change which window or image is active, so the front window is
        restored afterwards; appending never raises or activates it."""
        from pyfiji.ui.text_window import TextWindow

        win = self._live_log_window()
        if win is not None:
            win.append(text)
            if self.isVisible() and not win.isVisible():
                win.show()
            return
        prev_front = WindowManager.front_window
        win = TextWindow(text_window.LOG_TITLE, "", append_rows(text), 400, 250,
                         parent=self)
        win.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        if prev_front is not None and prev_front is not win:
            WindowManager.set_window(prev_front)
        self._log_window = win
        if self.isVisible():
            win.show()

    def _present_error_dialog(self, title, message):
        """Queue an `IJ.error` dialog on the event loop, so a failing paint or command
        callback never nests a modal loop. Flood- and re-entrancy-guarded."""
        if self._error_dialog_open or self._error_dialog_count >= MAX_ERROR_DIALOGS:
            return
        QTimer.singleShot(0, self, lambda: self._run_error_dialog(title, message))

    def _run_error_dialog(self, title, message):
        if self._error_dialog_open or self._error_dialog_count >= MAX_ERROR_DIALOGS:
            return
        try:
            if not shiboken6.isValid(self):
                return
            presenter = self._error_presenter
            visible = self.isVisible()
        except RuntimeError:
            return
        if presenter is None and not visible:
            return
        self._error_dialog_count += 1
        self._error_dialog_open = True
        try:
            if presenter is not None:
                presenter(title, message)
            else:
                box = QMessageBox(QMessageBox.Icon.Warning, title, message,
                                  QMessageBox.StandardButton.Ok, self)
                box.setTextFormat(Qt.TextFormat.PlainText)
                box.setTextInteractionFlags(Qt.TextSelectableByMouse)
                box.exec()
                box.deleteLater()
        finally:
            self._error_dialog_open = False

    def _connect_marshal(self, signal, slot) -> None:
        """Connect a singleton `Marshal` signal and record its handle for `closeEvent` cleanup."""
        conn = signal.connect(slot)
        self._marshal_connections.append((signal, slot, conn))

    def _disconnect_marshal(self) -> None:
        """Idempotently disconnect all `Marshal` slots registered by this `MainWindow`."""
        if getattr(self, "_marshal_disconnected", False):
            return
        self._marshal_disconnected = True
        m = getattr(self, "marshal", None)
        conns = list(getattr(self, "_marshal_connections", ()))
        self._marshal_connections = []
        if m is None or not shiboken6.isValid(m):
            return
        for sig, slot, conn in conns:
            try:
                if conn is not None and not isinstance(conn, bool):
                    QObject.disconnect(conn)
                else:
                    sig.disconnect(slot)
            except (RuntimeError, TypeError, SystemError):
                pass

    def closeEvent(self, event):
        """Close owned windows cleanly, persist prefs on interactive exit, and disconnect Marshal."""
        from pyfiji.ij1 import prefs as prefs_mod

        quitting_app = bool(imagej.exit_when_quitting and not imagej.quitting())
        for win in list(self.image_windows):
            if shiboken6.isValid(win) and not getattr(win, "closed", False):
                try:
                    if getattr(win, "imp", None) is not None:
                        win.imp.changes = False
                    win.close()
                except Exception:
                    pass
        self.image_windows.clear()
        for frame in list(self._plug_in_frames):
            if shiboken6.isValid(frame):
                try:
                    frame.close()
                except Exception:
                    pass
        self._plug_in_frames.clear()
        if self._log_window is not None and shiboken6.isValid(self._log_window):
            try:
                self._log_window.close()
            except Exception:
                pass
        self._log_window = None
        if self.command_finder is not None and shiboken6.isValid(self.command_finder):
            try:
                self.command_finder.close()
            except Exception:
                pass
        if quitting_app:
            try:
                prefs_mod.save()
            except Exception:
                pass
        self._disconnect_marshal()
        super().closeEvent(event)
        if quitting_app:
            app_inst = QApplication.instance()
            if app_inst is not None:
                app_inst.quit()

    def dispatch_shortcut(self, event) -> bool:
        """Dispatch a `MainWindow` menu or app shortcut from another focused window.

        Skips bare modifier keys, text-input focus widgets, active modal dialogs, and
        text-centric editor/recorder/finder windows so standard text editing stays intact.
        """
        if not shiboken6.isValid(self):
            return False
        key = event.key()
        if key in (0, Qt.Key_unknown) or key in _MODIFIER_KEYS:
            return False
        mods = event.modifiers() & (
            Qt.ControlModifier | Qt.ShiftModifier | Qt.AltModifier | Qt.MetaModifier
        )
        if not (mods & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier)):
            return False
        focus = QApplication.focusWidget()
        if focus is not None and shiboken6.isValid(focus):
            if isinstance(focus, (QLineEdit, QTextEdit, QPlainTextEdit, QAbstractSpinBox)):
                return False
            if isinstance(focus, QComboBox) and focus.isEditable():
                return False
            win = focus.window()
            if win is not None and shiboken6.isValid(win):
                if type(win).__name__ in _SHORTCUT_EXCLUDED_WINDOWS:
                    return False
                if isinstance(win, QDialog) and win.isModal():
                    return False
        modal = QApplication.activeModalWidget()
        if modal is not None and shiboken6.isValid(modal):
            return False
        try:
            comb = QKeyCombination(mods, Qt.Key(key)).toCombined()
        except (ValueError, TypeError):
            return False
        if comb == self._focus_search_key:
            if shiboken6.isValid(self.status_bar):
                self.status_bar.focus_search()
                if self.isVisible():
                    self.raise_()
                    self.activateWindow()
                event.accept()
                return True
            return False
        if comb == self._toggle_theme_key:
            self.toggle_theme()
            event.accept()
            return True
        act = self._shortcut_map.get(comb)
        if act is not None and shiboken6.isValid(act) and act.isEnabled():
            act.trigger()
            event.accept()
            return True
        return False

    def _show_progress(self, value):
        """`ProgressBar.paint`'s end of it — the state machine already ran.

        `value` is `None` when the bar has finished, which draws ij1's idle state:
        flat background, no widget (`ij1/progress_bar.py`).
        """
        if not shiboken6.isValid(self) or not shiboken6.isValid(self.pbar):
            return
        self.pbar.progress = value
        self.pbar.update()

    def _beep(self):
        """`IJ.beep` -> `Toolkit.beep()`. Qt's nearest is the application alert.

        Routed through the Marshal like the rest because `ImagePlus.lock` beeps when
        another thread holds the image (`ImagePlus.java:206`) — so this really is
        raised off the GUI thread.
        """
        QApplication.beep()

    def keyPressEvent(self, e):
        """`ImageJ.keyPressed`, ImageJ.java:425-579 — reduced to the one key that
        reaches a running command.

        `IJ.setKeyDown(keyCode)` runs for every key in ij1 (`:429`) and Escape is one
        case of it, setting the flag 28 loops poll. The rest of that method — the
        shortcut tables, the bracket grammar, the ROI nudges — is the menu-bar work
        that `ij1/menus.py`'s docstring already lists as a known gap, and none of it
        is this ticket's.

        `abortPluginOrMacro`'s other two branches (`:645-663`) have nothing to act on
        here: PyFiji has no ROI modification state and no macro interpreter. See
        `IJ.set_escape_pressed`.
        """
        if e.key() == Qt.Key_Escape:
            IJ.set_escape_pressed()
            return
        super().keyPressEvent(e)

    def _check_type_row(self, label):
        """`Menus.updateMenus`'s sink — tick one of the nine rows, or none.

        All nine are cleared first and no image leaves them all clear, which is
        ij1's own behaviour (`Menus.java:1236-1247`) and not a fallback to 8-bit.
        """
        if not shiboken6.isValid(self):
            return
        for name, act in self._type_actions.items():
            if shiboken6.isValid(act):
                act.setChecked(name == label)

    def _open_command_finder(self, query):
        """`command_finder.show_listener` — runs on whatever thread the command is on.

        Two callers and one window: Fiji's search field, which calls this on the GUI
        thread (ADR 0013 — Fiji opens a SciJava `JDialog` there instead, and that
        divergence is the whole of what the boundary between "the widget is in scope"
        and "its result surface is not" costs on screen), and
        `Plugins ▸ Utilities ▸ Find Commands...` since #321, which calls it from a
        command's own thread. So it emits and waits, `_show_image`'s mechanism for
        `_show_image`'s reason: a same-thread emit is delivered directly and a
        cross-thread one is queued, one emit for both of ADR 0009's entry points.

        **It returns the window**, because `ij.plugin.CommandFinder` keeps its frame in a
        static and tests it on the next click (`CommandFinder.java:437-443`).

        `query` is put in the prompt only when it is not empty, which is ij1's own test at
        `:438`: an empty initial search leaves an existing finder's prompt alone, and
        blanking it would lose a query the user typed.
        """
        box = {"done": threading.Event(), "win": None, "error": None, "owner": self}
        self.marshal.command_finder.emit((query, box))
        box["done"].wait()
        if box["error"] is not None:
            raise box["error"]
        return box["win"]

    def _open_finder_window(self, payload):
        """The GUI-thread end. Always sets the Event, however it goes.

        The `finally` is load-bearing for `_open_shown_image`'s reason: a throw in here
        would otherwise park the command thread on `wait()` for the rest of the session
        with nothing on screen to say why.
        """
        query, box = payload
        owner = box.get("owner")
        if owner is not None and owner is not self:
            return
        try:
            from pyfiji.ui.command_finder import CommandFinderWindow

            if self.command_finder is None or not shiboken6.isValid(self.command_finder):
                self.command_finder = CommandFinderWindow(self)
            if query:                                       # CommandFinder.java:438
                self.command_finder.search(query)
            self.command_finder.show()
            self.command_finder.raise_()
            box["win"] = self.command_finder
        except BaseException as e:
            box["error"] = e
        finally:
            box["done"].set()

    # -- ij.plugin.frame.PlugInFrame's far end, for #406 --------------------
    def _open_plug_in_frame(self, factory):
        """`Marshal.plug_in_frame`'s near end — runs on whatever thread the command is on.

        `_open_command_finder`'s mechanism exactly, and for its reason: ij1 builds the frame
        inside a constructor `Executer` is running on a command's own thread, Qt forbids
        building a widget there, and the caller needs the window back because it keeps it in
        a static. So it emits and waits; a same-thread emit is delivered directly and a
        cross-thread one is queued, one emit for both of ADR 0009's entry points.

        `factory` is a class rather than an instance — the whole point of one seam for every
        `PlugInFrame` subclass. It is called on the GUI thread with this window as parent.
        """
        box = {"done": threading.Event(), "win": None, "error": None, "owner": self}
        self.marshal.plug_in_frame.emit((factory, box))
        box["done"].wait()
        if box["error"] is not None:
            raise box["error"]
        return box["win"]

    def _build_plug_in_frame(self, payload):
        """The GUI-thread end. Always sets the Event, however it goes.

        The `finally` is load-bearing for `_open_shown_image`'s reason: a throw in here would
        otherwise park the command thread on `wait()` for the rest of the session with nothing
        on screen to say why.

        **`show()` is here and not in the constructor**, where `LineWidthAdjuster.java:79`
        has it. The suite builds these windows and never shows them —
        `tests/conftest.py`'s rule is that nothing in it paints on anybody's desktop — and
        `ui/command_finder.CommandFinderWindow` made the same split for the same reason. What
        the constructor keeps is everything ij1 does *before* `show()`, which includes
        `WindowManager.addWindow` at `:35`; so a window built and not shown is already
        registered, and `get_non_image_titles()` answers with it. That is not a convenience —
        it is ij1's own order, and it is why the row's committed cell can be graded with no
        screen.

        **A factory may answer `None`, and exactly one does.**
        `ui/text_window.TextWindow.from_file` is `TextWindow.java:141-154`, whose `else` arm is
        `dispose()` (`:153`) — a cancelled chooser builds a frame and throws it away without
        ever reaching `show()`. The guard is that arm and nothing else;
        [#528](https://github.com/aseeber/PyFiji/issues/528) added it, and every other factory
        here returns a window by construction.
        """
        factory, box = payload
        owner = box.get("owner")
        if owner is not None and owner is not self:
            return
        try:
            win = factory(self)
            if win is not None:                             # TextWindow.java:152-153
                self._plug_in_frames = [
                    w for w in self._plug_in_frames if shiboken6.isValid(w)
                ]
                if win not in self._plug_in_frames:
                    self._plug_in_frames.append(win)
                if type(win).__name__ not in _SHORTCUT_EXCLUDED_WINDOWS:
                    win.installEventFilter(self._shortcut_filter)
                win.show()                                  # LineWidthAdjuster.java:79
                win.raise_()
            box["win"] = win
        except BaseException as e:
            box["error"] = e
        finally:
            box["done"].set()

    def _open_color_thresholder(self, model=None):
        """`color_thresholder.show_listener` — `Image ▸ Adjust ▸ Color Threshold...`."""
        from pyfiji.ui.color_thresholder import ColorThresholderWindow

        return self._open_plug_in_frame(
            lambda parent: ColorThresholderWindow(model, parent)
        )

    def _open_line_width_adjuster(self):
        """`line_width_adjuster.show_listener` — `Image ▸ Adjust ▸ Line Width... `.

        The import is inside for `_open_finder_window`'s reason: `ui/line_width_adjuster`
        imports Qt widgets this module does not otherwise need, and a module-level import
        would make every `ui/` consumer pay for a window most sessions never open.
        """
        from pyfiji.ui.line_width_adjuster import LineWidthAdjusterWindow

        return self._open_plug_in_frame(LineWidthAdjusterWindow)

    def _memory_monitor_theme_colors(self):
        """`memory_monitor.theme_colors_listener` — active plot `(bg, fg)` RGB pair."""
        spec = theme.current_theme()
        return spec.hist_plot_bg, spec.hist_plot_fg

    def _open_memory_monitor(self):
        """`memory_monitor.show_listener` — `Plugins ▸ Utilities ▸ Monitor Memory...`.

        The import is inside for `_open_line_width_adjuster`'s reason. Nothing else is
        needed: the timer that replaces `MemoryMonitor.java:63-69`'s loop is the window's and
        starts from `showEvent`, which `_build_plug_in_frame`'s `show()` is what fires — so
        the loop begins where ij1 begins it without this seam knowing there is one.
        """
        from pyfiji.ui.memory_monitor import MemoryMonitorWindow

        return self._open_plug_in_frame(MemoryMonitorWindow)

    def _open_function_finder(self, finder):
        """`function_finder.show_listener` — `Editor.show_macro_functions()`."""
        from pyfiji.ui.function_finder import FunctionFinderWindow

        return self._open_plug_in_frame(
            lambda parent: FunctionFinderWindow(finder, parent)
        )

    def _open_control_panel(self, node, pcp, is_main_panel, location):
        """`control_panel.show_listener` — `Plugins ▸ Utilities ▸ Control Panel...`.

        `new TreePanel(root, pcp, main, location)` (`ControlPanel.java:699-708`), built on the
        GUI thread through the slot `_open_plug_in_frame` already owns. The import is inside
        for `_open_line_width_adjuster`'s reason.

        **This one is called back into from the GUI thread as well as from a command's.**
        `TreePanel.tear_off` runs on a mouse event and asks `ControlPanel.new_panel` for
        another panel, so the emit here is a same-thread one — delivered directly, which is
        the case `_open_plug_in_frame`'s docstring already covers for ADR 0009's two entry
        points and which no earlier seam has exercised from a widget.
        """
        from pyfiji.ui.control_panel import TreePanel

        return self._open_plug_in_frame(
            lambda parent: TreePanel(node, pcp, is_main_panel, location, parent))

    def _open_paste_controller(self):
        """`paste_controller.show_listener` — `Edit ▸ Paste Control...`.

        The second user of `_open_plug_in_frame`, and it is two lines because the seam above
        was built for a class rather than for a window: the factory is the payload, so a new
        `PlugInFrame` subclass costs a method here and nothing in `ui/command_thread.Marshal`.
        The import is inside for `_open_line_width_adjuster`'s reason.
        """
        from pyfiji.ui.paste_controller import PasteControllerWindow

        return self._open_plug_in_frame(PasteControllerWindow)

    # -- ij.text.TextWindow's far end, for #483 -----------------------------
    def _open_text_window(self, title, headings, lines, width, height):
        """`text_window.show_listener` — the seam every `ij.text.TextWindow` comes through.

        `new TextWindow(title, headings, ArrayList, width, height)`
        (`TextWindow.java:73-80`), built on the GUI thread through the slot `_open_plug_in_frame`
        already owns. **The payload of `Marshal.plug_in_frame` is a factory**, which is the
        whole reason a window with five constructor arguments needs no second signal: the
        arguments are closed over here and the far end still calls `factory(self)`.

        A `TextWindow` is **not** a `ui/plug_in_frame.PlugInFrame` — it is a `java.awt.Frame`
        subclass in ij1 too — so the slot's name is now wider than its one class. Named here
        rather than renamed: the signal is `ui/command_thread.Marshal`'s published surface and
        the shape it carries is *"build a top-level window on the GUI thread and hand it
        back"*, which is what both classes want.
        """
        from pyfiji.ui.text_window import TextWindow

        return self._open_plug_in_frame(
            lambda parent: TextWindow(title, headings, lines, width, height, parent))

    def _open_text_file_window(self, path, width, height):
        """`text_window.file_show_listener` — the **fourth** constructor's seam, for #528.

        `new TextWindow(String path, int width, int height)` (`TextWindow.java:141-154`), which
        is not `create` and therefore not `_open_text_window`'s window:
        `ij1/text_window.py`'s §THE FOURTH CONSTRUCTOR IS NOT `create` is the nine statements
        of difference.

        **The one seam here whose factory can answer `None`**, which is `:153`'s `dispose()`
        on a cancelled chooser; `_build_plug_in_frame` carries the guard and names this as its
        only caller. The file is read on *this* thread, inside the factory, on the GUI side —
        which is ij1's too, since `openFile` is called from the constructor.
        """
        from pyfiji.ui.text_window import TextWindow

        return self._open_plug_in_frame(
            lambda parent: TextWindow.from_file(path, width, height, parent))

    # -- ij.plugin.frame.Editor's far end, for #495 -------------------------
    def _open_editor(self, rows, columns, font_size, options):
        """`editor.show_listener` — the seam every `ij.plugin.frame.Editor` comes through.

        `new Editor(rows, columns, fontSize, options)` (`Editor.java:133-176`), built on the
        GUI thread through the slot `_open_plug_in_frame` owns. `_open_text_window`'s shape
        exactly, and the third class to take it: the payload is a factory, so a window with
        four constructor arguments needs no second signal and no bookkeeping here.

        Unlike `TextWindow`, this one **is** a `ui/plug_in_frame.PlugInFrame`, so the slot's
        name fits it for the first time since #330 — the sentence one screen up that says the
        name is now wider than its one class is still right and is now right about two of the
        four users rather than one of three.
        """
        from pyfiji.ui.editor import Editor

        return self._open_plug_in_frame(
            lambda parent: Editor(rows, columns, font_size, options, parent))

    # -- ij.plugin.frame.PlugInDialog's far end, for #499 -------------------
    def _open_color_picker(self):
        """`color_picker.show_listener` — `Image ▸ Color ▸ Color Picker...`.

        The **fourth** window class through `Marshal.plug_in_frame`, and the first that is not
        a `java.awt.Frame` at all: `ui/plug_in_dialog.PlugInDialog` is a `java.awt.Dialog`, so
        the slot's name is now wider than its classes in a second direction — `_open_text_window`
        widened it from one class to two and this widens it from one AWT superclass to two.
        Still no second signal and no bookkeeping, because the payload is a factory and
        `_build_plug_in_frame` calls it with this window as parent; see
        `ui/plug_in_dialog.PlugInDialog.__init__` on what that parent means for a `Dialog`,
        where it is ij1's `owner` argument and not a Qt-only convenience.

        The import is inside for `_open_line_width_adjuster`'s reason.
        """
        from pyfiji.ui.color_picker import ColorPickerWindow

        return self._open_plug_in_frame(ColorPickerWindow)

    # -- ij.plugin.frame.RoiManager's far end, for #537 --------------------
    def _open_roi_manager(self, manager):
        """`roi_manager.show_listener` — `Analyze ▸ Tools ▸ ROI Manager...` and the two
        `Image ▸ Overlay` rows that reach the same constructor.

        The **fifth** window class through `Marshal.plug_in_frame`, and the first whose
        factory closes over an object rather than over constructor arguments: the manager's
        ROIs live in `ij1/roi_manager.RoiManager`, which exists before this window does, and
        the window is a view over it. `_open_editor` closes over four scalars for the same
        slot, so the payload being a factory is what makes both free — see
        `_open_plug_in_frame`.

        The import is inside for `_open_line_width_adjuster`'s reason.
        """
        from pyfiji.ui.roi_manager import RoiManagerWindow

        return self._open_plug_in_frame(
            lambda parent: RoiManagerWindow(manager, parent))

    # -- ij.plugin.frame.Channels' and Commands' far ends, for #535 ---------
    def _open_channels(self):
        """`channels.show_listener` — `Image ▸ Color ▸ Channels Tool...`.

        The **second** `ui/plug_in_dialog.PlugInDialog` through this slot and the first that
        adds no window class to it: `_open_color_picker` widened the slot from one AWT
        superclass to two and this one widens nothing, which is what a mechanism entry looks
        like when it is being *drained* rather than extended.

        No arguments, because `IJ_Props.txt` `color05` is a bare class name and the checkbox
        count the constructor needs is read off the current image rather than handed in.

        The import is inside for `_open_line_width_adjuster`'s reason.
        """
        from pyfiji.ui.channels import ChannelsWindow

        return self._open_plug_in_frame(ChannelsWindow)

    def _open_frame_commands(self, entries):
        """`frame_commands.show_listener` — `Plugins ▸ Utilities ▸ Commands...`.

        The **sixth** window class through `Marshal.plug_in_frame` and the fourth that is a
        `ui/plug_in_frame.PlugInFrame`. Its factory closes over the list's entries, which is
        `_open_editor`'s shape rather than `_open_roi_manager`'s: four scalars there, one
        tuple here, and in both cases the payload being a factory is what makes the argument
        free.

        **The entries are computed before the window exists** because `Commands.java:42-60`
        computes them before any widget does — `frame_commands.stored_list` is that parse and
        `frame_commands.Commands.run` is what calls it. A window that re-derived them could
        disagree with the model about what `commands.cmds` meant.

        The import is inside for `_open_line_width_adjuster`'s reason.
        """
        from pyfiji.ui.frame_commands import CommandsWindow

        return self._open_plug_in_frame(
            lambda parent: CommandsWindow(entries, parent))

    def _open_sync_windows(self):
        """`sync_windows.show_listener` — `Analyze ▸ Tools ▸ Synchronize Windows`.

        The **seventh** window class through `Marshal.plug_in_frame` and the fifth that is a
        `ui/plug_in_frame.PlugInFrame`. No arguments, because `SyncWindows.java:109`'s
        `updateWindowList()` reads the open images out of `WindowManager` itself — the
        opposite of `_open_frame_commands`, where the list is a preference the `ij1/` half has
        to parse before any widget exists.

        **The first through this slot that subscribes to a registry from its constructor**,
        and it subscribes to two (`:111-112`). Nothing here has to know: the window registers
        itself, as `CommandsWindow` does, so the slot stays what it was.

        The import is inside for `_open_line_width_adjuster`'s reason.
        """
        from pyfiji.ui.sync_windows import SyncWindowsWindow

        return self._open_plug_in_frame(SyncWindowsWindow)

    def _open_fitter(self, model):
        """`fitter.show_listener` — `Analyze ▸ Tools ▸ Curve Fitting...`.

        The **ninth** window class through `Marshal.plug_in_frame` and the sixth that is a
        `ui/plug_in_frame.PlugInFrame`. The argument is `_open_roi_manager`'s kind and not
        `_open_contrast_adjuster`'s: it is the `ij.plugin.frame.Fitter` the row is already
        running, whose methods are the window's handlers, rather than a term that picks which
        row was clicked. `ij1/fitter.py`'s `show_listener` comment has the whole reason the
        model exists before the frame.

        **The one seam here that can be asked twice.** See `__init__`.

        The import is inside for `_open_line_width_adjuster`'s reason.
        """
        from pyfiji.ui.fitter import FitterWindow

        return self._open_plug_in_frame(lambda parent: FitterWindow(model, parent))

    def _open_recorder(self):
        """`recorder.show_listener` — `Plugins ▸ Macros ▸ Record...`.

        The **tenth** window class through `Marshal.plug_in_frame` and the seventh that is a
        `ui/plug_in_frame.PlugInFrame`. No argument, `_open_line_width_adjuster`'s shape:
        the `Recorder`'s state is thirteen module statics rather than an instance, so there
        is no model to hand over — `ij1/recorder.py`'s *"it holds no recorder state"* is the
        reading and it is why this is the shorter of the two listener shapes.

        The import is inside for `_open_line_width_adjuster`'s reason.
        """
        from pyfiji.ui.recorder import RecorderWindow

        return self._open_plug_in_frame(RecorderWindow)

    # -- ij.plugin.frame.ContrastAdjuster's far end, for #554 ---------------
    def _open_contrast_adjuster(self, arg):
        """`contrast_adjuster.show_listener` — `Image ▸ Adjust`'s three windows.

        The **eighth** window class through `Marshal.plug_in_frame` and the third
        `ui/plug_in_dialog.PlugInDialog`, after `_open_color_picker` (#499) and
        `_open_channels` (#535).

        **The first listener here whose parameter says which row was clicked.**
        `_open_text_window`, `_open_editor`, `_open_roi_manager` and `_open_frame_commands`
        all take arguments out of the `ij1/` side's own state; `_open_command_finder` takes
        the *command table's* argument, as this does, and uses it as one row's initial
        query. This is the only one where the argument is the row's identity, because
        `ContrastAdjuster.java:68-75` is three rows of one class told apart by nothing else.
        The lambda is `_open_text_window`'s shape and the reason is new.

        The import is inside for `_open_line_width_adjuster`'s reason.
        """
        from pyfiji.ui.contrast_adjuster import ContrastAdjusterWindow

        return self._open_plug_in_frame(
            lambda parent: ContrastAdjusterWindow(arg, parent))

    # -- ij.plugin.frame.ThresholdAdjuster's far end, for #555 -------------
    def _open_threshold_adjuster(self):
        """`threshold_adjuster.show_listener` — `Image ▸ Adjust ▸ Threshold...`.

        The **ninth** window class through `Marshal.plug_in_frame` and the fourth
        `ui/plug_in_dialog.PlugInDialog`, after `_open_color_picker` (#499),
        `_open_channels` (#535) and `_open_contrast_adjuster` (#554).

        No arguments, `_open_channels`' shape: `IJ_Props.txt` `adjust04` is a bare class name
        and this class is one menu row, where the listener immediately above it is the only
        one in the tree whose parameter is the row's identity. So the slot's widest shape and
        its narrowest are two consecutive landings in one submenu.

        The import is inside for `_open_line_width_adjuster`'s reason.
        """
        from pyfiji.ui.threshold_adjuster import ThresholdAdjusterWindow

        return self._open_plug_in_frame(ThresholdAdjusterWindow)

    # -- java.awt.Window.toFront's far end, for #326 ------------------------
    def _front(self, target):
        """`Frame.setExtendedState` then `Window.toFront`, on the GUI thread.

        **One slot and no filter**, which is what carrying the widget buys: `repaint`,
        `geometry`, `sliders_enabled` and `animate` each compare an `ImagePlus` at their far
        end because every window is listening to all four, and this one is handled once, here,
        for the object that asked for it.

        Both flags are read off `target` and cleared here, so the state and the raise are
        applied exactly as often as they were requested. `set_extended_state` and
        `to_front` each emit, so a `Window ▸ Tile` step arrives as two calls — the first
        un-maximises without reordering anything, and the second raises. That is
        `WindowOrganizer.java:111-116`'s own order.

        `isMinimized()` is `WindowManager.toFront`'s `getState()==Frame.ICONIFIED`
        (`WindowManager.java:642-643`), asked here because this is the only place it can be
        asked: minimising is the window manager's doing and it tells `ij1/` nothing.
        """
        if not shiboken6.isValid(target):
            return
        if target.pending_state is not None:
            # `Frame.NORMAL` is the only value any caller passes — see
            # `ij1/image_window.NORMAL` — and `WindowNoState` is Qt's word for it.
            target.setWindowState(Qt.WindowNoState)
            target.pending_state = None
        if target.pending_front:
            target.pending_front = False
            if target.isMinimized():
                target.showNormal()
            target.raise_()
            target.activateWindow()

    def to_front(self):
        """`ImageJ.toFront()` — `imagej.to_front_listener`'s far end.

        A command's thread reaches this, so it emits rather than raising directly; the
        main window is both the emitter and the receiver of that one hop, which is the
        only asymmetry in the seam.
        """
        self.pending_front = True
        self.marshal.front.emit(self)

    def dispose_window(self):
        """`ImageJ.run:867`'s `dispose()` — `imagej.dispose_listener`'s far end.

        The `Quit` thread reaches this, so it emits rather than closing directly, and the main
        window is both the emitter and the receiver of that hop — `to_front` above has the
        only other instance of that asymmetry, for the same reason: the application is its own
        target.

        **Not named `dispose`**, which is what ij1 calls it, because `QWidget` has no such
        method and a reader meeting `self.dispose()` beside `self.close()` would reasonably
        take one for the other. `ui/image_window.ImageWindow._dispose` is the private form of
        the same statement on a different window and does more than this one: there the frame
        owns four marshalled connections and a place in `MainWindow.image_windows`, and here
        the thing being destroyed is the application's own frame and the next statement in
        ij1 ends the process.
        """
        self.marshal.dispose.emit(self)

    def _dispose_window(self, target):
        """`Marshal.dispose`'s slot — the close, on the GUI thread.

        One slot and no filter, which is `_front`'s arrangement and its reason: the payload is
        the widget that asked, so there is nothing to compare at this end.

        `QWidget.close()` and not `hide()`, because ij1's `dispose()` releases the native
        window rather than making it invisible, and `close()` is Qt's word for that on a
        top-level widget. Nothing here reads a return value: `ImageJ.run`'s next statement is
        the exit, and a `closeEvent` that vetoed the close would be vetoing a quit that has
        already passed both of its stopping arms.
        """
        if not shiboken6.isValid(target):
            return
        target.close()

    def _max_window_bounds(self):
        """`gui.max_window_bounds_listener`'s far end — this window's screen's work area.

        `QScreen.availableGeometry()`, which `ij1/gui.py` records as the same rectangle
        AWT's `GraphicsConfiguration.getBounds()` shrunk by `Toolkit.getScreenInsets()`
        reports: `0,0 2560x1392` on this desktop, with a 48 px taskbar at the bottom.

        Read live rather than cached, unlike `ui/image_window`'s, and the difference is
        the thread: that one is read in a constructor because `canEnlarge` asks for it
        from a command, and this one is already on a command's thread when it is asked.
        **`screen()` on a `QWidget` is a read of the widget's screen association**, which
        Qt allows off the GUI thread as a property read; the value moves only when the
        window is dragged to another monitor, which is `GUI.getMaxWindowBounds`'s own
        per-component answer arriving by a different route.
        """
        scr = (self.screen() if shiboken6.isValid(self) else None) or QApplication.primaryScreen()
        if scr is None:
            return (0, 0, 1920, 1080)
        g = scr.availableGeometry()
        return g.x(), g.y(), g.width(), g.height()

    def _screen_bounds(self):
        """`gui.screen_bounds_listener`'s far end — this window's screen, taskbar and all.

        `QScreen.geometry()` where `_max_window_bounds` above takes `availableGeometry()`,
        which is ij1's one method under its two names: `getScreenBounds(Component)` is
        `getScreenBounds(component, false)` and `getMaxWindowBounds(Component)` is the same
        body with the flag true (`GUI.java:94-96`, `:106-108`). On ADR 0001's desktop the
        two answer `0,0 2560x1440` and `0,0 2560x1392`.

        Read live and off `screen()` for `_max_window_bounds`' reasons, both of which apply
        here unchanged — a command's thread is already what asks, and the value moves only
        when the window is dragged to another monitor, which is
        `GUI.getScreenBounds`'s own per-component answer arriving by a different route.

        [#599](https://github.com/aseeber/PyFiji/issues/599), for
        `Plugins ▸ Utilities ▸ Capture Screen` and `Capture Delayed...`.
        """
        scr = (self.screen() if shiboken6.isValid(self) else None) or QApplication.primaryScreen()
        if scr is None:
            return (0, 0, 1920, 1080)
        g = scr.geometry()
        return g.x(), g.y(), g.width(), g.height()

    def _screen_device_bounds(self):
        """`gui.screen_device_bounds_listener`'s far end — every screen, in Qt's order.

        `QGuiApplication.screens()` and `QScreen.geometry()` for each, which is
        `GraphicsEnvironment.getScreenDevices()` and `GraphicsConfiguration.getBounds()`
        flattened one level; `ij1/gui.screen_device_bounds` argues the flattening.

        **`geometry()` and not `availableGeometry()`**, because `listMonitors` reads
        `gc[i].getBounds()` (`JavaProperties.java:148`) — the device rectangle, taskbar
        included — where `getMaxWindowBounds` is the one that deducts insets. The pair is
        `_screen_bounds` / `_max_window_bounds` above and this is the first side.

        Read live for those two methods' reason, with one of theirs removed: this does not
        ask `self.screen()` at all, so there is no per-widget association to go stale —
        the list is the application's.
        """
        return tuple((g.x(), g.y(), g.width(), g.height())
                     for g in (s.geometry() for s in QApplication.screens()))

    def show_startup_status(self):
        """`ImageJ.java:247`'s line, shown once when the window opens.

        Called by the entry point rather than from `__init__`, for the same reason
        `prefs.load` is (`ImageJ.java:160`): it reports a count that only exists once
        the command registry is populated, and a constructor that reports state is a
        constructor that can report it too early.
        """
        self.set_status(imagej.startup_status())

    def set_status(self, s):
        if not shiboken6.isValid(self) or not shiboken6.isValid(self.status_bar):
            return
        self.status_bar.set_status(s)

    def open_image(self, imp, show=True, factory=None):
        """Show an `ImagePlus` and make it the current image.

        Takes an `ImagePlus` rather than an array and a name: a command asks
        `WindowManager` what to act on, so an image that is not registered there is
        an image no menu row can reach.

        `show=False` builds and registers the window without displaying it, which is
        a split ij1 already has: `Opener.openImage` returns an `ImagePlus` and
        displays nothing (`Opener.java:239`), and `ImagePlus.show()` is the separate
        step. It is what the Qt tests use — they assert against real widgets and must
        put no window on anyone's screen, and `processEvents` while a window is being
        shown raises `RPC_E_CANTCALLOUT_ININPUTSYNCCALL` on Windows.

        **This method is `ImageWindow(ImagePlus, ImageCanvas)`' body**, which the comment
        below has said since #38 and which [#580](https://github.com/aseeber/PyFiji/issues/580)
        made load-bearing: the two reads ij1 makes *before* it registers —
        `imp.getOpenAsHyperStack()` at `:84` and `imp.getWindow()` at `:92` — have to
        happen here, because `:104-105`'s registration is the three statements below the
        constructor call and `:107`'s whole question is what the field held before them.
        A capture inside the Qt constructor would read the same two values today and
        would stop being the constructor's read the day `imp.win` is set any earlier.
        """
        # `:84` and `:92`, both read before anything is registered. `previous` is ij1's
        # `previousWindow` local and is what picks between the two arms at `:107`; a
        # window arriving over a live one is the **replacing** constructor and is
        # `ImageWindow.replace_previous_window` below.
        open_as_hyperstack = imp.open_as_hyperstack           # :84
        previous = imp.get_window()                           # :92
        # **The class is the stack test**, as ij1's `ImagePlus.show()` does it:
        #     if (stack.size()>1 && win!=null && !(win instanceof StackWindow))
        #         win = new StackWindow(this);            // ImagePlus.java:316,511
        # #38 chose a subclass over a mode, so the choice has to be made somewhere,
        # and this is where ij1 makes it. `ImagePlus.setStack` makes it a second time
        # when a command crosses stack size 1 in either direction (`:867-877`) —
        # nothing in milestone 2 does, since `Z Project...` produces a *new* image, so
        # that swap is deliberately not built.
        from pyfiji.ui.image_window import ImageWindow
        from pyfiji.ui.stack_window import StackWindow
        if factory is not None:
            # ij1 makes the same choice in a *third* place: `HistogramPlot.show:371` is
            # `new HistogramWindow(this, …)` with no test at all, because the caller
            # already knows which subclass it wants. `factory` is that call site —
            # everything below this line is still `ImageWindow`'s constructor's job and is
            # done once, here, for whichever subclass arrived.
            w = factory(self, imp)
        else:
            cls = StackWindow if imp.stack_size() > 1 else ImageWindow
            w = cls(self, imp)
        self.image_windows.append(w)
        imp.win = w
        # The image's own two seams — repaint and the stack sliders — marshalled the
        # same way `IJ`'s are, because a command raises both from its worker thread.
        self.marshal.install_image(imp)
        WindowManager.set_current_image(imp)               # :104, `addWindow(this)`
        menus.update_menus()                               # :52, inside setCurrentWindow
        if previous is not None:                           # :107
            # `:108-131`. The window class owns it because `:114` picks an arm by class;
            # `display` is passed rather than imported there so that `conftest`'s
            # substitution of this module's own name still reaches `:118`.
            shown = w.replace_previous_window(
                previous, open_as_hyperstack, display if show else None)
        else:
            shown = False
        if show and not shown:                             # :152, the `else` arm's show
            display(w)
        return w

    def _open_histogram_window(self, window):
        """`histogram_window.show_listener` — `HistogramPlot.show:371`'s constructor, and
        `Distribution.java:117`'s.

        The same emit-and-wait as `_show_image`, because it **is** `_show_image`: ij1's
        `HistogramWindow` constructor reaches `WindowManager.addWindow` through
        `ImageWindow`'s, so the registration this needs is the registration every image
        window needs.

        **The argument is the finished `ij1` window** as of
        [#598](https://github.com/aseeber/PyFiji/issues/598), where it used to be the plot
        and the source image. That is not a simplification: the class has two constructors
        with callers and only one of them has a plot, so the seam had to be widened to the
        one thing both produce. What the factory carried before — the source image, which
        `setup:194` reads to decide the button row — is now on the object, because `setup`
        has already run inside the constructor.
        """
        from pyfiji.ui.histogram_window import HistogramWindow

        return self._show_image(
            window.imp, lambda app, imp: HistogramWindow(app, window))

    def _open_lut_window(self, window):
        """`lut_window.show_listener` — `LutViewer.java:122`'s constructor.

        The same emit-and-wait as `_open_histogram_window`, because it is the same
        statement one subclass over: `LutWindow`'s `super(imp, ic)` reaches
        `WindowManager.addWindow` through `ImageWindow`'s, so the registration this needs
        is the registration every image window needs. `command-effects.tsv:173`'s
        `nwin=2>3` and `front=Look-Up Table` are that registration measured.
        """
        from pyfiji.ui.lut_window import LutWindow

        return self._show_image(
            window.imp, lambda app, imp: LutWindow(app, window))

    # -- ImagePlus.show's two halves ---------------------------------------
    def _show_image(self, imp, factory=None):
        """`image_plus.show_listener` — runs on whatever thread the command is on.

        Emit and wait, which is `ui/generic_dialog._show`'s mechanism for
        `AutoConnection`'s reason: a **same-thread** emit is delivered directly, so
        `executer.run` — what `IJ.run` and the test suite use — has its window
        before this returns; a **cross-thread** emit is queued, so a worker blocks
        here while the GUI thread builds the widget. One emit, both of ADR 0009's
        entry points, no second code path.

        It waits rather than firing and forgetting because **ij1's `show()` is
        synchronous**: `ImageWindow`'s constructor reaches
        `WindowManager.addWindow`, so on the line after `show()` the new image is
        the current one and `makeUniqueName` already counts it. A queued emit would
        leave `WindowManager.current_image` pointing at the old image for a window
        of time nothing can name — and `ZProjector` calls `imp.unlock()` on the
        line after showing.

        The exception is re-raised **on the calling thread** rather than swallowed,
        so a failure to build a window surfaces where `Executer.run`'s handler can
        see it instead of only in Qt's own output.
        """
        box = {"done": threading.Event(), "win": None, "error": None,
               "factory": factory, "owner": self}
        self.marshal.show_image.emit((imp, box))
        box["done"].wait()
        if box["error"] is not None:
            raise box["error"]
        return box["win"]

    def _open_shown_image(self, payload):
        """The GUI-thread end. Always sets the Event, however it goes.

        The `finally` is load-bearing for the same reason
        `ui/generic_dialog._open`'s is: a throw in here would otherwise park the
        command thread on `wait()` for the rest of the session with nothing on
        screen to say why.
        """
        imp, box = payload
        owner = box.get("owner")
        if owner is not None and owner is not self:
            return
        try:
            box["win"] = self.open_image(imp, factory=box.get("factory"))
        except BaseException as e:
            box["error"] = e
        finally:
            box["done"].set()
