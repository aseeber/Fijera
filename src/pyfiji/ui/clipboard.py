"""NOT A TRANSCRIPTION — the system clipboard `ij1/clipboard.py` names but cannot reach (#304).

`ij.plugin.Clipboard` gets its clipboard from
`Toolkit.getDefaultToolkit().getSystemClipboard()` (`Clipboard.java:99`), a JDK call it can
make from anywhere. `ij1/` may name no Qt class (ADR 0002), so PyFiji splits that line: the
*decision* to reach the OS clipboard stays in `ij1/clipboard.setup`, and this module is what
that seam resolves to.

**A fourth backwards seam, and the first one that is not a window.** `QClipboard` is owned by
`QGuiApplication` and is thread-affine like every other Qt object, while a command runs on its
own thread (ADR 0009) — so both directions hop through the `Marshal` and wait, the same
emit-and-wait `ui/open_dialog` and `ui/generic_dialog` use and for the same reason. There is
no person in this loop, which puts it beside `show_image` rather than beside `dialog`.

WHAT CROSSES, AND WHY IT IS PIXELS RATHER THAN AN OBJECT
========================================================
[#211](https://github.com/aseeber/PyFiji/issues/211) ruled PyFiji's system clipboard **eager**:
`Edit > Copy to System` renders the crop-and-flatten once, at copy time, and publishes fixed
bytes. So what `publish` receives is already an array of packed RGB and this module never sees
an `ImagePlus` — which is the ruling expressed as a signature rather than as a comment.
`QMimeData.setImageData` takes a value copy, which #211 measured (`clipboard_fidelity
--toolkit`: set `f286dc31`, mutate the source to `2a717e56`, read back `f286dc31`), so the
eagerness survives the hop for free rather than being maintained here.

Reading back is the mirror and is deliberately *not* eager: `contents()` asks the OS what is
on the clipboard **now**, because that is what `File > New > System Clipboard` is for. Its
three answers are `("image", rgb)`, `("image", None)` and `("text", str)`, plus `None` for
neither — see `ij1/clipboard.system_clipboard` for the protocol and
`ij1/clipboard.show_system_clipboard` for the arms.

`("image", None)` is the one that looks impossible: an offered image flavour that does not
decode. #211 measured that a `QMimeData` really can be in that state — `hasImage()` true and
`imageData()` a `QByteArray` — and any application can leave it there, which is what keeps
`Clipboard.java:121-124`'s error transcribed rather than refused.

THE OPERATOR'S CLIPBOARD IS TOUCHED ONLY BY A ROW
=================================================
[#156](https://github.com/aseeber/PyFiji/issues/156) refused a *harness* that writes the system
clipboard and [#178](https://github.com/aseeber/PyFiji/issues/178) ruled that a channel PyFiji
does not own must not be normalised. Both stand: nothing here runs unless a click does, and
`tests/test_clipboard.py` installs a fake board rather than this module. `install()` is called
once, by the main window, and a test that wants no clipboard simply never calls it —
`ij1/clipboard.setup` then refuses by name.
"""
from __future__ import annotations

import threading

import numpy as np
from PySide6.QtGui import QGuiApplication, QImage

from pyfiji.ij1 import clipboard as clipboard_ij1
from pyfiji.ui.command_thread import marshal, marshal_thread_is_current

#: The `Marshal` this module's two slots are connected to, or `None`. **The object and not a
#: boolean**, which is `ui/open_dialog.install`'s finding and its whole paragraph applies here
#: unchanged: `command_thread._marshal` is a module global the suite resets, so a flag reading
#: *connected* about an object that no longer exists means the next emit reaches nobody and the
#: waiter blocks for the rest of the session.
_connected_to = None


def install():
    """Point `ij1/clipboard.system_clipboard` at this module.

    Called once, by the main window, alongside `ui.open_dialog.install`.
    """
    global _connected_to

    clipboard_ij1.system_clipboard = _Board()
    current = marshal()
    if _connected_to is not current:
        current.clipboard_write.connect(_do_publish)
        current.clipboard_read.connect(_do_read)
        _connected_to = current


class _Board:
    """The two-method protocol `ij1/clipboard.system_clipboard` declares.

    An object rather than two module functions so that a test can install one of its own by
    assignment, which is what `image_plus.show_listener` does with a callable and what the
    two-method shape here needs instead.
    """

    def publish(self, rgb):
        """`clipboard.setContents(this, null)` — Clipboard.java:106, on the GUI thread."""
        box: dict = {"done": threading.Event(), "rgb": rgb}
        marshal().clipboard_write.emit(box)
        _wait(box, "clipboard_write")

    def publish_text(self, text):
        """`clipboard.setContents(new StringSelection(text), null)` — Functions.java:5061-5063."""
        box: dict = {"done": threading.Event(), "text": "" if text is None else str(text)}
        marshal().clipboard_write.emit(box)
        _wait(box, "clipboard_write")

    def contents(self):
        """`clipboard.getContents(null)` and the two flavour tests — `:116-118`."""
        box: dict = {"done": threading.Event(), "read": None}
        marshal().clipboard_read.emit(box)
        _wait(box, "clipboard_read")
        return box["read"]


