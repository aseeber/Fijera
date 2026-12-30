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

**The `CommandListener` chain (`:57-63`) was the first name on the NOT TRANSCRIBED list
below from #29 to [#538](https://github.com/aseeber/PyFiji/issues/538) and it is now in
`run`.** The sentence that held it there — *"each would be a lie if stubbed"* — was right
about a stub and said nothing about a build: what made it unbuildable was that no module
here could subscribe, and `ij1/event_listener.py` now does. It is also how #113 measured
this class in the first place, since a listener reads the resolution of a click and can
cancel it before anything happens, and `tools/repeat_reference.js` is that probe — so the
one bus this file carries is the one its own reference already drove.

NOT TRANSCRIBED, and each would be a lie if stubbed: the `Recorder` bracket (`:65-69`),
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

import importlib
import os
import pkgutil
import sys
import threading
import traceback

from pyfiji.ij1 import macro, recorder
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.window_manager import WindowManager

_MISSING = object()
_DICT_GET = dict.__dict__["get"]
_DICT_SETITEM = dict.__dict__["__setitem__"]
_DICT_GETITEM = dict.__dict__["__getitem__"]
_DICT_DELITEM = dict.__dict__["__delitem__"]
_DICT_CONTAINS = dict.__dict__["__contains__"]
_DICT_KEYS = dict.__dict__["keys"]
_DICT_VALUES = dict.__dict__["values"]
_DICT_ITEMS = dict.__dict__["items"]


class _LazyCommandRef:
    """Deferred reference to an `ij1` command module's `MENU_COMMAND` class.

    Stored inside `_LazyCommandDict` / `_LazyClassDict` until a caller resolves the entry
    (via `COMMANDS[label]`, `COMMANDS.get(label)`, `ANY_ARGUMENT[cls]`, etc.), avoiding
    an eager 290-module import cascade on `import pyfiji.ij1.executer` while preserving
    exact `factory is module.MENU_COMMAND` identity on every resolved lookup.
    """

    __slots__ = ("_built_labels", "_cls_name", "_mod_name", "_resolved", "_rows")

    def __init__(self, module_name, class_name, built_labels=None, rows=None):
        self._mod_name = module_name
        self._cls_name = class_name
        self._built_labels = built_labels
        self._rows = rows
        self._resolved = None

    @property
    def __module__(self):
        return self._mod_name

    @property
    def __name__(self):
        return self._cls_name

    def _materialize_cls(self):
        cls = self._resolved
        if cls is None:
            mod = importlib.import_module(self._mod_name)
            cls = mod.MENU_COMMAND
            self._resolved = cls
        return cls

    def __call__(self, *args, **kwargs):
        return self._materialize_cls()(*args, **kwargs)

    def __eq__(self, other):
        if self is other:
            return True
        if isinstance(other, _LazyCommandRef):
            return self._mod_name == other._mod_name and self._cls_name == other._cls_name
        if isinstance(other, type) and other in REFUSALS:
            return False
        return self._materialize_cls() == other

    def __hash__(self):
        return hash(self._materialize_cls())

    def __repr__(self):
        return f"<_LazyCommandRef {self._mod_name}.{self._cls_name}>"


class _LazyCommandDict(dict):
    """`COMMANDS` mapping that materializes `_LazyCommandRef` factories on first read."""

    def __getitem__(self, key):
        val = _DICT_GETITEM(self, key)
        factory = val[0]
        if isinstance(factory, _LazyCommandRef):
            resolved = (factory._materialize_cls(), val[1])
            _DICT_SETITEM(self, key, resolved)
            return resolved
        return val

    def get(self, key, default=None):
        val = _DICT_GET(self, key, _MISSING)
        if val is _MISSING:
            return default
        factory = val[0]
        if isinstance(factory, _LazyCommandRef):
            resolved = (factory._materialize_cls(), val[1])
            _DICT_SETITEM(self, key, resolved)
            return resolved
        return val

    def setdefault(self, key, default=None):
        if _DICT_CONTAINS(self, key):
            return self[key]
        _DICT_SETITEM(self, key, default)
        return default

    def pop(self, key, *args):
        if _DICT_CONTAINS(self, key):
            val = self[key]
            _DICT_DELITEM(self, key)
            return val
        if args:
            return args[0]
        raise KeyError(key)

    def popitem(self):
        k, val = dict.popitem(self)
        factory = val[0]
        if isinstance(factory, _LazyCommandRef):
            val = (factory._materialize_cls(), val[1])
        return (k, val)

    def values(self):
        for k in list(_DICT_KEYS(self)):
            self[k]
        return _DICT_VALUES(self)

    def items(self):
        for k in list(_DICT_KEYS(self)):
            self[k]
        return _DICT_ITEMS(self)

    def __eq__(self, other):
        if not isinstance(other, dict) or len(self) != len(other):
            return False
        for k in _DICT_KEYS(self):
            if not _DICT_CONTAINS(other, k):
                return False
            if _DICT_GETITEM(self, k) != _DICT_GETITEM(other, k):
                return False
        return True


class _LazyClassDict(dict):
    """`ANY_ARGUMENT` mapping that materializes `_LazyCommandRef` classes on first read."""

    def __getitem__(self, key):
        val = _DICT_GETITEM(self, key)
        if isinstance(val, _LazyCommandRef):
            resolved = val._materialize_cls()
            _DICT_SETITEM(self, key, resolved)
            return resolved
        return val

    def get(self, key, default=None):
        val = _DICT_GET(self, key, _MISSING)
        if val is _MISSING:
            return default
        if isinstance(val, _LazyCommandRef):
            resolved = val._materialize_cls()
            _DICT_SETITEM(self, key, resolved)
            return resolved
        return val

    def setdefault(self, key, default=None):
        if _DICT_CONTAINS(self, key):
            return self[key]
        _DICT_SETITEM(self, key, default)
        return default

    def pop(self, key, *args):
        if _DICT_CONTAINS(self, key):
            val = self[key]
            _DICT_DELITEM(self, key)
            return val
        if args:
            return args[0]
        raise KeyError(key)

    def popitem(self):
        k, val = dict.popitem(self)
        if isinstance(val, _LazyCommandRef):
            val = val._materialize_cls()
        return (k, val)

    def values(self):
        for k in list(_DICT_KEYS(self)):
            self[k]
        return _DICT_VALUES(self)

    def items(self):
        for k in list(_DICT_KEYS(self)):
            self[k]
        return _DICT_ITEMS(self)

    def __eq__(self, other):
        if not isinstance(other, dict) or len(self) != len(other):
            return False
        for k in _DICT_KEYS(self):
            if not _DICT_CONTAINS(other, k):
                return False
            if _DICT_GETITEM(self, k) != _DICT_GETITEM(other, k):
                return False
        return True


#: label -> (factory, argument). Populated by `register`; see `_register_builtins`.
COMMANDS: dict[str, tuple] = _LazyCommandDict()

#: label -> the command-table entry `register_menu_rows` **derived that label's answer from**,
#: and nothing else is in here ([#151](https://github.com/aseeber/PyFiji/issues/151)).
#:
#: **It was called `REFUSED_FROM` until [#181](https://github.com/aseeber/PyFiji/issues/181),
#: and the rename is the finding rather than tidying.** Every one of its labels was a refusal
#: for as long as the loop had no branch that could make a row run, so the old name and the
#: property it stood for were indistinguishable — and `tests/` had committed the narrower one
#: (*"every recorded label is a live refusal"*). `ANY_ARGUMENT` adds one row that this loop
#: registers as a **run**, still off an entry, so the invariant went false while the name went
#: on being true of 719 of this record's 720 labels — read with the install, where the one
#: exception exists. It is the map's own caution about a claim that expires quietly, at the
#: smallest scale there is: one row, and only when an install is read.
#:
#: PyFiji keeps two structures where ij1 keeps one. ij1's `Executer` asks
#: `Menus.getCommands()` at *click* time, so a mechanism that retargets an entry is followed
#: for free; `COMMANDS` above is read at click time too but *written* at registration time,
#: so it can hold an answer the table has since contradicted. That is not hypothetical —
#: `MenuRefresher.overrideCommands` retargets two rows after `register_menu_rows` has already
#: refused them, and both went on naming ij1's class.
#:
#: **This is the smallest thing that makes the registry a function of the table rather than
#: of when it was read.** Keyed only by the labels *that loop* answered, because those are the
#: only ones whose answer is derived from an entry: a declared row's factory comes from a
#: module's `MENU_ROWS`, and re-deriving it from the table would replace `URLOpener` on every
#: `File ▸ Open Samples` row that works. So absence from this record is what protects
#: a declared row, and `register_menu_rows`' guard reads it as *"equal, so skip"*.
DERIVED_FROM: dict[str, str] = {}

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

#: `Executer.listeners` (`Executer.java:21`), `private static Vector` — **the one of ij1's
#: four listener registries that is not a notification.** A `CommandListener` is handed the
#: command string and hands one *back* (`CommandListener.java:14`): return it and ij1 runs
#: it, return a different one and ij1 runs **that**, return `null` and ij1 runs **nothing**.
#: So this list sits in the control flow of every command in the tree rather than beside it,
#: which is why `event_listener.py` called it the expensive member of the four long before
#: there was a list here to be expensive.
#:
#: `Executer.listener` at `:20` — a `private static CommandListener` singular, beside the
#: `Vector` — has **no reader and no writer anywhere in ij1**
#: (`grep -n "listener" ij/Executer.java` gives the declaration and nothing else), so it is
#: declared here as an absence rather than as a field: a second slot that predates the vector
#: and that nothing has used since.
_command_listeners: list = []


def add_command_listener(listener):
    """`Executer.addCommandListener(CommandListener)`, Executer.java:265-267.

        listeners.addElement(listener);

    Module-level over a module-level list because ij1's is a `static` over a `static`: one
    chain per process, consulted by every `Executer`, which is what `get_command` and
    `set_as_repeat_command` are the other two instances of in this file.
    """
    _command_listeners.append(listener)                              # :266


def remove_command_listener(listener):
    """`Executer.removeCommandListener(CommandListener)`, Executer.java:270-272.

        listeners.removeElement(listener);

    `Vector.removeElement` on an absent element is `false` and not an exception, which the
    membership test reproduces — `ij.Ij.remove_event_listener` says why that matters.
    """
    if listener in _command_listeners:                               # Vector.removeElement
        _command_listeners.remove(listener)                          # :271


