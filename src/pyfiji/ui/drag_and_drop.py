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
import pathlib
import urllib.parse

from PySide6.QtCore import QEvent, QObject, QUrl

from pyfiji import fiji_menubar
from pyfiji.ij1 import drag_and_drop as dnd


def _normalize_uri_local_path(local_path: str) -> str:
    """Normalize a local path decoded from a ``file://`` URI across platforms.

    On POSIX/macOS, ``QUrl("file:///C:/data/stack%201.tif").toLocalFile()`` keeps a
    leading slash before a Windows drive letter (``/C:/data/stack 1.tif``), and
    ``file://localhost/C:/...`` yields the same after stripping the ``localhost`` host.
    Strip that single leading slash when followed by ``<drive>:/`` or ``<drive>:\\``.
    """
    if (
        len(local_path) >= 3
        and local_path[0] == "/"
        and local_path[1].isascii()
        and local_path[1].isalpha()
        and local_path[2] == ":"
        and (len(local_path) == 3 or local_path[3] in ("/", "\\"))
    ):
        return local_path[1:]
    return local_path


def decode_qurl(url: QUrl) -> pathlib.Path | None:
    """Decode a Qt ``QUrl`` into a local ``pathlib.Path`` across Windows/macOS/Linux.

    Handles percent-encoded characters (``%20``), ``file://localhost/...`` local URIs,
    Windows drive URIs (``file:///C:/...``), POSIX paths (``file:///Users/...``), and
    Windows UNC shares (``file://server/share/...`` or ``file:////server/share/...``).
    Returns ``None`` for empty or non-local URLs (e.g. ``http://`` / ``https://``).
    """
    if url is None or not url.isValid() or url.isEmpty() or not url.isLocalFile():
        return None
    if url.host().lower() == "localhost":
        local = urllib.parse.unquote(url.path())
    else:
        local = url.toLocalFile()
    if not local or not local.strip("/\\ \t\r\n") or "\x00" in local:
        return None
    return pathlib.Path(_normalize_uri_local_path(local))


def decode_uri_list(raw: str) -> tuple[list[pathlib.Path], list[str]]:
    """Parse a ``text/uri-list`` or ``text/plain`` payload into local paths and web URLs.

    Follows RFC 2483 for ``text/uri-list``: splits ``\\r\\n`` or ``\\n`` lines, strips
    whitespace, and ignores blank lines and ``#`` comment lines. Percent-encoded
    ``file://`` URIs are decoded via :func:`decode_qurl`, ``http(s)`` entries are kept
    as URL strings, and plain filesystem paths (including quoted paths or Windows UNC
    paths) become ``pathlib.Path`` objects.
    """
    paths: list[pathlib.Path] = []
    urls: list[str] = []
    if not raw or not isinstance(raw, str):
        return paths, urls
    for line in raw.splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "\x00" in s:
            continue
        if not urllib.parse.unquote(s).strip():
            continue
        lower = s.lower()
        if lower.startswith(("http://", "https://", "http:/", "https:/")):
            if lower not in ("http://", "https://", "http:/", "https:/"):
                urls.append(s)
            continue
        if lower.startswith("file:"):
            decoded = decode_qurl(QUrl(s))
            if decoded is not None:
                paths.append(decoded)
            continue
        if len(s) >= 2 and s[0] == s[-1] and s[0] in ('"', "'"):
            s = s[1:-1].strip()
        if s and "\x00" not in s:
            paths.append(pathlib.Path(s))
    return paths, urls


def decode_mime_items(mime, handler: dnd.DragAndDrop) -> list:
    """Extract drop items from a Qt ``QMimeData`` with cross-platform URI decoding."""
    if mime is None:
        return []

    files: list[pathlib.Path] = []
    non_local_urls: list[str] = []
    if mime.hasUrls():
        for u in mime.urls():
            if u is None or not u.isValid() or u.isEmpty():
                continue
            decoded = decode_qurl(u)
            if decoded is not None:
                files.append(decoded)
            else:
                raw_url = u.toString().strip()
                if raw_url and not raw_url.startswith("#") and "\x00" not in raw_url:
                    non_local_urls.append(raw_url)
        if files:
            return handler.transfer_items(file_list=files, text=None)

    if mime.hasFormat("text/uri-list"):
        raw_uri_list = bytes(mime.data("text/uri-list")).decode("utf-8", errors="replace")
        uri_paths, uri_urls = decode_uri_list(raw_uri_list)
        if uri_paths and uri_urls:
            return [*uri_paths, *uri_urls]
        if uri_paths:
            return handler.transfer_items(file_list=uri_paths, text=None)
        if uri_urls:
            return handler.transfer_items(file_list=[], text="\n".join(uri_urls))

    if mime.hasText():
        raw_text = mime.text() or ""
        if raw_text.strip():
            if 'href="' in raw_text or 'src="' in raw_text:
                return handler.transfer_items(file_list=[], text=raw_text)
            text_paths, text_urls = decode_uri_list(raw_text)
            if text_paths and text_urls:
                return [*text_paths, *text_urls]
            if text_paths:
                return handler.transfer_items(file_list=text_paths, text=None)
            if text_urls:
                return handler.transfer_items(file_list=[], text="\n".join(text_urls))

    if non_local_urls:
        return handler.transfer_items(file_list=[], text="\n".join(non_local_urls))
    return []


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
        try:
            kind = event.type()
            if kind == QEvent.DragEnter:
                return self._enter(event)
            if kind == QEvent.DragMove:
                return self._move(watched, event)
            if kind == QEvent.DragLeave:
                self.handler.drag_exit()                  # :141-143
                return True
            if kind == QEvent.Drop:
                return self._drop(event)
            return False
        except Exception as exc:
            self._report_error(exc)
            return False

    def _report_error(self, exc):
        dnd.IJ.show_status(f"Drag and drop error: {exc}")
        dnd.IJ.error("Drag and Drop", f"Drag and drop failed: {exc}")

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
        try:
            items = self._items(event)
            if not items:
                dnd.IJ.show_status("Drag and drop failed: no files or URLs found")
                return False
            event.acceptProposedAction()                 # :37, :88
            self.last_thread = self.handler.start(items)  # :80-82
            return True
        except Exception as exc:
            self._report_error(exc)
            return False

    def _items(self, event):
        """Decode the transfer's items across Qt URLs, ``text/uri-list``, and text.

        Preserves ij1's flavour priority: local-file URLs (``QUrl.toLocalFile()``) win
        over ``text/uri-list`` and ``text/plain`` fallbacks, while handling percent-encoding,
        Windows drive/UNC paths, POSIX paths, ``\\r\\n`` line endings, and ``#`` comments.
        """
        return decode_mime_items(event.mimeData(), self.handler)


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
