"""TRANSCRIPTION — ij/Executer.java, running a command by its menu label.

**The label is the key.** ij1 looks a command up in `Menus.getCommands()`, a
`Hashtable<String,String>` whose key is the exact menu text and whose value is a
class name with the argument in parentheses — `"ij.plugin.Converter(\\"8-bit\\")"` —
which `IJ.runPlugIn` then parses and reflects on (`Executer.java:126-152`,
`IJ.java:210-260`). Two consequences PyFiji inherits and neither is incidental:

  * **A label's trailing space is load-bearing**, because it is part of a primary
    key. `ij1/menus.py`'s docstring already carries this as trap #11; here is where
    it would bite.
  * **One class serves many labels.** `Converter` is registered nine times with
    nine different arguments, which is why `Converter.run(arg)` dispatches on a
    string rather than there being nine classes.

So the registry below maps label to `(factory, arg)`, and reflection over a class
name becomes a callable — the one departure, and it is Python having no reason to
parse a class name out of a string.

**This is the home for every later command.** A new menu row becomes an entry
here; nothing in `ui/` should ever hold a command's identity.


TWO ENTRY POINTS WITH OPPOSITE THREADING
========================================

`Executer` **is not a `Thread`** — it `implements Runnable` (`:17`), and an earlier
version of this docstring cited `:22` for the claim, which is a `Vector` of command
listeners. What is true is stranger and is #32's finding: **the threading is per
entry point, not per command.** Two constructors:

  * `Executer(cmd)` (`:29-31`), whose javadoc says *"in this thread"* — no thread,
    and no `resetEscape()`. `IJ.run(cmd, options)` uses this one and calls
    `e.run()` directly (`IJ.java:325-326`), which is why its own javadoc can
    promise it *"does not return until the command has finished executing"*.
  * `Executer(cmd, imp)` (`:36-52`) — spawns a `Thread`, at lowered priority, after
    `IJ.resetEscape()` and after keying the temp current image **to that thread**.
    Every menu click and every keyboard shortcut arrives here
    (`ImageJ.java:331, 383`).

So the *same* command threads when clicked and does not when scripted. PyFiji
reproduces the split rather than picking one (ADR 0009): `run` below is the
synchronous entry point and `do_command` the threaded one, and the UI calls
`do_command`. That the two exist is also why #29's evidence still means what it
said — `tools/convert_reference.js` drives `IJ.run`, so it measured Fiji's
synchronous path, and so does the test suite.

Python has no equivalent of `thread.setPriority(getPriority()-2)` (`:48`): the
interpreter exposes no portable thread priority at all. **Declared divergence** —
a PyFiji command competes with the UI on equal terms where ij1's yields to it.
What makes that tolerable is that numpy releases the GIL for the array work, so
the Qt thread is not starved of the interpreter for the duration.

THE REPEAT SLOT IS THE THIRD THING THE TWO DOORS DISAGREE ABOUT
===============================================================

Threading is the first and `resetEscape` the second; `previousCommand` is the third,
and it is the one a user can see. Only `Executer(cmd, imp)` writes it and only
`Executer(cmd, imp)` reads it (`:37-44`), so **`Process ▸ Repeat Command` repeats
clicks and is blind to everything a macro ran** — `IJ.run("Colors...")` leaves the
slot alone, and `IJ.run("Repeat Command")` does not repeat at all but falls through
`runCommand` to `IJ.error("Unrecognized command: …")`. Measured both ways, in
`docs/wayfinder/repeat-command-fiji.tsv` (cases `K_run_plain` and `J_run_repeat`) and
again under stock ij1 in `repeat-command-ij1.tsv`, where all twelve resolutions agree
to the character. See `Executer.start`, which is where the branch lives, and
`get_command` / `set_as_repeat_command` for the slot itself.

AND MACRO OPTIONS ARE THE FOURTH, WHICH IS THE ONE A PLUGIN MEETS
=================================================================

`Macro.getOptions()` reads `table.get(Thread.currentThread())` (`Macro.java:86-94`),
and `Executer(cmd, imp)` spawns its thread at `:47-48` without touching that table —
so a command reached through the threaded door has **no options**, in ij1 as here.
Nothing is transcribed for this: it falls out of `macro.set_options` being thread-keyed
because ij1's table is.

The consequence is #101's and is measured there. A **display-free** run needs both
macro seams — options, so `GenericDialog.show_dialog` reads its fields out of a string
rather than showing anything; `macro.batch_mode`, so `ImagePlus.show` registers the temp
current image and returns without a window — and only `run` below can carry them, since
`start` hands the work to a thread the caller cannot reach. So a third-party plugin's
rows run display-free through `IJ.run(label)` and never through a click, which costs
nothing: a click has a display by construction.

NOT TRANSCRIBED, and each would be a lie if stubbed: the `CommandListener` chain
(`:57-63`) — which is nevertheless how #113 measured this class, since a listener
reads the resolution of a click and can cancel it before anything happens, and
`tools/repeat_reference.js` is that probe — the `Recorder` bracket (`:65-69`),
`IJ.setKeyUp(ALL_KEYS)` on success (`:71-73`, and PyFiji tracks no modifier keys to
set up, which is also why `:39`'s `setKeyUp(VK_SHIFT)` is named in `start` rather than
built), and
`Prefs.nonBlockingFilterDialogs`'s locked-image whitelist (`:138-147`, `:202-208`),
which is **off on the team's own install**: their `prefs.options2` is ij1's own
default of 2, which leaves `NON_BLOCKING_DIALOGS` (`1<<12`) clear, so ij1 never runs
that check for them. Every live bit of both words is at ij1's default there —
`docs/wayfinder/ij-prefs-audit.md`, and `ij1/prefs.py` reads the three PyFiji cites
rather than restating the number.
"""
from __future__ import annotations

import os
import threading
import traceback

from pyfiji.ij1.ij import IJ
from pyfiji.ij1.window_manager import WindowManager

#: label -> (factory, argument). Populated by `register`; see `_register_builtins`.
COMMANDS: dict[str, tuple] = {}

#: `Executer.previousCommand`, `Executer.java:19` — a private static, and the whole of the
#: state behind `Process ▸ Repeat Command`.
#:
#: **A record of clicks, not of commands**, which is measured rather than deduced:
#: `docs/wayfinder/repeat-command-fiji.tsv` case `K_run_plain` runs a real command through
#: `IJ.run` and the slot does not move, because only the threaded constructor writes it
#: (`:43-44`) and `IJ.run` reaches the other one. So a macro cannot change what a repeat
#: repeats, and neither can a `<popup>` row — those go through
#: `MacroInstaller.actionPerformed` with no `Executer` in the path at all.
_previous_command: str | None = None


def get_command():
    """`Executer.getCommand()`, `:255-258` — *"Returns the last command executed. Returns
    null if no command has been executed."*

    A module-level function over a module-level name because ij1's is a **static** over a
    static: one slot per process, shared by every `Executer`, which is what makes
    `Repeat Command` mean anything at all.
    """
    return _previous_command


def set_as_repeat_command(cmd):
    """`Executer.setAsRepeatCommand(cmd)`, `:260-262` — `previousCommand = cmd`.

    **ij1's one caller is the Script Editor**, and it does not pass a label:
    `Editor.java:792`'s *Assign to Repeat Command* stores the editor's selected text, i.e.
    **macro source**. That is the only way the slot comes to hold something the command
    table cannot answer, and therefore the only way `else_branch`'s `repeat` rung is ever
    reached — measured as case `L_macro_text`. PyFiji has no Script Editor
    ([#13](https://github.com/aseeber/PyFiji/issues/13)), so that rung is unreachable from
    any gesture PyFiji offers and reachable only from here.

    Public because ij1's is, and because `set_as_repeat_command(None)` is the only way to
    empty the slot — ij1 has no `reset`, and the tests need the state a fresh session has.
    """
    global _previous_command
    _previous_command = cmd


def register(label, factory, arg=""):
    """Add a command. `factory()` must return a `PlugIn` or a `PlugInFilter`; see
    `is_filter` for how the two are told apart and what each is then handed."""
    COMMANDS[label] = (factory, arg)


def is_filter(plugin):
    """Which of `IJ.runPlugIn`'s two arms this class takes — `IJ.java:215-218`.

        if (thePlugIn instanceof PlugIn)
            ((PlugIn)thePlugIn).run(arg);
        else
            new PlugInFilterRunner(thePlugIn, commandName, arg);

    **`instanceof PlugIn`, with the filter as the `else`**, so a class implementing neither
    interface goes to the runner and fails inside it. Reproduced as a positive test for
    `setup` rather than a negative one for `run`, because Python cannot tell
    `PlugIn.run(String)` from `PlugInFilter.run(ImageProcessor)` — one name, two interfaces,
    two entirely different arguments. `setup(arg, imp)` is the method only a `PlugInFilter`
    declares, so it is the discriminator ij1 gets from the type system.

    Duck-typed on purpose rather than flagged at registration: a flag can disagree with the
    class it describes, and this cannot. #106 is where it started to matter — before the
    runner existed, every registered row was a `PlugIn` and the four transcribed filters
    were reachable only from a test.
    """
    return hasattr(plugin, "setup")


