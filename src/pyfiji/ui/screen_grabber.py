"""NOT A TRANSCRIPTION — the `java.awt.Robot` `ij1/screen_grabber.py` names but cannot reach.

`ij.plugin.ScreenGrabber` constructs a Robot at `ScreenGrabber.java:48` and `:78` and asks it
for `createScreenCapture(Rectangle)`, a JDK call it can make from anywhere. `ij1/` may name no
Qt class (ADR 0002), so PyFiji splits that line: the *decision* to read the screen stays in
`ij1/screen_grabber.new_robot`, and this module is what that seam resolves to.
[#599](https://github.com/aseeber/PyFiji/issues/599).

**An eighth backwards seam, and the second that opens no window** — `ui/clipboard` is the
first, and the two are the same shape for the same reason. `QScreen` belongs to
`QGuiApplication` and is thread-affine like every other Qt object, while a command runs on its
own thread (ADR 0009), so the read hops through the `Marshal` and waits. There is no person in
this loop, which puts it beside `show_image` rather than beside `dialog`.

WHAT CROSSES, AND WHY THE RECTANGLE IS TRANSLATED ON THIS SIDE
===============================================================
`ij1/screen_grabber` hands over `(x, y, w, h)` in **screen coordinates** — AWT's virtual
desktop space, in which the primary monitor's origin is `(0,0)` and a second monitor sits at
whatever offset the OS gives it. `ij1/gui.py`'s module docstring records that the second
monitor on this desktop is at `x=2560`. That is the space `Robot.createScreenCapture` takes
its rectangle in, and both of ij1's callers compute one in it: `GUI.getScreenBounds` returns a
`GraphicsConfiguration`'s bounds, and `captureImage` adds a window's `getLocation()` to a
canvas's offset inside it.

Qt's `QScreen.grabWindow(0, x, y, w, h)` does **not** take that space. With a null window id
the Windows backend grabs the desktop and adds the screen's own origin to `(x, y)`
(`qwindowsscreen.cpp`), so its coordinates are relative to the `QScreen` it is called on. The
translation is therefore this module's and is one subtraction — see `_do_capture` — and the
screen it is relative to is chosen by `QGuiApplication.screenAt` on the rectangle's origin,
which is the nearest thing Qt has to AWT's *"the GraphicsConfiguration that contains this
point"*.

A rectangle spanning two monitors is the case neither toolkit makes easy and neither of ij1's
two callers can produce: `getScreenBounds` returns one configuration's bounds, and a canvas
rectangle is inside one window. So the translation is sound on every rectangle this port can
hand it, and a rectangle that is not is a thing no row here constructs.

DPI SCALING IS DECLINED RATHER THAN GUESSED
===========================================
`Robot.createScreenCapture` is specified in **user space**: the returned `BufferedImage` is
exactly the requested rectangle's width and height whatever the display's scale factor is, and
the JDK downsamples the physical pixels to get there. Qt does not: `grabWindow` returns a
`QPixmap` carrying a `devicePixelRatio`, so on a 150% display a 2560x1440 request comes back
as a 3840x2160 raster.

PyFiji **declines** that rather than rescaling it, and the reason is that nothing here has
measured which of the two a Fiji on a scaled display actually produces. ADR 0001's target is a
desktop where the ratio is 1 — `ij1/gui.py` records both toolkits reporting `0,0 2560x1392` as
the work area with a 48 px taskbar, which is a 2560x1440 monitor at 100% — so the arm never
fires there, and `command-effects.tsv:395` recording `img.w=2560 img.h=1440` is the reference
agreeing. A rescale would be an unmeasured resampling inside a row graded on its bounds; a
refusal is a claim somebody can go and settle with the `desktop` lock.

NO TEST IN THIS TREE CALLS THIS MODULE
======================================
`docs/agents/measuring.md` keeps the screen behind a lock and
`docs/wayfinder/sampled-cells.tsv:18` grades these rows by their bounds rather than by their
pixels, so `tests/test_screen_grabber_rows.py` installs a recorder as
`ij1/screen_grabber.robot` and never reaches here. `install()` is called once, by the main
window, and a test that wants no screen simply never calls it — `new_robot` then refuses by
name. That is `ui/clipboard`'s arrangement, and here it is the arrangement *and* the safety
rule: a suite that could photograph the operator's desktop by accident is one import away
without it.
"""
from __future__ import annotations

import threading

import numpy as np
from PySide6.QtCore import QPoint
from PySide6.QtGui import QGuiApplication, QImage

from pyfiji.ij1 import awt_image
from pyfiji.ij1 import screen_grabber as screen_grabber_ij1
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ui.command_thread import marshal, marshal_thread_is_current

#: The `Marshal` this module's slot is connected to, or `None`. **The object and not a
#: boolean**, which is `ui/clipboard.install`'s finding and its paragraph applies here
#: unchanged: `command_thread._marshal` is a module global the suite resets, so a flag reading
#: *connected* about an object that no longer exists means the next emit reaches nobody and the
#: waiter blocks for the rest of the session.
_connected_to = None


