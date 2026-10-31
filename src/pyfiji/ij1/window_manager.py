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

from pyfiji.ij1 import shortfall


class WindowManagerState:
    """The bits of `ij.WindowManager` a command reaches for.

    NOT transcribed: the `Frame`/`Window` bookkeeping, the front-window search,
    `getWindowCount`, and `activateWindow` — the `Window` menu's own rows, which are
    still fog on the map. What *is* here grew twice past the current-image question
    `Converter` asks: `getIDList`/`getImage`/`getNthImageID` for
    [#327](https://github.com/aseeber/PyFiji/issues/327), and the non-image list —
    `add_window`, `remove_window`, `get_all_non_image_windows` — for
    [#326](https://github.com/aseeber/PyFiji/issues/326). It grew a **third** time with
    [#613](https://github.com/aseeber/PyFiji/issues/613), and that one is the half the
    sentence above calls fog: `current_window`, `get_current_index`, `set_current_window`
    and `put_behind`, which is `Window ▸ Put Behind [tab]`'s whole body. The clause
    *"holds that list's image half and no windows"* — the last clause of
    `commands.NOT_TRANSCRIBED["tab"]`, written at
    [#305](https://github.com/aseeber/PyFiji/issues/305) — is retired by that, and it was
    accurate throughout: what the four new members needed was not a second list but the one
    `ImagePlus.win` already holds, read the other way round. See `current_window`.

    (~~*"NOT transcribed: … the ID table, `getIDList`, the non-image window list"*~~ —
    the ID table half went stale the day #327 landed it three methods below the sentence
    saying so, which is what a not-transcribed list costs when it is written as prose
    rather than derived. `tools/silent_arms.py`'s markers do not reach it: this is a class
    docstring's aside, not a named absence, and the sweep's population is the sites that
    wear the convention.)
    """

    def __init__(self):
        self._images: list = []
        self._current = None
        #: WindowManager.java:29 — `tempImageTable`, keyed by thread.
        self._temp: dict = {}
        #: `WindowManager.java:17` — `public static boolean checkForDuplicateName`, and it is
        #: **public because its writers are elsewhere**: six of them, in `NewImage.open`,
        #: `Opener`, `Clipboard` twice, `HyperStackMaker` and `URLOpener` twice. Every one sets
        #: it `true` immediately before an `imp.show()`, and none of them ever sets it false —
        #: `_consume_check_for_duplicate_name` does that, which is why this is a **one-shot**
        #: and not a mode. Added by #93, whose row is one of the six writers.
        self.check_for_duplicate_name = False
        #: `nonImageList`, `WindowManager.java:20` — ij1's own *"list of non-image windows
        #: (Frames and Dialogs)"*. A `list` because ij1's is a `Vector` and #172 measured
        #: that the duplicate matters; see `get_all_non_image_windows`.
        self._non_image: list = []
        #: `frontWindow`, `WindowManager.java:22`, and `frontFrame`, `:24` — **two fields for
        #: one fact in ij1 and one here**, which is the only reduction in this pair. Java
        #: needs both because `getFrontWindow()` (`:154-156`) is declared to return a `Frame`
        #: while `setWindow(Window)` can be handed a `Dialog`, so the second field is the
        #: narrowed copy. Python has no such declaration to satisfy, and nothing in this port
        #: asks the two questions separately. Arrived with
        #: [#406](https://github.com/aseeber/PyFiji/issues/406), whose frame sets it on every
        #: activation.
        self._front_window = None
        #: `activations`, `WindowManager.java:19` — ij1's own *"list of image windows,
        #: ordered by activation time"*, written only by `set_current_window` and read by
        #: **nothing in this port**, exactly as in ij1 1.54p: `getRecentWindows` (`:188-197`)
        #: is its one reader there and backs `Window ▸ Tile`'s ordering, which
        #: `ij.plugin.WindowOrganizer` does not ask for here. Kept rather than dropped for
        #: `roi.previous_roi`'s ruling — writing the value is this method's job and having a
        #: reader for it is another row's — and because the remove-then-append at `:50-51` is
        #: a *move to the end*, which a later reader cannot reconstruct from the image list.
        #: [#613](https://github.com/aseeber/PyFiji/issues/613).
        self._activations: list = []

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

        **`set_current_window` above does all five, and it is a sibling rather than this
        method's implementation** — [#613](https://github.com/aseeber/PyFiji/issues/613).
        The reduction is real and it is **not** a claim that ij1 skips them here: ij1 reaches
        one method from both places, and on the `addImageWindow:316` arm `:37`'s two
        disjuncts are both false (the window is new, the list was appended to at `:314`), so
        an ij1 `show()` really does save the outgoing image's ROI and tick the type menu.

        What makes the reduction right *for this method* is that this method is not that arm
        alone. ij1 calls `setCurrentWindow` only where there is a window; PyFiji calls this
        from every path that makes an image current, and almost all of them are headless —
        where ij1 would be in `setTempCurrentImage`, which does none of the five either. So
        the five statements live on the method that is handed a window, and a caller that
        has one gets all of them.
        """
        from pyfiji.ij1.undo import Undo    # imports this module; see below

        Undo.reset()                                      # :48
        self._current = imp
        if imp is not None and imp not in self._images:
            # `addImageWindow:310-316`, whose first act is the duplicate-name check and whose
            # second is the list append. **This branch is that method**: ij1 reaches
            # `setCurrentWindow` from inside `addImageWindow`, so PyFiji's one method is their
            # collapse, and an image already in the list is a *switch* rather than an add — which
            # is why the check sits in here rather than at the top. See the method below for why
            # the order within the branch is load-bearing.
            self._consume_check_for_duplicate_name(imp)   # :313
            self._images.append(imp)                      # :314

    def _consume_check_for_duplicate_name(self, imp):
        """`checkForDuplicateName(ImagePlus)`, WindowManager.java:319-326 — a **one-shot**.

            static void checkForDuplicateName(ImagePlus imp) {
                if (checkForDuplicateName) {
                    String name = imp.getTitle();
                    if (isDuplicateName(name))
                        imp.setTitle(getUniqueName(name));
                }
                checkForDuplicateName = false;
            }

        Three things here, and #93 got two of them wrong by reasoning instead of reading — the
        refusal it replaced said *"a static nothing resets"*, which is the opposite of `:325`.

        * **The reset happens on any armed add, not only on one that renamed.** That is the
          load-bearing part, and it is what makes this a one-shot: arm the flag, add an image
          whose name does *not* collide, and the flag is spent anyway. So it can be spent on the
          **wrong** window — a writer sets it, and if anything else is added first that image is
          the one that had the chance to be uniquified. Six writers all set it immediately before
          their own `show()`, which is what makes that safe in practice rather than by
          construction.

          `:325` sitting *outside* the `if` rather than inside it is **not** observable, and the
          mutation pass is what established that: clearing a flag that is already false is a
          no-op, so the two placements differ on no input. Transcribed at ij1's position and
          named here as redundant rather than tested, which is #68's rule — a test pinning the
          placement would pass, claim a mechanism, and survive the mutation that matters (the
          reset moving inside the *inner* `if`, which is killed).
        * **The check runs before the list append** (`:313` before `:314`), and it has to:
          `isDuplicateName` walks the image list, so an image added first would always collide
          with itself and every shown image would come out renamed.
        * **A null image never consumes it** — `addImageWindow:312` returns before the call —
          so `set_current_image(None)` leaves the flag armed. Transcribed as the `is not None`
          in the caller's condition.

        **`show()`'s batch-mode arm never reaches here**, because ij1 returns at
        `ImagePlus:502` before any window is made. So a headless `NewImage.open` arms the flag
        and nothing disarms it, and the next image *shown* in that session is the one renamed.
        That is not a divergence — it is ij1's behaviour, reachable in ij1 the same way — and it
        is the one case where the flag really does outlive its writer. Asserted, in
        `test_the_duplicate_name_flag_is_a_one_shot_the_next_added_image_spends`.
        """
        if self.check_for_duplicate_name:                 # :320
            name = imp.title                              # :321
            if self.is_duplicate_name(name):              # :322
                imp.set_title(self.get_unique_name(name))  # :323
        self.check_for_duplicate_name = False             # :325

    # -- the window half, WindowManager.java:31-64 (#613) -------------------
    @property
    def current_window(self):
        """getCurrentWindow, WindowManager.java:57-60 — `return currentWindow`, **derived**.

        ij1 stores the window and derives the image: `currentWindow` is the field and
        `getActiveImage:101-102` is `currentWindow.getImagePlus()`. This class has always
        stored the image, so the derivation runs the other way and `ImagePlus.win` is what
        makes it a derivation rather than a second slot to keep in step. The two directions
        agree because ij1 maintains the pair as a bijection: `ImageWindow`'s constructor is
        the only writer of `ImagePlus.win`, and `addImageWindow:314-316` is what puts the
        same window in `imageList` and in `currentWindow`.

        **`self._current` and not `self.current_image`, which is the one place the choice is
        visible.** `current_image` consults the per-thread temp slot first, and ij1's
        `getCurrentWindow` consults nothing — `setTempCurrentImage` writes a `Hashtable` and
        never touches `currentWindow`. So a command driven through `IJ.run(imp, ...)` sees
        its own image and the *window* question still answers about the window that was last
        activated, which is what makes `IJ.selectWindow`'s poll able to disagree with its own
        manager at all (`IJ.java:1606-1611`).

        **It can answer `None` for a non-null image**, which ij1's field cannot: every image
        in this port's list has a window only when something showed it, and the suite shows
        almost nothing. That asymmetry is the live guard in `put_behind` below — see there.
        """
        imp = self._current                                   # the stored half
        return None if imp is None else imp.get_window()      # :59

    def get_current_index(self):
        """getCurrentIndex, WindowManager.java:62-64 — `imageList.indexOf(currentWindow)`.

        Package-private in ij1 with exactly one caller, `Menus.updateMenus:1290`, which uses
        it to tick the current image's row in the Window menu. Asked of the **image** list
        here for `current_window`'s reason, which is the same question: ij1's `imageList` is
        a `Vector` of `ImageWindow` and this one is its image half in the same order, because
        `set_current_image` is the collapse of `addImageWindow:314-316`.

        `Vector.indexOf` answers `-1` for an absent element where `list.index` raises, so the
        membership test is spelled rather than inherited — and `-1` is reachable, for an image
        made current without being added (`set_current_image` only appends when the image is
        new, and `reset` can empty the list under a current image).
        """
        imp = self._current
        if imp is None or imp not in self._images:
            return -1                                         # Vector.indexOf's miss
        return self._images.index(imp)                        # :63

    def set_current_window(self, win):
        """setCurrentWindow, WindowManager.java:31-55 — ij1's own *"Makes the image contained
        in the specified window the active image."*

            if (win==null || win.isClosed() || win.getImagePlus()==null)
                return;                                       // deadlock-"wait to lock"
            setWindow(win);
            tempImageTable.remove(Thread.currentThread());
            if (win==currentWindow || imageList.size()==0)
                return;
            if (currentWindow!=null) {
                ImagePlus imp = currentWindow.getImagePlus();
                if (imp!=null ) {
                    if (!Prefs.keepUndoBuffers) imp.trimProcessor();
                    imp.saveRoi();
                }
            }
            Undo.reset();
            currentWindow = win;
            activations.remove(win);
            activations.add(win);
            Menus.updateMenus();
            if (IJ.recording() && !IJ.isMacro())
                Recorder.record("selectImage", win.getImagePlus().getTitle());

        **`set_current_image` below is not this method's other half, it is this method's
        collapse** — its docstring has said so since #30 and listed the four statements it
        left out. This is the uncollapsed one, and the two coexist rather than one replacing
        the other because they answer different callers: `addImageWindow:316` reaches
        `setCurrentWindow` with a window that has just been built, which is the arm
        `set_current_image` is, and `IJ.selectWindow:1610` reaches it with a window that has
        been on screen for a while, which is this one. [#613](https://github.com/aseeber/PyFiji/issues/613).

        **Three of the four statements #30 named absent are now here and the fourth is
        measured rather than skipped.** `imp.saveRoi()` is built (`ImagePlus.save_roi`),
        `activations` is a list, `Menus.updateMenus()` is `menus.update_menus`; and
        `imp.trimProcessor()` is called under its preference exactly as ij1 calls it, into a
        whole-body named absence — PyFiji has no processor-level snapshot to drop, which
        `ImagePlus.trim_processor` is where that is argued. So the preference is **read**
        (`prefs.KEEP_UNDO_BUFFERS_BIT`, clear on the team's install) rather than assumed, and
        the call is made rather than commented out, because a reader checking this against
        `WindowManager.java` should find the same two statements about the outgoing image.

        **The guard at `:32` is ij1's own deadlock comment and all three of its disjuncts are
        live here**, which is unusual for a defensive test: `win==null` is what
        `composite_converter:38` hands it on every reachable path, `isClosed()` is the one
        caller `ImageWindow.closed` has in ij1 at all, and `getImagePlus()==null` is a window
        whose image has been flushed.

        **`:37`'s `imageList.size()==0` returns *before* `currentWindow` is assigned**, which
        is worth reading twice: a window can be made current, find the list empty, and leave
        the manager pointing at the previous image. That is not a transcription artefact — it
        is why `addImageWindow` appends to the list at `:314` **before** calling this at
        `:316`, and a port that ordered those two the other way would have the first image of
        a session fail to become current.

        The `Recorder` line is transcribed with both its conjuncts. `IJ.recording()` is false
        unless something opened a recorder window, so the call is unreachable from this
        suite; it is written out because `recorder.record` exists and a skipped call to a
        built function is an omission no test could tell from a decision.
        """
        from pyfiji.ij1 import menus, prefs, recorder
        from pyfiji.ij1.ij import IJ
        from pyfiji.ij1.undo import Undo    # imports this module; see the module docstring

        if win is None or win.closed or win.get_image_plus() is None:   # :32
            return                                            # :33
        self.set_window(win)                                  # :35
        self._temp.pop(threading.current_thread(), None)      # :36
        if win is self.current_window or not self._images:    # :37
            return                                            # :38
        outgoing = self.current_window                        # :39
        if outgoing is not None:
            imp = outgoing.get_image_plus()                   # :41
            if imp is not None:                               # :42
                if not prefs.bit(prefs.KEEP_UNDO_BUFFERS_BIT):   # :43
                    imp.trim_processor()                      # :44
                imp.save_roi()                                # :45
        Undo.reset()                                          # :48
        # `:49`'s `currentWindow = win`, through the image half this class stores — see
        # `current_window` for why the derivation runs this way round.
        self._current = win.get_image_plus()                  # :49
        if win in self._activations:                          # :50
            self._activations.remove(win)
        self._activations.append(win)                         # :51
        menus.update_menus()                                  # :52
        if IJ.recording() and not IJ.is_macro():              # :53
            recorder.record("selectImage", win.get_image_plus().title)   # :54

    def put_behind(self):
        """putBehind, WindowManager.java:500-517 — ij1's own *"Activates the next image
        window on the window list."*

            if (imageList.size()<1 || currentWindow==null) return;
            int index = imageList.indexOf(currentWindow);
            ImageWindow win = null;
            int count = 0;
            do {
                index--;
                if (index<0) index = imageList.size()-1;
                win = (ImageWindow)imageList.get(index);
                if (++count==imageList.size()) return;
            } while (win instanceof HistogramWindow || win instanceof PlotWindow);
            if (win==null) return;
            ImagePlus imp = win.getImagePlus();
            if (imp!=null) IJ.selectWindow(imp.getID());

        `Window ▸ Put Behind [tab]`'s whole body (`Commands.java:41-42`).

        **The counter is checked after the fetch and before the type test, and that is what
        makes the walk terminate.** `count` reaches `imageList.size()` on the step that would
        bring the walk back to where it started, so a list whose every other member is a
        histogram or a plot returns rather than cycling — and the current window is itself
        counted, which is why a one-image list returns on the first iteration instead of
        selecting the image that is already in front.

        **`:513`'s `if (win==null) return` is dead in ij1 and live here, and that is the one
        divergence this method has.** ij1's `imageList` holds `ImageWindow`s, so an element
        fetched at `:510` is never null and the guard is belt-and-braces; this port's list is
        that list's **image** half, and an image in it has a window only if something showed
        it. So a headless list — every list this suite builds until a test installs an
        `image_plus.show_listener` — walks to an image whose `get_window()` is `None` and
        leaves by a statement ij1 cannot reach. The alternative, skipping windowless images
        the way the type test skips plots, would be a *fourth* `while` condition ij1 does not
        have and would make `Put Behind` behave differently from `IJ.selectWindow`, which
        refuses the same images one statement later.

        `:501`'s `IJ.debugMode` log is a named absence (`image_writer.py:90`'s rule).
        """
        from pyfiji.ij1.ij import IJ

        if len(self._images) < 1 or self.current_window is None:    # :502
            return                                            # :503
        index = self.get_current_index()                      # :504
        win = None                                            # :505
        count = 0                                             # :506
        while True:                                           # :507
            index -= 1                                        # :508
            if index < 0:                                     # :509
                index = len(self._images) - 1
            win = self._images[index].get_window()            # :510
            count += 1                                        # :511
            if count == len(self._images):
                return
            if not is_histogram_or_plot_window(win):          # :512
                break
        if win is None:                                       # :513
            return
        imp = win.get_image_plus()                            # :514
        if imp is not None:                                   # :515
            # `imp.getID()` — the field, as `get_id_list` reads it; this port's `ImagePlus`
            # has no accessor over it and `getID()` is one line in ij1.
            IJ.select_window(imp.id)                          # :516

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

    # -- WindowManager.getImageCount, WindowManager.java:133-139 ----------
    @property
    def images(self):
        return tuple(self._images)

    def get_image_count(self):
        """`getImageCount()`, `WindowManager.java:133-139` — **three sources, not one.**

            int count = imageList.size();
            count += Interpreter.getBatchModeImageCount();
            if (count==0 && getCurrentImage()!=null) count = 1;
            return count;

        The first two are the window list and the batch table; the third is the one that
        catches a `setTempCurrentImage` nobody has shown and nobody has registered, which
        is how a `jjs` reference or a headless plugin puts an image in front of ij1. So
        *no images open* here means no windows **and** no batch images **and** no temp
        current image, and `len(images)` answers a narrower question.

        **This was `len(self._images)` at two call sites until
        [#612](https://github.com/aseeber/PyFiji/issues/612) measured the difference.**
        `get_image` one method down tests it before the batch lookup, so reading only the
        window list made every batch image unreachable by id — `selectWindow("ramp")`
        inside `setBatchMode(true)` found nothing and errored. The reading that said
        otherwise was taken off `:240` alone, without opening `getImageCount`, and
        `docs/wayfinder/macro-reference.tsv`'s `builtin:selectwindow_batch` is what
        caught it: ij1 answered with the 256x32 ramp and this port with the 256x48 sheet
        it had never left.
        """
        from pyfiji.ij1.interpreter import Interpreter

        count = len(self._images)                             # :134
        count += Interpreter.get_batch_mode_image_count()     # :135
        if count == 0 and self.current_image is not None:     # :136
            count = 1                                         # :137
        return count                                          # :138

    def add_image(self, imp):
        if imp not in self._images:
            self._images.append(imp)

    # -- the ID pair, WindowManager.java:160-179 and :237-258 ---------------
    def get_id_list(self):
        """`getIDList()`, `:160-179` — ij1's own *"Returns a list of the IDs of open
        images. Returns null if no image windows are open."*

        **None and not an empty list**, which is the whole of this method's interface:
        every one of its nine callers in ij1 tests for null first, and
        `Analyzer.doSetDialog` is one of them (`Analyzer.java:153`) — a *"Redirect to:"*
        choice with the single entry `None` is what a null buys.

        ~~*"`Interpreter.getBatchModeImageIDs()` (`:162`) is the second half of the list
        and is a **named absence**: `macro.is_batch_mode` exists but PyFiji has no
        interpreter holding undisplayed images, so the batch half is empty and the sum is
        `nWindows`."*~~ — **built by
        [#612](https://github.com/aseeber/PyFiji/issues/612)**. The batch half is
        concatenated **after** the window half (`:172-173`), which is a fact two callers
        depend on: `IJ.selectWindow(String)` walks this list in order, so a window beats a
        batch image of the same title, and `getNthImageID` indexes it, so `nImages`
        numbering puts hidden images last.

        **The sum is what can be zero, not either half** (`:164-165`), so a macro holding
        two batch images and no windows gets a list rather than `null`. `get_image` one
        method down agrees, because **its** emptiness test is `getImageCount()`, which
        counts the batch table too — see that method.

        Built for [#327](https://github.com/aseeber/PyFiji/issues/327), so that
        `Analyze > Set Measurements...` refuses on a widget rather than on a list.
        """
        from pyfiji.ij1.interpreter import Interpreter

        batch_images = Interpreter.get_batch_mode_image_ids()  # :162
        if not self._images and not batch_images:             # :164-165
            return None
        return ([imp.id for imp in self._images]              # :166-170
                + list(batch_images))                         # :171-173

    def get_image(self, image_id):
        """`getImage(int)`, `:237-258` — ij1's own *"For IDs less than zero, returns the
        ImagePlus with the specified ID. ... For IDs greater than zero, returns the Nth
        ImagePlus. Returns null if the ID is zero."*

        **One argument, two meanings, decided by its sign** (`:238-239`), and the sign is
        not a flag anybody passes deliberately: every `ImagePlus` ID is negative
        (`ImagePlus.java:166-168`, `ID = --currentID`), so a positive number can only have
        come from a caller counting from one. `Analyzer.doSetDialog` passes
        `redirectTarget`, which is 0 until the dialog sets it — and 0 is the third meaning,
        *nothing*.

        ~~*"`Interpreter.getBatchModeImage` (`:242`) is the same named absence
        `get_id_list` has."*~~ — **built by
        [#612](https://github.com/aseeber/PyFiji/issues/612)**, and it sits **below**
        `:240`'s emptiness test, which is why that test had to become
        `get_image_count()`: it was `len(self._images)` here, and with the batch table in
        place a `setBatchMode(true)` macro's own images were ids `get_id_list` returned
        and this method answered `None` for. `getImageCount` counts the batch table and
        the temp current image as well — so the order is safe in ij1 and was not here
        until the count agreed.

        The `getCurrentImage()` fallback at `:254-256` is transcribed: an image whose
        window has gone but which is still current answers here, which is how a redirect
        target survives its own window.
        """
        from pyfiji.ij1.interpreter import Interpreter

        if image_id > 0:                                      # :238-239
            image_id = self.get_nth_image_id(image_id)
        if image_id == 0 or self.get_image_count() == 0:      # :240-241
            return None
        imp2 = Interpreter.get_batch_mode_image(image_id)     # :242
        if imp2 is not None:                                  # :243-244
            return imp2
        imp = None
        for imp2 in self._images:                             # :246-253
            if image_id == imp2.id:
                imp = imp2
                break
        imp2 = self.current_image                             # :254
        if imp is None and imp2 is not None and imp2.id == image_id:   # :255-256
            return imp2
        return imp                                            # :257

    def get_image_by_title(self, title):
        """`getImage(String)`, `:282-291` — the *other* `getImage`, by title.

            int[] wList = getIDList();
            if (wList==null) return null;
            for (int i=0; i<wList.length; i++) {
                ImagePlus imp = getImage(wList[i]);
                if (imp!=null && imp.getTitle().equals(title)) return imp;
            }
            return null;

        **A separate name because Python has no overloading and the two arguments mean
        different things**, not because ij1 draws a distinction: an id is a negative int and
        a title is a string, so a type test inside `get_image` would work and would put a
        branch in front of a method nine callers reach with an id. `get_unique_name` above
        takes the other route — two arities of one name — because there the second form
        *extends* the first rather than replacing its lookup.

        **It walks `getIDList` and therefore skips nothing `is_duplicate_name` skips**: both
        answer over shown images only. The difference is what they return, and
        `FFTMath.showDialog:59` needs the image rather than the fact — it asks whether
        `Result` is taken so that it can ask `getUniqueName` for the next free name.

        First caller: `ij1/fft_math.py` ([#352](https://github.com/aseeber/PyFiji/issues/352)).
        """
        w_list = self.get_id_list()                           # :283
        if w_list is None:                                    # :284
            return None
        for image_id in w_list:                               # :285-289
            imp = self.get_image(image_id)                    # :286
            if imp is not None and imp.title == title:        # :287-288
                return imp
        return None                                           # :290

    def get_nth_image_id(self, n):
        """`getNthImageID(int)`, `:262-278` — ij1's own *"Returns zero if n<=0 or n greater
        than the number of open image windows."*

        One-based, and the zero it returns for a bad index is what `get_image` above reads
        as *nothing* rather than as an error.

        **Two arms, and they stopped agreeing when the batch table arrived.** `:264-269`
        walks `getIDList()` and `:270-277` walks the window list; while no interpreter
        held undisplayed images the two lists were the same list and the arm PyFiji took
        was `:271-276`. [#612](https://github.com/aseeber/PyFiji/issues/612) built the
        other, and the difference is exactly the batch images `getIDList` appends — so
        inside `setBatchMode(true)`, `nImages` and `selectImage(n)` count the macro's
        hidden images and outside it they cannot.

        **`:266`'s `n>list.length` dereferences `list` without a null test**, where the
        window arm's `:271` reads a `Vector` that is never null. `getIDList` returns null
        exactly when there are no images at all, and `n<=0` has already returned — so a
        `selectImage(1)` with nothing open is a `NullPointerException` in 1.54p's batch
        arm and a quiet zero in its window arm. Transcribed as ij1 has it, which here
        means letting the `None` reach the comparison.
        """
        from pyfiji.ij1.interpreter import Interpreter

        if n <= 0:                                            # :263
            return 0
        if Interpreter.is_batch_mode():                       # :264
            listing = self.get_id_list()                      # :265
            if n > len(listing):                              # :266 — see the docstring
                return 0                                      # :267
            return listing[n - 1]                             # :269
        if n > len(self._images):                             # :271
            return 0
        return self._images[n - 1].id                         # :272-274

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

    # -- the non-image list, WindowManager.java:20,208-218,294-303,394-398 ---
    def add_window(self, win):
        """`addWindow(Window)`, WindowManager.java:294-303 — the **else** arm only.

            if (win==null) return;
            else if (win instanceof ImageWindow) addImageWindow((ImageWindow)win);
            else { Menus.insertWindowMenuItem(win); nonImageList.add(win); }

        The `ImageWindow` arm is `set_current_image`'s branch, which this class already
        collapses into one method — see there. What is here is the other one, and it has
        **two statements where PyFiji builds one**: `Menus.insertWindowMenuItem` (`:300`)
        gives the window a row in the `Window` menu, and PyFiji's menu tree is walked once
        at build time by `ui/main_window._build_menus` — the same moment
        [#306](https://github.com/aseeber/PyFiji/issues/306) named as what
        `Plugins ▸ Shortcuts ▸ Add Shortcut...` waits on, arriving here from the other
        direction. So a registered window is reachable by `Window ▸ Show All` and does not
        yet get a row of its own.

        Built for [#326](https://github.com/aseeber/PyFiji/issues/326):
        `WindowOrganizer.showAll` walks `getAllNonImageWindows()` between the image windows
        and the main window (`WindowOrganizer.java:180-184`), and with no list that middle
        loop would have been a silence rather than a walk.

        **What a registered window has to be.** ij1 requires a `java.awt.Window` and casts to
        `Frame` or `Dialog` to ask its title; the protocol here is one method, `get_title()`,
        and `get_non_image_titles`, `get_window` and `get_frame` below are its three readers.
        `window_manager.to_front` adds `to_front()` for the same reason and by the same rule:
        `ij1/` names the method and `ui/` supplies it, so nothing in this file knows what a
        widget is. `ui/plug_in_frame.PlugInFrame` carries both, which is what
        [#406](https://github.com/aseeber/PyFiji/issues/406) built.

        **`ij.plugin.CommandFinder` was the one caller PyFiji had** until #406, and it
        registers from inside `setVisible` rather than from its constructor
        (`CommandFinder.java:476-481`) — which is why `ui/command_finder.py` calls this on
        show and not on build. A `PlugInFrame` subclass is the other convention and the
        commoner one: `LineWidthAdjuster.java:35` calls `WindowManager.addWindow(this)` from
        the constructor, forty-four lines before its `show()`. The two are not a choice
        somebody made twice — they are two classes' own code, and this method is indifferent.
        """
        if win is None:                                       # :295
            return
        if win not in self._non_image:                        # `Vector.add`, :301
            self._non_image.append(win)
        # `:299`'s `else` is the arm this method is; `:296-297`'s `ImageWindow` arm is
        # `set_current_image`'s, and an `ImagePlus`'s window never arrives here.

    def remove_window(self, win):
        """`removeWindow(Window)`, WindowManager.java:390-404 — the registry half of its else.

            int index = nonImageList.indexOf(win);
            ImageJ ij = IJ.getInstance();
            if (index>=0) {
                Menus.removeWindowMenuItem(index);
                nonImageList.removeElement(win);
            }
            if (win!=null && win==frontTable) ...

        The `Menus` call at `:397` is the counterpart of `add_window`'s `:300` and is absent
        for the same reason. `:394`'s `indexOf` is what `:396` tests, so a window that never
        registered is a quiet no-op — which is the arm `ui/command_finder`'s `hideEvent` takes
        whenever a finder is hidden twice.

        Not transcribed: `:400-401`'s `frontTable` clear, which is `WindowManager`'s
        front-window search — this class's docstring names it as absent and it has no reader
        here. `remove_image` above is the image half and is a different method in ij1 as well
        as here; `:391-392`'s `ImageWindow` arm is what routes to it.

        **`:403`'s `setWindow(null)` came due at
        [#501](https://github.com/aseeber/PyFiji/issues/501)** and was ~~*"the same absence
        one field over"*~~ until then. `Commands.close` is `frontWindow`'s first reader in
        this port — `WindowManager.getActiveWindow()` at `Commands.java:81` — and it picks an
        arm of a five-way ladder from it. Without this line a `Results` window that had been
        closed would still be the front window, and the next `File ▸ Close` would take the
        `TextWindow` arm and close it a second time instead of closing an image. The line is
        **outside** ij1's `if (index>=0)`, so it fires even for a window that never
        registered; `ImageWindow.close` reaches the same statement down the other arm and
        calls `set_window(None)` for itself.
        """
        if win in self._non_image:                            # :394, :396
            self._non_image.remove(win)                       # :398
        self.set_window(None)                                 # :403

    def get_all_non_image_windows(self):
        """`getAllNonImageWindows()`, WindowManager.java:208-218 — the registered windows.

        ij1 walks the `Vector` into an `ArrayList` (`:210-214`) and copies that into an array
        (`:215-217`); a tuple is both steps. **Its one filter is `win instanceof Window`**, and
        it is inert here for the reason ij1 needs it there: the field is declared as a raw
        `Vector` (`:20`) so Java cannot promise its members are `Window`s, and `add_window`
        above is the only thing that puts anything in. **It is a list and not a set**, which
        #172 measured rather than assumed:
        two `Control Panel...` invocations leave two showing frames, because
        `ControlPanel.java:715` builds a new one per call — see
        `docs/wayfinder/the-window-census.md` §3.

        Never `None`, where `get_id_list` is: ij1 returns a zero-length array here and its
        one caller in `WindowOrganizer` still tests for null (`:181`), which is a guard
        against a method that cannot take the branch.
        """
        return tuple(self._non_image)                         # :209-217

    def get_image_titles(self):
        """`getImageTitles()`, `WindowManager.java:181-192` — the image half of the pair
        `get_non_image_titles` below is the other side of.

            int[] list = getIDList();
            if (list==null) return new String[0];
            String[] titles = new String[list.length];
            for (int i=0; i<list.length; i++) {
                ImagePlus img = getImage(list[i]);
                titles[i] = img.getTitle();
            }

        **`img.getTitle()` is dereferenced with no null test** (`:189`), where
        `getNonImageTitles` has nothing that can be null. It is safe because every id
        `getIDList` produces is one `getImage` resolves — the batch half of the first is
        the batch half of the second — and it is safe *only* because `getImageCount`
        counts both lists; a port that made those two disagree would get a
        `NullPointerException` here rather than a wrong title. Transcribed as ij1 has it,
        which here means letting a `None` reach the attribute if they ever do.

        Built for [#612](https://github.com/aseeber/PyFiji/issues/612), whose
        `getList("image.titles")` arm is the only caller the macro language has.
        """
        listing = self.get_id_list()                          # :183
        if listing is None:                                   # :184
            return ()                                         # :185
        return tuple(self.get_image(i).title for i in listing)   # :187-190

    def get_non_image_titles(self):
        """`getNonImageTitles()`, WindowManager.java:219-230 — **the reference's `wins=` term,
        spelled by ij1 itself.**

        Every `wins=` cell in `docs/wayfinder/command-effects.tsv` is this array joined by
        `|`: `tools/command_effects.js` calls it before a row and after it, and the difference
        is what a row is recorded as having opened. So this is not a convenience over
        `get_all_non_image_windows` above — it is the one method whose output a committed cell
        is literally made of, which is why `Image ▸ Adjust ▸ Line Width... ` can be graded
        against `wins=Results|Line Width` (`:162`) with no screen involved.

        **Order is the list's**, not sorted: ij1 walks the `Vector` in registration order and
        so does the reference, which is what makes `Results|Line Width` a stronger statement
        than a set would be — the Results table was registered first.

        `win instanceof Frame ? getTitle() : getTitle()` (`:224`) is one call written twice
        because Java needs the cast; `get_title()` is the protocol member a registered window
        carries here — see `add_window`.
        """
        return tuple(win.get_title() for win in self._non_image)   # :221-228

    # -- the front window, WindowManager.java:22,154-156,436-451 ------------
    def set_window(self, win):
        """`setWindow(Window)`, WindowManager.java:435-441 — *"The specified Window becomes
        the front window."*

            frontWindow = win;
            if (win instanceof Frame)
                frontFrame = (Frame)win;

        Two statements collapsed into one field; see `_front_window` for why the pair exists
        in Java and not here.

        **The `Frame` overload (`:443-451`) is a different method and its extra arm is a named
        absence.** It keeps `frontTable` pointing at the last `TextWindow` that was neither an
        `Editor` nor the Log, which is how `Analyze ▸ Summarize` finds a results table to
        append to. `ij.text.TextWindow` arrived with
        [#483](https://github.com/aseeber/PyFiji/issues/483) — `ui/text_window.py` — so a
        window that **could** satisfy that test now exists, and the arm is still not built:
        `frontTable` has no reader here, because `Analyze ▸ Summarize` is not a row this port
        answers and `ij1/results_table.py:1179` still refuses the window that would hold the
        table. The overload stays a second method rather than a branch in this one, exactly as
        ij1 has them, and it is the method that ticket writes.

        Two writers as of #483, where there was one: a `PlugInFrame`'s activation and
        focus-gained paths (`PlugInFrame.java:45-51`), and
        `ui/text_window.TextWindow.changeEvent`, which is `TextWindow.java:292-293` and
        carries a guard `PlugInFrame` has not got — **a window titled `Log` never becomes the
        front window**. Nothing in this port builds one, so the guard is dormant and is
        transcribed because `TextWriter.saveText:18` is the reader that would see it.
        """
        self._front_window = win                              # :437-440

    @property
    def front_window(self):
        """`getFrontWindow()`, WindowManager.java:153-156 — `return frontFrame`.

        A property rather than a method for `current_image`'s reason: it reads a field and
        answers a question, and the module docstring's arrangement is that such a read looks
        like an attribute. ~~*"Nothing in this port reads it yet"*~~ — `get_active_window`
        below is the same field under ij1's other accessor and
        [#501](https://github.com/aseeber/PyFiji/issues/501) gave *that* one a reader. This
        one still has none, and the two are separate methods in ij1 for a reason Python does
        not have: `getFrontWindow` is declared to return a `Frame` and `getActiveWindow` a
        `Window`, which is the same split `_front_window` collapses.
        """
        return self._front_window                             # :155

    def get_active_window(self):
        """`getActiveWindow()`, WindowManager.java:141-144 — `return frontWindow`.

        **`Commands.close` is its one reader in ij1 and its one reader here**
        (`Commands.java:81`), and what it reads it for is to pick between five arms — so this
        is the field's first consumer since #406 put a writer on it.

        A method and not a property, unlike `front_window` above, because that is how the
        pair reads at the two call sites: ij1 declares one `getFrontWindow()` returning a
        `Frame` and one `getActiveWindow()` returning a `Window`, and collapsing both to one
        attribute would lose the fact that `Commands.close` is asking the *wider* question —
        it goes on to test the answer against `PlugInDialog`, which is not a `Frame` at all.
        """
        return self._front_window                             # :143

    # -- lookup by title, WindowManager.java:524-550 ------------------------
    def get_window(self, title):
        """`getWindow(String)`, WindowManager.java:524-535 — ij1's own *"Returns the window (a
        Frame or a Dialog) with the specified title, or null if a window with that title is
        not found."*

        The `nonImageList` walk is here. **`getImageWindow(title)`'s fallback (`:534`) is
        not**, and it is a named absence rather than a silent one: ij1 ends by searching the
        open images for one whose title matches and returning *its* window, so asking this
        method for `"blobs.gif"` answers with an `ImageWindow`. `ImagePlus.win` is held
        opaquely here (`image_plus.py:739`) and `WindowManagerState` keeps images rather than
        image windows — the class docstring's first sentence — so there is no object to
        return. A caller asking for an image by title has `get_image` and the ID list;
        a caller asking for *this* — a non-image window by its title — is what the method is
        for and what `PlugInFrame` populates.

        First match wins, and duplicates are reachable: #172 measured two `Control Panel...`
        windows, so this answers with the older of the two.
        """
        for win in self._non_image:                           # :526-533
            if title == win.get_title():
                return win
        return None                                           # `:534`'s image fallback: see above

    def get_frame(self, title):
        """`getFrame(String)`, WindowManager.java:536-550 — marked *"Obsolete; replaced by
        getWindow()"* in ij1 and **kept anyway, because the two do not agree**.

        Same walk, same first-match rule, and then three lines that are the reason this is not
        an alias:

            Frame frame = getImageWindow(title);
            if (frame==null) {
                Window win = getWindow(title);
                if (win!=null)
                    frame = new Frame("Proxy");
            }
            return frame;

        A caller that names a `Dialog` gets back **a brand-new empty `Frame` titled
        "Proxy"** — not the dialog, not null. That is ij1 keeping a method's declared return
        type honest at the cost of answering with an object that is not the window asked for,
        and a macro calling `getFrame` on a dialog gets a window it can neither read nor
        close.

        **That sentence used to continue *"PyFiji reaches neither arm... every member of
        `_non_image` is a top-level frame (nothing here registers a dialog — `ui/generic_dialog`
        is modal and unregistered), so the walk either finds the window or there is nothing to
        proxy for"*, and [#499](https://github.com/aseeber/PyFiji/issues/499) is the ticket that
        registers one.** `ui/plug_in_dialog.PlugInDialog` is a `java.awt.Dialog`, and
        `ColorPicker.java:32`'s `WindowManager.addWindow(this)` puts it in `_non_image` — so
        the list's members are no longer all frames and `:539`'s ternary is a live test with
        two answers rather than a cast that always succeeds.

        The walk therefore **skips** a registered dialog, which is the half of ij1's method
        that is reproducible: `win instanceof Frame ? getTitle() : null` (`:540`) compares the
        caller's title against `null` for every dialog in the list, and `null.equals` is never
        reached because `title.equals(null)` is false. `is_frame` is that test.

        What is still not reproduced is the **proxy** (`:544-549`), and it is now a refusal
        instead of an unreachable arm: a caller naming a registered dialog is answered by ij1
        with a brand-new empty `Frame("Proxy")`, an object PyFiji has no class for and no
        reader that could use one. Every caller in this tree asks for `"Results"`
        (`ij.py:1105`, `measurements_writer.py:185`, `results_table.py:1265`), which is a
        `ui/text_window.TextWindow` and therefore a frame, so the refusal below is reachable
        only from a test or from a row nobody has written — which is exactly the state #406
        left `PlugInFrame`'s registration in, and the reason to raise rather than return
        `None` is that `None` is `getFrame`'s answer for *no such window* and this is the
        answer for *a window that is not a frame*.

        `getImageWindow` (`:544`) is the same absence `get_window` above names, and it is
        checked **before** the proxy in ij1 — so the refusal is placed where it is, below the
        walk and below a title that no non-image window claimed.
        """
        for win in self._non_image:                           # :538-543
            if is_frame(win) and title == win.get_title():    # :540, the instanceof ternary
                return win
        # `:544` — `getImageWindow(title)`, which `get_window` above names as absent.
        if self.get_window(title) is not None:                # :546-547
            raise shortfall.NotTranscribed(                   # :548
                f"PyFiji has no java.awt.Frame to stand in for the registered dialog "
                f"{title!r}: WindowManager.getFrame:548 answers a caller that named a "
                f"Dialog with a brand-new empty Frame(\"Proxy\"), and there is no class "
                f"here for an empty frame and no reader that could do anything with one")
        return None                                           # `:549`, frame still null

    # -- the application's own teardown, WindowManager.java:452-497 ---------
    def close_all_windows(self):
        """`closeAllWindows()`, WindowManager.java:452-492 — ij1's own *"Closes all windows.
        Stops and returns false if an image or Editor 'save changes' dialog is canceled."*

        **A method and not a module function, where `commands.close_all` is the other way
        round.** ij1 declares both `public static`, so the distinction cannot come from
        there; the rule this file already follows is `to_front`'s — a static that touches
        neither list is a function, and one that walks both of them is a method. This one
        walks both.

        **Its one caller in this port is `ImageJ.run:857`** ([#630](https://github.com/aseeber/PyFiji/issues/630)),
        and that single fact decides two of its arms. `imagej.quitting()` is true at every
        reachable call, so `:477-479`'s early return always fires and `:480-490` — the second
        pass over the non-image windows — is **unreachable rather than unbuilt**, which is
        `image_window.raise_save_prompt`'s arrangement and why the refusal is placed there
        rather than this method returning quietly.

        **`:453`'s `synchronized` has no counterpart and is not a silent drop.** It locks the
        `WindowManager` class object, and the only other thing in ij1 that takes that lock is
        this method — `grep -n "synchronized" WindowManager.java` finds it on this
        declaration alone — so the monitor serialises concurrent quits against each other and
        against nothing else. Two quits at once needs two `Quit` threads, which needs two
        clicks inside ten milliseconds.

        **The image half reads the `ImagePlus` where ij1 reads the `ImageWindow`**, which is
        this class's standing arrangement: `imageList` holds windows there and `_images`
        holds images here, with `ImagePlus.win` as ij1's own bijection between them
        (`#613`'s finding, recorded in this class's docstring). So `imageList.get(0).close()`
        is `imp.win.close()`, and the arm ij1 cannot have — an image registered with no
        window, which is every image a headless suite shows — takes `ImagePlus.close`'s own
        `win==null` branch. Both leave the list, which is what makes `:455`'s `while`
        terminate.

        **`Prefs.closingAll` (`:454`, `:457`, `:463`) is the named absence
        `commands.close_all` already argues**, and the argument carries over without change:
        its one reader is `removeImageWindow:420`, and `remove_image` above takes neither of
        the branches that flag picks between.

        **`:471`'s `fileChanged()` is asked *after* `close()` and that is not a slip.**
        `Editor.close:1293-1302` is the save prompt, and a Cancel there returns early leaving
        `changes` true — so the field is how a cancelled editor close reports itself, exactly
        as a `false` return is how a cancelled image close does. `ui/editor.py:932-939`
        records that the arm is skipped here by ij1's own condition: the `TextListener` that
        would set `changes` is not built, so no editor this port opens can stop a quit.
        """
        from pyfiji.ij1 import editor, frame_commands, imagej
        from pyfiji.ij1.ij import IJ

        # `:454` — `Prefs.closingAll = true`. See the docstring.
        while self._images:                                   # :455
            imp = self._images[0]
            if imp.win is not None:                           # the imageList element
                if not imp.win.close():                       # :456
                    # `:457` — `Prefs.closingAll = false`.
                    return False                              # :458
            else:
                imp.close()                                   # the win==null arm
            if not imagej.quitting_via_macro():               # :460
                IJ.wait(100)                                  # :461
        # `:463` — `Prefs.closingAll = false`.
        non_images = self.get_all_non_image_windows()         # :464
        for frame in non_images:                              # :465-466
            if frame is frame_commands.instance:              # :467, `instanceof Commands`
                frame.close()                                 # :468
            elif editor.is_editor(frame):                     # :469
                frame.close()                                 # :470
                if frame.file_changed():                      # :471
                    return False                              # :472
                if not imagej.quitting_via_macro():           # :473
                    IJ.wait(100)                              # :474
        if imagej.quitting():                                 # :477-478
            return True                                       # :479
        # `:477`'s `ij!=null` and `:478`'s `IJ.getApplet()==null` are the two conjuncts this
        # line drops, and both are arguments rather than omissions. The first is the reading
        # `imagej.has_application` answers, and it cannot disagree with `quitting()` here:
        # the flag is written only by `imagej.run`, which only `imagej.quit` starts, which
        # only `Commands.java:44`'s `ij!=null` guard reaches. The second has no counterpart
        # at all — PyFiji has no applet, so `IJ.getApplet()` is null by construction.
        return _refuse_second_pass()                          # :480-490

    def reset(self):
        """Not ij1's — there is no way to empty ij1's window list, because
        quitting the application is how ij1 does it. Tests need one."""
        self._images.clear()
        self._current = None
        self._temp.clear()
        self._non_image.clear()
        self._front_window = None
        self._activations.clear()


def _refuse_second_pass():
    """`closeAllWindows`' `:480-490`, the second pass over the non-image windows — **a `def`
    that is an address**, which is `image_window.raise_save_prompt`'s arrangement and its
    reason.

        for (int i=0; i<nonImages.length; i++) {
            Frame frame = nonImages[i];
            if ((frame instanceof PlugInFrame) && !(frame instanceof Editor))
                ((PlugInFrame)frame).close();
            else if (frame instanceof TextWindow)
                ((TextWindow)frame).close();
            else
                frame.dispose();
        }

    A function rather than a `raise` at the end of the method, for the reason that arm has
    and one more. The reason it shares: the refusal is an *arm* and not a method, so giving
    it a name is what lets it say which arm it is at the arm's own granularity — and it is
    then a whole-body refusal, the granularity `claim_audit.refusing_functions` answers at
    and `port_barrier.WHOLE_BODY_REFUSALS` counts.

    The reason it does not share is that the method above it **returns** on every reachable
    path, and a trailing `raise` made `tools/silent_arms.py` read it as a scope where *every*
    path raises — `_always_raises` walks top-level statements and an `ast.If` with no `else`
    is not one of the forms it models, so `if imagej.quitting(): return True` is invisible to
    it. That predicate is the strong half of a deliberately-pinned pair and #195 measured its
    population empty; joining it here would have been a false member and would have put the
    `Prefs.closingAll` sentence in that docstring under a *refusal* it is not under. Moving
    the raise one frame down is the same repair #622 made for `lut_viewer`, made for a
    different instrument.

    Unreachable from every caller this port has: `imagej.run:857` is the one, and
    `imagej.quitting()` is true at it, so `:477-479` returns first.
    """
    raise shortfall.NotTranscribed(
        "WindowManager.closeAllWindows:480-490, the second pass over the non-image windows: "
        "a PlugInFrame that is not an Editor is closed, a TextWindow is closed, and anything "
        "else is disposed. Unreachable from every caller this port has, because :477-479 "
        "returns first whenever ImageJ.quit started the close and ImageJ.quit is the only "
        "thing that calls this method")


def to_front(win):
    """`WindowManager.toFront(Window)`, WindowManager.java:640-645 — un-iconify, then raise.

        if (window==null) return;
        if (window instanceof Frame && ((Frame)window).getState()==Frame.ICONIFIED)
            ((Frame)window).setState(Frame.NORMAL);
        window.toFront();

    **A module function and not a method**, because ij1's is static and takes the window
    rather than reading the manager's state — it touches neither `imageList` nor
    `nonImageList`, so putting it on `WindowManagerState` would imply a relationship it
    does not have. `WindowOrganizer.showAll` is its only caller here (`:176`, `:183`).

    ij1 has two overloads (`:633-638` for `Frame`, `:640-645` for `Window`) and they differ
    only in the cast Java needs; Python needs neither, so this is both.

    **`:642-643`'s un-iconify is inside `to_front` and not here**, and the reason is a read
    rather than a preference. The guard is `getState()==Frame.ICONIFIED` — a question about
    a state the *window manager* changes without telling anyone, so only the object holding
    the toolkit can answer it, and only on the thread that owns the widget. The protocol
    carries the write (`set_extended_state`) and not the read, so the two-line sequence
    lives at the one end that can take it: `ui/image_window.ImageWindow.to_front` restores a
    minimised window inside its marshalled slot, and `image_window.ImageWindow.to_front` has
    no screen to be minimised on. Splitting it the other way would need a `get_extended_state`
    every implementation would have to mirror and nothing would keep true.
    """
    if win is None:                                           # :641
        return
    win.to_front()                                            # :642-644


def is_frame(win):
    """`win instanceof Frame`, WindowManager.java:540 — as a protocol test.

    [#499](https://github.com/aseeber/PyFiji/issues/499). `getNonImageTitles` (`:219-230`) and
    `getWindow` (`:524-535`) ask a registered window for its title through a ternary that
    handles both AWT top-level classes — `win instanceof Frame ? ((Frame)win).getTitle() :
    ((Dialog)win).getTitle()` — so for them the distinction is a cast and nothing else, and
    `get_title()` answers both. **`getFrame` (`:536-550`) is the one reader for which it is a
    branch**: its ternary's else is `null`, so a registered `Dialog` can never match the title
    it was asked for and falls through to the `Frame("Proxy")` arm instead.

    Until this ticket the test had one answer, because `_non_image` held nothing but frames —
    `get_frame` said so in as many words and the sentence is quoted there with the ticket that
    ended it. `ui/plug_in_dialog.PlugInDialog` is the class that ends it.

    **A `getattr` with a default rather than an `isinstance`**, for `text_window.is_text_window`'s
    reason: `ij1/` does not import `ui/` (ADR 0009), so the test is a protocol member and not a
    type. It reads a *class attribute* where `is_text_window` probes for a callable, because
    this question is about what a window **is** and not about what it can do — there is no
    method whose presence would be the answer — and the default is `False` so that every window
    class already in the tree stays a frame without having to say so. That is also ij1's
    asymmetry: `Frame` is the common case and `Dialog` is the one `getFrame` has to notice.
    """
    return not getattr(win, "IS_AWT_DIALOG", False)            # :540


def is_histogram_or_plot_window(win):
    """`win instanceof HistogramWindow || win instanceof PlotWindow`, WindowManager.java:512.

    [#613](https://github.com/aseeber/PyFiji/issues/613). `putBehind`'s skip, and the only
    place in `WindowManager.java` that asks an image window what *kind* of image window it
    is. The two classes are **siblings** and not a chain — `docs/wayfinder/ij1-1.54p-classes
    .tsv:44` and `:71` both give `ij.gui.ImageWindow` as the superclass — so ij1's disjunction
    is a disjunction and not a shortened test, and this function is named after both of them
    rather than after whatever they have in common, because what they have in common is a
    reading and the disjunction is the statement.

    **A `getattr` with a default rather than an `isinstance`, for `is_frame`'s reason**:
    `ij1/` does not import `ui/` (ADR 0009), and the object reached at `:510` is whatever
    `image_plus.show_listener` returned — `ui/histogram_window.HistogramWindow` on the one
    path in this tree that produces either class. So the test is a class attribute, the
    default is `False` so that every window already here stays walkable without saying so,
    and `ui/histogram_window` is its one writer.

    **`ij.gui.PlotWindow` has no counterpart in this port at all**, which is why the
    attribute is named for the disjunction rather than one class per flag: `ij1/plot_window
    .PlotWindow` is the plot's arithmetic and nothing shows it, so the second disjunct has
    no writer and cannot have one until a `ui/plot_window` exists. A second attribute with
    no writer would read as coverage; one attribute that both classes will set reads as the
    test ij1 wrote.

    So today this answers `True` for exactly one class and `False` for everything else, and
    the skip is **reachable**: `Analyze ▸ Histogram` leaves a `HistogramWindow` in the image
    list like any other image, and `Put Behind` walking past it is ij1's behaviour.
    """
    return bool(getattr(win, "IS_HISTOGRAM_OR_PLOT_WINDOW", False))   # :512


#: The module-level instance. See `ij.py`'s docstring.
WindowManager = WindowManagerState()
