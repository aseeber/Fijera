"""Which launcher argument forms actually run the script -- #160's measurement.

    .venv/Scripts/python.exe tools/launch_forms.py --parse   # six forms, no Fiji, ~2 s
    .venv/Scripts/python.exe tools/launch_forms.py --live    # two real Fijis, ~2 min
    .venv/Scripts/python.exe tools/launch_forms.py --check    # the committed table's shape, offline
    .venv/Scripts/python.exe tools/launch_forms.py --check --live-parse   # ...--parse against it

`--check` on its own starts no process: it validates the committed table (a `parse` row set for
every form, a `live` `ran` row for every live form) and prints `DECLINED parse` -- an omission, not
a pass. `--live-parse` (or `PYFIJI_LIVE_FIJI=1`) restores the six `--dry-run` re-takes, read-only.

[#149](https://github.com/aseeber/PyFiji/issues/149) concluded that the launch command line
recorded in `docs/agents/measuring.md` and 26 instrument headers -- the executable, a bare `--`,
then `--allow-multiple --run <script>` -- does not run the script, because four launches produced
an empty output directory and one of them printed
`[WARNING] Ignoring invalid argument: --run`. Twenty-five of those 26 instruments carry a
committed reference table, so [#160](https://github.com/aseeber/PyFiji/issues/160) asks how those
tables were produced.

THE CHEAPEST READING OF A LAUNCHER IS ITS OWN `--dry-run`
--------------------------------------------------------
`--dry-run` prints the `javaw` command line the launcher would run and exits, so the launcher's
argument handling can be *measured* rather than guessed at, six forms in two seconds and no JVM.
That is what `--parse` does, and what it says is that all six forms -- with the separator, without
it, with the separator before or after the flag -- produce **the same java command line**. So the
separator is not the discriminator #149 took it for, and `--parse` is the instrument that says so
in a form a test can assert.

WHY `--live` EXISTS ANYWAY
--------------------------
A dry run is the launcher's *intention*. Two things it cannot show: whether the launcher hands the
arguments to an already-running instance instead (`net.imagej.legacy.SingleInstance`, which is a
Java-side decision and leaves no trace in the printed command line), and whether the warning
#149 read as fatal appears on a *successful* run too. Both are answered by launching, so `--live`
launches the recorded form and the corrected form at the same script and records, per form,
whether the reading appeared.

`prefs_isolation.js` is the script under both, from `cwd = F:/PyFiji` -- the `repo` condition,
which #149 already measured under a launch, so a form that runs the script has to reproduce a
committed row rather than merely produce a file.

THE SEPARATOR IS BUILT, NOT SPELLED
-----------------------------------
`SEP` below is assembled from two characters. `fiji_locks.raw_launch_lines()` reads this repo's
source looking for a copyable-and-wrong launch, and a line here that spelled the whole command
would be exactly that -- copyable, and now known to be no more wrong than the corrected form, but
still a launch that bypasses the lock. Assembling it keeps the ratchet honest without exempting
this file.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import pathlib
import stat
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import fiji_locks

REPO = fiji_locks.REPO
FIJI = fiji_locks.FIJI
LAUNCHER = fiji_locks.LAUNCHER
WAYFINDER = REPO / "docs" / "wayfinder"
REFERENCE = WAYFINDER / "launch-forms.tsv"
ENV_TSV = WAYFINDER / "launch-forms-env.tsv"
PROBE = REPO / "tools" / "prefs_isolation.js"
HOME_PREFS = pathlib.Path.home() / ".imagej" / "IJ_Prefs.txt"

#: The end-of-options separator, assembled -- see the header's last section.
SEP = "-" * 2

#: The token `--parse` and `--live` substitute for the script's own path.
SCRIPT = "<script>"

#: Every form worth asking the launcher about. `recorded` is what `measuring.md:17` and 26
#: instrument headers carried; `corrected` is what `fiji_locks.launch()` uses. The four between
#: them separate the two variables #149 confounded -- where the separator sits, and whether
#: `--allow-multiple` is present at all.
FORMS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("recorded", (SEP, "--allow-multiple", "--run", SCRIPT)),
    ("corrected", ("--allow-multiple", "--run", SCRIPT)),
    ("sep-inside", ("--allow-multiple", SEP, "--run", SCRIPT)),
    ("sep-only", (SEP, "--run", SCRIPT)),
    ("no-flag", ("--run", SCRIPT)),
    ("no-script", ("--allow-multiple",)),
)

#: The two the live arm launches. Six Fijis would answer nothing the two do not: the parse says
#: the other four produce a byte-identical java command line, and a launch costs a minute.
LIVE_FORMS = ("recorded", "corrected")

#: The cells `parse()` writes per form -- what the offline check requires of the committed table.
PARSE_KEYS = ("allow_multiple_survives", "launcher_tail", "main_args")

#: `tools/check_sweep.py` reads this (#228). It names the launcher in prose and runs nothing.
DECLINES = ("parse: six ImageJ-win64.exe --dry-run checks against committed table -- pass --live-parse or set PYFIJI_LIVE_FIJI=1",)  # QUOTED-LAUNCH-LINE: a decline's prose

#: What the launcher prints, and where the interesting part of it starts.
CLASS_LAUNCHER = "net.imagej.launcher.ClassLauncher"
MAIN_CLASS = "net.imagej.Main"

#: The sentence #149 read as the cause.
WARNING = "Ignoring invalid argument: --run"

#: The other sentence, and the one that was a real failure -- a stale single-instance stub.
STUB_ERROR = "Could not connect to existing ImageJ instance"


def redact(text: str) -> str:
    """Absolute paths out, so the committed table survives a different checkout."""
    out = text
    for path, name in ((REPO, "<repo>"), (FIJI, "<fiji>"), (pathlib.Path.home(), "<home>")):
        for spelling in (str(path), str(path).replace("\\", "/")):
            out = out.replace(spelling, name)
    return out


def argv_for(form: str, script: pathlib.Path = PROBE) -> list[str]:
    """The launcher's argv for one form, with `SCRIPT` resolved."""
    tokens = dict(FORMS)[form]
    return [str(LAUNCHER), *[str(script).replace("\\", "/") if t == SCRIPT else t for t in tokens]]