def _wait(box, signal):
    """Emit-and-wait's second half, with `ui/open_dialog._show`'s undeliverable check.

    An `AutoConnection` emit on the Marshal's own thread is delivered *directly*, so the
    `Event` must already be set when `emit` returns; if it is not, nothing received the
    signal and waiting would block for the rest of the session with nothing on screen to
    explain why. A cross-thread emit is queued and genuinely has to be waited for, so the
    check is made only where it is sound.

    No timeout, and unlike the dialog's the reason is not that a person is in the loop: a
    clipboard read can block on another process holding the native clipboard open — the
    effect reference caught one doing exactly that (`unreset-channel.tsv`, launch a row 65,
    `ERR:IllegalStateException`) — and a wait that gave up would hand the row a null it
    would report as an empty clipboard.
    """
    if marshal_thread_is_current() and not box["done"].is_set():
        raise RuntimeError(
            f"Marshal.{signal} was emitted on its own thread and nothing received it, so "
            f"the clipboard can never answer. ui/clipboard.install has not run against "
            f"this Marshal — see its connection guard")
    box["done"].wait()


def _do_publish(box):
    """The GUI-thread half of `publish`. `QMimeData.setImageData` by way of `setImage`.

    `QImage.Format_RGB32` is `0xffRRGGBB` in host byte order, which is the packing
    `ij1/clipboard._as_rgb` produces and `color_processor`'s convention — so the buffer is
    handed over without a per-pixel pass. `.copy()` is not optional: the `QImage` is a view
    of the numpy buffer, and `setImage` is documented to copy but the array must outlive the
    call either way.

    A `None` payload means `getTransferData` returned null — `Clipboard.java:161-162`, no
    current image — and ij1 publishes the `Transferable` anyway, so a reader gets the image
    flavour and a null. PyFiji clears instead, which is the honest eager form of the same
    state: there are no bytes, so there is nothing to publish. It is not a fourth divergence
    in `clipboard_fidelity.DIVERGENCES` because it is `render-once` at its limit — the render
    happened, and it produced nothing.
    """
    try:
        board = QGuiApplication.clipboard()
        if "text" in box:
            board.setText(box["text"])
        else:
            rgb = box["rgb"]
            if rgb is None:
                board.clear()
            else:
                rgb = np.ascontiguousarray(rgb, dtype=np.uint32)
                h, w = rgb.shape
                image = QImage(rgb.data, w, h, 4 * w, QImage.Format_RGB32).copy()
                board.setImage(image)
    finally:
        box["done"].set()


def _do_read(box):
    """The GUI-thread half of `contents`. `:117-118`'s two flavour tests, in Qt's terms.

    `mimeData.hasImage()` is `isDataFlavorSupported(DataFlavor.imageFlavor)` and
    `hasText()` is `stringFlavor`'s, and the order is ij1's: image first, text second,
    neither third (`:119`, `:134`, `:142`). A payload that offers the image format and does
    not decode gives `hasImage()` true and a null `QImage`, which is #211's measured
    `("image", None)` and the state `Clipboard.java:121-124` exists for.

    The returned array is `(h, w)` `uint32` packed `0xffRRGGBB`, converted through
    `Format_RGB32` so that a clipboard image of any format arrives in the one packing the
    rest of PyFiji uses — which is also `showSystemClipboard`'s own `TYPE_INT_RGB` coercion
    (`:128-130`) rather than an addition to it.
    """
    try:
        mime = QGuiApplication.clipboard().mimeData()
        if mime is None:
            box["read"] = None
            return
        if mime.hasImage():                                    # :117, :119
            image = QGuiApplication.clipboard().image()
            if image.isNull():                                 # :120-121
                box["read"] = ("image", None)
                return
            box["read"] = ("image", _to_rgb(image))
            return
        if mime.hasText():                                     # :118, :134
            box["read"] = ("text", mime.text())
            return
        box["read"] = None                                     # :142
    finally:
        box["done"].set()


def _to_rgb(image):
    """One `QImage` as a `(h, w)` `uint32` array of `0xffRRGGBB`.

    `convertToFormat` first, because a clipboard image can be any format the source
    application chose and the caller is promised one packing.
    """
    image = image.convertToFormat(QImage.Format_RGB32)
    w, h = image.width(), image.height()
    buf = np.frombuffer(bytes(image.constBits()), dtype=np.uint32)
    # `bytesPerLine` can exceed `4 * w` — Qt pads scanlines to 32 bits and, for
    # `Format_RGB32`, to whatever alignment the platform image wants. Slicing the stride off
    # rather than reshaping to `(h, w)` is what keeps a padded image from shearing.
    stride = image.bytesPerLine() // 4
    return np.array(buf.reshape(h, stride)[:, :w], dtype=np.uint32) | np.uint32(0xFF000000)
