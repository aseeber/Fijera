"""TRANSCRIPTION — ij/plugin/Commands.java, `Edit ▸ Undo` (and 9 rows besides).

`Commands` is ij1's catch-all plugin for menu rows that need a few lines each:
`Menus.java:140` registers `Edit ▸ Undo` as `ij.plugin.Commands("undo")`, which is
exactly the shape ADR 0008 fixed — a class named after its ij1 source file, reached
by menu label, dispatching on the argument string. So `Edit ▸ Undo` needs no new
kind of thing; it needs a row in `executer.COMMANDS`.

**All eleven arguments are built** — `undo`, `open`, `new`, `close`, `close-all`, `save`,
`revert`, `ij`, `tab`, `quit`, and `startup`. Ten of the eleven are menu rows registered in
`MENU_ROWS`; the eleventh, `ij`, has no row and is reached from a macro.

**That list was wrong twice and the corrections are worth keeping (#15).** It used to
name `about` and `search`, which are **not** `Commands`' arguments at all: both belong
to `ij.plugin.SimpleCommands`, a different class with 20 of its own, and `search`
there is `IJ.runMacroFile("ij.jar:Search", …)`. It also omitted `close-all` and `ij`.
`Commands.run`'s chain at v1.54p is exactly eleven `cmd.equals` tests, and the eleven
are the list above plus `undo` — checked against the tree rather than remembered.

And the header's count: `Commands` backs **ten** menu rows, not 31 — eight registered
in `Menus.java` (`Open…`, `Close`, `Close All`, `Save`, `Revert`, `Undo`,
`Put Behind [tab]`, `Quit`) and two in `IJ_Props.txt` (`new01="Image...[n]"`,
`macros04="Startup Macros..."`).

The one thing worth noticing about `Commands.undo` (`:72-78`) is what it adds over
calling `Undo.undo()` directly: the **`IJ.noImage()`** when nothing is open. That is
the only feedback `Edit ▸ Undo` ever gives — with an image open and nothing to undo,
ij1 is silent, and the menu row is never greyed out. Reproduced by doing nothing.

WHAT #305 FOUND: NOTHING IS BLOCKED IN THIS CLASS
=================================================
The seven unbuilt rows were 2, 2, 8, 7, 12, 37 and 21 lines of ij1 respectively, and
**not one of them stopped inside `Commands.java`.** Every one stopped one call below it,
and all seven of those calls are the same kind of thing — *lifecycle*: a window
coming off the screen, a file being written, a file being read back, an application
ending, a window coming to the front. `docs/wayfinder/commands-lifecycle.md` is the
reading; five sentences below are its conclusions.

**Two of the seven are gone and the finding held for both.** #501 built
`ij.gui.ImageWindow.close` — the window coming off the screen — and `File ▸ Close` and
`File ▸ Close All` ran with **no change to any statement of this file's transcription**:
`close`, `closeAll` and `closeImage` are written below for the first time, and every line
of them was already reachable. That is #305's claim tested the only way it can be tested,
by the mechanism arriving: a row that stops one call below its class starts working when
that call exists, and a row that was blocked inside the class would not have.

`SimpleCommands` is *"not a command, it is a lobby"*
(`docs/wayfinder/simple-commands.md` §3) whose twenty arms belong to eight
subsystems. This class is the same shape with the opposite result: seven arms, **one**
subsystem. Which is why a per-class ticket sized by row count is the wrong unit twice
over — there the arms scattered, here they converge.

FIVE THINGS ONLY READING THE SOURCE SAYS
========================================
1. **`close`'s five-arm ladder is a one-arm ladder, and the redundancy is ij1's own,
   not PyFiji's.** `:82`'s condition is `win==null || (Interpreter.isBatchMode() &&
   win instanceof ImageWindow)`, and its body is `closeImage(imp)` — which is also
   the body of the terminal `else` at `:91`. The batch conjunct can only be true when
   `win` is an `ImageWindow`, and an `ImageWindow` is not a `PlugInFrame`, a
   `PlugInDialog` or a `TextWindow`, so it falls through the three middle arms to that
   same `else`. **`Interpreter.isBatchMode()` at `:82` changes the outcome for no
   window there is.** Asserted in `test_the_batch_mode_conjunct_at_82_decides_nothing`.

2. **`:84` special-cases a class whose only relationship to this one is its name.**
   `!"Commands".equals(((PlugInFrame)win).getTitle())` is about
   `ij.plugin.frame.Commands` — the `Plugins ▸ Utilities ▸ Commands...` window, a
   `PlugInFrame` (`frame/Commands.java:9`) with a different ticket — and the test is on
   the **title string**, so `File ▸ Close` declines to close that one window and closes
   every other plugin frame. Two classes named `Commands` in one call, and neither
   imports the other.

3. **`closeAll` clears `changes` before every close (`:124-125`), so the per-window
   save prompt is unreachable from `File ▸ Close All`.** One `GenericDialog` is asked
   for the whole set, before anything closes (`:104-118`) — and it is gated on
   `!IJ.macroRunning()` (`:103`), which is why `command-effects.tsv`'s cell for the row
   goes `nimg=2>0` from a precondition holding `img.chg=1` and records no dialog at
   all. The reference measured the arm a click never takes.

4. **`Prefs.closingAll` (`:120`, `:128`) has exactly one reader in ij1**, and it is
   not in this file: `WindowManager.removeImageWindow:420` asks it whether the next
   current window comes off the activation stack or is nulled. So the flag is this
   method telling the window manager *"do not keep re-electing a front window while I
   empty the list"* — 8 lines apart in one file, read 300 lines away in another.

5. **`File ▸ Save`'s measured cell took the one arm that needs no save dialog.**
   `FileSaver.save` re-saves in place only when the title still equals the original
   `FileInfo`'s file name and that file exists (`FileSaver.java:42-52`); the harness
   drove the row on `s.tif`, opened from `s.tif`, so it resaved and the cell reads
   `files=…s.tif:72223:249b9eb4>…s.tif:72503:a62a4922`. A click on an image that has
   never been saved takes the `else` at `:68` — `saveAsTiff()`, and its `SaveDialog`.
   The reference is not wrong; it is one arm of two, which is #144's fork again.
"""
from __future__ import annotations

