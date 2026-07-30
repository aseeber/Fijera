"""Ask Windows what `File ▸ Open...`'s dialog really is, while it is on screen.

    python tools/native_filedialog.py --watch     # beside a running open_dialog_reference.js
    python tools/native_filedialog.py --check     # offline, against the committed table

`docs/agents/measuring.md` technique 4 — *ask Windows, not Java*. It exists here for the
same reason it exists for the menu bar: if `OpenDialog` takes its AWT arm
(`OpenDialog.java:159-188`), the thing on screen is a **Win32 shell common dialog** and
Java owns nothing but a handle. `FileDialog.getSize()` and `getTitle()` are the end of
what Java can say — there is no component tree, no layout, and neither kind of Java
reference pixel reaches it, exactly as `fiji-vs-imagej1.md` §3 records for the native
menu bar.

WHAT MAKES THIS EVIDENCE AND NOT A SECOND OPINION
-------------------------------------------------
The two arms are different *window classes*, and the class comes from a different
authority than the one that chose it:

  * a native shell common dialog is class **`#32770`** (the system dialog class) with a
    **`SHELLDLL_DefView`** descendant — the shell's own file view;
  * a Swing `JFileChooser` is shown in a `JDialog`, whose peer is class
    **`SunAwtDialog`**, and every widget inside it is Java2D with no child HWND at all.

So Java says which class it *constructed* and Windows says which window *exists*. Two
witnesses, and the shape of the disagreement would be informative if they ever
disagreed. `open_dialog_reference.js` writes the marker; this reads it.

WHY NO PIXELS ARE CAPTURED, WHICH IS THE HONEST ANSWER TO #61's SIXTH CRITERION
------------------------------------------------------------------------------
`tools/menuband.py` proves any GDI-drawn window can be captured — `GetWindowDC` plus
`BitBlt` — so a screenshot of this dialog is technically available. It is deliberately
**not** taken. A shell file dialog draws this machine's own folder listing and its
address bar spells the default directory, so the capture would be a redaction leak
arriving in the shape of a reference asset, and `tools/redaction_sweep.py` cannot read a
PNG. What is recorded instead is the window's **class, geometry and child classes**,
which is what the arm question needs and carries nothing private.

So the answer to *"evidence it at the rung measuring.md allows"* is: **for a native
dialog there is no reference pixel of any of the three kinds.** Not widget — no ij1
component paints it. Not renderer — Java2D is not involved. Not platform — the platform
kind exists, and here it would carry a teammate's folder contents, so the rung is
reachable and declined. Class and geometry are the reference; appearance has none.

EVERY STRING IS PUT THROUGH THE REDACTION SWEEP'S OWN PATTERNS
--------------------------------------------------------------
A window title is whatever the shell decided to put there, so it is untrusted text on
the way into a committed file. Rather than guessing which titles are safe, each one goes
through `redaction_sweep.FORBIDDEN` — the same patterns the check tool enforces — and a
hit becomes `<redacted:term>`. The sweep stays the authority; this is not a second
policy.
"""
from __future__ import annotations

import argparse
import ctypes as C
import ctypes.wintypes as W
import os
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from redaction_sweep import FORBIDDEN                                  # noqa: E402

REPO = pathlib.Path(__file__).resolve().parent.parent
MARKERS = REPO / "build" / "open-dialog"
TSV = REPO / "docs" / "wayfinder" / "open-dialog-win32.tsv"

HEADER = ("case", "hwnd_order", "win32_class", "title", "visible", "rect", "size",
          "child_classes", "child_count", "enumerated_total", "java_class", "verdict")

#: The two verdicts this table can reach, and what each one is diagnosed from. A
#: `#32770` with a `SHELLDLL_DefView` under it is the shell's own dialog; `SunAwtDialog`
#: is AWT's peer for any `java.awt.Dialog`, which is what a `JFileChooser` is shown in.
SHELL_CLASS = "#32770"
SHELL_VIEW = "SHELLDLL_DefView"
AWT_DIALOG_CLASS = "SunAwtDialog"

u32 = C.WinDLL("user32", use_last_error=True)