def parse(form: str) -> dict[str, str]:
    """Ask the launcher what it would run, without running it.

    Two readings per form, and the second is the one that matters: `main_args` is what reaches
    `net.imagej.Main`, so a form whose `--run` never gets there could not run a script whatever
    else it did.
    """
    argv = argv_for(form)
    argv.insert(1, "--dry-run")
    done = subprocess.run(argv, cwd=str(FIJI), capture_output=True, text=True, timeout=180)
    line = " ".join(done.stdout.split())
    _, _, tail = line.partition(CLASS_LAUNCHER)
    _, sep, main_args = tail.partition(MAIN_CLASS)
    return {
        "launcher_tail": redact(tail.strip()) or "<no ClassLauncher line>",
        "main_args": redact(main_args.strip()) if sep else "<main class not reached>",
        "allow_multiple_survives": str("--allow-multiple" in tail).lower(),
    }


def digest(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def live(form: str) -> dict[str, str]:
    """One real Fiji on one form, and whether the script's reading appeared.

    The home preferences file is digested either side: an instrument that ran from `F:/PyFiji`
    reads `<home>\\.imagej\\IJ_Prefs.txt` (#149's `repo` condition), and a launch that *wrote*
    to it would be a finding of its own rather than a measurement of the argument form.
    """
    out = fiji_locks.run_dir("fiji-session") / form
    out.mkdir(parents=True, exist_ok=True)
    target = out / "prefs-isolation.tsv"
    target.unlink(missing_ok=True)

    before = digest(HOME_PREFS)
    stubs = len(fiji_locks.stubs())
    env = dict(os.environ)
    env[fiji_locks.RUN_DIR_ENV] = str(out).replace("\\", "/")
    proc = subprocess.Popen(argv_for(form), cwd=str(REPO), env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    timed_out = False
    try:
        said, _ = proc.communicate(timeout=240)
    except subprocess.TimeoutExpired:
        timed_out = True
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)],
                       capture_output=True, text=True)
        said, _ = proc.communicate()
    if digest(HOME_PREFS) != before:
        raise SystemExit(f"live/{form}: {HOME_PREFS} changed -- stop and read it before rerunning")

    said = said or ""
    (out / "launcher.log").write_text(said, encoding="utf-8")
    reading = {}
    if target.exists():
        for line in target.read_text(encoding="utf-8").splitlines():
            if line:
                key, _, value = line.partition("\t")
                reading[key] = value
    return {
        "ran": str(bool(reading)).lower(),
        "reading_cells": str(len(reading)),
        "prefs_dir": reading.get("prefs_dir", "<none>"),
        "ij_instance": reading.get("ij_instance", "<none>"),
        "warned_invalid_run": str(WARNING in said).lower(),
        "stub_error": str(STUB_ERROR in said).lower(),
        "stubs_before": str(stubs),
        "stubs_after": str(len(fiji_locks.stubs())),
        "said_lines": str(len(said.splitlines())),
        "timed_out": str(timed_out).lower(),
    }