import pathlib

from pyfiji.ij1 import ij, imagej, new_image, open_dialog, opener, prefs
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.undo import Undo
from pyfiji.ij1.window_manager import WindowManager


#: Empty — all eleven arguments of `Commands.run` (`Commands.java:17-48`) are now built,
#: including `startup` (`openStartupMacros`, `Commands.java:149-169`).
NOT_TRANSCRIBED = {}

#: The three startup macro filenames `Commands.openStartupMacros` probes in order
#: (`Commands.java:154-163`).
STARTUP_MACRO_NAMES = (
    "StartupMacros.txt",                                 # :154-155
    "StartupMacros.ijm",                                 # :157-158
    "StartupMacros.fiji.ijm",                            # :161-162
)


#: `Commands.java:84`'s string literal — the title of the **other** class called `Commands`,
#: `ij.plugin.frame.Commands` (`frame/Commands.java:9`), which `File ▸ Close` declines to
#: close. A constant rather than a literal in the branch because the test is on a title and
#: not on a type, and a reader who met `"Commands"` inside `Commands.close` would reasonably
#: take it for self-reference. Nothing in this port opens that window yet.
FRAME_COMMANDS_TITLE = "Commands"


def close_all():
    """Commands.closeAll, Commands.java:95-131 — ij1's own *"Closes all image windows, or
    returns 'false' if the user cancels the unsaved changes dialog box."*

    **A module function and not a method**, because ij1's is `public static` and has a second
    caller: `ImageJ.quit` (`ImageJ.java:849`) calls it from the thread that ends the
    application. `window_manager.to_front`'s arrangement and the same rule.

    **ONE DIALOG FOR THE WHOLE SET, AND THE REFERENCE MEASURED THE ARM A CLICK NEVER
    TAKES.** The per-window save prompt is unreachable from here whatever happens, because
    `:124` clears `changes` on every image before closing it — so the module docstring's
    third finding is a statement of this method and not of `ImageWindow.close`. What can
    prompt is the `GenericDialog` at `:104-118`, counted over the whole list first, and it is
    gated on `!IJ.macroRunning()` at `:103`. `tools/command_effects.js` drives every row
    through `IJ.run`, which sets that flag, so `command-effects.tsv:68` records
    `nimg=2>0` from a precondition holding `img.chg=1` and no dialog at all.

    **`Prefs.closingAll` (`:120`, `:128`) is a named absence and the argument is arithmetic.**
    Its one reader in ij1 is `WindowManager.removeImageWindow:420`, where
    `imageList.size()>1 && !Prefs.closingAll` decides whether the next current window comes
    off the activation stack or is nulled — and this port's `remove_image` takes neither
    branch: it has no `activations` vector, so it assigns `_images[-1]`, which is what ij1's
    `getActiveImage()` falls through to at `WindowManager.java:109` once `currentWindow` and
    `frontWindow` are both null. Setting the flag would change nothing that can be read,
    because the only question it answers is one this port answers a third way. `IJ.getImage`
    and `snapshot`'s `front` term are where that agreement is visible.

    The pronoun at `:106-113` is ij1's own, and it is singular for exactly one image.
    """
    from pyfiji.ij1.generic_dialog import GenericDialog
    from pyfiji.ij1.window_manager import WindowManager as _wm

    ids = _wm.get_id_list()                              # :96
    if ids is not None:                                  # :97
        images_with_changes = 0                          # :98
        for image_id in ids:                             # :99-102
            imp = _wm.get_image(image_id)
            if imp is not None and imp.changes:
                images_with_changes += 1
        if images_with_changes > 0 and not IJ.macro_running():   # :103
            gd = GenericDialog("Close All")              # :104
            if images_with_changes == 1:                 # :107-110
                msg, pronoun = "There is one image", "It"
            else:                                        # :110-113
                msg = f"There are {images_with_changes} images"
                pronoun = "They"
            gd.add_message(                              # :114-115
                f"{msg} with unsaved changes. {pronoun} will\nbe closed without being "
                f'saved if you click "OK".')
            gd.show_dialog()                             # :116
            if gd.was_canceled():                        # :117
                return False                             # :118
        # `:120` — Prefs.closingAll = true. See the docstring.
        for image_id in ids:                             # :121
            imp = _wm.get_image(image_id)                # :122
            if imp is not None:                          # :123
                imp.changes = False                      # :124
                imp.close()                              # :125
        # `:128` — Prefs.closingAll = false.
    return True                                          # :130