WNDENUMPROC = C.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
u32.EnumWindows.argtypes = [WNDENUMPROC, W.LPARAM]
u32.EnumChildWindows.argtypes = [W.HWND, WNDENUMPROC, W.LPARAM]
u32.GetClassNameW.argtypes = [W.HWND, W.LPWSTR, C.c_int]
u32.GetWindowTextW.argtypes = [W.HWND, W.LPWSTR, C.c_int]
u32.GetWindowRect.argtypes = [W.HWND, C.POINTER(W.RECT)]
u32.IsWindowVisible.argtypes = [W.HWND]
u32.GetWindowThreadProcessId.argtypes = [W.HWND, C.POINTER(W.DWORD)]


def redact(text: str) -> str:
    """`text`, or `<redacted:term>` if the sweep's own patterns fire on it.

    The patterns rather than a whitelist, so this cannot drift away from the check the
    suite runs. A title that trips one is replaced entirely and not merely masked: the
    part that matched is not the only part that identifies a machine.
    """
    for term, pattern, _why in FORBIDDEN:
        if pattern.search(text):
            return f"<redacted:{term}>"
    return text.replace("\t", " ").replace("\n", " ")


def _class_name(hwnd) -> str:
    buf = C.create_unicode_buffer(256)
    u32.GetClassNameW(hwnd, buf, 256)
    return buf.value


def _title(hwnd) -> str:
    buf = C.create_unicode_buffer(512)
    u32.GetWindowTextW(hwnd, buf, 512)
    return buf.value


def _rect(hwnd) -> W.RECT:
    r = W.RECT()
    u32.GetWindowRect(hwnd, C.byref(r))
    return r


def _pid(hwnd) -> int:
    pid = W.DWORD()
    u32.GetWindowThreadProcessId(hwnd, C.byref(pid))
    return pid.value


def top_level_windows(pid: int) -> list[int]:
    """Every top-level window belonging to `pid`, in Z order — `EnumWindows`' own order.

    Z order matters and is not incidental: a modal dialog is in front of its owner, so
    the first row is the thing the user is looking at. Recording the order as a column
    means a later reader does not have to trust that this function returned them sorted.
    """
    found: list[int] = []

    @WNDENUMPROC
    def cb(hwnd, _lparam):
        if _pid(hwnd) == pid:
            found.append(hwnd)
        return True

    u32.EnumWindows(cb, 0)
    return found


def child_classes(hwnd, limit: int = 40) -> list[str]:
    """The distinct class names anywhere under `hwnd`, capped.

    Class names only. A child's *text* is where a shell dialog puts the folder it is
    showing, and this table is committed — see the module docstring. The cap is declared
    in the output rather than silently truncating, because a filter in a walk becomes a
    silence in the output and a later reader takes it for a measurement.
    """
    names: list[str] = []

    @WNDENUMPROC
    def cb(child, _lparam):
        n = _class_name(child)
        if n and n not in names:
            names.append(n)
        return len(names) < limit

    u32.EnumChildWindows(hwnd, cb, 0)
    return names


def verdict(win32_class: str, kids: list[str]) -> str:
    """Which arm of `OpenDialog.java:48-51` this window is, named from Windows alone."""
    if win32_class == SHELL_CLASS and SHELL_VIEW in kids:
        return "native shell common dialog — OpenDialog.open, :159-188"
    if win32_class == SHELL_CLASS:
        return f"{SHELL_CLASS} with no {SHELL_VIEW} — a dialog, but not the file view"
    if win32_class == AWT_DIALOG_CLASS:
        return "AWT/Swing dialog peer — OpenDialog.jOpen (:94-102) or Opener.openMultiple"
    return "neither — see win32_class"


def _is_dialog_class(cls: str) -> bool:
    return cls in (SHELL_CLASS, AWT_DIALOG_CLASS)


def wait_for_visible_dialog(pid: int, timeout_s: float = 8.0) -> None:
    """Block until a dialog-class window of `pid` reports `IsWindowVisible`, or give up.

    The first run of this probe recorded the shell dialog as **not visible**, because it
    got there 250 ms after the marker and a native common dialog is created before it is
    shown. A `visible` column that reads False for a window a person is looking at is
    worse than no column: it invites a reader to distrust the row that carries the
    finding. So the probe settles first and the column then means what it says. Giving up
    is not silent — the row still records whatever the flag was.
    """
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        for hwnd in top_level_windows(pid):
            if _is_dialog_class(_class_name(hwnd)) and u32.IsWindowVisible(hwnd):
                return
        time.sleep(0.1)