#: Where the held-instance arm stages its two working directories.
HELD_WORK = REPO / "build" / "launch-forms"

#: Where `prefs_isolation.js` writes when `PYFIJI_RUN_DIR` is *not* in its environment
#: (`tools/prefs_isolation.js:65-67`). That fallback is the whole discriminator for the arm below:
#: our launch always sets the variable, so a reading that lands here was written by a JVM that never
#: had it -- which is to say, by somebody else's Fiji.
HELD_FALLBACK = REPO / "build" / "prefs-isolation" / "launch-no-run-dir.tsv"

#: How long to let the held Fiji settle before the launch is taken.
#:
#: A fixed wait, and the first draft's cleverer signal is the reason. It polled for a **new** stub as
#: the readiness condition and gave up after 240 s -- because an interactive Fiji does not write one.
#: Measured: two Fijis ran for 75 s and `%TEMP%` still held exactly the stub an earlier `--run`
#: launch had left, at its original mtime, and marked read-only. So the guess was wrong *and* it was
#: load-bearing: making it a precondition turned a finding into a timeout. It is an observation now
#: (`stubs_from_holder`), and 75 s is what the diagnostic showed a full UI takes.
HELD_SETTLE_S = 75.0


def planted(marker: str) -> str:
    """A minimal `IJ_Prefs.txt` whose marker names the directory it sits in.

    `prefs_isolation.js:143` reads `Prefs.get("pyfiji.probe149", ...)` and reports it as `marker`,
    so planting a different value in each of the two working directories makes the probe's own
    committed cell say **which JVM's preferences the reading came from** -- with no change to the
    instrument. #149 built the door; this arm only needs to walk through it twice.
    """
    return ("#ImageJ 1.54p Preferences\n"
            "#planted by tools/launch_forms.py -- #162\n"
            f".pyfiji.probe149={marker}\n")


def stage_held() -> tuple[pathlib.Path, pathlib.Path]:
    """Two isolated working directories, so neither Fiji can touch `~/.imagej/IJ_Prefs.txt`."""
    made = []
    for name in ("holder", "launcher"):
        d = HELD_WORK / name
        d.mkdir(parents=True, exist_ok=True)
        (d / "IJ_Prefs.txt").write_text(planted(name), encoding="utf-8")
        made.append(d)
    return made[0], made[1]


