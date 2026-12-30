"""SCAFFOLDING — the Qt half of `GenericDialog`: the widgets, and the hop that makes it modal.

`ij1/generic_dialog.py` computed every coordinate. This module puts a widget at each
one and supplies the one thing the transcription asked for — a text measurer — so the
seam between them is a function of one argument. Nothing here decides geometry.


THE MODALITY, WHICH IS THE PART ADR 0009 LEFT OPEN
==================================================

ADR 0009 closed with this as its sharpest unanswered question: *"`GenericDialog`'s
modality from a worker thread, which is milestone 2's and is where the AWT-to-Qt
difference will be sharpest."* ij1 gets it free. `Dialog.setVisible(true)` on a modal
AWT dialog starts a **nested event pump** on the calling thread and returns when the
dialog is disposed, so `ZProjector.run2` can read `gd.getNextNumber()` on the line
after `gd.showDialog()` and it just works — on whichever thread the command is
running. Qt does not work that way: a widget may only be touched from the GUI thread.

**One mechanism covers both of ADR 0009's entry points, and it is the Marshal's
`AutoConnection` that makes it one and not two.** `show_dialog` emits and then waits
on a `threading.Event`:

  * From a **worker** (`executer.do_command`, every menu click) the emit is
    cross-thread, so Qt queues it and returns at once; the worker blocks on the
    Event while the GUI thread builds the dialog and runs `exec()`. The GUI stays
    live, and `exec()` is application-modal, so the user cannot start a second
    command meanwhile — which is what AWT's modal dialog also prevents.
  * From the **GUI thread** (`executer.run`, what `IJ.run` and the test suite use)
    the emit is same-thread, so Qt delivers it **directly**: `exec()` opens its
    nested loop *inside* the emit, and by the time `wait()` is reached the Event is
    already set. That is AWT's nested pump exactly, and it is why there is no second
    code path and no deadlock.

That is measured rather than reasoned: the probe emitted from both threads and
recorded the ordering — `exec()` returned *before* the emit did on the GUI thread, and
after it on the worker. Forcing `QueuedConnection` would break the synchronous case,
which is the same reason `command_thread.py` gives for leaving every other seam on
`AutoConnection`.


WHAT MATCHES AND WHAT DOES NOT
==============================

**The boxes match exactly** — every component's x, y, width and height is Fiji's own,
asserted against `docs/wayfinder/stackwin-widgets.tsv`. What is *not* matched, and
cannot be from the evidence available: where the glyphs sit inside those boxes, and
the borders. These are AWT components with **native Win32 peers**, so
`zprojection-dialog-fiji-262x187.png` is a review asset for eyes rather than a diff
target — a `QLineEdit`'s frame is Qt's, an AWT `TextField`'s is Windows' 3D sunken
edge, and no reference here can settle the difference. Said plainly because
`CONTEXT.md`'s twentieth caution is about claims that outrun their evidence, and
"the dialog matches Fiji" would be one.

**The background is deliberately not set.** The measured value is
`java.awt.SystemColor[i=17]` — `SystemColor.control`, Windows' own — and
`GenericDialog` only *assigns* it under `Prefs.blackCanvas`, which this team does not
set (`stackwin-geometry.tsv`). So AWT is inheriting the platform colour, and a Qt
dialog inherits the same palette entry. Forcing a literal RGB here would replace a
platform value that tracks the user's theme with one that does not.

WHERE IT LANDS, AND THE 3 PX THAT ARE NOT REPRODUCIBLE
=====================================================

`GUI.centerOnImageJScreen` (`GenericDialog.java:1566`) is transcribed as of
[#42](https://github.com/aseeber/PyFiji/issues/42) — `ij1/gui.py` holds the rule, and
the y divisor is **4**, not 2. This module supplies the two things the rule needs from
the platform and nothing else:

  * **which screen** — `component.getGraphicsConfiguration()`, or the default screen
    device when the target is null (`GUI.java:84`). Here: the main window's screen, or
    the primary screen when no main window is installed. `_imagej_screen` is that
    branch.
  * **the rectangle** — `getMaxWindowBounds` is `GraphicsConfiguration.getBounds()`
    shrunk by `Toolkit.getScreenInsets()`, and Qt's `availableGeometry()` is measured
    to be the same rectangle: `0,0 2560x1392` from both toolkits, taskbar included
    (`docs/wayfinder/dialogpos-env.tsv`).
  * **the frame size** — read after `create()`, which makes the native window without
    showing it, so `frameGeometry()` carries real margins before anything is visible.

**The residual, stated because it cannot be removed.** The rule divides the *frame*,
and the two toolkits' decorations differ: AWT's dialog frame on this desktop is
41/18/18/18 around the client, Qt's is 31/0/0/0. Feeding each its own frame size lands
the ZProjection client at x=1167 in both — the x term is decoration-independent while
the side margins are symmetric — and at y=339 here against Fiji's 342, because `/4`
does not divide the decoration difference away. Three pixels, in one direction, pinned
by `test_the_client_lands_three_pixels_high_and_this_is_why`. The alternative was to
compute with AWT's frame size and correct by both toolkits' insets, which lands the
client exactly and puts a term in PyFiji that appears in no line of ij1; #42 chose the
transcription and the named residual.

Also absent: resizability's consequence — the real dialog is resizable and
`GridBagLayout` would re-centre the grid, which nothing measured shows.
"""
from __future__ import annotations

import os
import threading