class Executer:
    """Executer, Executer.java:17-185. Construct, then either `run` or `start`."""

    def __init__(self, command):
        """Executer(String), Executer.java:29-31 — *"in this thread"*.

        The same-thread constructor. `start` below is the other one's body; ij1
        distinguishes them by overload, which Python cannot, so the distinction
        moves from the constructor to the call that follows it. Nothing else moves:
        `run` is the same method both reach.
        """
        self.command = command
        self.thread = None      # :24 — non-null only on the threaded path
        self.repeating_command = False   # :25 — set by `start`, read by `else_branch`

    def start(self, imp=None):
        """Executer(String, ImagePlus), Executer.java:36-52 — the threaded one.

        Four things happen before the thread starts, and the order is the point:

        1. **The repeat branch** (`:37-44`) — below, and the reason this constructor is
           not merely the threaded twin of the other one.
        2. **`IJ.resetEscape()`** (`:46`) — so Escape means *this* command, not one
           the user cancelled a minute ago. The synchronous path does not do this,
           which is an asymmetry reproduced rather than tidied.
        3. The thread is created (`:47`).
        4. **The temp current image is keyed to the new thread** (`:49-51`), before
           it runs. That is why `WindowManager.setTempCurrentImage` takes a thread:
           the image has to be in the table before the thread can look itself up.

        `imp=None` is ij1's `Executer(cmd, null)`, which is what `IJ.doCommand` and
        every menu click use — still threaded, just with no image pinned, so the
        command reads whatever window is current.

        Daemon, where ij1's is not: a Java non-daemon thread keeps the JVM alive and
        ij1 relies on that to finish a save; PyFiji's Qt loop exiting should not wait
        on a half-run command it cannot show the user anyway. Declared, and it is the
        second divergence on this path.

        **`Process ▸ Repeat Command` is answered HERE, not by the ladder** — the
        finding of [#113](https://github.com/aseeber/PyFiji/issues/113), and three
        places in this repo used to say otherwise:

            if (cmd.startsWith("Repeat")) {          // :37
                command = previousCommand;           // :38
                IJ.setKeyUp(KeyEvent.VK_SHIFT);      // :39
                repeatingCommand = true;             // :40
            } else {
                command = cmd;                       // :42
                if (!(cmd.equals("Undo")||cmd.equals("Close")))
                    previousCommand = cmd;           // :43-44
            }

        So the click **re-dispatches the previous label through the ordinary table**,
        and no interpreter appears anywhere in it. Four consequences, all measured in
        `docs/wayfinder/repeat-command-fiji.tsv` and all reproduced here:

        * **`startsWith` is a prefix test**, so `Plugins ▸ Utilities ▸ Repeat a Recent
          Command` takes this branch too and Fiji's own Recent Commands dialog is
          unreachable from its own menu row (case `E_recent_prefix`). The row keeps its
          `NotIj1` table entry because ij1 keeps its, and `IJ.run` still reaches it —
          the entry is dead to the *click*, not deleted.
        * It is **case-sensitive** (`G_prefix_case`), so `repeat command` is an
          ordinary unknown label and is recorded as one.
        * **With an empty slot the command becomes `None`** and `run` returns without
          doing anything (`:55-56`) — case `A_fresh`, and Fiji is silent there too.
        * The branch **does not write the slot**, so repeating is idempotent
          (`D_repeat_again`), and `Undo`/`Close` never enter it (`H_undo`, `I_close`).

        `command = cmd` at `:42` is already done — `__init__` did it — so the else-arm
        here is only the recording. And the thread is named after the label **asked
        for**, not the one resolved to (`new Thread(this, cmd)`, `:47`), which is why
        `asked` is held across the branch.

        `IJ.setKeyUp(VK_SHIFT)` at `:39` is **not transcribed**, and it is the one
        statement here that does nothing in PyFiji rather than something invisible.
        It exists because a shift-click on a macro row *opens* the macro instead of
        running it (`runCommand`, `:148-149`), so a repeat must not inherit the shift
        the click carried; ij1 clears it, and the reference measures that it is this
        branch and not the click which does (`IJ.shiftKeyDown()` stays true across a
        non-repeat click and goes false across a repeat). PyFiji builds no modifier
        state at all — `IJ.alt_key_down` returns `False` for the same reason, and the
        module docstring lists `setKeyUp(ALL_KEYS)` under NOT TRANSCRIBED — so there
        is nothing to clear and a `set_key_up` here would write a field no arm reads.
        Named rather than built, `CONTEXT.md`'s twelfth caution: the arm this protects
        is not reachable through PyFiji's own arguments.
        """
        asked = self.command                            # :47 — the thread's name
        if is_repeat(self.command):                      # :37
            self.command = get_command()                 # :38
            # :39 — `IJ.setKeyUp(VK_SHIFT)`. See the docstring.
            self.repeating_command = True                # :40
        elif self.command not in ("Undo", "Close"):      # :43
            set_as_repeat_command(self.command)          # :44
        IJ.reset_escape()
        self.thread = threading.Thread(target=self._run_reporting,
                                       name=asked, daemon=True)
        if imp is not None:
            WindowManager.set_temp_current_image(imp, self.thread)
        self.thread.start()
        return self.thread

    def _run_reporting(self):
        """`run`, plus the one thing a thread cannot leave to its caller.

        Not ij1's — ij1 has no `NotTranscribed`. `run` deliberately lets it escape,
        so a test and a scripted call both see it; but on a thread there is no caller
        left to catch it and Python's default hook prints to stderr, where a teammate
        will never look. So the threaded path reports it in the same words the UI used
        to, through `IJ` and therefore through the same listeners as everything else.

        Everything ij1 *does* catch is still handled inside `run`, where ij1 handles
        it; this wrapper adds one branch and does not duplicate the recovery.
        """
        from pyfiji.ij1.shortfall import NotTranscribed

        try:
            return self.run()
        except NotTranscribed as e:
            return report_shortfall(self.command, e)

    def run(self):
        """Executer.run, Executer.java:54-123 — the lookup, the call, the recovery.

        **The recovery is the part worth having.** ij1 wraps every command in
        `catch (Throwable)` (`:74-118`) and does four things before reporting:
        clears the status, forces the progress bar to full, **unlocks the current
        image**, and shows the traceback. So a command that dies with the lock held
        does not wedge the image — ij1's guarantee lives here, one level *above*
        `Converter`, which is worth knowing because ADR 0008 recorded PyFiji's
        `try/finally` unlock in `Converter.run` as a divergence. It is nearer the
        same guarantee by a different route than that said, and both now exist.

        The `finally` (`:119-122`) clears the temp current image **only when this is
        the threaded path** (`if (thread!=null)`) — the synchronous caller set it and
        the synchronous caller restores it (`IJ.java:413-417`).

        **A label with no table entry goes to `else_branch`, as of #70.** It used to
        return `None` — a silent click — and the sentence here said that was ij1's
        behaviour because *"`runPlugIn` with no table entry returns null"*. That was wrong
        about ij1 and it is the premise #70 removed: `Executer.runCommand`'s `else`
        (`Executer.java:154-176`) is a **ladder of five mechanisms** ending in ij1's own
        `IJ.error("Unrecognized command: …")`, so a row outside the table is answered
        rather than ignored. See `else_branch` below.

        `NotTranscribed` is deliberately **not** caught here. It is not a command
        failing, it is PyFiji not having built one, and the UI says so in words
        (`ui/main_window.py`); routing it through this handler would file PyFiji's
        own shortfall as an ij1 exception report.
        """
        from pyfiji.ij1.shortfall import NotTranscribed

        # `:55-56` — `if (command==null) return;`. The only way to get here with no
        # command is a repeat with an empty slot (`start`'s `:38`), and ij1's answer is
        # to do nothing at all — before the listeners, before the recorder, before any
        # lookup. Measured as `A_fresh`: the probe's `CommandListener` never fires, which
        # is what says this return happens rather than an error being swallowed later.
        if self.command is None:
            return None

        entry = COMMANDS.get(self.command)
        if entry is None:
            return else_branch(self.command, self.repeating_command)
        factory, arg = entry
        plugin = None
        try:
            # **Inside the try, which is where ij1 has it** — `runCommand` does the lookup
            # *and* the instantiation inside `run`'s `catch (Throwable)` (`:74`), and until
            # #99 this line sat above it. Nothing built could tell the difference, because a
            # PyFiji factory is a class with no constructor to fail; a third party's is
            # `plugins.Declared`, which imports somebody else's module here. So a plugin that
            # raises on import now gets the recovery below rather than dying on a worker
            # thread's stderr, where a teammate will never look.
            plugin = factory()
            if is_filter(plugin):                           # IJ.java:215-218
                # `new PlugInFilterRunner(thePlugIn, commandName, arg)`. Imported here
                # rather than at the top because the runner imports `WindowManager`, which
                # imports `undo`, which imports this module.
                from pyfiji.ij1.plugin_filter_runner import PlugInFilterRunner

                PlugInFilterRunner(plugin, self.command, arg)   # :218
            else:
                plugin.run(arg)                             # :216
        except NotTranscribed:
            raise
        except Exception:                                   # :74 — catch(Throwable)
            IJ.show_status("")                              # :75
            IJ.show_progress(1.0)                           # :76 — showProgress(1,1)
            imp = WindowManager.current_image               # :77
            if imp is not None:
                imp.unlock()                                # :78
            # :85-117 opens a TextWindow("Exception", ..., 500, 340). PyFiji has no
            # text window, so the trace goes to IJ.log, which the UI sinks. Not
            # swallowed and not re-raised: re-raising from a worker thread prints to
            # stderr and dies where nobody looks, which is the failure this handler
            # exists to prevent.
            IJ.log("Exception\n \n" + traceback.format_exc())
            return plugin
        finally:
            if self.thread is not None:                     # :119-122
                WindowManager.set_temp_current_image(None, self.thread)
        return plugin


def report_shortfall(command, exc):
    """Say, in PyFiji's own two sentences, that a row is not built.

    NOT ij1's — ij1 has no `NotTranscribed`. Split out of `Executer._run_reporting` by
    [#72](https://github.com/aseeber/PyFiji/issues/72) because a **second** click path
    reaches a refusal with no `Executer` in it: an image-popup row goes to
    `MacroInstaller.actionPerformed`, which in ij1 starts a `MacroRunner` and in PyFiji
    names the interpreter. Two callers, one wording — the alternative was `ui/` growing its
    own sentence, and then a teammate reading two different phrasings for one gap.

    **THE SENTENCE NAMES THE RAISER WHEN THAT IS NOT THE ROW**, which is
    [ADR 0020](../../../docs/adr/0020-python-plugin-contract.md)'s #100 addendum §5 and
    [#99](https://github.com/aseeber/PyFiji/issues/99)'s code. Until a third party had rows,
    the raiser was **always** the clicked row's own code, so naming one named the other.
    A plugin's row breaks that identity on day one of the port: `IJ.getDirectory("temp")` is
    a named refusal today and smFRET needs it twice for TurboReg's scratch files, so a click
    on stage 1 said *"Not built yet: smFRET Channel Mapper"* — a row that **is** built,
    refusing on behalf of one ij1 function that is not.

    The wrong clause was *"Not built yet"* applied to the **row**, not the naming of the
    row, so both halves stay and only the false one goes. A reader needs which click *and*
    which gap — the more so now that three long plugin commands can be running at once
    (the #100 addendum §4's interleaving).

    **The discriminator is the factory, and it is the same test `command_survey.is_built`
    uses**, so the two cannot disagree — `REFUSALS` above is that set spelled as classes.
    A label with **no table entry** counts as *the row is the gap*: `ui/main_window`'s
    `<popup>` caller reaches here with a label `COMMANDS` has never held, and that row's own
    mechanism really is what is missing.

    Returns `None`, which is what `_run_reporting` returned here and what a caller with
    nothing to hand back should give.
    """
    entry = COMMANDS.get(command)
    if entry is None or entry[0] in REFUSALS:
        IJ.show_status(f"Not built yet: {command}")
        IJ.log(f"<<PyFiji: {command} is not transcribed — {exc}>>")
        return None
    IJ.show_status(f"{command}: {exc}")
    IJ.log(f"<<PyFiji: {command} reached something not transcribed — {exc}>>")
    return None


