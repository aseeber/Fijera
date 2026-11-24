"""NOT A TRANSCRIPTION — the ruling on `System.getProperty(String)` in a port that is
not a JVM, and **the table R1 turned from three names into eighteen classified ones**.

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
not have had it either"*, and that is deliberate: at the three call sites this table had
when #500 wrote the sentence, ij1's own code already handles the null, and inventing a
second sentinel would make every reader branch on a distinction ij1 never draws.

**R1 keeps that sentence and adds the half it could not state**, which is what to do with
a fact the runtime *has* under a name that means the JVM. See below.

RULING R1, AND WHAT IT CHANGED HERE
===================================
[#646](https://github.com/aseeber/PyFiji/issues/646)'s R1, written into the tree by
[#648](https://github.com/aseeber/PyFiji/issues/648) as
[ADR 0018](../../../docs/adr/0018-refusal-classes.md)'s #648 addendum:

> A row whose content is a fact about the running JVM **runs**, and reports the same kind
> of fact about the running PyFiji process, in ij1's order, spacing and window. A key that
> means the same fact on both runtimes keeps ij1's **name**. A runtime-identity fact takes
> the Python analogue under a name that says **Python**; it is never a Python value under
> a Java name. A fact with no analogue is **dropped**.

So this table is no longer *three names a ticket chose*. It is `JavaProperties.run`'s own
eighteen keys, each classified once, and the classification is the data: `KEPT`, `RENAMED`
and `DROPPED` below partition them and nothing else in this package decides the question
again. The old docstring's *"it is three names and not eighteen"* heading argued that a
table answering `os.name` *"because it is easy"* would be the arm taken for free; what R1
says is that the arm is not free, it is **owed** — a row whose whole purpose is to tell a
user about their runtime has a true answer here, and four dead rows was the alternative
#646 rejected by name.

**The three #500 names are still the only three with a measured divergence**, and that is
why they are in `KEPT` with their paragraphs intact below rather than folded into the
bulk: a name arrives in this table with its divergence read, and the eleven that joined
with R1 each carry one line saying which Python call answers it and why that call is the
same fact.

EACH NAME'S SOURCE, AND THE DIVERGENCE EACH ONE CARRIES
========================================================
Measured on this desktop, 2026-10-01 (the first three) and 2026-11-06 (the rest), with
the values redacted the way `docs/agents/measuring.md` requires:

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

The eleven R1 arrivals each carry their reading at the line in `KEPT`, `RENAMED` and
`DROPPED`. Two of them are worth lifting out of the table because the reading was not the
obvious one:

* **`file.encoding` is `locale.getpreferredencoding(False)` and not
  `sys.getdefaultencoding()`**, which would have been the name-shaped answer and is the
  wrong fact: `sys.getdefaultencoding()` is fixed at `utf-8` on every CPython 3 and
  describes `str`, where Java's `file.encoding` is *the charset an `InputStreamReader`
  uses by default* — the platform's I/O encoding, which is `locale.getpreferredencoding`
  here. Measured `cp1252` on this desktop against a `sys.getdefaultencoding()` of `utf-8`,
  so the two differ and the name-shaped one is the one that is wrong.
* **`user.country` is the only name whose accessor the standard library is withdrawing.**
  Java's is one field of `Locale.getDefault()`, fixed at JVM start. CPython's `locale`
  module exposes the territory only through `locale.getdefaultlocale()`, deprecated in
  3.11 and scheduled for removal; `locale.getlocale(LC_CTYPE)` answers the *platform*
  locale name — `English_United States` here — which has no territory component and which
  `locale.normalize` leaves unchanged (measured). So `_user_country` uses the deprecated
  accessor, under a `catch_warnings`, and answers `None` the day it is gone — which is
  `System.getProperty`'s own null and makes `JavaProperties.show` drop the line, the same
  thing ij1 does for a property a JVM has not got. **A fact that exists is not dropped for
  being awkward to read**, which is the line R1 draws and the reason this is in `KEPT` and
  not in `DROPPED`.

WHAT A CALLER MAY NOW DO WITH THIS, AND THE ONE THING IT STILL MAY NOT
=======================================================================
**The old docstring said "Do not iterate it", and R1 reverses exactly that sentence.**
`System.getProperties()` — `JavaProperties.doFullDump` at `:181-189` — enumerates the
JVM's own ~60 entries, and the refusal was that printing a hand-chosen table under ij1's
`All Java Properties` heading *"would be a fabricated table wearing a measured one's
name"*. R1's answer is that the heading is what was fabricating, not the table: the dump
lists **this process's** runtime properties under a heading that names Python
(`java_properties.FULL_DUMP_HEADING`), so the table is labelled as what it is and nothing
claims to be the JVM's. `properties()` below is that enumeration.

What a caller still may not do is read this as *the runtime's own property table*. There
is no such object in CPython — `sys`, `os`, `platform`, `locale` and `tempfile` between
them are where these fifteen values come from — so the count below is a fact about this
port's classification of ij1's eighteen keys and about nothing else. `DROPPED` is listed
rather than left implicit for exactly that reason: a reader must be able to see the three
that are missing and why, which is `thread_lister.print_thread_info`'s dropped `Priority`
term one row over.
"""
from __future__ import annotations