def rows_for(case: str, pid: int, java_class: str) -> list[tuple]:
    """The **visible** top-level windows of `pid`, plus every dialog-class one.

    The ImageJ frame is kept deliberately rather than filtered out: it is the control. A
    row saying the main window is `SunAwtFrame` at 625×116 is what makes the dialog row's
    class mean something, and a probe that recorded only the interesting window could not
    tell an empty enumeration from a failed one.

    What *is* filtered is the fifteen invisible toolkit windows a Java process carries
    around — `tooltips_class32`, `ComboLBox`, `IME`, `D3DFocusWindow` — which said nothing
    and outnumbered the finding five to one. A filter in a walk becomes a silence in the
    output, so `enumerated_total` is a column: the reader can see how many were dropped
    without having to trust the sentence above.
    """
    hwnds = top_level_windows(pid)
    out = []
    for i, hwnd in enumerate(hwnds):
        cls = _class_name(hwnd)
        visible = bool(u32.IsWindowVisible(hwnd))
        if not visible and not _is_dialog_class(cls):
            continue
        r = _rect(hwnd)
        kids = child_classes(hwnd)
        out.append((
            case, i, cls, redact(_title(hwnd)), visible,
            f"{r.left},{r.top},{r.right},{r.bottom}",
            f"{r.right - r.left}x{r.bottom - r.top}",
            ";".join(kids) if kids else "none",
            len(kids), len(hwnds),
            java_class,
            verdict(cls, kids),
        ))
    return out


def _alive(pid: int) -> bool:
    """Whether `pid` is a running process — `OpenProcess` with query-limited access.

    `os.kill(pid, 0)` is the portable idiom and it is wrong here: on Windows Python maps
    signal 0 to `TerminateProcess`, so the "harmless liveness probe" kills the holder.
    """
    k32 = C.WinDLL("kernel32", use_last_error=True)
    handle = k32.OpenProcess(0x1000, False, pid)     # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return False
    code = W.DWORD()
    ok = k32.GetExitCodeProcess(handle, C.byref(code))
    k32.CloseHandle(handle)
    return bool(ok) and code.value == 259            # STILL_ACTIVE


def watch(deadline_s: float = 240.0, poll_s: float = 0.25) -> int:
    """Answer every `dialog-open.txt` the reference script writes, until `deadline_s`.

    Two markers arrive in sequence — one per value of `Prefs.useJFileChooser` — and the
    script blocks on `win32-done.txt` for each, so this loop is the other half of a
    handshake and not a race. If it exits early the reference script times out after
    40 s and carries on, which is why the timeout is recorded there as a column.
    """
    MARKERS.mkdir(parents=True, exist_ok=True)
    open_marker = MARKERS / "dialog-open.txt"
    done_marker = MARKERS / "win32-done.txt"

    # ONE WATCHER, ENFORCED — because two produced a table nobody could read.
    # Starting this twice (which happened, from a shell one-liner that ran and then
    # looked like it had failed) gives two processes that each truncate the TSV at start
    # and then both append: the committed file ended up with the new header above the
    # *previous* run's rows, which is worse than an empty file because it looks complete.
    # `O_CREAT|O_EXCL` is the cheap lock, and a stale one is a message rather than a wait.
    # The lock carries the holder's pid and this checks whether that process is alive,
    # because the first version only said "delete it if that is stale" — and the operator
    # who then deleted a lock a *live* watcher held got two watchers again, and a table
    # with every case in it twice. A duplicated row is the worst kind of wrong: both
    # copies agree, so nothing looks broken. A refusal that can be waved away is not a
    # lock; a refusal that knows whether the holder exists is.
    lock = MARKERS / "win32-watch.lock"
    while True:
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except FileExistsError:
            holder = lock.read_text(encoding="utf-8").strip() if lock.exists() else ""
            if holder.isdigit() and _alive(int(holder)):
                print(f"watcher {holder} is running and holds {lock} — refusing to start "
                      f"a second one, because two produce a table with every case twice")
                return 2
            print(f"taking over a stale lock (holder {holder!r} is not running)")
            lock.unlink(missing_ok=True)
    os.write(fd, str(os.getpid()).encode())
    os.close(fd)
    try:
        return _watch_locked(open_marker, done_marker, deadline_s, poll_s)
    finally:
        lock.unlink(missing_ok=True)


