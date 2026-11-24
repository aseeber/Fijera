"""TRANSCRIPTION — `java.awt.Desktop.open` and `java.lang.Runtime.exec`, the two doors ij1
leaves the JVM through, which are **not ij1 classes**.

The third module here whose target is another implementation rather than ij1's source, after
`ij1/awt_image.py` and `ij1/java_random.py`. Same declaration as `java_random.py` and the same
reason: what is transcribed is a JDK call, and the module is named after the call rather than
after a file of ij1's.

WHY THERE IS A MODULE FOR THIS
==============================

Twelve menu rows in two classes reach the operating system, and
[#142](https://github.com/aseeber/PyFiji/issues/142) measured `ij.plugin.BrowserLauncher` as one
of exactly **three** classes in the whole 370-row backlog that more than one ticket wants. So the
exit is a mechanism rather than a detail of either class, which is
[#158](https://github.com/aseeber/PyFiji/issues/158), and `tools/outside_jvm.py` is the query that
derives the population: **14 rows cross, and 12 of them are these.**

    door       rows  class
    desktop       7  ij.plugin.SimpleCommands   `File > Show Folder`, arg `showdir<n>`
    process       5  ij.plugin.BrowserLauncher  four `Help` rows and one out of a jar
    clipboard     2  ij.plugin.Clipboard        not this module's — a different door

THE MECHANISM IS TWO DOORS, AND NEITHER IS A DETACHED PROCESS
=============================================================

#158 asked for *"one mechanism that spawns a detached process and does not wait"*, and on the
platform ADR 0001 pins **neither half of that sentence is what ij1 does**. Both halves were
already measured by [#156](https://github.com/aseeber/PyFiji/issues/156) one ticket earlier, in
the doc that named the doors:

* **The seven `Show Folder` rows spawn nothing.** `Runtime.exec(["xdg-open", path])` at
  `SimpleCommands.java:249` is inside `if (IJ.isLinux())` (`:247`); the Windows and macOS arm is
  `Desktop.getDesktop().open(dir)` at `:256-257`, which hands the folder to the shell — and on a
  folder Explorer already shows it focuses the existing window and starts no process at all.
* **The five `BrowserLauncher` rows wait on purpose.** `openURL` spawns `rundll32` at
  `BrowserLauncher.java:95` and then blocks on `process.waitFor()` (`:98-103`) with ij1's own
  reason in a comment above it — *"This avoids a memory leak on some versions of Java on
  Windows"*. Measured here: that wait is **~150 ms**, which is the whole of what
  `command-effects.tsv` records as those rows' `ms_b`.

So `waits` is a **field of each handoff, read off the arm that asks for it**, and not a property
of the facility. A launcher that promised not to wait would have to diverge from ij1 on five of
its twelve rows to keep the promise.

**And waiting is not blocking the UI.** [ADR 0009](../../../docs/adr/0009-command-threading.md)
transcribes ij1's split: every menu click goes through the *threaded* entry point
(`executer.do_command`), and only `IJ.run`'s synchronous one runs on the caller's thread. ij1's
own `GenericDialog.showHelp` reaches `BrowserLauncher.open` on a `MacroRunner` thread for the same
reason. So the 150 ms is paid on a worker in both implementations, and the ticket's *"never block
the UI thread"* is satisfied by where the command runs rather than by what this module does.

THE HANDOFF IS A VALUE BEFORE IT IS AN EFFECT
=============================================

#156 asked whether a spawned process is observable from the reference harness and measured **no**
— a `SecurityManager` sees `cmdarray[0]` and nothing else, `Desktop.open` throws on an AWT
permission naming no file, and a process census races a child that lives 150 ms. Its rule is the
one this module implements:

> the rows close on **the argument they hand the boundary**, resolved at build time from the
> accessor the row itself calls, plus a citation — and the reference records only that the row
> crossed and by which door.

So every exit is a `Handoff` first: door, the fully-resolved argument vector, whether ij1 waits,
and the line that asks. `HANDOFFS` keeps them the way `IJ.logs` keeps the dialogs PyFiji cannot
draw yet — a channel a test reads instead of a screenshot. That is what makes the assertion for
these twelve rows possible at all, and it is the only assertion available: `rundll32` exits **0**
whether or not a browser opened, measured, so even the child's status carries nothing.

WHAT THE SUITE DOES WITH `PERFORM`
==================================

`tests/conftest.py` replaces `PERFORM` for the whole suite. Its standing rule is that nothing in
the suite takes a mouse grab or paints on anybody's desktop, and an Explorer window is painting on
somebody's desktop — so the swap belongs there rather than in each test file, for the same reason
the `real_fonts` fixture does. The failure arms are measured for real without opening anything,
because a missing path and an unregistered URL scheme both fail *quietly*:

    os.startfile("F:/PyFiji/no-such-folder")     FileNotFoundError, winerror 2, ~35 ms
    rundll32 url.dll,FileProtocolHandler x://y   exit 0 after 149.5 ms, no window

WHAT THIS MODULE DOES NOT DECIDE
================================

* **Whether the machine honours the request.** #156 ruled that unobservable and this module
  inherits the ruling. PyFiji makes the call ij1 makes; the shell's answer is the shell's.
* **The clipboard door.** `ij.plugin.Clipboard`'s two rows cross through
  `Toolkit.getSystemClipboard`, which is a third door with a reader as well as a writer, and
  `docs/wayfinder/the-door-and-the-argument.md` §5 is why that one is not a launch at all.
* **A jar-installed row.** `Plugins > Bio-Formats > Help` is the fifth `BrowserLauncher` row and
  it stays `NotBuilt`: its argument is the install's, and a row whose class PyFiji owns but whose
  label no module can declare needs a rule in `executer.register_menu_rows` that does not exist
  yet. [#181](https://github.com/aseeber/PyFiji/issues/181) owns it.
"""
from __future__ import annotations

