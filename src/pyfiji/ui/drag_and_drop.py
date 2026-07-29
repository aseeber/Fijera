"""SCAFFOLDING — Qt's end of `ij.plugin.DragAndDrop`.

`ij1/drag_and_drop.py` holds every rule; this holds the four events and the one
decision Qt forces. The split is ADR 0009's boundary and it is the same shape
`ui/generic_dialog.py` and `ui/status_bar.py` already have.

AN EVENT FILTER, BECAUSE THAT IS WHAT `new DropTarget(comp, this)` IS
====================================================================
ij1 bolts one listener onto three components it did not write
(`DragAndDrop.java:31-33`) — the frame, `Toolbar.getInstance()` and the status
`Panel`. A Qt event filter is the same mechanism: an observer installed from outside,
leaving the widget exactly what it was. Subclassing the three would put drag handling
into three widgets whose job is painting, and `ui/status_bar.py` already made this
call for `addMouseListener` in the same words.

**One filter object for all three**, holding one `ij1` handler — because ij1 passes
`this` three times, and `openAsVirtualStack` is therefore shared across the surfaces.
Measured: the listener's identity hash was equal on all three
(`docs/wayfinder/dragdrop-install.tsv`).

Qt's deepest accepting widget under the cursor gets the event, which is AWT's rule
too, so a drag over the toolbar reaches the toolbar's filter and not the window's.

WHICH WIDTH THE RULE IS GIVEN, AND WHY IT IS FIJI'S AND NOT PYFIJI'S
====================================================================
`dragOver` compares a widget-local `loc.x` against `IJ.getInstance().getSize().width`
— the frame's **outer** width. The two windows do not agree on that number:

    Fiji     frame 625 wide, side insets 8, toolbar 609 at x=8
    PyFiji   frame 609 wide, no side insets, toolbar 609 at x=0

`fiji_menubar.FRAME_SIZE`'s own docstring is why: AWT's 8 px side insets on Windows 11
are the **invisible** resize border, PyFiji's window is fixed-size so Windows gives it
none, *and the two windows' visible edges still coincide*. So the 16 px difference is
not a fidelity gap in the window — it is a difference in what `getSize()` reports about
the same visible frame.

Which makes passing PyFiji's own `frameGeometry().width()` the wrong move, and it took a
measurement to see it. Fiji's boundary is at widget-local **585** on all three surfaces,
so the band a teammate can actually reach on the toolbar is its rightmost 24 px — a
position relative to 21 buttons that are pixel-identical in both applications. Feed the
rule 609 and PyFiji's boundary lands at 569: still "the rule", now 16 px and half a
button away from Fiji's answer.

So this module supplies the **measured** `fiji_menubar.FRAME_SIZE[0]`. A declared
divergence in how the term is *obtained* — a pinned constant where ij1 reads a live
frame — taken so the term's *value* is the one Fiji computes with. It is the same call
`fiji_menubar` makes for `COLOR_HIGHLIGHT`: pin the measurement rather than read a
runtime source, so the answer is machine-independent. What would make reading PyFiji's
own width correct is PyFiji growing AWT's invisible border, and nothing plans to.
"""
from PySide6.QtCore import QEvent, QObject

from pyfiji import fiji_menubar
from pyfiji.ij1 import drag_and_drop as dnd


def frame_width():
    """The width ij1's rule is given — Fiji's outer 625, measured.

    Behind a name rather than inlined, because it is the one value in this module a
    reader will want to argue with, and because a test asserts *this* rather than
    asserting it indirectly through a boundary.
    """
    return fiji_menubar.FRAME_SIZE[0]


