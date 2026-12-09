"""The two locks the Fiji-side instruments contend for, and the census of who holds which -- #149.

Nothing in this repo serialised on a Fiji launch: `--allow-multiple` is on every launch line, so
two agents CAN start two Fijis, and #61 measured what that costs --

    "Two probe processes on one output file produce a table that looks complete... Every row
    agreed with itself."  (docs/agents/measuring.md)

-- and its prescribed fix, a lock carrying the holder's pid whose staleness is decided by asking
whether that process is alive, existed in exactly one file. This is that lock, once, for both
languages, plus the per-run output directory that makes a collision impossible rather than merely
loud.

TWO LOCKS, NOT ONE, BECAUSE THEY ARE HELD BY DIFFERENT THINGS
-------------------------------------------------------------
`fiji-session`  a running Fiji, launched by `--launch` below. What it
                protects is not the JVM -- two JVMs are fine -- but the *singletons* a session
                owns: `~/.imagej/IJ_Prefs.txt`, the `build/` output path a script hardcodes, and
                `WindowManager`'s idea of the current image.
`desktop`       the interactive desktop. A shown `QMenu` takes a **mouse grab**
                (`tools/qt_origins.py:26-28`) and driven Fiji menu tracking takes the pointer
                (`measuring.md`), so two of those cannot coexist however many JVMs there are.

They are independent, and that is the operational point: a `jjs` reference and a Qt-popup round
run concurrently, two Qt-popup rounds do not, and a Fiji-side sweep and a Qt-popup round do not
share a lock but do share a screen. `python tools/fiji_locks.py --census` prints who holds what.

WHY THE LOCK IS AT THE LAUNCHER AND NOT INSIDE 27 SCRIPTS
---------------------------------------------------------
Every Fiji-side instrument is a `*.js` file launched by a command line recorded in its own header
comment, and `--census` counts **27** of them. Putting a lock inside each one is 27
implementations of the same forty lines in a language with no `ProcessHandle` -- and it still
would not stop the twenty-eighth. Putting it at the *launcher* is one implementation that no
instrument can bypass, and `--check` is what keeps the raw command line from coming back: it fails
on any copyable `ImageJ-win64` command line in the repo that is not this launcher's own.

The one thing that arrangement does not cover is a human typing the launcher by hand, and #149
measured what that costs: the form 26 headers used to record does not run the script at all, so
"by hand" was already the broken path. See `launch()`.
"""
from __future__ import annotations

import argparse
import ctypes as C
import os
import pathlib
import re
import subprocess
import sys
import time

if sys.platform == "win32":
    import ctypes.wintypes as W
else:
    W = None

REPO = pathlib.Path(__file__).resolve().parent.parent
TOOLS = REPO / "tools"
LOCKS = REPO / "build" / "locks"
RUNS = REPO / "build" / "runs"

FIJI = pathlib.Path("C:/Utility/Fiji.app")
LAUNCHER = FIJI / "ImageJ-win64.exe"

#: The measured half of the census, written by `tools/session_witness.py --sweep` -- what each
#: instrument does when it is run *without* the session its header books. Read as a file so this
#: module stays importable by the one that writes it.
SESSION_NEED = REPO / "docs" / "wayfinder" / "session-need.tsv"

#: The environment variable a launched instrument reads to find its own output directory. A
#: `-D` cannot carry it: the launcher swallowed one whose value was an absolute Windows path
#: (`tools/prefs_reference.js`'s own note), and the script then ran to a null filename and
#: blocked. The environment passes through the launcher untouched.
RUN_DIR_ENV = "PYFIJI_RUN_DIR"

KINDS = ("fiji-session", "desktop")


# ---------------------------------------------------------------------------------------
# The lock
# ---------------------------------------------------------------------------------------

k32 = C.WinDLL("kernel32", use_last_error=True) if sys.platform == "win32" else None


def alive(pid: int) -> bool:
    """Whether `pid` is a running process -- `OpenProcess` with query-limited access on Windows,
    `os.kill(pid, 0)` on POSIX.

    `os.kill(pid, 0)` is the portable idiom and it is wrong on Windows: Python maps signal
    0 onto `TerminateProcess`, so the "check" kills what it finds. This is the reading
    `tools/native_filedialog.py` was carrying alone; it imports it from here now.
    """
    if k32 is None:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        except PermissionError:
            return True
        except OSError:
            return False
        return True
    handle = k32.OpenProcess(0x1000, False, pid)     # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return False
    code = W.DWORD()
    ok = k32.GetExitCodeProcess(handle, C.byref(code))
    k32.CloseHandle(handle)
    return bool(ok) and code.value == 259            # STILL_ACTIVE


