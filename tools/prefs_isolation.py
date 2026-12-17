"""Can a working directory choose which `IJ_Prefs.txt` a JVM uses? -- #149's measurement.

`ij/Prefs.java:411-419` says yes. This says whether it is true on this desktop, because the one
variable under test is `System.getProperty("user.dir")` and a script cannot change its own -- so
the instrument is a *launcher*, not a script.

    .venv/Scripts/python.exe tools/prefs_isolation.py --measure   # six JVMs, ~4 s
    .venv/Scripts/python.exe tools/prefs_isolation.py --compare   # against the committed table
    .venv/Scripts/python.exe tools/prefs_isolation.py --check     # offline: footgun + table shape
    .venv/Scripts/python.exe tools/prefs_isolation.py --check --live-jjs   # ...plus --compare

`--check` on its own launches nothing: it runs the footgun check and validates the committed
table's shape (every condition x arm present, no probe row carrying an error), then prints
`DECLINED jjs` -- an omission, not a pass. `--live-jjs` (or `PYFIJI_LIVE_FIJI=1`) restores the
six-JVM re-measurement. Every `jjs` this launches is headless, UTF-8, and pointed at a
disposable `user.home` under `build/`, so no probe reads or writes `~/.imagej/IJ_Prefs.txt`.

**Headless costs the witnesses.** The command-table getter at `ij/Menus.java:1342-1345` calls
`IJ.init()` -- and so `Prefs.load` -- only when the JVM is *not* headless, so a headless probe resolves
which rung wins (`prefs_dir`, `custom_prefs_path`) but loads no file: `marker`, `options`, the two
bits and `ij_prefs_size` read as defaults. The committed table was taken without headless, so a
live `--compare` disagrees with it on those cells until the probe loads the file itself.

THREE CONDITIONS x TWO ARMS, AND THE CONTROL IS THE POINT
---------------------------------------------------------
`planted` is a scratch directory holding an `IJ_Prefs.txt` written here, whose three witnesses
disagree with the team's file **in both directions** -- a marker key it does not have, bit 13 of
`prefs.options` set where the team's is clear, bit 4 clear where the team's is set. A reading that
matched the planted file on only one witness could be a default; matching all three cannot be.

`bare` is the same scratch directory with no such file, and `repo` is `F:/PyFiji` itself, which is
the cwd nearly every instrument in `tools/` is actually run from. Both are controls: they say what
rung is in force when nobody has planted anything, and `repo` says it for the real case.

The arms are `early` and `late` -- see the script's own header. `prefsDir` is a one-shot static
cache, so two arms need two JVMs, and one JVM answers one arm.

WHY THIS IS A LAUNCHER AND NOT A `*_reference.js` WITH A DOCSTRING COMMAND LINE
------------------------------------------------------------------------------
Every other jjs instrument in `tools/` records its command line in a comment and is run by hand.
This one cannot: `cwd` is the subject, so a hand-run from the wrong directory measures a different
condition while looking identical. The launcher owns the variable.
"""
from __future__ import annotations

import argparse
import os
import pathlib
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
WAYFINDER = REPO / "docs" / "wayfinder"
REFERENCE = WAYFINDER / "prefs-isolation.tsv"
ENV_TSV = WAYFINDER / "prefs-isolation-env.tsv"
WORK = REPO / "build" / "prefs-isolation"
PROBE = REPO / "tools" / "prefs_isolation.js"

#: The install this measures against.
FIJI = pathlib.Path("C:/Utility/Fiji.app")
IJ_JAR = FIJI / "jars" / "ij-1.54p.jar"
JRE = FIJI / "java" / "win64" / "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64" / "jre"

#: The planted specimen. Deliberately disagreeing with the team's file on all three witnesses --
#: ADR 0014's rule applied to a preferences file rather than to an image. `prefs.options`
#: 549601296 is what this desktop's file carries: bit 13 (`INTEL_BYTE_ORDER`) clear, bit 4
#: (`BLACK_BACKGROUND`) set. The planted value is that number with both flipped.
PLANTED_OPTIONS = 549601296 ^ (1 << 13) ^ (1 << 4)
PLANTED_PREFS = (
    "#ImageJ 1.54p Preferences\n"
    "#planted by tools/prefs_isolation.py -- #149\n"
    ".pyfiji.probe149=isolated\n"
    f"prefs.options={PLANTED_OPTIONS}\n"
)

ARMS = ("early", "late")
#: `(condition, whether an IJ_Prefs.txt is planted in that condition's cwd)`.
CONDITIONS = (("planted", True), ("bare", False), ("repo", False))

#: The launch arm is separate because it is a **different instrument**, not a third arm: it holds
#: the `fiji-session` lock, takes ~40 s per launch instead of ~600 ms, and its `prefsDir` is
#: primed by ij1's own `main` before any script runs. Only `planted` and `repo` are launched --
#: `bare` would say nothing that `repo` does not, and a launch is not free.
LAUNCH_CONDITIONS = ("planted", "repo")

