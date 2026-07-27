"""TRANSCRIPTION — ij/Executer.java, running a command by its menu label.

**The label is the key.** ij1 looks a command up in `Menus.getCommands()`, a
`Hashtable<String,String>` whose key is the exact menu text and whose value is a
class name with the argument in parentheses — `"ij.plugin.Converter(\\"8-bit\\")"` —
which `IJ.runPlugIn` then parses and reflects on (`Executer.java:130-150`,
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

NOT TRANSCRIBED: `Executer` is also a `Thread` (`Executer.java:22`) and ij1 runs
each command on its own, which is what lets a long filter be interrupted and is
why ij1 has a `Cancel`/`Escape` protocol at all. PyFiji runs commands on the Qt
thread, so a slow one blocks the UI. Named rather than hidden: the 2048x2048
conversion takes about 30 ms, so nothing in milestone 1 shows it, and threading is
a decision that wants its own ticket rather than a guess here.
"""
from __future__ import annotations

from pyfiji.ij1.ij import IJ

#: label -> (factory, argument). Populated by `register`; see `_register_builtins`.
COMMANDS: dict[str, tuple] = {}


def register(label, factory, arg=""):
    """Add a command. `factory()` must return an object with `run(arg)`."""
    COMMANDS[label] = (factory, arg)


class Executer:
    """Executer, Executer.java:19-160. `run()` executes the command."""

    def __init__(self, command):
        self.command = command

    def run(self):
        """Executer.run, Executer.java:64-128 — reduced to the lookup and the call.

        ij1's method is mostly a long `if` chain of built-in commands handled before
        the table is consulted at all — `"Quit"`, `"Undo"`, `"Cut"`, `"Close"` and
        about thirty more — plus the macro-abort and exception plumbing. None of
        those commands exists in PyFiji yet, so what is here is the general path,
        which is the one a plugin takes.

        An **unknown label is silently ignored**, as ij1's is: `runPlugIn` with no
        table entry returns null and nothing happens (`Executer.java:145-149`). That
        matters because `ij1/menus.py` is a hand-written table with rows no command
        backs — clicking one has to be a no-op rather than a traceback.
        """
        entry = COMMANDS.get(self.command)
        if entry is None:
            return None
        factory, arg = entry
        plugin = factory()
        plugin.run(arg)
        return plugin


def _register_builtins():
    """The commands PyFiji has. One line per menu row, which is the point.

    `Converter` is registered under all nine of its labels even though only
    `8-bit` is transcribed: the other eight raise `NotTranscribed` naming the ij1
    method, which is a better answer to a click than a menu row that does nothing
    and gives no reason.
    """
    from pyfiji.ij1.converter import LABELS, Converter

    for label in LABELS:
        register(label, Converter, label)


_register_builtins()


def run(label):
    """IJ.run(String command) reduced to its Executer call, IJ.java:325-326.

    Catches nothing. A `NotTranscribed` reaching the UI is the intended behaviour —
    the alternative is a click that appears to work.
    """
    IJ.show_status("")
    return Executer(label).run()