def install():
    """Point `ij1/screen_grabber.robot` at this module.

    Called once, by the main window, alongside `ui.clipboard.install`.
    """
    global _connected_to

    screen_grabber_ij1.robot = _Robot()
    current = marshal()
    if _connected_to is not current:
        current.screen_capture.connect(_do_capture)
        _connected_to = current


class _Robot:
    """The one-method protocol `ij1/screen_grabber.robot` declares.

    An object rather than a module function so that a test can install one of its own by
    assignment, which is what `clipboard._Board` is and for the same reason — and here the
    object stands for something ij1 constructs twice (`:48`, `:78`), so a thing with a
    lifetime is also the closer shape.
    """

    def create_screen_capture(self, rect):
        """`robot.createScreenCapture(r)` — ScreenGrabber.java:50 and :79, on the GUI thread.

        `rect` is `(x, y, w, h)` in screen coordinates. Returns an `awt_image.AwtImage`, which
        is what `new ImagePlus(String, Image)` takes on the other side.
        """
        box: dict = {"done": threading.Event(), "rect": rect, "image": None, "error": None}
        marshal().screen_capture.emit(box)
        _wait(box, "screen_capture")
        if box["error"] is not None:
            raise box["error"]
        return box["image"]


def _wait(box, signal):
    """Emit-and-wait's second half, with `ui/clipboard._wait`'s undeliverable check.

    An `AutoConnection` emit on the Marshal's own thread is delivered *directly*, so the
    `Event` must already be set when `emit` returns; if it is not, nothing received the signal
    and waiting would block for the rest of the session with nothing on screen to explain why.
    A cross-thread emit is queued and genuinely has to be waited for, so the check is made only
    where it is sound.

    No timeout, and for `ui/clipboard._wait`'s reason rather than for the dialog's: a
    compositor read can block, and a wait that gave up would hand `captureScreen` a null it
    would report as ij1's silence — the one answer `ij1/screen_grabber`'s module docstring
    exists to avoid.
    """
    if marshal_thread_is_current() and not box["done"].is_set():
        raise RuntimeError(
            f"Marshal.{signal} was emitted on its own thread and nothing received it, so "
            f"the screen can never answer. ui/screen_grabber.install has not run against "
            f"this Marshal — see its connection guard")
    box["done"].wait()


def _do_capture(box):
    """The GUI-thread half of `create_screen_capture`. `QScreen.grabWindow`, translated.

    Three statements and each is a decision the module docstring argues: which `QScreen` the
    rectangle belongs to, the subtraction that takes AWT's virtual-desktop coordinates into
    that screen's, and the size check that declines a DPI-scaled grab.

    Every exception goes back in the box, because an exception raised here dies on the GUI
    thread and the command thread would wait on an `Event` nobody sets. `ui/clipboard`'s two
    slots have a bare `finally` instead, which is sound there and would not be here.
    """
    try:
        x, y, w, h = box["rect"]
        origin = QPoint(int(x), int(y))
        screen = QGuiApplication.screenAt(origin) or QGuiApplication.primaryScreen()
        # `grabWindow(0, ...)` is relative to `screen`'s own geometry on the Windows backend;
        # `rect` is in AWT's virtual-desktop space. One subtraction is the whole translation.
        g = screen.geometry()
        pixmap = screen.grabWindow(0, int(x) - g.x(), int(y) - g.y(), int(w), int(h))
        image = pixmap.toImage()
        if (image.width(), image.height()) != (int(w), int(h)):
            raise NotTranscribed(
                f"a display whose device pixel ratio is not 1: QScreen.grabWindow answered "
                f"{image.width()}x{image.height()} for a {int(w)}x{int(h)} rectangle, and "
                f"Robot.createScreenCapture is specified to answer in user space. Which of "
                f"the two a Fiji on a scaled display produces is unmeasured here -- ADR "
                f"0001's target reports a ratio of 1 -- so the rescale is declined rather "
                f"than guessed")
        box["image"] = awt_image.from_screen_capture(_to_rgb(image))
    except BaseException as exc:                      # noqa: BLE001 — carried, not swallowed
        box["error"] = exc
    finally:
        box["done"].set()


def _to_rgb(image):
    """One `QImage` as an `(h, w, 3)` uint8 RGB array — `AwtImage.pixels`' RGB shape.

    `Format_RGB888` rather than `ui/clipboard`'s `Format_RGB32`, and the difference is which
    side of the seam does the packing: the clipboard hands `ij1/clipboard` the `0xffRRGGBB`
    ints `ColorProcessor` already uses, and this hands `awt_image.from_screen_capture` the
    three-band raster an `AwtImage` holds, which `ImagePlus.from_awt_image` packs with
    `color_processor.pack_rgb`. Packing here as well would be packing twice.

    The stride slice is `ui/clipboard._to_rgb`'s and is not optional: Qt pads every scanline
    to a 32-bit boundary, so a `Format_RGB888` image of odd width has `bytesPerLine` above
    `3 * w` and a plain reshape would shear it.
    """
    image = image.convertToFormat(QImage.Format_RGB888)
    w, h = image.width(), image.height()
    buf = np.frombuffer(bytes(image.constBits()), dtype=np.uint8)
    stride = image.bytesPerLine()
    return np.array(buf.reshape(h, stride)[:, :3 * w].reshape(h, w, 3), dtype=np.uint8)