import shiboken6
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFontMetrics, QGuiApplication, QPalette
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QRadioButton,
    QWidget,
)

from pyfiji.ij1 import browser_launcher, generic_dialog, gui, html_dialog, open_dialog
from pyfiji.ij1.ij import IJ
from pyfiji.ui import theme
from pyfiji.ui.command_thread import marshal
from pyfiji.ui.fonts import ij_font

#: `GenericDialog` takes the ImageJ frame's font rather than choosing one
#: (`GenericDialog.java:107-108`), and ADR 0001 pins `gui.scale` at 1.0, so the frame
#: font is the only size reachable: `Dialog 12`, which
#: `docs/wayfinder/font-faces.md:143` resolves to **Arial at 12 px**.
DIALOG_FONT_SIZE = 12


def measurer():
    """The `measure(text, font=None) -> px` callable `ij1/generic_dialog.py` lays out
    against.

    `QFontMetrics.horizontalAdvance` is the right source because Qt's advances **are**
    GDI's at this size — twelve of twelve sample strings exact, measured — and GDI's
    are what the AWT peers size themselves from. That equality is not general: at
    10 px Java2D and GDI disagree by a pixel on three of four strings, which is why
    `ui/fonts.hinting_for` exists. It is *Java2D* that diverges there and not Qt, which
    is what lets `IJ.font10` be measured the same way (`:812`, `addMessage`'s font) —
    and it is asserted, not assumed.

    The optional second argument arrived with #40 and only `addMessage` reaches it. One
    `QFontMetrics` per size, cached in the closure: `layout` runs on the command's own
    thread and Qt's metrics are reentrant per *instance*, so a per-call closure is the
    documented-safe usage where a module-level cache would not be.

    Family is left to `ij_font`'s list rather than taken from the font descriptor,
    because `ij1/fonts.py` reads the JDK's own configuration: `SansSerif` and `Dialog`
    both resolve to Arial on this platform, so the size is the only live term.
    """
    cache = {}

    def measure(text, font=None):
        size = DIALOG_FONT_SIZE if font is None else font[1]
        fm = cache.get(size)
        if fm is None:
            fm = cache[size] = QFontMetrics(ij_font(size))
        return fm.horizontalAdvance(text)

    return measure


class PathLineEdit(QLineEdit):
    """`GenericDialog.TextDropTarget` (`GenericDialog.java:1999-2016`), as a QLineEdit.

    **Every `addStringField` gets one**, which is where ij1 puts it (`:308-309`) — not
    only the directory field the Import dialog's hint points at. So `Filter:` and
    `Count:` accept a drop too, faithfully and pointlessly.

    ij1's `drop` reads `DataFlavor.stringFlavor`; a Windows Explorer drag delivers a
    `text/uri-list` to Qt, so both are accepted here and the URI form is converted to a
    local path. That is a divergence in the *plumbing* and not in the behaviour: the
    thing dropped is a path either way, and refusing the URI form would mean the hint
    is a lie for the one gesture a teammate will actually make.

    The trailing-separator rule is ij1's and it is conditional on the path **existing**
    (`:2012-2013`): a directory gains a `/`, a file does not, and neither does a
    directory that is not there. `Recorder.fixPath` (`:2011`) normalizes backslashes to
    `/` before the directory check and `setText`.
    """

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() or e.mimeData().hasText():
            e.acceptProposedAction()
        else:
            super().dragEnterEvent(e)

    def dragMoveEvent(self, e):
        # Qt needs the move accepted as well as the enter, or the drop never arrives.
        if e.mimeData().hasUrls() or e.mimeData().hasText():
            e.acceptProposedAction()
        else:
            super().dragMoveEvent(e)

    def dropEvent(self, e):
        data = e.mimeData()
        if data.hasUrls():
            path = data.urls()[0].toLocalFile()
        elif data.hasText():
            path = data.text()
        else:
            super().dropEvent(e)
            return
        from pyfiji.ij1 import recorder
        path = recorder.fix_path(path.strip())                   # :2011
        if not path.endswith("/") and os.path.isdir(path):       # :2012-2013
            path += "/"
        self.setText(path)                                       # :2014
        e.acceptProposedAction()