def _watch_locked(open_marker, done_marker, deadline_s: float, poll_s: float) -> int:
    for stale in (open_marker, done_marker):
        stale.unlink(missing_ok=True)

    TSV.write_text("\t".join(HEADER) + "\n", encoding="utf-8")
    print(f"watching {open_marker} for {deadline_s:.0f}s")
    started = time.monotonic()
    answered = 0
    while time.monotonic() - started < deadline_s:
        if not open_marker.exists():
            time.sleep(poll_s)
            continue
        # The writer flushes and closes before we see the file, but a partial read is
        # still possible on Windows; a missing key is a reason to retry, not to give up.
        try:
            info = dict(
                line.split("\t", 1)
                for line in open_marker.read_text(encoding="utf-8").splitlines() if line)
            pid = int(info["pid"])
        except (OSError, KeyError, ValueError):
            time.sleep(poll_s)
            continue
        case = info.get("case", "?")
        wait_for_visible_dialog(pid)
        rows = rows_for(case, pid, info.get("java_class", "?"))
        with TSV.open("a", encoding="utf-8") as fh:
            for row in rows:
                fh.write("\t".join(str(c) for c in row) + "\n")
        answered += 1
        print(f"  case {case}: {len(rows)} top-level window(s) of pid {pid}")
        for row in rows:
            print(f"    {row[2]:<20} {row[6]:>12}  {row[11]}")
        done_marker.write_text(f"case\t{case}\n", encoding="utf-8")
        # Wait for the script to consume the handshake before looking for the next case,
        # or this loop answers the same marker twice.
        while open_marker.exists() and time.monotonic() - started < deadline_s:
            time.sleep(poll_s)
    print(f"answered {answered} case(s)")
    return 0 if answered else 1


ENV_TSV = REPO / "docs" / "wayfinder" / "open-dialog-env.tsv"
ARM_TSV = REPO / "docs" / "wayfinder" / "open-dialog-arm.tsv"


def _table(path):
    if not path.exists():
        return None
    lines = path.read_text(encoding="utf-8").splitlines()
    header, *body = [ln.split("\t") for ln in lines if ln]
    return header, [dict(zip(header, row)) for row in body]