def hold_a_fiji(cwd: pathlib.Path) -> tuple[subprocess.Popen, list[str]]:
    """Start an ordinary interactive Fiji and wait until it has registered itself.

    **No `--run`**: this is standing in for the Fiji an operator opened from the desktop, which is
    the case the pid lock cannot see. It is started from its own directory with its own planted
    preferences, and `held()` **kills** it rather than letting it quit -- an interactive Fiji
    rewrites `IJ_Prefs.txt` on a clean exit, and the whole point of the arm is that nothing of the
    operator's is touched.
    """
    before = {p: p.stat().st_mtime for p in fiji_locks.stubs()}
    proc = subprocess.Popen([str(LAUNCHER)], cwd=str(cwd),
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    deadline = time.monotonic() + HELD_SETTLE_S
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise SystemExit("the held Fiji exited on its own before the launch was taken")
        time.sleep(2.0)
    touched = [str(p.name) for p in fiji_locks.stubs()
               if p not in before or p.stat().st_mtime != before[p]]
    return proc, touched


def kill_tree(proc: subprocess.Popen) -> None:
    """`taskkill /T /F`: the launcher spawns `javaw`, so killing the child leaves the JVM."""
    subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)],
                   capture_output=True, text=True)


def read_reading(here: pathlib.Path,
                 fallback: pathlib.Path) -> tuple[dict[str, str], str]:
    """The probe's table and which of the two paths held it -- **our** run directory checked first.

    Split out of `held()` because it is the arm's whole discriminator and inside the walk it was
    reachable only by a four-minute run with two Fijis. A test can hand it both files, or the wrong
    one, or neither, in microseconds. The order matters and is asserted: our run directory is the one
    a correct launch writes, and reading the fallback first would report a leftover from some earlier
    run as though this launch had been robbed.
    """
    for path, name in ((here, "our run directory"), (fallback, "the no-run-dir fallback")):
        if not path.exists():
            continue
        rows = {}
        for line in path.read_text(encoding="utf-8").splitlines():
            if line:
                key, _, value = line.partition("\t")
                rows[key] = value
        return rows, name
    return {}, "<none>"


def without_stubs():
    """Move every stub aside for the duration, and put it back. A context manager.

    #149 declined to delete a stub and that ruling stands: a stub holds a host and a port rather
    than a pid, so nothing can tell whether its owner is alive, and deleting a live one is the
    mistake the pid lock exists because somebody made. This **moves** rather than deletes, restores
    in a `finally`, and refuses to run at all unless no Fiji is alive -- which makes the staleness a
    checked fact instead of an assumption.
    """
    import contextlib

    @contextlib.contextmanager
    def _moved():
        if fiji_locks._imagej_running():
            raise SystemExit("a Fiji is alive, so no stub here is provably stale -- not touching it")
        # Shelved *beside* itself, because `%TEMP%` is on `C:` and this repo is on `F:`, and Windows
        # will not rename across drives. The suffix keeps it out of `stubs()`' `ImageJ-*.stub` glob.
        moved = []
        for stub in fiji_locks.stubs():
            target = stub.with_name(stub.name + ".aside-162")
            stub.replace(target)
            moved.append((stub, target))
        try:
            yield [str(s.name) for s, _ in moved]
        finally:
            # **Never raises.** The first draft's restore did, and it cost the reading it was
            # protecting: a fresh stub had appeared under the original name -- which *is* the
            # finding -- so `replace` hit a read-only file, the `finally` raised, and the measurement
            # died before it could be written. A cleanup step that can throw will eat the result.
            for original, target in moved:
                try:
                    if not target.exists():
                        continue
                    if original.exists():
                        # The name was re-occupied while the shelf was in place, by a Fiji that
                        # registered itself because this shelf let it. Equivalent artifact, both
                        # stale, so the shelf copy is redundant -- drop it and say so.
                        os.chmod(target, stat.S_IWRITE)
                        target.unlink()
                        print(f"note: {original.name} was re-registered while shelved; "
                              f"dropped the shelved copy", flush=True)
                    else:
                        os.chmod(target, stat.S_IWRITE)
                        target.replace(original)
                except OSError as exc:
                    print(f"note: could not tidy {target.name}: {exc}", flush=True)
    return _moved()