class Held(Exception):
    """A live holder has the lock. The message names the pid, so the operator can look."""


class Lock:
    """One named lock, taken with `O_CREAT|O_EXCL` and carrying the holder's pid.

    A stale lock is a **message**, not a wait: the holder is dead, so waiting is waiting for
    nothing. A live lock is a refusal, and the refusal names the pid -- because the first version
    of this in `native_filedialog.py` only said *"delete this if it is stale"*, and the operator
    who then deleted a lock a live watcher held got two watchers and a table with every case in
    it twice. A duplicated row is the worst kind of wrong: both copies agree, so nothing looks
    broken.
    """

    def __init__(self, kind: str):
        if kind not in KINDS:
            raise ValueError(f"unknown lock {kind!r}; the two are {KINDS}")
        self.kind = kind
        self.path = LOCKS / f"{kind}.lock"
        self._fd = None

    def acquire(self) -> Lock:
        LOCKS.mkdir(parents=True, exist_ok=True)
        while True:
            try:
                self._fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                break
            except FileExistsError:
                holder = self._holder()
                if holder is not None and alive(holder):
                    raise Held(
                        f"the {self.kind} lock is held by pid {holder} ({self.path}). "
                        f"Two of these on one output file produce a table that looks "
                        f"complete — #61. Wait, or kill that process.") from None
                print(f"taking over a stale {self.kind} lock (holder "
                      f"{holder!r} is not running)")
                self.path.unlink(missing_ok=True)
        os.write(self._fd, f"{os.getpid()}\n".encode())
        os.close(self._fd)
        self._fd = None
        return self

    def _holder(self) -> int | None:
        try:
            text = self.path.read_text(encoding="utf-8").strip()
        except OSError:
            return None
        return int(text) if text.isdigit() else None

    def release(self) -> None:
        self.path.unlink(missing_ok=True)

    def __enter__(self):
        return self.acquire()

    def __exit__(self, *exc):
        self.release()
        return False


def run_dir(kind: str, pid: int | None = None) -> pathlib.Path:
    """A per-run output directory: `build/runs/<kind>-<pid>/`.

    The pid is the discriminator rather than a timestamp, and that is deliberate. A timestamp
    can repeat (two runs in the same second) and it cannot be checked; a pid is unique among
    *live* processes, which is exactly the population that could collide, and `alive()` can say
    whether the directory's owner is still there. So a leftover directory is attributable.
    """
    pid = os.getpid() if pid is None else pid
    d = RUNS / f"{kind}-{pid}"
    d.mkdir(parents=True, exist_ok=True)
    return d


# ---------------------------------------------------------------------------------------
# The census: which instrument holds which lock
# ---------------------------------------------------------------------------------------

#: Instruments that take the **desktop** lock: they show a menu, grab the mouse, drive the
#: pointer, or read pixels off the screen. Named rather than detected, because what makes an
#: instrument interactive is what it does with the pointer and no grep sees that.
#:
#: **True of the pointer, and not true of the lock** --
#: [#203](https://github.com/aseeber/PyFiji/issues/203). A `Lock("desktop")` is a call, and a grep
#: sees a call: `session_witness.py` takes one in `sweep()`, was in no entry here, and was censused
#: under *runs beside anything* while `docs/wayfinder/session-need.md` §6 said it holds the lock.
#: `TAKES_DESKTOP` below is the ratchet -- detection as a lower bound on the naming, never a
#: replacement for it, because the instruments that grab a mouse without saying so are still the
#: majority of this dict.
DESKTOP: dict[str, str] = {
    "tools/qt_origins.py": "shows a real QMenu — a shown popup takes a mouse grab (:26-28)",
    "tools/menutree.py": "--drive tracks Fiji's own menus with the pointer",
    "tools/menubar_fiji.js": "opens Fiji's drop-downs on screen",
    "tools/menupopup_fiji.js": "opens Fiji's popup on screen",
    "tools/roi_popup_reference.js": "opens the ROI popup on screen",
    "tools/native_filedialog.py": "a shell file dialog is modal and on top of everything",
    "tools/capture.py": "captures the screen: another window on top is another reading",
    "tools/menuband.py": "captures the menu band",
    "tools/menupopup.py": "captures a popup",
    # Found by the ratchet below rather than by reading, and it is #161's own finding repeating one
    # column over: `instruments()` excluded this file from the census because the population rule
    # was a typed list, and `locks_for()` then excluded it from the *desktop* half for the same
    # reason. Its `measure_held` docstring says "under **both** locks: two Fiji windows are on
    # screen for the duration" -- the most explicit statement of a desktop lock in `tools/`, in the
    # one file the desktop census could not see.
    "tools/launch_forms.py": "measure_held holds both locks: two Fiji windows are on screen",
    # Only under `--sweep`, and that is the same shape as `menutree.py` above: the lock is a
    # property of the file and the mode is why. An instrument stripped of its Fiji can still reach
    # the desktop -- `open_dialog_reference.js` under `jjs` shows a modal native file dialog and
    # owns the screen until the timeout (`session_witness.py:sweep`).
    "tools/session_witness.py": "--sweep runs stripped instruments under jjs and one of them "
                                "shows a modal native file dialog",
}

