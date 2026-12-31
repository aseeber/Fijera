"""TRANSCRIPTION — ij/plugin/frame/PlugInFrame.java, the frame eleven ij1 classes extend.

ij1's whole comment on the class is one line — *"This is a closeable window that plugins can
extend"* (`:7`) — and it is an understatement about what the file does to this port. 59 lines
of Java, of which 14 are the constructor and 2 are an **empty** `run(String)`, sit under a
quarter of the mechanism queue: when [#406](https://github.com/aseeber/PyFiji/issues/406) was
raised, `a non-image top-level window` was the name 25 of the queue's 95 labels refused on,
more than three times the next largest.

**How many of those 25 this class is actually the mechanism for is six, and #406's own body
guessed *most*.** `tests/test_plug_in_frame.py` §5 derives the split: the entry's remaining 24
labels name **seven** different window classes, of which this is one — the others are
`ij.plugin.frame.Editor` (eight labels), Fiji's own Script Editor (three),
`ij.plugin.frame.PlugInDialog` (two, a `java.awt.Dialog` and not a `Frame` at all),
`ControlPanel`'s `javax.swing.JFrame` (two), `ij.text.TextWindow` (two) and `ij.plugin.Text`
(one). So one vocabulary name covers seven mechanisms, which is a fact about
`MECHANISM_NAMES` keying on *what kind of thing is missing*, and it is why building this class
freed one label rather than twenty-five.

**The empty `run` is the finding, not a detail.** `PlugInFrame.java:27-28` is

    public void run(String arg) {
    }

so for every subclass the *constructor* is the command: `IJ.runPlugIn` builds the object, the
constructor draws the window and returns, and then the `PlugIn` entry point does nothing. That
is why `ij1/line_width_adjuster.py` and `ij1/color_thresholder.py` both transcribe a
constructor into a method called `run`, and why a row backed by one of these classes can be
*entirely* below a statement that is a `super()` call.

WHAT A REGISTERED WINDOW OWES, AND WHERE EACH PIECE IS
======================================================
`WindowManager` keeps non-image windows in a list (`WindowManager.java:20`) and four of its
methods read it. The protocol `ij1/window_manager.add_window` names is two methods —
`get_title()` and `to_front()` — and this class carries both, so every subclass is findable by
`get_window(title)`, `get_frame(title)` and `get_non_image_titles()` the moment it registers.

**Registration is the subclass's, not this class's**, and that is ij1's arrangement rather
than a simplification: `PlugInFrame`'s constructor does not call `WindowManager.addWindow`,
`LineWidthAdjuster.java:35` does — forty-four lines before its own `show()`. `ij.plugin.
CommandFinder` registers from `setVisible` instead (`CommandFinder.java:477-480`), which is
why `ui/command_finder.py` hangs it on `showEvent`. Two conventions, two classes, one
indifferent registry.

FOUR STATEMENTS OF THE CONSTRUCTOR THIS PORT DOES NOT MAKE
==========================================================
* **`enableEvents(AWTEvent.WINDOW_EVENT_MASK)`** (`:14`). AWT delivers window events to a
  component only once something has asked for them — either a listener or this call. Qt
  delivers `closeEvent` and `changeEvent` to every widget unconditionally, so the statement
  has no counterpart and nothing to gate. Named rather than dropped because its *absence* in
  AWT would be a bug, and a reader comparing the two files would otherwise look for it.
* **`addWindowListener(this)` / `addFocusListener(this)`** (`:17-18`). The class is its own
  listener, which is why `windowClosing`, `windowActivated` and `focusGained` are methods on
  it. Qt's equivalent is overriding the event handlers, which is what the three below are —
  so this pair is not absent, it is spelled by the language.
* **`if (IJ.isLinux()) setBackground(ImageJ.backgroundColor)`** (`:19`). ADR 0001 pins the
  target at Windows, so this branch is not taken on the desktop this port is judged against.
* **the ImageJ icon** (`:20-24`). `setIconImage(ij.getIconImage())`, skipped on macOS. PyFiji
  has **no icon image at all** — `grep -rn setWindowIcon src/pyfiji/` finds nothing, and the
  main window does not set one either — so there is nothing to hand a frame. That is a gap in
  `ui/main_window.py` rather than in this file, and it belongs to whichever ticket gives the
  application an icon; stated here because a frame whose title bar carries Qt's default icon
  where Fiji's carries a microscope is a visible divergence, and ADR 0001's bar is
  perceptual.

`dispose()` (`:41`) IS TRANSCRIBED AS `hide()`, AND THE DIFFERENCE IS SMALLER THAN IT LOOKS
===========================================================================================
AWT's `dispose` releases the native peer and **keeps the object**: a disposed `Frame` is
re-shown by `setVisible(true)`, which makes a new peer. So it is not deletion, and Qt's
`QWidget::destroy()` is the literal analogue while `hide()` is the observable one. This class
calls `hide()` because nothing in this tree can tell the two apart — a hidden widget and a
destroyed-but-live one both answer `isVisible()` false, both stay out of
`get_non_image_titles()` once `close()` has run, and both can be shown again — and because
destroying a widget Qt still owns is a real hazard where the difference is not. Recorded, not
silently equated.
"""
import shiboken6
from PySide6.QtCore import QEvent, Qt
from PySide6.QtWidgets import QWidget

