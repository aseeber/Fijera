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
"""
from __future__ import annotations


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
        self._temp = None

    # -- WindowManager.getCurrentImage, WindowManager.java:96-105 ----------
    @property
    def current_image(self):
        """The temp current image if one is set, otherwise the current one.

        The precedence is ij1's and it matters: a command driven through
        `IJ.run(imp, ...)` must see `imp` and not whatever window happens to be
        in front.
        """
        return self._temp if self._temp is not None else self._current

    # -- WindowManager.setCurrentWindow / setTempCurrentImage --------------
    def set_current_image(self, imp):
        self._current = imp
        if imp is not None and imp not in self._images:
            self._images.append(imp)

    @property
    def temp_current_image(self):
        return self._temp

    def set_temp_current_image(self, imp):
        self._temp = imp

    # -- WindowManager.getImageCount, WindowManager.java:70 ---------------
    @property
    def images(self):
        return tuple(self._images)

    def add_image(self, imp):
        if imp not in self._images:
            self._images.append(imp)

    def remove_image(self, imp):
        if imp in self._images:
            self._images.remove(imp)
        if self._current is imp:
            self._current = self._images[-1] if self._images else None
        if self._temp is imp:
            self._temp = None

    def reset(self):
        """Not ij1's — there is no way to empty ij1's window list, because
        quitting the application is how ij1 does it. Tests need one."""
        self._images.clear()
        self._current = None
        self._temp = None


#: The module-level instance. See `ij.py`'s docstring.
WindowManager = WindowManagerState()