import locale
import os
import platform
import sys
import tempfile
import warnings


def _os_name():
    """Java's `os.name` — `platform.system()` on the native OS, or POSIX name when mocked."""
    if sys.platform.startswith("linux"):
        name = platform.system()
        return name if name.startswith("Linux") else "Linux"
    if sys.platform == "darwin":
        name = platform.system()
        return name if name in ("Darwin", "Mac OS X") else "Darwin"
    return platform.system()


def _file_separator():
    """Java's `file.separator` — `os.sep` on Windows, `'/'` on POSIX."""
    return os.sep if sys.platform == "win32" else "/"


def _path_separator():
    """Java's `path.separator` — `os.pathsep` on Windows, `':'` on POSIX."""
    return os.pathsep if sys.platform == "win32" else ":"


def _line_separator():
    """Java's `line.separator` — `os.linesep` on Windows, `'\\n'` on POSIX."""
    return os.linesep if sys.platform == "win32" else "\n"


def _user_country():
    """Java's `user.country` — the territory of the process's default locale, or `None`.

    See the module docstring's second lifted paragraph for why this is the deprecated
    accessor and why `None` is the right answer when it goes. Under `catch_warnings` so a
    suite run with `-W error` does not fail on a call this module has already declared.
    """
    getter = getattr(locale, "getdefaultlocale", None)
    if getter is None:                       # 3.15 and later, by the deprecation notice
        return None
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        try:
            tag = getter()[0]
        except (ValueError, TypeError):      # an unparsable platform locale
            return None
    if not tag or "_" not in tag:
        return None
    return tag.split("_", 1)[1].split(".", 1)[0]


#: R1's first class: a key that means **the same fact on both runtimes**, so it keeps
#: ij1's name. `name -> thunk`.
#:
#: Thunks and not values, for the reason `user.dir` gives in the module docstring: several
#: of these can move while the process runs, and a dict of strings captured at import
#: would be a snapshot ij1 only takes for some of them.
#:
#: The three with an `IJ.java` citation are #500's — the `IJ.getDirectory` arms that were
#: the only reason this table existed before R1 — and the other eight arrived with #648.
KEPT = {
    # #500's three. Each one's divergence is a paragraph in the module docstring.
    "user.home": lambda: os.path.expanduser("~"),       # IJ.java:1879, :1881
    "java.io.tmpdir": lambda: tempfile.gettempdir(),    # IJ.java:1891
    "user.dir": lambda: os.getcwd(),                    # IJ.java:1903
    # R1's eight. An operating system is an operating system on both runtimes, and so is
    # the user running the process; none of these names says *Java* about anything.
    #
    # `platform.system()` is `"Windows"` where Java's `os.name` is `"Windows 11"` on this
    # desktop — the same fact at a coarser grain, because Java folds the release into the
    # name and Python keeps them in two calls. The release is `os.version` below, so
    # between the two lines the port prints everything ij1's two do and splits them one
    # word differently. Declared rather than concatenated: a `platform.system() + " " +
    # platform.release()` would be this port inventing Java's folding rule.
    "os.name": _os_name,
    # `platform.release()` is `"10"` on Windows 11 and `platform.version()` is
    # `"10.0.26300"`; Java's `os.version` is the latter shape, which is why this is
    # `version()` and not the name-shaped `release()`.
    "os.version": platform.version,
    # `platform.machine()` — `AMD64` here, which is also what a 64-bit JVM reports for
    # `os.arch` on Windows. `IJ.is64Bit` reads this property for the substring `64`
    # (`IJ.java:1230-1234`), and `java_properties.is_64_bit` asks the same question of the
    # same string, so the two agree by construction rather than by coincidence.
    "os.arch": platform.machine,
    "file.separator": _file_separator,
    "path.separator": _path_separator,
    # `getpass.getuser()` is the one of these that can raise — it walks `LOGNAME`, `USER`,
    # `LNAME`, `USERNAME` and then `pwd`, and raises `OSError` when every rung is empty.
    # Answered as `None` there, which is `System.getProperty`'s null and drops the line.
    "user.name": lambda: _user_name(),
    "user.country": _user_country,
    # The module docstring's first lifted paragraph: the I/O charset, not `str`'s.
    "file.encoding": lambda: locale.getpreferredencoding(False),
}

