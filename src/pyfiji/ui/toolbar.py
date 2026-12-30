"""SCAFFOLDING — the toolbar widget.

A pure painting surface: it owns no appearance of its own and forwards everything
to `pyfiji.ij1`. The progress bar moved to `pyfiji.ui.status_bar`, where the rest
of the status row now lives.
"""
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QAction, QActionGroup, QGuiApplication, QPainter
from PySide6.QtWidgets import QMenu, QWidget

from pyfiji import fiji_toolset
from pyfiji.ij1 import executer, imagej, toolbar
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui import theme
from pyfiji.ui.painter import QtPainter, text_antialias_on


class Toolbar(QWidget):
    def __init__(self, app_win, toolset=None):
        super().__init__()
        self.app_win = app_win
        # The toolset a teammate sees. ADR 0005 makes Fiji's the target, so it is
        # the default rather than something a caller has to opt into.
        #
        # **It is a seed now and was a constant**
        # ([#615](https://github.com/aseeber/PyFiji/issues/615)): `toolbar.seed_slots`
        # writes it into `ij1`'s own `names[]`/`icons[]`, which `Toolbar.installStartupTools`
        # fills in a running Fiji, and everything below reads those arrays instead. The
        # change is not bookkeeping — `Image ▸ Stacks ▸ Tools ▸ Magic Montage Tools` calls
        # `resetTools` and overwrites all seven slots, and a painter reading a module
        # constant could not show that.
        self.toolset = fiji_toolset.MACRO_TOOLS if toolset is None else toolset
        toolbar.seed_slots(self.toolset)
        # `Toolbar.current` is `static` and initialised to `RECTANGLE` at class load, so ij1
        # gets this for free once per JVM. Here `current` is a property over that module
        # state and a second `MainWindow` in one process would inherit the first's
        # selection, which is the shape #614 found in `Marshal`: a singleton outliving the
        # window it belongs to. A fresh application starts on the rectangle.
        self.current = 0
        self.setFixedSize(toolbar.TOOLBAR_W, toolbar.TOOLBAR_H)
        self.setAccessibleName("ImageJ Toolbar")
        self.setMouseTracking(True)
        self.active_popup = None
        # `Toolbar.java:142` — `instance = this`, in ij1's own constructor, which is what
        # makes `Toolbar.getInstance()` answer at all. `toolbar.repaint_tool` is the one
        # caller `ij1/` has for it; see `toolbar.repaint_listener` for why the far end
        # takes a rectangle rather than this object.
        toolbar.repaint_listener = self.repaint_button

    @property
    def current(self):
        """The selected tool as a **strip index**, over ij1's `Toolbar.current`.

        ij1's field is `static` (`Toolbar.java:260-261` reads it from a static method with
        no instance) and holds an **id**; this property is the one translation, so the id
        space lives in `ij1/toolbar.py` where `MacroInstaller.install:180`'s
        `getToolId()>=CUSTOM1` guard can read it. Every caller here and in `ui/canvas.py`
        speaks indices and keeps doing so.
        """
        return toolbar.tool_index(toolbar.get_tool_id())

    @current.setter
    def current(self, index):
        # `setTool2`'s assignment alone — see `toolbar.set_current`. The guarded
        # `Toolbar.setTool` is not what a click on the strip takes: ij1's own mouse
        # handler reaches `setTool2` through `setTool(toolID(x))`, and the arms `setTool`
        # adds (the `Action Tool` return, the `Spare tool` write) are for callers that
        # name a tool rather than point at one.
        toolbar.set_current(toolbar.tool_id(index))

    @property
    def current_tool_id(self) -> int:
        """The active tool in ij1's **id** space (`Toolbar.getToolId()`).

        Unlike `current` (which returns the strip index and maps `LINE`, `POLYLINE`,
        and `FREELINE` all to slot `4`), this preserves the exact selected tool ID.
        """
        return toolbar.get_tool_id()

    def repaint_button(self, x, y, w, h):
        """`Toolbar.repaintTool`'s far end — `toolbar.repaint_listener`.

        A repaint *request* where ij1 paints on the spot, because a `QPainter` on a widget
        is only legal inside `paintEvent`. Qt clips `paintEvent` to the region it schedules,
        so `draw_toolbar` below walks all twenty-one slots and writes this one button's
        pixels — which is what `drawButton(g, tool)` does in ij1.
        """
        self.update(QRect(x, y, w, h))

    def paintEvent(self, _):
        # Toolbar.java:293-294 sets both hints. TEXT_ANTIALIASING is unconditional
        # in ij1; plain ANTIALIASING is toggled per primitive by draw_toolbar
        # through the adapter.
        #
        # The hint ij1 uses here is VALUE_TEXT_ANTIALIAS_ON — *greyscale*, and one
        # of only five sites in ij1 that ask for it rather than for the subpixel
        # LCD_HRGB that Java2.setAntialiasedText installs everywhere else. Qt has
        # no hint for that, so the buffer is how it is reached; see
        # `pyfiji.ui.painter.text_antialias_on`.
        with text_antialias_on(self) as qp:
            qp.setRenderHint(QPainter.TextAntialiasing, True)
            p = QtPainter(
                qp, color_resolver=theme.toolbar_color_resolver(theme.current_theme()))
            # draw_toolbar sets its own font where ij1 does (the 19 px ">>"); this
            # is the strip's baseline face for anything that does not.
            p.set_font(imagej.UI_FONT_SIZE)
            # Read off the slot arrays every paint rather than cached at construction: a
            # macro set installed by a menu row rewrites all seven, and `repaint_toolbar`
            # is how `MacroInstaller.install:182` asks for the strip back.
            toolbar.draw_toolbar(p, self.current,
                                 macro_tools=toolbar.macro_tool_icons())

    def _status_for(self, t):
        """ij1 has two status sources: the hard-coded strings for the built-ins
        and the tool's own name for a custom slot (Toolbar.showMessage checks
        `names[tool]!=null` first, Toolbar.java:617)."""
        name = toolbar.name_at(t)
        if name is not None:
            return toolbar.macro_tool_status(name)
        if t < len(toolbar.TOOL_STATUS):
            return toolbar.status_for_tool(toolbar.tool_id(t))
        return None

    def _show_popup(self, menu: QMenu, global_pos):
        """Show `menu` at `global_pos` when visible or offscreen; always retain `active_popup`."""
        self.active_popup = menu
        if self.isVisible() or QGuiApplication.platformName() == "offscreen":
            menu.popup(global_pos)
        return menu

    def build_submode_menu(self, slot: int) -> QMenu | None:
        """Build a sub-mode/options popup `QMenu` for built-in strip `slot`, or `None`."""
        spec = toolbar.submode_menu_spec(slot)
        if spec is None:
            return None
        items, checked = spec
        menu = QMenu(self)
        group = QActionGroup(menu) if checked is not None else None
        if group is not None:
            group.setExclusive(True)
        for label in items:
            if label == "-":
                menu.addSeparator()
                continue
            action = QAction(label, menu)
            if group is not None:
                action.setCheckable(True)
                action.setChecked(label == checked)
                group.addAction(action)
            action.triggered.connect(
                lambda _checked=False, s=slot, lbl=label: self._apply_submode(s, lbl)
            )
            menu.addAction(action)
        return menu

    def _apply_submode(self, slot: int, label: str) -> None:
        """Apply a sub-mode popup selection, repaint the strip, and update status."""
        if toolbar.apply_submode_choice(slot, label):
            self.update()
            status = self._status_for(slot)
            if status is not None and self.app_win is not None:
                self.app_win.set_status(status)

    def build_more_tools_menu(self) -> QMenu:
        """Build the `>>` (`MORE_TOOLS_INDEX`) popup menu (`Toolbar.java:1278-1365`)."""
        menu = QMenu(self)
        for kind, label in toolbar.more_tools_menu_items():
            if kind == "separator":
                menu.addSeparator()
                continue
            action = QAction(label, menu)
            action.triggered.connect(
                lambda _checked=False, lbl=label, k=kind: self._run_more_tools(lbl, k)
            )
            menu.addAction(action)
        return menu

    def _run_more_tools(self, label: str, kind: str) -> None:
        toolbar.run_more_tools_item(label, kind=kind)
        self.update()

    def build_custom_tool_menu(self, tool_id: int) -> QMenu | None:
        """Build the popup `QMenu` for a custom `... Menu Tool`, if populated."""
        pm = toolbar.tool_menus[tool_id] if 0 <= tool_id < len(toolbar.tool_menus) else None
        if pm is None or pm.item_count == 0:
            return None
        menu = QMenu(self)
        for item in pm.items:
            if item.separator:
                menu.addSeparator()
                continue
            action = QAction(item.label, menu)
            action.setEnabled(bool(item.enabled))
            action.triggered.connect(
                lambda _checked=False, tid=tool_id, cmd=item.label: self._run_custom_menu_item(tid, cmd)
            )
            menu.addAction(action)
        return menu

    def _run_custom_menu_item(self, tool_id: int, cmd: str) -> None:
        runner = toolbar.tool_runners[tool_id]
        name = toolbar.names[tool_id]
        if runner is not None and name is not None and hasattr(runner, "run_menu_tool"):
            runner.run_menu_tool(name, cmd)

    def mousePressEvent(self, e):
        t = toolbar.tool_at(e.position().x())
        if t is None:
            return
        global_pos = e.globalPosition().toPoint()
        more_idx = toolbar.MORE_TOOLS_INDEX + toolbar.n_extra_tools
        if t == more_idx:
            self._show_popup(self.build_more_tools_menu(), global_pos)
            return
        cid = toolbar.custom_tool_at(t)
        if toolbar.CUSTOM1 <= cid < toolbar.get_num_tools() - 1:
            custom_menu = self.build_custom_tool_menu(cid)
            if custom_menu is not None:
                self._show_popup(custom_menu, global_pos)
                return
        is_popup = (
            e.button() == Qt.RightButton
            or bool(e.modifiers() & Qt.AltModifier)
        )
        if t in toolbar.TOOL_ICONS or toolbar.name_at(t) is not None:
            self.current = t
            self.update()
            self.app_win.set_status(self._status_for(t))
            if is_popup:
                sub = self.build_submode_menu(t)
                if sub is not None:
                    self._show_popup(sub, global_pos)

    def mouseDoubleClickEvent(self, e):
        """Invoke tool options on double-click (`Toolbar.java:1211-1255`)."""
        t = toolbar.tool_at(e.position().x())
        if t is None:
            return
        more_idx = toolbar.MORE_TOOLS_INDEX + toolbar.n_extra_tools
        if t == more_idx:
            return
        tid = toolbar.tool_id(t)
        if tid == toolbar.MAGNIFIER:
            imp = WindowManager.current_image
            ic = imp.get_canvas() if imp is not None else None
            if ic is not None:
                ic.unzoom()
                if hasattr(imp, "repaint_window"):
                    imp.repaint_window()
            return
        if toolbar.CUSTOM1 <= tid < toolbar.get_num_tools() - 1:
            runner = toolbar.tool_runners[tid]
            if runner is not None and hasattr(runner, "show_options_dialog"):
                runner.show_options_dialog()
            return
        cmd = toolbar.double_click_command(tid)
        if cmd is not None:
            executer.do_command(cmd)
            if tid == toolbar.DROPPER and toolbar._previous_tool != toolbar.DROPPER:
                toolbar.set_current(toolbar._previous_tool)
                self.update()

    def mouseMoveEvent(self, e):
        t = toolbar.tool_at(e.position().x())
        if t is None:
            return
        s = self._status_for(t)
        if s is not None:
            self.app_win.set_status(s)
