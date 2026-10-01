"""NOT A TRANSCRIPTION — the ruling on `System.getProperty(String)` in a port that is
not a JVM.

`ij.IJ`, `ij.Prefs` and `ij.plugin.JavaProperties` all read Java system properties, and
PyFiji has no such table. Until
[#500](https://github.com/aseeber/PyFiji/issues/500) the absence was named three times
over, once per arm, inside `ij._UNBUILT_ARMS`: `home` needed *"the user.home system
property"*, `temp` *"the java.io.tmpdir system property"* and `cwd` *"the user.dir system
property"*. Three sentences, one missing thing, and nothing saying what a *fourth* reader
should do — which is what a ruling is for.

THE RULE, IN ONE SENTENCE
=========================
**A system property is answered when the runtime underneath PyFiji has a fact of the same
kind, and is absent otherwise** — and *absent* here is `None`, which is
`System.getProperty`'s own answer for a name the JVM does not carry (`java.lang.System`'s
javadoc: *"the string value of the system property, or null if there is no property with
that key"*). So a caller cannot tell *"PyFiji has not built this"* from *"the JVM would
not have had it either"*, and that is deliberate: at the three call sites this table has,
ij1's own code already handles the null, and inventing a second sentinel would make every
reader branch on a distinction ij1 never draws.

`ij1/java_properties.py` had already ruled the *presentation* half of this, for the row
whose whole output is a property dump: **where ij1 names the JVM, PyFiji names the
interpreter — key and value together**, as `imagej.version()` answers
`"Java "+System.getProperty("java.version")` with `"Python 3.10.11"`, and a field with no
counterpart at all is dropped rather than blanked. This module is the same ruling arriving
at the *reading* end, and the two agree: a name with no counterpart is not here, so a
caller asking for it gets ij1's null and not a fabricated string.

WHAT IS IN THE TABLE, AND WHY IT IS THREE NAMES AND NOT EIGHTEEN
=================================================================
Exactly the three `IJ.getDirectory` reads (`IJ.java:1879`, `:1881`, `:1891`, `:1903`).
#500 owns that method; it does not own `JavaProperties`' eighteen `show` keys, and a table
that answered `os.name` and `file.encoding` today because they are easy would be the *"arm
taken for free"* that `ij.get_directory`'s docstring has refused four times. A name is
added here by the ticket that needs it, with its divergence measured, and
`java_properties.KEYS_WITH_A_COUNTERPART` derives the overlap rather than restating it.

EACH NAME'S SOURCE, AND THE DIVERGENCE EACH ONE CARRIES
========================================================
Measured on this desktop, 2026-10-01, with the values redacted the way
`docs/agents/measuring.md` requires:

* **`user.home`** — `os.path.expanduser("~")`. Java reads the OS's profile directory
  (`USERPROFILE` on Windows); Python reads `USERPROFILE`, then `HOMEDRIVE`+`HOMEPATH`,
  then `HOME`. One rung's difference on a machine where the first is set, and it is set
  here: both spell `<home>` with **no trailing separator**, which is what makes
  `IJ.addSeparator` load-bearing at `IJ.java:1911` rather than decorative.
* **`java.io.tmpdir`** — `tempfile.gettempdir()`. **The one name whose search order
  genuinely differs**: Java's is `GetTempPathW`, which takes the first non-empty of `TMP`,
  `TEMP`, `USERPROFILE`, the Windows directory; Python's is the first *usable* of
  `TMPDIR`, `TEMP`, `TMP`, then a candidate list. So `TMP` wins in Java and `TEMP` wins
  here, and a machine that set them to different folders would get different answers.
  Measured here: `TMP` and `TEMP` hold the same string, so the two agree. Declared rather
  than reimplemented — a hand-rolled `GetTempPathW` would be a Win32 call this port makes
  for one string, and `tempfile` is the standard library's answer to the same question.
  **The trailing separator differs and `IJ.addSeparator` erases it**: Windows'
  `GetTempPath` returns a path ending in a backslash and `tempfile.gettempdir()` does not,
  and `IJ.getDirectory`'s `:1911` appends one to whatever it got — so the two agree *after*
  the method and not inside it. That is the clearest evidence this repo has that `:1911` is
  the contract `get_directory`'s docstring says it is.
* **`user.dir`** — `os.getcwd()`, read per call. **Java's is a snapshot taken at JVM
  start**: there is no `chdir` in the language and the property is never updated, where
  `os.getcwd()` follows the process. `prefs.imagej_dir`'s docstring already carries that
  divergence (`prefs.py:423`, *"Java has no `chdir` at all: `user.dir` is fixed at JVM
  start"*) for the rung that reads it, and `tests/test_prefs.py` drives it with
  `monkeypatch.chdir`. So the live read is this tree's existing behaviour and is cited
  here rather than changed — closing it would move `prefs.prefs_path`'s answer under
  every test that chdirs, which is a decision about `Prefs` and not about this table.

WHAT A CALLER MUST NOT DO WITH THIS
====================================
**Do not iterate it.** `System.getProperties()` — `JavaProperties.doFullDump` at
`:181-189` — enumerates the JVM's own ~60 entries, and this table is three names a ticket
chose. Printing it under ij1's `All Java Properties` heading would be a fabricated table
wearing a measured one's name, which is why `Plugins ▸ Utilities ▸ ImageJ Properties`
refuses on exactly that enumeration and not on any one key.
"""
from __future__ import annotations

import os
import tempfile

#: `System.getProperty(name)` for the names PyFiji can answer, `name -> thunk`.
#:
#: Thunks and not values, for the reason `user.dir` gives above: two of the three can move
#: while the process runs, and a dict of strings captured at import would be a snapshot
#: ij1 only takes for one of them.
#:
#: The citation on each line is the `IJ.getDirectory` arm that reads it; these three names
#: are in this table because that method reads them and for no other reason (see the
#: docstring's *three names and not eighteen*).
_SOURCES = {
    "user.home": lambda: os.path.expanduser("~"),       # IJ.java:1879, :1881
    "java.io.tmpdir": tempfile.gettempdir,              # IJ.java:1891
    "user.dir": os.getcwd,                              # IJ.java:1903
}


def get_property(name):
    """`System.getProperty(String)` — the answer, or `None` for a name with no counterpart.

    `None` is ij1's own `null` and not a PyFiji sentinel; the module docstring argues why
    the two are deliberately indistinguishable here.

    Exact-match, with no case folding: Java's property names are case-sensitive keys in a
    `Hashtable`, and `IJ.getDirectory`'s `toLowerCase` at `:1867` is applied to its own
    *title* argument, never to the property name it then reads.
    """
    source = _SOURCES.get(name)
    return None if source is None else source()


def answers(name):
    """Whether this table has a counterpart for `name`.

    Separate from `get_property` because the two questions have different answers for a
    property whose value *is* `None`-shaped, and because a reader counting coverage —
    `java_properties.KEYS_WITH_A_COUNTERPART` is the one — must not have to call the
    thunks to find out. Calling them is cheap and harmless today; being able to ask
    without calling is what keeps a census from depending on the machine it runs on.
    """
    return name in _SOURCES


def property_names():
    """Every name this table answers, sorted.

    **Not an enumeration of the JVM's property table**, which is the thing the module
    docstring forbids a caller from pretending this is: it is the list of names PyFiji has
    a counterpart for, and its length is a fact about this port rather than about any
    runtime.
    """
    return tuple(sorted(_SOURCES))