#: PyFiji's OWN JUDGEMENT, like `OPEN_SAMPLES_GAPS` below — which **mechanism** each rung
#: of `Executer.runCommand`'s `else` branch is waiting on. Keyed by the rung, in ij1's own
#: order, because the order is load-bearing: a label two rungs could claim goes to the
#: earlier one, so `Save As JPEG... [j]` is a macro and not an example even though nothing
#: about the label says so.
LADDER_GAPS = {
    #: `MacroInstaller.runMacroCommand` (`MacroInstaller.java:505-518`) — the installer
    #: keeps `pgm` and `macroStarts` and hands them to a `MacroRunner`. PyFiji keeps the
    #: names and not the program, which is the same gap under a different name.
    "macro": "macro interpreter",
    #: `Executer.loadLut` (`Executer.java:211-237`) — five spellings of the label tried
    #: against `luts/`, then `IJ.open(path)`.
    "lut": "LUT loader",
    #: `Executer.openRecent` (`:242-253`) — the label *is* the path, and `IJ.open` is the
    #: whole body. PyFiji opens named formats through `opener`; what is missing is ij1's
    #: dispatch-on-anything entry point.
    "recent": "IJ.open for an arbitrary path",
    #: `Editor.openExample` (`Editor.java:1226-1262`) — it fetches the script from
    #: `wsr.imagej.net` and opens an `Editor` on it, running it when
    #: `Prefs.autoRunExamples`. Two gaps and the editor is the nearer one.
    "example": "script editor",
    #: `IJ.runMacro(previousCommand)` (`:176-177`) — the sixth rung, and the ONLY part
    #: of `Process ▸ Repeat Command` that needs a mechanism. Reached when the repeat slot
    #: holds something no table entry and no rung above can answer, which happens exactly
    #: when the Script Editor's *Assign to Repeat Command* has stored macro **source**
    #: there (`set_as_repeat_command`, and case `L_macro_text` of the reference). A click
    #: on the row never gets here — it re-dispatches a *label* — so this rung is
    #: unreachable from any gesture PyFiji offers, and [#113](
    #: https://github.com/aseeber/PyFiji/issues/113) is where that stopped being the
    #: reason the row was called silent.
    "repeat": "macro interpreter",
}


def else_branch(cmd, repeating=False):
    """`Executer.runCommand`'s `else`, `Executer.java:154-176` — **the five rungs a row
    with no command-table entry falls through.**

        if (MacroInstaller.runMacroCommand(cmd)) return;      // Plugins>Macros
        if (loadLut(cmd)) return;                             // Image>Lookup Tables
        if (openRecent(cmd)) return;                          // File>Open Recent
        if (Editor.openExample(cmd)) return;                   // Help>Examples
        ... "Auto Threshold" / "CLAHE " / "Table..." special cases
        if (repeatingCommand) IJ.runMacro(previousCommand);
        else if (!extraCommand(cmd)) IJ.error("Unrecognized command: \\"" + cmd + "\\"");

    **This is why 137 rows are not holes.** Each of #70's four generators adds a
    `MenuItem` and nothing else — no `pluginsTable.put` — so `Menus.getCommands()` does
    not contain them and a table lookup is the wrong question to ask. ij1 asks *"is this
    label a macro? a LUT? a recent path? an example filename?"* one rung at a time, and
    only then gives up.

    **The order is load-bearing**, which is the one thing a reader must not rearrange: the
    rungs overlap. `Save As JPEG... [j]` is a macro name and would also be a plausible
    anything-else; a `.lut` file named after a macro would be shadowed by it. So the rungs
    are tried here in ij1's order and each is a separate function, and
    `tests/test_menus.py` asserts a label two rungs could claim goes to the earlier.

    PyFiji answers each rung with `NeedsMechanism` rather than doing the work —
    [ADR 0018](../../../docs/adr/0018-refusal-classes.md), and `LADDER_GAPS` above is what
    each names. That keeps the ratchet honest: `tools/command_survey.py --check` allows
    **one** silent row, and every row these four generators add would otherwise be a
    second, third and four-hundredth.

    Rung 5 is ij1's and is *not* PyFiji's to refuse: `"Auto Threshold"`, `"Enhance Local
    Contrast (CLAHE)"` and `"Table..."` are three hard-coded aliases (`:169-176`) that
    redirect to another label, and each one's target is a jar row — so they arrive with
    [#69](https://github.com/aseeber/PyFiji/issues/69) and there is nothing to redirect
    to yet.

    **Rung 6 is `repeating`, and what this docstring used to say about it was wrong.** It
    said `repeatingCommand → IJ.runMacro(previousCommand)` *"is what answers `Process ▸
    Repeat Command`"* and that the row therefore had to stay the survey's one silent row
    until there was an interpreter. [#113](https://github.com/aseeber/PyFiji/issues/113)
    measured it: the row is answered by the **click constructor**, `Executer.start`'s
    `:37-44`, which swaps the label for the previous one *before* `runCommand` is called at
    all — so a repeat normally comes back through the table above and never reaches here.
    This rung is the other case, and the reference separates the two by measurement rather
    than by reading:

    * `C_repeat` — the slot holds a **label**, and the resolved command is that label. The
      ladder is not involved.
    * `L_macro_text` — the slot holds **macro source**, put there by the Script Editor's
      *Assign to Repeat Command*. Every rung above misses, and this one runs it as a macro.

    So the gap named here is real and is the interpreter — but it is the gap of one arm of
    one row, not the reason the row was silent. Unreachable from a PyFiji gesture, because
    `set_as_repeat_command` is the only door to it; kept rather than skipped, because that
    is the arm a Script Editor would light up.

    Returns whatever the rung's plugin returned, so the caller cannot tell a table hit
    from a ladder hit — which is `runCommand`'s own shape, since both arms just `return`.
    """
    from pyfiji.ij1 import macro_installer

    if macro_installer.is_macro_command(cmd):                   # :156-157
        return NeedsMechanism().run(LADDER_GAPS["macro"])
    if lut_exists(cmd):                                         # :159-160
        return NeedsMechanism().run(LADDER_GAPS["lut"])
    if is_recent_path(cmd):                                     # :162-163
        return NeedsMechanism().run(LADDER_GAPS["recent"])
    if is_example(cmd):                                         # :165-168
        return NeedsMechanism().run(LADDER_GAPS["example"])
    # `:169-176` — the three aliases. See above: nothing to redirect to yet.
    if repeating:                                               # :176-177
        return NeedsMechanism().run(LADDER_GAPS["repeat"])
    # `:179-183` — `extraCommand` and then `IJ.error("Unrecognized command: …")`.
    return None


def is_repeat(cmd):
    """`cmd.startsWith("Repeat")`, `Executer.java:37` — the click constructor's first test.

    **One function for three call sites**, which is the whole reason it exists rather than
    being three `startswith` calls: `Executer.start` takes the branch, `answers` reports
    that the branch is an answer, and `tools/command_survey.py`'s `classify_row` files the
    row under it. #114 spent a mutation pass on exactly this shape — a three-way
    classification duplicated in two places, where the mutant kept landing on the copy the
    suite never reaches.

    A **prefix**, and case-sensitive, both measured rather than assumed: `Repeat a Recent
    Command` takes this branch (case `E_recent_prefix`), bare `Repeat` would too
    (`F_prefix_bare`), and `repeat command` does not (`G_prefix_case`).
    """
    return cmd is not None and cmd.startswith("Repeat")


def answers(cmd):
    """Does a click on `cmd` produce *anything* — a command, or a rung of the ladder?

    **PyFiji's own, and the survey tool is why it exists.** `tools/command_survey.py`'s
    silent-row ratchet used to ask `label in COMMANDS`, which was the right question while
    every answerable row had a table entry. #70's four generators broke that: 137 rows are
    answered by `else_branch` and are in no table, so the old question would have reported
    137 silent rows and failed a ratchet set at 1 — for rows that answer perfectly well.

    The four rungs are *predicates* rather than actions precisely so this can ask them
    without running anything.

    **The repeat test comes first, because ij1's does** (`Executer.start`, `:37`): it is in
    the constructor, before `runCommand` and therefore before the table. Asking it second
    would agree on `Repeat Command` and disagree on `Repeat a Recent Command`, whose table
    entry a click never looks at — so the order here is the finding rather than a style.
    """
    if is_repeat(cmd):
        return True
    if cmd in COMMANDS:
        return True
    from pyfiji.ij1 import macro_installer
    return (macro_installer.is_macro_command(cmd) or lut_exists(cmd)
            or is_recent_path(cmd) or is_example(cmd))


def lut_exists(name):
    """`Executer.loadLut`'s **five spellings**, `Executer.java:211-226`, without the open.

        path = luts + name.replace(" ","_") + ".lut";        if exists → open
        path = luts + name + ".lut";                          if exists → open
        path = luts + name.toLowerCase().replace(" ","_") + ".lut";
        if lowercase first letter: luts + Capitalised + ".lut";
        if name is "viridis": luts + "mpl-viridis.lut";      // Fiji version

    **A LUT row's label is not its filename, and the spread is why.** `addLuts` turns
    `16_colors.lut` into `16 colors` by replacing underscores — but only when the name has
    no space — so the reverse map is ambiguous, and ij1 answers it by trying five
    candidates in order rather than by remembering. The last is a hard-coded special case
    for Fiji's `mpl-viridis.lut`, which is a Fiji filename inside ij1's own source and the
    only one of the five with a comment.

    Split out from the `IJ.open` this returns `True` before, so the ladder can ask *"is
    this a LUT?"* without a LUT loader existing. The refusal `else_branch` raises is what
    the missing half is.
    """
    from pyfiji.ij1 import ij
    luts = ij.get_directory("luts")                             # :212
    if luts is None:
        return False
    candidates = [name.replace(" ", "_") + ".lut",              # :212
                  name + ".lut",                                # :215
                  name.lower().replace(" ", "_") + ".lut"]      # :219
    if name and name[0].islower():                              # :222
        candidates.append(name[0].upper() + name[1:] + ".lut")  # :223-224
    if name.lower() == "viridis":                               # :226
        candidates.append("mpl-viridis.lut")                    # :227
    return any(os.path.exists(luts + c) for c in candidates)