class DropFilter(QObject):
    """The one filter, over the one `ij1.DragAndDrop`.

    Not a transcription: `DragAndDrop` has no such object, because AWT's `DropTarget`
    is the class doing this job there. What is transcribed is which events map to which
    of ij1's four listener methods, and that mapping is the whole of this class.
    """

    def __init__(self, main_window):
        super().__init__(main_window)
        self.main_window = main_window
        #: The shared handler — one per application, as ij1 has one per application.
        self.handler = dnd.DragAndDrop()
        #: The last worker `start` returned. **Not ij1's** — ij1 keeps no reference and
        #: does not need one. It is here so a test can wait on the drop it just made
        #: instead of scanning `threading.enumerate()` for ij1's thread *name*: a
        #: mutation sweep showed that a rename would turn such a wait into a no-op and
        #: leave the drop tests racing rather than failing.
        self.last_thread = None

    def eventFilter(self, watched, event):
        """AWT's four `DropTargetListener` callbacks, by Qt event type.

        Returns True for the four it handles, which consumes them — a drop must not
        also reach the widget's own default handler, and QWidget's default is to
        ignore the event, which would cancel the drag. `dropActionChanged`
        (`DragAndDrop.java:145`) is empty in ij1 and has no Qt event to map to at all.
        """
        kind = event.type()
        if kind == QEvent.DragEnter:
            return self._enter(event)
        if kind == QEvent.DragMove:
            return self._move(watched, event)
        if kind == QEvent.DragLeave:
            self.handler.drag_exit()                      # :141-143
            return True
        if kind == QEvent.Drop:
            return self._drop(event)
        return False

    def _enter(self, event):
        """dragEnter, `:122-127` — `e.acceptDrag(ACTION_COPY)` is the accept below.

        **Accepted only when there is something to open.** ij1 accepts every drag and
        finds out at drop time, reporting *"Drag and drop failed"* when no flavour was
        usable (`:89-95`). Qt lets the cursor say so during the drag instead, and
        refusing here is the one place this module is not a translation: a drag of
        plain text over PyFiji shows the no-drop cursor where Fiji's would show a
        copy cursor and then an error dialog.

        Declared rather than silent, and it is a divergence in a *cursor* — the
        alternative reproduces ij1's error dialog, which PyFiji has no dialog for.
        """
        if not self._items(event):
            return False
        self.handler.drag_enter()                        # :123, :126
        event.acceptProposedAction()                     # :125
        return True

    def _move(self, watched, event):
        """dragOver, `:129-139` — the right-edge rule, on the widget that got the event.

        `event.position()` is in the receiving widget's coordinates, which is exactly
        what AWT's `getLocation()` is, so no translation is needed and none is done.
        The width comes from `frame_width()` above; see the module docstring on why it
        is not this window's.
        """
        if not self._items(event):
            return False
        self.handler.drag_over(int(event.position().x()), frame_width())
        event.acceptProposedAction()
        return True

    def _drop(self, event):
        """drop, `:36-96`, and then the worker it starts at `:80-82`.

        `event.mimeData().urls()` is Qt's `javaFileListFlavor`: the local-file arm of
        `:46-49`. The text fallback (`:50-77`) is offered as `text` so a drag from a
        browser takes ij1's HTML and URL-decoding path rather than being dropped on the
        floor.

        The thread is `ij1/`'s, at ij1's own site — see `drag_and_drop.start` and the
        module docstring there on why this does *not* go through `executer.do_command`.
        """
        items = self._items(event)
        if not items:
            return False
        event.acceptProposedAction()                     # :37, :88
        self.last_thread = self.handler.start(items)     # :80-82
        return True

    def _items(self, event):
        """The transfer's items, through ij1's own flavour walk.

        Two flavours are offered, in ij1's order: Qt's local-file URLs stand in for
        `javaFileListFlavor` (`:46-49`), and the plain text for `isFlavorTextType`
        (`:50-77`). **Which one wins is not decided here** — `transfer_items` is the
        transcription and it breaks on the first usable flavour, so this only has to
        hand over what the transfer offers.

        Called from all four handlers rather than cached on the filter, because a drag
        session's mime data can change between events (`dropActionChanged` exists for
        that in AWT) and a stale list would open the previous drag's file.
        """
        import pathlib

        mime = event.mimeData()
        files = [pathlib.Path(u.toLocalFile()) for u in mime.urls()
                 if u.isLocalFile()] if mime.hasUrls() else []
        text = mime.text() if mime.hasText() else None
        # A non-local URL — an http:// drag out of a browser — yields no local file, so
        # it falls through to the text arm, which is where ij1 handles it too.
        if not files and mime.hasUrls() and not text:
            text = "\n".join(u.toString() for u in mime.urls())
        return self.handler.transfer_items(file_list=files, text=text)


def install(main_window):
    """Register the filter on the three surfaces, in ij1's own order (`:31-33`).

    `ImageJ.java:237` does this unconditionally at startup — `if (applet==null)`, and
    there is no applet — so this is called from `MainWindow.__init__` rather than being
    something a caller opts into.

    `setAcceptDrops(True)` is Qt's precondition for receiving any drag event at all;
    AWT's equivalent is the `DropTarget`'s own constructor, which activates it.
    Returns the filter so the window can keep it: an event filter is not owned by the
    widget it watches, and letting it go out of scope would silently stop the drops.
    """
    f = DropFilter(main_window)
    widgets = {"window": main_window,
               "toolbar": main_window.toolbar,
               "statusbar": main_window.status_bar}
    for surface in dnd.DROP_SURFACES:
        widget = widgets[surface]
        widget.setAcceptDrops(True)
        widget.installEventFilter(f)
    return f