#: A source that **takes** the desktop lock, whatever its author wrote in `DESKTOP`. Deliberately
#: narrower than `HOLDS_LOCK` below, which matches either lock: this one asks a single question a
#: grep can answer without judgement, so a `False` from it is not evidence of anything.
TAKES_DESKTOP = re.compile(r"Lock\(\s*[\"']desktop[\"']")

#: What marks an instrument as needing a running Fiji: its own recorded command line.
LAUNCH_MARK = re.compile(
    r"ImageJ-win64|--allow-multiple|fiji_locks\.py --launch")   # QUOTED-LAUNCH-LINE: a pattern
JJS_MARK = re.compile(r"jjs\.exe|nashorn\.jar|jdk\.nashorn\.tools\.Shell")

#: A Python file that takes one of these locks or launches Fiji through this module. Derived rather
#: than listed, because a list of lock-takers written by hand omitted two of them -- see
#: `instruments()`. `def launch` and `def acquire` are this module's own definitions, not uses.
HOLDS_LOCK = re.compile(r"fiji_locks\.Lock\(|fiji_locks\.launch\(|Lock\(\"(fiji-session|desktop)\"")


def instruments() -> list[pathlib.Path]:
    """Every `*.js` in `tools/`, plus the `*.py` ones that name a lock or drive the desktop.

    The `*.js` files are the whole population by construction -- there is no other way to be a
    Nashorn instrument. The Python side is not censused wholesale on purpose: most of `tools/*.py`
    is a `--compare` half that reads a committed table and touches neither lock, and listing 54
    files to say "none" of 45 of them would bury the ones that matter.

    **The `.py` half used to be `DESKTOP`'s keys alone, and that missed two of its own launchers.**
    `prefs_isolation.py` and `launch_forms.py` each take `Lock("fiji-session")` and launch Fiji --
    they are the *most* session-bound things in `tools/` -- and neither appeared in the census,
    because the rule listed the files somebody had typed into `DESKTOP` rather than asking which
    files take a lock. Both were added by the two tickets that built the lock
    ([#149](https://github.com/aseeber/PyFiji/issues/149),
    [#160](https://github.com/aseeber/PyFiji/issues/160)), which is how a population rule ends up
    excluding exactly the thing it was written to describe. Derived now: a `.py` that says
    `Lock(` or `launch(` is in, whoever wrote it.
    """
    python = {REPO / r for r in DESKTOP if r.endswith(".py")}
    for path in sorted(TOOLS.glob("*.py")):
        # This module is not a holder of the lock; it *is* the lock, and it names both by
        # definition. Excluded by name because there is only one of it.
        if path.name == pathlib.Path(__file__).name:
            continue
        if HOLDS_LOCK.search(path.read_text(encoding="utf-8", errors="replace")):
            python.add(path)
    return sorted(TOOLS.glob("*.js")) + sorted(python)


def needs_session(path: pathlib.Path) -> bool:
    """Whether this instrument's own header says it is run inside a Fiji.

    The mark is the command line the file records for itself, and that used to be the only place
    the fact was written down -- a weakness this docstring named before anything measured it: a
    script whose header says nothing reads as `jjs`. `--check` makes the omission loud by requiring
    every instrument to say one or the other.

    **This is still the declared reading, on purpose.** `measured_need()` below is the second
    source, and the two are kept apart rather than merged: this one is what the author wrote, that
    one is what a JVM found, and a census that quietly preferred either would hide the disagreement
    that is worth reading ([#161](https://github.com/aseeber/PyFiji/issues/161)).
    """
    return bool(LAUNCH_MARK.search(path.read_text(encoding="utf-8", errors="replace")))


