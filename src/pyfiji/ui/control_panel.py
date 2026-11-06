"""SCAFFOLDING — `ControlPanel`'s `TreePanel`, Qt over `ij1/control_panel.py`.

Scaffolding rather than measured, in `ui/command_finder.py`'s sense and for a sharper
reason than that one has: this window is a `javax.swing.JFrame` holding a `JTree`
(`ControlPanel.java:715-718`) under **Metal**, not under the system look and feel —
`ControlPanel`'s constructor (`:57-60`) is two commented-out lines and the second of them
is `Java2.setSystemLookAndFeel()`. So what ij1 draws here is Swing's own cross-platform
widget set, which no part of this port reproduces and which no reference in this tree has
captured. Everything that decides *content* is transcribed next door: the tree is
`ij1/control_panel.recurse_sub_menu` over PyFiji's own menu bar, the title is the root
node's name, and the geometry is a preference key read from the file.

**One number here is measured, and it is the window's width.** The restored main panel is
`136` px wide in `docs/wayfinder/ij-prefs-fixture.txt:7` and `136` px wide in the cell
`tests/test_simple_commands.py:1452` reads — two sessions, two origins, two heights, one
width — and `ControlPanel.restore_geometry` is what applies it. See `TreePanel.set_bounds`
for what Qt does with a rectangle Java measured around the decorations.

**This window registers nowhere**, which is the half of #321's refusal sentence that
outlived the payment: `ControlPanel`'s only `WindowManager` call in 1092 lines is
`setWindow(getFrame())` from `windowActivated` (`:952-954`), and `setWindow` assigns
`frontWindow`/`frontFrame` and fills no list (`WindowManager.java:435-441`). So
`WindowManager.get_non_image_titles()` never answers with a `TreePanel` — which is exactly
why `command-effects.tsv:389` is `-` on both specimens with the window open on screen, and
why `tests/test_control_panel.py` asserts the empty cell *and* the window in the same test.
"""
from PySide6.QtCore import QEvent, Qt
from PySide6.QtWidgets import (QAbstractItemView, QMenuBar, QTreeWidget,
                               QTreeWidgetItem, QVBoxLayout, QWidget)

from pyfiji.ij1 import control_panel, executer, imagej
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui.fonts import ij_font
from pyfiji.ui.generic_dialog import center_on_imagej_screen

#: `:750-752` and `:761-763` — the two items `addMenu` puts on the bar, one per panel kind.
#: They are `JMenuItem`s added straight to a `JMenuBar` with no `JMenu` between, which Swing
#: renders as a clickable top-level word and `QMenuBar.addAction` is.
HELP_ITEM = "Help"
SHOW_PARENT_ITEM = "Show Parent"

#: `:1052` — `processEvent(new ActionEvent(this, ACTION_PERFORMED, cmd))`, and `:926-934`'s
#: two arms over the same string. Both are dead on this install: `Reload Plugins` is not a
#: row the running Fiji has (`docs/wayfinder/command-inventory.tsv` has none), so
#: `treeCommands` is empty and neither spelling can be fired from a leaf.
RELOAD_FROM_PANEL = control_panel.RELOAD_PLUGINS_ACTION
RELOAD = control_panel.RELOAD_PLUGINS_LABEL