def is_recent_path(cmd):
    """`Executer.openRecent`, `Executer.java:242-253`, without the open.

        Menu menu = Menus.getOpenRecentMenu();
        if (menu==null) return false;
        for (int i=0; i<menu.getItemCount(); i++)
            if (menu.getItem(i).getLabel().equals(cmd)) { IJ.open(cmd); return true; }

    **It asks the menu, not the preferences file** — so a row `addOpenRecentItem` inserted
    since startup is found and a `recentNN` key that has since been overwritten is not.
    The label *is* the path, which is the whole reason this rung needs no argument.
    """
    from pyfiji.ij1 import menus
    menu = menus.open_recent_menu()                             # :243
    if menu is None:
        return False                                            # :244
    return any(item.label == cmd for item in menu.items)        # :245-249


def is_example(cmd):
    """`Editor.openExample`'s own guard, `Editor.java:1226-1232`.

        boolean isJava = name.endsWith(".java"); ... isMacro = name.endsWith(".ijm");
        if (!(isMacro||isJava||isJavaScript||isBeanShell||isPython)) return false;

    **The five extensions are the whole test**, and that is only sound because
    `addExample` puts the *filename* in the item's action command (`Menus.java:409`) — so
    what reaches `Executer` for one of these rows is `Sphere.js`, never `Sphere`. Any
    other row whose command happened to end in one of the five would be claimed by this
    rung too, which is the price ij1 pays for not keeping a list — and it is a price, not
    a bug: `Editor.openExample` then fetches `wsr.imagej.net/download/Examples/<dir>/<name>`
    and puts up ij1's own *"Open Example"* error when the URL 404s.

    **This had a membership check against the tree and mutation testing took it out.**
    The extra `cmd in menus.example_commands()` was PyFiji's invention, argued for on the
    grounds that a jar row whose command ended in `.py` should not be told PyFiji has no
    script editor. But ij1 *would* tell it exactly that, so the check bought a nicety at the
    cost of the transcription — and it made the line above **dead**, since a command outside
    the tree failed the membership test anyway. A guard that cannot change an answer is the
    shape `CONTEXT.md`'s twelfth caution is about, and the mutant that deleted it survived,
    which is how it was found.
    """
    return cmd.endswith((".ijm", ".java", ".js", ".bsh", ".py"))  # :1227-1232


class NotBuilt:
    """NOT a transcription — what a menu row answers with when PyFiji has no command.

    #39 needed 26 of `Image ▸ Stacks`'s 27 rows to answer *something*. Three shapes
    were available and this is the third:

      * **Nothing registered.** `Executer.run` silently ignores an unknown label, so
        the row would be enabled, clickable and completely silent —
        [#15](https://github.com/aseeber/PyFiji/issues/15) called that worse than a
        row that is not there, and it is the shape it refused for the command finder.
      * **One `ij1/` module per named class**, which is `Animator`'s precedent
        (`ij1/__init__.py`'s one-module-per-file rule) — ten new modules for
        `StackEditor`, `MontageMaker`, `Slicer`, `Orthogonal_Views`, `Projector`,
        `ZAxisProfiler`, `SimpleCommands`, `StackLabeler`, `Stack_Statistics` and
        `ImagesToStack`, each transcribing nothing. A file named after an ij1 source
        file that contains no transcription of it is a worse lie than an honest
        absence.
      * **This.** One object, and the ij1 class name comes from the **props row
        itself** — `IJ_Props.txt` already says `ij.plugin.StackEditor("add")`, so a
        click can name what would have answered it with nothing hand-copied and no
        module per class.

    `Executer._run_reporting` supplies the label, so the message only has to supply
    the class: *"Not built yet: Add Slice"* in the status bar and
    *"<<PyFiji: Add Slice is not transcribed — ij1 answers this row with
    ij.plugin.StackEditor("add")>>"* in the log.

    It is deliberately **not** available for a row `Menus` does not name a class for.
    Fiji's own eight `Image ▸ Stacks` rows have no props value, so they stay silent —
    naming a class for them would mean inventing one.
    """

    def run(self, arg):
        # Imported here, as everything else in this module imports it: the *same*
        # class `Executer.run` re-raises by identity, so the UI reports PyFiji's own
        # shortfall in words instead of filing it as an ij1 exception report.
        from pyfiji.ij1.shortfall import NotTranscribed

        raise NotTranscribed(f"ij1 answers this row with {arg}")


class NotIj1:
    """NOT a transcription — what a row answers when the class that would run it is **not
    ij1's**, and never will be PyFiji's.

    [ADR 0018](../../../docs/adr/0018-refusal-classes.md)'s third class, and
    [#69](https://github.com/aseeber/PyFiji/issues/69) is where it finally has rows: the
    383 that `Menus.installJarPlugin` installs from the plugin jars' own `plugins.config`.
    It was deliberately **not** added ahead of them — `command_survey.py`'s `is_built` tests
    `factory.__name__ not in REFUSALS`, so a third entry with no rows behind it would have
    been inert rather than wrong, and an inert entry that looks like coverage is ADR 0014's
    fifteenth caution.

    **The axis is the entry's namespace, not the fact that a jar produced the row.** Six of
    the 383 name an `ij.*` class — five `ij.plugin.URLOpener` out of `Samples_-2.0.3.jar`
    and one `ij.plugin.BrowserLauncher` — and PyFiji already **runs** four of them. A branch
    on *"a jar installed this"* would tell a reader that four working rows are permanently
    out of scope, which is the exact failure ADR 0018 was written to prevent: the promise,
    not the generator.

    **And until [#76](https://github.com/aseeber/PyFiji/issues/76) the code said the jar
    anyway.** `register_menu_rows` tested `jar is not None and not entry.startswith("ij.")`,
    which agreed with this paragraph only while a `plugins.config` was the sole route for a
    non-`ij.` class. Three of #76's mechanisms take other routes — `IJ1Helper.addCommand`
    writes no `menuEntry2jarFile` entry, and `MenuRefresher` puts two Fiji classes in by hand
    — and one row had been mis-filed since #69: `Plugins ▸ wrmtrck ▸ wrMTrck `, out of a
    loose `.class` file, was refusing as `NotBuilt`.

    **The sentence names the class and the jar's file name, never the path.** *"PyFiji does
    not build `ini.trakem2.New_Project`, which Fiji answers this row from
    `TrakEM2_-1.3.8.jar`"* — both read out of the same live `plugins.config` scan, so the
    version in the message cannot disagree with the install it came from. Not the path,
    because a refusal gets pasted into an issue and `--ijpath` can put the install under
    somebody's home directory.

    **ij1's own words are not reused, and this is the class where that matters most**,
    because these are the rows ij1 itself would report on. `IJ.runUserPlugIn` says
    `Plugin or class not found: "X"` through `IJ.error` — but only
    `if (className.contains("_"))` (`IJ.java:248-252`), and **50 of the 383 have no
    underscore**: all four Bio-Formats importers, all five `mpicbg.ij.plugin.*`,
    `bdv.ij.BigWarpImagePlusPlugIn`, `fiji.ffmpeg.Importer`. Transcribing that gate would
    put 50 silent rows on the bar, which is ADR 0018 §3's argument and the reason the
    divergence is declared rather than avoided.

    The difference from `NotBuilt` is the **promise**. `NotBuilt` says *"wait for a
    ticket"*; this says *"stop waiting"* — the class lives in a third-party jar, map #64
    ruled transcribing one out of scope, and no ticket on this map will build it.
    """

    def run(self, arg):
        # Imported here for the reason `NotBuilt.run` gives above: `Executer.run`
        # re-raises this class by identity.
        from pyfiji.ij1.shortfall import NotTranscribed

        class_name, jar = arg
        # **`jar is None` names the target alone**, and it is 49 rows rather than an edge
        # case (#71): the bridge's `command:org.scijava…` entries name a SciJava command
        # that no `plugins.config` declared, so `Menus.getJarFileForMenuEntry` returns null
        # for every one of them — measured, not assumed. ADR 0018 §4 anticipated this shape
        # ("the 9 rows with no jar and the 49 SciJava names name the target alone") and this
        # is where it arrives. Not `from None`, which would read as a bug in the message.
        if jar is None:
            raise NotTranscribed(f"PyFiji does not build {class_name}")
        raise NotTranscribed(
            f"PyFiji does not build {class_name}, "
            f"which Fiji answers this row from {jar}")