class Ij1Dialog(QDialog):
    """A `GenericDialog` on screen, at the geometry the transcription computed.

    **No layout manager.** Every widget is placed with `setGeometry` from a
    `generic_dialog.Cell`, because the point of forcing the measured geometry is that
    Qt's own sizing does not reach it — a `QLabel` asked to size itself would not
    produce 71×23.
    """

    def __init__(self, gd, parent=None):
        super().__init__(parent)
        self.gd = gd
        self.setWindowTitle(gd.title)
        self.setFont(ij_font(DIALOG_FONT_SIZE))
        # `super(parent, title, true)` at `:106`, and `ij.gui.NonBlockingGenericDialog:17`
        # is the one `setModal` call in ij1's whole tree. `ij1/generic_dialog.py` holds
        # the bit because the widget is built once, here, from an object whose modality a
        # constructor may already have cleared.
        self.setModal(gd.modal)                 # :106, NonBlockingGenericDialog.java:17
        self._widgets = {}                      # id(cell) -> widget
        self._themed_color_labels: list[tuple[QWidget, tuple[int, int, int]]] = []
        for cell in gd.cells:
            self._build(cell, self)
        w, h = gd.client_size
        self.setFixedSize(w, h)
        # **Not on a dialog with a text area**, which is `keyPressEvent`'s `:1781` guard
        # from the other side: Qt activates the default button on Return *inside* QDialog's
        # own handler, so swallowing the key above would not be enough while this line had
        # made OK the default. ij1 has no default-button concept at all — `:1562` only
        # focuses OK when the dialog has no input field of any kind — so this is PyFiji's
        # approximation of that focus rule and it has to carry the same exception.
        if getattr(self, "_ok", None) is not None:
            self._ok.setDefault(gd.text_area1 is None)
        theme.subscribe(self.apply_theme)

    def _build(self, cell, parent):
        w = self._widget_for(cell, parent)
        if w is None:
            return
        # `screen_h`, not `h`: the Choice's peer reports 21 and occupies 22, and this
        # is the number that covers the screen. `ij1/generic_dialog.py` keeps both.
        w.setGeometry(cell.x, cell.y, cell.w, cell.screen_h)
        # A cell's own font where it has one — `addMessage(text, IJ.font10, …)` is the
        # only source, and it is why the two hint rows are 21 px tall.
        w.setFont(ij_font(cell.font[1]) if cell.font else ij_font(DIALOG_FONT_SIZE))
        if cell.color is not None:
            # `theLabel.setForeground(color)` (`:812-813`). A palette entry rather than
            # a stylesheet, because a stylesheet on one child disables the platform
            # style for its whole subtree and these labels sit inside a dialog whose
            # look is deliberately the platform's (see the module docstring on the
            # background).
            self._themed_color_labels.append((w, cell.color))
            self._apply_label_color(w, cell.color, theme.current_theme())
        self._widgets[id(cell)] = w
        for child in cell.children:
            self._build(child, w)

    @staticmethod
    def _apply_label_color(w: QWidget, raw_color: tuple[int, int, int], spec) -> None:
        pal = w.palette()
        pal.setColor(QPalette.WindowText, QColor(*theme.map_dialog_label_color(
            raw_color, spec)))
        w.setPalette(pal)

    def apply_theme(self, spec) -> None:
        """Restyle coloured `addMessage` labels when the live theme changes."""
        if not shiboken6.isValid(self):
            return
        for w, raw_color in self._themed_color_labels:
            if shiboken6.isValid(w):
                self._apply_label_color(w, raw_color, spec)

    def _widget_for(self, cell, parent):
        if cell.kind == "Label":
            lab = QLabel(cell.text, parent)
            # `anchor=EAST` positioned the box; inside it an AWT Label is LEFT-aligned
            # by default (`java.awt.Label.LEFT`) and ij1 never calls setAlignment.
            lab.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            return lab
        if cell.kind == "TextField":
            # `PathLineEdit` on the string fields, a plain one on the numeric fields —
            # the split ij1 makes by putting the `DropTarget` in `addStringField`.
            cls = PathLineEdit if cell.drop_target else QLineEdit
            field = cls(cell.text, parent)
            field.setAccessibleName(
                getattr(cell, "label", "") or ("Path field" if cell.drop_target else "Text field")
            )
            return field
        if cell.kind == "Choice":
            box = QComboBox(parent)
            box.setAccessibleName(getattr(cell, "label", "") or "Choice")
            box.addItems(cell.items)
            box.setCurrentIndex(cell.selected)
            if cell.item_listener is not None:
                # `Choice.addItemListener` — `BatchProcessor.java:141`, the one caller.
                # `currentIndexChanged` and not `activated`: AWT's `Choice` fires an
                # `ItemEvent` for a programmatic `select()` as well as for a user's
                # pick, and `activated` is the user-only half of Qt's pair.
                box.currentIndexChanged.connect(
                    lambda index: self._caller_item_state_changed(cell, index))
            return box
        if cell.kind == "Checkbox":
            cb = QCheckBox(cell.text, parent)
            cb.setAccessibleName(cell.text)
            cb.setChecked(cell.state)
            return cb
        if cell.kind == "RadioButton":
            # `new Checkbox(item, cg, state)` (`GenericDialog.java:705`) — the *same* AWT
            # class as the line above, drawn round because it has a `CheckboxGroup`. ADR
            # 0002 splits what AWT fuses: `QRadioButton` for the picture, and the
            # exclusivity that AWT's `CheckboxGroup` enforces for itself has to be asked
            # for here. The group is the parent `QWidget` built for the `Panel` cell, and
            # Qt makes radio buttons under one parent auto-exclusive — which is the same
            # scope as the `CheckboxGroup`, because `addRadioButtonGroup` builds exactly
            # one panel per group and puts nothing else in it.
            rb = QRadioButton(cell.text, parent)
            rb.setAccessibleName(cell.text)
            rb.setChecked(cell.state)
            return rb
        if cell.kind == "TextArea":
            # `java.awt.TextArea` (`GenericDialog.java:841`, `:847`), and
            # `QPlainTextEdit` rather than `QTextEdit` because the AWT widget holds plain
            # text and nothing else: `Convolver`'s kernel and `Calibrator`'s two columns
            # are read back with `getText()` and split on whitespace, so a rich-text
            # widget would be a document model nothing in the port can observe.
            ta = QPlainTextEdit(cell.text, parent)
            ta.setAccessibleName(getattr(cell, "label", "") or "Text area")
            # `SCROLLBARS_NONE` is what every reachable `addTextAreas` caller asks for,
            # and `ij1/generic_dialog.add_text_areas` refuses the other three by name —
            # so these two lines are that constant and not a layout opinion. AWT also
            # does not wrap: a `TextArea` line longer than the box is clipped, which is
            # what `NoWrap` is here for and is visible on a wide kernel row.
            ta.setLineWrapMode(QPlainTextEdit.NoWrap)
            ta.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            ta.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            return ta
        if cell.kind == "Panel":
            return QWidget(parent)
        if cell.kind == "Button":
            return self._button_for(cell, parent)
        return None

    def _button_for(self, cell, parent):
        """The four buttons, each with the listener ij1 attaches to it.

        Dispatching on the label rather than on a role, because that is all a `Cell`
        carries and it is also how ij1's own `actionPerformed` decides
        (`:1702-1723` compares against `okay`, `cancel` and `help` by identity — the
        same three-way choice, keyed on the object instead of its text).
        """
        b = QPushButton(cell.text, parent)
        b.setAccessibleName(cell.text.strip())
        if cell.action is not None:
            b.clicked.connect(lambda: self._caller_action(cell))
            return b
        if cell.browse is not None:
            b.clicked.connect(lambda: self._browse(cell))
            return b
        if cell.text == generic_dialog.HELP_LABEL:
            b.clicked.connect(self._help_clicked)
            return b
        if cell.text == self.gd.ok_label:
            b.clicked.connect(self._ok_clicked)
            self._ok = b
            return b
        b.clicked.connect(self._cancel_clicked)
        return b

    # -- a caller's own ActionListener, GenericDialog.java:1053's argument ----
    def _caller_action(self, cell):
        """A `Button` a command put in a panel of its own — `Cell.action`, #553.

        **Three steps, and the middle one is the only one that is the caller's.** ij1's
        listener reads and writes the dialog's `TextField`s directly, because in AWT the
        widget *is* the field object; here the `Cell` is the field object and the widget
        is a copy of it, so the copy has to be folded in before the listener runs and
        pushed back out after. That is `_read_back` and `_write_back` around one call.

        It is the same read `_ok_clicked` makes one step earlier, for the same reason:
        `SetScaleDialog.actionPerformed` restores *Distance in pixels* to the selection's
        own length and leaves the other three fields at literals, so a user who typed into
        the first field and then pressed *Click to Remove Scale* must see the literal and
        not what they typed — and a user who typed into a field the listener does **not**
        write must keep it. Without the read-back the second half fails silently.

        ~~*"No exception handling. A listener that raises is a command that raises, and
        `Executer.run`'s `catch (Throwable)` is where ij1 puts that — but this is a click
        inside a modal dialog and there is no `Executer` frame under it, which is why
        `generic_dialog.new_button` refuses to build a button whose action is absent
        rather than letting one be wired to a refusal."*~~

        **Both halves were true and the conclusion did not follow**
        ([#605](https://github.com/aseeber/PyFiji/issues/605)). There is indeed no
        `Executer` frame under this click — but there is none under an AWT one either,
        and AWT does not let the exception out: `EventDispatchThread.processException`
        catches every `Throwable` a listener throws, reports it, and pumps the next
        event. The loop survives the listener. What this method was missing was that
        catch, not a rule against the listener, and without it a refusal raised here
        would have unwound into Qt's C++ event loop — which is a crash and not an
        answer, and is the real thing the old paragraph was protecting against.

        So the handler is AWT's, and the report is `report_shortfall` — the same two
        sentences `Executer._run_reporting` writes, for
        `report_shortfall`'s own stated reason: a second click path reaching a refusal
        with no `Executer` in it is exactly what that function was split out for, and
        this is the third such path after the image popup's.

        **The command is `Executer.getCommand()` and not this dialog's title**, which
        matters because `report_shortfall` branches on whether the name is a row. ij1's
        `previousCommand` (`Executer.java:44`, `:256-258`) is set to the label being run
        before the plugin is constructed, so for a button inside a plugin's dialog it is
        the row the reader clicked — and `report_shortfall`'s third arm, *"reached
        something not transcribed"*, is then the true sentence. The title would have
        taken the second arm and said *"Not built yet: Batch Process"* about a row that
        is built and about a name that is not a row at all.

        **Only `NotTranscribed`.** A listener that raises anything else is a defect in
        this port rather than a gap in it, and `ij1/screen_grabber.py`'s ruling applies:
        swallowing it would report PyFiji's own wiring error as ij1's silence.
        """
        from pyfiji.ij1.executer import get_command, report_shortfall
        from pyfiji.ij1.shortfall import NotTranscribed

        self._read_back()
        try:
            cell.action()
        except NotTranscribed as e:
            report_shortfall(get_command(), e)
        self._write_back()

    # -- a caller's own ItemListener, Choice.addItemListener ------------------
    def _caller_item_state_changed(self, cell, index):
        """A `Choice` a command attached itself to — `Cell.item_listener`, #605.

        `BatchProcessor.java:141` is the one caller, and the read-back/write-back
        sandwich is `_caller_action`'s for the same reason: `itemStateChanged`
        (`:341-345`) writes the dialog's text area, so the widget's state has to be
        folded into the cells before the listener runs and pushed back out after.

        **The selected index is written onto the cell before the call**, because ij1's
        listener reads it off the event (`:310-311`, `getSource()` then
        `getSelectedItem()`) and this one reads it off the cell. `_read_back` would do
        it too; it is done here as well so the ordering does not depend on which kinds
        that method happens to cover.
        """
        from pyfiji.ij1.executer import get_command, report_shortfall
        from pyfiji.ij1.shortfall import NotTranscribed

        self._read_back()
        cell.selected = index
        try:
            cell.item_listener()
        except NotTranscribed as e:
            report_shortfall(get_command(), e)
        self._write_back()

    def _write_back(self):
        """The other direction: what a listener changed, onto the widgets.

        `java.awt.TextField.setText` and `Label.setText`, which is what
        `SetScaleDialog.actionPerformed` and `setScale` call. **Geometry is deliberately
        not touched**: AWT's `setText` invalidates the component, and a `Dialog` that has
        been packed and is not resizable never validates again, so the label keeps the
        bounds `pack()` gave it and a longer string is clipped. That is the behaviour
        `SetScaleDialog.setup`'s nineteen spaces exist to work around, and reproducing it
        means writing the text and nothing else.
        """
        for cell in _every_cell(self.gd.cells):
            w = self._widgets.get(id(cell))
            if w is None:
                continue
            # No `text is not None` guard, and that is checked rather than assumed: every
            # `Label` and `TextField` cell in this class is built with a string —
            # `_make_label`, `add_message`, the three field makers and
            # `add_checkbox_group`'s `""` spacer — so a guard here would be a line nothing
            # can execute, which is `CONTEXT.md`'s twelfth caution. A later cell kind that
            # breaks that will crash loudly on the line below.
            if cell.kind in ("TextField", "Label"):
                w.setText(cell.text)
            elif cell.kind == "TextArea":
                # `TextArea.setText` — `Convolver.open:437` and
                # `Calibrator.open:470`/`:474` write a file's contents into the widget
                # from inside an `actionPerformed`, which is the one gesture this arm
                # exists for. `setPlainText` and not `setText`: the latter is
                # `QTextEdit`'s and `QPlainTextEdit` does not have it.
                w.setPlainText(cell.text)
            elif cell.kind == "Choice":
                w.setCurrentIndex(cell.selected)
            elif cell.kind in ("Checkbox", "RadioButton"):
                w.setChecked(cell.state)

    # -- BrowseButtonListener, GenericDialog.java:2019-2060 -------------------
    def _browse(self, cell):
        """`actionPerformed` (`:2030-2059`) — and its two arms do not merely differ in
        which chooser appears.

        The title is `ij1/generic_dialog.browse_title`, derived at click time because
        ij1 derives it at click time: the field's label with a trailing colon stripped,
        after `"Select "`. So `"Dir:"` gives `"Select Dir"`.

        **WHAT THE `mode` LITERAL ACTUALLY DECIDES.** Reading `:2038-2053` as "folders
        here, files there" loses the two things that separate them, and both are
        observable:

          * **The `dir` arm seeds the chooser from the field and puts the static back
            afterwards** (`:2039-2046`) — `setDefaultDirectory(field text)`, choose,
            `setDefaultDirectory(what it was)`. The `file` arm passes a **null** path to
            `OpenDialog` (`:2048`), so it seeds from `getDefaultDirectory()` and the
            field's contents are not consulted at all. A file field pointing at
            `D:/runs/x.json` therefore opens wherever the *application* last was, not
            beside the path on screen.
          * **The `file` arm moves three statics and the `dir` arm moves none.**
            `OpenDialog`'s constructor calls `setDefaultDirectory(dir)` on success
            (`OpenDialog.java:53-54`), `getDirectory()` writes `lastDir` on **every**
            call including a cancelled one (`:205`), and `getFileName()` writes
            `lastName` when the name is non-null (`:211-214`). So one browse for a file
            moves where `File ▸ Open...` will next point; one browse for a folder
            deliberately does not.

        Which is why this arm is built out of `ij1/open_dialog.OpenDialog` rather than
        calling `QFileDialog` directly: those writes are the transcription, they are
        already built, and a shortcut through Qt would have reproduced the window and
        none of the state.

        DECLARED DIVERGENCE, on the **directory** arm only. ij1's folder chooser is
        **Swing's `JFileChooser`** under `Java2.setSystemLookAndFeel()`, in
        `DIRECTORIES_ONLY` mode with its approve button relabelled `"Select"`
        (`DirectoryChooser.java:36-64`) — a Java widget wearing the Windows theme, not
        the shell's own folder picker. Only macOS gets a native `FileDialog` (`:19-20`).
        So that arm is Qt's dialog against Swing's, with neither being the platform's,
        and nothing measured settles the difference. **The file arm has no such gap**:
        both toolkits hand off to the shell's own `#32770`, which is #61's whole
        fidelity result and the reason `ui/open_dialog.py` is fourteen lines.

        The `dir` arm's own save/restore is still not transcribed, for the reason it
        never was: PyFiji seeds Qt's chooser from the field directly, which is what the
        dance arranges anyway, and doing it through the static would move a value ij1
        puts back.
        """
        label, mode = cell.browse
        title = generic_dialog.browse_title(label, mode)               # :2032-2037
        # `BrowseButtonListener`'s second constructor argument, and it is never absent:
        # a Browse cell exists only inside the panel `_reparent_into_browse_panel` built around a
        # `TextField`, and `_build` makes a widget for every `TextField` cell. So no
        # guard here — one would be a line that cannot fire, which is
        # `CONTEXT.md`'s twelfth caution.
        field = self._sibling_field(cell)
        if mode == "dir":                                              # :2038
            path = QFileDialog.getExistingDirectory(
                self, title, field.text())                             # :2043-2044
        else:
            od = open_dialog.OpenDialog(title, None)                   # :2048
            # Both getters **write** a static, and in ij1's order — though nothing can
            # see the order, because they write different slots and neither reads the
            # other's. A mutant swapping them survives; kept as ij1's expression order,
            # with the coincidence recorded rather than left looking like coverage.
            directory = od.get_directory()                             # :2049
            name = od.get_file_name()                                  # :2050
            # `directory + name` and not `os.path.join`: `getDirectory` already ends in
            # the separator (`OpenDialog.java:181`) and ij1 concatenates with nothing
            # between, which is the same expression `Opener.open`'s `:72` uses.
            path = (directory + name) if name is not None else None     # :2051-2052
        # ij1 tests `path != null` (`:2054`) and one cancel arrives as a null. The other
        # does not: `QFileDialog.getExistingDirectory` returns `""`, so the falsy test
        # is what covers both, and it is the same test the directory arm has always had.
        if path:                                                       # :2054
            field.setText(path)                                        # :2057

    def _sibling_field(self, cell):
        """The `TextField` the Browse button was built beside — `BrowseButtonListener`'s
        second constructor argument, found through the panel rather than stored twice."""
        for candidate in self.gd.cells:
            if candidate.kind == "Panel" and cell in candidate.children:
                for child in candidate.children:
                    if child.kind == "TextField":
                        return self._widgets.get(id(child))
        return None

    def _help_clicked(self):
        """showHelp, GenericDialog.java:1917-1929 — and it opens **your** browser.

        ij1 runs `call('ij.plugin.BrowserLauncher.open', url)` on a `MacroRunner`
        thread, and `BrowserLauncher.openURL` hands the URL to the OS shell. So neither
        ij1 nor PyFiji makes a request: the user's default browser does, if they have
        one.

        **This called `QDesktopServices.openUrl` until
        [#158](https://github.com/aseeber/PyFiji/issues/158), which was a stand-in for a
        class PyFiji did not have.** It has it now, so the call is ij1's own — the
        transcription of `BrowserLauncher.open`, whose Windows arm is
        `rundll32 url.dll,FileProtocolHandler <url>` rather than whatever Qt would have
        chosen. Two spellings of one handoff was the thing #158 existed to stop; this was
        the third caller and the only one that predated the door.

        `open` returns a message on failure and `""` on success (`BrowserLauncher.java:73-80`),
        and ij1's caller ignores it — `call(...)` discards its result. Ignored here too, and
        `ij1/outside.HANDOFFS` is where the request is visible either way.

        The `<html>` branch builds an `ij.gui.HTMLDialog` (`:1918-1923`).
        """
        url = self.gd.help_url
        if url is None or url == "":
            return                       # ij1's documented do-nothing case (`:1911`)
        if url.startswith("<html>"):
            title = f"{self.gd.title} {generic_dialog.HELP_LABEL}"   # :1919
            if not self.gd.modal:                                    # :1920
                html_dialog.HTMLDialog(title, url, False)            # :1921
            else:
                html_dialog.HTMLDialog(self.gd, title, url)          # :1923
            return
        browser_launcher.BrowserLauncher.open(url)

    # -- actionPerformed, GenericDialog.java:1702-1723 ----------------------
    def _ok_clicked(self):
        self.gd.was_oked = True
        self.gd.was_canceled = False
        self._read_back()
        self.accept()

    def _cancel_clicked(self):
        self.gd.was_canceled = True
        self.gd.was_oked = False
        self.reject()

    def _read_back(self):
        """Put what the user typed back on the cells, which is what `getNext*` reads.

        ij1 has no equivalent because its `getNextNumber` reads `tf.getText()` from
        the live `TextField`. The cells *are* PyFiji's field objects, so copying the
        widget's state onto them at dismissal is the same read one step earlier — and
        it has to happen before `accept()`, because the widgets are destroyed with
        the dialog and the command reads its values afterwards.

        **Recurses into panels since #40**, which is not a tidy-up: `addDirectoryField`
        reparents its `TextField` into a `Panel`, so the Import dialog's directory —
        the one field the whole command is about, and the one a Browse or a drop
        writes — is a *child* cell and the flat loop would have skipped it. The bug
        would have read back the remembered path however the user changed it.
        """
        for cell in _every_cell(self.gd.cells):
            w = self._widgets.get(id(cell))
            if w is None:
                continue
            if cell.kind == "TextField":
                cell.text = w.text()
            elif cell.kind == "TextArea":
                # `TextArea.getText()`, which `getNextText` and both `save()`s call.
                # `toPlainText` normalises Qt's paragraph separators to `\n`, which is
                # what the two kernel decoders and `Calibrator.getData` split on.
                cell.text = w.toPlainText()
            elif cell.kind == "Choice":
                cell.selected = w.currentIndex()
            elif cell.kind in ("Checkbox", "RadioButton"):
                # One read for both, and for a radio group it is the read that keeps
                # `GenericDialog._selected_radio`'s invariant true: Qt has already
                # unchecked the siblings, so copying every button's state back copies
                # the exclusivity with it.
                cell.state = w.isChecked()

    def keyPressEvent(self, e):
        """keyPressed, GenericDialog.java:1758-1794 — the three keys ij1 binds.

        Qt already maps Escape to `reject()` and gives the default button Return, so
        what is added here is (a) ij1's `IJ.resetEscape()` on Escape (`:1787`), which
        matters because a command polling the escape flag afterwards must not see one
        left over from dismissing a dialog, (b) the `wasCanceled`/`wasOKed` bookkeeping,
        and (c) **Ctrl+W**, which Qt does not bind (`:1790-1793`).
        """
        if e.key() == Qt.Key_Escape:                                # :1786
            self._cancel_clicked()
            IJ.reset_escape()                                       # :1789
            return
        if e.key() == Qt.Key_W and e.modifiers() & Qt.ControlModifier:
            self._cancel_clicked()                                  # :1790-1793
            return
        # `:1781`'s condition is `keyCode==VK_ENTER && textArea1==null && okay!=null &&
        # okay.isEnabled()`, and the middle clause is the one #562 made reachable: **a
        # dialog with a text area does not OK on Enter**, because Enter is how you start a
        # second row of the kernel. Two of the three built callers depend on it —
        # `Convolve...`'s default kernel is five lines and `Calibrate...`'s two columns are
        # one value per line — so without this guard the first newline a user typed would
        # dismiss the dialog and convolve with a one-row kernel.
        if e.key() in (Qt.Key_Return, Qt.Key_Enter):                # :1781-1785
            if self.gd.text_area1 is not None:                      # :1781
                return
            self._ok_clicked()
            return
        super().keyPressEvent(e)

    def closeEvent(self, e):
        """The window's own close button. `windowClosing` disposes without OK-ing
        (`GenericDialog.java:1900-1902`), so it is a cancel."""
        self.gd.was_canceled = True
        self.gd.was_oked = False
        super().closeEvent(e)


