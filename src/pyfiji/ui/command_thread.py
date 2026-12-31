"""SCAFFOLDING — the hop from a command's worker thread to Qt's GUI thread.

Since #32 a menu command runs on its own `threading.Thread`
(`ij1/executer.py`), so every notification a command sends — status text, a log
line, progress, a beep, a repaint, the stack sliders greying — is raised on that
thread. **ij1 needs none of this.** `ImageJ.showStatus` is a bare
`statusLine.setText` (`ImageJ.java:312-314`) called straight from the worker, and
AWT tolerates it. Qt does not tolerate it, so the difference is real rather than a
translation, and ADR 0009 put the hop *here* rather than in `ij1/`: the
transcription calls its listeners synchronously exactly as ij1 does, and what `ui/`
installs is what marshals.

**The connections are `AutoConnection` on purpose.** Qt delivers a same-thread
emit directly and a cross-thread emit through the receiver's event queue, which is
precisely the semantics wanted: a synchronous `executer.run` — a test, or a future
macro — still sees its effects immediately, while a threaded `do_command` gets them
queued. Forcing `QueuedConnection` would defer the synchronous case too, and
`open_image`'s check-mark update happens on that path.

**The throttle stays on the worker's side of the hop, where ij1 has it.**
`ProgressBar.show` drops any call inside 90 ms of the last (`ProgressBar.java:104`),
and a filter reporting progress per row calls it thousands of times. Deciding that
on the GUI thread would mean posting thousands of events to discard them; deciding
it before the emit posts twenty. So `_progress` below runs the state machine on the
calling thread — it touches plain Python and no widget — and emits only when ij1
would have repainted.
"""
from PySide6.QtCore import QObject, QThread, Signal

from pyfiji.ij1 import progress_bar
from pyfiji.ij1.ij import IJ