HEADER = ("condition", "arm", "key", "value")

#: `tools/check_sweep.py` reads this (#228).
DECLINES = ("jjs: six headless jjs probes against real desktop prefs -- pass --live-jjs or set PYFIJI_LIVE_FIJI=1",)

def default_home() -> pathlib.Path:
    """The disposable `user.home` every probe gets unless told otherwise -- gitignored `build/`."""
    return WORK / "_home"


def cwd_for(condition: str) -> pathlib.Path:
    """The working directory each condition runs in.

    `repo` is `F:/PyFiji` and nothing is planted there -- see `footgun()`, which is the reason
    that condition exists at all. The other two get their own scratch directory under `build/`,
    which is gitignored, so a planted preferences file cannot be committed by accident.
    """
    if condition == "repo":
        return REPO
    return WORK / condition


def stage() -> None:
    """Make the scratch directories and plant (or remove) the preferences file in each."""
    for condition, planted in CONDITIONS:
        if condition == "repo":
            continue
        cwd = cwd_for(condition)
        cwd.mkdir(parents=True, exist_ok=True)
        prefs = cwd / "IJ_Prefs.txt"
        if planted:
            prefs.write_text(PLANTED_PREFS, encoding="utf-8")
        else:
            prefs.unlink(missing_ok=True)


def probe_argv(arm: str, out: pathlib.Path, home: pathlib.Path) -> list[str]:
    """The `jjs` command line for one arm: headless, UTF-8, and a disposable `user.home`.

    `-cp` carries exactly one jar, because Nashorn hands the whole string to `Paths.get` and a
    second one dies with `Illegal char <:>` (#84, measuring.md §3). Nothing here needs a second.
    """
    return [str(JRE / "bin" / "jjs.exe"),
            "-J-Djava.awt.headless=true",
            "-J-Dfile.encoding=UTF-8",
            f"-J-Duser.home={home}",
            "-cp", str(IJ_JAR), str(PROBE),
            "--", arm, str(out).replace("\\", "/")]


def probe(condition: str, arm: str, *,
          home_dir: pathlib.Path | None = None) -> dict[str, str]:
    """One JVM: `jjs` in `cwd_for(condition)`, answering one arm.

    `user.home` is `home_dir`, or `default_home()` when none is given -- never the real one, so
    the home rung reads a file this process controls and `~/.imagej/IJ_Prefs.txt` is untouched.
    """
    cwd = cwd_for(condition)
    home = default_home() if home_dir is None else home_dir
    home.mkdir(parents=True, exist_ok=True)
    out = WORK / f"{condition}-{arm}.tsv"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.unlink(missing_ok=True)
    argv = probe_argv(arm, out, home)
    done = subprocess.run(argv, cwd=str(cwd), capture_output=True, text=True, timeout=120)
    if not out.exists():
        raise SystemExit(f"{condition}/{arm}: the probe wrote nothing\n"
                         f"  stdout: {done.stdout.strip()}\n  stderr: {done.stderr.strip()}")
    rows = {}
    for line in out.read_text(encoding="utf-8").splitlines():
        if line:
            key, _, value = line.partition("\t")
            rows[key] = value
    return rows


def probe_launch(condition: str) -> dict[str, str]:
    """One real Fiji, launched from `cwd_for(condition)` under the `fiji-session` lock.

    ~40 s, and it is the arm that matters: `jjs` answering "the cwd rung works" would be worth
    little if the *launcher* did not preserve the caller's working directory, and nothing in the
    source says whether it does.
    """
    import fiji_locks

    cwd = cwd_for(condition)
    with fiji_locks.Lock("fiji-session"):
        out = fiji_locks.run_dir("fiji-session")
        target = out / "prefs-isolation.tsv"
        target.unlink(missing_ok=True)
        env = {fiji_locks.RUN_DIR_ENV: str(out).replace("\\", "/")}
        argv = [str(fiji_locks.LAUNCHER), "--allow-multiple",       # ALLOWED-LAUNCH-LINE
                "--run", str(PROBE).replace("\\", "/")]
        merged = dict(os.environ)
        merged.update(env)
        subprocess.run(argv, cwd=str(cwd), env=merged, timeout=600,
                       capture_output=True, text=True)
        if not target.exists():
            raise SystemExit(
                f"launch/{condition}: nothing at {target}. Read the launcher's own output before "
                f"blaming the command line — #160 measured that five spellings of it are one java "
                f"command line. The likelier causes are a script that threw before opening the "
                f"file, an empty PYFIJI_RUN_DIR, or another Fiji up and taking the arguments.")
        rows = {}
        for line in target.read_text(encoding="utf-8").splitlines():
            if line:
                key, _, value = line.partition("\t")
                rows[key] = value
        return rows