def get_listener_count():
    """`Executer.getListenerCount()`, Executer.java:274-276 — `return listeners.size()`.

    Public in ij1 with **no caller in ij1**, which is why it is here: it is the only way a
    macro or a plugin can ask whether anything is intercepting commands, and transcribing a
    registry without its size accessor would leave `Executer`'s public surface one method
    short of the three it actually offers.
    """
    return len(_command_listeners)                                   # :275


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

        # `:57-63` — the `CommandListener` chain, and **the only listener bus in ij1 that
        # can change what happens next**::
        #
        #     if (listeners.size()>0) synchronized (listeners) {
        #         for (int i=0; i<listeners.size(); i++) {
        #             CommandListener listener = (CommandListener)listeners.elementAt(i);
        #             command = listener.commandExecuting(command);
        #             if (command==null) return;
        #         }
        #     }
        #
        # Three things are transcribed and each is load-bearing. The assignment is ij1's:
        # `command` is **rewritten** by every listener in turn, so the second listener sees
        # the first one's answer and the label that finally reaches `COMMANDS` below need
        # not be the label that was clicked. The `None` test is a cancel and it returns
        # before the lookup, the recorder and the `finally`, so a cancelled command leaves
        # the temp current image exactly as `:55-56`'s empty-slot return does. And the
        # `listeners.size()>0` guard is ij1's own hot-path test, kept because this runs
        # above **every** command in the tree.
        #
        # The index loop is `ij.Ij.notify_event_listeners`' and for its reason: ij1 re-reads
        # `size()` each turn, so a listener may unsubscribe from inside its own callback.
        if _command_listeners:                                      # :57
            i = 0
            while i < len(_command_listeners):                      # :58
                listener = _command_listeners[i]                    # :59
                self.command = listener.command_executing(self.command)   # :60
                if self.command is None:                            # :61
                    return None
                i += 1

        # **The `Recorder` bracket, `Executer.java:65-69`** — and it is the whole of what a
        # menu command contributes to a recorded macro.
        # [#597](https://github.com/aseeber/PyFiji/issues/597).
        #
        # Read once into a local and not twice, because `IJ.recording()` is a read of a
        # static the command itself can change: `Plugins ▸ Macros ▸ Record...` sets it and
        # closing the window clears it, so a command that opens or closes the recorder would
        # otherwise take the opening half of this bracket without the closing half or the
        # other way round. ij1 calls `IJ.recording()` once for the same reason (`:65`).
        #
        # **There is no `finally`, and that is ij1's.** `saveCommand` is the statement after
        # `runCommand` inside the `try` (`:67-68`), so a command that throws never writes
        # its line — the statics are cleared by the *next* `setCommand` instead. Two
        # consequences a reader should not have to derive: a refusing row records nothing,
        # which is why no row of `MECHANISM_GAPS` can contribute to a macro; and a row whose
        # dialog recorded options and whose body then threw leaves those options to be
        # discarded rather than attached to the next command.
        recording = IJ.recording()                          # :65
        if recording:
            recorder.set_command(self.command)              # :66

        entry = COMMANDS.get(self.command)
        plugin = None
        try:
            if entry is None:
                # The ladder is inside ij1's bracket too (`runCommand` is one call and handles
                # the unknown-label rungs), so the closing half is here as well.
                result = else_branch(self.command, self.repeating_command)
                if recording:
                    recorder.save_command()                 # :68
                return result
            factory, arg = entry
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
            if recording:
                recorder.save_command()                     # :68
        except NotTranscribed:
            raise
        except Exception:                                   # :74 — catch(Throwable)
            IJ.show_status("")                              # :75
            IJ.show_progress(1.0)                           # :76 — showProgress(1,1)
            imp = WindowManager.current_image               # :77
            if imp is not None:
                imp.unlock()                                # :78
            # :85-117 opens a TextWindow("Exception", ..., 500, 340), and **PyFiji has
            # had one since [#483](https://github.com/aseeber/PyFiji/issues/483)** —
            # `ui/text_window.py`. The trace still goes to IJ.log, and the reason is no
            # longer the missing class: this handler runs on whatever thread `Executer`
            # started, `text_window.open_window` reaches Qt through
            # `ui/main_window._open_text_window`, and a *second* failure inside the
            # recovery path for a first one is the worst place in the tree to add a
            # thread hop. `ui/main_window` sinks the log and the user sees the trace
            # either way. The one observable difference is that ij1's exception report is
            # a window in `WindowManager.getNonImageTitles()` and this one is not, which
            # is the shape of the ticket that would move it. Not swallowed and not
            # re-raised: re-raising from a worker thread prints to stderr and dies where
            # nobody looks, which is the failure this handler exists to prevent.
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
    makes first**, so the two cannot disagree about it — `REFUSALS` above is that set spelled
    as classes. What the tool has and this does not is the *second* half, added by
    [#141](https://github.com/aseeber/PyFiji/issues/141): a per-label `BUILT_LABELS` lookup, so
    the survey can call a row unbuilt whose class is transcribed. That asymmetry is correct
    rather than drift — this function runs *after* a `NotTranscribed` has been raised and the
    sentence it writes already names the arm, so it needs no table to predict which arms raise.
    A label with **no table entry** counts as *the row is the gap*: `ui/main_window`'s
    `<popup>` caller reaches here with a label `COMMANDS` has never held, and that row's own
    mechanism really is what is missing.

    Returns `None`, which is what `_run_reporting` returned here and what a caller with
    nothing to hand back should give.
    """
    entry = COMMANDS.get(command)
    # **The one refusal whose two sentences are different ones**, and #99's own finding is why:
    # *"the wrong clause was `Not built yet`"*. There it was wrong about **which** thing was
    # unbuilt; here it would be wrong about *yet* — a row `NoFaithfulForm` answers has no
    # ticket coming, so a status line promising one contradicts the class in four words. The
    # log line drops *"is not transcribed"* for the same reason: the row is not waiting to be.
    if entry is not None and entry[0] is NoFaithfulForm:
        IJ.show_status(f"No faithful form: {command}")
        IJ.log(f"<<Fijera: {command} — {exc}>>")
        return None
    if entry is None or entry[0] in REFUSALS:
        IJ.show_status(f"Not built yet: {command}")
        IJ.log(f"<<Fijera: {command} is not transcribed — {exc}>>")
        return None
    IJ.show_status(f"{command}: {exc}")
    IJ.log(f"<<Fijera: {command} reached something not transcribed — {exc}>>")
    return None


#: PyFiji's OWN JUDGEMENT, like `OPEN_SAMPLES_GAPS` below — which **mechanism** each rung
#: of `Executer.runCommand`'s `else` branch is waiting on. Keyed by the rung, in ij1's own
#: order, because the order is load-bearing: a label two rungs could claim goes to the
#: earlier one, so `Save As JPEG... [j]` is a macro and not an example even though nothing
#: about the label says so.
LADDER_GAPS = {
    #: `MacroInstaller.runMacroCommand` (`MacroInstaller.java:466-479`) — the installer
    #: keeps `pgm` and `macroStarts` and hands them to a `MacroRunner`. Installed `.ijm` /
    #: `.txt` macro files under `macros/` or `plugins/` now run via `Macro_Runner.run_macro_file`,
    #: while in-memory `MacroInstaller` entries (`menus.macro_names()`) without a file on disk
    #: still keep only the names and not the program. Also read by `macro_installer.popup_action_performed`.
    "macro": "macro interpreter",
    #: `Editor.openExample` (`Editor.java:959-994`) — local `.ijm` and `.py` examples under
    #: `macros/Examples/` now open in `Editor`; non-Python JVM script examples (`.js`, `.bsh`,
    #: `.java`) and examples absent locally (which ij1 fetches from `wsr.imagej.net`) still refuse.
    "example": "script editor",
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

    PyFiji runs installed `.ijm`/`.txt` macro files via `Macro_Runner().run_macro_file`,
    `load_lut` (`Executer.java:211-238`) via `LutLoader().run(path)`, `open_recent`
    (`Executer.java:242-252`) via `opener.open`, local `.ijm`/`.py` examples via
    `open_example` into `Editor`, and `repeating` (`Executer.java:176-177`) via
    `Macro_Runner().run_macro(cmd, "")`. Remaining unbuilt arms (in-memory
    `MacroInstaller` declarations without a file on disk, non-Python JVM script examples,
    and remote examples absent under `macros/Examples/`) answer with `NeedsMechanism` —
    [ADR 0018](../../../docs/adr/0018-refusal-classes.md), and `LADDER_GAPS` above is what
    each names.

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
      *Assign to Repeat Command*. Every rung above misses, and this one runs it as a macro
      via `Macro_Runner().run_macro(cmd, "")`.

    Returns whatever the rung's plugin returned, so the caller cannot tell a table hit
    from a ladder hit — which is `runCommand`'s own shape, since both arms just `return`.
    """
    if run_macro_command(cmd):                                  # :155-156
        return None
    if load_lut(cmd):                                           # :158-159
        return None
    if open_recent(cmd):                                        # :161-162
        return None
    if open_example(cmd):                                       # :165-167
        return None
    if cmd and cmd.endswith((".rb", ".clj")):
        return NeedsMechanism().run(script_gap(cmd))
    # `:169-176` — the three aliases. See above: nothing to redirect to yet.
    if repeating:                                               # :176-177
        from pyfiji.ij1.macro_runner import Macro_Runner

        return Macro_Runner().run_macro(cmd, "")
    if not extra_command(cmd):                                  # :179
        # `:180` — the ladder's last word. A bare message, so `IJ.error(String)`: it
        # aborts (`IJ.java:823-829`), and under a macro `Functions.do_run` turns that
        # abort into `Macro Error: Unrecognized command: "…" in line N`, which is what
        # 1.54p prints (`.scratch/gate0/m2/canaries.json`'s `canary_unknown_cmd`).
        IJ.error(f'Unrecognized command: "{cmd}"')
    return None


def extra_command(cmd):
    """`Executer.extraCommand`, `Executer.java:187-198` — **one retired label kept alive.**

    `IJ_Props.txt`'s `popup06=Duplicate Image...` names a command no table carries
    (`duplicator.BUILT_LABELS` is where that is measured), so ij1 catches the label here,
    just before it would call it unrecognized, and re-runs it as `Duplicate...` with the
    selection ignored once. With no image it is `IJ.noImage()`. Returns whether the label
    was claimed.
    """
    if cmd != "Duplicate Image...":                             # :188
        return False                                            # :196-197
    from pyfiji.ij1 import duplicator

    imp =WindowManager.current_image                           # :189
    if imp is not None:                                         # :190
        duplicator.ignore_next_selection_once()                 # :191
        run_with_options("Duplicate...", "", imp)               # :192
    else:
        IJ.no_image()                                           # :194
    return True                                                 # :195


def is_repeat(cmd):
    """`cmd.startsWith("Repeat")`, `Executer.java:37` — the click constructor's first test.

    **One function for four call sites**, which is the whole reason it exists rather than
    being four `startswith` calls: `Executer.start` takes the branch, `answers` reports
    that the branch is an answer, `owes_a_ticket` subtracts the row from the mark's
    population, and `tools/command_survey.py`'s `classify_row` files the row under it. #114
    spent a mutation pass on exactly this shape — a three-way classification duplicated in
    two places, where the mutant kept landing on the copy the suite never reaches. It was
    three until [#285](https://github.com/aseeber/PyFiji/issues/285), and the fourth arrived
    for the reason the first three did: a `startswith("Repeat")` spelled a fourth time is a
    fourth thing to get wrong about `Repeat a Recent Command`.

    A **prefix**, and case-sensitive, both measured rather than assumed: `Repeat a Recent
    Command` takes this branch (case `E_recent_prefix`), bare `Repeat` would too
    (`F_prefix_bare`), and `repeat command` does not (`G_prefix_case`).
    """
    return cmd is not None and cmd.startswith("Repeat")


def _resolve_macro_file(cmd):
    """Resolve an installed `.ijm` or `.txt` macro file under `macros/` or `plugins/`.

    Returns an absolute path when a matching `.ijm` or `.txt` file exists, or `None`.
    Never resolves `.py` or JVM script files (ADR 0020 reserves undeclared `plugins/*.py`
    as refused Jython scripts).
    """
    if not cmd:
        return None
    lower = cmd.lower()
    base_name = os.path.basename(cmd)
    if "." in base_name and not lower.endswith((".ijm", ".txt")):
        return None
    from pyfiji.ij1 import menus

    candidates = []
    macros_dir = menus.macros_path()
    plugins_dir = menus.plugins_path()
    norm = cmd.replace("\\", "/")
    in_examples = norm.startswith("Examples/")
    for root, allow in ((macros_dir, not in_examples), (plugins_dir, True)):
        if not root or not allow:
            continue
        if lower.endswith((".ijm", ".txt")):
            candidates.append(os.path.join(root, cmd))
        else:
            candidates.append(os.path.join(root, cmd + ".ijm"))
            candidates.append(os.path.join(root, cmd + ".txt"))
            if " " in cmd:
                underscored = cmd.replace(" ", "_")
                candidates.append(os.path.join(root, underscored + ".ijm"))
                candidates.append(os.path.join(root, underscored + ".txt"))
    for path in candidates:
        if os.path.isfile(path):
            return os.path.abspath(path)
    return None


def run_macro_command(cmd):
    """`Executer.runCommand` rung 1 (`Executer.java:155-156`, `MacroInstaller.java:466-479`).

    Runs an installed `.ijm`/`.txt` macro file under `macros/` or `plugins/` via
    `Macro_Runner().run_macro_file(path, "")`. When `MacroInstaller.is_macro_command(cmd)`
    matched an in-memory `macro "..."` declaration with no file on disk, refuses with
    `LADDER_GAPS["macro"]` because `MacroInstaller` keeps only the names and not `pgm`.
    """
    from pyfiji.ij1 import macro_installer
    from pyfiji.ij1.macro_runner import Macro_Runner

    in_installed_names = bool(cmd) and macro_installer.is_macro_command(cmd)
    path = _resolve_macro_file(cmd)
    if path is not None:
        Macro_Runner().run_macro_file(path, "")
        return True
    if in_installed_names:
        NeedsMechanism().run(LADDER_GAPS["macro"])
    return False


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
    return (macro_installer.is_macro_command(cmd)
            or _resolve_macro_file(cmd) is not None
            or lut_exists(cmd)
            or is_recent_path(cmd)
            or is_example(cmd))


def _lut_path(name):
    """`Executer.loadLut`'s **five spellings**, `Executer.java:211-230`, returning the path
    of the first existing `.lut` file in `luts/`, or `None`."""
    from pyfiji.ij1 import ij
    if not name:
        return None
    luts = ij.get_directory("luts")                             # :212
    if luts is None:
        return None
    candidates = [name.replace(" ", "_") + ".lut",              # :212
                  name + ".lut",                                # :215
                  name.lower().replace(" ", "_") + ".lut"]      # :219
    if name[0].islower():                                       # :222
        candidates.append(name[0].upper() + name[1:] + ".lut")  # :223-224
    if name.lower() == "viridis":                               # :226
        candidates.append("mpl-viridis.lut")                    # :227
    for candidate in candidates:
        path = luts + candidate
        if os.path.exists(path):
            return path
    return None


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
    """
    return _lut_path(name) is not None


def load_lut(name):
    """`Executer.loadLut`, `Executer.java:211-238` — open a `.lut` file from `luts/` and
    apply it via `LutLoader`.

    Preserves `OpenDialog.getLastDirectory()` across the load (`:232-234`) and runs
    `LutLoader().run(path)` (`Opener.java:117-118`) inside `IJ.macro_running` so the
    palette applies to `WindowManager.current_image` (or builds a headless `loader.image`
    when no image is open) without popping a window or moving the chooser directory.
    """
    path = _lut_path(name)
    if path is None:
        return False
    from pyfiji.ij1 import lut_loader, open_dialog

    last_dir = open_dialog.get_last_directory()                 # :232
    was_macro = IJ.macro_running()                              # IJ.java:1957
    IJ.set_macro_running(True)
    try:
        lut_loader.LutLoader().run(path)                        # :233 -> Opener.java:117-118
    finally:
        IJ.set_macro_running(was_macro)
        open_dialog.set_last_directory(last_dir)                # :234
    return True                                                 # :235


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


def open_recent(cmd):
    """`Executer.openRecent`, `Executer.java:242-252` — open a `File ▸ Open Recent` entry.

        Menu menu = Menus.getOpenRecentMenu();
        if (menu==null) return false;
        for (int i=0; i<menu.getItemCount(); i++) {
            if (menu.getItem(i).getLabel().equals(cmd)) {
                IJ.open(cmd);
                return true;
            }
        }
        return false;

    Uses `is_recent_path` (`:243-246`) to test membership in `Menus.getOpenRecentMenu()`,
    expands a leading `~` or relative path via `opener.make_full_path` (`Opener.java:96`),
    reports a missing local file through `IJ.error("Opener", ...)` (`Opener.java:155-169`)
    instead of falling into `open_image`'s `UNKNOWN` refusal, and otherwise opens the path
    through `opener.open` with `macroRunning` set as `IJ.open(String)` does
    (`IJ.java:1957-1962`). Returns `True` when `cmd` matched a recent-menu entry.
    """
    if not is_recent_path(cmd):                                 # :243-246
        return False                                            # :244, :251
    from pyfiji.ij1 import opener

    path = os.path.expanduser(cmd) if cmd.startswith("~") else cmd
    is_url = "://" in path or "file:/" in path                  # Opener.java:87
    full_path = path if is_url else opener.make_full_path(path) # Opener.java:96
    if not is_url and not os.path.exists(full_path):            # Opener.java:155-169
        display = os.path.basename(full_path) if len(full_path) > 64 else full_path
        msg = "File not found:"
        if len(display) <= 64:
            msg += " \n" + display
        IJ.error("Opener", msg)
        return True                                             # :248
    was_macro = IJ.macro_running()                              # IJ.java:1957
    IJ.set_macro_running(True)
    try:
        opener.open(full_path)                                  # :247 -> IJ.java:1961
    finally:
        IJ.set_macro_running(was_macro)                         # IJ.java:1962
    return True                                                 # :248


def is_example(cmd):
    """`Editor.openExample`'s own guard, `Editor.java:960-966`.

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
    return cmd is not None and cmd.endswith((".ijm", ".java", ".js", ".bsh", ".py"))  # :960-966


def _resolve_example_file(cmd):
    """Locate a local example script under `<imagej>/macros/Examples/` for `.ijm`/`.py`."""
    from pyfiji.ij1 import ij, menus

    norm = cmd.replace("\\", "/")
    if norm.startswith(("plugins/", "/")) or ".." in norm.split("/"):
        return None
    macros_dir = menus.macros_path()
    if macros_dir is None:
        ij_dir = ij.get_directory("imagej")
        if ij_dir:
            macros_dir = os.path.join(ij_dir, "macros")
    if not macros_dir:
        return None
    examples_dir = os.path.join(macros_dir, "Examples")
    if not os.path.isdir(examples_dir):
        return None
    subdirs = ("Macro", "Plots", "Tools", "") if cmd.endswith(".ijm") else ("Python", "")
    candidates = [os.path.join(examples_dir, cmd)] if "/" in norm else [
        os.path.join(examples_dir, sub, cmd) if sub else os.path.join(examples_dir, cmd)
        for sub in subdirs
    ]
    for path in candidates:
        if os.path.isfile(path):
            return os.path.abspath(path)
    return None


def open_example(cmd):
    """`Editor.openExample(String)`, `Editor.java:959-994` — open a local example in `Editor`.

    Non-Python JVM script examples (`.js`, `.bsh`, `.java`) refuse by name via
    `NeedsMechanism`. `.ijm` and `.py` examples found under `<imagej>/macros/Examples/`
    open into `Editor` via `editor.open_editor` + `ed.open` (running when
    `prefs.auto_run_examples()` and `"_Tool"` is absent from `cmd`); examples absent locally
    refuse via `NeedsMechanism` rather than fetching from `wsr.imagej.net`.
    """
    if not is_example(cmd):                                     # :965-966
        return False
    if cmd.endswith((".js", ".bsh", ".java")):                  # :960-962
        ext = "." + cmd.rsplit(".", 1)[-1]
        lang = SCRIPT_LANGUAGES.get(ext, "script interpreter")
        return NeedsMechanism().run(f"{lang} ({LADDER_GAPS['example']}) for {cmd}")
    path = _resolve_example_file(cmd)
    if path is None:
        return NeedsMechanism().run(
            f"{LADDER_GAPS['example']} (remote example fetch for {cmd})")
    from pyfiji.ij1 import editor, prefs

    options = editor.MENU_BAR + editor.RUN_BAR                  # :970
    is_macro = cmd.endswith(".ijm")                             # :964
    if is_macro:                                                # :971
        options += editor.INSTALL_BUTTON                        # :972
    ed = editor.open_editor(24, 70, 0, options)                 # :968-974
    if ed is not None:
        ed.open(os.path.dirname(path) + os.sep, os.path.basename(path))   # :990
        if "_Tool" not in cmd and prefs.auto_run_examples():    # :967, :991
            ed.run_script()                                     # :992
    return True                                                 # :993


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
    `factory.__name__ in REFUSALS` first, so a third entry with no rows behind it would have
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
    `ij.plugin.URLOpener`, one 25-line arm that #45's later tickets transcribe, and what
    was actually missing for most of them was a **mechanism** several levels below it.
    A user told *"ij1 answers this row with ij.plugin.URLOpener"* learns nothing
    about which ticket they are waiting on.

    (25 rows when #47 coined this and none now — `OPEN_SAMPLES_GAPS` is the count and this
    sentence is not, so read it there. The number moving is the whole subject of the
    paragraph below, and this parenthesis is where it moved without being read: it said
    *"18 now"* through the **29 commits to this very file** that followed #60 emptying the
    table, inside the clause telling the reader not to trust it.
    [#152](https://github.com/aseeber/PyFiji/issues/152) — disclaiming a number is not the
    same as not writing one down.)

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


class NoFaithfulForm:
    """NOT a transcription — what a row answers when **no faithful form of it exists** in
    PyFiji, and the reason is the row's own rather than a gap in the schedule.

    [ADR 0018](../../../docs/adr/0018-refusal-classes.md)'s fourth class and
    [#151](https://github.com/aseeber/PyFiji/issues/151)'s, and the **first whose membership
    is authored rather than derived** — which is the whole of what is new about it. The other
    three are decided by a property something can be asked at run time: has PyFiji
    transcribed the class, is the entry's namespace `ij.`, is a mechanism the honest name.
    That is §2's naming rule, and it is why `NotIj1` is called what it is — *"a property of
    the target PyFiji can check"*. Nothing PyFiji can check separates this row from the other
    435 ij1-backed leaves; *"PyFiji is not a JVM"* is true of all 436. So the population is
    `NO_FAITHFUL_FORM` below, and the name says **ruling** rather than property because a
    ruling is what an author writes.

    **The promise is the axis, and this one's is the only *never* that is also ij1's row.**
    `NotBuilt` says *"wait for a ticket"*; `NeedsMechanism` says *"wait for a mechanism"* and
    its sentence ends in `yet`; `NotIj1` says *"stop waiting"* about a class in somebody
    else's jar. This says *"stop waiting, and the class is ours"* — so `NotIj1` would be
    false by its own definition and `NotBuilt` would promise a ticket nobody can write, which
    is the [#76](https://github.com/aseeber/PyFiji/issues/76) defect shape.

    **One row, and it is `Help ▸ Update ImageJ...`.** `ij.plugin.ImageJ_Updater("")` finds the
    running jar through `getClass().getResource("/ij/IJ.class")` (`ImageJ_Updater.java:23`),
    reads `jars/list.txt` off `wsr.imagej.net`, then saves the chosen build over it
    (`:77-78`). PyFiji has no `ij.jar` and will not grow one — the whole project is the
    transcription that replaces it — so there is nothing for a faithful form of this row to
    overwrite. `Help ▸ Refresh Menus` is the **same class** at `arg="menus"` and is ordinary
    `NotBuilt`: it calls `Menus.updateImageJMenus()` and touches no jar. That pair is why the
    ruling is per row and not per class.

    **The instrument declined it too, independently**, which is the corroboration rather than
    the argument: `command-effects.tsv` marks the row `NOT RUN` — *"excluded: rewrites
    IJ_Prefs.txt, overwrites the running ij-1.54p.jar, then System.exit(0)"* — so it is also
    one of [ADR 0014](../../../docs/adr/0014-evidence-tiers.md)'s four rows that are
    irreducible *for the instrument*. Those are different notions and the overlap here is
    one row: `File ▸ Print...` is irreducible for the instrument and perfectly buildable
    (`QPrinter` exists), and `ij.plugin.JavaProperties` prints JVM state that has a Python
    analogue with different values — a fidelity question, not an impossibility.

    **A ruled row leaves the backlog**, which no other refusal does. `command_survey.is_built`
    calls all four unbuilt, so #147's precedent is that a refused row changes bucket *inside*
    the backlog; #151 decided this one leaves, because the backlog means *rows still to build*
    and nothing will ever build this. `PARTITION` keeps it — a click still reaches something —
    and `BACKLOG` does not, so the Destination reads **435 to build, 436 to answer**.
    """

    def run(self, arg):
        # Imported here for the reason `NotBuilt.run` gives above: `Executer.run`
        # re-raises this class by identity.
        from pyfiji.ij1.shortfall import NotTranscribed

        # **No `yet`, and that is the whole sentence design.** The other three refusals all
        # carry a schedule — two say *wait* and `NeedsMechanism` says the word outright — so
        # the one thing this sentence must not do is read like one of them. `report_shortfall`
        # below has the matching half: its status line says *"Not built yet"* for every other
        # refusal and would contradict this in four words.
        raise NotTranscribed(f"no faithful form of this row exists: {arg}")


#: The four classes of [ADR 0018](../../../docs/adr/0018-refusal-classes.md), as classes —
#: *"a registration that does not run"*, which is the complement of every factory that does.
#:
#: **Here because `report_shortfall` needs the same test `command_survey.is_built` makes
#: first**, and [#99](https://github.com/aseeber/PyFiji/issues/99) is where the two had to
#: agree: the
#: shortfall sentence turns on whether the clicked row *is* the gap or merely reached one,
#: which is exactly the built/refuses split. The tool keeps its own tuple **of names**
#: because it reports on a registry it did not build and a name is all a report needs; two
#: spellings of one set is the drift `CONTEXT.md` argues against, so
#: `tests/test_plugins.py` asserts they name the same four.
#:
#: **`NoFaithfulForm` joins with rows already behind it**, which is the rule §4 set and #69
#: followed for `NotIj1`: a fourth entry with no rows would be inert rather than wrong,
#: because `is_built` tests this set first — and an inert entry that looks like coverage is
#: ADR 0014's fifteenth caution.
REFUSALS = (NotBuilt, NeedsMechanism, NotIj1, NoFaithfulForm)


#: PyFiji's OWN JUDGEMENT, and the **only** table here whose entries no property decides —
#: label to the ruling its refusal states. `MECHANISM_GAPS` is authored too but its rows are
#: *waiting*; a row here is not, so nothing upstream will ever remove an entry and nothing
#: downstream will ever add one. That makes it the one table in this module that can only
#: grow by somebody typing in it, which is why both directions are asserted:
#: `command_survey.report_ruled_rows` fails if a row reaches `NoFaithfulForm` without an
#: entry **or** if an entry classifies no row.
#:
#: **The ruling names ij1's class and the thing PyFiji has not got**, in that order, because
#: the reader's question is *why never* and the answer is a missing artefact rather than a
#: missing transcription. Read the count off `len()` — one, and #151's finding is that
#: the ticket which asked for the class named two *different* rows, neither of which belongs
#: here: `Edit ▸ Options ▸ Compiler...` is an ordinary invariant-tier build whose cell is
#: already committed, and `Plugins ▸ Macros ▸ Edit...` waits on the Script Editor.
NO_FAITHFUL_FORM: dict[str, str] = {
    # `ImageJ_Updater.java:23` locates the jar, `:60-66` reads `jars/list.txt` off
    # `wsr.imagej.net`, `:77-78` calls `Prefs.savePreferences()` then `saveJar(file, jar)`
    # over the running file. Every step is faithful except the one that cannot be: the file.
    "Update ImageJ...": "ij.plugin.ImageJ_Updater overwrites the running ij.jar, "
                        "and PyFiji has none to overwrite",
}


def is_built(factory, label):
    """Does a click on **this label** actually run something?

    A refusal is registered exactly like a command and differs only in what it does when
    clicked, which is the point of ADR 0008's registry — so the first half of the
    distinction has to be drawn on the class, and it is drawn in one place.

    **THE CLASS WAS THE WHOLE TEST UNTIL #141, AND IT OVERSTATED BY ELEVEN ROWS.** The
    predicate took a factory alone and returned `factory not in REFUSALS`, so a class
    registered under many labels counted as built for all of them. Two classes dispatch on
    the argument: `ij.plugin.Converter` under nine `Image ▸ Type` labels
    (`Converter.java:38-41`), of which `8-bit` (#59) and `32-bit` (#92) reach the pixels,
    and `ij.plugin.Animator` under six `Image ▸ Stacks` labels (`Animator.java:44-81`), of
    which `start` and `stop` do. **Eleven rows read as running and raise `NotTranscribed`
    when clicked**, measured by clicking each one.

    So the second half is drawn on the **module**: every module registering more than one
    label declares `BUILT_LABELS` (`ROW_DECLARATIONS` names it, and
    `tests/test_command_registry.py` requires it), and this asks it. Read off
    `factory.__module__` rather than passed in, so no caller needs a map of its own.

    The declaration governs `MENU_ROWS` and nothing else, which is what the
    `label not in rows` fallthrough is: `url_opener` registers two labels that way and 36
    more through `register_open_samples`' loop over the command table, and those 36 are
    built. A `BUILT_LABELS` naming them would be a typed list of 36 where ADR 0014:147 asks
    for a query.

    **HERE SINCE [#285](https://github.com/aseeber/PyFiji/issues/285), AND IT USED TO BE
    `tools/command_survey.py`'S — DELIBERATELY.** That function's docstring argued the
    opposite of this one in as many words: *"read here rather than from `executer`, which
    could answer the whole question and must not: a survey that asks the registry whether
    the registry is right is a tautology"*. The argument was sound and it has been
    outgrown, because a second consumer arrived that is not a survey. `ui/menu_style.py`
    paints a mark on every row a click will refuse, and a mark drawn from a tools-side copy
    of this predicate would be a *third* spelling of the fact — the shape #141, #168 and
    #198 each found, each time as one predicate living in two homes and drifting.

    **The cost is real and is stated rather than hidden**: grader and graded are now one, so
    `command_survey --check`'s partition can no longer catch a bug in this function. What
    replaces it is `tests/test_menu_marks.py`, which **clicks** every row the predicate
    calls unbuilt and requires a `NotTranscribed` from each. That is the direction #141's
    bug ran in, and reading cannot answer it: eleven confident readings of a class name is
    exactly what #141 found.
    """
    if isinstance(factory, _LazyCommandRef):
        if factory._built_labels is None or (
            factory._rows is not None and label not in factory._rows
        ):
            return True
        return label in factory._built_labels
    if factory in REFUSALS:
        return False
    module = sys.modules.get(factory.__module__)
    rows = getattr(module, "MENU_ROWS", None) or {}
    built = getattr(module, "BUILT_LABELS", None)
    if built is None or label not in rows:
        return True
    return label in built


#: The two refusal classes whose rows **no ticket will discharge**, which is the half of
#: ADR 0018's four that `owes_a_ticket` below subtracts. `NoFaithfulForm` is *never* by
#: `NO_FAITHFUL_FORM`'s own ruling; `NotIj1` is *not by this project* — ADR 0018 §2's
#: *"stop waiting"*, and ADR 0020's plugin arm is where those rows go instead.
#:
#: `NotBuilt` and `NeedsMechanism` are the other two and are deliberately absent: both are
#: promises that somebody will, which is what a mark on the row is for.
NO_TICKET_COMING = (NoFaithfulForm, NotIj1)


def delegated_to_fiji():
    """The labels `IJ_Props.txt` gives an `ij.*` class and Fiji's own bridge takes away.

    **The bare tree's half of [#151](https://github.com/aseeber/PyFiji/issues/151).**
    `register_menu_rows` already follows the retarget when there *is* an install:
    `MenuRefresher.overrideCommands` rewrites these two entries to `sc.fiji.compat` classes,
    `DERIVED_FROM` notices the entry changed, and both re-register as `NotIj1`. With no
    install the vendored props table is all there is, both rows read as ordinary
    `ij.plugin.*` work, and PyFiji goes on promising a ticket for two rows this project
    delegated — which is the exact sentence #151 wrote about the *other* tier.

    So the fact is one fact at two ADR 0017 tiers and the answer must not depend on which
    tier is loaded. `tools/command_survey.py`'s `backlog_rows` reaches it from the other
    side, through `kind_of` over the measured inventory, and drops the same two rows.

    **`fiji_hooks.OVERRIDES` and not a copy of it.** That tuple is read off
    `fiji-2.14.0.jar`'s bytecode and already lives in `src/`, so this is a *read* of the
    measurement rather than a second spelling of it — and two spellings of one set is what
    `CONTEXT.md` argues against. The import is inside the function and inside `pyfiji.ij1`
    reaching out to `pyfiji.fiji_hooks`, which is the one direction this package otherwise
    avoids: `fiji_hooks` imports nothing from `pyfiji` at all, so there is no cycle, and the
    alternative — a two-entry table here, kept equal to that one by a test — is the copy.
    See `main_window._build_menus`, which states the same dependency rule the other way for
    the modules that may not do this.

    **`PLUG_IN_INSTALLER` is deliberately not read.** Its row exists only when an install
    put it there, and then its entry is a `sc.fiji.compat` class, so `NO_TICKET_COMING`
    above already answers it. Naming it here would be inert, and an inert entry that looks
    like coverage is ADR 0014's fifteenth caution.
    """
    from pyfiji import fiji_hooks
    return frozenset(label for label, _class in fiji_hooks.OVERRIDES)


def owes_a_ticket(command):
    """Does a click on `command` refuse **and** is there work somebody could still do?

    PyFiji's own name for map #140's *backlog*, asked of one row
    ([#285](https://github.com/aseeber/PyFiji/issues/285)). `ui/menu_style.py` draws a mark
    on every row this answers yes for, so a user can tell a working row from an unbuilt one
    without clicking it — and the mark is self-extinguishing, because with the Destination
    answered this returns False everywhere and PyFiji's menus are Fiji's again
    ([ADR 0021](../../../docs/adr/0021-unbuilt-row-mark.md)).

    Four subtractions, in the order a click meets them:

    * **the repeat slot first, because `Executer`'s test is** (`:37`, and `is_repeat` is the
      one predicate all four call sites now share). `Process ▸ Repeat Command` re-dispatches
      whatever the slot holds, so it is not a row with work behind it.
    * **no entry, so the ladder answers it.** `else_branch`'s rungs refuse by naming a
      mechanism, and 100 rows take one today. They are *not* marked, and that is the
      largest thing this predicate leaves unmarked-and-refusing — see ADR 0021 §4, which
      counts the residue rather than implying there is none.
    * **`NO_TICKET_COMING`**, above.
    * **`delegated_to_fiji()`**, above.

    What is left is `not is_built`, which is `NotBuilt`, `NeedsMechanism` and the unbuilt
    arm of a transcribed class — the three buckets a ticket can take.

    **This is `command_survey.backlog_rows()` seen from inside the program**, and the two
    are asserted equal over the whole tree by `tests/test_menu_marks.py`. They are reached
    from opposite directions on purpose: this one asks the registry, that one joins the
    measured inventory to the measured effects table. A disagreement is a finding in one of
    them, which is the property #285 asked for — the marked count is then exactly the number
    `.claude/ralph/campaign.ps1`'s stall detector and `tools/destination_check.py` watch.

    Asked of the **command** — `MenuItem.getActionCommand()`, `QAction.data()` — and not of
    the drawn label, because `COMMANDS` is keyed by what a click sends: `Help ▸ Examples`'
    85 rows send a filename and would find no entry under their label.
    """
    if is_repeat(command):
        return False
    entry = _DICT_GET(COMMANDS, command)
    if entry is None:
        return False
    factory = entry[0]
    if factory in NO_TICKET_COMING:
        return False
    if command in delegated_to_fiji():
        return False
    return not is_built(factory, command)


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

#: **EMPTY HERE, AND FILLED BY THE WALK** — every entry comes out of the `MENU_GAPS` of the
#: module that owns the row's class, and #143 is why. This dictionary was typed out in this
#: file, so a ticket that had a mechanism to name edited a hunk every other ticket also
#: edited; the entries now live beside the arm that is built and waiting, which is also the
#: only place a reader can check the claim. **`writer.py` names the one entry there is** —
#: `Tiff...` on `ij.io.SaveDialog`. `gaussian_blur.py` and `image_math.py` named the other
#: three until #145, which read `GUI.newNonBlockingDialog`'s else-arm and found the mechanism
#: already built; all three declare `MENU_ROWS` now. See `MENU_ROWS` for the contract and
#: `_register_command_modules` for the collection.
#:
#: **Read the count off `len()` and the mechanisms off `.values()`, never off a sentence.**
#: Five test files asserted `set(MECHANISM_GAPS.values())` or `len(...) == 3`; #95 added one
#: entry and broke three of them, and #143 unpinned the rest. That is `OPEN_SAMPLES_GAPS`'
#: lesson on the same page — a census copied into a file that does not own it moves only
#: when somebody remembers.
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
#: **The rows are still registered by `register_menu_rows`, not by the walk**, and that is
#: deliberate: a mechanism gap is only ever an answer to a row ij1's command table actually
#: has, so it goes through the same `label in COMMANDS` guard every other refusal does. The
#: walk fills the table; the loop decides which of its labels reach a menu.
#:
#: `PlugInFilterRunner` is built, so *"you are waiting on PlugInFilterRunner"* stopped being
#: true of all five of #95's rows on the same day it stopped being true of the first. What
#: each of the four now waits on is one step further in and is a different mechanism per
#: class, which is the shape ADR 0014 predicted for a mechanism being paid: the queue behind
#: it does not empty, it re-forms behind the next one.
MECHANISM_GAPS: dict[str, str] = {}

#: **EMPTY HERE, AND FILLED BY THE WALK**, exactly as `MECHANISM_GAPS` above is: dotted ij1
#: class name -> the command that answers it at *any* argument, out of the
#: `MENU_ANY_ARGUMENT` of the module that transcribes the class.
#:
#: **The one row it exists for, and why neither half of it can be a `MENU_ROWS` entry.**
#: `Plugins ▸ Bio-Formats ▸ Help` is `ij.plugin.BrowserLauncher` at a URL a jar's
#: `plugins.config` carries, so **both halves belong to an install**: the label, which does
#: not exist without one, and the argument, which is another project's to change. Declaring
#: the pair in a module would re-commit
#: [#158](https://github.com/aseeber/PyFiji/issues/158)'s defect exactly — a URL written out
#: from a reading, on a row nothing could check, where the argument is *the whole of the
#: observable* because the row crosses out of the JVM. So the argument comes from the entry,
#: through `split_entry`, and nothing here writes one.
#:
#: **The claim is about the argument and not about the class, which is #95's rule read from
#: the other end.** `MECHANISM_GAPS` above had to narrow the unit from the class to the *arm*
#: because `ij.plugin.filter.ImageMath` backs nineteen `Process ▸ Math` rows and answers two;
#: a declaration keyed on the class is therefore safe only where the class has no arms to
#: miss. A module may declare it **only** where its command answers every argument an entry
#: can carry — `BrowserLauncher.openURL` takes a URL where `ImageMath.run` takes an opcode —
#: and the name is the claim rather than the datum for ADR 0018 §2's reason, the one `NotIj1`
#: is named for.
#:
#: **What a wrong declaration costs is a row that looks built and raises**, which is strictly
#: worse than `NotBuilt`: ADR 0018 §2 makes `NotBuilt` *"wait for a ticket"*, and #141's
#: eleven rows reading as running and raising when clicked were the map's first long-tail
#: ticket. [#181](https://github.com/aseeber/PyFiji/issues/181) measured the population that
#: would take that damage if this were **derived** from each module's transcription rather
#: than declared by it: **44 rows over 10 classes, 43 of them arms their own class
#: deliberately does not transcribe** — 17 `ImageMath` opcodes, 10 `Writer` formats, 7
#: `Commands` verbs. No predicate over the registry separates the one from the 43, which is
#: measured in `docs/wayfinder/the-install-only-row.md` and is why this is a declaration.
ANY_ARGUMENT: dict[str, type] = _LazyClassDict()

#: The rows of `File ▸ Open Samples` that **open an image** — #45's whole scope, and by #60
#: all of them. Every one is `ij.plugin.URLOpener` at a sample name or an absolute URL, and
#: every one's full observable is asserted against both of Fiji's recorded cells in `tests/`.
#:
#: **Read the count off `len()`.** This comment said *"the sixteen rows"* and *"landed by #49
#: (the first), #50 (the next ten) and #52 (the five composites)"* through four further
#: tickets ([#152](https://github.com/aseeber/PyFiji/issues/152)) — a count that was right at
#: #52 and a provenance list that stopped there, three lines above a sentence saying *"together
#: they are all 36"*. Both halves of one comment block, disagreeing, for four tickets. The
#: per-ticket comments inside the set are the provenance and they were kept current: #49 one,
#: #50 ten, #52 five, #55 two, #57 sixteen, #60 two.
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


#: **The registration contract, and the whole of it.** A module of this package puts rows in
#: the menu by declaring these names at module level; `_register_command_modules` reads them
#: off every module there is, and nothing anywhere names a module.
#:
#: * `MENU_ROWS` is `label -> argument` — the rows this module's command answers, keyed by the
#:   label ij1's command table draws and valued by the argument its `IJ_Props.txt` entry
#:   carries in parentheses. A bare class name in the props file is an argument of `""`, which
#:   is `run("")` being the live path and not a placeholder.
#: * `MENU_COMMAND` is the class those labels run. A separate name rather than a third field
#:   per row, because the class is the **module's own**: a table naming somebody else's
#:   command is a table in the wrong file, and one name per module is what makes that visible
#:   at a glance instead of once per row.
#: * `MENU_GAPS` is `label -> mechanism`, and takes no class at all — see `MECHANISM_GAPS`.
#:   **The value stays one field, ruled by
#:   [#171](https://github.com/aseeber/PyFiji/issues/171)**, which asked whether it should
#:   carry a mechanism a tool can read beside the ruling a human reads. Twelve of the
#:   seventeen entries have no class as their mechanism at all — a modal message box, a
#:   system property, a non-image top-level window, a *system* `ResultsTable`, an editor
#:   window, a toolbar's macro-tool slots — so the second half would be empty for most
#:   rows and, filled, would name the **caller**, which is the class-as-answer #147
#:   removed. Three of the values are derived from `ij._UNBUILT_ARMS` rather than
#:   authored, and the value is what `NeedsMechanism` prints, so a pair would split a
#:   field that has a reader. The measurement for each refused shape is in
#:   `tools/claim_audit.py`'s docstring.
#: * `MENU_ANY_ARGUMENT` is a **dotted ij1 class name**, and the only declaration here that
#:   names no label at all — see `ANY_ARGUMENT` for the whole of the argument and for what a
#:   wrong one costs. It is what a module says when a row's label *and* argument both belong
#:   to an install, so no `MENU_ROWS` entry can exist: the loop resolves the entry's class
#:   through it and takes the argument out of the entry.
#:   [#181](https://github.com/aseeber/PyFiji/issues/181) added it for one row and the shape
#:   is deliberately the narrowest of the three it measured — a module opts in, so the blast
#:   radius is what the declarations say and not what the transcriptions imply.
#:
#: **And one name the walk does not read, required of some modules anyway**: a module whose
#: `MENU_ROWS` holds more than one label must also declare `BUILT_LABELS`, the subset of them a
#: click actually runs. Not read here because it changes no registration — every label is
#: registered either way, which is ADR 0018's rule that a row says why rather than doing nothing.
#: It is read by `tools/command_survey.py`'s `is_built`, which counted a class registered under
#: many labels as built for all of them and so reported **eleven rows running that raise**
#: ([#141](https://github.com/aseeber/PyFiji/issues/141)). Kept out of `ROW_DECLARATIONS` on
#: purpose: that tuple is what the walk reads, and a name in it that the walk ignores would be a
#: contract nothing enforces. `tests/test_command_registry.py` is what enforces this one, in both
#: directions — the declaration is required, and every label outside it is clicked.
#:
#: Held as a tuple so that `tests/test_command_registry.py` can walk the whole of `src/pyfiji`
#: for these names and fail on one declared where the walk does not look. A contract only two
#: files can spell is a contract that goes stale in the third.
ROW_DECLARATIONS = ("MENU_ROWS", "MENU_COMMAND", "MENU_GAPS", "MENU_ANY_ARGUMENT")


class MisdeclaredRows(RuntimeError):
    """A module declared rows the walk cannot register, or a label two modules both claim.

    **Not a `NotTranscribed`**: ADR 0018's three refusal classes are promises a *row* makes
    to a user, and this is a promise a *module* broke to the registry. It is raised while
    this module is being imported, so it fails the process rather than one click — which is
    the point, because both shapes it catches are otherwise silent. `MENU_ROWS` without a
    `MENU_COMMAND` registers nothing at all, and a second claim on a label used to be a
    dictionary write that won.
    """


def command_modules():
    """Every module of `pyfiji.ij1`, imported, in name order.

    **A walk and not a list**, which is the whole of
    [#143](https://github.com/aseeber/PyFiji/issues/143). `_register_builtins` used to hold
    one `register(...)` call per row above a fifteen-line sorted import block, and `git log
    -L` priced that shape: 27 of this file's 45 commits inside that one function, 13 inside
    that one block. Two tickets each adding a row edited the same two hunks, so git's
    three-way merge conflicted on both, every time, by construction. Walking means a ticket
    adds a **file** — its own — and touches no line another ticket is in.

    The shape is `tests/test_provenance.py`'s, which walks the same tree to read every
    module's provenance declaration. The difference is that this one **imports** rather than
    parsing, because what it reads is a value and not a docstring.

    **The imports are already paid**, which is measured and not assumed: importing this module
    alone pulled 56 of the 78 in through `Executer`'s own dependencies before the walk
    existed, and cold, the whole package costs the same 0.23 s that `executer` alone did. So
    the merge property is not bought with start-up time.

    Sorted by name, so registration order is the same on every filesystem. Order is not
    supposed to matter — a label has one owner and `_claim` is what says so — and sorting is
    what makes the error message reproducible when it does not.
    """
    from pyfiji import ij1
    found = sorted(pkgutil.iter_modules(ij1.__path__), key=lambda entry: entry.name)
    return [importlib.import_module("pyfiji.ij1." + entry.name) for entry in found]


def _claim(claimed, label, module):
    """One label, one owning module — or `MisdeclaredRows` naming both.

    `register` is a dictionary write and always was, so two modules claiming one label used
    to be a silent last-one-wins whose outcome depended on `command_modules`' sort. Nothing
    claims a label twice today; this is what makes that a fact rather than a habit.
    """
    owner = claimed.get(label)
    if owner is not None:
        raise MisdeclaredRows(
            f"{module.__name__} and {owner} both declare {label!r}; a label has one owner")
    claimed[label] = module.__name__


def _claim_class(claimed, dotted, module):
    """`_claim` for a dotted ij1 class name — `MENU_ANY_ARGUMENT`'s one-owner rule.

    A second dictionary rather than a second use of the label one, because the two are
    different namespaces: a label is menu text a user reads and this is a Java class name.
    Conflating them would make a collision between the two readable as a collision within
    one, which is the sentence `_claim` prints.
    """
    owner = claimed.get(dotted)
    if owner is not None:
        raise MisdeclaredRows(
            f"{module.__name__} and {owner} both declare MENU_ANY_ARGUMENT = {dotted!r}; "
            f"a class has one owner")
    claimed[dotted] = module.__name__


def _register_module(module, claimed, classes):
    """Read one module's `ROW_DECLARATIONS` and register what they say.

    Gaps first, then rows, which costs nothing: no module declares a label in both, and
    `_claim` is what would catch it if one did.

    `MENU_ANY_ARGUMENT` registers **no row here at all** — it fills `ANY_ARGUMENT` and
    `register_menu_rows` is where its rows are decided, for `MECHANISM_GAPS`' reason: the
    labels it answers exist only in a command table an install grew, so they have to go
    through the same `label in COMMANDS` guard every other entry-derived answer does.
    """
    for label, mechanism in (getattr(module, "MENU_GAPS", None) or {}).items():
        _claim(claimed, label, module)
        MECHANISM_GAPS[label] = mechanism
    rows = getattr(module, "MENU_ROWS", None)
    dotted = getattr(module, "MENU_ANY_ARGUMENT", None)
    if rows is None and dotted is None:
        return
    command = getattr(module, "MENU_COMMAND", None)
    if command is None:
        declared = "MENU_ROWS" if rows is not None else "MENU_ANY_ARGUMENT"
        raise MisdeclaredRows(
            f"{module.__name__} declares {declared} and no MENU_COMMAND, so the walk would "
            f"discover its rows and register none of them")
    if dotted is not None:
        _claim_class(classes, dotted, module)
        ANY_ARGUMENT[dotted] = command
    for label, argument in (rows or {}).items():
        _claim(claimed, label, module)
        register(label, command, argument)


_MANIFEST_VERSION = 1


def _ij1_source_fingerprint():
    """Return `(cache_path, fingerprint)` for `pyfiji.ij1/*.py`, or `(None, None)` if frozen."""
    from pyfiji import ij1

    paths = list(getattr(ij1, "__path__", ()))
    if len(paths) != 1:
        return None, None
    ij1_dir = paths[0]
    if not os.path.isdir(ij1_dir):
        return None, None
    entries = []
    try:
        with os.scandir(ij1_dir) as it:
            for e in it:
                name = e.name
                if name.endswith(".py") and name != "__init__.py" and e.is_file():
                    st = e.stat()
                    entries.append([name, st.st_size, st.st_mtime_ns])
    except OSError:
        return None, None
    if not entries:
        return None, None
    entries.sort(key=lambda item: item[0])
    cache_path = os.path.join(ij1_dir, "__pycache__", "_fijera_cmd_manifest_v1.json")
    return cache_path, entries


def _user_manifest_cache_path(ij1_dir):
    """Fallback user-writable manifest cache path keyed by package path hash."""
    import hashlib

    env_dir = os.environ.get("FIJERA_CACHE_DIR")
    if env_dir:
        base_dir = env_dir
    elif sys.platform == "win32":
        local_app = os.environ.get("LOCALAPPDATA") or os.path.join(
            os.path.expanduser("~"), "AppData", "Local"
        )
        base_dir = os.path.join(local_app, "fijera", "cache")
    elif sys.platform == "darwin":
        base_dir = os.path.join(os.path.expanduser("~"), "Library", "Caches", "fijera")
    else:
        xdg = os.environ.get("XDG_CACHE_HOME") or os.path.join(
            os.path.expanduser("~"), ".cache"
        )
        base_dir = os.path.join(xdg, "fijera")
    key = hashlib.sha256(bytes(os.path.normcase(os.path.abspath(ij1_dir)), "utf-8")).hexdigest()[:16]
    return os.path.join(base_dir, f"_fijera_cmd_manifest_v{_MANIFEST_VERSION}_{key}.json")


def _read_manifest_file(path, fingerprint):
    """Return cached module list from `path` when `fingerprint` matches, else `None`."""
    if not path or not os.path.isfile(path):
        return None
    import json

    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return None
    if (
        not isinstance(data, dict)
        or data.get("version") != _MANIFEST_VERSION
        or data.get("fingerprint") != fingerprint
    ):
        return None
    mods = data.get("modules")
    if not isinstance(mods, list):
        return None
    if not all(isinstance(rec, dict) and isinstance(rec.get("module"), str) for rec in mods):
        return None
    return mods


def _write_manifest_file(path, payload):
    """Atomically write `payload` JSON to `path`; return True on success, False on OSError."""
    import json

    tmp = None
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = f"{path}.{os.getpid()}.{threading.get_ident()}.tmp"
        with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(payload, fh, separators=(",", ":"))
        os.replace(tmp, path)
        return True
    except OSError:
        if tmp is not None:
            try:
                os.unlink(tmp)
            except OSError:
                pass
        return False


def _load_command_manifest(cache_path, fingerprint):
    """Return cached manifest module list if `fingerprint` matches, else `None`.

    Checks `__pycache__` first; if absent or stale (e.g. read-only `site-packages`),
    falls back to the per-package-path user cache directory.
    """
    if cache_path is None or fingerprint is None:
        return None
    mods = _read_manifest_file(cache_path, fingerprint)
    if mods is not None:
        return mods
    ij1_dir = os.path.dirname(os.path.dirname(cache_path))
    return _read_manifest_file(_user_manifest_cache_path(ij1_dir), fingerprint)


def _save_command_manifest(cache_path, fingerprint, modules):
    """Persist scanned command declarations into `__pycache__`, falling back to user cache."""
    if cache_path is None or fingerprint is None:
        return
    records = []
    for mod in modules:
        gaps = getattr(mod, "MENU_GAPS", None)
        rows = getattr(mod, "MENU_ROWS", None)
        dotted = getattr(mod, "MENU_ANY_ARGUMENT", None)
        if not gaps and rows is None and dotted is None:
            continue
        cmd = getattr(mod, "MENU_COMMAND", None)
        built = getattr(mod, "BUILT_LABELS", None)
        records.append({
            "module": mod.__name__,
            "command": getattr(cmd, "__name__", None) if cmd is not None else None,
            "rows": [[k, v] for k, v in (rows or {}).items()],
            "gaps": [[k, v] for k, v in (gaps or {}).items()],
            "any_argument": dotted,
            "built_labels": sorted(built) if built is not None else None,
        })
    payload = {
        "version": _MANIFEST_VERSION,
        "fingerprint": fingerprint,
        "modules": records,
    }
    if not _write_manifest_file(cache_path, payload):
        ij1_dir = os.path.dirname(os.path.dirname(cache_path))
        _write_manifest_file(_user_manifest_cache_path(ij1_dir), payload)


_ORIG_COMMAND_MODULES = command_modules


def _register_command_modules():
    """Every row a module claims, and every mechanism gap a module names.

    Returns the `label -> module` map it built, which is the only report of *who* registered
    what: `COMMANDS` records the class and the argument, and a refusal class like `NotBuilt`
    answers hundreds of rows out of one module, so the class cannot say where a row came
    from. `tests/test_command_registry.py` reads this.
    """
    claimed: dict[str, str] = {}
    classes: dict[str, str] = {}
    cache_path = None
    fingerprint = None
    if command_modules is _ORIG_COMMAND_MODULES:
        cache_path, fingerprint = _ij1_source_fingerprint()
        cached = _load_command_manifest(cache_path, fingerprint)
        if cached is not None:
            for rec in cached:
                mod_name = rec["module"]
                for label, mechanism in rec.get("gaps") or ():
                    owner = claimed.get(label)
                    if owner is not None:
                        raise MisdeclaredRows(
                            f"{mod_name} and {owner} both declare {label!r}; a label has one owner"
                        )
                    claimed[label] = mod_name
                    MECHANISM_GAPS[label] = mechanism
                rows = rec.get("rows") or ()
                dotted = rec.get("any_argument")
                if not rows and dotted is None:
                    continue
                built_list = rec.get("built_labels")
                ref = _LazyCommandRef(
                    mod_name,
                    rec.get("command") or "",
                    built_labels=frozenset(built_list) if built_list is not None else None,
                    rows=frozenset(lbl for lbl, _ in rows),
                )
                if dotted is not None:
                    owner = classes.get(dotted)
                    if owner is not None:
                        raise MisdeclaredRows(
                            f"{mod_name} and {owner} both declare MENU_ANY_ARGUMENT = {dotted!r}; "
                            f"a class has one owner"
                        )
                    classes[dotted] = mod_name
                    ANY_ARGUMENT[dotted] = ref
                for label, argument in rows:
                    owner = claimed.get(label)
                    if owner is not None:
                        raise MisdeclaredRows(
                            f"{mod_name} and {owner} both declare {label!r}; a label has one owner"
                        )
                    claimed[label] = mod_name
                    register(label, ref, argument)
            return claimed

    mods = command_modules()
    for module in mods:
        _register_module(module, claimed, classes)
    if command_modules is _ORIG_COMMAND_MODULES:
        _save_command_manifest(cache_path, fingerprint, mods)
    return claimed


def register_open_samples():
    """`File ▸ Open Samples` — one class at one argument per row, read off the command table.

    A function of its own rather than a block inside `_register_builtins`, and **callable more
    than once** for `register_menu_rows`' reason and by its rule: every branch below is guarded
    by `label in COMMANDS`, so a second call over a table an install has grown adds the new
    rows and touches none of the old. What splitting it out buys is that the funnel closed —
    see `_register_builtins` — and that an `Open Samples` ticket edits this function and the
    two tables above it, which is nowhere another ticket goes.

    It stays here, and not in `url_opener` where the rows belong, because
    `OPEN_SAMPLES_BUILT` and `OPEN_SAMPLES_GAPS` are addressed as `executer.*` by fifteen
    other files. #143 measured that move at 13 commits of churn against the 40 in the
    function and the import block, and took the 40.
    """
    # `File ▸ Open Samples` — 37 of its 42 leaves, and the submenu that needed a
    # second refusal (#47). Every one of the 37 is `ij.plugin.URLOpener` at a
    # different argument, and **after #50 this one loop decides all three outcomes**:
    # `OPEN_SAMPLES_BUILT`'s rows open an image, `OPEN_SAMPLES_GAPS`' name PyFiji's own
    # missing decoder, and nothing is left over. The counts were written here as eleven and
    # 25 and were 36 and 0 by the time #143 moved the block — read them off `len()`, which
    # is what both tables' own docstrings say and what `CONTEXT.md`'s thirty-second caution
    # is about.
    # `NotBuilt` is now unreachable *through this submenu*, which is #45's whole shape —
    # it stays in the loop because the loop is what says so, and because a row Fiji adds
    # tomorrow would land there rather than silently opening nothing.
    #
    # Two sources, because the submenu has two: thirty rows from the props loop and six
    # measured off the running Fiji (`FIJI_SAMPLE_ROWS` above). `Cache Sample Images ` is
    # in neither — it is `Menus.java:116`, and `url_opener.MENU_ROWS` is where it is
    # registered, which the guard below is what makes safe. The five `.ijm` macro rows are
    # in neither either: their command-table entry names a macro file rather than a class,
    # so they are labelled, enabled and silent.
    #
    # The argument comes out of the command table through `sample_name`, not out of a
    # list written here. That is the point of doing it in the loop: the eleven arguments
    # would otherwise be transcribed twice, and a typo in the second copy would open a
    # *different sample* under the right label — the one kind of drift no test of the
    # registration itself could see.
    from pyfiji.ij1 import menus

    url_opener_ref = _LazyCommandRef("pyfiji.ij1.url_opener", "URLOpener")
    open_samples = dict(menus.props_commands("Open Samples"))
    open_samples.update(FIJI_SAMPLE_ROWS)
    for label, ij1_class in open_samples.items():
        if label in COMMANDS:
            continue
        if label in OPEN_SAMPLES_BUILT:
            parts = ij1_class.split('"')
            arg = parts[1] if len(parts) == 3 else None
            register(label, url_opener_ref, arg)
            continue
        gap = OPEN_SAMPLES_GAPS.get(label)
        if gap is None:
            register(label, NotBuilt, ij1_class)
        else:
            register(label, NeedsMechanism, gap)


def _register_builtins():
    """The commands PyFiji has — and **not one of them is named here**, which is #143.

    Three calls, in an order that is load-bearing:

    1. `_register_command_modules`, every row a module claims and every gap one names.
    2. `register_open_samples`, which needs step 1 to have claimed `Cache Sample Images `
       already: that row is `Menus.java:116` and fills the sample cache rather than opening a
       sample, so the loop's `label in COMMANDS` guard is what keeps it out of the sample arm.
    3. `register_menu_rows`, refusing by name everything left — including the labels step 1
       put in `MECHANISM_GAPS`, which is where those rows get registered.

    **A row added after this is a row nothing reaches**, so nothing may be added after it:
    `tests/test_command_registry.py` asserts this function's body holds no label at all.
    """
    _register_command_modules()
    register_open_samples()
    register_menu_rows()


def split_entry(entry):
    """`(class name, argument)` for a command-table entry — `Executer.java:129-137`.

    **These nine lines are ij1's, they are in the method this module transcribes, and PyFiji
    had elided them until [#181](https://github.com/aseeber/PyFiji/issues/181).** ij1 splits
    at *click* time, inside `runCommand`; PyFiji splits at *registration* time, because
    `COMMANDS` holds `(factory, argument)` and `Executer.run` above reads the pair rather
    than the string — the departure this module's own docstring names. So every argument in
    the registry came out of a module's `MENU_ROWS`, and there was nothing left to parse.
    One row ends that: `Plugins ▸ Bio-Formats ▸ Help`'s argument exists only in the entry,
    so the elided lines become live. See `ANY_ARGUMENT`.

    `argStart > 0` is ij1's own and is transcribed as ij1 spells it: `== 0` needs the entry
    to *begin* with `("` and so to name no class at all, and a mutant relaxing it to `>= 0`
    survives. `pyfiji.plugins.parse_entry` calls this for the `plugin:` shape, where ADR
    0020 §3 promises `plugins.config`'s grammar and therefore this split; `menus.py:2130`
    keeps its own copy on purpose, because there the lines are `Menus.installPlugins`'
    (`Menus.java:634-637`) building a skip list, not this method's.
    """
    if not entry.endswith('")'):                                # Executer.java:130
        return entry, ""
    arg_start = entry.rfind('("')                               # :132
    if arg_start <= 0:                                          # :133
        return entry, ""
    return entry[:arg_start], entry[arg_start + 2:-2]           # :134-135


def register_menu_rows():
    """Refuse by name every row of the command table PyFiji has not built.

    Split out of `_register_builtins` by [#71](https://github.com/aseeber/PyFiji/issues/71)
    and **callable more than once**, which is the whole reason it is a function. Fiji's
    legacy bridge adds its 103 rows *after* `Menus.addMenuBar` has finished — that is why
    every one of them lands at the tail of its submenu — so `pyfiji.fiji_bridge.install`
    runs after this module has been imported and its entries would otherwise never be
    seen. Registering **only into gaps** is what makes a second call safe: every branch
    below is guarded by `label in COMMANDS`.

    **The guard follows the table now, and until
    [#151](https://github.com/aseeber/PyFiji/issues/151) it followed the clock.** `label in
    COMMANDS` alone answers *"has anything registered this label"*, which is right for a row
    that **runs** and wrong for a row this loop refused: a mechanism that *changes* an entry
    could never be followed, because the refusal it invalidated was already in `COMMANDS`.
    Two rows were living in that gap. The vendored props table is not empty at import — it
    holds ij1's own 416 entries — so all 416 are registered before `ui/main_window._build_menus`
    runs a single mechanism, and `MenuRefresher.overrideCommands` retargets two of them
    (`Compile and Run...` and `Memory & Threads...`) to `sc.fiji.compat` classes. Both went on
    refusing in **ij1's** name, so PyFiji promised a ticket for two rows this project had
    delegated to the plugin arm — and ADR 0018's #76 addendum, which says those rows *"changed
    a class rather than adding one"*, was true of the tree and false of the registry.

    `DERIVED_FROM` is what closes it: a label whose answer this loop derived from an entry is
    re-registered when that entry changes, and a label anything **else** registered is not in
    that record at all, so it is still untouchable. One predicate, and it fixes the whole class
    rather than the two rows — the next mechanism to retarget an entry needs no code here.
    """
    from pyfiji.ij1 import menus
    for label, entry in menus.get_commands().items():
        # `DERIVED_FROM.get(label, entry)` defaults to *equal*, which is the built-row case:
        # a label registered by a module, by `register_open_samples` or by a plugin is absent
        # from the record and must be left alone. Only an answer this loop wrote can differ.
        if label in COMMANDS and DERIVED_FROM.get(label, entry) == entry:
            continue
        DERIVED_FROM[label] = entry
        # **PyFiji's own ruling comes first, because it is the only branch that is a
        # judgement about the row rather than a reading of its entry.** `NO_FAITHFUL_FORM`
        # holds `Help ▸ Update ImageJ...`, whose entry is an ordinary `ij.plugin.*` name — so
        # every branch below would answer it, and answer it with a promise that is false.
        if label in NO_FAITHFUL_FORM:
            register(label, NoFaithfulForm, NO_FAITHFUL_FORM[label])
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
        # 54 files: they are seven languages, and #70 established that a mechanism refusal names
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
            continue
        # **The one branch here that makes a row _run_**, and it is last among the `ij.`
        # answers on purpose: everything above is either PyFiji's own ruling or a label some
        # module claimed, and this asks only about labels that would otherwise be `NotBuilt`.
        # So the rule strictly converts refusals, and can neither retarget a built row nor
        # invent an argument — the argument is the entry's own bytes, which
        # `tests/test_command_registry.py` already pins against the measured inventory.
        # See `ANY_ARGUMENT` for what it costs to declare it wrongly.
        ij1_class, argument = split_entry(entry)
        command = _DICT_GET(ANY_ARGUMENT, ij1_class)
        if command is not None:
            register(label, command, argument)
        else:
            register(label, NotBuilt, entry)


#: What a `script:` row is waiting for, by extension. The seven languages Fiji's script
#: service turns into menu rows, measured across all 54 script **files**
#: (`tools/bridge_rows.SCRIPT_EXTENSIONS`, and `bridge_rows.LANGUAGE_FILES` is the census).
#: **Files and not rows**, and the difference is two: `Menus.getCommands()` is keyed by label
#: and `Examples/Plasma_Cloud.rb` is the one script file whose label is shared, so the
#: inventory has 56 rows carrying a `script:` entry over these 54 files
#: ([#169](https://github.com/aseeber/PyFiji/issues/169)). `.ijm` is deliberately worded to match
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


#: `IJ.previousThread` (`IJ.java:70`) — the static the thread-renaming guard at `:317`
#: reads, so a thread is renamed `Run$_…` once and not once per command. Module-level
#: because ij1's is static; nothing else reads it.
_previous_thread = None


def run_with_options(label, options, imp=None):
    """`IJ.run(String, String)` (IJ.java:310-331) and `IJ.run(ImagePlus, String, String)`
    (`:410-420`) — the entry point that carries a macro option string.

    **One function for two ij1 overloads**, which is `do_command`'s arrangement above and
    for its reason: the three-argument form is the two-argument one wrapped in a
    temp-current-image save and restore, and splitting them here would give the saving two
    places to be wrong. `imp=None` is the two-argument door exactly.

    **What makes this a different function from `run` rather than a parameter on it.**
    `run(label)` is `IJ.run(String)` reduced, and it sets no options, clears no abort flag
    and renames no thread. A caller that set `Macro.setOptions` itself and then called
    `run` — which is how every driven row in this tree's tests reaches a command — would
    have its options cleared out from under it by `:315` if the two were merged. So they
    are two doors, as they are in ij1.

    **`Macro.setOptions(null)` at `:328` is a clear and not a restore**, so an options
    string already in place when this is called does not come back afterwards. ij1's, kept:
    `IJ.saveAs`'s thirteen re-entering arms are the callers that make it visible, and they
    are each the *last* thing their own row does.

    **`IJ.convert(label)` at `:322` maps retired macro spellings onto current labels**
    (`ij1/ij.py`, 53-entry `COMMAND_TABLE`, `IJ.java:343-405`). `IJ.saveAs` reaches this
    function with one of thirteen labels it composed itself, and none of the thirteen is a
    key of that table —
    `test_the_rename_table_is_identity_on_every_label_the_dispatcher_composes` re-greps the
    pinned tree for the keys and values to verify `IJ.convert` leaves all thirteen
    unchanged.

    **`testAbort()` at `:329` is not a throw here, and the macro's half of it lives in
    `Functions.do_run`.** It is `if (Macro.abort) abort()`, and `IJ.abort` (`:2477-2480`)
    throws only when `(ij!=null || Interpreter.isBatchMode()) && macroInterpreter==null`.
    PyFiji has no `ImageJ` instance — `ij1/commands.py`'s `quit` sentence is where that is
    written down — so off a macro the guard's first disjunct is false and the flag is left
    for the caller to read (`macro.abort`'s docstring says the same thing from the other
    end). Under a macro, ij1's `IJ.run(interp, …)` (`:335-339`) sets `macroInterpreter`,
    and any `IJ.error` during the command goes to `Interpreter.abort(msg)` instead of a
    dialog. PyFiji keeps no `macroInterpreter` static: `Functions.do_run` reads
    `macro.aborted()` after this returns and raises there — `MacroError` with the
    `IJ.error` message, or a silent `MacroCanceled` when the abort carried none. `:330`'s
    `macroInterpreter = null` is therefore that caller's too.
    """
    global _previous_thread

    macro.reset_abort()                                 # IJ.java:314
    thread = threading.current_thread()                 # :316
    saved = None
    if imp is not None:                                 # :412-414
        saved = WindowManager.temp_current_image
        WindowManager.set_temp_current_image(imp, thread)
    macro.set_options(options, thread)                  # :315
    if _previous_thread is None or thread is not _previous_thread:    # :317
        if not thread.name.startswith("Run$_"):         # :319
            thread.name = "Run$_" + thread.name         # :320
    label = IJ.convert(label)                           # :322
    _previous_thread = thread                           # :323
    IJ.set_macro_running(True)                          # :324
    try:
        return Executer(label).run()                    # :325-326
    finally:
        IJ.set_macro_running(False)                     # :327
        macro.set_options(None, thread)                 # :328
        if imp is not None:                             # :415
            WindowManager.set_temp_current_image(saved, thread)
        # `:329` — `testAbort()`. Read by `Functions.do_run`; see the docstring.


def do_command(label, imp=None):
    """IJ.doCommand / ImageJ.doCommand — *"Starts executing a menu command in a
    separate thread"* (`IJ.java:287-293`, `ImageJ.java:330-332`).

    Returns the thread, immediately, having run nothing. This is the path a menu
    click and a keyboard shortcut take, and the *only* reason both exist is that a
    command which takes seconds must not freeze the window — so what makes this
    entry point correct is not what it does but what it does not wait for.
    """
    return Executer(label).start(imp)
