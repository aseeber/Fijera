"""TRANSCRIPTION — ij/plugin/BrowserLauncher.java, the four `Help` rows and `openURL`.

One of exactly **three** classes [#142](https://github.com/aseeber/PyFiji/issues/142) measured as
wanted by more than one ticket in the whole 370-row backlog — the other two being
`ij.plugin.frame.Editor` and `RoiManager` — which is why the door underneath it is
`ij1/outside.py` and a mechanism of its own rather than a private helper here.
[#158](https://github.com/aseeber/PyFiji/issues/158) is both.

FIVE ROWS, AND THE FIFTH HAS NO LABEL A MODULE CAN DECLARE
==========================================================
`tools/outside_jvm.py` derives the population and gives this class five rows through one method
(`:95`). Four are `Menus.addMenuBar`'s own and are here:

    Help > ImageJ Website...    arg ""  ->  IJ.URL2                Menus.java:243
    Help > Dev. Resources...    IJ.URL2 + "/developer/index.html"  Menus.java:245
    Help > Macro Functions...   a literal on wsr.imagej.net        Menus.java:246
    Help > Release Notes...     a literal on wsr.imagej.net        Menus.java:252

The fifth is `Plugins > Bio-Formats > Help`, installed from a jar's `plugins.config` and present
only when an install is read. **It runs as of [#181](https://github.com/aseeber/PyFiji/issues/181),
and not through `MENU_ROWS`**: both halves of that entry belong to the install — the label, which
does not exist without one, and the URL, which is another project's to change — so what this module
declares is `MENU_ANY_ARGUMENT` below and the argument comes out of the entry. That is the whole of
the difference between this class and `ij.plugin.filter.ImageMath`, which backs nineteen rows and
answers two: `openURL` takes a *URL* where `ImageMath.run` takes an *opcode*, so there is no arm to
miss. `executer.ANY_ARGUMENT` carries the measurement — deriving the same rule from what each
module transcribes, rather than from what it declares, would have started 44 rows running, 43 of
them arms their own class deliberately does not have.

THE ARGUMENT WAS WRONG AND NOTHING COULD SEE IT
===============================================
`Dev. Resources...` was registered on `https://wsr.imagej.net/developer/index.html`. ij1 builds it
as `IJ.URL2+"/developer/index.html"` (`Menus.java:245`) and `IJ.URL2` is
**`http://imagej.net/ij`** (`IJ.java:48`) — a different host, a different scheme and a different
path. `ij1/ij.py` had the constant right, with the right line, all along; `menus.py` wrote the
string out from a reading and cited `IJ.java:99`, which is not it.

**Nothing checked it, and the reason is the shape of the defect.** The row was unbuilt, so its
argument was never used by anything — and #156's rule for a row that crosses out of the JVM is
that *the argument is the whole of the observable*. So the one row-level fact these five rows have
was, for this one, unasserted and wrong at the same time. The measurement that catches it is
PyFiji's own command table against `docs/wayfinder/command-inventory.tsv`, **entry for entry**:
416 labels, 411 identical, 2 that the install deliberately retargets
(`MenuRefresher.overrideCommands`, named in `executer.register_menu_rows`), and this one.
`tests/test_command_registry.py` is where that now runs, and it is a per-entry pin rather than a
count — [#157](https://github.com/aseeber/PyFiji/issues/157)'s lesson, one ticket later.

TWO ARMS ARE TRANSCRIBED AND ONE REFUSES, WHICH IS ij1's OWN SPLIT
==================================================================
`openURL` (`:87-125`) is a three-way platform branch and the three arms are three different
mechanisms, not three spellings of one:

* **Windows** (`:91-103`) spawns `rundll32 url.dll,FileProtocolHandler <url>` and **waits**. The
  wait is ij1's, with ij1's reason in a comment — *"This avoids a memory leak on some versions of
  Java on Windows"* — and it is ~150 ms, measured, which is exactly what
  `command-effects.tsv` records as these rows' `ms_b`. See `ij1/outside.py` on why waiting is not
  blocking the UI.
* **Linux** (`:104-124`) probes eight browsers with `which` and execs the first that answers. Both
  halves are the process door, so both are transcribed.
* **macOS** (`:89-90`) is `IJ.runMacro("exec('open', getArgument())", url)` — the *macro
  interpreter*, which PyFiji does not have. It refuses by name, and only on a Mac.

The `error` flag (`:56`, `:61`) is `false` for the life of the process: nothing in 1.54p ever
assigns it. Transcribed as the field it is rather than dropped, because `run`'s first line reads
it and a reader who cannot find the writer should find the answer here.
"""
from __future__ import annotations

import platform
import shutil

from pyfiji.ij1 import outside
from pyfiji.ij1.ij import IJ, URL2
from pyfiji.ij1.shortfall import NotTranscribed