def _every_cell(cells):
    """Every cell at any depth. `addDirectoryField` and `addNumericField`'s units panel
    both put a real field one level down, so a flat walk misses them."""
    for cell in cells:
        yield cell
        yield from _every_cell(cell.children)


#: Set by `install`; the main window. Two jobs, and they used to be one: it is the
#: dialog's Qt parent (so the dialog stacks above it, which a parentless Qt dialog
#: does not reliably do), and it names the screen `GUI.centerOnImageJScreen` reads.
#: ij1's dialog has **no owner at all** — `GenericDialog(title)` passes null
#: (`:96,104-106`) and gets its stacking from app-modality — so the parent here is Qt
#: mechanism rather than transcription, and the position no longer comes from it.
_parent = None

#: The `Marshal` instance `_open` is currently connected to, so repeated `install`
#: calls (e.g. multiple `MainWindow` builds in tests or sessions) never register
#: duplicate slots on `marshal().dialog`.
_connected_to = None


def install(main_window=None):
    """Point `ij1/generic_dialog.show_listener` at this module.

    Called once, by the main window, alongside `Marshal.install_ij`. A test that
    wants no dialog on screen simply never calls it, and `show_dialog` then says so
    by name instead of failing inside Qt.
    """
    global _parent, _connected_to
    _parent = main_window
    generic_dialog.show_listener = _show
    # The measurer, which #37 left to callers and no *command* is one: `layout` runs
    # inside `show_dialog`, so a dialog a command built had nothing to measure with
    # until this line. A factory, so each `layout` gets its own `QFontMetrics` —
    # `layout` runs on the command's thread and Qt's metrics are reentrant per
    # instance, not shared.
    generic_dialog.measurer = measurer
    current = marshal()
    if _connected_to is not current:
        current.dialog.connect(_open)
        _connected_to = current