#: R1's second class: a **runtime-identity** fact, which takes the Python analogue under a
#: name that says Python. `java name -> (python name, thunk)`.
#:
#: This is `imagej.version`'s rename (#15) arriving at four more keys — *"where ij1 names
#: the JVM, PyFiji names the interpreter, key and value together"* — and the rule R1 states
#: negatively is the load-bearing half: **never a Python value under a Java name**. So
#: `get_property("java.version")` is `None` below, and a caller that wanted the fact asks
#: for `python.version`.
RENAMED = {
    # `platform.python_version()`, which is `imagej._python_version`'s call and the same
    # fact `imagej.version()` already prints after the semicolon.
    "java.version": ("python.version", platform.python_version),
    # Java's `java.vendor` is the VM's vendor — Oracle, Azul, Eclipse Adoptium. The
    # interpreter's counterpart is which *implementation* is running, because CPython,
    # PyPy and GraalPy are what the question distinguishes and no PEP gives an interpreter
    # a vendor string.
    "java.vendor": ("python.implementation", platform.python_implementation),
    # `java.home` is the JRE's installation directory. `sys.prefix` is the site-specific
    # prefix of the interpreter *as invoked* — so it is the virtual environment inside one,
    # which is the honest answer: that is the Python this process is running.
    # `sys.base_prefix` would be the installation behind it and is the wrong fact, because
    # `java.home` moves with the JVM a launcher picked too.
    "java.home": ("python.home", lambda: sys.prefix),
    # `java.class.path` is where the JVM looks for classes; `sys.path` is where this
    # process looks for modules. Joined with `os.pathsep`, which is how Java spells the
    # same list and is `path.separator` above — so the two lines agree on the separator
    # for the same reason ij1's do.
    "java.class.path": ("python.path", lambda: _path_separator().join(sys.path)),
}

#: R1's third class: a fact with **no analogue**, dropped from the output. `name -> why`.
#:
#: Listed rather than left implicit, because R1's last clause is that the divergence is
#: countable — *"every row that applies R1 carries a table of what was renamed and what was
#: dropped, graded by a test from both ends"*. Graded from both ends means two assertions:
#: every dropped name really has no counterpart, and no name in `KEPT` or `RENAMED` is
#: here. `tests/test_utilities_rows.py` makes both.
DROPPED = {
    "mrj.version": (
        "the Mac Runtime for Java's own version, set by Apple's JVM on Mac OS X and by "
        "nothing else -- JavaProperties.java:18 already guards it with IJ.isMacintosh(), "
        "so ij1 drops the line on every other platform for the same reason this port "
        "drops it everywhere: there is no MRJ under a Python process on any OS"),
    "java.compiler": (
        "the name of the JIT compiler the JVM was asked to load, java.lang.Compiler's "
        "property -- CPython has no JIT to name and no property that would carry one; "
        "the nearest fact, that this interpreter is an AST-walking bytecode VM, is "
        "python.implementation's and is already printed there"),
    "java.ext.dirs": (
        "the JVM's extension directories, removed from Java itself in 9 by JEP 220 -- so "
        "the property is absent on every JVM newer than the one ij1 was written for as "
        "well, and Python's nearest thing, site-packages, is inside sys.path and so is "
        "already printed as python.path"),
}


def _user_name():
    """`getpass.getuser()` with its documented `OSError` turned into ij1's null."""
    import getpass

    try:
        return getpass.getuser()
    except (OSError, ImportError, KeyError):
        return None


#: Every name this table answers, `name -> thunk` — `KEPT` under ij1's names and
#: `RENAMED` under the Python ones. **Derived**, so a name cannot be added to one of the
#: three classes above and forgotten here, and so `DROPPED` is absent by construction
#: rather than by a second list saying so.
_SOURCES = dict(KEPT)
_SOURCES.update({python_name: thunk for python_name, thunk in RENAMED.values()})