def check() -> int:
    """All three panes, re-read offline, **and coupled to the code they justify**.

    Three tables were written by one launch and they answer one question, so one `--check`
    reads all three: a `--check` that validated only the pane its own tool produced would
    let the other two rot, which is what happened to `awt-peer-metrics.tsv` (#60 found it
    was the wrong file for the claim pointing at it).

    The last section is the part worth having. A reference nobody diffs against is not
    evidence, so this asserts the measurement against **`ij1/prefs.py`'s own bits** — the
    stored word, which arm the code will take, and that the two similarly-named flags are
    in different packed words. If someone flips `JFILE_CHOOSER_BIT.loaded` or moves
    `USE_FILE_CHOOSER_BIT` out of `OPTIONS2_BITS`, this fails here rather than in a
    surprise months later.
    """
    bad = 0

    # --- the win32 pane
    parsed = _table(TSV)
    if parsed is None:
        print(f"missing {TSV}")
        return 1
    header, rows = parsed
    if tuple(header) != HEADER:
        print(f"header moved: {header}")
        return 1
    cases: dict[str, list[dict]] = {}
    for row in rows:
        cases.setdefault(row["case"], []).append(row)
    if not cases:
        print("no win32 rows")
        return 1
    for case, group in sorted(cases.items()):
        dialogs = [r for r in group if r["win32_class"] in (SHELL_CLASS, AWT_DIALOG_CLASS)]
        print(f"win32 {case}: {len(group)} window(s), {len(dialogs)} dialog(s)")
        if len(dialogs) != 1:
            print(f"  ! expected exactly one dialog window, got {len(dialogs)}")
            bad += 1
        for r in dialogs:
            print(f"  {r['win32_class']} {r['size']} -> {r['verdict']}")
        # The control: the ImageJ frame is in every case, so an empty enumeration and a
        # failed one are distinguishable.
        if not any(r["size"] == "625x116" for r in group):
            print("  ! the 625x116 ImageJ frame is missing — no control for this case")
            bad += 1
        for r in group:
            for term, pattern, _why in FORBIDDEN:
                if pattern.search("\t".join(r.values())):
                    print(f"  ! {term} in a committed row")
                    bad += 1

    # --- the env pane
    parsed = _table(ENV_TSV)
    if parsed is None:
        print(f"missing {ENV_TSV}")
        return 1
    env = {row["key"]: row["value"] for row in parsed[1]}
    for key, want in [
            ("Prefs.useJFileChooser@t0", "false"),
            ("Prefs.useJFileChooser@t_after_3s_wait", "false"),
            ("Prefs.useJFileChooser@t_after_command", "false"),
            ("Prefs.useFileChooser@t0", "true"),
            ("JFILE_CHOOSER (1<<5) in the stored options", "false"),
            ("override would fire (all conjuncts)", "true"),
            ('Menus.getCommands().get("Open...")', 'ij.plugin.Commands("open")')]:
        got = env.get(key)
        if got != want:
            print(f"  ! env[{key!r}] is {got!r}, expected {want!r}")
            bad += 1
    print(f"env: the flag reads {env.get('Prefs.useJFileChooser@t0')} at all three "
          f"moments, with the override's conjuncts "
          f"{env.get('override would fire (all conjuncts)')}")

    # --- the arm pane
    parsed = _table(ARM_TSV)
    if parsed is None:
        print(f"missing {ARM_TSV}")
        return 1
    arms = {row["case"]: row for row in parsed[1]}
    for case, want_class in [("ambient", "java.awt.FileDialog"),
                             ("forced-true", "javax.swing.JDialog")]:
        row = arms.get(case)
        if row is None:
            print(f"  ! the arm table has no {case!r} case")
            bad += 1
            continue
        if row["window_class"] != want_class:
            print(f"  ! arm[{case}] is {row['window_class']}, expected {want_class}")
            bad += 1
        print(f"arm {case}: useJFileChooser={row['useJFileChooser']} -> "
              f"{row['window_class']} (multi_select={row['multi_select']})")
    if arms.get("forced-true", {}).get("multi_select") != "true":
        print("  ! the forced arm's chooser is not multi-select, so it is jOpen's rather "
              "than Opener.openMultiple's — the refusals name the wrong method")
        bad += 1

    # --- and the coupling to PyFiji's own bits
    sys.path.insert(0, str(REPO / "src"))
    from pyfiji.ij1 import prefs                                       # noqa: PLC0415

    stored = int(env["IJ_Prefs.txt prefs.options"])
    if stored & prefs.JFILE_CHOOSER_BIT.mask:
        print("  ! the stored word has JFILE_CHOOSER set, which the env pane denies")
        bad += 1
    if prefs.bit(prefs.JFILE_CHOOSER_BIT):
        print("  ! prefs.bit(JFILE_CHOOSER_BIT) is True, so the code would take the "
              "Swing arm the measurement says Fiji does not take")
        bad += 1
    if prefs.USE_FILE_CHOOSER_BIT not in prefs.OPTIONS2_BITS:
        print("  ! USE_FILE_CHOOSER is not in OPTIONS2_BITS, so `bit()` would mask it "
              "against `options` and return ANTIALIASING's value instead")
        bad += 1
    if prefs.JFILE_CHOOSER_BIT not in prefs.OPTIONS_BITS:
        print("  ! JFILE_CHOOSER is not in OPTIONS_BITS")
        bad += 1
    print(f"pyfiji: prefs.bit(JFILE_CHOOSER)={prefs.bit(prefs.JFILE_CHOOSER_BIT)}, "
          f"so File > Open... takes OpenDialog.open (:159-188), the measured arm")
    return 1 if bad else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--watch", action="store_true",
                    help="poll for the reference script's marker and probe Windows")
    ap.add_argument("--check", action="store_true",
                    help="re-read the committed table offline")
    ap.add_argument("--deadline", type=float, default=240.0)
    args = ap.parse_args(argv)
    if args.watch:
        return watch(args.deadline)
    return check()


if __name__ == "__main__":
    raise SystemExit(main())