def measure() -> list[tuple[str, str, str, str]]:
    """Every condition x arm, one JVM each, in a fixed order.

    The order is the committed table's order and it is not the order they could run in: these
    six JVMs are independent (no Fiji session, no window, nothing shared but the *reading* of a
    file), which is the same reason `jjs` work never queued in the first place.
    """
    stage()
    rows = []
    for condition, _ in CONDITIONS:
        for arm in ARMS:
            for key, value in probe(condition, arm).items():
                rows.append((condition, arm, key, value))
    return rows


def measure_launches() -> list[tuple[str, str, str, str]]:
    """The two launch rows. Separate from `measure()` because it costs two Fijis, not 600 ms."""
    stage()
    rows = []
    for condition in LAUNCH_CONDITIONS:
        for key, value in probe_launch(condition).items():
            rows.append((condition, "launch", key, value))
    return rows


def env_rows() -> list[tuple[str, str]]:
    """The environment this reading was taken in -- one file per reference, the repo's rule."""
    return [
        ("fiji", str(FIJI)),
        ("ij_jar", IJ_JAR.name),
        ("jre", JRE.parent.name),
        ("instrument", "tools/prefs_isolation.js + tools/prefs_isolation.py --measure"),
        ("technique", "3 (jjs, no Fiji launch) -- docs/agents/measuring.md"),
        ("planted_options", str(PLANTED_OPTIONS)),
        # Derived, not typed: the first draft said 3 and the file has 2 keys plus two comments.
        ("planted_keys", str(sum(1 for line in PLANTED_PREFS.splitlines()
                                 if line and not line.startswith("#")))),
        ("ticket", "#149"),
    ]


# ---------------------------------------------------------------------------------------
# The footgun the door comes with
# ---------------------------------------------------------------------------------------

def footgun() -> list[str]:
    """Every directory an instrument is routinely run from that must not hold an `IJ_Prefs.txt`.

    The cwd rung is a door and a trap by the same mechanism. `F:/PyFiji` is the working directory
    of every `python tools/...` line in this repo and of every `jjs` line in a docstring, so a
    stray `IJ_Prefs.txt` at the repo root would silently become the preferences file **every**
    instrument reads -- and `--pane` tables, byte-order-sensitive references and the whole of
    #89's finding would move under it with nothing to see. It is gitignored nowhere and named
    nowhere, so this is the check.

    The Fiji directory is rung 2 and carries a second hazard on top: `loadPreferences()`
    (`Prefs.java:463-476`) **deletes** `<ImageJDir>/IJ_Prefs.txt` after reading it, whenever the
    rung that won was a different directory. A file planted there is a file ij1 may remove.
    """
    return [str(REPO), str(FIJI)]


def footgun_findings() -> list[str]:
    return [f"{d}\\IJ_Prefs.txt exists -- it captures every instrument run from there"
            for d in footgun() if (pathlib.Path(d) / "IJ_Prefs.txt").exists()]


# ---------------------------------------------------------------------------------------
# The committed table
# ---------------------------------------------------------------------------------------

def read_reference() -> list[tuple[str, ...]]:
    if not REFERENCE.exists():
        raise SystemExit(f"no reference at {REFERENCE} — run --measure first")
    lines = REFERENCE.read_text(encoding="utf-8").splitlines()
    return [tuple(line.split("\t")) for line in lines[1:] if line]


def write(rows, keep_arms=()) -> None:
    """Write the table, carrying forward the rows of any arm this run did not take.

    `--measure` costs 600 ms and `--measure-launch` costs two Fijis, so they are separate
    commands over one table -- and a write that dropped the arm it did not measure would silently
    delete a launch reading that cannot be retaken cheaply.
    """
    carried = [r for r in (read_reference() if REFERENCE.exists() else []) if r[1] in keep_arms]
    ordered = list(rows) + [r for r in carried]
    REFERENCE.write_text(
        "\t".join(HEADER) + "\n" + "".join("\t".join(r) + "\n" for r in ordered),
        encoding="utf-8")
    ENV_TSV.write_text(
        "key\tvalue\n" + "".join(f"{k}\t{v}\n" for k, v in env_rows()), encoding="utf-8")


def compare() -> int:
    """Re-measure the `jjs` arms and diff against the committed table, cell by cell.

    The `launch` rows are **not** re-measured and not reported as missing: two Fiji launches is
    not a check anybody runs in a loop, and a check that costs 80 s stops being run.
    """
    want = {(c, a, k): v for c, a, k, v in read_reference() if a in ARMS}
    got = {(c, a, k): v for c, a, k, v in measure()}
    bad = 0
    for key in sorted(set(want) | set(got)):
        if want.get(key) != got.get(key):
            # `cwd` is the one cell that legitimately differs on another machine: it names this
            # checkout. It is still compared, because a checkout elsewhere should be told that
            # the reading it is holding was taken somewhere else.
            print(f"  {'/'.join(key)}: reference {want.get(key)!r} != measured {got.get(key)!r}")
            bad += 1
    print(f"{len(want)} reference cells, {bad} disagreeing")
    return bad