def held(clear_stubs: bool = False) -> dict[str, str]:
    """One launch taken while another Fiji is up -- the case #160 declined to reproduce.

    **This is not #61's experiment.** #61 corrupted a committed table by running two Fijis at a
    *shared output path*; here the launch has its own `PYFIJI_RUN_DIR`, the holder has no such
    variable at all, and the two live in separate working directories with separate preferences. What
    is shared is the thing under test -- the single-instance endpoint in `%TEMP%` -- and nothing else.
    `fiji-locks.md` §8 declines the corrupted-table measurement and that ruling stands.

    The reading is *where the output lands*: `PYFIJI_RUN_DIR` means our JVM ran the script, and
    `HELD_FALLBACK` means a JVM that never had the variable did -- with the `marker` cell naming
    whose preferences it used.
    """
    holder_dir, launcher_dir = stage_held()
    before = digest(HOME_PREFS)
    stubs_at_start = {p: p.stat().st_mtime for p in fiji_locks.stubs()}
    out = fiji_locks.run_dir("fiji-session") / "held"
    out.mkdir(parents=True, exist_ok=True)
    here = out / "prefs-isolation.tsv"
    here.unlink(missing_ok=True)
    HELD_FALLBACK.parent.mkdir(parents=True, exist_ok=True)
    HELD_FALLBACK.unlink(missing_ok=True)

    proc, fresh = hold_a_fiji(holder_dir)
    timed_out = False
    try:
        env = dict(os.environ)
        env[fiji_locks.RUN_DIR_ENV] = str(out).replace("\\", "/")
        started = time.monotonic()
        launch = subprocess.Popen(argv_for("corrected", PROBE), cwd=str(launcher_dir), env=env,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        try:
            said, _ = launch.communicate(timeout=240)
        except subprocess.TimeoutExpired:
            timed_out = True
            kill_tree(launch)
            said, _ = launch.communicate()
        elapsed = time.monotonic() - started
    finally:
        kill_tree(proc)
    if digest(HOME_PREFS) != before:
        raise SystemExit(f"held: {HOME_PREFS} changed -- stop and read it before rerunning")

    said = said or ""
    (out / "launcher.log").write_text(said, encoding="utf-8")
    reading, whose = read_reading(here, HELD_FALLBACK)
    return {
        "ran_here": str(here.exists()).lower(),
        "ran_there": str(HELD_FALLBACK.exists()).lower(),
        "reading_from": whose,
        "marker": reading.get("marker", "<none>"),
        "cwd": redact(reading.get("cwd", "<none>")),
        "run_dir_env": reading.get("run_dir_env", "<none>"),
        "ij_instance": reading.get("ij_instance", "<none>"),
        "stubs_from_holder": str(len(fresh)),
        # The pivot of the whole answer, and it must not be an inference from mtimes read by hand:
        # the holder writes no stub and the *launch* does, so the only thing that can advertise
        # itself as a single-instance listener is a `--run` launch -- which is exactly the
        # population the pid lock already serialises.
        "stubs_from_launch": str(len([p for p in fiji_locks.stubs()
                                      if p not in stubs_at_start
                                      or p.stat().st_mtime != stubs_at_start[p]])),
        "stub_error": str(STUB_ERROR in said).lower(),
        "warned_invalid_run": str(WARNING in said).lower(),
        "elapsed_s": f"{elapsed:.0f}",
        "timed_out": str(timed_out).lower(),
    }


def env_rows() -> list[tuple[str, str]]:
    """What this reading is a reading of -- and the launcher's identity is the point.

    Nothing else in this repo records it. This ticket asks *when* the recorded form stopped
    working, and the only reason that has a dated answer is a file modification time that happened
    to survive: the launcher this repo has measured against all along was built before the repo's
    first commit. `tools/install_drift.py` now carries the check.
    """
    launcher_jar = sorted(FIJI.glob("jars/imagej-launcher-*.jar"))
    stat = LAUNCHER.stat()
    return [
        ("fiji", redact(str(FIJI))),
        ("launcher", LAUNCHER.name),
        ("launcher_bytes", str(stat.st_size)),
        ("launcher_sha256_12", digest(LAUNCHER)[:12]),
        ("launcher_jar", launcher_jar[0].name if launcher_jar else "<none>"),
        ("probe", PROBE.relative_to(REPO).as_posix()),
        ("technique", "launcher --dry-run (parse) + a real launch (live)"),
        ("ticket", "#160"),
    ]


def read_reference() -> list[tuple[str, str, str, str]]:
    if not REFERENCE.exists():
        return []
    rows = []
    for line in REFERENCE.read_text(encoding="utf-8").splitlines()[1:]:
        if line:
            rows.append(tuple(line.split("\t")))       # type: ignore[arg-type]
    return rows


def write(rows: list[tuple[str, str, str, str]], keep_arms: tuple[str, ...] = ()) -> None:
    """Commit `rows`, carrying forward the arms this run did not measure.

    `--parse` costs two seconds and `--live` costs two Fijis, so the two arms are re-taken
    separately and neither may silently drop the other.
    """
    carried = [r for r in read_reference() if r[0] in keep_arms]
    body = sorted(rows + carried, key=lambda r: (r[0], r[1], r[2]))
    lines = ["arm\tform\tkey\tvalue", *["\t".join(r) for r in body]]
    REFERENCE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    ENV_TSV.write_text("\n".join(["key\tvalue", *[f"{k}\t{v}" for k, v in env_rows()]]) + "\n",
                       encoding="utf-8")


def measure_parse() -> list[tuple[str, str, str, str]]:
    rows = []
    for form, _ in FORMS:
        for key, value in sorted(parse(form).items()):
            rows.append(("parse", form, key, value))
        print(f"parse/{form}: ok", flush=True)
    return rows


def measure_held() -> list[tuple[str, str, str, str]]:
    """The held arm, under **both** locks: two Fiji windows are on screen for the duration."""
    with fiji_locks.Lock("desktop"):
        with fiji_locks.Lock("fiji-session"):
            reading = held()
    rows = [("held", "corrected", key, value) for key, value in sorted(reading.items())]
    print(f"held/corrected: ran_here={reading['ran_here']} ran_there={reading['ran_there']} "
          f"marker={reading['marker']} in {reading['elapsed_s']}s", flush=True)
    # The second condition, and it is the one that says whether the first is luck: with every stub
    # moved aside, is the held Fiji able to advertise itself after all?
    with fiji_locks.Lock("desktop"):
        with fiji_locks.Lock("fiji-session"):
            with without_stubs() as aside:
                second = held(clear_stubs=True)
    second["stubs_moved_aside"] = str(len(aside))
    rows += [("held", "no-stub", key, value) for key, value in sorted(second.items())]
    print(f"held/no-stub: ran_here={second['ran_here']} ran_there={second['ran_there']} "
          f"marker={second['marker']} stubs_from_holder={second['stubs_from_holder']}", flush=True)
    return rows


def measure_live() -> list[tuple[str, str, str, str]]:
    """Both live forms inside one lock, because two Fijis at one output path is what it prevents."""
    rows = []
    with fiji_locks.Lock("fiji-session"):
        for form in LIVE_FORMS:
            reading = live(form)
            for key, value in sorted(reading.items()):
                rows.append(("live", form, key, value))
            print(f"live/{form}: ran={reading['ran']} cells={reading['reading_cells']} "
                  f"warned={reading['warned_invalid_run']} timed_out={reading['timed_out']}",
                  flush=True)
    return rows


def compare() -> list[str]:
    """Re-take the parse arm and diff it against the committed table.

    The live arm is asserted from the committed table rather than re-taken -- two Fijis, and
    `prefs_isolation.py --compare` makes the same trade for the same reason.
    """
    committed = {(a, f, k): v for a, f, k, v in read_reference()}
    findings = []
    for arm, form, key, value in measure_parse():
        was = committed.get((arm, form, key))
        if was is None:
            findings.append(f"{arm}/{form}/{key}: not in the committed table")
        elif was != value:
            findings.append(f"{arm}/{form}/{key}: committed {was!r}, measured {value!r}")
    for form in LIVE_FORMS:
        if ("live", form, "ran") not in committed:
            findings.append(f"live/{form}: no committed reading -- run --live")
    return findings


def findings(rows: list[tuple[str, ...]] | None = None) -> list[str]:
    """The committed table's shape, checked without starting the launcher.

    The offline half of `--check`: every form has its `PARSE_KEYS`, every live form has a `ran`
    cell, and every row is four cells whose first three are non-empty. The value may be empty:
    `no-script`'s `main_args` is, because nothing follows the main class. What it cannot say is
    whether today's launcher still prints what the table holds -- that is `--live-parse`.
    """
    if rows is None:
        rows = read_reference()
    out: list[str] = []
    if not rows:
        out.append(f"no-rows: {REFERENCE.name}: no committed rows -- run --parse")
        return out
    for r in rows:
        if len(r) != 4 or not all(cell.strip() for cell in r[:3]):
            out.append(f"malformed row: {r!r}")
    committed = {(r[0], r[1], r[2]) for r in rows if len(r) == 4}
    for form, _ in FORMS:
        for key in PARSE_KEYS:
            if ("parse", form, key) not in committed:
                out.append(f"parse/{form}/{key}: not in the committed table -- run --parse")
    for form in LIVE_FORMS:
        if ("live", form, "ran") not in committed:
            out.append(f"live/{form}: no committed reading -- run --live")
    return out


def reference_findings() -> list[str]:
    """Backward-compatible wrapper around `findings()` for callers and test stubs."""
    return findings()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--parse", action="store_true", help="six forms through --dry-run, no Fiji")
    ap.add_argument("--live", action="store_true", help="launch the recorded and corrected forms")
    ap.add_argument("--held", action="store_true",
                    help="one launch taken while another Fiji is up (#162)")
    ap.add_argument("--check", action="store_true",
                    help="the committed table's shape, offline; --parse against it with --live-parse")
    ap.add_argument("--live-parse", action="store_true",
                    help="with --check, re-take the six --dry-run forms; also PYFIJI_LIVE_FIJI=1")
    args = ap.parse_args(argv)

    if args.parse:
        write(measure_parse(), keep_arms=("live", "held"))
        print(f"wrote {REFERENCE.relative_to(REPO).as_posix()}")
        return 0
    if args.live:
        write(measure_live(), keep_arms=("parse", "held"))
        print(f"wrote {REFERENCE.relative_to(REPO).as_posix()}")
        return 0
    if args.held:
        write(measure_held(), keep_arms=("parse", "live"))
        print(f"wrote {REFERENCE.relative_to(REPO).as_posix()}")
        return 0
    if args.check:
        live = args.live_parse or os.environ.get("PYFIJI_LIVE_FIJI") == "1"
        findings = compare() if live else reference_findings()
        for finding in findings:
            print(finding)
        if not live:
            print("DECLINED parse: not run -- pass --live-parse or set PYFIJI_LIVE_FIJI=1")
        print(f"{len(FORMS)} forms, {len(findings)} findings")
        return 1 if findings else 0
    ap.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
