"""TRANSCRIPTION — ij/plugin/Commands.java, `Edit ▸ Undo` (and 9 rows besides).

`Commands` is ij1's catch-all plugin for menu rows that need a few lines each:
`Menus.java:140` registers `Edit ▸ Undo` as `ij.plugin.Commands("undo")`, which is
exactly the shape ADR 0008 fixed — a class named after its ij1 source file, reached
by menu label, dispatching on the argument string. So `Edit ▸ Undo` needs no new
kind of thing; it needs a row in `executer.COMMANDS`.

**Three of the eleven arguments are built** — `undo`, `open`, `new`. The other
eight are `close`, `close-all`, `save`, `revert`, `ij`, `tab`, `quit` and `startup`;
seven of those eight are menu rows and every one of the seven now refuses by naming
the mechanism it waits on rather than by naming this class
([#305](https://github.com/aseeber/PyFiji/issues/305)). The eighth, `ij`, has no
row: it is reached from a macro.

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
The seven unbuilt rows are 2, 2, 8, 7, 12, 37 and 21 lines of ij1 respectively, and
**not one of them stops inside `Commands.java`.** Every one stops one call below it,
and all seven of those calls are the same kind of thing — *lifecycle*: a window
coming off the screen, a file being written, a file being read back, an application
ending, a window coming to the front. `docs/wayfinder/commands-lifecycle.md` is the
reading; five sentences below are its conclusions.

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

from pyfiji.ij1 import new_image, open_dialog, opener, prefs
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.undo import Undo
from pyfiji.ij1.window_manager import WindowManager


#: What each unbuilt argument is waiting on, in `run`'s own order — the seven menu rows
#: [#305](https://github.com/aseeber/PyFiji/issues/305) discharged. Read by `MENU_GAPS` for
#: all seven and raised directly by `run` for a caller that arrives at the class rather than
#: at the row, so a macro, a click and a Python call get the same words:
#: `gel_analyzer.NOT_TRANSCRIBED`'s contract.
#:
#: **Phrased as the mechanism and never as this class**, for the reason `NeedsMechanism`'s
#: docstring gives: three of `Commands`' eleven arguments are transcribed, so *"ij1 answers
#: this row with ij.plugin.Commands"* would send a reader looking for a file that is already
#: here. What is missing is underneath it, and the module docstring's finding is that for all
#: seven it is underneath it in the same place.
#:
#: `ij` is not in this table and is not a gap: it is the one argument of the eleven with no
#: menu row, reached only from a macro, and its two lines (`:39-40`) are `IJ.getInstance()`
#: and `toFront()` — the same absence `tab` names, with nothing to hang it on.
NOT_TRANSCRIBED = {
    "close": ("ij.gui.ImageWindow.close, which takes an image window off the screen "
              "(ImageWindow.java:415-470) — the YesNoCancelDialog save prompt at :438, the "
              "removeWindow at :451 and the Prefs.saveLocation at :458. ij1/image_plus.close "
              "does the manager half of that method and ui/main_window has no close path at "
              "all, so File > Close would leave the widget it stopped tracking on the screen. "
              "Reached from Commands.java:83 and :91, which are one method's two calls to "
              "closeImage"),
    "close-all": ("ij.gui.ImageWindow.close, for the reason File > Close gives — but from a "
                  "row that clears imp.changes first (Commands.java:124-125), so this one "
                  "needs the teardown and never the save prompt. The GenericDialog that "
                  "asks once for the whole set (:104-118) is built"),
    "save": ("ij.gui.MultiLineLabel, which File > Save reaches at FileSaver.java:55 — "
             "gd.addMessage(\"\\\"\"+ofi.fileName+\"\\\" already exists.\\nDo you want to "
             "replace it?\"), a two-line string, on the in-place resave arm the effect "
             "reference measured. #482 built the chooser this row used to name and the arm "
             "under it reads differently for it: FileSaver.java:68's else is saveAsTiff() "
             "and runs, :65's single-image resave is saveAsTiff(path) and runs, and what is "
             "left is the overwrite prompt at :53-59 and the IJ.saveAs(imp, \"tif\", path) "
             "at :63 that every stack takes instead — a dispatcher this port has no line of. "
             "ij1/file_saver.save declines the three by name"),
    "revert": ("ij.io.FileOpener, which File > Revert constructs over the image's original "
               "FileInfo and hands the image to (ImagePlus.java:2317). ij1 has no other "
               "caller of revertToSaved, and behind it is ImagePlus.setImage(ImagePlus) — "
               "the wholesale replacement of one image's stack, LUTs, calibration, overlay "
               "and properties by another's (ImagePlus.java:704-742)"),
    "quit": ("ImageJ.quit, the application object's own ending (ImageJ.java:700-706): a "
             "named thread whose run() polls every image for unsaved changes, asks a "
             "GenericDialog, and calls closeAllWindows (:824-854). IJ.getInstance() is null "
             "here, so the literal transcription of this row's two lines "
             "(Commands.java:44-45) is a no-op and File > Quit would be a menu row that "
             "does nothing"),
    "tab": ("WindowManager.setCurrentWindow, which makes a window other than the front one "
            "current (WindowManager.java:31-55) — the trimProcessor, the saveRoi and the "
            "Window-menu checkmark. WindowManager.putBehind walks the image list backwards "
            "and hands the result to IJ.selectWindow (:516), whose poll then waits for the "
            "manager to agree and falls to this call when it does not (IJ.java:1609-1611). "
            "ij1/window_manager holds that list's image half and no windows"),
    # **Re-filed by [#495](https://github.com/aseeber/PyFiji/issues/495), and it is the one
    # label of that ticket's eight that moved rather than landed.** It named
    # `ij.plugin.frame.Editor`; its own committed cell says the window it opens is not ij1's.
    # `docs/wayfinder/command-effects.tsv:378` is `OK` in 115/116 ms with `after = -` — no
    # `wins=` term at all — and `docs/wayfinder/empty-cells.tsv:64` discharges it with the
    # measurement: `...DefaultLegacyEditor$1[New_.ijm]>...[StartupMacros.fiji.ijm]`, a *title
    # change* on a window that was already open and that `WindowManager` never held. So the
    # sentence that named ij1's `Editor` would have been falsified by building it: PyFiji
    # would have gained a `wins=` term the reference does not have.
    #
    # The other three the patcher diverts are `new_plugin`'s `text`, `macro` and `macro-tool`,
    # and this is a fourth by the same hook at a different call site — `IJ.open` rather than
    # `NewPlugin.createMacro`, which is why it was filed apart from them in the first place.
    "startup": ("a non-image top-level window — Fiji's Script Editor, which ij1-patcher's "
                "openInEditor hook reaches for a .txt or a .ijm, inserted above "
                "Opener.java:139-141's `new Editor(path); ed.open(...)`. That is the whole of "
                "what Plugins > Macros > Startup Macros... does (Commands.java:167), and the "
                "three names it probes in order — StartupMacros.txt, then .ijm, then "
                ".fiji.ijm (:154-163) — resolve to the third on the target install, which is "
                "the file docs/wayfinder/startup-macros.tsv reads"),
}


def _refuse(key):
    """The mechanism sentence for one argument, raised.

    A function rather than an inline `raise` at each site, so `NOT_TRANSCRIBED` is the one
    place a mechanism is named and `tests/test_commands.py` can walk it —
    `gel_analyzer._refuse`'s reason, and the same shape. The wording is
    `executer.NeedsMechanism.run`'s, so the class door and the row door are one string
    apart rather than two sentences apart.
    """
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED[key]} yet")


class Commands:
    """Commands, Commands.java:14-63. `run(arg)` dispatches on the argument."""

    def run(self, arg):
        """Commands.run, Commands.java:17-48 — one `equals` chain on the argument.

        **Eleven arms, three built, seven refusing by name and one with no row.** The
        seven reach `_refuse` rather than the terminal raise, which is criterion 5: an
        unbuilt arm says *which* arm it is. They are unreachable from a click — the row
        refuses at `MENU_GAPS` before an `Executer` builds one of these — so what this
        ladder answers is the other two doors, `IJ.runPlugIn` and a Python caller.

        `ij` (`:38-40`) is the argument with no row at all, so it falls to the terminal
        raise beside a twelfth argument that does not exist. That is deliberate: ij1's own
        chain has no `else` either, and adding an entry to `NOT_TRANSCRIBED` for it would
        put a mechanism in the queue that no row is waiting behind.
        """
        if arg == "undo":
            self.undo()                                  # :37
        elif arg == "open":
            self.open()                                  # :23-27
        elif arg == "new":
            self.new()                                   # :18-22
        elif arg in NOT_TRANSCRIBED:                     # :28-35, :41-47
            _refuse(arg)
        else:
            raise NotTranscribed(
                f"Commands.run's {arg!r} branch (Commands.java:17-48)")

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

#: All three labels this module registers run, and the declaration says so because
#: [#141](https://github.com/aseeber/PyFiji/issues/141)'s contract requires it of every
#: multi-label module rather than defaulting to *"all of `MENU_ROWS`"*. A default would have read
#: the eleven arms that turned out unbuilt as built, silently; required, a label added tomorrow is
#: outside this tuple until somebody says otherwise, and the registry's own test then clicks it.
#:
#: **And this module is where that instrument's limit shows.** `BUILT_LABELS` is keyed on the
#: label, so it can say nothing about an arm a *gesture* selects: `Commands.new` takes
#: `ij.plugin.HyperStackMaker` when Alt is held and `Commands.open` refuses `openMultiple` under
#: `Prefs.useJFileChooser`, both under labels named here. Neither is reachable from a PyFiji click
#: — `IJ.alt_key_down()` is false for every gesture there is and the preference reads false — so
#: nothing is being hidden; what is true is that a per-label declaration is not a per-arm one, and
#: a mechanism whose queue is arms of this shape would need a different instrument.
#:
#: **One of the two examples stopped being a refusal with
#: [#370](https://github.com/aseeber/PyFiji/issues/370) and the limit is unchanged**, which is
#: worth keeping because it is what the limit actually says: the Alt arm now *runs*
#: `hyper_stack_maker`, and `BUILT_LABELS` could not have told you either way. #370's own
#: module inherits the sentence for an arm a **checkbox** selects — and unlike either arm
#: named above, that one is reached by pressing OK.
BUILT_LABELS = ("Undo", "Open...", "Image...")

#: The three of `Commands`' **eleven** arguments that have a branch, each under the label ij1's
#: command table gives it. Registered under only those three for `converter.MENU_ROWS`' reason
#: inverted: an argument with no branch raises rather than pretending. (The count read 31 in
#: `executer._register_builtins` until #15 counted the `cmd.equals` chain; this module's docstring
#: holds that correction and the two beside it.)
#:
#: `Undo` is `ij.plugin.Commands("undo")` — `Menus.java:140` is where ij1 says so.
#:
#: `Open...` is `Menus.java:112`, and measured rather than assumed: Fiji's own command table maps
#: the label to `ij.plugin.Commands("open")` and nothing of its own
#: (`docs/wayfinder/open-dialog-env.tsv`), so the row needs no Fiji special case the way
#: `File ▸ Import`'s forty-one do.
#:
#: `Image...` is `IJ_Props.txt`'s `new01` — `"Image...[n]"` — and #93's. The label reaches
#: `new NewImage()`, which is `openImage()`: the dialog, then `open`, which refuses at the `show`.
#: So a click gets as far as building the image and says which line remains. **One row, two
#: commands**: `Commands.java:19-20` sends the same label to `ij.plugin.HyperStackMaker` when Alt
#: is held and nothing on screen says so; `Commands.new` **runs** that arm as of
#: [#370](https://github.com/aseeber/PyFiji/issues/370), and `IJ.alt_key_down()` is false for
#: every PyFiji gesture, so the fork is unreachable from here today whichever way it answers.
MENU_ROWS = {
    "Undo": "undo",                                       # Menus.java:140
    "Open...": "open",                                    # Menus.java:112 · Ctrl+O
    "Image...": "new",                                    # new01 · Ctrl+N
}
MENU_COMMAND = Commands

#: The seven rows that refuse, `label -> mechanism`
#: ([#305](https://github.com/aseeber/PyFiji/issues/305)). Bare noun phrases, because
#: `NeedsMechanism.run` says *"PyFiji has no {arg} yet"* around them; indirected through
#: `NOT_TRANSCRIBED` so the click and the class door say the same words, which is
#: `overlay_commands.MENU_GAPS`' arrangement.
#:
#: **`Put Behind [tab]` keeps its bracket where `Add Selection...[b]` loses one**, and the
#: difference is that only one of them is an accelerator. `Menus.java:237` passes the whole
#: string `"Put Behind [tab]"` to `addPlugInItem` with a key code of **0**: Tab is not a
#: `MenuShortcut`, `ImageJ.keyPressed` handles it, and the bracket is a hint ij1 typed into
#: the label. `overlay01`'s `[b]` is the other thing — a props-file shortcut `Menus` parses
#: out and redraws from a code (`:1523`) — so that label's key has no bracket and this one's
#: does. Measured off `menus.get_commands()` rather than assumed, in
#: `test_the_seven_gap_labels_are_the_command_tables_own`.
#:
#: **`Startup Macros...` is two paths and one row here.** Its second path is
#: `<popup> > Startup Macros...`, which `command_survey.classify_row` files under *the popup
#: installer's* before it ever asks this table — the popup's items answer through
#: `MacroInstaller` and not through `COMMANDS` — so one entry discharges both.
MENU_GAPS = {
    "Close": NOT_TRANSCRIBED["close"],
    "Close All": NOT_TRANSCRIBED["close-all"],
    "Save": NOT_TRANSCRIBED["save"],
    "Revert": NOT_TRANSCRIBED["revert"],
    "Quit": NOT_TRANSCRIBED["quit"],
    "Put Behind [tab]": NOT_TRANSCRIBED["tab"],
    "Startup Macros...": NOT_TRANSCRIBED["startup"],
}