def measured_need() -> dict[str, str]:
    """Instrument -> what running it *without* a Fiji actually did. `{}` if nobody has measured.

    Read from `docs/wayfinder/session-need.tsv` as a file rather than by importing the module that
    writes it, because that module imports this one. One outcome means the session was not needed:
    `reproduced`. Every other outcome -- `threw`, `differs`, `partial`, `timed-out` -- is the
    instrument saying it was.

    **`refused` is the exception this sentence used to omit**
    ([#203](https://github.com/aseeber/PyFiji/issues/203)). It is a gap in coverage rather than a
    reading, and it lands on the "needed" side here by default: the sweep never ran, so this
    module reports a session requirement nothing measured. `session_witness.sweep_freshness()` is
    what keeps that visible -- the outcome vocabulary is derived off the sweep's own returns now,
    so a word this docstring forgets is a word the check still knows.
    """
    if not SESSION_NEED.exists():
        return {}
    out = {}
    for line in SESSION_NEED.read_text(encoding="utf-8").splitlines()[1:]:
        if line:
            rel, outcome, _, _ = ([*line.split("\t"), "", ""])[:4]
            out[rel] = outcome
    return out


def locks_for(path: pathlib.Path) -> tuple[str, ...]:
    """The locks one instrument holds -- a **set**, because the two are not a partition.

    This is the correction that measuring the census made to the first draft of it, which had one
    bucket per instrument. `menubar_fiji.js`, `menupopup_fiji.js`, `roi_popup_reference.js` and
    `menutree.py --drive` each open a real menu **inside a running Fiji**, so they hold both: the
    session, because they are a launch, and the desktop, because a shown menu grabs the mouse.
    A one-bucket model files them under `desktop` and then says a Fiji-side sweep may run beside
    them, which is exactly the collision it was written to prevent.
    """
    held = []
    if needs_session(path):
        held.append("fiji-session")
    if path.relative_to(REPO).as_posix() in DESKTOP:
        held.append("desktop")
    return tuple(held)


#: The findings doc whose §3 table restates this census. It said 27 / 9 / 27 against a live
#: 33 / 11 / 5 ([#203](https://github.com/aseeber/PyFiji/issues/203)) -- a document that repeats a
#: derivation is a second copy of it, and a second copy is a thing to join rather than proof-read.
LOCKS_DOC = REPO / "docs" / "wayfinder" / "fiji-locks.md"

#: A row of that table: the lock in backticks or bare, then its count. `both` and `neither` are not
#: locks; they are read exactly like the two that are, because what is being checked is the cell.
LOCKS_DOC_ROW = re.compile(r"^\|\s*\**`?([a-z-]+)`?\**\s*\|.*\|\s*\**(\d+)\**\s*\|\s*$")


def doc_census(text: str | None = None) -> dict[str, int]:
    """The counts §3 of `fiji-locks.md` states, read back out of its own markdown."""
    if text is None:
        text = LOCKS_DOC.read_text(encoding="utf-8") if LOCKS_DOC.exists() else ""
    return {hit.group(1): int(hit.group(2))
            for hit in (LOCKS_DOC_ROW.match(line) for line in text.splitlines()) if hit}


def live_census_counts(rows: dict[tuple[str, ...], list[str]] | None = None) -> dict[str, int]:
    """The same four cells, derived. The rows OVERLAP: `both` is counted in the first two as well.

    That is what a set model means, and stating it as a table of disjoint buckets is the one-bucket
    draft the census was corrected away from.
    """
    rows = census() if rows is None else rows
    held = {rel: locks for locks, paths in rows.items() for rel in paths}
    return {
        "fiji-session": sum(1 for locks in held.values() if "fiji-session" in locks),
        "desktop": sum(1 for locks in held.values() if "desktop" in locks),
        "both": sum(1 for locks in held.values()
                    if {"fiji-session", "desktop"} <= set(locks)),
        "neither": sum(1 for locks in held.values() if locks == ()),
    }


def undeclared_desktop(sources: dict[str, str] | None = None) -> list[str]:
    """Files that take `Lock("desktop")` in their own source and are not declared in `DESKTOP`.

    The one direction of the desktop census a grep can decide, and it found one
    ([#203](https://github.com/aseeber/PyFiji/issues/203)). The other direction -- an entry in
    `DESKTOP` that takes no lock -- is deliberately *not* asserted: seven of the nine grab the
    pointer through `Robot`, a capture or a shown menu without ever naming a lock, which is the
    reason the dict is authored in the first place.

    This module is excluded for the reason `instruments()` excludes it: it is not a holder of the
    lock, it *is* the lock, and it names both by definition.
    """
    if sources is None:
        sources = {p.relative_to(REPO).as_posix(): p.read_text(encoding="utf-8", errors="replace")
                   for p in sorted(TOOLS.glob("*.py"))
                   if p.name != pathlib.Path(__file__).name}
    return sorted(rel for rel, src in sources.items()
                  if TAKES_DESKTOP.search(src) and rel not in DESKTOP)


