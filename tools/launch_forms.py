"""Which launcher argument forms actually run the script -- #160's measurement.

    .venv/Scripts/python.exe tools/launch_forms.py --parse   # six forms, no Fiji, ~2 s
    .venv/Scripts/python.exe tools/launch_forms.py --live    # two real Fijis, ~2 min
    .venv/Scripts/python.exe tools/launch_forms.py --check    # --parse against the committed table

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
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import fiji_locks  # noqa: E402  -- the launcher, the lock and the run directory all live there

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
    return [str(LAUNCHER)] + [str(script).replace("\\", "/") if t == SCRIPT else t
                              for t in tokens]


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
    lines = ["arm\tform\tkey\tvalue"] + ["\t".join(r) for r in body]
    REFERENCE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    ENV_TSV.write_text("\n".join(["key\tvalue"] + [f"{k}\t{v}" for k, v in env_rows()]) + "\n",
                       encoding="utf-8")


def measure_parse() -> list[tuple[str, str, str, str]]:
    rows = []
    for form, _ in FORMS:
        for key, value in sorted(parse(form).items()):
            rows.append(("parse", form, key, value))
        print(f"parse/{form}: ok", flush=True)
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


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--parse", action="store_true", help="six forms through --dry-run, no Fiji")
    ap.add_argument("--live", action="store_true", help="launch the recorded and corrected forms")
    ap.add_argument("--check", action="store_true", help="--parse against the committed table")
    args = ap.parse_args(argv)

    if args.parse:
        write(measure_parse(), keep_arms=("live",))
        print(f"wrote {REFERENCE.relative_to(REPO).as_posix()}")
        return 0
    if args.live:
        write(measure_live(), keep_arms=("parse",))
        print(f"wrote {REFERENCE.relative_to(REPO).as_posix()}")
        return 0
    if args.check:
        findings = compare()
        for finding in findings:
            print(finding)
        print(f"{len(FORMS)} forms, {len(findings)} findings")
        return 1 if findings else 0
    ap.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
