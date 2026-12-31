"""TRANSCRIPTION — ij/plugin/frame/PlugInDialog.java, the **fourth** window class.

61 lines of Java, one line of javadoc — *"This is a non-modal dialog that plugins can
extend"* (`:8`) — and it is `ij/plugin/frame/PlugInFrame.java`'s 59 lines on a
`java.awt.Dialog` instead of a `java.awt.Frame`. `a non-image top-level window` is one
vocabulary name over seven window classes ([#406](https://github.com/aseeber/PyFiji/issues/406)
§1); #406 built `PlugInFrame`, [#483](https://github.com/aseeber/PyFiji/issues/483)
`ij.text.TextWindow`, [#495](https://github.com/aseeber/PyFiji/issues/495)
`ij.plugin.frame.Editor`, and [#499](https://github.com/aseeber/PyFiji/issues/499) this one.

DIFF THE TWO FILES AND FOUR STATEMENTS MOVE. **ONE OF THEM IS A FIELD THAT IS NOT THERE.**
==========================================================================================
Every statement of `windowClosing`, `close`, `windowActivated`, `focusGained`, the five empty
`WindowListener` stubs and `focusLost` is byte-for-byte the same in both files, and so is
`run(String) {}`. The constructors differ in four places:

    PlugInFrame.java                         PlugInDialog.java
    :13  super(title)                        :12  super(IJ.isMacOSX()?IJ.getInstance():null,
                                                        title)
    :10  String title;                       ----      **absent**
    :15  this.title = title;                 ----      **absent**
    ----                                     :15-18  if (IJ.isMacOSX() && ij!=null)
                                                        {ij.toFront(); IJ.wait(250);}

**The missing field is the finding, and it is load-bearing two classes away.** `PlugInFrame`
keeps its own copy of the title because `Frame.getTitle()` goes to the native peer and a
disposed frame still has to answer; `ui/plug_in_frame.PlugInFrame.get_title` returns that
copy, and its docstring has carried a warning since #406 that *a subclass that renames its
window with `setTitle` moves Qt's title and leaves ij1's* — which came due in #495, where
`ui/editor.Editor` had to override the method to read `windowTitle()`.

`PlugInDialog` has no copy to leave behind. `getTitle()` on one of these is
`java.awt.Dialog.getTitle()`, which **follows `setTitle`** — and `ij.plugin.frame.ContrastAdjuster`
depends on exactly that. Its three menu rows are one object at three arguments; `run` calls
`setTitle("W&L")` (`ContrastAdjuster.java:71`) or `setTitle("Color")` (`:73`) on a dialog
`super("B&C")` has already built, and then `:79` asks
`instance.getTitle().equals(getTitle())` to decide whether a second click raises the live
window or closes it and builds another. Give this class `PlugInFrame`'s field and that test
compares `"B&C"` with `"B&C"` for all three rows, so `Window/Level...` after
`Brightness/Contrast...` would raise the B&C window instead of replacing it.

So `get_title` below is `windowTitle()` and **not** a field, and that is not a port decision
taken for Qt's convenience: it is the one place where the two ij1 classes' `getTitle()`
answer differently, read off the absence of two lines.

`super(owner, title)` AND THE OWNER PyFiji GIVES IT ANYWAY
==========================================================
`:12` is the only statement in either file that reads `IJ.isMacOSX()` for something other
than a workaround: off macOS the dialog's owner is **null**, so ij1's B&C window is a
top-level `Dialog` owned by nothing. `ui/main_window._build_plug_in_frame` calls every
factory as `factory(self)`, so PyFiji's is parented on the main window.

That is a divergence with a visible consequence and it is kept: a Qt `Qt.Dialog` widget with
a parent stays **above** its parent in the stacking order and is destroyed with it, where a
null-owner AWT `Dialog` can be sent behind the ImageJ window and outlives it. ADR 0001's bar
for window chrome is perceptual and nothing in `docs/wayfinder/` has measured the stacking of
Fiji's B&C window against its main window, so this is stated rather than graded — and it is
stated *here* rather than in `ui/plug_in_frame.py`, whose `parent` genuinely has no AWT
counterpart because `PlugInFrame` takes no owner at all.

`Qt.Dialog` AND NOT `QDialog`, WHICH IS THE SAME CHOICE `ui/plug_in_frame.py` MADE
==================================================================================
`QDialog` brings `exec()`, a modal event loop, a result code, an Esc-to-reject binding and a
default-button contract. `java.awt.Dialog` has none of those unless the constructor asks for
modality, and `:12` does not ask — the javadoc's first word is *non-modal*. So this is a
`QWidget` carrying the `Qt.Dialog` **window flag**, which is what gives a window dialog
decoration (no minimise, no maximise) and nothing else. `ui/plug_in_frame.PlugInFrame` is the
same shape with `Qt.Window`, and the two files are as parallel as the two Java ones.

THE MAC BRANCH AT `:15-18` IS A KEYBOARD WORKAROUND AND IS NAMED, NOT TAKEN
===========================================================================
`ij.toFront(); IJ.wait(250);` with ij1's own comment, *"needed for keyboard shortcuts to
work"* (`:16`). ADR 0001 pins the target at Windows, so the branch is not taken on the desktop
this port is judged against — the same ruling `ui/plug_in_frame.py` applies to `:19`'s Linux
background colour. It is worth a line of its own because it is a *quarter-second sleep* on
every dialog this class opens, so a mac reference taken against these rows would time them
250 ms slower than the cells `docs/wayfinder/command-effects.tsv` records.

The other three constructor statements are `ui/plug_in_frame.py`'s word for word:
`enableEvents(AWTEvent.WINDOW_EVENT_MASK)` (`:13`) has nothing to gate because Qt delivers
`closeEvent` and `changeEvent` unasked; `addWindowListener(this)`/`addFocusListener(this)`
(`:19-20`) are spelled by overriding the handlers; and the ImageJ icon (`:22-26`) has nothing
to hand a dialog, because `grep -rn setWindowIcon src/pyfiji/` still finds nothing.

REGISTRATION IS THE SUBCLASS'S HERE TOO, AND NOW THE REGISTRY HOLDS A DIALOG
============================================================================
`PlugInDialog`'s constructor does not call `WindowManager.addWindow`; `ColorPicker.java:32`,
`Channels.java:59` and `ContrastAdjuster.java:89` each do. That is the same arrangement
`ui/plug_in_frame.py` records, and the consequence is new: `ij1/window_manager`'s
`_non_image` list has held nothing but frames since it was built, and
`window_manager.get_frame`'s docstring said so in as many words. `WindowManager.getFrame`
(`WindowManager.java:536-550`) skips a registered `Dialog` in its walk and answers a caller
with **a brand-new empty `Frame` titled "Proxy"** — an arm that was unreachable in this port
until this class landed. `ij1/window_manager.is_frame` is the protocol test that keeps it
reachable-and-refused rather than silently wrong.
"""
import shiboken6
from PySide6.QtCore import QEvent, Qt
from PySide6.QtWidgets import QWidget