class Commands:
    """Commands, Commands.java:14-171. `run(arg)` dispatches on the argument."""

    def run(self, arg):
        """Commands.run, Commands.java:17-48 — one `equals` chain on the argument.

        **All eleven arms are built** — ten menu rows in `MENU_ROWS` plus `ij`, the one
        argument with no menu row (reached from a macro via `run("ij")`).

        The terminal raise is reached only by an unrecognised twelfth argument: ij1's chain
        has no `else` either, so a caller who spells an argument wrong gets a name here where
        ij1 gets silence.
        """
        if arg == "undo":
            self.undo()                                  # :37
        elif arg == "open":
            self.open()                                  # :23-27
        elif arg == "new":
            self.new()                                   # :18-22
        elif arg == "close":
            self.close()                                 # :28-29
        elif arg == "close-all":
            close_all()                                  # :30-31
        elif arg == "save":
            self.save()                                  # :32-33
        elif arg == "revert":
            self.revert()                                # :34-35
        elif arg == "ij":
            self.ij()                                    # :38-40
        elif arg == "tab":
            WindowManager.put_behind()                   # :41-42
        elif arg == "quit":
            self.quit()                                  # :43-46
        elif arg == "startup":
            self.open_startup_macros()                   # :46-47
        else:
            raise NotTranscribed(
                f"Commands.run's {arg!r} branch (Commands.java:17-48)")

    def ij(self):
        """Commands' `"ij"` branch, Commands.java:38-40 — **two statements and no row.**

            } else if (cmd.equals("ij")) {
                ImageJ ij = IJ.getInstance();
                if (ij!=null) ij.toFront();

        The only argument of the eleven that no menu label reaches: it is in the chain for
        `run("ij")` from a macro, which is also the one door `tab` cannot be reached through
        and the inverse of it in every other way.

        **`if (ij!=null)` is the unset listener**, which is `imagej.to_front`'s own reading
        of this exact pair of lines — *"PyFiji names the action rather than the frame"* — so
        the guard crosses into this port as the listener test inside that function rather
        than as a test here. One statement where ij1 writes two, and the reason is that ij1
        needs a local to hold what `getInstance()` answered and this port has nothing to
        hold.

        A method rather than an inline call for `undo`'s precedent: a branch with its own
        citation gets its own name.
        """
        imagej.to_front()                                # :39-40

    def quit(self):
        """Commands' `"quit"` branch, Commands.java:43-46 — **two statements, and the second
        one starts a thread that ends the application.**

            } else if (cmd.equals("quit")) {
                ImageJ ij = IJ.getInstance();
                if (ij!=null) ij.quit();

        **`ij!=null` is a third reading of one expression and this port answers it yes**
        ([#630](https://github.com/aseeber/PyFiji/issues/630)). #493 found two readings in
        ij1's own source and ruled that PyFiji answers them per site; `ij1/imagej.py`'s quit
        block argues that this site is neither of them — it asks whether there is an
        application **to end**, which is the reading `IJ.getImage`'s declared divergence
        already carries in this tree. `imagej.has_application` is the answer and
        `imagej.dispose_listener` is the seam behind it, so a `ij1/` driven with no `ui/`
        quits exactly as a JVM that never built the frame does, which is not at all.

        **`image_window.HAS_APPLICATION` does not move.** That constant is the *save-prompt*
        reading, pinned `False` by #493 and re-affirmed by #620 when the dialog it was
        argued from got built. Nothing here touches it, which is the whole point of having
        written the two readings down as two: a port that let this site's yes leak into that
        one would start prompting on every image close and `raise_save_prompt` would turn a
        close into a stack trace.

        The guard is written here rather than inside `imagej.quit` because ij1 writes it
        here, and because the two sites differ: `ij` above delegates its guard to
        `to_front`'s unset listener, which is a *quiet return*, while this one has to stop
        before a thread is started.
        """
        if imagej.has_application():                     # :44, `ImageJ ij = IJ.getInstance()`
            return imagej.quit()                         # :45
        return None

    def open(self):                                      # noqa: A001 — ij1's own name
        """Commands' `"open"` branch, Commands.java:23-27 — **a fork, in two lines**.

            } else if (cmd.equals("open")) {
                if (Prefs.useJFileChooser && !IJ.macroRunning())
                    new Opener().openMultiple();
                else
                    new Opener().open();

        Not a method of ij1's — the branch is inline in `run` — but it is nine lines of
        transcription with two citations in it, and `undo` above set the precedent of
        giving a branch its own name.

        **The condition is two conjuncts and each rules out a different arm.**

        * `Prefs.useJFileChooser` is **false** on the target install, measured at the
          moment this line reads it and corroborated by Windows naming the resulting
          window a shell common dialog (`docs/wayfinder/open-dialog-arm.tsv`, and
          `prefs.JFILE_CHOOSER_BIT` for where the value comes from). So the `else` is the
          live arm here.
        * `!IJ.macroRunning()` is what makes the `else` live **even if the preference
          were true**, for every scripted caller: `IJ.run` brackets itself in that flag
          (`IJ.java:324-327`) and `IJ.doCommand` does not (`:287-289`). So
          `executer.run("Open...")` can never reach `openMultiple` and
          `executer.do_command("Open...")` could. That asymmetry is why #43's 419-row
          effect sweep has a cell for this row at all — see `ij.IJ.macro_running`.

        Both arms are transcribed. `open_multiple` refuses by name with its ij1 lines,
        which is criterion 5: the unbuilt arm of the fork says which arm it is rather
        than being absent.
        """
        if prefs.bit(prefs.JFILE_CHOOSER_BIT) and not IJ.macro_running():   # :24
            open_dialog.open_multiple()                  # :25
        else:
            opener.open()                                # :27

    def new(self):                                        # noqa: A003 — ij1's own argument
        """Commands' `"new"` branch, Commands.java:18-22 — **a fork on the Alt key**.

            if (cmd.equals("new")) {
                if (IJ.altKeyDown())
                    IJ.runPlugIn("ij.plugin.HyperStackMaker", "");
                else
                    new NewImage();

        So `File ▸ New ▸ Image...` and `File ▸ New ▸ Hyperstack...` are the **same row** when
        Alt is held — one label, two commands, and nothing on screen says so. The plain arm is
        built: `new NewImage()` is `openImage()` (`NewImage.java:35-37`), which is the dialog
        and then the show.

        **The Alt arm refused by name until
        [#370](https://github.com/aseeber/PyFiji/issues/370) and now runs.** The sentence it
        carried said what was missing exactly — *"the plugin's dialog and not the
        arithmetic"*, because `IJ.create_image_hyperstack` had built the shapes since #93 —
        and #370 built the dialog for the two rows that wear this class as their own. So the
        refusal is retired rather than reworded, and this is the third door onto
        `ij1/hyper_stack_maker.py`: two menu rows and one gesture.

        `IJ.alt_key_down()` is still false for every PyFiji gesture (`ij.py` says why), so
        nothing a click can do reaches this line. It is transcribed anyway, for
        `IJ.runPlugIn`'s own reason: the fork is ij1's and a branch that dropped it would make
        the two rows look like two classes.
        """
        if IJ.alt_key_down():                             # :19
            from pyfiji.ij1 import hyper_stack_maker

            # `IJ.runPlugIn("ij.plugin.HyperStackMaker", "")` — the empty argument both of
            # that class's own menu rows carry (`IJ_Props.txt:26`, `:185`).
            return hyper_stack_maker.HyperStackMaker().run("")     # :20
        return new_image.NewImage().open_image()          # :22

    def close(self):                                      # noqa: A003 — ij1's own name
        """Commands.close, Commands.java:79-92 — **five arms in Java and three here.**

            ImagePlus imp = WindowManager.getCurrentImage();
            Window win = WindowManager.getActiveWindow();
            if (win==null || (Interpreter.isBatchMode() && win instanceof ImageWindow))
                closeImage(imp);
            else if (win instanceof PlugInFrame && !"Commands".equals(((PlugInFrame)win).getTitle()))
                ((PlugInFrame)win).close();
            else if (win instanceof PlugInDialog)
                ((PlugInDialog)win).close();
            else if (win instanceof TextWindow)
                ((TextWindow)win).close();
            else
                closeImage(imp);

        **THE THREE MIDDLE ARMS ARE ONE ARM IN PYTHON, AND THAT IS A PROPERTY OF JAVA.**
        `PlugInFrame.close()`, `PlugInDialog.close()` and `TextWindow.close()` are three
        unrelated methods on three classes with no common supertype that declares one —
        `PlugInFrame extends Frame`, `PlugInDialog extends Dialog`, `TextWindow extends
        Frame` — so ij1 needs an `instanceof` per class purely to have something to cast to
        before it can make the call. Every registered non-image window in this port carries
        `close()` as part of the protocol `window_manager.add_window` describes, so one call
        answers all three. `ij1/text_window.is_text_window`'s ruling generalised: `ij1/` does
        not import `ui/`, and a protocol test is not a weaker `instanceof` when the method is
        what the arm was reaching for.

        **`:84`'s exception survives, because it is a title and not a type.**
        `!"Commands".equals(getTitle())` is about `ij.plugin.frame.Commands` — the
        `Plugins ▸ Utilities ▸ Commands...` window, a `PlugInFrame` with a different ticket —
        and it is the module docstring's second finding: `File ▸ Close` declines to close that
        one window and closes every other plugin frame. A window it declines falls past the
        two arms below it to the terminal `else`, so it closes the front **image** instead.

        **`win` IS NEVER AN IMAGE WINDOW HERE, AND THAT IS AN ABSENCE ONE CLASS OVER.**
        `WindowManager.get_active_window` reads `frontWindow`, whose two writers in this port
        are `ui/plug_in_frame.PlugInFrame`'s activation pair and `ui/text_window`'s
        `changeEvent`. ij1 has a third — `ImageWindow.windowActivated` (`:600-608`) reaches
        `setCurrentWindow`, which is `setWindow(win)` at `WindowManager.java:35` — and
        `ui/image_window.ImageWindow` has no `windowActivated` at all, so **no PyFiji gesture
        makes an image window the front window.** The consequence is that `win==null` at `:82`
        means *no non-image window is in front*, where in ij1 it means *nothing is*; both take
        `closeImage`, so the row's answer is the same and the state that would tell them apart
        is one this port cannot enter. Clicking an image after a Results window therefore does
        not move ij1's current image here either — a pre-existing gap this method is the first
        thing to depend on, and the reason it is named here rather than left to be
        rediscovered.

        That absence is also what keeps the module docstring's first finding true:
        `Interpreter.isBatchMode() && win instanceof ImageWindow` at `:82` decides nothing,
        because its second conjunct is false for every window this port can put in the field.
        """
        from pyfiji.ij1.window_manager import WindowManager as _wm

        imp = _wm.current_image                          # :80
        win = _wm.get_active_window()                    # :81
        if win is None:                                  # :82
            self.close_image(imp)                        # :83
        elif win.get_title() == FRAME_COMMANDS_TITLE:    # :84's negated second conjunct
            self.close_image(imp)                        # :91, the terminal else
        else:
            win.close()                                  # :85, :87 and :89 — see above

    def close_image(self, imp):
        """Commands.closeImage, Commands.java:133-146.

            if (imp==null) { IJ.noImage(); return; }
            imp.close();
            if (IJ.recording() && !IJ.isMacro()) { ... Recorder.record("close") ... }

        Two statements and a recorder bracket. `imp.close()` is `ImagePlus.close`, whose
        window arm became `win.close()` at
        [#501](https://github.com/aseeber/PyFiji/issues/501) — so this is the row's whole
        reach past the class, and the mechanism the module docstring said every unbuilt arm
        stopped at.

        **`:139-145` is the `Recorder` family**, ruled out wholesale by
        `ij1/generic_dialog.py`: PyFiji has no macro recorder. It is worth one sentence here
        anyway, because `Recorder.setCommand(null)` at `:144` is ij1 suppressing the
        `run("Close")` line the `Executer` would otherwise write — so a recorded macro gets
        `close()` from this method and never from the menu row, and a port that built the
        recorder and not this line would record the row twice.
        """
        if imp is None:                                  # :134
            IJ.no_image()                                # :135
            return                                       # :136
        imp.close()                                      # :138
        # `:139-145` — the Recorder bracket. See the docstring.

    def save(self):
        """Commands.save, Commands.java:58-69 — `File ▸ Save`, and **the stack guard is the
        whole of what this method adds to `FileSaver.save`**.

            if (imp.getStackSize()>1) { imp.setIgnoreFlush(true);
                                        new FileSaver(imp).save();
                                        imp.setIgnoreFlush(false); }
            else new FileSaver(imp).save();

        Both arms call the same method. `setIgnoreFlush` is the difference, and it exists
        because a resave of a stack re-reads every slice: without it, `ImagePlus.flush`
        reached from inside the save would drop the very pixels the encoder is walking.

        **`ImagePlus.ignoreFlush` is not transcribed and the arm is still correct**, because
        PyFiji's `ImagePlus` holds its planes in one array and has no flush to suppress —
        `test_the_stack_arm_and_the_single_image_arm_reach_the_same_save` asserts the two
        arms agree rather than letting the guard look load-bearing. The day a flush lands,
        this is where its suppression goes.

        [#517](https://github.com/aseeber/PyFiji/issues/517)'s landing row: both ADR 0014
        specimens are stacks, so `command-effects.tsv:69` was measured on the first arm.

        **`FileSaver` is imported here and not at the top of the module**, and that is not
        style: `file_saver` reaches `analyzer`, which reads `prefs.options` at import time, so
        a module-level import would make *importing this file* serve that key from its default
        — and `prefs.load()` afterwards raises `PrefsLoadedTooLate`. `executer`'s registry
        imports every command module to build the table, so the whole port would inherit it.
        `tests/test_import_url.py` is what caught it, three files away and on a preference this
        row never reads.
        """
        from pyfiji.ij1.file_saver import FileSaver

        imp = WindowManager.current_image                # :59
        if imp is not None:                              # :60
            if imp.stack_size() > 1:                     # :61
                # `:62` and `:64` — `imp.setIgnoreFlush`. See the docstring.
                FileSaver(imp).save()                    # :63
            else:
                FileSaver(imp).save()                    # :66
        else:
            IJ.no_image()                                # :68

    def revert(self):
        """Commands.revert, Commands.java:50-56 — four lines, and all of them are elsewhere.

            ImagePlus imp = WindowManager.getCurrentImage();
            if (imp!=null) imp.revert(); else IJ.noImage();

        The same shape as `undo` below, and the same `IJ.noImage()` that is the only reason
        either method exists rather than the row calling through directly.

        **What it waited on for seven tickets was two classes down**, not here:
        `ImagePlus.revert:2317` constructs an `ij.io.FileOpener` over the image's original
        `FileInfo` and `revertToSaved` is what replaces the pixels.
        [#510](https://github.com/aseeber/PyFiji/issues/510) built that class, and this row's
        committed cell — `docs/wayfinder/command-effects.tsv:87` — is the first arm of
        `revertToSaved`: a re-open through `ij.io.Opener` and an
        `ImagePlus.setImage(ImagePlus)`, with no `ImageReader` in it at all because the
        specimen's path does not end in `.raw`.
        """
        imp = WindowManager.current_image                # :51
        if imp is not None:                              # :52
            imp.revert()                                 # :53
        else:
            IJ.no_image()                                # :55

    def undo(self):
        """Commands.undo, Commands.java:72-78.

        The image check is ij1's and it is the only visible difference between
        this and `Undo.undo()`: with no image open you get the *"There are no
        images open"* dialog, and with an image open but an empty slot you get
        nothing at all.
        """
        imp = WindowManager.current_image
        if imp is not None:                              # :74
            Undo.undo()                                  # :75
        else:
            IJ.no_image()                                # :77

    def open_startup_macros(self):
        """Commands.openStartupMacros, Commands.java:149-169 — `Plugins ▸ Macros ▸ Startup Macros...`.

            String path = IJ.getDirectory("macros")+"StartupMacros.txt";
            File f = new File(path);
            if (!f.exists()) { path = IJ.getDirectory("macros")+"StartupMacros.ijm"; ... }
            if (!f.exists()) { path = IJ.getDirectory("macros")+"StartupMacros.fiji.ijm"; ... }
            if (!f.exists())
                IJ.error("\\"StartupMacros.txt\\" not found in ImageJ/macros/");
            else
                IJ.open(path);

        Probes `StartupMacros.txt`, `StartupMacros.ijm`, and `StartupMacros.fiji.ijm` in
        `ij.get_directory("macros")` in ij1's exact order (`:154-163`), and opens the first
        existing file through `opener.open(path)` (`:167`, `IJ.open(path)`), which routes
        `.txt`/`.ijm` files into `Editor`. Reports ij1's exact error message (`:165`) if none
        exists or `macros` directory is unset. `:150-152`'s `IJ.getApplet()` arm is dead
        because PyFiji never runs as a Java applet.
        """
        # `:150-152` — `Applet applet = IJ.getApplet()`. Always null in PyFiji.
        macros_dir = ij.get_directory("macros")          # :154, :157, :161
        path = None
        if macros_dir is not None:
            base = ij.add_separator(macros_dir)
            for name in STARTUP_MACRO_NAMES:             # :154-163
                candidate = base + name
                if pathlib.Path(candidate).exists():
                    path = candidate
                    break
        if path is None:                                 # :164
            IJ.error('"StartupMacros.txt" not found in ImageJ/macros/')  # :165
        else:                                            # :166
            opener.open(path)                            # :167, IJ.open(path)