from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui.command_thread import marshal, run_on_gui_thread


class PlugInFrame(QWidget):
    """`PlugInFrame`, PlugInFrame.java:8-59 — a titled top-level window that registers,
    closes and raises the way `WindowManager` expects.

    `extends Frame implements PlugIn, WindowListener, FocusListener` (`:8`): a window that
    is also a command and also its own two listeners. Here it is a `QWidget` with the
    `Qt.Window` flag — the same choice `ui/command_finder.CommandFinderWindow` makes, and for
    the same reason: `QMainWindow` would add a menu bar, a status bar and a central-widget
    contract that no `PlugInFrame` subclass has.
    """

    def __init__(self, title, parent=None):
        """`PlugInFrame(String title)`, PlugInFrame.java:12-25.

        `parent` is Qt's and has no AWT counterpart; it exists so the application can own its
        frames without them becoming child *widgets* — `Qt.Window` on a parented widget is a
        top-level window that Qt destroys with its parent, which is what an AWT `Frame`
        created by a running ImageJ effectively is.
        """
        super().__init__(parent, Qt.Window)
        from pyfiji.ui.app_icon import fijera_icon

        self.setWindowIcon(fijera_icon())
        self.setWindowTitle(title)                             # :13, super(title)
        #: `:10`'s `String title` and `:15`'s `this.title = title`. **A second copy of the
        #: window title**, which ij1 keeps because `getTitle()` goes to the peer and a
        #: disposed frame still has to answer. Kept here for the same reason in a different
        #: shape: `get_title()` below must answer after `close()`, and `windowTitle()` does
        #: — so this field is the one ij1 declared rather than one this port needs, and it is
        #: the field `:15` assigns.
        self.title = title                                     # :15
        #: `ui/main_window._front` reads these off whatever `Marshal.front` carries. See
        #: `ui/command_finder.CommandFinderWindow.__init__`, which declares the same pair.
        self.pending_front = False
        self.pending_state = None

    # -- the PlugIn half, PlugInFrame.java:27-28 ---------------------------
    def run(self, arg):
        """`run(String)`, PlugInFrame.java:27-28 — **empty, and that is the transcription.**

        Not a stub and not a gap: ij1's body is `{}`. Every subclass inherits it unless it
        overrides it, and the ones that matter here do not — so `Executer`'s
        `((PlugIn)plugin).run(arg)` is a no-op and the window was already built by the
        constructor two statements earlier. See the module docstring.

        `ij1/` is where a row's door lives in this port, so nothing *calls* this one: a
        `PlugInFrame` subclass reaches the screen through its module's `show_listener`, and
        the `run` a click reaches is the ij1-side class's. This method is here because a
        subclass of the Java class inherits it and a reader comparing the two files needs to
        find it.
        """

    # -- the registered-window protocol, WindowManager.java:20,209-230 -----
    def get_title(self):
        """`java.awt.Frame.getTitle()` — what `get_non_image_titles`, `get_window` and
        `get_frame` ask a registered window.

        The field rather than `windowTitle()`, because `:15` is where ij1 keeps the answer
        and the two can differ: a subclass that renames its window with `setTitle` moves
        Qt's and leaves ij1's, which is a divergence worth being able to see rather than one
        to smooth over.

        **That sentence used to end *"No subclass here renames."* and
        [#495](https://github.com/aseeber/PyFiji/issues/495) is the subclass that does.**
        `Editor.setWindowTitle:279-282` renames on every `create`, and in AWT `getTitle()` is
        `java.awt.Frame`'s and *follows* `setTitle` where this field does not — so
        `ui/editor.Editor` overrides this method to read `windowTitle()` and leaves the field
        at `"Editor"`, exactly as ij1 leaves it. Six committed cells turn on that override:
        `wins=` asks each registered window for `getTitle()`, and the field would have
        answered `Editor` where the reference recorded six different file names.

        Kept as the field here rather than changed for everyone, because the six subclasses
        that do not rename are the ones this reading was written for and ij1 really does keep
        two answers. The warning was right, it was stated 89 tickets before anything tripped
        it, and the subclass that tripped it found it waiting — which is the argument for
        writing a divergence down at the site rather than in a ticket.
        """
        return self.title

    def to_front(self):
        """`java.awt.Window.toFront()` — the other protocol member, and the one
        `Window ▸ Show All` uses.

        Identical to `ui/command_finder.CommandFinderWindow.to_front` and identical for its
        reason: `WindowOrganizer.showAll` runs on a command's thread and Qt forbids touching a
        widget from there, so the flag is set here and the raise happens in
        `ui/main_window._front`. The un-iconify half lives inside that slot — see
        `ij1/window_manager.to_front` for why the read cannot cross the seam.
        """
        self.pending_front = True
        marshal().front.emit(self)

    # -- the WindowListener half, PlugInFrame.java:30-51 -------------------
    def close(self):
        """`close()`, PlugInFrame.java:38-43 — ij1's own *"Closes this window."*

            //setVisible(false);
            dispose();
            WindowManager.removeWindow(this);

        Two statements, and the commented-out third is ij1's own: `setVisible(false)` is
        redundant *there* because `dispose` hides as well as releasing, and the comment is
        Wayne Rasband leaving the evidence of that in the file. See the module docstring on
        why `hide()` is the whole of `dispose()` here.

        **This overrides `QWidget.close()` on purpose and the name collision is the point.**
        A subclass overriding `close()` is ij1's commonest `PlugInFrame` idiom —
        `LineWidthAdjuster.java:154-177` is one, and it calls `super.close()` first — so the
        method a subclass overrides has to be the method `closeEvent` below calls. What it
        must *not* do is call `QWidget.close()`, which would re-enter `closeEvent` and back
        into here; the hide is done directly for that reason.
        """
        run_on_gui_thread(lambda: shiboken6.isValid(self) and self.hide())  # :41, dispose()
        WindowManager.remove_window(self)                      # :42

    def closeEvent(self, event):
        """`windowClosing(WindowEvent)`, PlugInFrame.java:30-36 — the title-bar X.

            if (e.getSource()==this) {
                close();
                if (IJ.recording())
                    Recorder.record("run", "Close");
            }

        `e.getSource()==this` (`:31`) is AWT's guard against a listener registered on more
        than one window; Qt delivers `closeEvent` only to the widget being closed, so the test
        is the method's own identity and there is nothing to compare.

        **`Recorder.record("run", "Close")` (`:33-34`) is a named absence**, and the same one
        `ij1/generic_dialog.py` rules the whole `Recorder` family out under: PyFiji has no
        macro recorder, so a closed frame writes no macro line. It is worth naming here rather
        than in that ruling's list because this is the site that makes *closing a window* a
        recordable action at all — a user recording a macro in Fiji gets `run("Close");` from
        this line and nothing else produces it.

        `self.close()` and not `super().closeEvent(event)`-then-close: the subclass's override
        is what must run, and Qt hides the widget itself once the event is accepted.
        """
        self.close()                                           # :32
        from pyfiji.ij1 import recorder
        from pyfiji.ij1.ij import IJ
        if IJ.recording():                                     # :33
            recorder.record("run", "Close")                    # :34
        super().closeEvent(event)

    # -- the FocusListener half and the activation path, :45-51 ------------
    def window_activated(self):
        """`windowActivated(WindowEvent)`, PlugInFrame.java:45-47 — `WindowManager.setWindow`.

        A method rather than the Qt event handler so that a subclass can extend it the way
        ij1's do: `LineWidthAdjuster.java:179-182` overrides `windowActivated`, calls
        `super.windowActivated(e)` and then re-reads the spline state of whatever selection is
        now in front. `changeEvent` below is what routes Qt's activation here.
        """
        WindowManager.set_window(self)                         # :46

    def focus_gained(self):
        """`focusGained(FocusEvent)`, PlugInFrame.java:49-51 — the **same statement again**.

        Two AWT events, one body, and ij1 wrote it twice rather than chaining because a window
        can gain focus without being activated (a click inside an already-front window) and
        can be activated without a focus event (an alt-tab on some window managers). Kept as
        two methods for that reason; folding them would claim the two paths are one.

        `focusLost` (`:58`) and the five empty `WindowListener` stubs (`:53-57`) are AWT's
        interface tax — a Java class implementing an interface must supply every method — and
        have no counterpart at all here: not overriding a Qt handler *is* the empty body.
        """
        WindowManager.set_window(self)                         # :50

    def changeEvent(self, event):
        """Qt's activation change, routed to `window_activated` above.

        `QEvent.ActivationChange` fires on both edges — becoming active and ceasing to be —
        so the `isActiveWindow()` test is what makes this the *activated* half.
        `windowDeactivated` is one of ij1's five empty stubs, so the other edge is correctly
        nothing.
        """
        if event.type() == QEvent.ActivationChange and self.isActiveWindow():
            self.window_activated()
        super().changeEvent(event)

    def focusInEvent(self, event):
        """Qt's `focusGained`, routed to `focus_gained` above."""
        self.focus_gained()
        super().focusInEvent(event)