def declared_but_not_needed() -> list[str]:
    """Instruments whose header books a session and whose reading did not need one.

    Three, measured ([#161](https://github.com/aseeber/PyFiji/issues/161)). They keep the lock: the
    committed table was taken under a launch, and moving the header to `jjs` would re-attribute
    committed evidence to a technique it was not taken with, which is ADR 0015's business and not a
    scheduler's. What this list is *for* is the other direction -- a queue can skip them.
    """
    measured = measured_need()
    return sorted(rel for rel, outcome in measured.items()
                  if outcome == "reproduced" and needs_session(REPO / rel))


def unmeasured_sessions() -> list[str]:
    """Session instruments the sweep has never run. The ratchet that keeps the two censuses level.

    A new Fiji-side instrument is declared by its header and measured by nobody, so it lands here
    the day it is added -- which is the same shape as `--check`'s existing requirement that every
    instrument record a command line at all.
    """
    measured = measured_need()
    return [rel for locks, paths in census().items() if "fiji-session" in locks
            for rel in paths if rel not in measured]


def census() -> dict[tuple[str, ...], list[str]]:
    """Every instrument against the locks it holds. `()` runs concurrently with anything.

    `unmarked` is not a lock and is not `()`: it is an instrument whose header records no command
    line at all, so nothing -- not this tool and not a reader -- can tell which of the two it is.
    """
    out: dict[tuple[str, ...], list[str]] = {
        ("fiji-session",): [], ("fiji-session", "desktop"): [], ("desktop",): [],
        (): [], ("unmarked",): []}
    for p in instruments():
        rel = p.relative_to(REPO).as_posix()
        held = locks_for(p)
        text = p.read_text(encoding="utf-8", errors="replace")
        if not held and not JJS_MARK.search(text) and p.suffix == ".js":
            out[("unmarked",)].append(rel)
        else:
            out[held].append(rel)
    for v in out.values():
        v.sort()
    return out


#: Where ImageJ2's single-instance machinery leaves its RMI stub. One file per user per port,
#: created even when `--allow-multiple` is passed.
STUBS = pathlib.Path(os.environ.get("TEMP", "C:/Windows/Temp"))


def stubs() -> list[pathlib.Path]:
    return sorted(STUBS.glob("ImageJ-*.stub"))


def stale_stubs() -> list[str]:
    """The **third** serialisation, and the one nothing in this repo knew about.

    `net.imagej.legacy.SingleInstance` writes `%TEMP%/ImageJ-<user>-<n>.stub` holding a serialised
    RMI proxy, and **every** launch hands its arguments to whatever that proxy points at before
    deciding whether to run them here: `SingleInstanceArgument.supports()` (`:99`, `:208`) *sends*
    them, and only a failed send lets the next handler have them. #149 read `--allow-multiple` as
    the switch that turns this off. It is not -- #160's parse arm shows the flag never reaching the
    JVM in any form, and both of its launches printed

        [ERROR] Could not connect to existing ImageJ instance...

    and ran the script anyway. So a stub whose owner is **dead** costs a stack trace and nothing
    else, and the hazard is a stub whose owner is **alive**: that launch's arguments leave for the
    other Fiji and this one sits there with a window nobody asked for. The stub is created on every
    run, and every instrument here exits through `Runtime.halt(0)`, which skips the shutdown that
    would remove it -- so the landmine is laid for a launch taken while another Fiji is up, which
    is what the pid lock above refuses to let happen.

    Reported, never deleted. A stub cannot say whether its owner is alive -- it holds a host and
    a port, not a pid -- and deleting one a live Fiji owns is the same mistake as deleting a lock
    a live watcher holds, which the class above exists because somebody made.
    """
    if any(True for _ in stubs()):
        running = "an ImageJ is running" if _imagej_running() else "no ImageJ is running"
        return [f"{p} exists ({running})" for p in stubs()]
    return []