from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui.command_thread import marshal, run_on_gui_thread


class PlugInDialog(QWidget):
    """`PlugInDialog`, PlugInDialog.java:9-61 — a titled non-modal top-level dialog that
    registers, closes and raises the way `WindowManager` expects.

    `extends Dialog implements PlugIn, WindowListener, FocusListener` (`:9`): the same three
    interfaces `PlugInFrame` implements, on the other AWT top-level class.
    """

    #: What `ij1/window_manager.is_frame` reads, and the whole of this port's
    #: `win instanceof Frame` (`WindowManager.java:539`, `:219-230`'s sibling).
    #:
    #: **A class attribute and not a method**, unlike `text_window.is_text_window`'s
    #: `get_text_panel` probe: that test asks whether a window can *do* something and this one
    #: asks what it *is*, so there is no method whose presence would be the answer. It is
    #: declared on the dialog rather than a `IS_FRAME = True` on the frame because the frame
    #: is the default — `ui/command_finder.CommandFinderWindow`, `ui/text_window.TextWindow`
    #: and every `PlugInFrame` subclass are `java.awt.Frame`s and none of them should have to
    #: say so — which is also why `is_frame` reads it with a `getattr` default.
    IS_AWT_DIALOG = True

    def __init__(self, title, parent=None):
        """`PlugInDialog(String title)`, PlugInDialog.java:11-27.

        `parent` is the `owner` argument of `:12`'s `super(owner, title)`, and PyFiji gives it
        the main window where ij1 gives it `null` off macOS. See the module docstring: that is
        a stated divergence and not an absent statement.
        """
        super().__init__(parent, Qt.Dialog)                     # :12, super(owner, title)
        from pyfiji.ui.app_icon import fijera_icon

        self.setWindowIcon(fijera_icon())
        self.setWindowTitle(title)                              # :12, the title argument
        #: `ui/main_window._front` reads these off whatever `Marshal.front` carries. See
        #: `ui/plug_in_frame.PlugInFrame.__init__`, which declares the same pair.
        #:
        #: **There is no `self.title` beside them.** `PlugInFrame.java:10` declares one and
        #: `:15` assigns it; `PlugInDialog.java` has neither line, so `get_title` below goes
        #: to the window and the module docstring is where that is argued.
        self.pending_front = False
        self.pending_state = None

    # -- the PlugIn half, PlugInDialog.java:29-30 --------------------------
    def run(self, arg):
        """`run(String)`, PlugInDialog.java:29-30 — **empty, and that is the transcription.**

        Identical to `PlugInFrame.java:27-28`, and identical in consequence: for a subclass
        that does not override it the *constructor* is the command, so `ij1/color_picker.py`
        and `ij1/channels.py` both transcribe a constructor into a method called `run`.

        **One of this class's six labels overrides it and the other five do not.**
        `ContrastAdjuster.java:67` is `public void run(String arg)` with a body, so its three
        rows enter a method where `Color Picker...`, `Channels Tool...` and `Threshold...`
        enter a constructor — and even there the window is still first, because
        `IJ.runPlugIn` builds the object before it calls `run` and `:63-65`'s constructor is
        `super("B&C")` and nothing else.

        Nothing calls this one: a `PlugInDialog` subclass reaches the screen through its
        module's `show_listener`, and the `run` a click reaches is the ij1-side class's. It is
        here because a subclass of the Java class inherits it.
        """

    # -- the registered-window protocol, WindowManager.java:20,209-230 -----
    def get_title(self):
        """`java.awt.Dialog.getTitle()` — what `get_non_image_titles` and `get_window` ask a
        registered window.

        **`windowTitle()` and not a field, which is the opposite of
        `ui/plug_in_frame.PlugInFrame.get_title` and is ij1's own difference between the two
        classes.** `PlugInFrame.java:10,15` keep a second copy of the title and this file
        keeps none, so a `PlugInDialog` that renames itself with `setTitle` answers the new
        name where a `PlugInFrame` answers the old one. `ContrastAdjuster.java:71-79` is the
        code that depends on it and the module docstring is where that is spelled out.

        So `ui/editor.Editor`'s override — #495's, which reads `windowTitle()` because
        `java.awt.Frame.getTitle()` follows `setTitle` and the field does not — is this
        class's *default*. Three window classes, two answers, and the line between them is
        whether ij1 declared a field.
        """
        return self.windowTitle()

    def to_front(self):
        """`java.awt.Window.toFront()` — the other protocol member, and the one
        `Window ▸ Show All` uses.

        Identical to `ui/plug_in_frame.PlugInFrame.to_front` and identical for its reason:
        `WindowOrganizer.showAll` runs on a command's thread and Qt forbids touching a widget
        from there, so the flag is set here and the raise happens in `ui/main_window._front`.
        """
        self.pending_front = True
        marshal().front.emit(self)

    # -- the WindowListener half, PlugInDialog.java:32-45 ------------------
    def close(self):
        """`close()`, PlugInDialog.java:40-45 — ij1's own *"Closes this window."*

            //setVisible(false);
            dispose();
            WindowManager.removeWindow(this);

        The same three lines as `PlugInFrame.java:38-43`, commented-out first statement and
        all. `ui/plug_in_frame.py` carries the whole account of why `hide()` is the observable
        whole of `dispose()` here — a disposed AWT window keeps the object and re-shows from a
        new peer, so it is not deletion — and it applies unchanged.

        **This overrides `QWidget.close()` on purpose.** A subclass overriding `close()` is
        ij1's commonest idiom for both of these classes — `ColorPicker.java:60-65` is one, and
        it calls `super.close()` first — so the method a subclass overrides has to be the
        method `closeEvent` below calls. What it must not do is call `QWidget.close()`, which
        would re-enter `closeEvent` and back into here.
        """
        run_on_gui_thread(lambda: shiboken6.isValid(self) and self.hide())  # :43, dispose()
        WindowManager.remove_window(self)                      # :44

    def closeEvent(self, event):
        """`windowClosing(WindowEvent)`, PlugInDialog.java:32-38 — the title-bar X.

            if (e.getSource()==this) {
                close();
                if (IJ.recording())
                    Recorder.record("run", "Close");
            }

        `e.getSource()==this` (`:33`) is AWT's guard against a listener registered on more
        than one window; Qt delivers `closeEvent` only to the widget being closed, so the test
        is the method's own identity.

        `Recorder.record("run", "Close")` (`:35-36`) is the same named absence
        `ui/plug_in_frame.py` records: PyFiji has no macro recorder, so a closed dialog writes
        no macro line.
        """
        self.close()                                           # :34
        from pyfiji.ij1 import recorder
        from pyfiji.ij1.ij import IJ
        if IJ.recording():                                     # :35
            recorder.record("run", "Close")                    # :36
        super().closeEvent(event)

    # -- the FocusListener half and the activation path, :47-53 ------------
    def window_activated(self):
        """`windowActivated(WindowEvent)`, PlugInDialog.java:47-49 — `WindowManager.setWindow`.

        A method rather than the Qt event handler so that a subclass can extend it the way
        ij1's do; `changeEvent` below is what routes Qt's activation here. Two of this
        class's four subclasses override it and neither is built:
        `ContrastAdjuster.java:1170-1175` and `ThresholdAdjuster.java:948-953`, each
        `super.windowActivated(e)` first and then a re-read of whatever is now in front.
        """
        WindowManager.set_window(self)                         # :48

    def focus_gained(self):
        """`focusGained(FocusEvent)`, PlugInDialog.java:51-53 — the **same statement again**.

        Two AWT events, one body, written twice rather than chained for the reason
        `ui/plug_in_frame.py` gives: a window can gain focus without being activated and can
        be activated without a focus event. `focusLost` (`:60`) and the five empty
        `WindowListener` stubs (`:55-59`) are AWT's interface tax and have no counterpart —
        not overriding a Qt handler *is* the empty body.
        """
        WindowManager.set_window(self)                         # :52

    def changeEvent(self, event):
        """Qt's activation change, routed to `window_activated` above.

        `QEvent.ActivationChange` fires on both edges, so the `isActiveWindow()` test is what
        makes this the *activated* half. `windowDeactivated` is one of ij1's five empty stubs,
        so the other edge is correctly nothing.
        """
        if event.type() == QEvent.ActivationChange and self.isActiveWindow():
            self.window_activated()
        super().changeEvent(event)

    def focusInEvent(self, event):
        """Qt's `focusGained`, routed to `focus_gained` above."""
        self.focus_gained()
        super().focusInEvent(event)