class NeedsMechanism:
    """NOT a transcription — what a row answers when a **mechanism** is the honest
    thing to name, because naming a class would not tell a reader what they are
    waiting on.

    **Two shapes reach here, and #47 only had the first**
    ([ADR 0018](../../../docs/adr/0018-refusal-classes.md)). One is a row whose ij1
    class PyFiji *has* and whose gap is further down — the case below, and the reason
    the paragraphs after it are about `File ▸ Open Samples`. The other is a row with
    **no class to name at all**: the 36 `Image ▸ Lookup Tables` rows ij1 answers
    through `Executer`'s `loadLut`, the 15 `File ▸ Open Recent` rows it answers
    through `openRecent`, and the 139 whose target is a macro or script file rather
    than a class. `loadLut` and `openRecent` are mechanisms by ADR 0014's own
    definition — paid once, beneath a command, several rows waiting — so the *word*
    was already right and only this docstring's premise had to move. Which is the
    `NeedsDecoder` conclusion below reapplied, in the other direction: there the word
    had stopped being true, here the sentence beside it had.

    **Those rows arrived with #70, and they reach this class through `else_branch` rather
    than through a registration.** That is the shape difference worth knowing before
    reading `OPEN_SAMPLES_GAPS` below: the first kind is *registered* against a label at
    import time, because the label is in `Menus.getCommands()`; the second kind cannot be,
    because it is in no table at all, so `LADDER_GAPS` names the **rung** and the rung is
    asked at click time. Same class, same sentence shape, two different ways in.

    `NotBuilt` above says *"ij1 answers this row with `<class>`"*, which is the right
    message while PyFiji has no transcription of that class. `File ▸ Open Samples`
    is the first submenu where it would be a lie (#47): all 36 image rows are
    `ij.plugin.URLOpener`, one 25-line arm that #45's later tickets transcribe, and
    what is actually missing for 18 of them is a **mechanism** several levels below it.
    A user told *"ij1 answers this row with ij.plugin.URLOpener"* learns nothing
    about which ticket they are waiting on.

    (25 when #47 coined this, 18 now — `OPEN_SAMPLES_GAPS` is the count and this sentence
    is not, so read it there. The number moving is the whole subject of the paragraph
    below.)

    So the argument is what **PyFiji** lacks rather than what ij1 uses, and every
    future gap-naming ticket reuses it. `Executer._run_reporting` supplies the label, so
    the message only has to supply the gap: *"Not built yet: Blobs"* in the status bar
    and *"<<PyFiji: Image with Overlay is not transcribed — PyFiji has no TextRoi bounds
    from font metrics, and Arrow geometry yet>>"* in the log. (The example was `Blobs` and
    *"no GIF decoder yet"* until #57 built that row, which is the fourth time this docstring's
    example has had to move and the reason the *count* beside it is read off `len()`.)

    **This class was `NeedsDecoder` until [#58](https://github.com/aseeber/PyFiji/issues/58),
    and the word had stopped being true.** #51 noticed the strain and declined to act on
    it: three of the seven gaps then named through it were not file-format decoders
    (`CompositeImage` is a display class, the ROI decoder reads a selection out of a TIFF
    tag, `CT (16-bit DICOM)`'s was two fields of an ImageJ description), and the argument
    for keeping one word was that widening it would mean two vocabularies for one seam.
    That argument was sound and its premise expired. Two things settled it:

    - **The count moved the other way.** #52, #54 and #55 closed four of the seven, so the
      table now holds five distinct gaps rather than seven — and the docstring here went
      on saying "seven … three of which are not decoders" through all three tickets, which
      is precisely the drift a stale count causes.
    - **[#57](https://github.com/aseeber/PyFiji/issues/57) emptied the decoder half
      entirely**, and has now landed. It built the sixteen JDK-decoded rows, which were every
      remaining entry whose gap *was* a decoder. What is left is `HeLa Cells (48-bit RGB)` and
      `Image with Overlay`, both waiting on AWT font metrics — so a class called
      `NeedsDecoder` would today name nothing but non-decoders, and the rename is not a
      prediction any more.

    So the rename is not a widening — it is the word catching up with what the seam has
    always meant, which ADR 0014 already calls a **mechanism**: a thing paid once,
    beneath the command, that several rows wait on. One vocabulary still, and now a true
    one. `CONTEXT.md` carries the term; the parametrisation in `test_open_samples.py`
    renamed with it, because a test name is where a reader meets a word first.
    """

    def run(self, arg):
        # Imported here for the reason `NotBuilt.run` gives above: `Executer.run`
        # re-raises this class by identity.
        from pyfiji.ij1.shortfall import NotTranscribed

        raise NotTranscribed(f"PyFiji has no {arg} yet")


#: The three classes of [ADR 0018](../../../docs/adr/0018-refusal-classes.md), as classes —
#: *"a registration that does not run"*, which is the complement of every factory that does.
#:
#: **Here because `report_shortfall` needs the same test `command_survey.is_built` makes**,
#: and [#99](https://github.com/aseeber/PyFiji/issues/99) is where the two had to agree: the
#: shortfall sentence turns on whether the clicked row *is* the gap or merely reached one,
#: which is exactly the built/refuses split. The tool keeps its own tuple **of names**
#: because it reports on a registry it did not build and a name is all a report needs; two
#: spellings of one set is the drift `CONTEXT.md` argues against, so
#: `tests/test_plugins.py` asserts they name the same three.
REFUSALS = (NotBuilt, NeedsMechanism, NotIj1)


#: PyFiji's OWN JUDGEMENT — a fourth kind of table beside `menus.py`'s transcriptions
#: and scaffolding, and the only one here that is neither. Which **mechanism** a row is
#: waiting on is a statement about *PyFiji's* gaps, so no ij1 source and no measurement
#: can be cited for the mapping itself; what is cited below is the ij1 call each gap would
#: have to reproduce. Read it as a plan, not as evidence.
#:
#: **EMPTY, down from 25 when #47 coined the class** — `File ▸ Open Samples` has no row
#: left that answers a click with a refusal. Read the count off `len()` and not off a
#: sentence: the number has moved six times (#52 took five, #54 one, #55 two, #57 sixteen,
#: #60 the last two) and every intermediate value was written down somewhere that then
#: went stale. `CONTEXT.md`'s thirty-second caution is that failure mode, and this table is
#: where it has fired most — including in this very comment, five times.
#:
#: **The table stays.** It is the seam every future gap-naming ticket reuses, and
#: `test_open_samples.py` parametrises over it, so an empty dictionary is the honest
#: statement that there is nothing to name — not a reason to delete the mechanism. #47
#: coined it for 25 rows and the shape outlived all of them.
#:
#: TWO LESSONS FROM ROWS THAT HAVE LEFT, KEPT BECAUSE THE NEXT TABLE WILL WANT THEM
#: -------------------------------------------------------------------------------
#: **A list and not a derivation.** The sixteen rows #57 built could have been read off the
#: argument's final extension, and doing so would have cited the wrong dispatch:
#: `Opener.openURL`'s extension chain (`Opener.java:455-473`) is the **cold** path, and
#: #45's finding is that every measured row came back from `openCachedImage` before a
#: socket opened. On that path ij1 sniffs the file's first bytes (`getFileType`, `:1304`)
#: and the only extension it tests is `.gif` (`:536`).
#:
#: **And on one row the extension test would have been right, which is the sharpest version
#: of the warning** (#51). Opened rather than read by name, `ct.dcm.zip` holds one entry —
#: `ct.dcm.tif`, first four bytes 4D 4D 00 2A, a big-endian TIFF — while `cardio.dcm.zip` holds
#: `Cardio.dcm` with `DICM` at offset 128. So `CT (16-bit DICOM)` resolved through
#: `openZip` -> `openTiff` and calling its gap a DICOM decoder was a false statement about
#: the file. The lesson is not that extensions are unreliable — it is that **the derivation
#: and the name were both guesses, and only the bytes settle it.**
#: **THE LAST TWO LESSONS, FROM THE ROWS THAT LEFT IN #60**
#: -------------------------------------------------------
#: Both survivors said *"TextRoi bounds from font metrics"* and one added *"and Arrow
#: geometry"*, and both names were right about the mechanism and wrong about where the
#: work was. `HeLa Cells (48-bit RGB)` was also expected to be waiting on #52 for its
#: `img.lut`; #52 landed first, so by the time #60 opened, its whole cell but one key was
#: already reproducible and the gap was a single overlay ROI.
#:
#: And the AWT surface the gap pointed at — `docs/wayfinder/awt-peer-metrics.tsv` — was the
#: **wrong file**. It measures dialog *peers* at dialog sizes and has no `SansSerif` row at
#: all, so it could not have answered either row; #60 wrote a new probe.
#: `CONTEXT.md`'s thirty-second caution again, on a pointer rather than a count.
OPEN_SAMPLES_GAPS: dict[str, str] = {}

#: **`Find Maxima...` has left, and the other four have been re-pointed** (#106).
#:
#: `PlugInFilterRunner` is built, so *"you are waiting on PlugInFilterRunner"* stopped being
#: true of any of the five on the same day it stopped being true of the first. What each of
#: the four now waits on is one step further in and is a different mechanism per class,
#: which is the shape ADR 0014 predicted for a mechanism being paid: the queue behind it
#: does not empty, it re-forms behind the next one.
#:
#: * **`Tiff...`** waits on `ij.io.SaveDialog`. `Writer` is a plain `PlugInFilter`, so a
#:   click now reaches `Writer.run` — and the no-argument `saveAsTiff()` needs somewhere to
#:   ask for a path. `FileSaver.get_path` already names it; this row is where a user meets
#:   it.
#: * **`Gaussian Blur...`**, **`Multiply...`** and **`Divide...`** wait on
#:   `GUI.newNonBlockingDialog`. All three `showDialog`s build one, and all three refuse
#:   there — one step *earlier* than `Tiff...`, because an `ExtendedPlugInFilter`'s dialog
#:   comes before its `run`. `MaximumFinder` could be wired without it precisely because its
#:   dialog is an ordinary blocking `GenericDialog` (`MaximumFinder.java:129`), which is the
#:   difference that decided which row #106's tracer bullet could be.
#:
#: So the table now names **two** mechanisms where it named one, and the count of rows
#: waiting is unchanged at four. Read that as the honest arithmetic of paying a mechanism
#: off: 105 rows were never going to work the day the runner landed, and the one that did is
#: the one whose remaining gaps were all already built.
#:
#: WHAT THE TABLE IS FOR, WHICH HAS NOT CHANGED
#: --------------------------------------------
#: PyFiji's OWN JUDGEMENT, the same kind of table as `OPEN_SAMPLES_GAPS` above and for the
#: same reason — a row whose ij1 class PyFiji **has** must not answer with `NotBuilt`.
#:
#: `NotBuilt` says *"ij1 answers this row with `<class>`"*, which is true and useless once
#: the class is transcribed: a user told *"ij1 answers this row with
#: ij.plugin.filter.MaximumFinder"* would go looking for a transcription that already
#: exists. `NeedsMechanism`'s docstring names this exact case as its first shape — "a row
#: whose ij1 class PyFiji *has* and whose gap is further down".
#:
#: **A label lands here when its own arm is built and a mechanism is the only thing left**,
#: and not before. That is `MECHANISM_GAPS`' rule from #95, where the unit had to narrow
#: from the class to the *arm*: `ij.plugin.filter.ImageMath` backs nineteen `Process ▸ Math`
#: rows and seventeen of them are `NotTranscribed` inside the class, so those seventeen keep
#: answering `NotBuilt` with the class name, which is true of them — the class is where the
#: work would go and it has not been done.
#:
#: `Divide...` is here because `ImageMath.java:63-67` is `ip.multiply(1.0/mulValue)` behind
#: one guard: the same arithmetic, so refusing it would have been ADR 0018's lie about a
#: class PyFiji has. #95 asked for one row and two fell out of three lines.
MECHANISM_GAPS: dict[str, str] = {
    "Tiff...": "ij.io.SaveDialog",
    "Gaussian Blur...": "a non-blocking GenericDialog",
    "Multiply...": "a non-blocking GenericDialog",
    "Divide...": "a non-blocking GenericDialog",
}

