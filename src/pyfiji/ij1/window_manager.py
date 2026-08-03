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

    # -- the unique-name trio, WindowManager.java:328-387 -------------------
    def is_duplicate_name(self, name):
        """isDuplicateName, WindowManager.java:328-339.

        **It walks the *window* list, not every `ImagePlus`** — `imageList` holds
        `ImageWindow`s and the title compared is `win.getImagePlus().getTitle()`.
        So an image that was made and never shown does not make a name taken,
        which is why `Z Project...` can build its result and only collide once the
        previous one is on screen. `_images` here is that list's image half: it is
        appended by `set_current_image`, which is what `ImageWindow`'s constructor
        reaches through `addWindow` — so the membership rule matches even though
        the windows are not held.
        """
        if name is None:
            return False
        return any(imp.title == name for imp in self._images)

    def get_unique_name(self, imp_or_name, name=None):
        """getUniqueName, WindowManager.java:357-382 — `-1`, `-2`, … before any
        extension.

        **Both arities**, `getUniqueName(name)` (`:357-359`) and
        `getUniqueName(imp, name)` (`:361-382`). The one-argument form passes `null` for the
        image, so it always strips a trailing `-N`; the two-argument form strips it **only if
        the image already claims a unique name**, which is the `UniqueName` property
        `Duplicator.run` sets on every output it makes (`:102`).

        The consequence is a chain: duplicate `stack` and you get `stack-1` with the property
        set; duplicate *that* and the `-1` is stripped and replaced rather than appended to,
        so you get `stack-1` again if the first is gone and `stack-2` if it is not. An image
        with no property duplicates to `stack-1-1`. Measured over fourteen titles in the
        reference's `title` group — #94 added the `imp` parameter, and until then every caller
        took the always-strip path.

        Three subtleties, all of them ij1's:

          * **An extension is only an extension if it is short and not final** —
            `len-lastDot<6 && lastDot!=len-1` (`:366`). So `MAX_stack.tif` becomes
            `MAX_stack-1.tif`, and a title whose last dot is six or more from the
            end keeps it as part of the name.
          * **An existing `-N` is replaced rather than appended to**, but only
            when `N` does not start with `0` and the dash is within three
            characters of the end (`:374-375`). So `AVG_x-1` retries as `AVG_x-1`,
            `AVG_x-2`, … rather than growing `AVG_x-1-1`.
          * That replacement is gated on `imp.getProp("UniqueName")` (`:372-373`),
            which is the `imp` parameter above. `ZProjector` reaches this through
            `makeUniqueName`, which is the `null` path and therefore always strips.

        The loop gives up at 99 and returns the original name (`:381`), which
        would then be a duplicate. ij1's, left in.
        """
        if name is None:                                  # :357-359, the one-arg form
            imp, name = None, imp_or_name
        else:
            imp = imp_or_name
        name2, extension = name, ""
        last_dot = name2.rfind(".")
        if last_dot != -1 and len(name2) - last_dot < 6 and last_dot != len(name2) - 1:
            extension = name2[last_dot:]                  # :367-368
            name2 = name2[:last_dot]
        last_dash = name2.rfind("-")                      # :370
        if imp is not None and imp.get_prop("UniqueName") is None:   # :372-373
            last_dash = -1
        if (last_dash != -1 and len(name2) - last_dash < 4
                and last_dash < len(name2) - 1
                and name2[last_dash + 1].isdigit()
                and name2[last_dash + 1] != "0"):         # :374-375
            name2 = name2[:last_dash]
        for i in range(1, 100):                           # :376-380
            candidate = f"{name2}-{i}{extension}"
            if not self.is_duplicate_name(candidate):
                return candidate
        return name                                       # :381

    def make_unique_name(self, name):
        """makeUniqueName, WindowManager.java:385-387.

        What every `ZProjector` title goes through (`ZProjector.java:615`), so a
        second Max projection of the same stack is `MAX_<name>-1` rather than
        replacing the first — measured in `docs/wayfinder/zproject-reference.tsv`,
        where the two extra cases carry exactly that suffix.
        """
        return self.get_unique_name(name) if self.is_duplicate_name(name) else name

    def reset(self):
        """Not ij1's — there is no way to empty ij1's window list, because
        quitting the application is how ij1 does it. Tests need one."""
        self._images.clear()
        self._current = None
        self._temp.clear()


#: The module-level instance. See `ij.py`'s docstring.
WindowManager = WindowManagerState()