#: `openURL`'s macOS arm, and the only thing here that refuses.
#:
#: Worded as the mechanism rather than as this class, which is `executer.MECHANISM_GAPS`' rule —
#: even though it is raised by the arm and never registered, because no *row* is behind it. On
#: Windows and Linux all four rows run; on a Mac all four would stop here, and the sentence has
#: to be the one a Mac user reads.
MAC_ARM_GAP = ("ij.macro.Interpreter, for IJ.runMacro(\"exec('open', getArgument())\") "
               "(BrowserLauncher.java:89-90)")

#: `private static boolean error`, `BrowserLauncher.java:56` — and nothing in 1.54p writes it.
#:
#: A module-level name rather than a class attribute because ij1's is `static`: `run` reads it at
#: `:61` and a second `BrowserLauncher` instance would read the same field. Kept at all because
#: `run`'s first statement is a test of it, and a transcription that dropped the test would leave
#: `:61` uncited.
error = False


def open_url(url):
    """openURL, BrowserLauncher.java:87-125 — the three-way platform branch.

    Raises `OSError` where ij1 raises `IOException`; both callers here catch it, and
    `ij1/outside.py` records what was asked for either way. The `errorMessage` local at `:88` is
    assigned and never read in 1.54p — a named absence rather than a transcribed dead store.
    """
    if IJ.is_mac_osx():                                             # :89
        raise NotTranscribed(f"PyFiji has no {MAC_ARM_GAP}")        # :90
    if IJ.is_windows():                                             # :91
        cmd = "rundll32 url.dll,FileProtocolHandler " + url         # :92
        if _os_name().startswith("Windows 2000"):                   # :93
            cmd = "rundll32 shell32.dll,ShellExec_RunDLL " + url    # :94
        # `:95` is the spawn and `:98-100` the wait, with ij1's own reason above them. One call
        # here: `outside.runtime_exec` collapses `exec` and `waitFor` because ij1's only use of
        # the `Process` is to wait on it and read a status it then discards.
        #
        # `:101-103` turns an `InterruptedException` into an `IOException`. Not transcribed:
        # Python's `Popen.wait` does not raise on interruption, so there is no arm to put it in,
        # and inventing one would be a branch ij1 reaches and PyFiji could not.
        outside.runtime_exec(cmd, "BrowserLauncher.java:95,98-100", waits=True)
        return
    # `:104-124` — "Assume Linux or Unix", and it is two exits rather than one: eight `which`
    # probes that wait for a status, then the browser itself, which does not.
    browsers = ("xdg-open", "netscape", "firefox", "konqueror",      # :109
                "mozilla", "opera", "epiphany", "lynx")
    browser_name = None                                             # :110
    # `:112`'s loop stops on the first browser that answers — `count<browsers.length &&
    # browserName==null` — which a `break` says in one place instead of two.
    which_missing = False
    for candidate in browsers:                                      # :112
        # `:113-115` — `new String[] {"which", browsers[count]}`, waited on for its status.
        if not which_missing:
            try:
                found = outside.runtime_exec(("which", candidate),
                                             "BrowserLauncher.java:113-115",
                                             waits=True) == 0
            except FileNotFoundError:
                # Minimal Linux containers may omit `/usr/bin/which`; fall back to
                # `shutil.which` so candidate resolution still works cleanly.
                which_missing = True
                found = shutil.which(candidate) is not None
        else:
            found = shutil.which(candidate) is not None
        if found:
            browser_name = candidate                                # :115
            break
    if browser_name is None:                                        # :117
        IJ.error("BrowserLauncher", "Could not find a browser")      # :118
    else:
        outside.runtime_exec((browser_name, url),                    # :120
                             "BrowserLauncher.java:120")
    # `:121-123` wraps any `Exception` from the block above in an `IOException`. Not transcribed
    # for the same reason `:101-103` is not: what it catches is `InterruptedException` from a
    # `waitFor`, and `OSError` from an `exec` already leaves this function as itself.


def _os_name():
    """`System.getProperty("os.name")`, read where `BrowserLauncher.java:93` reads it.

    **Python cannot reproduce Java 8's value on this machine, and the branch that tests it cannot
    tell.** Measured under the bundled JRE: `os.name` on this Windows 11 box is **"Windows 10"**,
    because Windows 11 reports major version 10 and Java 8 predates the workaround. Python's
    `platform.release()` says `"11"`. The only test ij1 makes is a `"Windows 2000"` prefix, which
    is false for both, so the divergence is declared here and cannot reach an outcome.

    `IJ` keeps `osname` private with no accessor (`IJ.java:90`), which is why this reads the
    property rather than asking `IJ` — as `BrowserLauncher` itself does.
    """
    return f"{platform.system()} {platform.release()}"