#: The sixteen rows of `File ▸ Open Samples` that **open an image** — #45's whole scope,
#: landed by #49 (the first), #50 (the next ten) and #52 (the five composites). Every one
#: is `ij.plugin.URLOpener` at a sample name or an absolute URL, and every one's full
#: observable is asserted against both of Fiji's recorded cells in `tests/`.
#:
#: A set of labels and not of arguments, deliberately: the argument comes out of the
#: command table where the refusals' class name does, so this decides only *which* rows
#: are built and cannot get one of them pointed at the wrong file.
#:
#: **Disjoint from `OPEN_SAMPLES_GAPS`, and together they are all 36** — asserted in
#: `tests/test_open_samples_rows.py` and by `tools/command_survey.py --check`, because the
#: two dictionaries are the only thing standing between a row and a silent no-op.
#:
#: What each of the ten adds over the first is in #50's table: four plain 8-bit stacks at
#: four sizes, one single image (no stack band, so a `+60` frame rather than `+82`), two
#: that jump to the middle slice, two 24-bit RGB, one whose zip entry is renamed, and one
#: whose fifty planes are *frames* rather than slices.
OPEN_SAMPLES_BUILT = frozenset({
    "Bat Cochlea Volume",           # #49 — the tracer bullet
    "Bat Cochlea Renderings",
    "MRI Stack",
    "T1 Head (16-bits)",
    "T1 Head Renderings",
    "Fly Brain",
    "M51 Galaxy (16-bits)",
    "Malaria Sporozoites (9.2MB)",
    "First-instar brain (6.3MB)",
    "Sintered Alumina (2.6MB)",
    "Tracks for TrackMate (807K)",
    # #52's five — every one a `CompositeImage`, and between them the first images here
    # with more than one channel. Three are hyperstacks and so are the first with more
    # than one slider: `Mitosis (5D stack)` has three, `Confocal Series` and
    # `Organ of Corti (4D stack)` two, and the frame is 22 px taller per extra bar.
    "Confocal Series",
    "Mitosis (5D stack)",
    "Organ of Corti (4D stack)",
    "Fluorescent Cells",
    "Neuron (5 channels)",
    # #55's two, and only one of them is a DICOM. `Cardio (RGB DICOM)` is the whole of the
    # submenu's DICOM surface and the first row here whose pixels come from
    # `ij1/dicom.py`; `CT (16-bit DICOM)` was already opening through `openTiff` on 21 of
    # its 23 keys, and its last two were `FileOpener.setCalibration`'s density-calibration
    # block and a one-slice stack's derived label.
    "Cardio (RGB DICOM)",
    "CT (16-bit DICOM)",
    # **#57's sixteen — the rows with no ij1 arithmetic to transcribe.** ij1 hands the
    # bytes to the JDK and keeps what comes back, so their evidence is ADR 0015's rather
    # than a transcription's: a digest match against the effect reference, a named Pillow
    # version, and specimens chosen to discriminate. `ij1/awt_image.py` is the shim and
    # `ImagePlus.from_awt_image` the one seam all sixteen go through.
    #
    # Fifteen take `Toolkit.createImage` and one takes `ImageIO.read`, which is ij1's
    # dispatch and not a property of the formats. The eleven JPEGs split **three** ways
    # rather than two: four are one-component files that arrive from AWT already 8-bit
    # indexed, three are three-component files whose every pixel is grey and so take
    # `convertGrayJpegTo8Bits`, and four are real colour. `Blobs` and `Particles` carry an
    # inverting LUT — the class of file `Opener.java:536` says `GIF_Reader` mishandles,
    # which is why a cached GIF goes to `openJpegOrGif` instead.
    "AuPbSn 40",
    "Cell Colony",
    "Clown",
    "Dot Blot",
    "Embryos",
    "Leaf",
    "Line Graph",
    "Nile Bend",
    "TEM Filter",
    "Tree Rings",
    "Centipede Drawing (45KB)",
    "Blobs",                        # and `Ctrl+Shift+B`, from `open04="Blobs[B]"`
    "Boats",
    "Gel",
    "Particles",
    "Centipede Mivart (43KB)",      # the one row on the `ImageIO` route
    # **#60's two, and with them the submenu closes.** Both carry an overlay whose boxes
    # ij1 recomputes after `RoiDecoder` has read them: five `TextRoi` through
    # `TextRoi.updateBounds` and four `Arrow` through `Arrow.getBounds`. Neither reports a
    # class of its own to `ovlStr` — text reads as `RECTANGLE` and an arrow as `LINE` —
    # which is why #54 scoped both rows off the cell and got both wrong.
    "HeLa Cells (48-bit RGB)",      # one TextRoi; a CompositeImage since #52
    "Image with Overlay",           # thirteen ROIs, three stored types, two subtypes
})


#: The six `File ▸ Open Samples` rows **Fiji** adds that name an ij1 class — a
#: MEASUREMENT of the running Fiji's command table, read off the `entry` column of
#: `docs/wayfinder/open-samples-menu.tsv` (#47).
#:
#: **This is a command-table entry, not a menu row, and #68 is what made the difference
#: matter.** It used to be `menus.FIJI_SUBMENU_COMMANDS` beside a `FIJI_SUBMENU_ITEMS`
#: that put the rows on screen. Porting `Menus` deleted the second: five of these six come
#: from `plugins/Samples_-2.0.3.jar` and `plugins/TopoJ_-2.0.1.jar` reading their own
#: `plugins.config` ([#69](https://github.com/aseeber/PyFiji/issues/69)), so with no
#: install ij1 does not show them either and a hand-written list of them inside the ported
#: `menus.py` would be the one lie that port exists to remove. What could not go is the
#: *argument*: all six rows are **built** — their whole observable is asserted against
#: Fiji's own recorded cell — so PyFiji must know which URL each one opens.
#:
#: So they live here, in the same shape as ij1's own two rowless registrations
#: (`Menus.java:275-277`'s `Lena (68K)` and `Bridge (174K)`, transcribed in
#: `menus.add_menu_bar`): a label that answers `IJ.run` and the command finder, with no
#: row until an install supplies one. `Tracks for TrackMate (807K)` is the one of the six
#: the jar oracle names no jar for.
FIJI_SAMPLE_ROWS = {
    "Malaria Sporozoites (9.2MB)":
        'ij.plugin.URLOpener("http://samples.fiji.sc/_malaria_parasites.tif")',
    "First-instar brain (6.3MB)":
        'ij.plugin.URLOpener("http://samples.fiji.sc/first-instar-brain.zip")',
    "Centipede Drawing (45KB)":
        'ij.plugin.URLOpener("http://imagej.net/media/centipede-drawing.jpg")',
    "Centipede Mivart (43KB)":
        'ij.plugin.URLOpener("http://imagej.net/media/centipede-mivart.png")',
    "Sintered Alumina (2.6MB)":
        'ij.plugin.URLOpener("http://fiji.sc/samples/Sintered_Alumina.tif.zip")',
    "Tracks for TrackMate (807K)":
        'ij.plugin.URLOpener("http://fiji.sc/samples/FakeTracks.tif")',
}