#: Direct `System.getProperty` lookups outside `JavaProperties.PROPERTY_KEYS` (such as
#: `line.separator`, read directly at `JavaProperties.java:25` and `XYWriter.java:47`).
#: Kept separate from `KEPT` so R1's 11/4/3 partition of `PROPERTY_KEYS` stays exact.
_EXTRA_SOURCES = {
    "line.separator": _line_separator,
}


def get_property(name):
    """`System.getProperty(String)` — the answer, or `None` for a name with no counterpart.

    `None` is ij1's own `null` and not a PyFiji sentinel; the module docstring argues why
    the two are deliberately indistinguishable here.

    **A Java name that R1 renamed answers `None`**, which is the rule's negative half
    stated in code: `get_property("java.version")` is null and `get_property
    ("python.version")` is this interpreter's. A caller that wants the fact must ask for
    it by the name this port prints, and nothing can get a Python value out of a Java key.

    Exact-match, with no case folding: Java's property names are case-sensitive keys in a
    `Hashtable`, and `IJ.getDirectory`'s `toLowerCase` at `:1867` is applied to its own
    *title* argument, never to the property name it then reads.
    """
    source = _SOURCES.get(name) or _EXTRA_SOURCES.get(name)
    return None if source is None else source()


def answers(name):
    """Whether this table has a counterpart for `name`.

    Separate from `get_property` because the two questions have different answers for a
    property whose value *is* `None`-shaped — and after R1 there are three of those, since
    `user.country`, `user.name` and `file.encoding` can each answer null on a machine whose
    runtime will not say. A reader counting coverage must not have to call the thunks to
    find out; being able to ask without calling is what keeps a census from depending on
    the machine it runs on.
    """
    return name in _SOURCES or name in _EXTRA_SOURCES


def property_names():
    """Every name this table answers, sorted.

    **Not an enumeration of the JVM's property table**: it is the list of names PyFiji has
    a counterpart for, and its length is a fact about this port's R1 classification rather
    than about any runtime. `properties()` below is the enumeration, and the module
    docstring's last section is the difference.
    """
    return tuple(sorted(_SOURCES))


def properties():
    """This process's runtime properties, `name -> value`, in the order `run` prints them.

    **`System.getProperties()`'s counterpart under R1**, and the sentence this module used
    to forbid. `JavaProperties.doFullDump` (`:181-189`) enumerates the JVM's table under
    the heading *All Java Properties*; this enumerates PyFiji's under a heading that names
    Python, which is R1's last clause and is what makes the dump honest rather than
    fabricated — the old refusal was about the **heading**, not about the table.

    **The order is ij1's `show` order and not a `Hashtable`'s**, which is a divergence in
    the port's favour and is declared rather than hidden: `props.keys()` at `:185` is a
    `Hashtable` enumeration, so ij1's dump is in no order at all and two runs of the same
    JVM can disagree. Here the order is `java_properties.PROPERTY_KEYS`' — the order
    `run`'s own `show` calls are written in, with each renamed key in its Java slot — so
    the two blocks of this window read down the same list twice. Nothing in ij1 depends on
    that enumeration's order, because nothing in ij1 can.

    A name whose thunk answers `None` is **omitted**, which is `System.getProperties()`'s
    own shape: a `Hashtable` cannot hold a null value, so a property the runtime has not
    got is not a key of the table ij1 enumerates either.
    """
    from pyfiji.ij1 import java_properties

    out = {}
    for java_name, _condition in java_properties.PROPERTY_KEYS:
        name = printed_name(java_name)
        if name is None:
            continue
        value = get_property(name)
        if value is not None:
            out[name] = value
    return out


def printed_name(java_name):
    """The name this port prints for one of ij1's keys, or `None` if R1 dropped it.

    One function for the three classes, so a caller never branches on them itself —
    `java_properties.run` has eighteen `show` calls and each one asks this. A name that is
    in none of the three raises, because `PROPERTY_KEYS` is the only caller's source and a
    key outside it is a transcription error rather than an absent property.
    """
    if java_name in KEPT:
        return java_name
    if java_name in RENAMED:
        return RENAMED[java_name][0]
    if java_name in DROPPED:
        return None
    raise KeyError(
        f"{java_name!r} is in none of R1's three classes; JavaProperties.run's eighteen "
        f"keys are java_properties.PROPERTY_KEYS and every one of them is classified here")