class Marshal(QObject):
    """One object per application, holding a signal per seam.

    Not a transcription of anything. Its shape is the seam list: what `ij1/` can
    tell the outside world.
    """

    status = Signal(str)
    log = Signal(str)
    progress = Signal(object)       # float, or None for "no bar at all"
    beep = Signal()
    repaint = Signal(object)        # the ImagePlus
    sliders_enabled = Signal(object, bool)
    animate = Signal(object, bool)  # StackWindow.setAnimate's repaint half
    #: `(ImagePlus)` — `Window.pack()` and `setBounds`, which `Image ▸ Zoom`'s eight
    #: rows call between one and five times each (#295). A fourth seam beside
    #: `repaint` rather than a use of it, because the two are different calls with
    #: different bodies: `repaint` re-reads the *pixels* after a command changed them
    #: and `geometry` re-lays-out after a command changed the drawn **size**, and a
    #: zoom step changes only the second. Folding them would make every pack rebuild
    #: the `QImage` and every filter's repaint resize the window.
    geometry = Signal(object)
    #: `(GenericDialog, box)` — the first seam that runs *backwards*. Most signals
    #: here tell the UI something and return; this one asks the UI a question and
    #: the emitter waits for the answer. It is the same `AutoConnection` for the
    #: same reason, and that is what makes one emit serve both a threaded
    #: `do_command` and a synchronous `executer.run` — see `ui/generic_dialog.py`,
    #: which owns the waiting and explains why.
    dialog = Signal(object)
    #: `(YesNoCancelDialog, box)` — a backwards seam of `dialog`'s exact shape, and
    #: separate from it for `file_dialog`'s reason: the payload is not a
    #: `GenericDialog`, there is nothing to lay out from a cell list, and the answer
    #: that comes back is one of **three** rather than OK-or-Cancel. `ij.gui
    #: .YesNoCancelDialog` is a raw `java.awt.Dialog` in ij1 too and shares no code
    #: with `GenericDialog` there either
    #: ([#620](https://github.com/aseeber/PyFiji/issues/620)).
    yes_no_cancel = Signal(object)
    #: `(ImagePlus, box)` — the second backwards seam, and the one that showed the
    #: pattern generalises. `ImagePlus.show` has to *make* a Qt window from a
    #: command's own thread and then hand it back, so like `dialog` it emits and
    #: waits; unlike `dialog` there is no person in the loop, only Qt's thread
    #: affinity. `ui/main_window` owns both ends. See ADR 0009.
    show_image = Signal(object)
    #: `(title, directory, file_name, box)` — the third backwards seam, and the one
    #: that most resembles `dialog`: a modal window with a person in it, emitted from
    #: whichever thread `Commands.run` is on. It is separate from `dialog` rather than
    #: folded into it because the payload is not a `GenericDialog` and there is nothing
    #: to lay out: `OpenDialog`'s AWT arm hands the whole widget to the platform
    #: (`OpenDialog.java:172-180`), so what crosses the seam is three strings out and
    #: two back. `ui/open_dialog.py` owns both ends.
    file_dialog = Signal(object)
    #: `(title, directory, fileName, box)` — the *writing* chooser, and a second signal
    #: rather than a mode flag on the one above. `SaveDialog.save` hands the platform a
    #: `FileDialog` constructed with `FileDialog.SAVE` (`SaveDialog.java:192`) where
    #: `OpenDialog.open` constructs the default LOAD one, and Qt's two static convenience
    #: calls are likewise different functions — `getSaveFileName` asks the shell for the
    #: overwrite prompt AWT's SAVE mode asks for, and `getOpenFileName` has none to ask
    #: for. A single slot branching on the box's keys is exactly the shape `dialog` and
    #: `file_dialog` were deliberately not folded into, and this is the third of them.
    #: `ui/save_dialog.py` owns both ends ([#482](https://github.com/aseeber/PyFiji/issues/482)).
    save_file_dialog = Signal(object)
    #: `(title, directory, box)` — the *folder* chooser, and the third rather than a mode on
    #: either of the two above. `ij.io.DirectoryChooser` is a `javax.swing.JFileChooser` in
    #: `DIRECTORIES_ONLY` mode (`DirectoryChooser.java:45`, `:75`) where both of the others
    #: are a `java.awt.FileDialog`, and Qt's three static convenience calls are three
    #: functions — `getExistingDirectory` returns **one string** where `getOpenFileName` and
    #: `getSaveFileName` return a path and a selected filter. **Two strings out and one
    #: back**, which is the narrowest payload of the three and is why there is no file name
    #: in it: a folder chooser has nothing to seed one with.
    #:
    #: It is also the one seam of the three whose window is **not** the one ij1 shows —
    #: `ui/directory_chooser.py` is where that divergence is argued, and it is argued there
    #: rather than here because a `Signal` declaration is not where a fidelity ruling goes.
    #: `ui/directory_chooser.py` owns both ends
    #: ([#561](https://github.com/aseeber/PyFiji/issues/561)).
    directory_dialog = Signal(object)
    #: `(box)` and `(box)` — the fourth and fifth backwards seams, and the first pair that
    #: is not a window at all. `QClipboard` belongs to `QGuiApplication` and is thread-affine
    #: like every other Qt object, so `Edit ▸ Copy to System` and
    #: `File ▸ New ▸ System Clipboard` both hop and wait from whichever thread the command is
    #: on. Two signals rather than one with a direction flag, because the payloads are
    #: opposite — one carries pixels out and the other brings a flavour back — and a single
    #: slot branching on the box's keys would be the shape `dialog` and `file_dialog` were
    #: deliberately not folded into. `ui/clipboard.py` owns both ends and says why the write
    #: is eager and the read is not (#304).
    clipboard_write = Signal(object)
    clipboard_read = Signal(object)
    #: `(box)` — the screen read `ij.plugin.ScreenGrabber`'s two `new Robot()` sites make
    #: ([#599](https://github.com/aseeber/PyFiji/issues/599)). `QScreen` is a `QGuiApplication`
    #: object like `QClipboard` and `grabWindow` composites what the compositor currently has,
    #: so it is thread-affine for the same reason and hops the same way.
    #:
    #: **The one signal here whose far end can raise**, and the box carries the exception back
    #: rather than letting it die on the GUI thread: a DPI-scaled display hands back a pixmap
    #: that is not the size that was asked for, and `ui/screen_grabber` declines that rather
    #: than silently producing an image whose dimensions no cell records. `clipboard_write`'s
    #: `finally` sets the event and swallows nothing because nothing there can fail.
    screen_capture = Signal(object)
    #: `(QWidget)` — `java.awt.Window.toFront()`, for
    #: [#326](https://github.com/aseeber/PyFiji/issues/326)'s four `Window` rows.
    #:
    #: **The payload is the widget and not the `ImagePlus`**, which every other window
    #: signal here carries, and the reason is that this seam has three kinds of emitter:
    #: an image window, the registered non-image windows `WindowManager` holds, and the
    #: main window itself (`WindowOrganizer.java:176,183,185`). Two of those have no
    #: `ImagePlus` to be filtered on, so the filter that `repaint`, `geometry` and
    #: `animate` each run at the far end — `if imp is not self.imp: return` — has nothing
    #: to compare. Sending the target instead means one slot on the main window and no
    #: filter at all, which is what a signal whose emitter already knows its receiver
    #: should look like.
    front = Signal(object)
    #: `(query, box)` — the sixth backwards seam, and the first that opens a top-level
    #: window which is **not** an image ([#321](https://github.com/aseeber/PyFiji/issues/321)).
    #: `ij.plugin.CommandFinder.run` builds `new JFrame("Command Finder")` from whichever
    #: thread `Executer` put it on and keeps it in a static, so like `show_image` it emits
    #: and waits and the answer is the window: `ij1/command_finder.frame` is that static, and
    #: a queued emit would leave it unset for a window of time in which a second click would
    #: build a second finder.
    #:
    #: Separate from `show_image` rather than folded into it for `file_dialog`'s reason: the
    #: payload is a query string and not an `ImagePlus`, and there is no canvas, no
    #: `WindowManager.add_image` and no `install_image` at the far end.
    command_finder = Signal(object)
    #: `(factory, box)` — the seventh backwards seam, and the first that is **about a class
    #: rather than about a window**: `ij.plugin.frame.PlugInFrame` is what 25 of the mechanism
    #: queue's 95 labels stopped at when [#406](https://github.com/aseeber/PyFiji/issues/406)
    #: built it, and every one of them opens its window the same way — `Executer` runs a
    #: constructor on a command's thread and the constructor makes a `java.awt.Frame`.
    #:
    #: So the payload is a **factory**, not a query and not an `ImagePlus`: one slot serves
    #: every `PlugInFrame` subclass, and what varies between them is which class to build.
    #: That is the difference from `command_finder` above, which is otherwise the same shape
    #: — it carries `CommandFinder`'s initial search string because `ij.plugin.CommandFinder`
    #: has one, and it keeps its window in `ui/main_window` because that class rebuilds its
    #: frame per query. A `PlugInFrame` subclass keeps its own window in its own `static`
    #: (`line_width_adjuster.instance`), so there is nothing for the far end to remember.
    #:
    #: Emits and waits, for `show_image`'s and `command_finder`'s shared reason: the answer
    #: **is** the window, and a queued emit would leave the module static unset for a window
    #: of time in which a second click would build a second frame.
    plug_in_frame = Signal(object)
    #: `(QWidget)` — `ImageJ.run:867`'s `dispose()`, the main window being destroyed on the
    #: way out of `File ▸ Quit` ([#630](https://github.com/aseeber/PyFiji/issues/630)).
    #:
    #: **The payload is `front`'s and the waiting is the opposite of every seam above.**
    #: `show_image`, `command_finder` and `plug_in_frame` all emit **and wait**, because the
    #: answer is the window and a queued emit would leave a module static unset. Nothing waits
    #: on this one: ij1's next statement is `System.exit(0)`, which ends the JVM whether or not
    #: the frame has finished disposing, and the `Quit` thread has nothing to read back.
    #:
    #: Queued is also what makes the two callers safe to be the same thread. `imagej.quit`
    #: runs the method on a worker, but `imagej.run` is `public` in ij1 and a test calls it
    #: directly on the GUI thread — an emit-and-wait there would block the thread it is
    #: waiting for. An auto connection is direct in that case and queued in the other, which
    #: is exactly the two behaviours wanted and neither of them a deadlock.
    dispose = Signal(object)
    #: `(callable)` — invoke a small widget/Qt callback on the GUI thread.
    #: Direct when already on the Marshal thread; queued when called from a worker thread
    #: (`Executer`, `ContrastAdjuster`, etc.) so off-thread Qt calls never trigger
    #: `QBasicTimer::start: Timers cannot be started from another thread` or Wayland aborts.
    gui_call = Signal(object)

    def __init__(self):
        super().__init__()
        #: ProgressBar's state, ij1's `ImageJ.progressBar`. See the module
        #: docstring on why this lives on the emitting side.
        self.pbar_state = progress_bar.ProgressBar()
        self.gui_call.connect(self._run_gui_call)

    @staticmethod
    def _run_gui_call(fn):
        fn()

    # -- the ij1 -> Qt direction ------------------------------------------
    def install_ij(self):
        """Point the four `IJ` seams at this object's signals.

        Called once, by the main window. A test that wants none of this simply
        never calls it, and `IJ` keeps recording into its lists.
        """
        IJ.status_listener = self.status.emit
        IJ.log_listener = self.log.emit
        IJ.progress_listener = self._progress
        IJ.beep_listener = self.beep.emit

    def install_image(self, imp):
        """Point an `ImagePlus`'s three seams at this object's signals.

        Per image rather than global, because ij1's are: `repaintWindow` and
        `setSlidersEnabled` both go through the image's own window
        (`ImagePlus.java:1466-1469`, `:216-217`).

        The third is the animation flag's repaint. ij1 needs no seam for it — it sets
        `running2` on the window it is already holding — but `Animator`'s loop reads
        the flag from `ij1/`, so #38 moved the flag to the `ImagePlus` and left the
        repaint here. Marshalled for the same reason the other two are: the animation
        loop runs on a command thread.
        """
        imp.repaint_listener = self.repaint.emit
        imp.sliders_enabled_listener = \
            lambda enabled, i=imp: self.sliders_enabled.emit(i, enabled)
        imp.animate_listener = \
            lambda animating, i=imp: self.animate.emit(i, animating)

    def _progress(self, value):
        """`IJ.showProgress` -> `ProgressBar.show`, then emit if it would repaint.

        `pbar_state.progress` is `None` once the bar has finished, which is ij1's
        idle state — a flat background and no widget, not an empty trough
        (`progress_bar.draw_progress_bar`).
        """
        if self.pbar_state.show(value):
            self.progress.emit(self.pbar_state.progress)