def other_fiji() -> list[str]:
    """A note when a Fiji is already up, and deliberately **not** a refusal.

    [#162](https://github.com/aseeber/PyFiji/issues/162) asked whether `--launch` should refuse here,
    on the reading that `SingleInstanceArgument.supports()` sends a launch's arguments to whatever
    `%TEMP%\\ImageJ-<user>-<n>.stub` points at and so an operator's own Fiji could take them. Measured
    (`launch-forms.tsv`'s `held` arm, both with a stale stub present and with every stub shelved):
    **it does not.** An interactive Fiji -- one started with no `--run` -- never registers a stub at
    all, so there is nothing for the handoff to reach; the launch ran in our own JVM, from our own
    directory, with our own preferences, both times. The stub is written by a `--run` launch, and a
    `--run` launch is exactly what the pid lock above already serialises.

    So refusing would block a legitimate launch for a hazard this configuration does not have, and it
    would do so on a `tasklist` reading rather than on a pid this repo wrote -- a false positive with
    no recourse. A note names the mechanism and what was measured, and leaves the operator able to
    read an odd outcome. This is the same treatment `stale_stubs()` gets, for the same reason.
    """
    if not _imagej_running():
        return []
    return ["another Fiji is already running. Measured (#162): an interactive Fiji registers no "
            "single-instance stub, so this launch keeps its own arguments, run directory and "
            "preferences — see docs/wayfinder/argument-theft.md. Two Fiji windows will be on screen, "
            "so treat anything that captures the screen as desktop work."]


def _imagej_running() -> bool:
    """Whether any Fiji process is alive -- the only honest read on stub staleness."""
    try:
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq ImageJ-win64.exe"],
                             capture_output=True, text=True, timeout=30).stdout
    except (OSError, subprocess.SubprocessError):
        return True          # cannot tell, so assume the dangerous answer
    return "ImageJ-win64.exe" in out


def raw_launch_lines() -> list[str]:
    """Every place in the repo that spells a bare Fiji launch instead of going through `--launch`.

    This is the ratchet that keeps the lock un-bypassable. A `*.js` header is allowed to *name*
    the launcher inside the `--launch` line it belongs to; what is not allowed is a runnable
    `ImageJ-win64.exe --` command line a reader can copy, because copying it is how a second
    concurrent run happens.
    """
    findings = []
    for p in sorted(TOOLS.glob("*")) + sorted((REPO / "docs" / "agents").glob("*.md")):
        if p.is_dir() or p.suffix not in (".js", ".py", ".md"):
            continue
        for n, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if is_raw_launch_line(line):
                findings.append(f"{p.relative_to(REPO).as_posix()}:{n}: {line.strip()}")
    return findings


def is_raw_launch_line(line: str) -> bool:
    """Whether one line is a copyable-and-wrong Fiji launch.

    Split out from the walk so a test can feed it a **known-bad** line and watch it say yes. The
    walk alone can only be asserted empty, and "empty" is what a broken predicate also returns --
    #147's caution about an assertion that would pass with the mechanism deleted, arriving here as
    a surviving mutant.
    """
    if "ImageJ-win64" not in line:
        return False
    # What makes a line matter here is that it is *runnable*, not that it is wrong. #149 read the
    # `--` as the defect; #160 measured that the separator changes nothing (`launch_forms.py
    # --parse`: five spellings, one java command line) and the ratchet survives with the better
    # reason -- a raw launch bypasses the pid lock and the per-run output directory, whichever way
    # its arguments are spelled. A line that merely names the executable in prose is not a command.
    if " -- " not in line and "--allow-multiple" not in line:
        return False
    # Two markers, meaning two different things, because one blanket escape hatch would let the
    # wrong form back in under the right label:
    #   ALLOWED-LAUNCH-LINE  the launcher's own argv — there is exactly one
    #   QUOTED-LAUNCH-LINE   prose quoting the broken form in order to explain it
    return not any(m in line for m in ("fiji_locks.py --launch", "ALLOWED-LAUNCH-LINE",
                                       "QUOTED-LAUNCH-LINE"))


# ---------------------------------------------------------------------------------------
# The launcher
# ---------------------------------------------------------------------------------------