import errno
import os
import shutil
import subprocess
import sys
import typing
import webbrowser


class Handoff(typing.NamedTuple):
    """One request PyFiji made of the operating system, recorded before it was made.

    `door` is `tools/outside_jvm.py`'s own vocabulary — the same four names its query greps ij1
    for — so a row's door here and its door in `docs/wayfinder/outside-the-jvm.tsv` are the same
    word rather than two spellings that have to be mapped.

    `argv` is what the machine is handed, **fully resolved**: an argument vector for the process
    door, and a one-element vector holding the path for the desktop door. One field for both,
    because the question a test asks of either is the same one — *what did PyFiji ask for* — and
    a `path` field beside an `argv` field would let a caller answer it in two places.

    `waits` is read off the arm, not off the facility. See the module docstring: ij1 waits on five
    of these twelve rows and does not on the other seven, and both are deliberate.

    `cite` is the ij1 line that asks. #156's rule closes these rows on *the argument plus a
    citation*, so the citation travels with the argument instead of living only in a docstring
    above it.
    """

    door: str
    argv: tuple[str, ...]
    waits: bool
    cite: str


#: Every handoff this process has made, oldest first — `IJ.logs`' shape and for `IJ.logs`' reason.
#:
#: A list rather than a return value, because the caller ij1 transcribes discards it: `run` at
#: `BrowserLauncher.java:64-65` throws the `IOException` away, and `showDirectory` returns void.
#: So a test that asserted only what a call returned could not see the argument at all.
HANDOFFS: list[Handoff] = []


def _is_url(target: str) -> bool:
    """True when `target` is an HTTP(S) URL suitable for `webbrowser.open`."""
    return target.startswith(("http://", "https://"))


def _perform(handoff: Handoff):
    """Actually make the request. Replaced by the suite — see the module docstring.

    Returns the child's exit status for a waited process door and `None` otherwise, which is
    `Runtime.exec` plus `Process.waitFor` collapsed into one call: PyFiji has no caller that
    holds a `Process` for anything but its status.
    """
    if handoff.door == "desktop":
        target = handoff.argv[0]
        if sys.platform == "win32":
            # `Desktop.getDesktop().open(File)` on Windows is `ShellExecute` with the `open` verb,
            # and `os.startfile` is `ShellExecuteW` with the same verb. Not an approximation of the
            # JDK's peer: it is the call the peer makes.
            os.startfile(target)
            return None
        if sys.platform == "darwin":
            subprocess.Popen(["open", target])
            return None
        # Linux / POSIX: `xdg-open` if available; otherwise fall back to `webbrowser.open`
        # for URLs, or raise a clear `FileNotFoundError` (`OSError`) when missing.
        if shutil.which("xdg-open"):
            subprocess.Popen(["xdg-open", target])
            return None
        if _is_url(target):
            webbrowser.open(target)
            return None
        raise FileNotFoundError(errno.ENOENT, "xdg-open not found", "xdg-open")
    try:
        proc = subprocess.Popen(handoff.argv)
    except FileNotFoundError:
        if (sys.platform != "win32" and len(handoff.argv) >= 2
                and handoff.argv[0] == "xdg-open" and _is_url(handoff.argv[1])):
            webbrowser.open(handoff.argv[1])
            return 0 if handoff.waits else None
        raise
    return proc.wait() if handoff.waits else None