def _show(gd):
    """`Dialog.setVisible(true)`'s contract, over the Marshal. Blocks until dismissed.

    The `Event` is the whole mechanism; see the module docstring for why one emit
    serves both of ADR 0009's entry points. Not a timeout: a modal dialog waits for a
    person, and a wait that gave up would return a half-answered dialog to a command
    that is about to read it.
    """
    box = {"done": threading.Event()}
    marshal().dialog.emit((gd, box))
    box["done"].wait()


def run_modal(dlg):
    """`Dialog.setVisible(true)` — Qt's nested event loop, and the only line that
    puts a window on screen.

    Factored out of `_open` for one reason: **the test suite must not show
    windows** (`tests/conftest.py`). `exec()` shows one and then waits for a person,
    so a test that reached it would hang rather than fail — `CONTEXT.md` has met that
    twice now, and both times the durable fix was upstream in the tests rather than a
    timeout in the runner. With the modal run behind a name, a test substitutes it and
    exercises the *whole* hop — the emit, the `Event`, the widget build, the read-back
    — with nothing displayed.
    """
    return dlg.exec()


def run_modeless(dlg):
    """`Dialog.setVisible(true)` for a dialog whose modality was cleared — **and it
    returns with the window up.**

    `exec()` and `show()` are the two halves of what AWT spells with one call and a
    boolean: `java.awt.Dialog.setVisible(true)` starts a nested event pump and blocks when
    the dialog is modal, and returns at once when it is not
    (`ij.gui.NonBlockingGenericDialog:17` is what clears it). That difference is the whole
    of what "non-blocking" means, and it is why `NonBlockingGenericDialog.showDialog`
    has four statements after its `super.showDialog()` — in a modal dialog nothing could
    run there.

    Behind its own name for `run_modal`'s reason: `show()` puts a window on screen and
    `tests/conftest.py` must not, so the suite substitutes this and still exercises the
    emit, the registration, the monitor and the read-back.
    """
    return dlg.show()


