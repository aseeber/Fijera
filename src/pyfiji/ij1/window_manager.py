"""TRANSCRIPTION — ij/WindowManager.java, which image a command acts on.

Held in an instance behind a module-level name, for the reasons in `ij.py`'s
docstring: `WindowManager.current_image` reads as ij1's
`WindowManager.getCurrentImage()` does, and a test can install its own.

**The temp current image is not an optimisation, it is the headless path.**
`IJ.run(imp, cmd, opts)` sets it, runs, and restores it (`IJ.java:413-417`), which
is how a command that reads `getCurrentImage()` can be driven against an image
that was never shown. `getCurrentImage` checks it first (`:100-104`), so a
scripted run and a menu click reach the same code — and `tools/convert_reference.js`
depends on exactly that to measure Fiji without displaying a window.

**And it is keyed by thread, which is why it can be one store for both.**
`tempImageTable` is a `Hashtable<Thread,ImagePlus>` with two setters — one for the
calling thread (`:81-87`) and one naming a thread explicitly (`:90-97`) — and
`getCurrentImage` looks up `Thread.currentThread()`. `Executer`'s threaded
constructor uses the second, *before* starting the thread
(`Executer.java:49-51`), which is the only way to hand a not-yet-running thread
its image. PyFiji held a single slot until #32, where it stopped being equivalent:
a menu click and a scripted run now really are two threads, and one slot would let
either see the other's image.

**Two methods here empty the undo slot**, because ij1's do (`:48`, `:431`) — see
each one. `ij1/undo.py` imports this module at the top and this module imports it
inside those two methods: the cycle is ij1's own (`Undo` reads
`WindowManager.getCurrentImage()`, `WindowManager` calls `Undo.reset()`) and Java
does not mind, so the lazy side is the *caller* rather than the reader, which keeps
the direction of the eager import pointing the way the dependency really runs.
"""
from __future__ import annotations

import threading


class WindowManagerState:
    """The bits of `ij.WindowManager` a command reaches for.

    NOT transcribed: the `Frame`/`Window` bookkeeping, the front-window search,
    the ID table, `getIDList`, the non-image window list, and `getWindowCount`.
    All of it is about AWT windows, and the `Window` menu — the one surface that
    needs it — is still fog on the map. What is here is the current-image
    question, which is the only thing `Converter` asks.
    """

    def __init__(self):
        self._images: list = []
        self._current = None
        #: WindowManager.java:29 — `tempImageTable`, keyed by thread.
        self._temp: dict = {}

    # -- WindowManager.getCurrentImage, WindowManager.java:96-105 ----------
    @property
    def current_image(self):
        """The temp current image for *this thread* if one is set, else the current.

        The precedence is ij1's and it matters: a command driven through
        `IJ.run(imp, ...)` must see `imp` and not whatever window happens to be
        in front. The per-thread lookup is ij1's too — see the module docstring on
        why one slot stopped being equivalent.
        """
        temp = self._temp.get(threading.current_thread())
        return temp if temp is not None else self._current

    # -- WindowManager.setCurrentWindow / setTempCurrentImage --------------
    def set_current_image(self, imp):
        """setCurrentWindow, WindowManager.java:35-55 — reduced to the image half.

        **`Undo.reset()` (`:48`) is the load-bearing line here**, and it is why
        undo does not survive switching windows in Fiji. One global slot means
        activating another image has to discard it, since the slot cannot say
        which image it belongs to and be right about two.

        Not transcribed: `imp.trimProcessor()` on the *outgoing* image unless
        `Prefs.keepUndoBuffers` (`:41-46`), which nulls that image's snapshot
        pixels. There is nothing to null — snapshots are `FILTER`'s mechanism and
        PyFiji has none. The pref is off on the team's install anyway —
        `prefs.bit(prefs.KEEP_UNDO_BUFFERS_BIT)`, read rather than copied since
        #30 — so their Fiji does trim.
        Also not transcribed: `imp.saveRoi()`, `activations`, `Menus.updateMenus()`
        and the `Recorder` call — the window bookkeeping this class does not do.
        """
        from pyfiji.ij1.undo import Undo    # imports this module; see below

        Undo.reset()                                      # :48
        self._current = imp
        if imp is not None and imp not in self._images:
            self._images.append(imp)

    @property
    def temp_current_image(self):
        """This thread's entry, which is what `current_image` consults."""
        return self._temp.get(threading.current_thread())

    def set_temp_current_image(self, imp, thread=None):
        """setTempCurrentImage, WindowManager.java:81-97 — both overloads.

        `thread=None` means the calling thread, as ij1's one-argument form does;
        naming a thread is the two-argument form, and `imp=None` **removes** the
        entry rather than storing a null — so a thread that has finished leaves no
        row behind.
        """
        if thread is None:
            thread = threading.current_thread()
        if imp is None:
            self._temp.pop(thread, None)
        else:
            self._temp[thread] = imp

    # -- WindowManager.getImageCount, WindowManager.java:70 ---------------
    @property
    def images(self):
        return tuple(self._images)

    def add_image(self, imp):
        if imp not in self._images:
            self._images.append(imp)

    def remove_image(self, imp):
        """removeWindow, WindowManager.java:410-433 — reduced to the image half.

        `Undo.reset()` is `:431`, and it is the **last** thing ij1 does, after the
        current window has already been reassigned. The order matters for a global
        slot: resetting first and reassigning after would let the reassignment's own
        `setCurrentWindow` be the thing that cleared it, which is the same outcome
        by accident rather than by rule.
        """
        from pyfiji.ij1.undo import Undo

        if imp in self._images:
            self._images.remove(imp)
        if self._current is imp:
            self._current = self._images[-1] if self._images else None
        for thread in [t for t, i in self._temp.items() if i is imp]:
            del self._temp[thread]
        Undo.reset()                                      # :431

    def reset(self):
        """Not ij1's — there is no way to empty ij1's window list, because
        quitting the application is how ij1 does it. Tests need one."""
        self._images.clear()
        self._current = None
        self._temp.clear()


#: The module-level instance. See `ij.py`'s docstring.
WindowManager = WindowManagerState()