class BrowserLauncher:
    """BrowserLauncher, BrowserLauncher.java:51-127. A `PlugIn`: `run(theURL)` plus two statics.

    Its parameter is named `theURL` and not `arg`, which is one of the nine spellings
    [#157](https://github.com/aseeber/PyFiji/issues/157) measured across the 155 classes behind a
    row — and this class is why that ticket exists in the shape it does: a gate hardcoded to the
    name `arg` read this class as having no argument test at all.
    """

    def run(self, the_url):
        """run(String), BrowserLauncher.java:60-66 — and the empty argument is a real value.

        `ImageJ Website...` carries no argument, so `:62-63` is the row's whole target
        resolution: `theURL` arrives `""` and becomes `IJ.URL2`. A port that treated `""` as
        *unset* would open nothing for one of the four rows and would look correct on the
        other three.

        `:64-65` catches the `IOException` and **does nothing with it**. Transcribed as the
        silent swallow it is: `outside.HANDOFFS` has the argument either way, which is what
        makes the swallow assertable instead of invisible.
        """
        if error:                                                   # :61
            return
        if the_url is None or the_url == "":                        # :62
            the_url = URL2                                          # :63
        try:
            open_url(the_url)                                       # :64
        except OSError:                                             # :65
            pass

    @staticmethod
    def open(url):
        """open, BrowserLauncher.java:73-80 — the macro entry point, `call(...)`'s target.

        Returns the exception's message on failure and `""` on success, which is ij1's own
        convention here and the reason `GenericDialog.showHelp` can ignore the result: an empty
        string and a message are both truthy-tested nowhere. `ui/generic_dialog._help_clicked`
        is PyFiji's caller.
        """
        try:
            open_url(url)                                           # :75
        except OSError as e:                                        # :76
            return str(e)                                           # :77
        return ""                                                   # :79


#: `Help ▸ …`, the four rows `Menus.addMenuBar` installs. `executer.ROW_DECLARATIONS`' first
#: bullet: `label -> argument`, the argument being what the props entry carries in parentheses.
#:
#: `ImageJ Website...` carries **none** — `addPlugInItem(help, "ImageJ Website...",
#: "ij.plugin.BrowserLauncher", 0, false)` — so its argument is `""`, which `run` turns into
#: `IJ.URL2` at `:62-63` rather than treating as a missing value.
#:
#: The two literals are ij1's own strings and the one built value is built here the way
#: `Menus.java:245` builds it, from `IJ.URL2` and not from a copy of what it resolves to. That is
#: the whole of what went wrong before this ticket, and `tests/test_command_registry.py` now
#: compares all 416 entries against the measured inventory so it cannot happen quietly again.
MENU_ROWS = {
    "ImageJ Website...": "",                                            # Menus.java:243
    "Dev. Resources...": URL2 + "/developer/index.html",                # Menus.java:245
    "Macro Functions...":
        "https://wsr.imagej.net/developer/macro/functions.html",        # Menus.java:246
    "Release Notes...": "https://wsr.imagej.net/notes.html",            # Menus.java:252
}

MENU_COMMAND = BrowserLauncher

#: All four of `MENU_ROWS` — every row this module registers runs. `executer.ROW_DECLARATIONS`'
#: `BUILT_LABELS` paragraph requires the declaration whether or not it excludes anything, and
#: here it excludes nothing.
#:
#: **It says nothing about the fifth row and cannot**, which is what
#: `command_survey.is_built`'s `label not in rows` fallthrough is for: a label this module
#: never declared is not this tuple's to vouch for, exactly as the 36
#: `File ▸ Open Samples` rows `executer.register_open_samples` registers are not
#: `url_opener.BUILT_LABELS`' — the same shape, one ticket later.
BUILT_LABELS = ("ImageJ Website...", "Dev. Resources...", "Macro Functions...",
                "Release Notes...")

#: `executer.ANY_ARGUMENT`'s one entry, and the claim it makes is that **`openURL` answers
#: every argument an entry can carry**, not merely that this module transcribes the class.
#:
#: `openURL` (`:87-125`) takes `theURL` straight to a platform branch and hands it to
#: `ij1/outside.py`'s process door — there is no table of accepted values to be outside of,
#: which is why the claim is true here and false for every one of the other nine classes
#: [#181](https://github.com/aseeber/PyFiji/issues/181) measured. The one gap the class does
#: have is the macOS arm (`MAC_ARM_GAP` above), and it is a *platform's* gap rather than an
#: argument's: on a Mac all five rows refuse and on Windows and Linux all five run, so it
#: divides the rows not at all.
MENU_ANY_ARGUMENT = "ij.plugin.BrowserLauncher"