def reference_findings() -> list[str]:
    """The committed table's shape, checked without launching anything.

    Every `CONDITIONS x ARMS` pair must have rows, every row must have four cells, and no probe
    row may carry an error -- the offline half of `--check`, which is what a sweep can afford.
    """
    try:
        rows = read_reference()
    except SystemExit as exc:
        return [str(exc)]
    findings = [f"malformed row: {r!r}" for r in rows if len(r) != len(HEADER)]
    good = [r for r in rows if len(r) == len(HEADER)]
    present = {(c, a) for c, a, _, _ in good}
    for condition, _ in CONDITIONS:
        for arm in ARMS:
            if (condition, arm) not in present:
                findings.append(f"{condition}/{arm}: no committed rows -- run --measure")
    findings += [f"{c}/{a}: committed error {v!r}" for c, a, k, v in good
                 if k == "error" and v != "<none>"]
    return findings


def findings(rows: list[tuple[str, ...]] | None = None, *,
             footgun_dirs: list[str] | None = None) -> list[str]:
    """Every offline `--check` finding, tagged: footgun, then the committed table's shape."""
    bad: list[str] = []
    dirs = footgun() if footgun_dirs is None else footgun_dirs
    for d in dirs:
        if (pathlib.Path(d) / "IJ_Prefs.txt").exists():
            bad.append(f"footgun: {d}\\IJ_Prefs.txt exists -- it captures every instrument run from there")
    if rows is None:
        try:
            rows = read_reference()
        except SystemExit as exc:
            bad.append(f"missing-ref: {exc}")
            return bad
    good = []
    for r in rows:
        if len(r) != len(HEADER):
            bad.append(f"malformed: row {r!r}")
        else:
            good.append(r)
    present = {(r[0], r[1]) for r in good}
    for condition, _ in CONDITIONS:
        for arm in ARMS:
            if (condition, arm) not in present:
                bad.append(f"missing-arm: {condition}/{arm}: no committed rows -- run --measure")
    for c, a, k, v in good:
        if k == "error" and v != "<none>":
            bad.append(f"probe-error: {c}/{a}: committed error {v!r}")
    return bad


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--measure", action="store_true", help="take the six jjs readings, ~4 s")
    ap.add_argument("--measure-launch", action="store_true",
                    help="take the two launch readings — two real Fijis, ~80 s")
    ap.add_argument("--compare", action="store_true", help="re-measure the jjs arms and diff")
    ap.add_argument("--check", action="store_true",
                    help="footgun + committed-table shape, offline; --compare too with --live-jjs")
    ap.add_argument("--live-jjs", action="store_true",
                    help="re-measure the six jjs arms (what --compare does); also PYFIJI_LIVE_FIJI=1")
    args = ap.parse_args(argv)
    if not (args.measure or args.measure_launch or args.compare or args.check or args.live_jjs):
        ap.error("one of --measure, --measure-launch, --compare, --check, --live-jjs")
    live = args.live_jjs or os.environ.get("PYFIJI_LIVE_FIJI") == "1"

    footguns = [] if args.check else footgun_findings()
    for line in footguns:
        print(f"FOOTGUN: {line}")

    def report(rows):
        for condition, arm, key, value in rows:
            if key == "prefs_dir":
                cells = {k: v for c, a, k, v in rows if c == condition and a == arm}
                print(f"  {condition:8s} {arm:6s} -> {value}  "
                      f"({cells['ij_prefs_size']} keys, marker {cells['marker']})")

    if args.measure:
        rows = measure()
        write(rows, keep_arms=("launch",))
        print(f"wrote {len(rows)} jjs cells to {REFERENCE.relative_to(REPO)}")
        report(rows)
    if args.measure_launch:
        rows = measure_launches()
        write(rows, keep_arms=ARMS)
        print(f"wrote {len(rows)} launch cells to {REFERENCE.relative_to(REPO)}")
        report(rows)
    bad = 0
    if args.check:
        shape = findings()
        for line in shape:
            print(f"FOOTGUN: {line}" if line.startswith("footgun:") else f"REFERENCE: {line}")
        bad += len(shape)
    if args.compare or args.live_jjs or (args.check and live):
        bad += compare()
    elif args.check:
        print("DECLINED jjs: not run -- pass --live-jjs or set PYFIJI_LIVE_FIJI=1")
    if footguns:
        return 1
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
