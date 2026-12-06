"""TRANSCRIPTION — ij/gui/NonBlockingGenericDialog.java, the dialog that does not block.

102 lines, by Johannes Schindelin, and the whole of it is six overrides of
`ij.gui.GenericDialog` plus two obsolete forwarders. It clears AWT's modality and puts an
explicit monitor in its place, so `showDialog` still returns at OK or Cancel — the caller
resumes at the same statement with the same fields read — while the rest of the
application stays live underneath it.

WHAT THIS CLASS COSTS, AND WHY THE ANSWER IS FOUR STATEMENTS
============================================================
`ij.gui.NonBlockingGenericDialog` was a declared mechanism from
[#145](https://github.com/aseeber/PyFiji/issues/145) until
[#536](https://github.com/aseeber/PyFiji/issues/536), gating `Process ▸ Batch ▸ Macro... `
and `Process ▸ Batch ▸ Virtual Stack...`, and it was priced as a window class. It is not
one. **No menu row in ij1 reaches `NonBlockingGenericDialog.showDialog` at all**, which is
derivable from the three labels that named it and is asserted by
`tests/test_non_blocking_generic_dialog.py`:

* `BatchProcessor.showDialog:124` constructs the dialog and `:125` is `addPanels(gd)`,
  whose body is `gd.addPanel(p)` twice (`:282`, `:291`). `gd.showDialog()` is sixteen
  statements further down at `:142`. So both batch rows stop **one statement after** the
  constructor, on `GenericDialog.addPanel` — a mechanism this queue already names, and the
  one `Analyze ▸ Set Scale...` and `Process ▸ Batch ▸ Convert...` wait on.
  ([#553](https://github.com/aseeber/PyFiji/issues/553) paid that name and the two batch
  rows stopped in the same `addPanels`, on the `Button` rather than on the `Panel`; the
  *distance* this bullet measures is what it was written to say and it has not moved. The
  two menu paths were also both wrong — `Set Scale...` is under `Analyze` and `Convert...`
  under `Process ▸ Batch` — which nothing could have caught, because neither is a citation
  any instrument here reads.)
* `Text.showDialog:49` constructs it and `:55` is `gd.addSlider("Size:", 9, 200, fontSize)`,
  the first of two. `gd.showDialog()` is at `:70`. So `Edit ▸ Options ▸ Fonts...` stops
  **six statements after** the constructor, on `GenericDialog.addSlider`.

The constructor is `super(title, null)`, `setModal(false)`, `IJ.protectStatusBar(false)`
and `instance = this` — and of those only the modality is observable to a row that never
shows the dialog. That is the finding #536 was raised to look for and the opposite of the
one it expected: a mechanism can gate labels for six tickets and free none of them,
because what stops each label is the *next* statement rather than this one.

The class is built anyway, in full, because one door does reach the monitor:
`GUI.newNonBlockingDialog(String,ImagePlus)`'s preference-gated arm (`GUI.java:286-293`),
which 27 filter rows take the moment a session ticks *Edit ▸ Options ▸ Misc ▸ Non-blocking
filter dialogs*. Until now that arm answered them with a refusal.

THE MONITOR, AND WHY IT IS AN `Event` RATHER THAN A LOCK
========================================================
ij1's is `synchronized`/`wait()`/`notify()` on the dialog object itself: `showDialog`
waits (`:46-48`) and each of the three dismissal paths notifies (`:59`, `:65`, `:71`).
The three are one condition — *the dialog has been dismissed* — and each is guarded by a
test that it has (`!isVisible()`, `wasOKed()||wasCanceled()` twice), so a
`threading.Event` is that condition with no loss: it cannot be notified early, a second
notify is idempotent where Java's would be dropped, and there is no spurious-wakeup loop
to transcribe because Java's own `wait()` here has none either.

`ui/generic_dialog.py` reaches it through `dismissed`, from Qt's `finished` signal —
which is emitted on exactly the transitions ij1's three guards test, so the three
overrides collapse into one connection rather than into one *statement*. Each is still
named below.

WHAT IS NOT BUILT, AND WHERE EACH STOPS
=======================================
Three of the class's statements are named absences rather than lines:

* **`IJ.protectStatusBar(false)` (`:18`)** — `ij1/ij.py`'s module docstring already
  declares the whole status-bar protection mechanism absent, thread key and all. Nothing
  in this port sends a `!` message, so the flag has no writer for this to clear.
* **`instance = this` (`:19`)** — `GenericDialog.instance` (`GenericDialog.java:1854`) is
  a static this port does not keep. `getInstance()` has no caller here, and the subclass's
  only contribution is claiming the field *earlier* than the superclass does.
* **the image-window listener (`:34-45`, removed at `:77-81`)** — built: `imp` is
  written by `GUI.newNonBlockingDialog(String,ImagePlus)` (`GUI.java:289`), and
  `show_dialog` wires both `win.add_window_listener` (for `window_closed`) and
  `image_plus.add_image_listener` (for `image_closed`) so closing the associated
  image cancels and disposes the dialog; `dispose` removes both listeners.

ONE STATEMENT THE INVENTORY DESCRIBES AND THIS CLASS DOES NOT HAVE
==================================================================
`docs/wayfinder/imagej1-ui-inventory.md:1147` says `showDialog` *"throws `RuntimeException` if
invoked on the AWT event queue"* and gives the method as `:22-51` and `windowActivated` as
`:97-102`. None of that is in the file transcribed here, which has no `throw` anywhere, ends
`showDialog` at `:49` and `windowActivated` at `:100`. **The inventory is not wrong — it is a
different release.** Its provenance block names `1.54u`; ADR 0001 pins the fidelity target to
the Fiji at `C:\\Utility\\Fiji.app`, which is `1.54p`, and `build/ij1src/ImageJ-1.54p` is what
every citation in this module reads. So the reentrancy guard is something ij1 gained after the
target, the two line ranges are the same statements two lines apart, and a transcription that
had taken the inventory as its source would have grown an arm the target cannot enter.

And `GenericDialog.notifyListeners`' `Recorder.resetCommandOptions()` (`:1855-1856`),
which fires for this subclass only, stays absent along with the rest of `ij.plugin.frame
.Recorder`. It is the one difference between the two arms that could move a reference key
(`log`), and `docs/wayfinder/non-blocking-dialogs.md` §3 is where that was measured.
"""
from __future__ import annotations