#: What performs a handoff, so that asserting the request never makes it.
#:
#: A module-level name rather than an argument threaded through `show_directory` and `openURL`:
#: the two call sites are transcriptions of ij1 lines that take no such argument, and adding one
#: would put a test's needs into the shape of the port. `tests/conftest.py` swaps this.
PERFORM = _perform


def hand_off(handoff: Handoff):
    """Record the request, then make it — in that order, because the record is the assertion.

    A throw out of `PERFORM` leaves the handoff in `HANDOFFS`, which is deliberate: both callers
    have an error arm that ij1 reaches *through* the exception, and a test for that arm needs to
    see the argument the failed call was given.

    **A status comes back only where ij1 waits for one**, and the discipline is here rather than
    in `PERFORM` so that a stand-in cannot weaken it. ij1 has exactly one reader of a status —
    `openURL`'s `which` probes at `BrowserLauncher.java:114` — and every other exit throws its
    `Process` away. A facility that returned something for the non-waiting calls would let a
    caller branch on a value ij1 never had.
    """
    HANDOFFS.append(handoff)
    status = PERFORM(handoff)
    return status if handoff.waits else None


def desktop_open(path, cite: str) -> None:
    """`Desktop.getDesktop().open(File)` — the desktop door, and it does not wait.

    ij1's own call is three lines (`SimpleCommands.java:255-257`): `Desktop.getDesktop()`, then
    `desktop.open(dir)`, inside a `try` whose `catch (Exception e)` builds the message. The
    getter is not transcribed as a step of its own — it is a singleton lookup that cannot fail
    on a desktop this project targets, measured: `Desktop.isDesktopSupported()` and
    `isSupported(Action.OPEN)` are both true under the bundled JRE.

    Raises `OSError` where ij1 catches `Exception`. `os.startfile` on a path that is not there
    is `FileNotFoundError` with winerror 2, measured, so the caller's error arm is reachable and
    asserted rather than assumed.
    """
    hand_off(Handoff("desktop", (str(path),), False, cite))


def runtime_exec(command, cite: str, *, waits: bool = False):
    """`Runtime.getRuntime().exec(...)` — the process door, at ij1's own wait discipline.

    `command` is either an argument vector, which is `exec(String[])`, or a **string**, which is
    `exec(String)` — and the two are not the same call. `exec(String)` breaks its argument with a
    `StringTokenizer` on the default delimiters, so the vector is whitespace-separated. Measured
    under `jjs`, which is where this is decidable without a Fiji:

        rundll32 url.dll,FileProtocolHandler http://imagej.net/ij
            -> ["rundll32", "url.dll,FileProtocolHandler", "http://imagej.net/ij"]
        rundll32 url.dll,FileProtocolHandler http://x/a b.html
            -> ["rundll32", "url.dll,FileProtocolHandler", "http://x/a", "b.html"]

    **The second line is a latent defect of ij1's, transcribed rather than fixed.** A URL holding
    a space arrives at `rundll32` as two arguments and the tail is dropped. None of the five URLs
    ij1's own menu carries has one, so nothing here is wrong today — and a port that split on
    whitespace *correctly* would open a different page than ij1 does the day one does.

    `waits` defaults to false because `exec` itself never waits; `BrowserLauncher.java:98-103`
    passes true, and that line is ij1's, not this facility's.
    """
    # `exec(String)`'s tokenizer, and `str.split()` is it: both break on runs of whitespace and
    # neither honours a quote. Java's default `StringTokenizer` delimiters are " \t\n\r\f", which
    # is `str.split()`'s set without the vertical tab.
    argv = tuple(command.split()) if isinstance(command, str) else tuple(command)
    return hand_off(Handoff("process", argv, waits, cite))
