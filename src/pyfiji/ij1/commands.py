"""TRANSCRIPTION — ij/plugin/Commands.java, `Edit ▸ Undo` (and 9 rows besides).

`Commands` is ij1's catch-all plugin for menu rows that need a few lines each:
`Menus.java:140` registers `Edit ▸ Undo` as `ij.plugin.Commands("undo")`, which is
exactly the shape ADR 0008 fixed — a class named after its ij1 source file, reached
by menu label, dispatching on the argument string. So `Edit ▸ Undo` needs no new
kind of thing; it needs a row in `executer.COMMANDS`.

**Only `"undo"` is built.** The other ten — `new`, `open`, `close`, `close-all`,
`save`, `revert`, `ij`, `tab`, `quit`, `startup` — raise `NotTranscribed`, because a
class named after a file is only as transcribed as the branch you reach. Each is a
separate command with its own behaviour, and several (`open`, `save`, `quit`) touch
things this map has not decided.

**That list was wrong twice and the corrections are worth keeping (#15).** It used to
name `about` and `search`, which are **not** `Commands`' arguments at all: both belong
to `ij.plugin.SimpleCommands`, a different class with 20 of its own, and `search`
there is `IJ.runMacroFile("ij.jar:Search", …)`. It also omitted `close-all` and `ij`.
`Commands.run`'s chain at v1.54p is exactly eleven `cmd.equals` tests, and the eleven
are the list above plus `undo` — checked against the tree rather than remembered.

And the header's count: `Commands` backs **ten** menu rows, not 31 — eight registered
in `Menus.java` (`Open…`, `Close`, `Close All`, `Save`, `Revert`, `Undo`,
`Put Behind [tab]`, `Quit`) and two in `IJ_Props.txt` (`new01="Image...[n]"`,
`macros04="Startup Macros..."`). The eleventh argument, `ij`, has no row: it is
reached from a macro.

The one thing worth noticing about `Commands.undo` (`:72-78`) is what it adds over
calling `Undo.undo()` directly: the **`IJ.noImage()`** when nothing is open. That is
the only feedback `Edit ▸ Undo` ever gives — with an image open and nothing to undo,
ij1 is silent, and the menu row is never greyed out. Reproduced by doing nothing.
"""
from __future__ import annotations

from pyfiji.ij1 import new_image, open_dialog, opener, prefs
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.undo import Undo
from pyfiji.ij1.window_manager import WindowManager


class Commands:
    """Commands, Commands.java:14-63. `run(arg)` dispatches on the argument."""

    def run(self, arg):
        """Commands.run, Commands.java:17-48 — one `equals` chain on the argument."""
        if arg == "undo":
            self.undo()                                  # :37
        elif arg == "open":
            self.open()                                  # :23-27
        elif arg == "new":
            self.new()                                   # :18-22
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

        The Alt arm refuses by name, which is criterion 5: `ij.plugin.HyperStackMaker` is
        `File ▸ New ▸ Hyperstack...`'s own class and its own ticket, and PyFiji reaches part of
        it already — `IJ.create_image_hyperstack` builds the same shapes through
        `IJ.createImage`'s seven-argument door (#93) — but the *plugin* has a dialog of its own
        that nothing here has read. `IJ.alt_key_down()` is false for every PyFiji gesture
        (`ij.py` says why), so the arm is unreachable from a click today and the refusal is
        what makes that legible rather than silent.
        """
        if IJ.alt_key_down():                             # :19
            raise NotTranscribed(
                "Commands.run's `new` branch takes ij.plugin.HyperStackMaker with Alt held "
                "(Commands.java:19-20) — File ▸ New ▸ Hyperstack...'s own class, with its "
                "own dialog. IJ.create_image_hyperstack builds the same shapes through "
                "IJ.createImage's seven-argument door, so what is missing is the plugin's "
                "dialog and not the arithmetic.")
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
#: label, so it can say nothing about an arm a *gesture* selects: `Commands.new` refuses
#: `ij.plugin.HyperStackMaker` when Alt is held and `Commands.open` refuses `openMultiple` under
#: `Prefs.useJFileChooser`, both under labels named here. Neither is reachable from a PyFiji click
#: — `IJ.alt_key_down()` is false for every gesture there is and the preference reads false — so
#: nothing is being hidden; what is true is that a per-label declaration is not a per-arm one, and
#: a mechanism whose queue is arms of this shape would need a different instrument.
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
#: is held and nothing on screen says so; `Commands.new` refuses that arm by name, and
#: `IJ.alt_key_down()` is false for every PyFiji gesture, so the fork is unreachable from here
#: today.
MENU_ROWS = {
    "Undo": "undo",                                       # Menus.java:140
    "Open...": "open",                                    # Menus.java:112 · Ctrl+O
    "Image...": "new",                                    # new01 · Ctrl+N
}
MENU_COMMAND = Commands