class PanelTree(QTreeWidget):
    """The `JTree` and the three listeners `addListeners` hangs on it (`:782-814`).

    A subclass rather than three `connect`s because two of ij1's three are mouse handlers
    that have to see the press and the release — the tear-off gesture is *drag a branch out
    of the tree and let go*, and Qt delivers that to the widget, not to a signal.
    """

    def __init__(self, panel):
        super().__init__(panel)
        self._panel = panel
        self.setHeaderHidden(True)                              # a JTree has no header
        self.setRootIsDecorated(True)                           # :723 setShowsRootHandles
        self.setSelectionMode(QAbstractItemView.SingleSelection)  # :721
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)  # :719 setEditable(false)
        self.setFont(ij_font(imagej.UI_FONT_SIZE))

    def mouseDoubleClickEvent(self, event):
        """`mouseClicked`'s `if (e.getClickCount()!=2) return; ... toAction()` (`:783-789`).

        `getRowForLocation(x,y)!=-1` (`:787`) is *there is a row under the pointer*, which is
        `itemAt` here. Qt's own double-click expansion of a branch is `JTree`'s
        `toggleClickCount` of 2, so `super()` is the other half of ij1's rule rather than a
        Qt extra.
        """
        self._panel.is_dragging = False                         # :784
        if self.itemAt(event.position().toPoint()) is None:     # :787-788
            return
        super().mouseDoubleClickEvent(event)
        self._panel.to_action()                                 # :788

    def mouseMoveEvent(self, event):
        """`mouseDragged` (`:802-811`) — a branch under the pointer arms the tear-off.

        `getLastSelectedPathComponent().isLeaf()` (`:807`) reads the *selection* where the
        row test two lines above reads the pointer, so a drag that starts over a row nothing
        has selected throws `NullPointerException` in ij1. Here it is a `None` test, which is
        a divergence on an arm that cannot be reached through a click: pressing on a row
        selects it before the drag begins.
        """
        super().mouseMoveEvent(event)
        if self.itemAt(event.position().toPoint()) is None:     # :804-805
            return
        node = self._panel.selected_node()
        if node is None or node.is_leaf:                        # :807
            return
        self._panel.setCursor(Qt.SizeAllCursor)                 # :808, MOVE_CURSOR
        self._panel.is_dragging = True                          # :809

    def mouseReleaseEvent(self, event):
        """`mouseReleased` (`:791-798`) — the drop, in **screen** coordinates.

        `SwingUtilities.convertPointToScreen(pnt, pTree)` (`:794`) is `mapToGlobal` here, and
        the point is where the child panel opens.
        """
        super().mouseReleaseEvent(event)
        if self._panel.is_dragging:                             # :792
            point = self.mapToGlobal(event.position().toPoint())  # :793-794
            self._panel.tear_off(None, (point.x(), point.y()))  # :795
        self._panel.is_dragging = False                         # :797