#: All ten labels this module registers run, and the declaration says so because
#: [#141](https://github.com/aseeber/PyFiji/issues/141)'s contract requires it of every
#: multi-label module rather than defaulting to *"all of `MENU_ROWS`"*.
BUILT_LABELS = ("Undo", "Open...", "Image...", "Close", "Close All", "Revert", "Save",
                "Put Behind [tab]", "Quit", "Startup Macros...")

#: All ten menu-row arguments of `Commands` (`Commands.java:17-48`), each under the label ij1's
#: command table gives it. (`ij` is the eleventh argument and has no menu row.)
MENU_ROWS = {
    "Undo": "undo",                                       # Menus.java:140
    "Open...": "open",                                    # Menus.java:112 · Ctrl+O
    "Image...": "new",                                    # new01 · Ctrl+N
    "Close": "close",                                     # Menus.java:130 · Ctrl+W
    "Close All": "close-all",                             # Menus.java:131 · Ctrl+Shift+W
    "Revert": "revert",                                   # Menus.java:134 · Ctrl+Shift+R
    "Save": "save",                                       # Menus.java:132 · Ctrl+S
    "Put Behind [tab]": "tab",                            # Menus.java:237 · Tab, no shortcut
    "Quit": "quit",                                       # Menus.java:265-267 · Ctrl+Q
    "Startup Macros...": "startup",                       # IJ_Props.txt macros04
}
MENU_COMMAND = Commands

#: Empty — all ten menu rows of `ij.plugin.Commands` now run, including `Startup Macros...`
#: (`Commands.openStartupMacros`, `Commands.java:149-169`).
MENU_GAPS = {}