def _imagej_screen():
    """The screen `getScreenBounds(component)` reads, GUI.java:80-88.

    ij1's branch is `component == null ? defaultScreenDevice : component
    .getGraphicsConfiguration()`, and the null arm is live here in a way it barely is
    in ij1: `install` may never have been called (the suite) or may have been called
    with no main window. So the fallback is the primary screen, which is what
    `getDefaultScreenDevice()` returns — measured as `\\Display1`, the monitor at the
    desktop origin, *not* the device at index 0 (`dialogpos-env.tsv`).
    """
    if _parent is not None and shiboken6.isValid(_parent):
        screen = _parent.screen()
        if screen is not None:
            return screen
    return QGuiApplication.primaryScreen()


def place(dlg, gd):
    """`if (centerDialog) GUI.centerOnImageJScreen(this)`, GenericDialog.java:1565-1566.

    Returns the frame origin it moved to, or `None` if it moved nothing — which is a
    real outcome three ways over, and each one is ij1's: an explicit `set_location`, a
    cleared `center_dialog`, and `GUI.center`'s own zero-width return.

    **`create()` before reading the frame.** Qt knows nothing about window decorations
    until the platform window exists, and `frameGeometry()` before that is just the
    client rectangle — so a version of this that skipped `create()` would divide the
    *client* size and be wrong by 8 px vertically while looking right. `create()` makes
    the native window without showing it, which is the same trick as `pack()`.

    **And the move happens before `exec()`, which was measured rather than assumed.**
    An unpositioned Qt dialog is moved by Qt on show — the probe watched one shift by
    (-10,-9) between `create()` and `show()` — so a move that got overridden would look
    exactly like a working transcription until someone measured the screen. It is not
    overridden: an explicitly moved dialog stays put, and moving after `show()` gives
    the same answer with a visible jump on the way.
    """
    if gd.location is not None:                         # set_location, :1689-1692
        dlg.move(*gd.location)
        return gd.location
    if not gd.center_dialog:                            # :1565
        return None
    return center_on_imagej_screen(dlg)