class TreePanel(QWidget):
    """TreePanel, ControlPanel.java:643-1090 — a window, a tree and a one-item menu bar.

    `QWidget` with the `Qt.Window` flag rather than `ui/plug_in_frame.PlugInFrame`, for
    `ui/text_window.TextWindow`'s reason: the Java class is not a `PlugInFrame`. It is not a
    `QMainWindow` either, though it is the first window in this port with a menu bar —
    `QVBoxLayout.setMenuBar` puts one on a plain widget, which is what `setJMenuBar` does to
    a `JFrame`'s root pane.

    **`show()` is not in the constructor and `setVisible()` is.** ij1's `buildTreePanel`
    ends in its own `setVisible()` (`:738`), which is a `TreePanel` method rather than the
    frame's: it restores the expanded nodes, moves the window, shows the frame and sets the
    showing property. Everything but the `pFrame.setVisible(true)` happens here, and that one
    statement is `ui/main_window._build_plug_in_frame`'s, for the reason
    `tests/conftest.py` gives — the suite builds windows and paints on nobody's desktop.
    """

    def __init__(self, root, pcp, is_main_panel, location=None, parent=None):
        """`TreePanel(root, pcp, isMainPanel, location)`, ControlPanel.java:699-708.

        The three-argument constructor (`:695-697`) is ij1's own bug and is not reproduced;
        `ij1/control_panel.ControlPanel.new_panel` has the account.
        """
        super().__init__(parent, Qt.Window)
        self.root = root                                        # :700
        self.pcp = pcp                                          # :701
        self.is_main_panel = is_main_panel                      # :702
        #: `:652`, `:703` — the `Point` a tear-off was dropped at, or `None`. Written again
        #: by `set_bounds` (`:845`), which is how a restored panel remembers where it was.
        self.default_location = location                        # :703
        #: `:704-705` — both computed once, in ij1 too: the root's path and its user object.
        self._root_path = root.tree_path()
        self.title = root.name
        self.is_dragging = False                                # :650
        #: `MainWindow._front` reads these off whatever `Marshal.front` carries. See
        #: `ui/text_window.TextWindow.__init__`.
        self.pending_front = False
        self.pending_state = None
        self.build_tree_panel()                                 # :706
        pcp.register_panel(self)                                # :707

    # -- GUI factories, ControlPanel.java:710-767 --------------------------

    def build_tree_panel(self):
        """buildTreePanel, ControlPanel.java:714-743 — the whole window, in ij1's order.

        `setRootVisible(false)` (`:722`) is why the top level on screen is the menu bar's
        menus and not the word *Control Panel*: the root node is the one in the title.
        `QTreeWidget` has no such switch and does not need one — its invisible root is
        permanent — so adding the root's **children** as top-level items is the same tree.

        `pack()` (`:729`) is `adjustSize()`. Then exactly one of two things decides where the
        window goes, and ij1's order is the one worth keeping: an explicit
        `defaultLocation` (a tear-off's drop point) wins, otherwise the preference is read
        (`:734`), and **after** either of those, a window still at `x==0` is centred
        (`:736-737`). So the centring is a fallback on the *result* and not an arm of the
        choice, and a preference that put the panel against the left edge of the screen would
        be overridden by it — ij1's, and reachable with `.Control_Panel.@Main` starting `0`.

        **`:737` is `GUI.center(win)` and this calls `GUI.centerOnImageJScreen(win)`**, which
        are two different methods in ij1: `center(win)` is `center(win, win)` and picks the
        screen containing *the window*, where `centerOnImageJScreen` picks the one containing
        `IJ.getInstance()` (`GUI.java:23-42`). The arithmetic is identical and only the
        `getMaxWindowBounds` argument differs, so the two agree on any single-screen desktop
        and on a multi-screen one whenever the panel is on the main window's monitor — which
        is where an unpositioned Qt window starts. Named rather than papered over: the port
        has one Qt wrapper for this pair (`ui/generic_dialog.center_on_imagej_screen`, built
        at #620 so the `create()` trap would not be re-learned), and giving it a second
        screen rule for one caller would be a worse trade than stating the one case where it
        could differ.

        `:739-742` is the last statement and is a **named absence**: `IJ.getInstance()` is
        `null` in this port, so the ij1 frame cannot be added as this window's window
        listener and cannot be added to the frame and the tree as a key listener. What it
        costs is the keyboard: in Fiji, typing a shortcut with the panel focused runs the
        command, because every key listener on every ij1 window is the same `ImageJ` object.
        The window itself, its tree and its mouse are unaffected.
        """
        self.setWindowTitle(self.title)                         # :715
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.tree = PanelTree(self)                             # :717-723
        self._items = {}
        for child in self.root.children:                        # :722, setRootVisible(false)
            self.tree.addTopLevelItem(self._item(child))
        self.add_menu(layout)                                   # :726
        layout.addWidget(self.tree)                             # :725, :727
        self.add_listeners()                                    # :728
        self.adjustSize()                                       # :729 pack()
        if self.default_location is not None:                   # :730
            self.move(*self.default_location)                   # :732
        else:
            self.pcp.restore_geometry(self)                     # :734
        if self.x() == 0:                                       # :736
            center_on_imagej_screen(self)                       # :737, GUI.center
        self.set_visible()                                      # :738
        # :739-742 — `ij.addWindowListener(this)`, `pFrame.addKeyListener(ij)` and
        # `pTree.addKeyListener(ij)`: a named absence, `IJ.getInstance()` being null here.

    def _item(self, node):
        """One `QTreeWidgetItem` per `Node`, carrying the node itself.

        The item is the view's and the node is ij1's; `selected_node` reads the node back
        out, so every rule stays on the `ij1/` side of the seam.

        `_items` is keyed on `id(node)` because a `Node` is not hashable by value and two
        siblings can share a name — `Plugins > Macros > Run...` and `File > Import > Raw...`
        both reach a node called `Run...` in other trees. The ids are stable for the panel's
        life: `self.root` holds the whole tree, so nothing in it can be collected and have
        its address reused while the window is open.
        """
        item = QTreeWidgetItem([node.name])
        item.setData(0, Qt.UserRole, node)
        self._items[id(node)] = item
        for child in node.children:
            item.addChild(self._item(child))
        return item

    def add_listeners(self):
        """addListeners, ControlPanel.java:769-815 — six registrations, four of them built.

        `addActionListener(this)` (`:770`) is the `AWTEventMulticaster` chain `to_action`
        accounts for; the window listener (`:771`) is `changeEvent`; the two mouse listeners
        (`:782-812`) are `PanelTree`; and the two tree listeners (`:813-814`) are here.

        **The `ComponentListener` (`:772-781`) is wired as of
        [#649](https://github.com/aseeber/PyFiji/issues/649)**, and it was the one arm of
        this method that could not be until then: `componentMoved` ends in
        `recordGeometry()`, which was the preference write ADR 0011 ruled out, and a Qt
        `moveEvent` wired to a method that refuses would have turned dragging the window
        into a stack trace. `component_moved` below is the adapter's body; the registration
        is Qt's `moveEvent` override rather than a `connect`, because Qt has no move signal.
        Its guard is a third reading of the same `x==0` the constructor tests: `if (r.x>0)`
        — a window at the left edge of the screen records no geometry at all.
        """
        self.tree.itemExpanded.connect(self.tree_expanded)      # :813
        self.tree.itemCollapsed.connect(self.tree_collapsed)    # :814

    def moveEvent(self, event):
        """Qt's door into the `ComponentAdapter` at `:772-781`. See `component_moved`."""
        super().moveEvent(event)
        self.component_moved()

    def component_moved(self):
        """componentMoved, ControlPanel.java:773-780 — the adapter's whole body.

            Rectangle r = e.getComponent().getBounds();
            if (r.x>0) {
                defaultLocation = new Point(r.x, r.y);
                recordGeometry();
            }

        **`r.x>0` and not `>=0`**, so a window dragged flush to the left edge of the
        primary screen records nothing and keeps whatever the file last said. ij1's, and
        the same off-by-one the constructor leans on at `:737` (`if (pFrame.getLocation().x==0)
        GUI.center(pFrame)`): a zero x means *nobody has placed this window* in both
        readings.

        `recordGeometry()` is `TreePanel`'s one-argument forwarder (`:848-850`), which is
        `pcp.recordGeometry(this)` — so the key and the value are computed in
        `ij1/control_panel.py` and this end only says *when*.
        """
        x, y, _w, _h = self.bounds()                            # :774
        if x > 0:                                               # :776
            self.default_location = (x, y)                      # :777
            self.pcp.record_geometry(self)                      # :778

    def add_menu(self, layout):
        """addMenu, ControlPanel.java:745-767 — one item, and which one says what the panel is.

        `Insets(0,0,0,10)` (`:747-748`) is a margin on the bar; `QMenuBar` has no AWT-insets
        equivalent and the 10 px on the right is unreproduced rather than approximated.

        The `Show Parent` item carries `upIcon` (`:761`), a 16×16 image built from a 196-byte
        `int[]` through a 15-colour `IndexColorModel` (`:665-693`) — a named absence, and the
        only picture in this class.
        """
        bar = QMenuBar(self)
        bar.setFont(ij_font(imagej.UI_FONT_SIZE))
        if self.is_main_panel:                                  # :749
            action = bar.addAction(HELP_ITEM)                   # :750-753
            action.triggered.connect(lambda: self.action_performed(HELP_ITEM))
        else:
            action = bar.addAction(SHOW_PARENT_ITEM)            # :761-764
            action.triggered.connect(
                lambda: self.action_performed(SHOW_PARENT_ITEM))
        layout.setMenuBar(bar)                                  # :766
        self.menu_bar = bar

    # -- Accessors, ControlPanel.java:817-833 ------------------------------

    def get_title(self):
        """`:821`'s `getTitle()`, and the second member of the registered-window protocol.

        A field read rather than `windowTitle()`, for `ui/text_window.TextWindow`'s reason:
        it has to answer after the widget is gone.
        """
        return self.title

    def root_path(self):
        """`:823`'s `getRootPath().toString()` — every preference key is this, keyed."""
        return self._root_path

    def selected_node(self):
        """`pTree.getLastSelectedPathComponent()` (`:807`, `:1018`, `:1045`), or `None`.

        *Last selected* and *the* selected are the same thing under
        `SINGLE_TREE_SELECTION` (`:721`), which is what makes this one item.
        """
        items = self.tree.selectedItems()
        if not items:
            return None
        return items[-1].data(0, Qt.UserRole)

    # -- Geometry, ControlPanel.java:839-852 -------------------------------

    def bounds(self):
        """`panel.getFrame().getBounds()`, read for `recordGeometry` (`:492-494`).

        **Java measures the frame and Qt measures the client area**, and the two differ by
        the window decorations. `frameGeometry()` is the one that includes them, and before
        the platform window exists it *is* `geometry()` — which is what the suite sees,
        because nothing in it is ever shown. So a test grades the rectangle this port set and
        a running application would report the decorations too, exactly as ij1 does. The
        same seam is `ui/generic_dialog.center_on_imagej_screen`'s `create()` trap.
        """
        rect = self.frameGeometry()
        return rect.x(), rect.y(), rect.width(), rect.height()

    def set_bounds(self, x, y, w, h):
        """setBounds, ControlPanel.java:843-846 — `restore_geometry`'s one writer.

        `pFrame.setBounds(new Rectangle(x,y,w,h))` sizes the **frame**; `resize` sizes the
        client area, so a shown window built from this preference is this port's decorations
        wider and taller than Fiji's. Declared rather than corrected: the correction needs
        the frame margins, which Qt cannot report until the window exists, and this is called
        from a constructor that has not shown it.

        `defaultLocation = new Point(x,y)` (`:845`) is the statement that makes a restored
        panel re-use its origin when `setVisible` moves it again.

        **`MIN_FRAME_WIDTH` is applied here, and it is the second place in this port that
        number appears.** Win32 will not give a decorated top-level window a tracking width
        below 136, which is the clamp `image_window.MIN_FRAME_WIDTH` records from #43's two
        specimens computing 122 and 90 and both coming back 136. This window is a `JFrame`
        in ij1 and a decorated Qt window here, so it meets the same floor — and three
        independent records agree on the number: that measurement,
        `docs/wayfinder/ij-prefs-fixture.txt:7`'s `136 402`, and `Open as Panel`'s own cell,
        where `SimpleCommands.java:189` asks for **92** and Fiji writes back **136**.
        Applied at the port's seam rather than in `ij1/control_panel.py` because it is the
        platform's and not ij1's: `setBounds` in ij1 passes 92 straight to the peer and the
        peer declines it. `ImageWindow` is frameless and so does *not* get this floor —
        `ui/image_window.set_size` is where that divergence is stated.

        **`component_moved` is called explicitly, and that is measured rather than
        assumed**: Qt delivers no `moveEvent` to a widget that has never been shown, so the
        `moveEvent` override below cannot be the only door or the whole restore would record
        nothing in a suite that shows no window. AWT fires `COMPONENT_MOVED` from
        `setBounds` whether or not the frame is showing, so the explicit call *is* ij1's
        behaviour; on a shown window both doors fire and `recordGeometry` is idempotent —
        it reads the frame and writes one key.
        """
        from pyfiji.ij1.image_window import MIN_FRAME_WIDTH

        self.move(x, y)
        self.resize(max(w, MIN_FRAME_WIDTH), h)
        self.default_location = (x, y)                          # :845
        self.component_moved()                                  # AWT's COMPONENT_MOVED

    # -- Events, ControlPanel.java:894-996 ---------------------------------

    def action_performed(self, cmd):
        """actionPerformed, ControlPanel.java:910-937 — four arms over one string.

        The `Reload Plugins` pair is dead on this install (see `RELOAD` above) and is
        transcribed because the *dispatch* is what the menu bar and the tree share: a leaf's
        command and a menu item's command arrive here the same way, which is why `Help` can
        be a string rather than a callback.

        `IJ.doCommand(cmd)` (`:934`) is `executer.do_command` — the threaded entry point, so a
        leaf click behaves exactly as the menu row it names does
        ([ADR 0009](../../../docs/adr/0009-command-threading.md)). The thread is returned for
        the reason `command_finder.run_command` returns one: nothing in the application waits
        on it and a test must be able to.
        """
        if cmd is None:                                         # :912
            return None
        if cmd == HELP_ITEM:                                    # :913-916
            self.pcp.show_help()
            return None
        if cmd == SHOW_PARENT_ITEM:                             # :917-925
            parent = self.root.parent
            if parent is not None:                              # :919
                panel = self.pcp.get_panel_for_node(parent)     # :920
                if panel is None:                               # :921
                    panel = self.pcp.new_panel(parent)
                if panel is not None:                           # :922
                    panel.set_visible()
            return None
        if cmd == RELOAD_FROM_PANEL:                            # :926-929
            self.pcp.close_all(False)
            return executer.do_command(RELOAD)
        if cmd == RELOAD:                                       # :931-932
            self.pcp.close_all(False)
            return None
        return executer.do_command(cmd)                         # :934

    def window_activated(self):
        """windowActivated, ControlPanel.java:952-954 — the one `WindowManager` call there is.

        `setWindow` fills no list, so this window becomes the front one without ever being in
        `getNonImageTitles()`. That is the whole account of this row's empty cell.
        """
        WindowManager.set_window(self)                          # :953

    def changeEvent(self, event):
        """Qt's `WindowActivate`, which is AWT's `windowActivated` (`ui/text_window`'s pair).

        `windowClosing` (`:945-950`) is the other half of ij1's `WindowListener` and is
        `window_closing` below as of [#649](https://github.com/aseeber/PyFiji/issues/649).
        Both of its statements run now: `if (isMainPanel) pcp.saveProperties()` was the
        preference write ADR 0011 ruled out and
        [ADR 0022](../../../docs/adr/0022-what-pyfiji-writes.md) gave a file to.
        """
        if event.type() == QEvent.ActivationChange and self.isActiveWindow():
            self.window_activated()                             # :952-954
        super().changeEvent(event)

    def tree_expanded(self, item):
        """treeExpanded, ControlPanel.java:973-989 — and it closes the panel it duplicates.

        The path arithmetic is ij1's two substrings: the expanded path as a key, with the
        panel's own title and the dot after it cut off, appended to the panel's root key. For
        the main panel that is `"Control_Panel" + "." + "Plugins.Utilities"`, which is the key
        a torn-off `Plugins > Utilities` panel would be registered under — so expanding a
        branch that is already open as its own window **closes the window** (`:983-987`) and
        then records the branch as expanded.
        """
        node = item.data(0, Qt.UserRole)
        ev_path_string = control_panel.p_str_to_key(node.tree_path())    # :976-977
        ev_path_string = ev_path_string[len(self.get_title()) + 1:]      # :978
        root_path = control_panel.p_str_to_key(self.root_path())         # :979-980
        path = root_path + "." + ev_path_string                          # :982
        if self.pcp.has_panel_showing_property(path):                    # :983
            panel = self.pcp.panels.get(path)                            # :984-985
            if panel is not None:                                        # :986
                panel.close()
        self.pcp.set_expanded_state_property(path)                       # :988

    def tree_collapsed(self, item):
        """treeCollapsed, ControlPanel.java:963-971 — the same arithmetic on the raw string.

        Not quite the same: this one slices the `TreePath` *string* and re-assembles it with
        brackets and a comma (`:969`) where `treeExpanded` slices the **key** and assembles it
        with a dot. Both are handed to `pStr2Key`, which is idempotent on the key form, so the
        two paths agree — ij1 has written one operation twice and it is transcribed twice.
        """
        node = item.data(0, Qt.UserRole)
        ev_path_string = node.tree_path()                                # :964
        ev_path_string = ev_path_string[ev_path_string.index("[") + 1:
                                        ev_path_string.rindex("]")]      # :965
        ev_path_string = ev_path_string[len(self.get_title()) + 2:]      # :966
        root_path = self.root_path()                                     # :967
        root_path = root_path[root_path.index("[") + 1:
                              root_path.rindex("]")]                     # :968
        path = "[" + root_path + ", " + ev_path_string + "]"             # :969
        self.pcp.unset_expanded_state_property(path)                     # :970

    # -- Actions, ControlPanel.java:998-1086 -------------------------------

    def to_action(self):
        """toAction, ControlPanel.java:1044-1053 — what a double-click on a leaf fires.

        The rule is `ij1/control_panel.ControlPanel.command_for`; this is `processEvent`
        (`:1052`), which in ij1 goes through an `AWTEventMulticaster` the panel adds *itself*
        to (`:770`, `:902-904`). One listener, added once, in a chain that never has a second
        member — so the multicaster is the call it would make.
        """
        node = self.selected_node()                                      # :1045
        if node is None:
            return None
        cmd = self.pcp.command_for(node)                                 # :1047-1051
        if cmd is None:
            return None
        return self.action_performed(cmd)                                # :1052

    def tear_off(self, node=None, point=None):
        """tearOff, ControlPanel.java:1014-1041 — a branch dragged out into its own panel.

        Three overloads in ij1 (`:1006-1012`) and one here with two defaults, because the two
        short ones are `tearOff(null)` and `tearOff(node, null)` exactly.

        `node.isLeaf()` returns (`:1019`), so a leaf cannot be torn off and an **empty**
        submenu cannot either — the same count that makes `command_for` fire on one. The
        local path (`:1022-1026`) is the dragged node's path with the panel's own root
        trimmed off its front, which is what `pTree.collapsePath` needs and what makes the
        branch fold up as its window opens.
        """
        self.is_dragging = False                                         # :1015
        self.unsetCursor()                                               # :1016
        if node is None:                                                 # :1017
            node = self.selected_node()                                  # :1018
        if node is None or node.is_leaf:                                 # :1019
            return None
        panel = self.pcp.get_panel_for_node(node)                        # :1028
        if panel is None:                                                # :1029
            if point is not None:                                        # :1030
                panel = self.pcp.new_panel(node, point)                  # :1031
            else:
                panel = self.pcp.new_panel(node)                         # :1033
        else:
            if point is not None:                                        # :1036
                panel.set_location(point)                                # :1037
            panel.set_visible()                                          # :1038
        self.collapse(node)                                              # :1034, :1039
        return panel

    def collapse(self, node):
        """`pTree.collapsePath(localPath)` — the view half of `tear_off` and `tree_expanded`.

        ij1 builds a `TreePath` relative to this panel's root; here the item is already the
        one the node maps to, so the path arithmetic is the lookup.
        """
        item = self._items.get(id(node))
        if item is not None:
            item.setExpanded(False)

    def set_visible(self):
        """setVisible, ControlPanel.java:1055-1077 — and it is not `Frame.setVisible`.

        `restoreExpandedNodes` (`:1057`) is a named absence: it reads `expandedNodes`, which
        is only ever filled from `.Control_Panel.…=expand` keys, and this install's file has
        none — `docs/wayfinder/ij-prefs-fixture.txt` carries one `Control_Panel` key and it is
        a geometry. So the statement walks the tree to do nothing on every install the port
        has measured, and what it would do is expand or collapse branches the file names.

        `pFrame.setVisible(true)` (`:1059`) is `ui/main_window._build_plug_in_frame`'s, see
        the class docstring. The collapse of the parent panel's path (`:1061-1074`) is here:
        opening a child panel folds the branch it came from in whichever panel holds it.
        """
        if not self.isVisible():                                         # :1056
            if self.default_location is not None:                        # :1058
                self.move(*self.default_location)
            parent = self.root.parent                                    # :1061
            if parent is not None:                                       # :1062
                pnl = self.pcp.get_panel_for_node(parent)                # :1063
                if pnl is not None and pnl.isVisible():                  # :1064
                    pnl.collapse(self.root)                              # :1072
        self.pcp.set_panel_showing_property(self.root_path())            # :1076

    def set_location(self, point):
        """setLocation, ControlPanel.java:1079-1081 — it moves **nothing**.

        It writes `defaultLocation` and leaves the window where it is; `setVisible` is what
        moves it, one statement later on every path that calls this. Transcribed as the field
        write it is, which is why `tear_off`'s `else` arm reads `set_location` then
        `set_visible` rather than a move.
        """
        if point is not None:                                            # :1080
            self.default_location = point

    def close(self):
        """close, ControlPanel.java:1083-1086 — a synthetic `WINDOW_CLOSING`, then the property.

        ij1 dispatches the event rather than calling `dispose`, so the `windowClosing`
        handler runs and the frame is left showing; `DISPOSE_ON_CLOSE` (`:716`) is what
        finishes the job when the *user* closes it. The dispatch is `window_closing()`
        here — a direct call, because PyFiji has no AWT event queue to post to and the one
        listener is this object.

        **`hide()` and not `QWidget.close()`**, which is `ui/text_window.TextWindow.close`'s
        ruling and happens to be ij1's here as well: `JFrame.processWindowEvent` applies
        `DISPOSE_ON_CLOSE` to the synthetic event, so the frame really does go, and ij1
        unsets the showing property **twice** on this path — once in the listener (`:949`)
        and once here (`:1085`). Both are kept; the second is a no-op by `:470`'s own guard.
        """
        self.window_closing()                                            # :1084, :945-950
        self.hide()                                                      # :1084, DISPOSE
        self.pcp.unset_panel_showing_property(self.root_path())          # :1085

    def window_closing(self):
        """windowClosing, ControlPanel.java:945-950 — two statements, both built.

            if (isMainPanel)
                pcp.saveProperties();
            pcp.unsetPanelShowingProperty(getRootPath().toString());

        **Only the main panel saves**, which is ij1's and is why closing a torn-off child
        first and the main panel second writes the child's last geometry: `saveProperties`
        walks `visiblePanels`, and `unsetPanelShowingProperty` at `:949` has already taken
        the child out of that list by the time the main panel's close runs. Reproduced
        rather than tidied; ij1's own javadoc at `:940-943` describes a third behaviour
        (closing every other panel when the main one goes) that the body does not have.
        """
        if self.is_main_panel:                                           # :947
            self.pcp.save_properties()                                   # :948
        self.pcp.unset_panel_showing_property(self.root_path())          # :949

    def closeEvent(self, event):
        """The user's close. `DISPOSE_ON_CLOSE` (`:716`) plus `windowClosing` (`:945-950`)."""
        self.window_closing()                                            # :945-950
        super().closeEvent(event)

    def to_front(self):
        """The third member of the registered-window protocol, for `ui/text_window`'s reason.

        This window is in no registry, so nothing in `ij1/` can ask for it by title and this
        is unreachable from a row today. It is here because `ui/main_window._front` reads
        `pending_front` off whatever it is handed, and a window that declares the field and
        not the method would fail the day something did hand it over.
        """
        self.pending_front = True