_marshal = None


def marshal():
    """The application's one `Marshal`, created on first use.

    Lazy because a `QObject` gets its thread affinity from whoever constructs it,
    and constructing one at import time would bind it to whichever thread happened
    to import the module first.

    **And lazy has the same hazard one step further out, which is what #61 hit.** The
    affinity comes from whoever *first uses* it, not from whoever imports — so if a worker
    thread reaches `IJ.showStatus` before the main window is built, the `Marshal` binds to
    that worker. Every one of the three **backwards** seams then stops working: `dialog`,
    `show_image` and `file_dialog` all emit and then wait on a `threading.Event`, and a
    cross-thread emit to a QObject living on a *finished* thread is queued to an event loop
    that will never run. The symptom is not an error — it is `Event.wait()` **forever**,
    which is the worst outcome available and exactly what a hung test looks like.

    In the application it cannot happen: `MainWindow.__init__` calls this on the main
    thread before any command exists. In the suite it did, because test files run in
    alphabetical order and `test_command_marshal.py` drives `do_command` — so a worker
    created the object and every later `file_dialog` emit was queued into nothing. The
    fix is `ensure_main_thread` below, called by `tests/conftest.py`; this docstring is
    where the hazard is written down, because the next backwards seam will meet it too.
    """
    global _marshal
    if _marshal is None:
        _marshal = Marshal()
    return _marshal


def marshal_thread_is_current():
    """Whether `marshal()`'s QObject lives on the calling thread.

    The readable end of the hazard above: a **direct** emit needs this true, and a
    backwards seam needs a direct emit or a running event loop on the object's own thread.
    `AutoConnection` decides per emit and says nothing, so this is what a harness checks.
    """
    return marshal().thread() is QThread.currentThread()


def run_on_gui_thread(fn) -> None:
    """Run ``fn()`` directly if on the Marshal/GUI thread, else queue it onto the GUI thread."""
    m = _marshal
    if m is None or m.thread() is QThread.currentThread():
        fn()
    else:
        m.gui_call.emit(fn)


def ensure_main_thread():
    """Create the `Marshal` **now**, on the calling thread, and say so if it is too late.

    Not needed by the application — `MainWindow.__init__` already does it by being first.
    Called by the suite's session fixture from the main thread, so no test's worker can
    win the race. Returns `True` if the object now lives here.

    It does not *move* an already-bound object. `QObject.moveToThread` can only be called
    from the object's own thread, and by the time this is asked the thread that owns it may
    have finished; a silent reparent would also make the failure reappear somewhere else.
    So the honest contract is: get in first, or find out.
    """
    marshal()
    return marshal_thread_is_current()