def center_on_imagej_screen(dlg):
    """`GUI.centerOnImageJScreen(win)`, GUI.java:38-40 — the tail of `place` on its own.

    Factored out by [#620](https://github.com/aseeber/PyFiji/issues/620), which gave this
    package a **second** caller: `ij.gui.YesNoCancelDialog:64` makes the same call with
    none of `place`'s two escapes in front of it, because that class has no `setLocation`
    and no `centerDialog` flag. In ij1 the two are literally the same statement; here they
    were about to be two copies of `create()`/`frameGeometry()`/`gui.center`, and the
    second copy is where the `create()` trap in `place`'s docstring would have been
    re-learned.

    Returns the frame origin it moved to, or `None` if it moved nothing — `gui.center`'s
    own zero-width return and the no-screen case, both of which are ij1's `:25-30`.
    """
    screen = _imagej_screen()
    if screen is None:                                  # no screen at all: nothing to do
        return None
    area = screen.availableGeometry()                   # == getMaxWindowBounds
    dlg.create()
    frame = dlg.frameGeometry()
    loc = gui.center((frame.width(), frame.height()),
                     (area.x(), area.y(), area.width(), area.height()))
    if loc is None:
        return None
    dlg.move(*loc)
    return loc


def _open(payload):
    """The GUI-thread end. Always sets the Event, however the dialog ends.

    The `finally` is load-bearing rather than hygiene: a throw while building the
    dialog would otherwise leave the command thread parked on `wait()` for the rest
    of the session, with no window on screen to explain why — indistinguishable from
    a command that is merely slow, which is the worst outcome available. Cancelling on
    the way out is what `Executer.run`'s handler would have done had the exception
    reached it.

    **Two arms since #536, and they differ in where the Event is set.** The Event is this
    hop's, not the dialog's: it says *the GUI thread is done with what `show_dialog`
    asked for*. For a modal dialog that is dismissal, because `setVisible(true)` returns
    there. For a non-modal one it is the *show*, because `setVisible(true)` returns there
    — and the dismissal is a second, later event, which `ij.gui.NonBlockingGenericDialog`
    waits for on a monitor of its own (`:46-48`). So the modeless arm sets the Event
    immediately and connects `finished` to the monitor instead.

    This arm is also the far side of ij1's `EventQueue.invokeLater` (`:26-33`): this
    function runs on the GUI thread, so calling `add_to_window_menu` here is what puts the
    `Window`-menu registration on the same queue the dismissal will arrive on, which is
    the ordering that method's docstring says the hop is for. `connect` before `show`, for
    the same reason.
    """
    gd, box = payload
    try:
        parent = _parent if _parent is not None and shiboken6.isValid(_parent) else None
        dlg = Ij1Dialog(gd, parent)
        # ij1's order: `pack()` (the constructor's `setFixedSize`), then the centring,
        # then `setVisible(true)` (`:1560-1568`). Placing after the modal run would be
        # placing after the dialog has been dismissed.
        place(dlg, gd)
        if gd.modal:
            run_modal(dlg)
            box["done"].set()
        else:
            dlg.finished.connect(lambda _code: gd.dismissed())  # :56-72's three notifies
            run_modeless(dlg)
            gd.add_to_window_menu()                             # :26-33, on this thread
            box["done"].set()
    except Exception:
        gd.was_canceled = True
        gd.was_oked = False
        box["done"].set()
        raise