def _register_builtins():
    """The commands PyFiji has. One line per menu row, which is the point.

    `Converter` is registered under all nine of its labels even though only
    `8-bit` is transcribed: the other eight raise `NotTranscribed` naming the ij1
    method, which is a better answer to a click than a menu row that does nothing
    and gives no reason.

    `Edit ▸ Undo` is `ij.plugin.Commands("undo")` — `Menus.java:140` is where ij1
    says so. Registered under only that one of `Commands`' **eleven** arguments, for
    the same reason: an argument with no branch raises rather than pretending. (The
    count read 31 here until #15 counted the `cmd.equals` chain; `ij1/commands.py`
    holds the correction and the two others beside it.)
    """
    from pyfiji.ij1 import duplicator, menus, url_opener
    from pyfiji.ij1.animator import Animator
    from pyfiji.ij1.commands import Commands
    from pyfiji.ij1.concatenator import Concatenator
    from pyfiji.ij1.converter import LABELS, Converter
    from pyfiji.ij1.duplicator import Duplicator
    from pyfiji.ij1.filters3d import ROWS as FILTERS_3D
    from pyfiji.ij1.filters3d import Filters3D
    from pyfiji.ij1.folder_opener import FolderOpener
    from pyfiji.ij1.image_calculator import ImageCalculator
    from pyfiji.ij1.maximum_finder import MaximumFinder
    from pyfiji.ij1.rgb_stack_merge import RGBStackMerge
    from pyfiji.ij1.url_opener import URLOpener
    from pyfiji.ij1.z_projector import ZProjector

    for label in LABELS:
        register(label, Converter, label)
    register("Undo", Commands, "undo")               # Menus.java:140
    # `Animator`'s six rows, in the order `IJ_Props.txt` declares them. Two are
    # built. The other four are registered anyway, for the reason `Converter`'s
    # eight are: a click that says *"Not built yet: Set Slice..."* in the status bar
    # beats a menu row that does nothing and gives no reason. Labels taken from the
    # props file rather than typed — `animation_01`'s `[\\]` is a Java Properties
    # escape, so the label on screen is `Start Animation [\]` with one backslash.
    register("Next Slice [>]", Animator, "next")           # stacks03
    register("Previous Slice [<]", Animator, "previous")   # stacks04
    register("Set Slice...", Animator, "set")              # stacks05
    register("Start Animation [\\]", Animator, "start")    # animation_01
    register("Stop Animation", Animator, "stop")           # animation_02
    register("Animation Options...", Animator, "options")  # animation_03
    # `stacks12`, and `IJ_Props.txt` gives it **no argument** — the one row of the
    # seventeen whose props value is a bare class name with nothing in parentheses.
    # So `run("")` is the live path and `arg == ""` is what gates the `show`
    # (`ZProjector.java:179`); a non-empty argument means a caller wants the
    # projection without a window.
    register("Z Project...", ZProjector)                   # stacks12
    # `import01`, and the second command whose props value is a bare class name. Its
    # dialog is built and answered; `run` then refuses at the opening (#40), which is
    # `FolderOpener.run`'s own boundary and what #41 replaces.
    #
    # **And it is in the menu as of #41**, which measured the submenu #40 had to
    # leave empty: `File ▸ Import` has **53** rows in Fiji, ij1's twelve and
    # forty-one of Fiji's own (`docs/wayfinder/import-menu.tsv`). So this row is now
    # reachable by click as well as by `IJ.run` and Ctrl+L, and it is the only one of
    # the fifty-three that does anything.
    register("Image Sequence...", FolderOpener)            # import01
    # `Menus.java:116`, and the third command whose props value carries an argument
    # rather than a bare class name. It is the one row of `File ▸ Open Samples` that
    # opens no image at all: it fills the sample cache, and #48's whole difficulty is
    # that this makes its observable empty — see `url_opener`'s docstring.
    #
    # Registered here rather than falling into the refusal loop below, which is what it
    # did after #47: the loop only fills gaps, so this line is what takes the row out of
    # `NotBuilt`'s hands. The other three arms of `URLOpener.run` still raise by name.
    register("Cache Sample Images ", URLOpener, "cache")   # Menus.java:116
    # `import08`, and the **empty** argument — the whole other half of `URLOpener`
    # (`:64-105`), which #56 built. The default `arg` is `""`, so this line says the same
    # thing ij1's props value does: `"URL...",ij.plugin.URLOpener` with nothing after the
    # class. It is the second of the fifty-three `File ▸ Import` rows to do anything, and
    # the only row anywhere that takes `Opener.openURL`'s **cold** path — see
    # `opener.open_url`.
    register("URL...", URLOpener)                          # import08
    # `Menus.java:112` — `File ▸ Open... ^O`, and the second of `Commands`' eleven
    # arguments to be built. Measured rather than assumed: Fiji's own command table maps
    # this label to `ij.plugin.Commands("open")` and nothing of its own
    # (`docs/wayfinder/open-dialog-env.tsv`), so the row needs no Fiji special case the
    # way `File ▸ Import`'s forty-one do.
    register("Open...", Commands, "open")                  # Menus.java:112
    # `IJ_Props.txt`'s `new01` — `"Image...[n]"`, `ij.plugin.Commands("new")`, `Ctrl+N` — and
    # the **third** of `Commands`' eleven arguments to be built (#93). The label reaches
    # `new NewImage()`, which is `openImage()`: the dialog, then `open`, which refuses at the
    # `show`. So a click gets as far as building the image and says which line remains.
    #
    # **One row, two commands.** `Commands.java:19-20` sends the same label to
    # `ij.plugin.HyperStackMaker` when Alt is held, and nothing on screen says so;
    # `Commands.new` refuses that arm by name. `IJ.alt_key_down()` is false for every PyFiji
    # gesture, so the fork is unreachable from here today.
    #
    # It is also the row whose *mechanism* three smFRET call sites already use without it:
    # `IJ.createImage(title, "16-bit black", w, h, 1)` is a separate static onto the same
    # class (`IJ.java:2297-2322`), which is why #93's build produced `ij.gui.NewImage` — a
    # class no row's `klass` column names.
    register("Image...", Commands, "new")                  # new01 · Ctrl+N
    # `Menus.java:206`, and the **first row that computes new pixels from two images**
    # (#86). A `PlugIn` with `run(String arg)`, so ADR 0008's protocol fits and no
    # `PlugInFilterRunner` is needed — unlike `Find Maxima...`, whose arithmetic is built
    # and whose row still refuses for want of one (#85, #106). The props value is a bare
    # class name with no argument, so `run("")` is the live path.
    #
    # A click with a **stack** in front raises by name: `calculate`'s menu arm asks
    # `IJ.setupDialog` for the *Process all N slices?* box, which belongs to
    # `PlugInFilter`. Every other click, and every `ImageCalculator.run(a, b, options)`
    # call, is asserted against 1040 measured rows.
    register("Image Calculator...", ImageCalculator)        # Menus.java:206
    # `IJ_Props.txt`'s `filters12` to `filters16`, and **the first rows of
    # `Process ▸ Filters` that a click reaches end to end** (#88). One class at five
    # arguments, and the label-to-argument table lives in `filters3d.ROWS` rather than
    # here: written twice, a typo in the second copy would run the *wrong statistic* under
    # the right label, which no test of the registration itself could see. Same discipline
    # as `File ▸ Open Samples`, whose argument comes out of the command table.
    #
    # `Filters3D implements PlugIn`, so ADR 0008's protocol fits and no
    # `PlugInFilterRunner` is owed: unlike `Find Maxima...`, `Tiff...` and
    # `Gaussian Blur...`, whose arithmetic is also built and whose rows all still refuse
    # (`MECHANISM_GAPS`). The props values carry an argument in parentheses, so `run("")`
    # is not the live path here — `run("mean")` is.
    #
    # A click on a **hyperstack with more than one channel** raises by name:
    # `filterHyperstack` needs `ChannelSplitter.split`, whose non-RGB branch runs a
    # `HyperStackReducer`. #88 named `RGBStackMerge.mergeHyperstacks` as the other half of
    # that refusal; #90 built it, and the row below is the same class. Every other click,
    # and every `Filters3D.filter(stack, ...)` call, is asserted against 732 measured
    # rows.
    for label, argument in FILTERS_3D.items():
        register(label, Filters3D, argument)            # filters12-filters16
    # `IJ_Props.txt`'s `color02`, and **the first row of `Image ▸ Color`** (#90). A `PlugIn`
    # with a bare class name and no argument, so `run("")` is the live path — and unlike the
    # five rows above it takes ADR 0008's protocol with nothing in parentheses at all.
    #
    # Three clicks raise by name rather than merging, each at a class this ticket did not
    # build: an RGB source with a channel past C3 wants `ZProjector.doRGBProjection`, four
    # or more channels on a single plane want `ImagePlus.flatten`, and the same `ImagePlus`
    # chosen twice wants `ij.plugin.Duplicator` (#94). A **macro** click raises too, because
    # `mergeStacks`' macro arm rewrites its own option keys. Every other click, and every
    # `RGBStackMerge.mergeChannels(images, keep)` call — which is the one smFRETanalyzer
    # makes — is asserted against 102 measured rows.
    register("Merge Channels...", RGBStackMerge)             # color02

    # `IJ_Props.txt`'s `tools_02` (#91), and the **first row of `Image ▸ Stacks ▸ Tools `**
    # a click can run — note the double space, which is the install's own and which
    # `command-inventory.tsv` measured. Another `PlugIn` at a bare class name, so `run("")`
    # is the live path and no `PlugInFilterRunner` is owed; `MECHANISM_GAPS` stays at three.
    #
    # Nothing here raises by name. `Concatenator`'s one unbuilt method is
    # `itemStateChanged`, which adjusts the dialog's own `Choice` widgets — and the wiring
    # that would call it is **omitted rather than refused**, because both of the states it
    # maintains are ones the selection loop ignores (see `concatenator.show_dialog`). So a
    # click and a macro both reach a real concatenation, and the `concatenate(imp1, imp2,
    # false)` call `smFRETSpotFinder` makes is asserted against 123 measured rows.
    register("Concatenate...", Concatenator)                 # tools_02

    # `Menus.java:196`, no argument — and **the first `PlugInFilter` row a click can run**
    # (#106). Everything before it on this list is a `PlugIn`, so `Executer.run` called
    # `plugin.run(arg)` and there was nothing else to call; this row takes `IJ.runPlugIn`'s
    # other arm and goes through `PlugInFilterRunner`, which `is_filter` decides by asking
    # for `setup`.
    #
    # **Two of the six output types refuse, and one of them is the dialog's default.**
    # `Point Selection` wants an `ij.gui.PointRoi` and `Count`/`List` a **displayed**
    # `ij.measure.ResultsTable` — the format is `results_table.py` as of #122, and what
    # is still absent is `Analyzer`'s process-wide table and `rt.show("Results")`, which
    # ADR 0020's #96 addendum leaves in map #77's fog; `dialogOutputType` starts at
    # `POINT_SELECTION` (`MaximumFinder.java:65`), so a first click with the dialog untouched
    # asks for the one output the row cannot draw. `Segmented Particles` wants the watershed
    # half #85 named. `Single Points` and `Maxima Within Tolerance` open a maxima mask, which
    # is what #106's tracer bullet is, and every one of the four refusals says which class it
    # wants.
    #
    # The whole click — the type gate, the lock, the dialog, the mask, the output's title,
    # its LUT under `Prefs.blackBackground`, and its calibration — is asserted against
    # `docs/wayfinder/pfr-reference.tsv`; the maxima themselves against
    # `find-maxima-reference.tsv`'s 1472 rows (#85).
    register("Find Maxima...", MaximumFinder)                # Menus.java:196

    # `Menus.java:183` (`Ctrl+Shift+D`), and **one label lights all three surfaces** (#94):
    # the menu bar, the ROI popup — whose fifth `ROI_POPUP_ROWS` entry is `Duplicate...` with
    # no command of its own — and Fiji's image popup, whose row carries the same label.
    #
    # It was two labels for an afternoon. `IJ_Props.txt`'s `popup06` is `Duplicate Image...`,
    # so bare ij1 does draw that; Fiji's `MacroInstaller` rebuilds the popup and does not, and
    # `command_survey.py --check` failed on the registration for exactly the right reason —
    # a label Fiji has nowhere, on none of the three surfaces. `BUILT_LABELS` carries the
    # measurement and the tier the second entry would come back at.
    #
    # `Duplicator implements PlugIn` at a bare class name, so ADR 0008's protocol fits and
    # `run("")` is the live path; `MECHANISM_GAPS` stays at three.
    #
    # **Two clicks raise by name and neither is `Duplicator`'s own arithmetic.** A
    # `RotatedRectRoi` selection wants `straightenRotatedRect` and four more classes, which
    # ADR 0007 §6 rules out — unreachable rather than refusing, because PyFiji has no such
    # `Roi` subclass to make. A non-rectangular selection that hangs off the **edge** does
    # refuse, at `ShapeRoi.and` through `java.awt.geom.Area` (`:684-687`): six rows of the
    # reference, and ij1's answer for a triangle is bounds `(-1,1,8,7)`, which is not the
    # arithmetic intersection of anything.
    #
    # Every other click, and all four public doors — which is where `ImagePlus.duplicate()`
    # and `ImagePlus.crop()` live, the two smFRETanalyzer reaches thirteen times — are
    # asserted against 545 measured rows.
    for label in duplicator.BUILT_LABELS:
        register(label, Duplicator)                          # Menus.java:183 · popup06

    # `File ▸ Open Samples` — 37 of its 42 leaves, and the submenu that needed a
    # second refusal (#47). Every one of the 37 is `ij.plugin.URLOpener` at a
    # different argument, and **after #50 this one loop decides all three outcomes**:
    # the eleven rows of `OPEN_SAMPLES_BUILT` open an image, the 25 in
    # `OPEN_SAMPLES_GAPS` name PyFiji's own missing decoder, and nothing is left over.
    # `NotBuilt` is now unreachable *through this submenu*, which is #45's whole shape —
    # it stays in the loop because the loop is what says so, and because a row Fiji adds
    # tomorrow would land there rather than silently opening nothing.
    #
    # Two sources, because the submenu has two: thirty rows from the props loop and six
    # measured off the running Fiji (`FIJI_SAMPLE_ROWS` below). `Cache Sample Images ` is
    # in neither — it is `Menus.java:116` and registered by name above. The five `.ijm`
    # macro rows are in neither either: their command-table entry names a macro file
    # rather than a class, so they are labelled, enabled and silent.
    #
    # The argument comes out of the command table through `sample_name`, not out of a
    # list written here. That is the point of doing it in the loop: the eleven arguments
    # would otherwise be transcribed twice, and a typo in the second copy would open a
    # *different sample* under the right label — the one kind of drift no test of the
    # registration itself could see.
    open_samples = dict(menus.props_commands("Open Samples"))
    open_samples.update(FIJI_SAMPLE_ROWS)
    for label, ij1_class in open_samples.items():
        if label in COMMANDS:
            continue
        if label in OPEN_SAMPLES_BUILT:
            register(label, URLOpener, url_opener.sample_name(ij1_class))
            continue
        gap = OPEN_SAMPLES_GAPS.get(label)
        if gap is None:
            register(label, NotBuilt, ij1_class)
        else:
            register(label, NeedsMechanism, gap)

    # Every remaining row of the `Image ▸ Stacks` tree and of `File ▸ Import` that
    # ij1 names a class for, refused **by that name** — see `NotBuilt` for why this
    # rather than ten modules or thirty silent rows. Registered **last and only into
    # gaps**, so the six `Animator` rows, `Z Project...` and `Image Sequence...`
    # above keep their own registrations: theirs name the unbuilt *branch*
    # (`Animator.run`'s `set` arm) where this can only name the class, which is the
    # more useful of the two messages.
    #
    # **Every row of the whole tree, as of #68** — `menus.get_commands()` is
    # `Menus.getCommands()`, the flat label-keyed table `addMenuBar` fills, so this loop
    # is *"refuse by name whatever ij1 names a class for and PyFiji has not built"* with
    # no list of submenus in it. It used to name four (`Import`, `Stacks`, `Animation_`,
    # `Tools_`) and reach them through `menus.props_commands`, which meant a row in any
    # other submenu was labelled, enabled and **silent** — the shape #39 found
    # `Edit ▸ Undo` in and the reason the sweep test exists. That class of gap is now
    # closed by construction rather than one submenu at a time.
    #
    # A row ij1 names no class for is **not** silent, and `else_branch` is why: the LUTs, the
    # recent paths, the examples and the macro rows are answered by four rungs of
    # `Executer.runCommand`'s own ladder, none of which needs a table entry. What was left
    # was `Process ▸ Repeat Command`, added with `addItem` — and as of #113 nothing is: it is
    # answered *earlier* than this loop or that ladder, in the click constructor, so it is
    # the one row neither of them has to have an opinion about. See `Executer.start`.
    #
    # **The jar rows branch here as of #69.** `menus.get_jar_file_for_menu_entry` is
    # `Menus.getJarFileForMenuEntry` — the same oracle `command-inventory.tsv`'s `jar`
    # column was measured through — and a row it names a jar for whose class is **not**
    # `ij.*` gets `NotIj1` and the jar's base name. A row it names a jar for whose class
    # *is* `ij.*` stays `NotBuilt`, because six of the 383 are exactly that and four of
    # them already run. See `NotIj1` on why the branch is on the namespace.
    register_menu_rows()