import threading

from pyfiji.ij1 import image_plus, window_manager
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import IJ


class _ImageCloseListener:
    """`WindowAdapter` / `ImageListener` closing the dialog when `imp` closes (`:38-43`)."""

    def __init__(self, gd: "NonBlockingGenericDialog", imp):
        self.gd = gd
        self.imp = imp

    def window_opened(self, _e):
        pass

    def window_closing(self, _e):
        pass

    def window_closed(self, _e):                                      # :39
        self.gd.cancel_dialog_and_close()                             # :40

    def window_iconified(self, _e):
        pass

    def window_deiconified(self, _e):
        pass

    def window_activated(self, _e):
        pass

    def window_deactivated(self, _e):
        pass

    def image_opened(self, _imp):
        pass

    def image_updated(self, _imp):
        pass

    def image_closed(self, closed_imp):
        if closed_imp is self.imp:
            self.gd.cancel_dialog_and_close()


class NonBlockingGenericDialog(GenericDialog):
    """`NonBlockingGenericDialog`, NonBlockingGenericDialog.java:11-102."""

    def __init__(self, title, measure=None):
        """`NonBlockingGenericDialog(String)`, NonBlockingGenericDialog.java:15-20.

        `super(title, null)` (`:16`) and `GenericDialog(String)`'s own `this(title, null)`
        (`:96-98`) both reach `Dialog(null, title, true)`, so the construction difference
        really is the one line that follows: the superclass builds a modal dialog and this
        one clears the modality. `:18` and `:19` are the module docstring's named
        absences.
        """
        super().__init__(title, measure)                              # :16
        self.set_modal(False)                                         # :17
        # `:18`'s `IJ.protectStatusBar(false)` and `:19`'s `instance = this` — both named
        # in the module docstring, both with no reader in this port.
        #: `:12`. *"when non-null, this dialog gets closed when the image is closed"* —
        #: written by `gui.new_non_blocking_dialog` and read by `show_dialog` and
        #: `dispose` only, which is the package-private field ij1 declares.
        self.imp = None                                               # :12
        #: `:13`. The adapter `show_dialog` would install and `dispose` would remove;
        #: `None` for the lifetime of every dialog this port builds, because the arm that
        #: would set it refuses.
        self.window_listener = None                                   # :13
        #: The monitor. `wait()` at `:47` and `notify()` at `:59`, `:65` and `:71`.
        self._dismissed = threading.Event()

    # -- showDialog, NonBlockingGenericDialog.java:22-49 --------------------
    def show_dialog(self):
        """showDialog, NonBlockingGenericDialog.java:22-49 — show, then wait.

        **`super.showDialog()` returns with the window still up**, which is the single
        behavioural difference the whole class exists for, and it is why the four
        statements below it can run at all. `GenericDialog.show_dialog` reproduces that by
        asking `show_listener` for a modeless show and skipping its own `dispose()`; see
        the guard there.

        `isMacro()` (`:24`) is **this dialog's** macro test — `Macro.getOptions()` as the
        constructor read it — and a dialog built under options has already been disposed
        by the superclass, so this returns before the monitor ever blocks.

        `:26-33` is not here: it is `add_to_window_menu` below, because ij1 runs it on the
        event dispatch thread and so does this port.

        `:34-45`'s image-window listener is not here either, and it is **not written as a
        branch that cannot be entered**: `imp` has no writer in this port, because the one
        statement in ij1 that writes it (`GUI.java:289`) is in the arm
        `gui.new_non_blocking_dialog` refuses by `IMAGE_LISTENER_ABSENT`'s name. A branch
        guarded by a field nothing sets reads as live code and is not.
        """
        self._dismissed.clear()
        super().show_dialog()                                         # :23
        if self.macro:                                                # :24
            return                                                    # :25
        if self.imp is not None:                                      # :34
            win = self.imp.win                                        # :35
            if win is not None:                                       # :36
                listener = _ImageCloseListener(self, self.imp)        # :38-42
                self.window_listener = listener
                if hasattr(win, "add_window_listener"):
                    win.add_window_listener(listener)                 # :43
                image_plus.add_image_listener(listener)
        self._dismissed.wait()                                        # :47

    def cancel_dialog_and_close(self):
        """`cancelDialogAndClose()`, NonBlockingGenericDialog.java:51-54."""
        self.was_canceled = True                                      # :53
        self.dismissed()                                              # :53, :59/65/71

    def add_to_window_menu(self):
        """`:26-33` — the guard and the `Runnable` it queues, on the event thread.

            if (!IJ.macroRunning()) {   // add to Window menu on event dispatch thread
                EventQueue.invokeLater(new Runnable() {
                    public void run() { WindowManager.addWindow(thisDialog); }
                });
            }

        **The hop is load-bearing and is why this is a method rather than two lines of
        `show_dialog`.** `invokeLater` puts the registration on the same queue every later
        mouse click arrives on, so in ij1 the add is strictly ordered *before* any
        dismissal of the dialog it registers. Inline on the caller's thread it would not
        be: `setVisible(true)` has already returned, so a dismissal and a registration
        would race and a dialog dismissed first would stay in `getNonImageTitles()` for
        the rest of the session. PyFiji's hop is the Marshal, and
        `ui/generic_dialog._open` — which runs on the GUI thread — is its far side, so
        that is the call site.

        **One divergence, declared**: ij1 evaluates `IJ.macroRunning()` at `:26` on the
        caller's thread and queues the body; this evaluates both on the event thread.
        `IJ.macroRunning` is a global flag (`IJ.java:434-436`, a `private static boolean`)
        bracketed around `IJ.run`, `IJ.open`, `IJ.openImage` and `IJ.newImage`, so the two
        readings differ only if one of those four starts or ends between the show and the
        hop — which cannot happen for a dialog a command is in the middle of showing.

        The flag decides registration and nothing else: a macro-driven non-blocking dialog
        is still shown, it just gets no `Window` menu row.
        """
        if not IJ.macro_running():                                    # :26
            window_manager.WindowManager.add_window(self)             # :30

    # -- the three notifiers, :56-72, and the dispose they share ------------
    def dismissed(self):
        """`dispose(); notify()` — the tail all three dismissal overrides share.

        ij1 has three methods and this port has one call site, and the reduction is Qt's
        rather than a simplification of ij1's:

            actionPerformed  :56-60   super.actionPerformed(e);  if (!isVisible()) notify();
            keyPressed       :62-66   super.keyPressed(e);       if (wasOKed()||wasCanceled()) notify();
            windowClosing    :68-72   super.windowClosing(e);    if (wasOKed()||wasCanceled()) notify();

        Each is *a super call that may dismiss the dialog*, followed by *notify if it
        did*. `QDialog.finished` is emitted exactly when the dialog stops being shown and
        carries the same three origins — the button, the key, the window's close box —
        which `ui/generic_dialog.Ij1Dialog` already routes through `_ok_clicked`,
        `_cancel_clicked` and `closeEvent`. So the guard is Qt's signal and what is left
        is the notify.

        **`dispose()` is ij1's and it is on the super call's side of the line**:
        `GenericDialog.actionPerformed:1707` disposes before this class's `notify()` ever
        runs, so a caller resuming from the monitor has always found a disposed dialog.
        Keeping that order is the reason this method exists rather than a bare `set()`.
        """
        self.dispose()                                                # :1707, through super
        self._dismissed.set()                                         # :59, :65, :71

    def dispose(self):
        """dispose, NonBlockingGenericDialog.java:74-82.

            super.dispose();
            WindowManager.removeWindow(this);
            if (imp != null) { ... win.removeWindowListener(windowListener); }

        The `removeWindow` is the counterpart of `showDialog`'s `addWindow` and is
        **unconditional** where the add is guarded by `IJ.macroRunning()` — ij1 removes a
        window it may never have added, which `window_manager.remove_window` answers as a
        no-op for the registry half and a real `setWindow(None)` for the front-window
        half. That asymmetry is ij1's: `WindowManager.java:403` sits outside the
        `if (index>=0)`.

        `:77-81`'s listener removal is the other half of the absence `show_dialog` names:
        `imp` has no writer here, so the branch would be unenterable and is a sentence in
        the module docstring instead of three lines nothing can run.
        """
        super().dispose()                                             # :75
        window_manager.WindowManager.remove_window(self)              # :76
        if self.imp is not None and self.window_listener is not None:  # :77-81
            win = self.imp.win                                        # :78
            if win is not None and hasattr(win, "remove_window_listener"):
                win.remove_window_listener(self.window_listener)      # :80
            image_plus.remove_image_listener(self.window_listener)
            self.window_listener = None

    # -- windowActivated, :95-100 ------------------------------------------
    def window_activated(self):
        """windowActivated, NonBlockingGenericDialog.java:95-100 — **and half of it is dead.**

            if ((e.getWindow() instanceof ImageWindow) && e.getOppositeWindow()!=this)
                toFront();
            WindowManager.setWindow(this);

        The javadoc above it says *"Put the dialog into the foreground when the image we
        work on gets into the foreground"*, and the method cannot do that. `GenericDialog`
        registers itself as its own window listener and nothing else's —
        `grep -n "addWindowListener" ij/gui/GenericDialog.java` gives one hit, `:123`'s
        `addWindowListener(this)`, and the only other listener this class installs is the
        separate `WindowAdapter` at `:38-42`. So `e.getWindow()` is always this dialog,
        `this instanceof ImageWindow` is always false, and `toFront()` at `:98` is
        unreachable from any event AWT can deliver here.

        What is left is `:99`, which is live: activating the dialog makes it the front
        window. That is the one statement transcribed, and the dead arm is recorded rather
        than written, because a reader who sees only `set_window` should be told the
        method they are reading two thirds of.

        No argument, where ij1 has a `WindowEvent`: both terms the event would supply feed
        the dead arm.
        """
        window_manager.WindowManager.set_window(self)                 # :99