def launch(script: pathlib.Path, cwd: pathlib.Path | None = None,
           timeout_s: float = 1800.0, extra_env: dict[str, str] | None = None,
           out_dir: pathlib.Path | None = None) -> int:
    """Take the `fiji-session` lock, launch Fiji on `script`, release.

    The lock is held for the whole launch, so a second `--launch` refuses loudly with the first
    one's pid instead of appending to its table. `PYFIJI_RUN_DIR` names this run's own output
    directory; a script that reads it cannot collide with another run even if the lock is
    somehow lost.

    **THE ENVIRONMENT WAS BUILT AND NEVER PASSED, AND #185 FOUND IT BY NEEDING A SECOND
    VARIABLE.** `subprocess.run` had no `env=`, so `PYFIJI_RUN_DIR` reached nothing: every
    instrument launched this way took its own fallback path, and `command_effects.js`'s
    fallback is the shared `build/cef` that #61 introduced the run directory to retire. The
    lock is what has been preventing the collision all along; the second of the two defences
    that file's configuration block names -- *"the per-run directory makes a second run that
    somehow started harmless"* -- was never armed. `prefs_isolation.py:145` and
    `launch_forms.py:160` build their own launches and both pass `env=`, which is why the
    defect was invisible: the one launcher that dropped it is the one nothing cross-checked.

    Fixing it took the resume with it, which is why `out_dir` exists. A sweep too long for one
    launch resumes by reading its own table back, and a directory keyed on the launching pid
    gives the second launch a different one -- so the 424-row reference could only ever be
    finished across launches *because* the run directory was not reaching it. Sharing a
    directory across launches is now something a caller asks for by name.
    """
    with Lock("fiji-session") as lock:
        out = run_dir("fiji-session") if out_dir is None else out_dir
        out.mkdir(parents=True, exist_ok=True)
        env = dict(os.environ)
        env[RUN_DIR_ENV] = str(out).replace("\\", "/")
        env.update(extra_env or {})
        # `--allow-multiple --run <script>`, the launcher's options with nothing between them.
        # #149 arrived at this form after four launches and reported that the separator was the
        # defect; #160 measured the launcher directly (`launch_forms.py --parse`, its own
        # `--dry-run`) and **five spellings produce one java command line**, so this form is not
        # more correct than the one it replaced -- it is just the one with nothing decorative in
        # it. The flag is decorative too: it never reaches the JVM in any form, so what keeps a
        # second Fiji off this output path is the lock above and not the launcher.
        # See docs/wayfinder/launch-provenance.md for what the four launches were really spent on.
        argv = [str(LAUNCHER), "--allow-multiple",                  # ALLOWED-LAUNCH-LINE
                "--run", str(script).replace("\\", "/")]
        print(f"holding {lock.path} (pid {os.getpid()}), {RUN_DIR_ENV}={env[RUN_DIR_ENV]}",
              flush=True)
        for line in stale_stubs():
            print(f"note: single-instance stub present — {line}", flush=True)
        for line in other_fiji():
            print(f"note: {line}", flush=True)
        started = time.monotonic()
        done = subprocess.run(argv, cwd=str(cwd or REPO), env=env, timeout=timeout_s,
                              capture_output=True, text=True)
        print(f"exit {done.returncode} after {time.monotonic() - started:.1f}s")
        # The cheapest check that the handover happened at all. An empty run directory means
        # the launch either wrote nothing or wrote somewhere else -- which is the shape the
        # missing `env=` had for as long as it lasted, and it was invisible because the
        # instruments' fallback paths all work. A note rather than a failure: some scripts
        # legitimately write elsewhere (`recorded_defaults.PLAN_DIR` says why it must).
        if not any(out.iterdir()):
            # `--` and not an em dash: this console renders one as U+FFFD, and a message whose
            # whole job is to alert someone to a broken handover has to be legible.
            print(f"note: {out} is empty -- this launch wrote nothing to the directory it was "
                  f"given. If the script names {RUN_DIR_ENV}, the handover failed.")
        if done.stdout.strip():
            print(done.stdout.strip()[-2000:])
        if done.stderr.strip():
            print("stderr:", done.stderr.strip()[-2000:])
        return done.returncode


# ---------------------------------------------------------------------------------------
# The check seam
# ---------------------------------------------------------------------------------------