def register_menu_rows():
    """Refuse by name every row of the command table PyFiji has not built.

    Split out of `_register_builtins` by [#71](https://github.com/aseeber/PyFiji/issues/71)
    and **callable more than once**, which is the whole reason it is a function. Fiji's
    legacy bridge adds its 103 rows *after* `Menus.addMenuBar` has finished — that is why
    every one of them lands at the tail of its submenu — so `pyfiji.fiji_bridge.install`
    runs after this module has been imported and its entries would otherwise never be
    seen. Registering **only into gaps** is what makes a second call safe: every branch
    below is guarded by `label in COMMANDS`.
    """
    from pyfiji.ij1 import menus
    for label, entry in menus.get_commands().items():
        if label in COMMANDS:
            continue
        # **The bridge's two entry shapes, and they take different classes** —
        # ADR 0018's table assigns both, and #71 is where they get rows.
        #
        # `command:<a SciJava class>` is `NotIj1`: a real, named target this project does
        # not build. The sentence names the class **alone**, because there is no jar to
        # name — `Menus.getJarFileForMenuEntry` returns null for all 49, measured, since
        # they never came through a `plugins.config`.
        if entry.startswith("command:"):
            register(label, NotIj1, (entry[len("command:"):], None))
            continue
        # `script:<a path inside the install>` is `NeedsMechanism`: there is no class at
        # all, and what is owed is an interpreter. **The gap names the language**, taken
        # from the file's own extension, rather than saying "a macro interpreter" for all
        # 54: they are seven languages, and #70 established that a mechanism refusal names
        # its source rather than sharing one sentence. The whole relative path goes in the
        # message and that is safe where a jar's would not be — a `script:` entry is
        # already relative to the install, so it carries no home directory into an issue.
        if entry.startswith("script:"):
            register(label, NeedsMechanism, script_gap(entry[len("script:"):]))
            continue
        # A row whose ij1 class PyFiji **has** answers with the mechanism it is waiting
        # on, not with the class name. See `MECHANISM_GAPS`.
        if label in MECHANISM_GAPS:
            register(label, NeedsMechanism, MECHANISM_GAPS[label])
            continue
        # **The axis is the namespace, and the jar is only how the sentence names a
        # place.** #69 wrote this as `jar is not None and not entry.startswith("ij.")`
        # while saying in `docs/wayfinder/jar-plugins.md` that *"the branch is on the
        # entry's namespace, not on the fact that a jar produced the row"* — true then,
        # because a `plugins.config` was the only way a non-`ij.` class reached the table.
        #
        # [#76](https://github.com/aseeber/PyFiji/issues/76) made it false three times
        # over: `IJ1Helper.addCommand` installs five rows without writing
        # `menuEntry2jarFile`, `MenuRefresher` puts two Fiji classes in by hand, and
        # `Menus.installUserPlugin` had one all along — `wrMTrck ` out of a loose
        # `plugins/wrmtrck/wrMTrck_.class`, which was refusing as `NotBuilt` and promising
        # a ticket that will never come. ADR 0018 §2's own words decide it: `NotBuilt` is
        # *"wait for a ticket"* and `NotIj1` is *"stop waiting"*, and nothing in this
        # project is going to transcribe `fiji.plugin.trackmate.TrackMateRunner`.
        jar = menus.get_jar_file_for_menu_entry(label)
        if not entry.startswith("ij."):
            register(label, NotIj1,
                     (entry, None if jar is None else os.path.basename(jar)))
        else:
            register(label, NotBuilt, entry)


#: What a `script:` row is waiting for, by extension. The seven languages Fiji's script
#: service turns into menu rows, measured across all 54 rows
#: (`tools/bridge_rows.SCRIPT_EXTENSIONS`). `.ijm` is deliberately worded to match
#: `LADDER_GAPS["macro"]`'s mechanism — one interpreter serves both — while the other six
#: are gaps no rung of `Executer.runCommand` reaches.
SCRIPT_LANGUAGES = {
    ".ijm": "macro interpreter",
    ".js": "JavaScript interpreter",
    ".py": "Python (Jython) interpreter",
    ".bsh": "BeanShell interpreter",
    ".rb": "Ruby (JRuby) interpreter",
    ".clj": "Clojure interpreter",
    ".java": "Java compiler",
}


def script_gap(path):
    """The gap for one `script:` row, phrased to fit `NeedsMechanism`'s own frame.

    `NeedsMechanism.run` says *"PyFiji has no {arg} yet"*, so the value is a bare noun
    phrase and the whole reads *"PyFiji has no Ruby (JRuby) interpreter for
    Examples/Blobs_Demo_in_Ruby.rb yet"*. **The value is `LADDER_GAPS["macro"]`'s own word
    for `.ijm`** — one interpreter serves both, and two spellings of one mechanism would
    make the survey read as two gaps.

    An unknown extension names the file and no language, which is the honest answer: a new
    scripting language arriving on an update site should read as *"PyFiji has no
    interpreter"* rather than as the wrong language confidently named.
    """
    ext = "." + path.rsplit(".", 1)[-1] if "." in path else ""
    lang = SCRIPT_LANGUAGES.get(ext)
    if lang is None:
        return f"interpreter for {path}"
    return f"{lang} for {path}"


_register_builtins()


def run(label):
    """IJ.run(String command) reduced to its Executer call, IJ.java:325-326.

    **Synchronous, and that is the transcription** — ij1's javadoc promises the
    command has finished when this returns. Catches nothing: a `NotTranscribed`
    reaching the UI is the intended behaviour, since the alternative is a click that
    appears to work.

    An earlier version cleared the status bar first. ij1 does not, and a status
    message in ij1 really is sticky until something replaces it, so the line is
    gone.

    **`macroRunning` is set for the duration, as `IJ.java:324-327` sets it**, and it is
    not decoration: `Commands.java:24` reads it, so `File ▸ Open...` reached through this
    entry point can never take the multi-select arm. `do_command` deliberately does not
    set it, because `IJ.doCommand` is one line and sets nothing (`:287-289`) — which is
    the whole reason a click and a script can take different arms of the same fork.

    The `finally` is ij1's `:327` made safe. ij1 can put that line after `e.run()`
    because `Executer.run` catches `Throwable`; PyFiji's re-raises `NotTranscribed`
    through it, so without the `finally` one unbuilt command would leave the flag set
    for every command after it — and the symptom would be a *different* fork silently
    taking the scripted arm.
    """
    IJ.set_macro_running(True)                          # IJ.java:324
    try:
        return Executer(label).run()                    # :325-326
    finally:
        IJ.set_macro_running(False)                     # :327


def do_command(label, imp=None):
    """IJ.doCommand / ImageJ.doCommand — *"Starts executing a menu command in a
    separate thread"* (`IJ.java:287-293`, `ImageJ.java:330-332`).

    Returns the thread, immediately, having run nothing. This is the path a menu
    click and a keyboard shortcut take, and the *only* reason both exist is that a
    command which takes seconds must not freeze the window — so what makes this
    entry point correct is not what it does but what it does not wait for.
    """
    return Executer(label).start(imp)