def findings(rows: dict[tuple[str, ...], list[str]] | None = None,
             raw: list[str] | None = None,
             unmeasured: list[str] | None = None,
             undeclared: list[str] | None = None,
             doc: str | None = None) -> list[str]:
    """Every complaint `--check` can make, tagged, so a test can assert *which* one fired.

    Split out of `main()` by [#214](https://github.com/aseeber/PyFiji/issues/214) as the worked
    example of the seam it ruled owed. Before the split this tool's three complaints were three
    `print`s and an `int` counter inside `main()`, so `check_clauses` read **zero** clauses here
    and any one of the three could have been deleted with all 29 tests green -- which matters
    more for this tool than for most, because `--check`'s `UNMARKED` clause is what makes the
    lock census complete, and the census is what the AFK loop's desktop refusal reads.

    **All three inputs are injectable, and that is not optional.** Every one of the three is
    silent over the real tree -- 68 instruments, 0 findings -- so a clause here fires only from a
    planted population, and a seam whose populations are wired in cannot be planted at all. The
    default path is exercised too, by monkeypatching the three readers rather than passing them:
    #218 found that emptying a population on purpose makes the *call that fetches it* untestable
    at the same moment, so `findings()` ignoring its own readers would have been invisible.
    """
    rows = census() if rows is None else rows
    bad: list[str] = []
    for rel in rows.get(("unmarked",), []):
        bad.append(f"UNMARKED: {rel} records no command line, so nothing can tell which lock "
                   f"it needs")
    for finding in (raw_launch_lines() if raw is None else raw):
        bad.append(f"RAW LAUNCH: {finding}")
    for rel in (unmeasured_sessions() if unmeasured is None else unmeasured):
        bad.append(f"UNMEASURED: {rel} books a session and nobody has run it without one — "
                   f"session_witness.py --sweep")
    for rel in (undeclared_desktop() if undeclared is None else undeclared):
        bad.append(f"UNDECLARED DESKTOP: {rel} takes Lock(\"desktop\") in its own source and is "
                   f"in no DESKTOP entry, so the census files it as running beside anything")
    said, live = doc_census(doc), live_census_counts(rows)
    for lock in sorted(live):
        if said.get(lock) != live[lock]:
            bad.append(f"DOC CENSUS: {LOCKS_DOC.name} §3 says {said.get(lock)} for {lock!r} and "
                       f"the census counts {live[lock]}")
    return bad


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--census", action="store_true", help="who holds which lock")
    ap.add_argument("--check", action="store_true",
                    help="every instrument is marked, and no raw launch line survives")
    ap.add_argument("--launch", metavar="SCRIPT", help="run SCRIPT inside Fiji, under the lock")
    ap.add_argument("--cwd", metavar="DIR", help="the launch's working directory")
    # The environment is the only channel into a launch that survives: the launcher swallows a
    # `-D` whose value is absolute (`prefs_reference.js` found that), and #185 needs to tell one
    # launch which specimen it drives. `PYFIJI_RUN_DIR` already goes this way.
    ap.add_argument("--env", metavar="NAME=VALUE", action="append", default=[],
                    help="pass an environment variable to the launch; repeatable")
    ap.add_argument("--timeout", metavar="SECONDS", type=float, default=1800.0,
                    help="how long to wait for the launch (default 1800); a sweep that "
                         "outlives it resumes in the next launch")
    ap.add_argument("--run-dir", metavar="DIR",
                    help="use DIR as PYFIJI_RUN_DIR instead of build/runs/fiji-session-<pid>; "
                         "the way a sweep that needs more than one launch resumes")
    args = ap.parse_args(argv)

    if args.launch:
        extra = {}
        for item in args.env:
            if "=" not in item:
                ap.error(f"--env wants NAME=VALUE, got {item!r}")
            name, value = item.split("=", 1)
            if not name:
                ap.error(f"--env wants a name before the `=`, got {item!r}")
            extra[name] = value
        return launch(pathlib.Path(args.launch),
                      cwd=pathlib.Path(args.cwd) if args.cwd else None,
                      timeout_s=args.timeout, extra_env=extra,
                      out_dir=pathlib.Path(args.run_dir) if args.run_dir else None)

    rows = census()
    if args.census or args.check:
        for held in (("fiji-session",), ("fiji-session", "desktop"), ("desktop",),
                     (), ("unmarked",)):
            name = " + ".join(held) if held else "neither — runs beside anything"
            print(f"{name} ({len(rows[held])})")
            measured = measured_need()
            for rel in rows[held]:
                why = DESKTOP.get(rel, "")
                outcome = measured.get(rel, "") if "fiji-session" in held else ""
                mark = f"  [{outcome}]" if outcome else ""
                print(f"  {rel}{mark}{'  — ' + why if why else ''}")
        skippable = declared_but_not_needed()
        if skippable:
            print(f"\nbooks a session and did not need one ({len(skippable)}) — "
                  f"a queue may skip these; the header stays, see fiji_locks.declared_but_not_needed")
            for rel in skippable:
                print(f"  {rel}")
    if not args.check:
        return 0

    # The complaints themselves live in `findings()` and not here, so something can enumerate
    # them; `main` prints what the seam returns and counts it (#214).
    bad = findings(rows=rows)
    for line in bad:
        print(line)
    # A stub is reported and is **not** a finding: it is the ordinary residue of a `halt(0)` and
    # it is harmless to every launch this tool makes. It becomes a finding only for somebody who
    # launches Fiji by hand without `--allow-multiple`, which is what `RAW LAUNCH` already counts.
    for line in stale_stubs():
        print(f"stub: {line}")
    # Reported the same way a stub is, and not a finding for the same reason a stub is not one:
    # #162 measured that a running Fiji does not take a launch's arguments.
    for line in other_fiji():
        print(f"fiji: {line}")
    print(f"{sum(len(v) for v in rows.values())} instruments, {len(bad)} findings")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
